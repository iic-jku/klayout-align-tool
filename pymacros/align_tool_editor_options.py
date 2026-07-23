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

from __future__ import annotations

from dataclasses import dataclass
from typing import *

import pya
    
from klayout_plugin_utils.debugging import debug, Debugging
from klayout_plugin_utils.editor_options import EditGridKind
from klayout_plugin_utils.str_enum_compat import DualStrEnum

# ---------------------------------------------------------------------------

CONFIG_KEY__ALIGN_TOOL_EDITOR_OPTIONS = 'AlignToolPlugin__EditorOptions'


class GridPreviewMode(DualStrEnum):
    ALWAYS = 'always', 'Always'
    IF_CONSIDERING_GRID = 'if_consider_grid', 'Only if considering grid'


@dataclass
class AlignToolEditorOptions:
    grid_kind: EditGridKind = EditGridKind.GLOBAL
    grid_value: float = 0.1
    grid_preview: bool = True
    grid_preview_mode: GridPreviewMode = GridPreviewMode.IF_CONSIDERING_GRID
    
    consider_shapes: bool = True
    consider_instances: bool = True
    consider_grid: bool = True
    consider_rulers: bool = True

    @classmethod
    def load(cls) -> AlignToolEditorOptions:
        if Debugging.DEBUG:
            debug("AlignToolEditorOptions.load")
            
        mw = pya.MainWindow.instance()
        config_str = mw.get_config(CONFIG_KEY__ALIGN_TOOL_EDITOR_OPTIONS)
        
        options = AlignToolEditorOptions()
        
        try:
            if config_str:
                d = pya.AbstractMenu.unpack_key_binding(config_str)
                
                grid_kind_str = d.get('grid_kind')
                if grid_kind_str in EditGridKind:
                    options.grid_kind = EditGridKind(grid_kind_str)
                    
                grid_value_str = d.get('grid_value')
                if grid_value_str and grid_value_str.strip() != '':
                    options.grid_value = float(grid_value_str)
                
                grid_preview_mode_str = d.get('grid_preview_mode')
                if grid_preview_mode_str in GridPreviewMode:
                    options.grid_preview_mode = GridPreviewMode(grid_preview_mode_str)

                grid_preview_str = d.get('grid_preview')
                if grid_preview_str:
                    options.grid_preview = cls.str2bool(grid_preview_str)
                    
                options.consider_shapes = cls.str2bool(d['consider_shapes'])
                options.consider_instances = cls.str2bool(d['consider_instances'])
                options.consider_grid = cls.str2bool(d['consider_grid'])
                options.consider_rulers = cls.str2bool(d['consider_rulers'])
        except Exception as e:
            if Debugging.DEBUG:
                debug(f"AlignToolEditorOptions.load: failed to load options, "
                      f"reverting to default. Exception: {e}")
            
        return options
    
    def save(self):
        if Debugging.DEBUG:
            debug("AlignToolEditorOptions.save")
            
        mw = pya.MainWindow.instance()
        
        config_str = pya.AbstractMenu.pack_key_binding(self.dict())
        mw.set_config(CONFIG_KEY__ALIGN_TOOL_EDITOR_OPTIONS, config_str)
    
    def dict(self) -> Dict[str, str]:
        return {
            'grid_kind': self.grid_kind.value,
            'grid_value': str(self.grid_value),
            'grid_preview': self.bool2str(self.grid_preview),
            'grid_preview_mode': self.grid_preview_mode.value,
            'consider_shapes': self.bool2str(self.consider_shapes),
            'consider_instances': self.bool2str(self.consider_instances),
            'consider_grid': self.bool2str(self.consider_grid),
            'consider_rulers': self.bool2str(self.consider_rulers),
        }
    
    @staticmethod    
    def bool2str(v: bool) -> str:
        return 'true' if v else 'false'
    
    @staticmethod
    def str2bool(s: str) -> bool:
        return s == 'true'
