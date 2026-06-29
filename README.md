# configmate ⚙️

Unified configuration file parser and validator for Python.

## Features

- Read/write **YAML**, **JSON**, **TOML**, **INI**, **.env** files
- Schema validation with type checking
- Environment variable interpolation (`${VAR_NAME}`)
- Config file merging and layering
- CLI tool for quick inspection and conversion

## Quick Start

```python
from configmate import Config

# Load any format — auto-detected by extension
cfg = Config.load("settings.yaml")

# Access values with dot notation
print(cfg.database.host)
print(cfg.server.port)

# Environment variable interpolation
# In YAML:  password: ${DB_PASSWORD}
cfg = Config.load("settings.yaml", env=True)

# Merge configs (base + override)
cfg = Config.merge("base.yaml", "production.yaml")

# Validate against schema
schema = {"server": {"port": int, "host": str}}
cfg.validate(schema)

# Convert between formats
Config.convert("config.json", "config.toml")
```

## CLI

```bash
# Inspect any config file
configmate show settings.yaml

# Convert between formats
configmate convert config.json --to yaml

# Validate against schema
configmate validate settings.yaml --schema schema.json

# Check for env vars
configmate env-check settings.yaml
```

## Requirements

Python 3.8+ (stdlib only for JSON/INI/.env; pip extras for YAML/TOML)

## License

MIT
