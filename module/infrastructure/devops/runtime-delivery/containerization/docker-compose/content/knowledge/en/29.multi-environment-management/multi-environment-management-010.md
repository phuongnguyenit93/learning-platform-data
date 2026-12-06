# Storing Usage Guides and Configuration Variable Contracts per Environment

## 1. Why Does a Configuration Work on One Machine Yet Fail on Another?

Suppose a team uses **Docker Compose** to run an API, Redis, and PostgreSQL across **development**, **integration test**, **staging**, and **production**. With the exact same `compose.yaml` file, person A uses port 18080 while person B uses port 8080; CI accidentally connects to the development database, and production picks up `DEBUG=true` from a stale shell environment variable.

This is not merely a YAML syntax problem. The system lacks two vital pieces of documentation:

1. **Per-environment usage guide (environment runbook):** which files to use, which commands, prerequisites, where secrets live, how to verify config, and how to stop and recover safely.
2. **Configuration variable contract:** each variable's name, data type, whether it is required, valid values, defaults, who supplies it, at which stage it is used, and whether it is sensitive.

Without a contract, an `.env` file easily becomes "personal tribal knowledge" where nobody knows which values are required. One person copies `.env` from staging to production, another leaves `DATABASE_URL` blank and Compose silently substitutes an empty string; either mistake can trigger a severe incident.

This lesson belongs to the **Multi-environment Management** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Within this module's scope, the goal is operating multi-container stacks with services, networks, volumes, environment variables, healthchecks, and secrets in a **reproducible** manner, not merely getting `docker compose up` to succeed once on one machine.

> **Principle:** documentation must answer **"who runs what, where, with which configuration values, how to verify, and which data must never be deleted"**. The variable contract must be concrete enough for a newcomer or CI pipeline to catch missing/invalid values **before opening traffic**.

## 2. Two Artifacts to Store in the Repository

A sample layout:

```text
my-compose-app/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── compose.prod.yaml
├── config/
│   ├── example.env
│   ├── dev.env
│   ├── test.env
│   └── prod.env.example
├── docs/
│   ├── environments.md
│   └── configuration-contract.md
├── secrets/                # local secret sources, not committed
├── app/
└── .gitignore
```

This is an **organizational pattern**, not a complete runnable Compose stack. The lab in section 8 provides dev/test files you can create and run yourself.

### 2.1. Environment usage guides differ from variable contracts

| Artifact | Must answer | Example |
|---|---|---|
| `docs/environments.md` | How to choose and operate each environment | "Dev: `-p docs-dev --env-file config/dev.env -f compose.yaml -f compose.dev.yaml`" |
| `docs/configuration-contract.md` | Meaning, type, source, sensitivity, and validation of each variable | "`REQUEST_TIMEOUT_MS`: integer 100–10000, required, container runtime" |
| `config/example.env` | Key list and **non-sensitive** sample values | `APP_ENV=dev`, `HOST_PORT=18080` |
| `config/dev.env` / `test.env` | Approved concrete values for dev/test, no real secrets | `LOG_LEVEL=DEBUG` |
| Secret manager / local `secrets/` | Sensitive values provisioned per environment | Passwords, API tokens, private keys |
| `compose.yaml` + override files | Application structure and deployment differences | Port mappings, healthchecks, networks, volumes |
| CI validation | Proves model, values, and runtime contract are valid | `config --quiet`, smoke tests, policy checks |

**Never use `.env.example` alone as a complete contract.** Example files show key names without clearly stating source, scope, data type, bounds, units, dependencies, or verification steps.

### 2.2. Documentation must be version-controlled alongside code

Whenever changing how the app reads `REQUEST_TIMEOUT_MS` or updating `compose.test.yaml`, update **the documentation and variable contract in the same reviewed change**.

Information worth recording:

- Commit/tag of the image or application code the contract applies to.
- Minimum Docker Compose version when relying on newer features.
- Environment name, Compose project name, and target Docker context/Engine.
- Compose files in merge order and interpolation variable sources.
- Required variables, types, defaults, allowed values, and units.
- Which secrets are granted to which services, **without storing secret values**.
- Commands for preflight, startup, healthchecks, smoke tests, log inspection, stopping, and cleanup.
- Rules for preserving named volumes, backups/restores, and migrations.
- Owners, change approval workflows, and incident escalation channels.

Never treat a screenshot of `docker compose ps` as sufficient to reproduce an environment: screenshots do not record file merge order, versions, or variable sources.

## 3. Designing a Verifiable Configuration Variable Contract

### 3.1. A variable is more than a name and an example

For each variable, specify at minimum:

| Attribute | Question |
|---|---|
| **Name** | Exact name and naming convention? |
| **Meaning** | Which behavior does the variable control? |
| **Scope** | Interpolated by Compose, injected into container, used at build time, or secret path? |
| **Required** | Required in which environments? |
| **Type / format** | String, integer, boolean, URL, hostname, enum, path, duration? |
| **Unit** | Milliseconds, seconds, MiB, count, or none? |
| **Allowed values / range** | Which values are valid? |
| **Default** | What if missing/empty? Does it differ across dev/test/prod? |
| **Example** | A safe example, never a real credential? |
| **Source of truth** | Versioned file, CI variable, secret manager, or parameter store? |
| **Owner / approver** | Who can change and approve the value? |
| **Validation** | How do Compose, app runtime, CI policy, or smoke tests verify it? |
| **Change impact** | Does changing it require recreate, app restart, schema migration, or maintenance? |
| **Sensitivity** | Public, internal, credential, token, or sensitive personal data? |

**Do not mark a variable "optional" if leaving it blank breaks DB connectivity.** Nor is an integer default of "5000" sufficient without units: 5000 milliseconds and 5000 seconds differ drastically.

### 3.2. Sample variable contract table used throughout the lab

| Variable / source | Dev | Test | Target Prod | Contract |
|---|---|---|---|---|
| `APP_ENV` | `dev` | `test` | `prod` | **Required**, enum `dev/test/prod`; container runtime |
| `HOST_PORT` | `18080` | `18081` | Unused in lab production | **Required for dev/test overrides**, integer 1–65535; Compose interpolation, not auto-passed to app |
| `LOG_LEVEL` | `DEBUG` | `WARNING` | `INFO` | Enum `DEBUG/INFO/WARNING/ERROR`, default `INFO`; runtime |
| `FEATURE_REPORT_ENABLED` | `true` | `false` | `false` | **Lowercase string** boolean `true/false`, default `false` |
| `REQUEST_TIMEOUT_MS` | `1500` | `800` | `1200` illustrative | Integer 100–10000, **required**, unit **milliseconds** |
| `CACHE_HOST` | `cache` | `cache` | Architecture-dependent | Container hostname, set by Compose; **not** host localhost |
| `EXPECTED_ENV` | `dev` from override | `test` from override | `prod` from approved model | Internal, **set by Compose override**, not operator-selectable |
| `/run/secrets/demo_token` | Mock token | Mock token | Separate safely provisioned secret | Per-service secret file, **never** put real tokens in `.env` |

**Note:** prod values in this table only illustrate **the intended contract**; they do not turn the lab into a secure production configuration. Real production requires approved images, credentials, TLS/networking, logging, backups, and dedicated secret provisioning.

### 3.3. Example of a sufficiently clear "contract row"

```yaml
# Documentation format example only, NOT part of compose.yaml.
name: REQUEST_TIMEOUT_MS
scope: container_runtime
type: integer
unit: milliseconds
required_in: [dev, test, prod]
min: 100
max: 10000
example: "1500"
source: config/<environment>.env
sensitive: false
owner: application-team
validation:
  compose: "nonempty interpolation via :?"
  application: "int + range check at startup"
change_requires: recreate_api_container
```

