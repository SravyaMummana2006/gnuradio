"""
Copyright 2026 Sravya Mummana

SPDX-License-Identifier: GPL-3.0-or-later
"""
import ast
from os import path

import pytest

from gnuradio import gr

try:
    from gnuradio.grc.core.platform import Platform
except ImportError:
    from grc.core.platform import Platform

FLOW_GRAPH = """
options:
  parameters:
    id: negative_params
    generate_options: {workflow}
  states:
    coordinate: [8, 8]
    state: enabled
blocks:
- name: gain
  id: parameter
  parameters:
    type: eng_float
    value: '0'
    short_id: g
  states:
    coordinate: [200, 8]
    state: enabled
- name: count
  id: parameter
  parameters:
    type: intx
    value: '0'
  states:
    coordinate: [200, 108]
    state: enabled
connections: []
metadata:
  file_format: 1
"""

PARSER_IMPORTS = {'argparse', 're', 'gnuradio.eng_arg'}


def make_parser(workflow, tmp_path):
    """Generate a flow graph and return its argument parser."""
    grc_file = tmp_path / 'negative_params.grc'
    grc_file.write_text(FLOW_GRAPH.format(workflow=workflow))

    platform = Platform(
        name='GNU Radio Companion Compiler',
        prefs=None,
        version='0.0.0',
        install_prefix=gr.prefix(),
    )
    platform.build_library(
        [path.join(path.dirname(__file__), '../../grc/blocks')])
    flow_graph = platform.make_flow_graph(str(grc_file))
    flow_graph.rewrite()
    platform.Generator(flow_graph, str(tmp_path)).write()

    # Run only the parser and its imports, so Qt and Bokeh are not needed
    tree = ast.parse((tmp_path / 'negative_params.py').read_text())
    tree.body = [
        node for node in tree.body
        if (isinstance(node, ast.Import)
            and node.names[0].name in PARSER_IMPORTS)
        or (isinstance(node, ast.ImportFrom) and node.module in PARSER_IMPORTS)
        or (isinstance(node, ast.ImportFrom)
            and node.names[0].name == 'eng_notation')
        or (isinstance(node, ast.FunctionDef)
            and node.name == 'argument_parser')
    ]
    namespace = {}
    exec(compile(tree, 'negative_params.py', 'exec'), namespace)
    return namespace['argument_parser']()


@pytest.mark.parametrize('workflow', ['no_gui', 'qt_gui', 'bokeh_gui'])
def test_negative_parameter_values(workflow, tmp_path):
    parser = make_parser(workflow, tmp_path)
    values = {'-1': -1, '-.5': -0.5, '-1e-3': -1e-3, '-1E5': -1e5,
              '-1m': -1e-3, '-2.5k': -2500}

    for text, expected in values.items():
        for switch in ('--gain', '-g'):
            options = parser.parse_args([switch, text])
            assert options.gain == pytest.approx(expected)

    # intx parameters need the same imports in every workflow
    assert parser.parse_args(['--count', '-5']).count == -5
