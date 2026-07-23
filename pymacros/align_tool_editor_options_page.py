# --------------------------------------------------------------------------------
# SPDX-FileCopyrightText: 2025-2026 Martin Jan Köhler
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program. If not, see <http://www.gnu.org/licenses/>.
# SPDX-License-Identifier: GPL-3.0-or-later
#--------------------------------------------------------------------------------

"""
A pya.EditorOptionsPage that replicates KLayout's built-in "Basic Editor Options"
panel (Edit > Editor Options, or F3) **without** any hierarchy-related controls
(i.e. no "Edit in place", "Descend into", "Top-level context" items).

Requires KLayout ≥ 0.30.4 (EditorOptionsPage introduced there).
"""

from __future__ import annotations

import os
import traceback
from typing import *

import pya

from klayout_plugin_utils.debugging import debug, Debugging

from align_tool_editor_options import AlignToolEditorOptions, GridPreviewMode
from klayout_plugin_utils.editor_options import EditGridKind


# ---------------------------------------------------------------------------

path_containing_this_script = os.path.realpath(os.path.dirname(__file__))

# as we had crashes when connecting UI signals to the AlignToolEditorOptionsPage,
# we keep the pages alive here
_live_pages = {}
_next_page_id = 0

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_safe_callback(page_id, method_name):
    """Closure captures only an int and a string — no Python objects."""
    def callback(*args):
        obj = _live_pages.get(page_id)
        if obj is not None:
            getattr(obj, method_name)(*args)
    return callback


def _to_float(v, default=0.0):
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        v = v.strip()
        if v.replace('.', '', 1).replace('-', '', 1).replace('+', '', 1).isdigit():
            return float(v)
    return default
    

# ---------------------------------------------------------------------------
# Main page class
# ---------------------------------------------------------------------------