An organization-defined YAML/JSON contract can power tooling, yet **Docker Compose does not natively understand** keys like `type/min/max/owner` as an environment schema. Automated validation requires scripts/CI reading that schema or self-checks inside the application.

Do not create extra schema files just for show. A clear Markdown table with designated owners, updated with each release, is already a valuable starting point.

## 4. Distinguishing Compose Interpolation Variables From Container Environment

This is the root of many multi-environment bugs.

### 4.1. Two completely distinct phases

```mermaid
flowchart LR
    Shell["Host shell ENV"]
    Dot["--env-file<br/>config/dev.env"]
    Interp["Compose CLI<br/>interpolation"]
    Model["Post-merge -f model"]
    Engine["Docker Engine<br/>creates containers"]
    Runtime["API environment"]
    Secret["Secret file mount"]
    Shell --> Interp
    Dot --> Interp
    Interp --> Model --> Engine --> Runtime
    Secret --> Engine
```

- **Compose interpolation:** the CLI substitutes values in expressions like `${HOST_PORT}` and `${APP_ENV}` before building the model to apply.
- **Container environment:** only variables explicitly supplied via `environment:`, `env_file:`, or other runtime sources appear in the process's `os.environ`/`process.env`.
- **Secret files:** provisioned as per-service files; secret values do not need to appear in container environment variables.

Example:

```yaml
services:
  api:
    image: python:3.12-alpine
    ports:
      - "127.0.0.1:${HOST_PORT:?HOST_PORT required}:8000"
    environment:
      APP_ENV: "${APP_ENV:?APP_ENV required}"
```

`HOST_PORT` constructs the host port mapping. It **does not automatically appear inside the container**. `APP_ENV` enters the container because it is declared under `environment`.

### 4.2. CLI `--env-file` differs from service `env_file`

Two frequently confused configs/syntaxes:

```bash
docker compose --env-file ./config/dev.env config
```

```yaml
services:
  api:
    env_file:
      - ./config/app.env
```

| Characteristic | CLI `--env-file` | Service `env_file:` |
|---|---|---|
| Primary purpose | Supplies values for **Compose interpolation** | Injects key/value pairs into **container environment** |
| Where declared | Docker Compose command option | Service attribute in YAML |
| Auto-injects all keys into containers? | **No** | **Yes**, per file and `environment` precedence |
| Relative paths | Relative to **command's working directory** | Relative to base Compose file when merging `-f` |
| Scope | Interpolated variables in the model | Only services declaring `env_file` |
| Common mistake | Having a key in the file yet forgetting `environment:` | Expecting it to expand `${VAR}` across other fields without knowing interpolation sources |

You can use both, provided the contract explicitly records sources and precedence. This lab **chooses CLI `--env-file` + explicit `environment`** so every variable entering the API is transparent.

### 4.3. Interpolation precedence order

Per Docker Docs on Compose CLI interpolation, when the same variable exists in multiple sources, precedence is typically:

1. **Shell environment variables** invoking Compose — highest.
2. Variables from files passed via `--env-file`.
3. When `--env-file` is omitted, variables from the default `.env` file per project directory and Compose rules.

For instance, if `config/dev.env` has:

```dotenv
APP_ENV=dev
```

while the shell sets `APP_ENV=prod`, Compose can interpolate `APP_ENV` as `prod` even though you passed `--env-file ./config/dev.env`. This is why **usage guides must require checking for shell overrides**.

For **actual variables inside containers**, a separate precedence applies: `docker compose run -e`, interpolated `environment`/`env_file` values, literal `environment`, `env_file`, and image `ENV` depending on context. Never collapse those two precedence rules into a simplistic "`.env` always wins."

### 4.4. Distinguish unset variables from empty values

| Expression | If unset | If set to empty | When to use? |
|---|---|---|---|
| `${VAR}` | Usually warns and interpolates empty | Empty | Avoid for critical variables |
| `${VAR:-default}` | Uses default | Uses default | Optional values where empty has no meaning |
| `${VAR-default}` | Uses default | Keeps empty | When empty is an intentional state |
| `${VAR:?message}` | **Fails Compose config** | **Fails Compose config** | Required variables that must be non-empty |
| `${VAR?message}` | **Fails Compose config** | Permits empty | Must be defined, yet empty is valid |
| `${VAR:+value}` | Empty | Empty | Feature substitution when present and non-empty |

Example:

```yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV to dev/test/prod}"
      LOG_LEVEL: "${LOG_LEVEL:-INFO}"
      REQUEST_TIMEOUT_MS: "${REQUEST_TIMEOUT_MS:?Set timeout in milliseconds}"
```

`:?` guarantees only that the variable **is set and non-empty**. It **does not** validate that `APP_ENV` belongs to a valid enum or `REQUEST_TIMEOUT_MS` is an integer between 100 and 10000. Another validation layer is needed.

### 4.5. Escaping so container shells read runtime variables

```yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -ec
      - 'printf "runtime user=%s\n" "$$USER"'
```

In Compose YAML, `$$USER` prevents Compose from interpolating `$USER` early; the shell **inside the container** receives `$USER` at execution time. Without escaping, the value could be substituted from the operator's host shell instead of the container environment.

Similarly, `$` characters and quotes inside `.env` follow specific parsing rules. To preserve literal strings containing `$`, check syntax per file format instead of assuming `.env` behaves like a `source`'d shell script.

## 5. Storing Per-Environment Config Files Without Leaking Secrets

### 5.1. Purpose of each file

| File / storage | Should contain | Should NOT contain |
|---|---|---|
| `compose.yaml` | Shared services, networks, volumes, healthchecks, required environment declarations | Real passwords, host-specific values without reason |
| `compose.dev.yaml` | Dev loopback ports, debug tooling, intentional source mounts | Production privileges or real secrets |
| `compose.test.yaml` | Test/CI policies, separate ports, fail-fast/healthchecks | Production data |
| `compose.prod.yaml` | Port restrictions, pinned images, resources, logging, valid secret refs | Literal tokens/passwords; dev-only debug bypasses |
| `config/example.env` | Keys and **mock/non-sensitive** onboarding values | Live credentials |
| `config/dev.env` / `test.env` | Reviewed non-sensitive values | Real passwords, private keys |
| `config/prod.env.example` | Variable names and descriptive placeholders | Current production values |
| Secret store / files outside Git | Per-environment credentials | Contents printed in public `docker compose config` |
| `docs/environments.md` | Exact commands, preflight, verification, stop, rollback | Secrets copy-pasted into examples |
| `docs/configuration-contract.md` | Meaning, types, required/default, owners, validation | Sensitive values |

Per-environment files do not strictly have to use these exact filenames; what matters is **consistent conventions backed by documentation**.

### 5.2. Practical `.gitignore` pattern

```gitignore
# Personal or CI custom files
.env
.env.*
config/*.local.env
config/prod.env

# Local secret files, never committed
secrets/

# Avoid accidentally committing logs/backups
*.log
*.dump
*.backup
```

`config/dev.env` and `config/test.env` in this lab contain **only non-sensitive values**; they can be version-controlled if the team designates them as source of truth. `config/prod.env.example` contains only examples and may also be committed.

**`.gitignore` is not a security control for already-committed files.** If a password was previously committed, adding it to `.gitignore` does not scrub Git history; run secret exposure response and rotation procedures.

### 5.3. Never copy prod secrets into `.env`

Counterexample:

```dotenv
# ANTI-PATTERN — never store real values in the repository
DATABASE_URL=postgresql://prod_admin:plaintext_password@prod-db:5432/app
JWT_SIGNING_KEY=real-secret-key
```

