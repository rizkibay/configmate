"""configmate — unified config file parser."""

import argparse
import configparser
import json
import os
import re
import sys
from pathlib import Path

ENV_PATTERN = re.compile(r"\$\{(\w+)(?::([^}]*))?\}")


class Config:
    def __init__(self, data: dict):
        self._data = data

    def __getattr__(self, key):
        val = self._data.get(key)
        if isinstance(val, dict):
            return Config(val)
        return val

    def __getitem__(self, key):
        return self._data[key]

    def get(self, key, default=None):
        return self._data.get(key, default)

    def to_dict(self):
        return self._data

    @staticmethod
    def _resolve_env(data):
        if isinstance(data, str):
            def replacer(m):
                var, default = m.group(1), m.group(2)
                return os.environ.get(var, default if default is not None else m.group(0))
            return ENV_PATTERN.sub(replacer, data)
        elif isinstance(data, dict):
            return {k: Config._resolve_env(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [Config._resolve_env(v) for v in data]
        return data

    @classmethod
    def load(cls, path: str, env: bool = False) -> "Config":
        p = Path(path)
        ext = p.suffix.lower()

        if ext in (".yaml", ".yml"):
            try:
                import yaml
            except ImportError:
                print("Error: PyYAML required for YAML. pip install pyyaml", file=sys.stderr)
                sys.exit(1)
            with open(p) as f:
                data = yaml.safe_load(f) or {}
        elif ext == ".json":
            with open(p) as f:
                data = json.load(f)
        elif ext == ".toml":
            try:
                import tomllib
            except ImportError:
                try:
                    import tomli as tomllib
                except ImportError:
                    print("Error: tomli required for TOML on Python < 3.11. pip install tomli", file=sys.stderr)
                    sys.exit(1)
            with open(p, "rb") as f:
                data = tomllib.load(f)
        elif ext in (".ini", ".cfg"):
            parser = configparser.ConfigParser()
            parser.read(p)
            data = {s: dict(parser.items(s)) for s in parser.sections()}
        elif ext in (".env",):
            data = {}
            with open(p) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith("#") and "=" in line:
                        k, v = line.split("=", 1)
                        data[k.strip()] = v.strip().strip('"\'')
        else:
            raise ValueError(f"Unsupported format: {ext}")

        if env:
            data = cls._resolve_env(data)

        return cls(data)

    @classmethod
    def merge(cls, *paths: str, env: bool = False) -> "Config":
        merged = {}
        for p in paths:
            cfg = cls.load(p, env=env)
            merged = cls._deep_merge(merged, cfg._data)
        return cls(merged)

    @staticmethod
    def _deep_merge(base, override):
        result = base.copy()
        for k, v in override.items():
            if k in result and isinstance(result[k], dict) and isinstance(v, dict):
                result[k] = Config._deep_merge(result[k], v)
            else:
                result[k] = v
        return result

    def validate(self, schema: dict, path: str = ""):
        errors = []
        for key, expected_type in schema.items():
            full = f"{path}.{key}" if path else key
            val = self._data.get(key)
            if val is None:
                errors.append(f"Missing: {full}")
            elif isinstance(expected_type, dict):
                if not isinstance(val, dict):
                    errors.append(f"Type error: {full} should be dict")
                else:
                    sub = Config(val)
                    sub.validate(expected_type, full)
            elif not isinstance(val, expected_type):
                errors.append(f"Type error: {full} expected {expected_type.__name__}, got {type(val).__name__}")
        if errors:
            for e in errors:
                print(f"  ✗ {e}", file=sys.stderr)
            sys.exit(1)

    @classmethod
    def convert(cls, src: str, dst: str):
        cfg = cls.load(src)
        ext = Path(dst).suffix.lower()
        data = cfg._data

        with open(dst, "w") as f:
            if ext in (".yaml", ".yml"):
                try:
                    import yaml
                    yaml.dump(data, f, default_flow_style=False)
                except ImportError:
                    print("Error: PyYAML required", file=sys.stderr); sys.exit(1)
            elif ext == ".json":
                json.dump(data, f, indent=2)
            elif ext in (".ini", ".cfg"):
                parser = configparser.ConfigParser()
                for section, values in data.items():
                    if isinstance(values, dict):
                        parser[section] = {k: str(v) for k, v in values.items()}
                parser.write(f)
            else:
                print(f"Unsupported output: {ext}", file=sys.stderr); sys.exit(1)
        print(f"✓ Converted {src} → {dst}")


def cmd_show(args):
    cfg = Config.load(args.file, env=args.env)
    print(json.dumps(cfg._data, indent=2, default=str))


def cmd_convert(args):
    dst = args.output or Path(args.file).stem + f".{args.to}"
    Config.convert(args.file, dst)


def cmd_validate(args):
    with open(args.schema) as f:
        schema = json.load(f)
    cfg = Config.load(args.file)
    cfg.validate(schema)
    print("✓ Valid")


def cmd_env_check(args):
    with open(args.file) as f:
        content = f.read()
    matches = ENV_PATTERN.findall(content)
    if not matches:
        print("No environment variables found.")
        return
    for var, default in matches:
        val = os.environ.get(var)
        status = "✓" if val else ("⚠ (using default)" if default else "✗ MISSING")
        print(f"  {var}: {status} {'=' + val if val else ''}")


def main():
    parser = argparse.ArgumentParser(prog="configmate", description="⚙️ Config file parser")
    sub = parser.add_subparsers(dest="command")

    p_s = sub.add_parser("show", help="Display config file")
    p_s.add_argument("file")
    p_s.add_argument("--env", action="store_true", help="Resolve env vars")

    p_c = sub.add_parser("convert", help="Convert between formats")
    p_c.add_argument("file")
    p_c.add_argument("--to", required=True, choices=["json", "yaml", "ini", "toml"])
    p_c.add_argument("-o", "--output")

    p_v = sub.add_parser("validate", help="Validate against schema")
    p_v.add_argument("file")
    p_v.add_argument("-s", "--schema", required=True)

    p_e = sub.add_parser("env-check", help="Check env var references")
    p_e.add_argument("file")

    args = parser.parse_args()
    dispatch = {"show": cmd_show, "convert": cmd_convert, "validate": cmd_validate, "env-check": cmd_env_check}

    if not args.command:
        parser.print_help()
        sys.exit(1)
    dispatch[args.command](args)

if __name__ == "__main__":
    main()
