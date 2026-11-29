#!/usr/bin/env python3
"""
Check that each YAML file given on the command line parses.

Used on forges/ (ADR-0024), whose sets follow other forges' syntaxes:
it checks only that the YAML is well formed, not what it means. Tags a
forge defines (GitLab's `!reference`, for example) are accepted without
being interpreted, so a valid file for any forge passes. A duplicate key
in a mapping is an error, as in Go's yaml.v3, which Gitea and Forgejo use
to read their own files; PyYAML alone would keep the last one silently.

Exit codes: 0 if every file parses, 1 if any does not.
"""
from __future__ import annotations

import sys

import yaml


class _Loader(yaml.SafeLoader):
    """SafeLoader that accepts any `!tag` as plain data and rejects
    duplicate mapping keys."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict:
        # Compare scalar keys by their raw text, as yaml.v3 does (`1` and
        # "1" clash, `true` and `1` do not), without constructing them, so
        # keys the base constructor rewrites (`<<`, `=`) keep working.
        seen: set[str] = set()
        for key_node, _ in node.value:
            if not isinstance(key_node, yaml.ScalarNode):
                continue
            if key_node.tag == "tag:yaml.org,2002:merge":
                continue  # `<<:` merges; explicit keys may override merged ones
            if key_node.value in seen:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping", node.start_mark,
                    f"found duplicate key {key_node.value!r}", key_node.start_mark)
            seen.add(key_node.value)
        return super().construct_mapping(node, deep=deep)


def _any_tag(loader: yaml.SafeLoader, suffix: str, node: yaml.Node) -> object:
    if isinstance(node, yaml.ScalarNode):
        return loader.construct_scalar(node)
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    return loader.construct_mapping(node)


_Loader.add_multi_constructor("!", _any_tag)


def main(paths: list[str]) -> int:
    failed = 0
    for path in paths:
        try:
            # Binary mode: PyYAML detects the encoding and reports a bad
            # byte as a YAMLError instead of a traceback.
            with open(path, "rb") as handle:
                for _ in yaml.load_all(handle, Loader=_Loader):  # noqa: S506 (SafeLoader subclass)
                    pass
        except (OSError, yaml.YAMLError) as err:
            print(f"{path}: {err}", file=sys.stderr)
            failed = 1
    return failed


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