Beyond commit risks, when a sensitive variable is interpolated into `environment:`, the resolved value appears in Docker container metadata and rendered `docker compose config`. Use **Compose secrets**, a secret manager, or an organization-approved provisioning mechanism, while restricting Engine/logging/CI permissions.

### 5.4. Secrets are part of the contract, yet their values stay out of the contract

Documentation example:

```text
Secret logical name: app_db_password
Consumed by: api, migrate
Mount contract: /run/secrets/app_db_password
Source:
  dev: local ignored file, fake data
  test: CI secret provider, ephemeral credential
  prod: approved secret manager / external secret source
Required: yes when DB authentication enabled
Rotation: update DB credential and clients in an approved order
Owner: platform/DB team
Validation: exists + can authenticate; NEVER log content
```

Such a contract tells the app where to read the file and operators who provisions it, **without placing plaintext in docs or Git**.

## 6. Managing Multiple Compose Files and Variable Files in Exact Order

### 6.1. How Compose merges `-f` files

```bash
docker compose \
  -f compose.yaml \
  -f compose.dev.yaml \
  config
```

Compose takes `compose.yaml` as base, then applies changes from `compose.dev.yaml`. **Order matters**: later files can override or append settings per merge rules; not all lists/maps are replaced completely under the same rule.

**Relative paths across Compose files merged with `-f` resolve relative to the first base Compose file**, not relative to each override file's location. This is a common pitfall when placing overrides in a subfolder and mounting the wrong path.

### 6.2. Avoid accidentally loading `compose.override.yaml`

Running simply:

```bash
docker compose up -d
```

causes Compose to automatically load `compose.yaml` and `compose.override.yaml` by default if both exist in the search directory. Conversely, the lab runbook **explicitly names files**:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

so learners know precisely which files participate in the model.

If `COMPOSE_FILE` is set in the shell or `.env`, it can also alter selected files. Explicit `-f` CLI flags reduce ambiguity; still check `docker compose config` and the active context.

### 6.3. What makes a "context-complete" command?

Example for development:

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
```

| Part | Why specify explicitly? |
|---|---|
| `-p env-contract-dev` | Dedicated project name, preventing resource collisions with test |
| `--env-file ./config/dev.env` | Provides dev interpolation values |
| `-f compose.yaml -f compose.dev.yaml` | Specifies base and override in exact order |
| `config --quiet` | Validates rendered model before asking Engine to mutate state |

Run the command from **the lab root directory**. CLI `--env-file ./config/dev.env` resolves relative to **the command's working directory**; bind/secret paths inside merged Compose files resolve relative to **the base file**. Changing cwd or `-f` alters how paths resolve.

### 6.4. Multiple `--env-file` flags and variable override files

Docker Compose V2 supports multiple `--env-file` flags read in order:

```bash
docker compose \
  --env-file ./config/dev.env \
  --env-file ./config/dev.local.env \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet
```

Values in later files override earlier files; **the shell environment still takes higher precedence**. `dev.local.env` in this example is a personal override that must be ignored if it holds private settings.

Never rely on silent multi-file overrides in CI: document exact order, sources, and change owners. If a custom override is unnecessary, **use a single file** to shrink error surface.

### 6.5. Variables interpolate before the model merges

Per the Compose Specification, variable interpolation typically runs **per file prior to merging**, and then configurations merge.

This creates a trap: never expect `environment: VAR=value` in an **override file** to feed backward into `${VAR:?}` in the **base file**. `environment` holds container runtime data, not shell interpolation defaults applied before merge.

A cleaner design passes values via `--env-file`/shell **or** puts literals in the right place in the Compose model. This lab supplies required variables via CLI `--env-file`, while override files set literal `EXPECTED_ENV` so the app detects mismatched environments.

## 7. Writing a Useful Environment Runbook

### 7.1. Runbooks must hold real commands, not vague "run up" reminders

A `docs/environments.md` can follow this outline:

```text
# Environment Guide (versioned alongside code)

## Audience / scope
- Dev: personal Docker Engine, mock data.
- Test: CI/test Docker Engine, reproducible test data.
- Production: authorized users/runners only, never use dev secret files.

## Preflight
- Confirm docker compose version, docker context show, Engine name.
- Check for unexpected APP_ENV/HOST_PORT shell overrides.
- Ensure secret sources match environment and permissions.
- Run docker compose <environment flags> config --quiet.
- Inspect models/ports/mounts/project from reviewed output.

## Start
- Dev: docker compose -p env-contract-dev --env-file ./config/dev.env -f compose.yaml -f compose.dev.yaml up -d
- Test: docker compose -p env-contract-test --env-file ./config/test.env -f compose.yaml -f compose.test.yaml up -d
- Prod: use dedicated approved pipeline/runbook, never run lab commands.

## Verify
- docker compose <same flags> ps
- Query /ready and /config on environment-specific endpoint; never expose secrets.
- Verify named volume/database/healthchecks and project name.

## Diagnose
- docker compose <same flags> logs --since=10m --tail=100 api
- Distinguish interpolation bugs, app config, secret permissions, DB/cache readiness.

## Stop / cleanup
- Dev/test: docker compose <same flags> down (omit -v).
- Prod: only per change/backup procedure; never delete volumes.

## Owner / escalation
- App config: application team.
- Secrets/DB: platform or DB team.
- CI release: release owner.
```

**Note:** `<environment flags>` in the template is a **documentation placeholder**, not a literal CLI parameter. Real guides should write out **complete commands** per environment to avoid typos, or invoke versioned, tested wrapper scripts.

### 7.2. Each environment needs an "operational card"

| Field | Dev | Test | Production |
|---|---|---|---|
| Goal | Fast development/debugging | Reproducible integration/CI | Serve users with change control |
| Docker context | Personal Engine | Dedicated Engine/runner | Approved Engine/cluster |
| Project name | Distinct identifier | Isolated identifier | Pipeline-managed |
| Compose files | Base + dev | Base + test | Reviewed base + prod |
| Env source | Non-secret file + mock secret | CI config + test secret | Config store / secret manager |
| Host ports | Loopback | Loopback or CI internal | Approved gateway/ingress |
| Data | Sample data | Bounded ephemeral/fixture data | Persistent data, backups, migrations |
| Validation | Config + smoke test | Config + tests + assertions | Policy, approval, backup, readiness, rollout |
| Cleanup | `down`, `-v` only when intentionally wiping demo | Per test lifecycle and retention | Never delete volumes arbitrarily |

Guides must explicitly state **"what not to do"**, especially `down -v`, `docker volume rm`, publishing database ports, swapping secrets, or running migrations against production databases.

## 8. Self-Contained Lab: Dev/Test Contract With Two Separate Compose Projects

The lab builds a small system containing:

- `api`: Python 3.12 Alpine, standard library only; validates **variable types and ranges** at startup.
- `cache`: Redis 7.4 Alpine, with healthcheck and named volume.
- Mock secret at `secrets/lab_token.txt`, provisioned exclusively to API via file mount; API **never prints the token**.
- `compose.dev.yaml`: dev host port and `EXPECTED_ENV=dev`.
- `compose.test.yaml`: test host port, `EXPECTED_ENV=test`, and read-only root filesystem.
- Two non-sensitive `--env-file` files with distinct values.
- Two independent Compose projects `env-contract-dev` and `env-contract-test`, yielding separate networks/volumes.

**Goal:** run dev and test concurrently, observe accurate runtime values, prove interpolation keys do not auto-appear inside containers, detect mismatched env files, and clean up the right project without breaking the other.

The lab is strictly for **local development/testing with mock data**. It does not provide production configurations (TLS, Redis auth, secret manager, hardened non-root images, resource policies, or real backups). Never deploy the lab verbatim to production.

### 8.1. Lab directory

```text
env-contract-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.test.yaml
├── .gitignore
├── config/
│   ├── example.env
│   ├── dev.env
│   ├── test.env
│   └── prod.env.example
├── app/
│   └── server.py
└── secrets/
    └── lab_token.txt          # created locally, never committed
