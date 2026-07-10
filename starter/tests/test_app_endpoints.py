from pathlib import Path
import sys
from copy import deepcopy

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


import app as app_module
import sudoku_logic


@pytest.fixture(autouse=True)
def reset_current():
    app_module.CURRENT.clear()
    app_module.CURRENT.update({"puzzle": None, "solution": None})
    yield
    app_module.CURRENT.clear()
    app_module.CURRENT.update({"puzzle": None, "solution": None})


@pytest.fixture
def client():
    app_module.app.config.update(TESTING=True)
    with app_module.app.test_client() as client:
        yield client


def make_sample_solution():
    # Create a simple deterministic 9x9 board with values 1..9 shifted per row
    return [[((r + c) % 9) + 1 for c in range(sudoku_logic.SIZE)] for r in range(sudoku_logic.SIZE)]


def test_new_endpoint_uses_generate_puzzle_and_returns_puzzle(client, monkeypatch):
    solution = make_sample_solution()
    puzzle = deepcopy(solution)
    # remove a couple of cells
    puzzle[0][0] = sudoku_logic.EMPTY
    puzzle[4][4] = sudoku_logic.EMPTY

    def fake_generate(clues=35):
        return deepcopy(puzzle), deepcopy(solution)

    monkeypatch.setattr(sudoku_logic, "generate_puzzle", fake_generate)

    response = client.get('/new?clues=40')
    assert response.status_code == 200
    data = response.get_json()
    assert 'puzzle' in data
    assert data['puzzle'][0][0] == sudoku_logic.EMPTY


def test_hint_fills_first_empty_cell_and_updates_current(client, monkeypatch):
    solution = make_sample_solution()
    puzzle = deepcopy(solution)
    puzzle[2][3] = sudoku_logic.EMPTY

    monkeypatch.setattr(sudoku_logic, "generate_puzzle", lambda clues=35: (deepcopy(puzzle), deepcopy(solution)))

    client.get('/new')
    resp = client.post('/hint')
    assert resp.status_code == 200
    data = resp.get_json()
    assert data['row'] == 2 and data['col'] == 3
    assert data['value'] == solution[2][3]
    # ensure CURRENT puzzle was updated
    assert app_module.CURRENT['puzzle'][2][3] == solution[2][3]


def test_validate_move_returns_correct_flag(client, monkeypatch):
    solution = make_sample_solution()
    puzzle = deepcopy(solution)
    puzzle[1][1] = sudoku_logic.EMPTY

    monkeypatch.setattr(sudoku_logic, "generate_puzzle", lambda clues=35: (deepcopy(puzzle), deepcopy(solution)))

    client.get('/new')
    # correct value
    resp_ok = client.post('/validate', json={"row": 1, "col": 1, "value": solution[1][1]})
    assert resp_ok.status_code == 200
    assert resp_ok.get_json().get('correct') is True

    # incorrect value
    resp_bad = client.post('/validate', json={"row": 1, "col": 1, "value": (solution[1][1] % 9) + 1})
    assert resp_bad.status_code == 200
    assert resp_bad.get_json().get('correct') is False


def test_endpoints_error_when_no_game(client):
    # /hint without a game
    h = client.post('/hint')
    assert h.status_code == 400
    # /validate without a game
    v = client.post('/validate', json={"row": 0, "col": 0, "value": 1})
    assert v.status_code == 400

