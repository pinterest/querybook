import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from datasources import query_execution as query_execution_ds
from datasources import search as search_ds


@pytest.fixture
def search_mocks(monkeypatch):
    """Records the filters each search builds, without elasticsearch."""
    seen = []

    def record(**kwargs):
        seen.append(list(kwargs["filters"]))
        return {}

    monkeypatch.setattr(search_ds, "verify_environment_permission", MagicMock())
    monkeypatch.setattr(search_ds, "current_user", SimpleNamespace(id=1))
    monkeypatch.setattr(
        search_ds, "get_matching_objects", MagicMock(return_value=([], 0))
    )
    for name in (
        "construct_datadoc_query",
        "construct_query_search_query",
        "construct_board_query",
    ):
        monkeypatch.setattr(search_ds, name, record)

    vector_store = SimpleNamespace(
        search_query=lambda keywords, filters: seen.append(list(filters))
    )
    monkeypatch.setitem(sys.modules, "logic.vector_store", vector_store)
    monkeypatch.setattr("logic.vector_store", vector_store, raising=False)

    return seen


@pytest.mark.parametrize(
    "endpoint",
    [
        search_ds.search_datadoc,
        search_ds.search_query,
        search_ds.vector_search_query,
        search_ds.search_board,
    ],
)
def test_search_without_filters_does_not_keep_earlier_environments(
    endpoint, search_mocks
):
    endpoint.__raw__(environment_id=1, keywords="sales")
    endpoint.__raw__(environment_id=2, keywords="sales")

    assert search_mocks == [[["environment_id", 1]], [["environment_id", 2]]]


def test_query_execution_search_without_filters_uses_the_current_user(monkeypatch):
    search = MagicMock(return_value=[])
    monkeypatch.setattr(
        query_execution_ds, "verify_environment_permission", MagicMock()
    )
    monkeypatch.setattr(query_execution_ds, "DBSession", MagicMock())
    monkeypatch.setattr(query_execution_ds.logic, "search_query_execution", search)

    for user_id in (1, 2):
        monkeypatch.setattr(
            query_execution_ds, "current_user", SimpleNamespace(id=user_id)
        )
        query_execution_ds.search_query_execution.__raw__(environment_id=1)

    assert [c.kwargs["filters"] for c in search.call_args_list] == [
        {"user": 1},
        {"user": 2},
    ]