```

Create directories in a test workspace:

```bash
mkdir -p config app secrets
printf '%s' 'TRAINING_TOKEN_NOT_FOR_PRODUCTION' > secrets/lab_token.txt
```

In PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path config, app, secrets
Set-Content -Path secrets/lab_token.txt -Value 'TRAINING_TOKEN_NOT_FOR_PRODUCTION' -NoNewline -Encoding Ascii
```

The token file holds mock data only. **Never commit this file**, and never copy production secrets into the lab. On a remote Docker Engine, mount/secret paths behave differently; the lab assumes a local Engine or Docker Desktop supporting matching file paths.

### 8.2. `config/example.env` — onboarding template

```dotenv
# No real credentials in this file.
APP_ENV=dev
HOST_PORT=18080
LOG_LEVEL=INFO
FEATURE_REPORT_ENABLED=false
REQUEST_TIMEOUT_MS=1500
```

The template shows required keys. Learners must consult **the contract table in section 3** to learn types, units, per-environment values, and security policies.

### 8.3. `config/dev.env` — dev values

```dotenv
APP_ENV=dev
HOST_PORT=18080
LOG_LEVEL=DEBUG
FEATURE_REPORT_ENABLED=true
REQUEST_TIMEOUT_MS=1500
```

### 8.4. `config/test.env` — integration test values

```dotenv
APP_ENV=test
HOST_PORT=18081
LOG_LEVEL=WARNING
FEATURE_REPORT_ENABLED=false
REQUEST_TIMEOUT_MS=800
```

Both files hold **non-sensitive variables only**. If in a real project a key is a token or DB password, classify it separately and supply it via appropriate secret management rather than treating lab examples as precedent for committing secrets.

### 8.5. `config/prod.env.example` — reference contract only

```dotenv
# TEMPLATE ONLY: do not use to deploy the lab.
APP_ENV=prod
LOG_LEVEL=INFO
FEATURE_REPORT_ENABLED=false
REQUEST_TIMEOUT_MS=1200

# Prod needs dedicated approved secret sources and gateway.
# Omit HOST_PORT since prod does not necessarily publish the API directly.
```

**Never create a `config/prod.env` holding real production secrets to run the lab.** This file only exemplifies non-sensitive variables production might need; real production configs must be engineered independently with proper permissions, networking, image provenance, backups/migrations, and secret sources.

### 8.6. `.gitignore`

```gitignore
.env
.env.*
config/*.local.env
config/prod.env
secrets/
*.log
*.dump
```

Sample dev/test values may be committed because they carry no secrets. If a team policy forbids committing per-environment files, adjust value distribution and update the runbook accordingly.

### 8.7. `app/server.py` — fail fast if the variable contract is violated

```python
import json
import os
import socket
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def required(name):
    value = os.environ.get(name, "")
    if not value.strip():
        raise ValueError(f"{name} must be non-empty")
    return value


def load_config():
    app_env = required("APP_ENV")
    if app_env not in {"dev", "test", "prod"}:
        raise ValueError("APP_ENV must be dev/test/prod")

    expected_env = required("EXPECTED_ENV")
    if expected_env != app_env:
        raise ValueError(
            f"environment mismatch: APP_ENV={app_env}; "
            f"EXPECTED_ENV={expected_env}"
        )

    log_level = os.environ.get("LOG_LEVEL", "INFO")
    if log_level not in {"DEBUG", "INFO", "WARNING", "ERROR"}:
        raise ValueError("LOG_LEVEL must be DEBUG/INFO/WARNING/ERROR")

    feature_raw = os.environ.get(
        "FEATURE_REPORT_ENABLED", "false"
    )
    if feature_raw not in {"true", "false"}:
        raise ValueError("FEATURE_REPORT_ENABLED must be true/false")

    timeout_raw = required("REQUEST_TIMEOUT_MS")
    try:
        timeout_ms = int(timeout_raw)
    except ValueError as exc:
        raise ValueError(
            "REQUEST_TIMEOUT_MS must be integer"
        ) from exc
    if not 100 <= timeout_ms <= 10000:
        raise ValueError(
            "REQUEST_TIMEOUT_MS must be 100..10000 ms"
        )

    token_file = Path("/run/secrets/lab_token.txt")
    if not token_file.is_file():
        raise ValueError("required token file missing")
    if not token_file.read_bytes():
        raise ValueError("required token file empty")

    return {
        "app_env": app_env,
        "expected_env": expected_env,
        "log_level": log_level,
        "feature_report_enabled": feature_raw == "true",
        "request_timeout_ms": timeout_ms,
        "token_present": True,
    }


try:
    SETTINGS = load_config()
except (ValueError, OSError) as exc:
    # Never log token contents, passwords, or credential-bearing URIs.
    print("[CONFIG_ERROR]", str(exc), file=sys.stderr, flush=True)
    raise SystemExit(2)


def redis_ping():
    # Timeout contract uses milliseconds; convert to seconds for socket.
    timeout_s = SETTINGS["request_timeout_ms"] / 1000.0
    cache_host = os.environ.get("CACHE_HOST", "cache")
    with socket.create_connection((cache_host, 6379), timeout=timeout_s) as s:
        s.settimeout(timeout_s)
        s.sendall(b"*1\r\n$4\r\nPING\r\n")
        result = s.recv(64)
    if not result.startswith(b"+PONG"):
        raise RuntimeError("Redis PING failed")


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = (json.dumps(payload) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/config":
            # Return only variables classified as non-sensitive.
            self.respond(200, SETTINGS)
            return

        if self.path == "/report":
            if not SETTINGS["feature_report_enabled"]:
                self.respond(404, {"error": "feature_disabled"})
            else:
                self.respond(200, {"report": "demo", "app_env": SETTINGS["app_env"]})
            return

        if self.path in ("/ready", "/work"):
            try:
                redis_ping()
            except (OSError, RuntimeError):
                self.respond(503, {"ready": False})
                return
            if self.path == "/ready":
                self.respond(200, {"ready": True})
            else:
                self.respond(
                    200, {"status": "ok", "app_env": SETTINGS["app_env"]}
                )
            return

        self.respond(404, {"error": "not_found"})


print(
    "[START] config loaded for", SETTINGS["app_env"],
    "log_level=", SETTINGS["log_level"], flush=True
)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**How the app enforces the contract:**

- `APP_ENV` accepts only three enum values; `EXPECTED_ENV` is supplied by Compose overrides to catch mismatched config files.
- `LOG_LEVEL` accepts a fixed set, rejecting arbitrary values like `TRACE`.
- `FEATURE_REPORT_ENABLED` accepts only lowercase `true`/`false`; never use `bool("false")` in Python as that evaluates to `True`. `/report` returns 200 in dev and 404 in test to prove the feature flag works functionally.
- `REQUEST_TIMEOUT_MS` must parse as an integer in range 100–10000.
- The secret must exist and be non-empty, yet the API **exposes only `token_present: true`**, never returning its value.
- `/ready` probes Redis over the network; `/config` displays validated **non-sensitive** values.
- On invalid config, the process exits with code `2` so Compose/logs surface the failure instead of running misconfigured.

**Lab limitation:** `REQUEST_TIMEOUT_MS` is validated and converted to seconds for the Redis TCP connect/read timeout; `CACHE_HOST` is assigned by Compose as service hostname `cache`. `LOG_LEVEL` is validated and printed at startup without full log-level filtering. Real apps also need **end-to-end request deadlines**, including retries/backoff and p95/p99 testing, rather than treating one socket timeout as the entire budget.

### 8.8. `compose.yaml` — shared model without embedded environment

```yaml
services:
  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 10s

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    working_dir: /app
    volumes:
      - type: bind
        source: ./app
        target: /app
        read_only: true
        bind:
          create_host_path: false
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV in --env-file}"
      LOG_LEVEL: "${LOG_LEVEL:-INFO}"
      FEATURE_REPORT_ENABLED: "${FEATURE_REPORT_ENABLED:-false}"
      REQUEST_TIMEOUT_MS: "${REQUEST_TIMEOUT_MS:?Set timeout ms}"
      CACHE_HOST: cache
    secrets:
      - lab_token.txt
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=3).close()"
      interval: 5s
      timeout: 4s
      retries: 3
      start_period: 10s