class AlignToolEditorOptionsPage(pya.EditorOptionsPage):
    """
    Editor Options page that mirrors KLayout's "Basic Editor Options" without
    hierarchy controls.
    """

    def __init__(self, 
                 title: str, 
                 page_index: int):
        """
        Tab ordering – place right after the built-in Basic page (index 0).
        Use a high index (e.g. 100) to append at the end instead.
        """
        
        global _next_page_id
        
        super().__init__(title, page_index)

        # Clean up destroyed pages
        dead_ids = [pid for pid, page in _live_pages.items() if page._destroyed()]
        for pid in dead_ids:
            del _live_pages[pid]
        
        self._page_id = _next_page_id
        _next_page_id += 1
        _live_pages[self._page_id] = self
                
        loader = pya.QUiLoader()
        ui_path = os.path.join(path_containing_this_script, "AlignToolEditorOptions.ui")
        ui_file = pya.QFile(ui_path)
        try:
            ui_file.open(pya.QFile.ReadOnly)
            self.page = loader.load(ui_file, self)
        finally:
            ui_file.close()

        outer_layout = pya.QVBoxLayout(self)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(self.page)

        # ------------------------------------------------------------------ #
        # Wire signals → edited()                                              #
        # ------------------------------------------------------------------ #
        
        pid = self._page_id
        self.page.grid_cb.currentIndexChanged(_make_safe_callback(pid, '_on_grid_mode_changed'))
        self.page.edit_grid_le.editingFinished(_make_safe_callback(pid, '_on_edited'))
        self.page.grid_preview_cbx.stateChanged(_make_safe_callback(pid, '_on_grid_preview_toggled'))
        self.page.grid_preview_cb.currentIndexChanged(_make_safe_callback(pid, '_on_edited'))
        self.page.consider_shapes_cbx.stateChanged(_make_safe_callback(pid, '_on_edited'))
        self.page.consider_instances_cbx.stateChanged(_make_safe_callback(pid, '_on_edited'))
        self.page.consider_grid_cbx.stateChanged(_make_safe_callback(pid, '_on_edited'))
        self.page.consider_rulers_cbx.stateChanged(_make_safe_callback(pid, '_on_edited'))
        
        # Initial enable state
        self._update_grid_enable()
        self._update_grid_preview_enable()
        
        self._in_setup = False

    @property
    def editor_options(self) -> Optional[EditorOptions]:
        lv = pya.LayoutView.current()
        if lv is None:
            return None

        eo = EditorOptions(lv)
        return eo
        
    def update_ui_from_config(self, aeo: AlignToolEditorOptions):
        if aeo.grid_kind == EditGridKind.NONE:
            self.page.grid_cb.currentIndex = 0
        elif aeo.grid_kind == EditGridKind.GLOBAL:
            self.page.grid_cb.currentIndex = 1
        elif aeo.grid_kind == EditGridKind.OTHER:
            self.page.grid_cb.currentIndex = 2
        else:
            raise NotImplementedError(f"Unexpected EditGridKind enum case: {aeo.grid_kind}")

        # Set the custom value; _update_grid_enable will override display
        # for off/global modes
        self.page.edit_grid_le.setText(f"{_to_float(aeo.grid_value, 0.005):.3f}")

        self.page.grid_preview_cbx.setChecked(aeo.grid_preview)
        if aeo.grid_preview_mode == GridPreviewMode.ALWAYS:
            self.page.grid_preview_cb.currentIndex = 0
        elif aeo.grid_preview_mode == GridPreviewMode.IF_CONSIDERING_GRID:
            self.page.grid_preview_cb.currentIndex = 1
        else:
            raise NotImplementedError(f"Unexpected GridPreviewMode enum case: {aeo.grid_preview_mode}")
        
        self._update_grid_preview_enable()
        
        self.page.consider_shapes_cbx.setChecked(aeo.consider_shapes)
        self.page.consider_instances_cbx.setChecked(aeo.consider_instances)
        self.page.consider_grid_cbx.setChecked(aeo.consider_grid)
        self.page.consider_rulers_cbx.setChecked(aeo.consider_rulers)
               
        self._update_grid_enable()

    def config_from_ui(self) -> AlignToolEditorOptions:
        aeo = AlignToolEditorOptions()

        grid_idx = self.page.grid_cb.currentIndex
        if grid_idx == 0:
            aeo.grid_kind = EditGridKind.NONE
        elif grid_idx == 1:
            aeo.grid_kind = EditGridKind.GLOBAL
        elif grid_idx == 2:
            aeo.grid_kind = EditGridKind.OTHER
        
        aeo.grid_value = _to_float(self.page.edit_grid_le.text, 0.005)
                
        aeo.grid_preview = self.page.grid_preview_cbx.checked
        
        preview_idx = self.page.grid_preview_cb.currentIndex
        if preview_idx == 0:
            aeo.grid_preview_mode = GridPreviewMode.ALWAYS
        elif preview_idx == 1:
            aeo.grid_preview_mode = GridPreviewMode.IF_CONSIDERING_GRID
        else:
            raise NotImplementedError(f"unexpected combobox value with index {preview_idx}")
        
        aeo.consider_shapes = self.page.consider_shapes_cbx.checked
        aeo.consider_instances = self.page.consider_instances_cbx.checked
        aeo.consider_grid = self.page.consider_grid_cbx.checked
        aeo.consider_rulers = self.page.consider_rulers_cbx.checked
        return aeo

    # ------------------------------------------------------------------ #
    # Internal slot helpers                                                #
    # ------------------------------------------------------------------ #

    def _on_edited(self, *_):
        if self._in_setup:
            return
        try:
            self.edited()   # signal KLayout to call apply()
        except Exception as e:
            traceback.print_exc()

    def _on_grid_mode_changed(self, *_):
        if self._in_setup:
            return
        try:
            self._update_grid_enable()
            self.edited()
        except Exception as e:
            traceback.print_exc()

    def _on_grid_preview_toggled(self, *_):
        if self._in_setup:
            return
        try:
            self._update_grid_preview_enable()
            self.edited()
        except Exception as e:
            traceback.print_exc()
    
    def _update_grid_preview_enable(self):
        self.page.grid_preview_cb.setEnabled(self.page.grid_preview_cbx.checked)

    def _update_grid_enable(self):
        mode = self.page.grid_cb.currentIndex
        custom = (mode == 2)
        self.page.edit_grid_le.setEnabled(custom)
        # When not custom, show the effective value (global grid or 0 for off)
        if mode == 0:
            self.page.edit_grid_le.setText('')
            self.page.edit_grid_le.setPlaceholderText('(none)')
        elif mode == 1:
            lv = pya.LayoutView.current()
            um = float(lv.get_config('grid-micron'))
            self.page.edit_grid_le.setText(f"{um:.3f}")
            self.page.edit_grid_le.setPlaceholderText('')
        else:
            self.page.edit_grid_le.setPlaceholderText('')

    # ------------------------------------------------------------------ #
    # EditorOptionsPage virtual methods                                    #
    # ------------------------------------------------------------------ #

    def _setup(self, dispatcher):
        """Transfer configuration → widgets."""
        
        aeo = AlignToolEditorOptions.load()
        
        self.update_ui_from_config(aeo)        

    def _apply(self, dispatcher):
        """Transfer widgets → configuration."""
        
        aeo = self.config_from_ui()
        aeo.save()

    def setup(self, dispatcher):
        """Transfer configuration → widgets."""
        try:
            self._in_setup = True
            self._setup(dispatcher)
        except Exception as e:
            traceback.print_exc()
        finally:
            self._in_setup = False
    
    def apply(self, dispatcher):
        """Transfer widgets → configuration."""
        try:
            self._apply(dispatcher)
        except Exception as e:
            traceback.print_exc()