volumes:
  cache_data: {}

secrets:
  lab_token.txt:
    file: ./secrets/lab_token.txt
```

**Notes:**

- Base declares no `ports` for API. Host ports are added in dev/test overrides.
- `APP_ENV` and `REQUEST_TIMEOUT_MS` are required, using `:?` to fail immediately during interpolation if missing.
- `LOG_LEVEL` and `FEATURE_REPORT_ENABLED` have defaults; the app still enforces enum/boolean checks.
- `CACHE_HOST` is set literally to `cache` inside the container, not a variable users must configure manually.
- `HOST_PORT` appears only in override files to open host ports and never enters `os.environ` automatically.
- `EXPECTED_ENV` is **intentionally omitted from base**. Dev/test overrides must supply it; running base alone makes the app fail fast rather than guessing the environment.
- `cache_data` is a **per-Compose-project** named volume, not a shared folder between dev and test.
- `lab_token.txt` is a demo secret file granted only to API, never to Redis.

### 8.9. `compose.dev.yaml`

```yaml
services:
  api:
    environment:
      EXPECTED_ENV: dev
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT for dev}:8000"
```

### 8.10. `compose.test.yaml`

```yaml
services:
  api:
    environment:
      EXPECTED_ENV: test
    read_only: true
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT for test}:8000"
```

Test enables a read-only root filesystem to illustrate how an override can **tighten container execution** without duplicating the entire Compose model. The demo Python server needs no disk writes while serving requests. If a runtime needs a scratch directory, grant a `tmpfs` or volume at that exact path rather than disabling `read_only` carelessly.

**Never** combine `compose.test.yaml` with `APP_ENV=dev`; the app rejects it because `EXPECTED_ENV=test`, making mismatched files/variables obvious even when YAML is valid.

## 9. Practicing Dev: Preflight → Start → Verify → Stop

### 9.1. Verify the right Engine and version

From `env-contract-lab` root:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
```

`docker context show` identifies the target Docker Engine. Never assume two projects run on the same machine if the CLI uses a remote context. When practicing, use only an authorized local/test Engine.

### 9.2. Validate configuration without creating containers

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml \
  -f compose.dev.yaml \
  config --quiet
```

This checks syntax, merging, interpolation, and basic Compose model consistency. It **does not** guarantee secret file permissions, running Redis, or valid app enums.

In **Windows PowerShell**, use a single line to avoid Bash/Zsh `\` continuations:

```powershell
docker compose -p env-contract-dev --env-file ./config/dev.env -f compose.yaml -f compose.dev.yaml config --quiet
```

Inspect the list of variables the model requires:

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --variables
```

Inspect **value sources currently used for interpolation**:

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --environment
```

**Never publicly post `config --environment` or `docker compose config` output if a real project model holds sensitive variables/secrets.** These commands help during investigation yet can expose environment values you do not want leaked in CI logs.

### 9.3. Start dev with the full flag set

```bash
docker compose \
  -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --wait --wait-timeout 90
```

`--wait`/`--wait-timeout` require a supporting Compose version.

In PowerShell, the single-line equivalent is:

```powershell
docker compose -p env-contract-dev --env-file ./config/dev.env -f compose.yaml -f compose.dev.yaml up -d --wait --wait-timeout 90
```

On older CLIs lacking `--wait`, run on Bash/Zsh (or one line without `--wait` in PowerShell):

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml up -d
```

then poll/verify healthchecks with `ps`/`logs` within a time budget. The first run pulls images from the registry if absent.

### 9.4. Verify non-sensitive values

On the local Docker host:

```bash
curl -i http://127.0.0.1:18080/ready
curl -i http://127.0.0.1:18080/config
curl -i http://127.0.0.1:18080/work
curl -i http://127.0.0.1:18080/report
```

`/config` returns JSON similar to:

```json
{
  "app_env": "dev",
  "expected_env": "dev",
  "log_level": "DEBUG",
  "feature_report_enabled": true,
  "request_timeout_ms": 1500,
  "token_present": true
}
```

No real token contents appear in the response. `HOST_PORT` is absent because it was interpolated only into the port mapping and never passed via `environment` into the app.

Inspect containers and network:

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml ps

docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml logs --tail=30 api
```

If using a remote Docker context, `127.0.0.1:18080` is loopback on **the remote Docker host**, not necessarily the machine where you type commands. You can check internally from the API container:

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/config', timeout=4).read().decode())"
```

## 10. Practicing Parallel Test: Separating Project, Port, and Volume

### 10.1. Validate and start the test project

```bash
docker compose \
  -p env-contract-test \
  --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet

docker compose \
  -p env-contract-test \
  --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml \
  up -d --wait --wait-timeout 90
```

Dev and test have **different project names**, **different host ports**, and independent project-scoped `cache_data` named volumes. They can run side by side on one Engine given sufficient CPU/RAM/disk and properly assigned ports.

### 10.2. Compare behavior against the contract

```bash
curl -i http://127.0.0.1:18080/config
curl -i http://127.0.0.1:18081/config
curl -i http://127.0.0.1:18080/report
curl -i http://127.0.0.1:18081/report
```

Expected:

| Value | Dev / port 18080 | Test / port 18081 |
|---|---|---|
| `app_env` | `dev` | `test` |
| `expected_env` | `dev` | `test` |
| `log_level` | `DEBUG` | `WARNING` |
| `feature_report_enabled` | `true` | `false` |
| `request_timeout_ms` | `1500` | `800` |
| `token_present` | `true` | `true` |

The `/report` path shows intentional behavioral differences: dev returns HTTP **200** with a demo report, whereas test returns HTTP **404** `feature_disabled`. This tests feature-flag behavior, not merely JSON config strings.

Both projects use **the same local demo token file** mounted separately into each project's container. This is not a production secret-isolation model; in staging/prod, credential sources must be separated along environment boundaries and policies.

### 10.3. Do not confuse "same service name" with "same database/volume"

Both projects define a service named `cache` and logical volume key `cache_data`, yet Compose resources are typically named by project:

```text
env-contract-dev_cache_data
env-contract-test_cache_data
```

This is an **illustration** of naming; check actual names via `docker volume ls`/`docker volume inspect` on the corresponding Engine.

Separating project names reduces container/network/volume collisions on one Engine. However, if you use **an external database**, an external volume with a fixed `name:`, or the same secret file, project name **does not automatically isolate** data/secrets. Contracts and runbooks must document which external resources are shared vs. isolated.

### 10.4. Stop only test, keeping dev running

```bash
docker compose -p env-contract-test --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml down
```

This acts only on **the selected test project**; it does not stop `env-contract-dev`.

**Do not automatically add `-v`**, since `down -v` can delete the test named volume. Even with test data, ensure deletion is intentional and never touches critical external volumes.

Verify dev is still running:

```bash
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml ps
```

## 11. Testing the Contract: Missing, Empty, Wrong Type, and Mismatched Environment

A contract proves its worth when **a misconfiguration fails clearly**, rather than silently running with another value.

### 11.1. Required variable missing or empty

In a copy of `dev.env` made strictly for this exercise, try editing:

```dotenv
APP_ENV=
HOST_PORT=18080
LOG_LEVEL=DEBUG
FEATURE_REPORT_ENABLED=true
REQUEST_TIMEOUT_MS=1500
```

When running `docker compose ... config --quiet` with the exercise file, `${APP_ENV:?Set APP_ENV ...}` causes Compose to error because `APP_ENV` is empty.

**Never modify shared team/CI config files just to experiment.** Create your own `config/dev.local.env` from the template outside Git, run `config --quiet`, and delete the copy afterward.

### 11.2. Wrong type yet still valid YAML

Example:

```dotenv
APP_ENV=dev
HOST_PORT=18080
LOG_LEVEL=DEBUG
FEATURE_REPORT_ENABLED=true
REQUEST_TIMEOUT_MS=abc
```

`config --quiet` can **succeed**, because `abc` is a valid interpolated string. Yet `app/server.py` tries `int("abc")` and exits with code 2 printing:

```text
[CONFIG_ERROR] REQUEST_TIMEOUT_MS must be integer
```

This is why **at least two validation layers** are needed:

1. Compose: required variables non-missing/non-empty, valid model.
2. Application/CI: types, ranges, enums, and cross-environment constraints.

Do not rely on `config --quiet` as a JSON Schema validator for all application variables.

### 11.3. Mixing `dev.env` with the test override

A semantically wrong configuration:

```bash
docker compose \
  -p env-contract-mismatch \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet
```

This command **can pass**: YAML syntax, `APP_ENV=dev`, and `HOST_PORT=18080` are all valid. Yet if you intentionally run the mismatched stack (after checking for port collisions), the app catches it:

```text
[CONFIG_ERROR] environment mismatch: APP_ENV=dev; EXPECTED_ENV=test
```

**You do not even need to run the broken stack to learn the lesson.** Runbooks and pipelines should run preflight checks asserting the environment ID matches the override file before `up`, rather than waiting for the app to crash.

### 11.4. Silent shell overrides

If the shell has `APP_ENV=prod`, `config/dev.env` containing `APP_ENV=dev` can be overridden during Compose interpolation. In Bash/Zsh, check:

```bash
printenv APP_ENV
printenv HOST_PORT
```

If that is an unwanted override, unset the values from **the current shell** (only when you own that shell session):

```bash
unset APP_ENV HOST_PORT
```

In PowerShell:

```powershell
Get-ChildItem Env:APP_ENV, Env:HOST_PORT -ErrorAction SilentlyContinue
Remove-Item Env:APP_ENV, Env:HOST_PORT -ErrorAction SilentlyContinue
```

Then re-run `config --environment` privately to verify interpolation sources. Never clear variables in a CI runner or production shell without knowing what depends on them; what matters is **locking down config sources** and controlling precedence.

### 11.5. Editing configs does not auto-update running containers

Modifying `config/dev.env` **does not** make a running process update `os.environ`. Container environments are fixed at container **creation**. When the Compose model changes due to new interpolation, `docker compose up -d` recreates the service to apply changes; `docker compose restart` alone does not update environment variables on an existing container.

With file-backed secrets or bind-mounted configs, there is also a distinction between **file contents changing** and **the app reloading them**. The contract should specify which settings require reload, restart, or recreate, verified via runtime endpoints/logs rather than assuming editing a file took effect.

## 12. Production Runbook: Contract First, Secrets Outside Git, Planned Rollback

The lab runs only dev/test, yet contract thinking must cover production.

### 12.1. Additional prerequisites before real deployment

- Docker Engine/context and production project accurately identified.
- Image built/tested, scanned, and pinned by version/digest per policy; never blindly pull `latest`.
- Prod Compose configuration uses only approved variables/secrets compatible with the release.
- Secrets provisioned by scope, never leaked in `docker compose config`, CLI history, or CI logs.
- DB/Redis configured with appropriate authentication, network segmentation, backups, and monitoring.
- Never publish PostgreSQL/Redis to the public host/Internet without explicit justification and controls.
- Adequate budgets for resources, healthchecks, startup dependencies, retries, and graceful shutdown.
- If a release includes migrations, run a planned one-off job/pipeline and verify schemas; never let multiple replicas race to run DDL.
- Defined owners/approvals, change windows, rollback/roll-forward plans, and persistent data guides.

### 12.2. Secret contracts must stay separate from public env values

An **architectural** Compose template, not a runnable lab production file:

```yaml
services:
  api:
    image: registry.example.invalid/team/api:approved-version
    environment:
      APP_ENV: prod
      LOG_LEVEL: INFO
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password

secrets:
  db_password:
    # Secret source must be provisioned through an approved mechanism.
    external: true
```

`external: true` merely declares that Compose references an existing secret resource per platform/runtime capability; **it does not create a vault, ACLs, rotation, or prove a secret source is ready on every local Compose Engine**. Check your specific version/deployment. Never copy this snippet into the lab expecting production secrets to appear automatically.

### 12.3. Approving configuration variable changes

A solid change ticket needs:

| Field | Example |
|---|---|
| Variable | `REQUEST_TIMEOUT_MS` |
| Environment | staging → production |
| Old/new value | 1000 → 1500 ms |
| Reason | Match p99 latency after query optimization |
| Owner | API team |
| Impact | Recreates API; in-flight requests may be interrupted |
| Preflight | Verify type/range, Compose model, image version |
| Verification | Smoke tests, 503 rate, p95/p99 latency, logs |
| Rollback | Reapply old config; confirm no breaking DB schema changes |
| Security | Zero secrets in ticket/logs |

Do not review just a single line in `prod.env`: understand interactions with Compose files, images, migrations, and underlying resources.

### 12.4. Image rollback does not mean state rollback

When a release changes configs and runs database migrations, rolling back the image/Compose file does not revert the data schema. Named volumes retain written data; `docker compose down -v` would wipe that data and **is not rollback**.

Production docs must state clearly:

- Are tested backups/restores available?
- Are migrations expand/contract or backward-incompatible?
- Does the system require downtime or traffic draining?
- Is the old app compatible with the new schema?
- Can secret rotation safely revert to the old credential?
- Who makes the call and who verifies results?

## 13. Automating Documentation and Contract Checks in CI

A useful pipeline layers checks:

```mermaid
flowchart TD
    PR["Pull request changing code / Compose / contract"]
    DOC["Docs & contract review<br/>no secrets"]
    DEV["Render dev model<br/>config --quiet"]
    TEST["Render test model<br/>config --quiet"]
    VAL["Check allowed values<br/>type/range/required/env identity"]
    RUN["Up isolated test project<br/>health + smoke tests"]
    CLEAN["Down test project<br/>keep or clean data per policy"]
    APPROVE["Release approval<br/>prod runbook"]
    PR --> DOC --> DEV --> TEST --> VAL --> RUN --> CLEAN --> APPROVE
```

### 13.1. Simple CI preflight commands

```bash
docker compose -p env-contract-dev \
  --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  config --quiet

docker compose -p env-contract-test \
  --env-file ./config/test.env \
  -f compose.yaml -f compose.test.yaml \
  config --quiet
```

If CI adds a parser/contract-validator script, it should also check enums, types, ranges, host port uniqueness, and secret policies. `config --quiet` does not enforce all business constraints on its own.

### 13.2. Acceptance checks per environment

| Condition | Verification |
|---|---|
| Files merged in right order | Explicit `-f` command and resolved model inspection |
| Required variables populated | `${VAR:?message}` and `config --quiet` |
| Valid enums, booleans, integers | Fail-fast in app or CI validator |
| No mismatched env/override | `APP_ENV == EXPECTED_ENV` |
| Zero secret leaks | Code review, secret scanning, endpoint/log contracts |
| Services reach each other in network | `/ready` and `/work` smoke tests |
| Dev/test avoid host port collisions | Distinct `HOST_PORT` or no host publish in CI |
| Named volumes safe from accidental deletion | Clear project names, cleanup policies |
| Config changes actually applied | Verify runtime `/config`, logs, container creation |
| Production uses no demo secrets | Dedicated release/secret source policies |

### 13.3. Config drift: three sources to compare

When an environment misbehaves, distinguish:

1. **Desired contract:** reviewed docs and values in Git/parameter store.
2. **Resolved Compose model:** `docker compose config` output after shell env, `--env-file`, and `-f`.
3. **Actual runtime:** environment/mounts/secrets/health currently on the container, which might belong to an older release.

Common drift: Git switched to `LOG_LEVEL=INFO`, yet the container was never recreated and still runs `DEBUG`. Conversely, a shell override can make the resolved model diverge from `dev.env` even though both look valid.

Compare service config hashes, image digests, container creation timestamps, and runtime endpoints; **never publicly post full environments when secrets exist**.

## 14. Troubleshooting Multi-Environment Issues

| Symptom | Possible cause | Action |
|---|---|---|
| Compose warns variable is unset | Forgot `--env-file` or misspelled key | Use `${VAR:?}` on required keys; check source file |
| `config --quiet` passes yet API exits 2 | Invalid type/enum/range | Read `logs api`; fix contract values |
| App reports `APP_ENV=dev` with test override | Mismatched env/override files | Verify `-f`, `--env-file`, shell overrides |
| `--env-file` leaves `HOST_PORT` out of `os.environ` | CLI file only drives interpolation | Declare `environment:` when the app needs the variable |
| Service `env_file` does not change host port | Confused container env with Compose interpolation | Pick right source and interpolation phase |
| `config/dev.env` ignored | Wrong working directory or CLI path | Run from project root with exact path |
| Bind mount reads wrong file | Paths in multi-`-f` resolve from base file | Check `-f` order and resolved paths |
| `compose.override.yaml` applied unexpectedly | Ran `docker compose up` without specifying files | Use explicit `-f`; inspect config |
| Dev and test collide on port 18080 | Host ports not separated | Set distinct `HOST_PORT`; preflight ports |
| DB/cache data "vanishes" after switching project | New named volume created per project name | Inspect old Engine/project/volume; do not delete data |
| Different project names hit same external DB | Shared external endpoint/credentials | Document external resources; protect data |
| File-backed secret unreadable | UID/GID/mode and bind behavior | Check permissions/secret mechanism; never print token |
| Password changed in file yet DB rejects auth | Server-side DB credential not rotated | Run DB + client rotation workflow; never delete volume |
| `docker compose restart` ignores new ENV | Container env fixed at creation | Controlled apply/recreate; verify runtime |
| `config --environment` leaks sensitive data in CI logs | Secret variables used for interpolation | Use secrets, log redaction, and access restrictions |
| Dev starts fine yet test stays unhealthy | Read-only rootfs or different config breaks app | Check logs/health, writable paths, env |
| Production pulls different image despite same Compose | Mutable tags or unpinned image sources | Version/digest pinning and release manifest |
| Someone runs `down -v` and loses test data | Unclear cleanup policy | Document stop/backup runbook; avoid `-v` by default |
| Missing new variable on release | Contract/docs not updated alongside code | Require review + CI validation across all envs |
| `APP_ENV` collides with system shell variable | Shell overrides env file | Check `config --environment` privately; lock variable sources |

### 14.1. Non-destructive investigation command set

```bash
docker context show
docker compose version
docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml ps -a

docker compose -p env-contract-dev --env-file ./config/dev.env \
  -f compose.yaml -f compose.dev.yaml logs --tail=100 api
```

When suspecting runtime diverges from the model, combine `docker inspect` with the real container ID; remember metadata environments **can hold sensitive values**, so never paste raw output into public tickets.

### 14.2. Rapid diagnostic triage flow

```mermaid
flowchart TD
    X["Environment misbehaves"]
    C{"Compose config --quiet passes?"}
    ENV["Missing key / interpolation / merge / path"]
    APP{"App startup / health passes?"}
    TYPE["Type, enum, env identity,<br/>secret permissions, dependency"]
    RUN{"Runtime values match contract?"}
    DRIFT["Shell override, old container,<br/>recreate, wrong Engine/project"]
    EXT{"External DB/secret/port right?"}
    EXTFIX["Check network, secret source,<br/>data ownership, and external resources"]
    OK["Re-check /ready, /config, /work<br/>and runbook"]
    X --> C
    C -->|"No"| ENV --> OK
    C -->|"Yes"| APP
    APP -->|"No"| TYPE --> OK
    APP -->|"Yes"| RUN
    RUN -->|"No"| DRIFT --> OK
    RUN -->|"Yes"| EXT
    EXT -->|"No"| EXTFIX --> OK
    EXT -->|"Yes"| OK
```

The diagram reminds you that **configuration errors** and **runtime errors** sit at different layers: `config --quiet` checks only the initial portion and is insufficient to declare a stack production-ready.

## 15. Checklist Before Handing Off a Compose Environment

1. **Dedicated runbook** for dev/test/staging/prod or an explicit difference matrix.
2. **Variable contract** covering name, meaning, type, range, unit, required/default, and allowed values.
3. **Documented sources and owners** for every variable; distinguish CLI interpolation, container runtime, build-time, and secret files.
4. **Non-sensitive `example.env`** for onboarding without requesting production files.
5. **Use `${VAR:?message}`** for variables that must not be missing/empty.
6. **Type/bounds validation** in the app or CI; Compose does not enforce enums itself.
7. **Per-environment value rules**, preventing `DEBUG=true` in production.
8. **Explicit `-f` order** and working directory.
9. **Explicit `--env-file`** instead of relying on implicit `.env`.
10. **Check for shell overrides** because they can beat file values.
11. **Do not confuse CLI `--env-file` with service `env_file`.**
12. **Grant secrets per service**, never storing real passwords in Git/examples.
13. **Never log secret contents** or render full environments publicly.
14. **Accurate project/context/Engine identifiers**, avoiding hitting production accidentally.
15. **Separate host ports and networks/volumes** between dev/test when running concurrently.
16. **Document shared external resources**; project names do not isolate external DBs.
17. **Healthchecks and smoke tests** verifying the app received accurate runtime values.
18. **Document which configs require reload/recreate** and how rollback works.
19. **Backup/migration policy** for stateful databases, never using `down -v` to fix broken configs.
20. **CI validates every environment** whenever Compose, env contracts, or app behavior change.
21. **Production enforces approved image pinning/secret manager/access control**, never running lab setups.
22. **Docs and configs share release versions**, with reviewers/owners and escalation paths.
23. **Clean up the lab per project**, never running host/volume-wide prunes carelessly.
24. **Document remediation when validation fails**, rather than removing required checks just to force startup.

## 16. Self-Check Exercises

### Question 1 — Why is `example.env` insufficient?

A repository has `.env.example` containing `REQUEST_TIMEOUT_MS=5000` without describing units or bounds. Is the contract complete?

**Answer:** No. Units (ms vs. seconds), type, valid range, required/default, source/owner, sensitivity, and verification steps are still needed. One sample value cannot replace operational metadata.

### Question 2 — Does `--env-file` automatically inject `HOST_PORT` into the API?

`config/dev.env` contains `HOST_PORT=18080`, and Compose uses it in `ports` without listing `HOST_PORT` in `environment`. Is Python `os.environ.get("HOST_PORT")` guaranteed to receive `18080`?

**Answer:** No. CLI `--env-file` supplies interpolation values; only `environment`/service `env_file` or other runtime mechanisms inject keys into containers.

### Question 3 — Precedence between shell and `--env-file`

`dev.env` sets `APP_ENV=dev`, while the shell sets `APP_ENV=test`. When Compose interpolates `${APP_ENV}`, which source usually wins?

**Answer:** The shell environment takes higher precedence than CLI `--env-file` during interpolation. Clear unintended overrides or lock down config sources per the runbook.

### Question 4 — Distinguishing `:-` and `-`

If `LOG_LEVEL=` is set to empty, what does `${LOG_LEVEL:-INFO}` yield versus `${LOG_LEVEL-INFO}`?

**Answer:** `:-` uses default `INFO` when unset **or empty**; `-` uses the default only when **unset**, preserving empty strings when set to empty.

### Question 5 — Required variable with invalid enum

`APP_ENV=stgae` is a non-empty string. Will `${APP_ENV:?required}` raise an error?

**Answer:** Not solely for the enum typo. `:?` checks missing/empty, unaware of `dev/test/prod`. App/CI must validate allowed values.

### Question 6 — Mixing `dev.env` and test override

With `--env-file config/dev.env -f compose.yaml -f compose.test.yaml`, can `config --quiet` succeed? Why does the lab app fail?

**Answer:** It can pass syntax checks. The override sets `EXPECTED_ENV=test` while the env file sets `APP_ENV=dev`; the app validates equality and exits 2.

### Question 7 — Host port conflict between two projects

Two Compose projects have distinct names yet both publish `127.0.0.1:18080` on one Docker Engine. Does project name resolve the port conflict?

**Answer:** No. Host ports are a shared Engine/host resource; use distinct ports or an appropriate gateway/routing architecture.

### Question 8 — Named volume "lost" when changing project

You run `-p env-contract-dev`, then switch to `-p env-contract-new` and see Redis is empty. Is old data definitely deleted?

**Answer:** No. Compose normally creates a separate named volume per project name. Inspect volumes/Engine first; never run `down -v` as a misguided fix.

### Question 9 — What does `env_file` supply?

A service defines `env_file: ./config/app.env`. What is that file primarily for?

**Answer:** It loads key/value pairs into the service's **container environment**. CLI `--env-file` primarily drives Compose interpolation; both mechanisms differ in scope and precedence.

### Question 10 — Why is the test root filesystem read-only?

`compose.test.yaml` sets `read_only: true`. The app needs to write `/tmp/upload.bin`, causing test to stay unhealthy. Should `read_only` simply be deleted?

**Answer:** Do not rush to remove it. Identify temporary vs. persistent writes and grant a `tmpfs` or volume at the right path with proper permissions. Test caught an app filesystem assumption; fix the write requirement cleanly.

### Question 11 — Edited `.env` yet ran `docker compose restart`

You edit `LOG_LEVEL` in the env file and run only `docker compose restart api`. Is Python guaranteed to receive the new value?

**Answer:** No. Container environment is set at container creation; restart normally keeps old metadata. Apply/recreate appropriately and inspect runtime.

### Question 12 — Secrets in the contract

A contract records the full `JWT_SIGNING_KEY=actual-long-secret` so CI can copy it easily. Is that right?

**Answer:** No. Contracts should record logical name, source/provisioning method, scope, validation, and owner; **never record real secrets**. CI pulls values from an approved secret store.

### Question 13 — Should `config --environment` be posted publicly?

A CI job prints full `docker compose config --environment` into public logs for debugging. Is that safe?

**Answer:** Not by default. Output can contain sensitive variable values. Restrict access, redact, or avoid feeding sensitive sources into interpolation.

### Question 14 — `-f` file merge order

Are `docker compose -f compose.yaml -f compose.dev.yaml config` and `-f compose.dev.yaml -f compose.yaml` always equivalent?

**Answer:** No. Merging is ordered, later files override earlier ones, and relative paths resolve from the first base file. Runbooks must state the exact order.

### Question 15 — Why does production need its own runbook?

The dev/test lab already has healthchecks, Redis, and a demo secret. Can setting `APP_ENV=prod` deploy production right away?

**Answer:** No. Changing one string does not provide TLS, separate credentials, access controls, backups, image pinning, observability, rollouts, migrations, or approvals. Production requires an independently verified model and policy.

### Question 16 — When a project must change a default

A previously optional variable defaulted to `DEBUG=true`, and now production must always enforce `false`. What needs updating?

**Answer:** Update the contract (required/default/allowed per environment), env templates, Compose interpolation/runtime logic, runbooks, tests, CI, and rollout plans. Never edit one env line assuming running containers picked it up.

### Question 17 — Checking configuration drift

Git records `LOG_LEVEL=INFO`, yet `/config` on the app returns `DEBUG`. In what order should you investigate?

**Answer:** Verify Engine/project, shell overrides, `--env-file`/`-f` used, rendered model, whether the container was recreated, and finally app runtime. Never share raw container env when secrets exist.

### Question 18 — Can cleaning up a test environment delete production data?

Someone runs `docker compose -p env-contract-test down -v` on an Engine also hosting a separate production project. Is it guaranteed safe?

**Answer:** No absolute guarantee comes solely from project names. `-v` can delete named volumes of the test project and test data; if external/shared resources exist or the operator picked the wrong context/project, risk is far higher. Use regular `down`, inspect mounts/external resources, and back up before intentional deletion.

---

## References

- [Docker Docs — Environment variables in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/)
- [Docker Docs — Variable interpolation: --env-file, precedence, required/default syntax](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Docs — Compose Specification: interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Docs — Container environment and service env_file](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Docs — Environment variables precedence in containers](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Docs — Best practices for environment variables](https://docs.docker.com/compose/how-tos/environment-variables/best-practices/)
- [Docker Docs — Merge Compose files and relative path rules](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/)
- [Docker Docs — docker compose config: --quiet, --variables, --environment](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — Compose top-level and predefined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/)
- [Docker Docs — Compose CLI: -p, -f, --env-file](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Docs — Using secrets with Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/)
- [Docker Docs — Networking and per-project service discovery](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Volumes and persistent data](https://docs.docker.com/engine/storage/volumes/)
- [Docker Docs — Control startup order using service_healthy](https://docs.docker.com/compose/how-tos/startup-order/)

**Key Takeaway:** managing multiple environments is more than having three different `.env` files. Maintain **a runbook with complete commands** and **a contract for every variable** specifying type, unit, required/default, allowed values, source, owner, and sensitivity. Distinguish CLI `--env-file` from service `env_file`, check shell precedence, merge `-f` in the exact order, and use `${VAR:?}` for required values. Even after `config --quiet`, validate enums/ranges and live runtime behavior. Isolate projects/ports/volumes for dev and test, keep secrets out of Git, document production/rollback workflows, and **never use `down -v` to fix misconfigurations**.
