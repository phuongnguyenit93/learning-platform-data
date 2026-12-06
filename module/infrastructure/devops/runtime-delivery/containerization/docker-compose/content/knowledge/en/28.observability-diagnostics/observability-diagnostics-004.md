# Reading Effective Configuration and Inspecting Environment Variables for Investigation

In the **Observability and Diagnostics** chapter, a common mistake when operating Docker Compose is reading a line in `compose.yaml` and concluding "the application definitely received this value." In reality, **declared values**, **values computed by Compose after merging files and interpolation**, and **values seen by the running process inside the container** can differ. Differences arise from shell environment variables, `.env`, `--env-file`, service-level `env_file`, `-f` override layers, Dockerfile `ENV`, `docker compose run -e`, and whether the container has been recreated after configuration changes.

For example, an operator changes `LOG_LEVEL=warn` in `.env` and runs `docker compose restart api`, yet still sees debug logs. The issue may not be in the framework at all: **restarting an existing container does not re-inject a new environment**. Or an operator sees `FEATURE_FLAG=true` inside the container even though `compose.debug.yaml` no longer mentions it: that variable might still be inherited from `env_file` or another config layer. Sometimes `docker compose config` prints one value, while the running service still uses an older value because it has not been recreated.

This lesson walks through a systematic investigation workflow:

1. **Identify the exact Compose files, project, profile, and variable sources used in the command.**
2. **Read the effective configuration** using `docker compose config` and appropriate flags.
3. **Distinguish variables used for Compose interpolation** from variables actually injected into the container.
4. **Cross-check against runtime** via `docker compose ps`, `exec`, `inspect`, logs, and application endpoints.
5. **Apply changes using the proper lifecycle**, avoiding confusing `restart` with `up`/recreate.
6. **Keep secrets safe:** never dump full environments, passwords, tokens, secret files, or configs containing sensitive values into public logs/issues.

The hands-on lab uses **Python API + PostgreSQL** in Docker Compose, with a service network, named volume, file-backed secret, healthcheck, `.env` file, API `env_file`, and an optional override. The primary goal is to observe **configuration values passing through each layer**, not to build a complex monitoring system.

## 1. Three Layers of "Truth" to Distinguish

~~~mermaid
flowchart TD
    A["Configuration sources<br/>shell, .env, --env-file,<br/>compose.yaml, -f override, env_file"]
    B["Effective configuration<br/>docker compose config"]
    C["Created container<br/>Docker Engine Config.Env / HostConfig"]
    D["Running process<br/>os.environ / printenv / logs"]
    E["Application behavior<br/>HTTP responses, DB connection, healthcheck"]
    A -->|"interpolation + merge + normalization"| B
    B -->|"up / create / recreate"| C
    C -->|"process startup"| D
    D --> E
    F["Source file change"] -.-> A
    F -.->|"Does not automatically alter env<br/>of running container"| C
    B --> Q{"Does evidence across layers match?"}
    C --> Q
    D --> Q
    E --> Q
~~~

| Layer | Inspection Tool | Question Answered | What It Does Not Prove |
| --- | --- | --- | --- |
| **Source** | Inspect expected values from shell, `.env`, `env_file`, and authorized Compose files | Where is the value supplied from? | Whether Compose actually selected that value. |
| **Effective configuration** | `docker compose -f ... config` | What Compose model is computed when **running this command**? | Whether existing containers have been recreated with the new model. |
| **Container runtime** | `docker compose ps`, `docker inspect` | Which container exists, with what image, mounts, networks, and environment at creation time? | Whether the application actually reads/uses all those values. |
| **Process** | `docker compose exec api ...`, safe logs | Which values can a command/process inside the container see? | Whether a temporary subprocess override matches the main process's values. |
| **Behavior** | HTTP, healthchecks, smoke/integration tests | How does the application actually respond or use dependencies? | That the whole config is right based on one successful request. |

**Rule:** `config` is evidence of the **desired model at command invocation time**, whereas `exec`/`inspect` is evidence of the **currently existing container**. A mismatch does not automatically mean Docker Compose is broken; you may be looking at two different points in time, two projects, or two sets of files.

## 2. Start with the Right Project and Right Set of Compose Files

A very basic command:

~~~bash
docker compose config
~~~

It reads the Compose files selected by the current context, performs interpolation/merging, and prints the normalized effective model as supported by your CLI version. When a project spans multiple environments, **explicitly specify and keep consistent** the file set during investigation:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config
docker compose -f compose.yaml -f compose.debug.yaml ps -a
docker compose -f compose.yaml -f compose.debug.yaml logs --tail=50 api
~~~

**Do not compare** the output of `docker compose -f compose.yaml -f compose.debug.yaml config` against a container started by `docker compose up -d` without checking whether the second command used the exact same files.

Factors that cause you to look at the wrong project:

| Factor | Example | Impact |
| --- | --- | --- |
| Order of `-f` files | `-f compose.yaml -f compose.debug.yaml` | Later files supplement/override according to field-specific rules. |
| `COMPOSE_FILE` | Environment variable selecting files | Can make a command without `-f` use an unexpected set of files. |
| Project name | `-p test_a`, top-level `name:` | Creates separate containers, networks, and volumes. |
| Working / project directory | Current directory, `--project-directory` | Can affect file discovery, relative paths, and `.env` source. |
| Profile | `--profile test` | Enables optional services that do not run by default. |
| Shell variables | `LOG_LEVEL=trace` | Can override interpolated values from `.env`. |
| Env source | `--env-file ./config/ci.env` | Selects a different interpolation source than the default environment. |
| Docker context | `docker context show` | May control a different Engine than the machine you think you are inspecting. |

With multi-file Compose setups, relative paths in mounts and `env_file` are typically resolved relative to the **project directory/base file** under `-f` merging rules; do not assume every relative path resolves relative to the override file's directory. When in doubt, inspect the normalized `source`/`path` in `docker compose config`.

### Commands for Reading the Effective Model

~~~bash
docker compose config -q
docker compose config
docker compose config --services
docker compose config --profiles
docker compose config --format json
~~~

- `-q`/`--quiet`: validates the model with Compose's checker, normally without printing the full content.
- `config`: displays services, ports, volumes, networks, environment, and resolved values.
- `--services`: lists service names in the model.
- `--profiles`: views profiles declared by the model.
- `--format json`: structured representation, convenient for CI assertions when supported by your version.

**Warning:** `config` and JSON outputs can contain sensitive values if you put passwords/tokens into `environment` or interpolation sources. Share only **scrubbed/redacted** versions; never copy raw output into tickets, group chats, or public artifacts.

### Checking Why Interpolation Produced a Given Value

On Docker Compose versions that support them:

~~~bash
docker compose config --environment
docker compose config --variables
docker compose config --no-interpolate
docker compose config --no-env-resolution
~~~

| Option | Observation Angle | Notes |
| --- | --- | --- |
| `--environment` | Input environment variables used for **Compose interpolation** | Not the full container environment; may contain secrets, so control output carefully. |
| `--variables` | Variables referenced/interpolated by the model and related info | Not a list of every runtime variable or image variable. |
| `--no-interpolate` | Skips variable interpolation; useful for seeing `${NAME}` placeholders | Output may not match the actual runtime model. |
| `--no-env-resolution` | Skips resolving service `env_file` contents during rendering | Does not remove the env file's runtime effect at container startup. |
| `--format json` | Output parseable by a JSON parser | Verify CLI version and avoid printing sensitive data. |

Supported options vary by Docker Compose CLI version; check `docker compose version` and `docker compose config --help` on your actual runner. If an option is unsupported, **do not assume interpolation or `env_file` features do not exist**; use observations suited to your CLI.

## 3. Distinguishing the Two Most Confused Concepts: Interpolation vs. Runtime Environment

### 3.1. `.env` Is Typically the Source for **Compose Interpolation**

Example `.env`:

~~~dotenv
API_PORT=8080
APP_MODE=development
LOG_LEVEL=info
~~~

Example Compose:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Compose uses `API_PORT` to construct the port binding, and uses `APP_MODE` and `LOG_LEVEL` to compute values under `services.api.environment`. **Not every variable written in `.env` is automatically passed into the container.**

If you add:

~~~dotenv
UNUSED_LOCAL_HINT=only-for-cli
~~~

without referencing `UNUSED_LOCAL_HINT` in Compose or providing it via another runtime environment source, the application **will not automatically receive** this variable merely because it is present in `.env`.

### 3.2. A Service's `env_file` Is an Environment Source **for the Container**

~~~yaml
services:
  api:
    env_file:
      - ./env/api.env
~~~

`./env/api.env` holds key-value pairs intended to be passed into the service's container environment. This is a **service attribute**, distinct from the `.env` file automatically used for CLI interpolation.

Two files might have similar names or even point to the exact same path, yet **their roles remain distinct**:

| Source | Selected By | Primary Role |
| --- | --- | --- |
| Shell environment | Terminal/process invoking Compose | Supplies interpolation values per CLI precedence. |
| Compose `.env` | CLI variable discovery/reading mechanism | Input for substituting `${VARIABLE}`. |
| `docker compose --env-file FILE` | Compose CLI option | Selects CLI interpolation source file; does not automatically replace service `env_file`. |
| `services.api.env_file` | Service attribute in YAML | Injects key-value pairs into the environment when creating that service's container. |
| `services.api.environment` | Service attribute | Sets/overrides runtime variables; may contain interpolation expressions. |
| Dockerfile `ENV` | Image build | Image defaults, which Compose can override. |
| `docker compose run -e` | One-off container command | Overrides environment for **that specific `run` container**. |
| `docker compose exec -e` | Command running inside an existing container | Overrides only for **the new `exec` process**, not the main process's environment. |

### 3.3. Precedence Must Be Understood Stage by Stage

**Stage A — Selecting values to interpolate `${NAME}`:**

- Shell variables can override same-named values in `.env`/`--env-file`.
- `.env` or `--env-file` provides values when no higher-precedence shell variable applies.
- Expressions like `${NAME:-default}` use the Compose fallback if the variable is unset or empty per `:-` rules.
- If multiple `--env-file` paths are supported and used, understand source order and verify output; never assume from a filename that "production always wins."

**Stage B — Building the actual service environment:**

- `services.<service>.environment` takes precedence over the service's `env_file` for matching keys, including specific semantics for empty/undefined values.
- When multiple `env_file` entries are listed, file order matters; later files can override earlier ones.
- Image `ENV` variables serve as lower-precedence defaults under values explicitly supplied by Compose.
- `docker compose run -e KEY=value` overrides only the one-off container created by that command; it does not modify a running API container.
- Not every variable displayed by `docker compose config --environment` will appear inside the service container.

**Counterexample:** The shell has `FEATURE_FLAG=true`, yet YAML neither references `${FEATURE_FLAG}` nor defines `FEATURE_FLAG` via `env_file`/`environment`: that shell value **does not automatically spill into the container**. Conversely, a service `env_file` containing `FEATURE_FLAG=true` can still inject the variable even if `.env` lacks that key.

## 4. Choose the Observation Method Based on the Question Being Investigated

| Question | Preferred Tool | Evidence to Look For |
| --- | --- | --- |
| Which services does Compose intend to run? | `docker compose config --services` | Names like `api`, `db`, and profiled services. |
| What did Compose compute `LOG_LEVEL` to? | `docker compose config` | `services.api.environment.LOG_LEVEL` in the final model. |
| Where did the interpolated variable come from? | `config --environment` + authorized check of shell/`.env` | Whether a shell override or another file source exists. |
| Was `env_file` applied to the service? | `config`/`config --no-env-resolution` | Keys resolved after reading the env file. |
| Which project does the running API belong to? | `docker compose ps -a` and inspect labels | ID/service/project, status, and creation time. |
| Which `LOG_LEVEL` does a new API process see? | `docker compose exec api printenv LOG_LEVEL` | Value present in the exec'd container environment. |
| Is the API actually using the variable? | HTTP endpoint / allowlisted application logs | Whether behavior changes with the value. |
| Where is the API port published? | `config`, `docker compose port api 8000`, inspect | Actual host IP and published port. |
| Does DB healthy mean SQL auth works? | Healthcheck + separate SQL integration test | `pg_isready` checks readiness only, not SQL auth. |
| Why did YAML edits leave runtime unchanged? | Compare config/inspect; check `restart` vs `up` | Container has not been recreated with the new config. |

When reading `inspect` on a real system, extract only non-sensitive fields and values. **`docker inspect` can display sensitive environment variables**; diagnostic tools do not mask passwords for you.

## 5. Reproducible Lab: Python API + PostgreSQL + Three Variable Sources

The lab includes all components of a realistic Compose stack:

- **`db`:** PostgreSQL 16 on network `backend`, with `pg_isready` healthcheck, named volume `db_data`, and file-backed secret.
- **`api`:** Python HTTP server on container port `8000`, with a healthcheck and TCP check to `db:5432`.
- **`.env`:** **Compose interpolation** source for host port, mode, log level, and release label.
- **`env/api.env`:** **API service** environment file, deliberately containing a few values differing from `.env` to demonstrate precedence.
- **`compose.yaml`:** Combines sources with `environment`, `env_file`, mounts, network, and secret.
- **`compose.debug.yaml`:** Optional override demonstrating multi-file merging and that omitted keys are not automatically deleted.
- **`/info` endpoint:** Returns only a **non-sensitive allowlisted set** of variables to compare the model against the running process.

**The lab does not execute SQL queries or PostgreSQL password authentication from the API.** The API only tests TCP connectivity to `db:5432`. The secret is provisioned exclusively for the DB, matching least-privilege requirements for the example. If extending the API to run SQL statements, provision a separate API credential and a real SQL driver.

### 5.1. Structure

~~~text
effective-config-lab/
├── compose.yaml
├── compose.debug.yaml
├── .env
├── env/
│   └── api.env
├── api/
│   └── server.py
└── secrets/
    └── db_password.txt
~~~

Create all directories and files above before running. `secrets/db_password.txt` should hold a **lab-only, strong, single-line, non-empty password**; never use production credentials. Add `secrets/` to `.gitignore` and never print secret contents while debugging.

The commands below assume you are in the **lab root directory**. If using a remote Docker context, host bind mount paths belong to the daemon machine, not the controller machine; verify your actual environment.

### 5.2. Interpolation Source `.env`

~~~dotenv
API_PORT=8080
APP_MODE=development
LOG_LEVEL=info
RELEASE_LABEL=lab-v1
~~~

These variables can be used by the Compose CLI to resolve `${API_PORT:-8080}`, `${APP_MODE:-development}`, `${LOG_LEVEL:-info}`, and `${RELEASE_LABEL:-local}`.

**Do not assume all four variables are automatically passed into the container.** In the lab, `APP_MODE`, `LOG_LEVEL`, and `RELEASE_LABEL` are passed via `services.api.environment`; `API_PORT` is used only in `ports` and **is not declared in the API's environment**.

### 5.3. Service Environment File `env/api.env`

~~~dotenv
APP_MODE=from-service-env-file
LOG_LEVEL=debug
FEATURE_FLAG=true
LEGACY_ENDPOINT=http://legacy.invalid:9090
CUSTOM_NOTE=from-api-env-file
~~~

Here, `APP_MODE` and `LOG_LEVEL` **intentionally collide** with keys set in YAML `environment`. Expected results:

- Final `APP_MODE`: `development`, resolved from `.env` interpolation and applied to the container via service `environment`.
- Final `LOG_LEVEL`: `info`, similarly.
- `FEATURE_FLAG`: `true`, kept from `env_file` because Compose YAML does not redefine it.
- `LEGACY_ENDPOINT`: `http://legacy.invalid:9090`, kept from `env_file`.
- `CUSTOM_NOTE`: `from-api-env-file`, kept from `env_file`.

**This is non-sensitive demo data.** In real applications, `LEGACY_ENDPOINT` could be a sensitive internal URL and `env_file` could hold tokens; never expose all values by default during observability.

### 5.4. Python API `api/server.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


# Allow observing only non-sensitive demo variables.
SAFE_KEYS = (
    "APP_MODE",
    "LOG_LEVEL",
    "FEATURE_FLAG",
    "LEGACY_ENDPOINT",
    "CUSTOM_NOTE",
    "RELEASE_LABEL",
    "DB_HOST",
    "DB_PORT",
)


def db_tcp_reachable():
    host = os.environ.get("DB_HOST", "db")
    port = int(os.environ.get("DB_PORT", "5432"))
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def json_response(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path

        if route == "/health":
            ready = db_tcp_reachable()
            self.json_response(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if route == "/info":
            self.json_response(
                200,
                {
                    "environment_allowlist": {
                        key: os.environ.get(key, "(unset)")
                        for key in SAFE_KEYS
                    },
                    "db_tcp_reachable": db_tcp_reachable(),
                },
            )
            return

        self.json_response(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API listening on container port 8000", flush=True)
    server.serve_forever()
~~~

The API returns only keys listed in `SAFE_KEYS`. **Never return `dict(os.environ)` or print all of `os.environ`** in a real API: it may contain tokens, passwords, cloud credentials, and other internal secrets.

`/health` and `db_tcp_reachable` only open a TCP connection to PostgreSQL. A `true` result does not prove valid SQL username/password, table permissions, migrations, or schema. This keeps the lab focused on **effective configuration** rather than turning it into a database test.

### 5.5. Complete `compose.yaml`

~~~yaml
name: effective-config-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    env_file:
      - ./env/api.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
      RELEASE_LABEL: "${RELEASE_LABEL:-local}"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/server.py:/app/server.py:ro
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      db:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

In the DB healthcheck, `$$POSTGRES_USER` is escaped by Compose into `$POSTGRES_USER` so **the shell running inside the container** expands it. Using a single `$` directly in Compose YAML causes Compose to try interpolating from the host beforehand. Do not confuse variables meant for the healthcheck shell with variables read by the Python app.

### Role Separation Verification Table

| Config Source | Field in YAML | Lab Default Value | Where Used |
| --- | --- | --- | --- |
| `.env: API_PORT` | `api.ports` | `8080` | **Host port**, does not automatically become container variable `API_PORT`. |
| `.env: APP_MODE` | `api.environment.APP_MODE` | `development` | API runtime; overrides `APP_MODE` in `env/api.env`. |
| `.env: LOG_LEVEL` | `api.environment.LOG_LEVEL` | `info` | API runtime; overrides `LOG_LEVEL=debug` from service env file. |
| `.env: RELEASE_LABEL` | `api.environment.RELEASE_LABEL` | `lab-v1` | API runtime because it is explicitly referenced. |
| `env/api.env: FEATURE_FLAG` | `api.env_file` | `true` | API runtime, no matching override key. |
| `env/api.env: LEGACY_ENDPOINT` | `api.env_file` | `http://legacy.invalid:9090` | API runtime, retained unless removed or overridden. |
| `env/api.env: CUSTOM_NOTE` | `api.env_file` | `from-api-env-file` | API runtime. |
| `DB_HOST/DB_PORT` | `api.environment` | `db`/`5432` | TCP connection from API to DB over Docker network. |
| Secret file | `secrets.db_password.file` | Operator-provided content | DB reads via `/run/secrets/db_password`; API is not granted the secret. |
| Docker image | `image: python:3.12-alpine` | Python runtime in container | Independent of Python installed on the host. |

**Key takeaway:** One file may **supply interpolation data**, another may **inject values directly into the container**, and `environment` can **override key by key**. Know which key is consumed at which stage.

## 6. Preflight: Verify Sources Before Launching Containers

From the lab directory, using a POSIX shell:

~~~bash
test -f ./compose.yaml
test -f ./api/server.py
test -f ./env/api.env
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

`test` returns a non-zero exit code if a condition fails; in an interactive shell, it **does not automatically stop subsequent commands you type**. In CI/scripts, check exit codes at each step or use `set -e` appropriately to avoid running `up` with missing files.

With PowerShell, check:

~~~powershell
Test-Path -LiteralPath .\api\server.py -PathType Leaf
Test-Path -LiteralPath .\env\api.env -PathType Leaf
Test-Path -LiteralPath .\secrets\db_password.txt -PathType Leaf
(Get-Item -LiteralPath .\secrets\db_password.txt).Length -gt 0
docker compose config -q
~~~

`Test-Path` returns `True/False` without halting a script on its own. To fail CI, check the result/`$LASTEXITCODE` explicitly.

**Never run `cat secrets/db_password.txt`** to verify a password. File existence/non-emptiness does not prove the password is valid, and there is no reason to print plaintext secrets to terminals or shared artifacts.

### How to Read `config` Before `up`

Run:

~~~bash
docker compose config
~~~

Under `services.api.environment` in the output, expect values **equivalent to**:

~~~yaml
environment:
  APP_MODE: development
  LOG_LEVEL: info
  RELEASE_LABEL: lab-v1
  DB_HOST: db
  DB_PORT: "5432"
  FEATURE_FLAG: "true"
  LEGACY_ENDPOINT: http://legacy.invalid:9090
  CUSTOM_NOTE: from-api-env-file
~~~

This is an **illustrative excerpt**. Docker Compose may sort keys, normalize ports and paths, format values differently, or preserve `env_file` structure depending on CLI version and flags. Confirm the **meaning of each value**, not exact line ordering.

In some CLI versions, `config` resolves service `env_file` entries into the service's `environment` by default. When comparing, use `--no-env-resolution` where supported. **Never treat `--no-env-resolution` output as proof that keys from `env_file` are absent when the container actually runs.**

### Inspecting Interpolation Inputs

~~~bash
docker compose config --environment
~~~

Look for the `API_PORT`, `APP_MODE`, `LOG_LEVEL`, and `RELEASE_LABEL` values used when Compose built the model. If a shell environment variable overrides `LOG_LEVEL`, the output may differ from `.env`. However, **do not use this command to publish real env sources**, because output can include values that need protection.

## 7. Start and Cross-Check Results Against the Process

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=60 db
docker compose logs --tail=60 api
~~~

On Compose CLIs supporting `--wait`, the command waits for running/healthy state; on older CLIs, use `docker compose up -d db api` and inspect `ps`/`logs`. PostgreSQL uses a named volume: initial startup may take extra time before becoming healthy.

From the host:

~~~bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/info
docker compose port api 8000
~~~

When successful, `/info` is expected to return JSON like:

~~~json
{
  "environment_allowlist": {
    "APP_MODE": "development",
    "LOG_LEVEL": "info",
    "FEATURE_FLAG": "true",
    "LEGACY_ENDPOINT": "http://legacy.invalid:9090",
    "CUSTOM_NOTE": "from-api-env-file",
    "RELEASE_LABEL": "lab-v1",
    "DB_HOST": "db",
    "DB_PORT": "5432"
  },
  "db_tcp_reachable": true
}
~~~

This applies when **the shell is not overriding interpolated variables** and the API was created from the lab model. If `curl` returns something else, do not edit source code immediately: first check `docker compose config`, `docker compose ps -q api`, and runtime values.

### Safely Checking a Group of Variables via `exec`

~~~bash
docker compose exec api printenv APP_MODE
docker compose exec api printenv LOG_LEVEL
docker compose exec api printenv FEATURE_FLAG
docker compose exec api printenv RELEASE_LABEL
docker compose exec api printenv DB_HOST
~~~

Do not run `printenv` with no arguments on a real container unless you have audited which keys are injected. Passwords, tokens, admin endpoints, or connection strings may sit in the environment.

If you do not want to depend on `printenv` being installed in the image:

~~~bash
docker compose exec api python -c "import os; print(os.environ.get('LOG_LEVEL', '(unset)'))"
~~~

**The two kinds of evidence complement each other**: `/info` shows what the application code read on an allowlist, while `exec ... printenv LOG_LEVEL` confirms what a new process inside the container sees. If you pass `exec -e LOG_LEVEL=...`, the result reflects only the overridden exec process, not what the main server received.

## 8. Intentionally Overriding a Shell Variable to Distinguish Interpolation Sources

Suppose `.env` has `LOG_LEVEL=info`. On a POSIX terminal, run only:

~~~bash
LOG_LEVEL=trace docker compose config
~~~

In this invocation, Compose typically uses **the shell command's `LOG_LEVEL=trace`** for interpolation:

~~~yaml
environment:
  LOG_LEVEL: trace
~~~

This is an illustrative excerpt. `.env` was not modified: the shell value won for **this interpolation pass**. If you subsequently run `docker compose config` in a terminal without the override, the model reverts to `LOG_LEVEL=info`.

With PowerShell:

~~~powershell
$env:LOG_LEVEL = "trace"
docker compose config
Remove-Item Env:\LOG_LEVEL
~~~

This example assumes there was no pre-existing shell `LOG_LEVEL` value to preserve. If your workstation already had a value, **save and restore the old value** instead of deleting session environment variables carelessly.

### Running with a Different Interpolation Env File

A real project might run:

~~~bash
docker compose --env-file ./config/staging.env config
~~~

Here the interpolation source is chosen by the CLI and given path; shell variables can still take higher precedence than values inside the file. This is a **syntax example**, not a file pre-created in the lab—do not run it before actually creating `./config/staging.env`.

**Key point:** The CLI `--env-file` **does not automatically replace** `services.api.env_file: ./env/api.env`. One serves CLI interpolation, while the other supplies service runtime variables, unless the Compose model intentionally shares or specifies otherwise.

## 9. Editing `.env` Then Only Running `restart`: New Model, Old Container

This is the single most common diagnostic scenario.

### Step A — Create the Container with `LOG_LEVEL=info`

Initially:

~~~dotenv
# .env
LOG_LEVEL=info
~~~

Check:

~~~bash
docker compose config
docker compose exec api printenv LOG_LEVEL
~~~

Expect both the model and the existing container to show `info`.

### Step B — Edit the Interpolation File

Change in `.env`:

~~~dotenv
LOG_LEVEL=warn
~~~

Then:

~~~bash
docker compose config
~~~

The desired model now has `LOG_LEVEL=warn` unless the shell overrides it. However, the **running** container still holds `info` because its environment was assigned at creation time.

### Step C — Run Only `restart`

~~~bash
docker compose restart api
docker compose exec api printenv LOG_LEVEL
~~~

Expect the container to **still have `LOG_LEVEL=info`**: `restart` restarts the existing process/container without rebuilding the container environment from the new Compose config. `docker compose config` and `exec` now **explainably disagree**.

### Step D — Apply the New Configuration

~~~bash
docker compose up -d api
docker compose exec api printenv LOG_LEVEL
curl http://127.0.0.1:8080/info
~~~

Once Compose detects that the service config changed, `up` adjusts or recreates the container to supply the new environment. If it still does not change, check Docker context, project, `-f` set, shell variables, logs, and container ID. You can use `docker compose up -d --force-recreate api` in the **lab** to force recreation during investigation, but avoid using it indiscriminately in environments handling live transactions.

**Do not treat `restart` as a "reload YAML" command.** Changing `ports`, `environment`, `volumes`, `networks`, or resource limits generally requires `up`/recreate. Changing a bind-mounted source file follows a separate lifecycle: the file changes immediately, yet the application must reload/restart its process if the code lacks a watcher.

### Check Container ID Before and After

~~~bash
docker compose ps -q api
~~~

Record the ID before and after `up`. If the ID changed, Compose replaced the container; if the ID stayed the same, do not assume every change took effect. Cross-check `docker compose config`, safe runtime environment checks, and relevant `docker inspect` fields.

## 10. Changing Service `env_file`: What Is Inherited?

In the lab, `env/api.env` contains:

~~~dotenv
FEATURE_FLAG=true
LEGACY_ENDPOINT=http://legacy.invalid:9090
CUSTOM_NOTE=from-api-env-file
~~~

When `services.api.environment` in YAML **does not** re-declare these three keys, they can still appear inside the container via `env_file`. Try changing:

~~~dotenv
FEATURE_FLAG=false
~~~

in `env/api.env` and check:

~~~bash
docker compose config
docker compose exec api printenv FEATURE_FLAG
~~~

If the model updated to `false` yet the container still sees `true`, the cause mirrors `.env`: **the current container was created before the file edit**. Run `docker compose up -d api` so Compose applies the change, then re-verify.

### Simply Omitting a Variable from `environment` Does Not Always Remove It

Suppose you put `FEATURE_FLAG` in `env_file` and the override file omits the variable. **Not re-declaring** a variable does not mean deleting it.

Similarly, if the base Compose file sets:

~~~yaml
environment:
  DEBUG_MODE: "true"
~~~

and the override writes only:

~~~yaml
environment:
  APP_MODE: production
~~~

mappings merge by key; `DEBUG_MODE` can remain present. The lesson is to **inspect the fully merged model**, not only the final override file.

### Empty Values, Value-less Keys, and Unset

Distinguish:

~~~yaml
environment:
  FEATURE_FLAG: ""
~~~

~~~yaml
environment:
  FEATURE_FLAG:
~~~

~~~yaml
environment:
  FEATURE_FLAG: !reset null
~~~

- `""` is an **empty string**. Code sees the variable present with an empty value.
- A key with no value can pull from the environment or be unset depending on source and representation; **do not treat it as an absolute delete command** in all cases.
- `!reset null` is a custom Compose YAML tag supported on compatible CLI versions to drop/reset an inherited value during merge; not every YAML parser understands it.
- On Compose versions supporting it, `!override` replaces an entire mapping or list instead of merging; carefully review required keys and verify output.

**To verify a variable is truly absent**, check both the final model and a fresh container:

~~~bash
docker compose exec api sh -c 'if printenv FEATURE_FLAG >/dev/null; then echo present; else echo absent; fi'
~~~

In another lesson or environment, you can use Python:

~~~bash
docker compose exec api python -c "import os; print('present' if 'FEATURE_FLAG' in os.environ else 'absent')"
~~~

Do not use `[ -z "$FEATURE_FLAG" ]` as conclusive proof a variable is absent: it also evaluates true when the variable is **present but empty**.

## 11. Adding `compose.debug.yaml` to Observe Multi-Layer Merging

Create the **lab** override file:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "debug"
      LOG_LEVEL: "trace"
      FEATURE_FLAG: "false"
    ports:
      - "127.0.0.1:8081:8000"
~~~

Command to inspect the model:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config -q
docker compose -f compose.yaml -f compose.debug.yaml config
~~~

Look for:

- `APP_MODE=debug`: later override replaces earlier value.
- `LOG_LEVEL=trace`: later override replaces earlier value.
- `FEATURE_FLAG=false`: `environment` wins over `env_file` for the matching key.
- `LEGACY_ENDPOINT` and `CUSTOM_NOTE`: **still present** because the override did not remove them.
- **Both host ports** `8080` and `8081` can appear together: Compose `ports` merge by key identity, so a new port with a different `published` value does not replace the old port.
- `DB_HOST=db` and `DB_PORT=5432` remain present even though the debug file did not mention them.

### Normalized Output Example

~~~yaml
services:
  api:
    environment:
      APP_MODE: debug
      LOG_LEVEL: trace
      FEATURE_FLAG: "false"
      LEGACY_ENDPOINT: http://legacy.invalid:9090
      CUSTOM_NOTE: from-api-env-file
      RELEASE_LABEL: lab-v1
      DB_HOST: db
      DB_PORT: "5432"
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 8000
        published: "8081"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

This is an **equivalent excerpt, not verbatim output**. Ordering and normalization format may vary by CLI. In particular, volume and network names may include the project prefix.

**Never run `up` right away if the final model retains a disallowed port or variable.** The `config` step is your chance to catch errors before deployment.

### Runtime Commands Must Use the Same Set of Files

If you choose to run the lab with the override:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml up -d --wait db api
docker compose -f compose.yaml -f compose.debug.yaml ps -a
docker compose -f compose.yaml -f compose.debug.yaml exec api printenv APP_MODE
docker compose -f compose.yaml -f compose.debug.yaml exec api printenv FEATURE_FLAG
~~~

Do not run bare `docker compose exec api ...` if project or file selection could differ. In a single-project lab with identical default files, it might still hit the right container, but **that is not an assumption to carry into CI or multi-project environments**.

### Why Omitting `ports` in an Override Does Not Close the Old Host Port

Compose merge is not a simple "later file replaces the whole service." For `ports`, mappings with different keys are **retained and added**. For service `volumes`, merging keys off the mount target; for `environment`, merging occurs per key. To remove or replace an entire list, keep the base file minimal or use custom tags like `!reset`/`!override` on supported CLIs and verify with `config`.

A `config` output showing an old host port is **proof the model is not clean yet**; do not wait until the container publishes it to discover the mistake.

## 12. Distinguishing `exec -e`, `run -e`, and the Running Service's Environment

Three operations frequently misused when debugging:

| Command | Where the Variable Is Set | Changes the Running Main API Process? |
| --- | --- | --- |
| `docker compose exec -e LOG_LEVEL=trace api ...` | **New** process started by `exec` inside the existing container | **No.** |
| `docker compose run --rm -e LOG_LEVEL=trace api ...` | **One-off container** created by `run` | **No.** |
| Edit Compose YAML then `docker compose up -d api` | Config used to create/recreate the service container | Can change the environment of the **new API process** after recreate. |

### Testing `exec -e`

~~~bash
docker compose exec -e LOG_LEVEL=temporary api printenv LOG_LEVEL
docker compose exec api printenv LOG_LEVEL
curl http://127.0.0.1:8080/info
~~~

The first command prints `temporary`, yet the second command and the API endpoint still see the true value of the created container. This proves `exec -e` **does not alter the running Python server's environment**. Looking only at the first line and concluding "trace logging is enabled on the API" leads to a false diagnosis.

### Testing `run -e` for a One-Off Container

~~~bash
docker compose run --rm --no-deps -e LOG_LEVEL=one-off \
  api python -c "import os; print(os.environ.get('LOG_LEVEL'))"
~~~

This creates a **separate container** from the `api` service config, runs a short command, and removes the container afterward. `--no-deps` prevents Compose from starting dependencies during the test run without changing the networks, volumes, or environment declared for the run container. Because it only prints a variable, no database is needed.

The long-running API container **is not updated** by `run -e`. When checking state, distinguish the ID/name of a one-off `run` container from the `up` service container.

**Never use `run -e PASSWORD=...` to supply real secrets without proper output and command-history protection.** The lab uses only the demo variable `LOG_LEVEL`.

## 13. Safely Inspecting Image Defaults and Container Environments

A Docker image can declare `ENV` in its Dockerfile, and an entrypoint can inject extra environment variables for child processes. When Compose does not override them, image `ENV` values serve as container defaults.

Illustrative example (not the lab Dockerfile):

~~~dockerfile
FROM python:3.12-alpine
ENV APP_MODE=image-default
CMD ["python", "-m", "http.server", "8000"]
~~~

If Compose sets `APP_MODE: staging` for the service, the container environment at creation uses `staging` instead of `image-default`. If Compose omits the key, the image default applies. A shell/entrypoint script can also run `export APP_MODE=...` before launching the app, creating differences from the initial `ENV` recorded in container metadata.

Therefore:

- **`docker image inspect`** shows image-level default `ENV` (avoid exposing sensitive contents).
- **`docker container inspect`** shows the environment attached when Docker created the container (also sensitive).
- **`docker compose exec api printenv KEY`** shows the environment of a process exec'd into the container.
- **Allowlisted logs/endpoints** show which values the application actually reads and uses.

### Matching the Exact Container ID

~~~bash
docker compose ps -q api
docker compose ps -a
~~~

With the actual container ID:

~~~bash
docker container inspect <API_CONTAINER_ID>
~~~

Look at `Config.Env`, `Config.Image`, `HostConfig.PortBindings`, `NetworkSettings.Networks`, `Mounts`, and container state. **Never copy raw inspect output to public places**; `Config.Env` may hold tokens/passwords, and mount paths or internal networks can also be sensitive.

To check a **non-sensitive** variable like `LOG_LEVEL`, the allowlisted command `docker compose exec api printenv LOG_LEVEL` is typically safer and faster than dumping all of `Config.Env`. If an app uses non-environment configuration (config files, CLI flags, secret files), verify **that source** rather than assuming every setting lives in `printenv`.

## 14. Secret Files Are a Different Configuration Source from Environment Variables

The lab uses:

~~~yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Here:

- `POSTGRES_PASSWORD_FILE` is a **path string** in the environment, not the password itself.
- `db_password` is provided by Compose to `db` as a file at the secret target.
- The official PostgreSQL image entrypoint knows how to read `POSTGRES_PASSWORD_FILE` during initialization per image convention.
- Service `api` **is not granted the DB secret** in the lab, because it only uses a TCP probe.
- `docker compose config` can display the source path of the secret file; it **does not necessarily reveal the content**, though the path itself can still be sensitive metadata.

**Never use:**

~~~bash
docker compose exec db cat /run/secrets/db_password
~~~

as a routine diagnostic step. Instead, when checking the file at runtime, verify only presence/readability **without printing its contents**, and restrict who may `exec` into the database.

A non-leaking check example:

~~~bash
docker compose exec db sh -c 'test -s /run/secrets/db_password && echo secret-file-present'
~~~

This confirms only that the file is non-empty from the shell process's view, not whether the current password matches a PostgreSQL role already initialized in the named volume.

### Changing a Secret File Does Not Update Database Credentials

Once PostgreSQL has initialized a cluster inside `db_data`, editing `secrets/db_password.txt` does not automatically update the `labuser` role password stored inside the database. At that stage, the image's `POSTGRES_PASSWORD_FILE` applies primarily during initialization; rotating passwords on a running cluster requires SQL or proper admin procedures.

This is a classic case of **changing a configuration source while persistent state remains unchanged**. Never delete a named volume to "make a secret take effect" on a DB holding data you need to keep.

## 15. How Logs and Healthchecks Supplement Variable Checks

After confirming runtime variables, continue with:

~~~bash
docker compose ps -a
docker compose logs --tail=80 api
docker compose logs --tail=80 db
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/info
~~~

Each check answers a different question:

| Check | What Does It Prove? | Caveat |
| --- | --- | --- |
| `ps -a` | Container running/exited/unhealthy, service name, and ports | Does not prove `APP_MODE`/`LOG_LEVEL` are used by the app. |
| `logs api` | Whether the API process started, Python or bind errors | Real apps' logs may contain sensitive data. |
| `logs db` | PostgreSQL initialization, health/connection errors | Do not print passwords; do not share unreviewed logs. |
| `/health` | API can return HTTP 200/503 based on TCP to DB | Does not replace SQL login tests. |
| `/info` | Which allowlisted variables the Python code read | Suitable for demos only; never expose debug endpoints publicly in production. |
| `docker compose exec api printenv KEY` | Runtime value of a specific key | Key might be a secret; select carefully. |

An error like "API is healthy yet `LOG_LEVEL` didn't change" cannot be fixed by adding `depends_on`: dependency readiness does not control when a new environment is injected into a container. Conversely, `LOG_LEVEL` being right while API fails to connect to DB may point to network/hostname/port or PostgreSQL readiness; keep the layers separate.

### Healthchecks and Startup Dependencies

The lab declares:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

This makes Compose wait for DB to become healthy when starting the API, yet **does not automatically retry subsequent failed requests**. PostgreSQL's healthcheck uses `pg_isready` to detect connection readiness, **not full user/password/schema validation**. To verify real DB integration, use a SQL client with deliberately scoped credentials.

## 16. A Repeatable Investigation Workflow

Follow the sequence **configuration → container → process → behavior**:

~~~mermaid
flowchart TD
    S["Record symptom<br/>expected vs. actual value"]
    C["Identify -f, -p, profile,<br/>Docker context, --env-file"]
    M["docker compose config<br/>merged/interpolated values"]
    Q{"Is model right?"}
    F["Check shell, .env, env_file,<br/>environment, file order"]
    R["docker compose ps -q<br/>container ID / created state"]
    E["exec printenv KEY<br/>non-sensitive keys only"]
    Z{"Does runtime match model?"}
    U["Planned up -d/recreate<br/>not just restart"]
    H["Endpoints/health/logs<br/>expected behavior?"]
    T["Save redacted evidence<br/>and conclude root cause"]
    S --> C --> M --> Q
    Q -->|"No"| F --> M
    Q -->|"Yes"| R --> E --> Z
    Z -->|"No"| U --> R
    Z -->|"Yes"| H --> T
~~~

### Step-by-Step Checklist

1. **Confirm the symptom:** which key is wrong, expected vs. observed value, and whether the running service process actually uses that key.
2. **Target the right scope:** `docker context show`, `-p`, project `name`, `-f` list, and profiles.
3. **Check the right variable sources:** shell, `.env`/`--env-file`, `services.env_file`, `services.environment`, image `ENV`; never expose secrets.
4. **Render the model:** `docker compose config`. If the model is wrong, **do not enter the container yet**; fix the sources/merge first.
5. **Identify the live container:** `ps -q`, status, recreate time, image, and mounts.
6. **Check authorized runtime keys:** `exec printenv KEY`; distinguish `exec -e`/`run -e` from the main service environment.
7. **If stale, reapply configuration:** `up -d` with the right arguments/intent and verify recreation. Never delete DB data.
8. **If runtime matches yet app misbehaves:** inspect config-loading code, framework defaults, config files, CLI flags, secret mounts, or application caches.
9. **Evaluate behavior:** HTTP responses, redacted logs, healthchecks, integration tests.
10. **Record an evidence-backed conclusion:** note commands and sources used while redacting tokens/passwords; avoid vague notes like "fixed by restarting."

A good conclusion looks like:

> `compose.yaml` uses `LOG_LEVEL: "${LOG_LEVEL:-info}"`. The runner shell exported `LOG_LEVEL=trace`, so `docker compose config` rendered `trace`. The container created in an earlier run still held `info` without being recreated. After confirming the source and running `up -d api` with the matching project/files, both `exec printenv LOG_LEVEL` and the demo endpoint returned `trace`.

This identifies **the source, the mismatched layer, the action, and the verification**, which is far better than "fixed env."

## 17. Common Failure Scenarios

| Symptom | Likely Cause | Check / Inspection Point |
| --- | --- | --- |
| `.env` has `LOG_LEVEL=info` yet `config` outputs `trace` | Shell exports `LOG_LEVEL=trace` or another interpolation source is active | Check shell and safe `config --environment`. |
| `config` is right yet `exec` still returns the old value | Container was not recreated after the edit | `ps -q api`, `up -d api`, re-check. |
| `restart api` does not update environment | Restarted the old container | Use `up` to apply the new Compose model. |
| Variable is in `.env` yet absent inside container | Not referenced/declared for runtime | Check service `environment`/`env_file`. |
| Variable from `env/api.env` remains though omitted in override | Service `env_file` still supplies the key | Check merged model and `env_file` source. |
| Both `environment` and `env_file` define `APP_MODE` | `environment` overrides `env_file` per key | Check `config`, inspect the right layer. |
| `FEATURE_FLAG=""` yet code treats variable as "present" | Empty string differs from absent key | Check key membership in `os.environ`. |
| `config --no-env-resolution` hides values | Explicitly instructed not to resolve `env_file` | Use standard `config` or check runtime. |
| `config --environment` shows key yet `exec` lacks it | Key is used only for interpolation, not passed into container | Check where the key is referenced in YAML. |
| `exec -e LOG_LEVEL=x` prints `x` yet API stays unchanged | Overrides only the `exec` process | Do not confuse with the main process; use `up` to update service env. |
| `run -e` test works yet `up` service stays unchanged | Independent one-off container | Inspect the live service container. |
| `compose.debug.yaml` adds host port 8081 yet 8080 persists | Compose merges `ports` lists | Check full `config.ports`, drop inherited port deliberately. |
| API container belongs to a different project than the file being viewed | Wrong `-p`/`COMPOSE_FILE`/context | Specify full args; inspect container labels/names. |
| Fixed `DB_HOST=db` yet API still fails | Stale container or wrong network/DNS/DB readiness | `config` → `exec` → `ps`/logs/health. |
| Container has right `ENV` yet app uses default | Code/framework ignores key or overrides via CLI/config file | Inspect app config precedence/safe logs, not only `printenv`. |
| Debug logs stay on despite `LOG_LEVEL=warn` | App logger ignores var or reads only at startup | Check app startup/config; reload/restart properly. |
| New PostgreSQL password file yet auth fails | DB role password already initialized in old volume | Follow SQL rotation procedure; do not delete the volume. |
| `config` leaked credentials in CI logs | Printed full rendered environment/inputs | Never log raw config; use redaction and restricted access. |
| Edited bind-mounted file yet app did not reload | Runtime has no watcher or process was not restarted | Verify file inside container and app command. |
| Database healthy yet API reports auth fail | `pg_isready` does not test application SQL credentials | Run a dedicated SQL/auth check. |
| `docker compose config -q` PASS yet host port is occupied | Config is valid while another host process holds the port | `ps`, logs, Engine error, pick an available host port. |

### Diagnosing the Wrong Layer Wastes Time

When `LOG_LEVEL` is wrong, changing networks or adding `ports` rarely helps. When the API cannot resolve `db`, editing `.env` will not help if network membership is broken. When DB auth fails due to an old password in a named volume, `docker compose down --volumes` can wipe data and **mask the cause** rather than providing a durable fix.

Fix **the exact layer** where checks first diverge from expectations.

## 18. Security When Inspecting Environments and Sharing Evidence

**Environments are not secure secret stores by default.** In practice they often hold API keys, passwords, tokens, DSNs, internal headers, and system identifiers. Diagnostic tools can easily expose them by accident.

### Do Not

~~~bash
# Do not send raw output of these into public logs/tickets:
docker compose config
docker compose config --environment
docker compose exec api env
docker container inspect <CONTAINER_ID>
~~~

These four commands **are not forbidden to use**, yet their output can contain sensitive data. Run them only within authorized access boundaries and never stream raw output into public logging systems. `docker compose config` remains extremely useful for investigation, provided you enforce **output discipline**.

### Do

- Select specific **non-sensitive** keys when running `exec`, such as `APP_MODE`, `LOG_LEVEL`, `DB_HOST`, `DB_PORT`.
- For sensitive keys, confirm **existence, readability, and source** without printing values; never embed secrets into app error messages.
- Collect configs in controlled environments; share **redacted models** and key names rather than raw passwords/tokens.
- Avoid enabling shell tracing `set -x` around commands that could place credentials into arguments.
- Never dump all of `os.environ` in an HTTP debug endpoint; the lab uses `SAFE_KEYS` and any such endpoint must be disabled or protected in real systems.
- Never let CI logs store connection strings containing usernames/passwords or raw `docker inspect`.
- With a secret manager, follow organizational access/rotation policies; do not copy secrets into `.env` merely for debugging convenience.
- Re-evaluate "non-sensitive" variables before publishing: internal hostnames, legacy URLs, environment names, and versions may be metadata worth protecting.
- If a secret has already been exposed, trigger revocation/rotation and incident response; deleting one log line rarely removes all copies.

### What Should an Investigation Report Contain?

~~~text
Service: api
Project: effective-config-lab
Compose inputs: compose.yaml, .env (any shell override? yes/no)
Expected LOG_LEVEL: warn
Rendered LOG_LEVEL: warn
Running container LOG_LEVEL: info
Observed app behavior: still using info
Cause: not recreated after editing .env
Action: docker compose up -d api
Result: new container / runtime LOG_LEVEL=warn
Secrets: values omitted; verified file/grants only
~~~

This information is enough for a teammate to reproduce **why the discrepancy happened** without needing to see the DB password.

## 19. CI: Checking the Final Model Before Creating Containers

In a pipeline, validate the computed configuration for the exact file set, profiles, and env sources:

~~~bash
docker compose -f compose.yaml config -q
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --format json
~~~

**Never run `config --format json` and upload raw output if the environment contains secrets.** For non-sensitive keys, CI JSON parsers can verify:

- `services.api.environment.APP_MODE` is in an allowlisted set.
- `services.api.environment.DB_HOST` equals service name `db`.
- `services.api.environment.DB_PORT` equals internal port `5432`.
- `services.db.ports` is absent when DB serves containers only.
- `services.api.ports` binds only allowed host IPs.
- `db.secrets` and volumes are declared within the right scope.
- `FEATURE_FLAG` or `LEGACY_ENDPOINT` are absent when disallowed in production.
- The model does not inadvertently retain ports/mounts from another override file.

**Note:** Config validation is **necessary but not sufficient**. CI must still bring up containers, run healthchecks, and test behavior/credentials as appropriate. If the runner's shell sets different variables than a laptop, `config` reflects the runner environment; run checks on the runner rather than relying solely on files rendered on a laptop.

### Illustrative POSIX Script with Fail-Fast Guards

~~~sh
#!/bin/sh
set -eu

docker compose -f compose.yaml config -q

# Read an allowlist of non-sensitive variables after the API is created.
docker compose -f compose.yaml up -d --wait db api
docker compose -f compose.yaml exec -T api python -c \
  'import os; assert os.environ.get("DB_HOST") == "db"'

# Cleanup must match data-retention needs for volumes.
docker compose -f compose.yaml down
~~~

This is only an **illustrative environment check step**, not a complete production CI pipeline. If an assertion or `up` fails under `set -e`, the trailing `down` **may not execute**. Real pipelines need cleanup in `finally`/trap/job teardown, preserve the test exit code, and scope project names and volumes cleanly. Never use `down --volumes` by default when data must be kept.

### Do Not Treat "No Secrets in Config" as "No Need to Protect Config"

Some file-based secret strategies display only the target path in `config`, yet may still expose host paths, secret names, or internal topology. Other services might place tokens in `environment`. Treat `config` and `inspect` outputs as **potentially sensitive artifacts**, applying redaction and proper access controls.

## 20. Practice Exercises

**Exercise 1 — Three observation layers.** Explain the difference between a value in `.env`, a value from `docker compose config`, and a value returned by `docker compose exec api printenv LOG_LEVEL`. When can the three values disagree?

**Exercise 2 — Build the lab.** Create `compose.yaml`, `.env`, `env/api.env`, `api/server.py`, and the secret file. Run `config -q`, `up -d --wait db api`, and fetch `/info`. Document the source of every key in `environment_allowlist`.

**Exercise 3 — Interpolation-only variable.** `API_PORT=8080` in `.env` sets the host port. Why can `docker compose exec api printenv API_PORT` report the key absent? Which command verifies the actual published port?

**Exercise 4 — Overridden keys.** `APP_MODE` and `LOG_LEVEL` exist in both `env/api.env` and `services.api.environment`. Predict the final values and verify precedence using `config` and `exec`.

**Exercise 5 — Retained keys from `env_file`.** Why do `FEATURE_FLAG=true` and `LEGACY_ENDPOINT` remain even though `services.api.environment` omits them? What happens when an override changes only `APP_MODE`?

**Exercise 6 — Shell precedence.** Run `LOG_LEVEL=trace docker compose config` in a POSIX shell or equivalent in PowerShell. Why can the result differ from `LOG_LEVEL=info` in `.env` without editing any file?

**Exercise 7 — Inspecting interpolation inputs.** Compare `docker compose config --environment` with `docker compose exec api printenv LOG_LEVEL`. Do they serve the same purpose? Why must you not dump full output into CI logs?

**Exercise 8 — Skipping interpolation.** Run `docker compose config --no-interpolate` on a supported version. Locate `${APP_MODE:-development}` and `${API_PORT:-8080}`, and explain why this output is not the final model used to run the app.

**Exercise 9 — Skipping `env_file` resolution.** Compare `docker compose config` against `--no-env-resolution`. Does `FEATURE_FLAG` not being expanded in that output prove the container will not receive it?

**Exercise 10 — Restart does not apply new environments.** Change `LOG_LEVEL=info` to `LOG_LEVEL=warn` in `.env`. Run `config`, `restart api`, and `exec`. Record the discrepancy and apply it properly with `up -d api`.

**Exercise 11 — Recreate and IDs.** Record the API container ID before and after changing a key in Compose and running `up -d api`. When does the ID change? Why is an identical ID insufficient proof that all new settings took effect?

**Exercise 12 — Multi-file override.** Create `compose.debug.yaml` per the lab. Run `-f compose.yaml -f compose.debug.yaml config`. Explain why both host ports `8080` and `8081` can coexist and why `LEGACY_ENDPOINT` remains.

**Exercise 13 — `exec -e`.** Run `docker compose exec -e LOG_LEVEL=temporary api printenv LOG_LEVEL` and then query `/info`. Why does the endpoint not switch to `temporary`?

**Exercise 14 — `run -e`.** Launch a one-off container with `docker compose run --rm --no-deps -e LOG_LEVEL=one-off ...`. Compare against the running service container. Why is a one-off run not a way to update a long-running API's environment?

**Exercise 15 — Empty vs. absent.** Compare `FEATURE_FLAG: ""`, a key with no value, and `!reset null` where supported. Write a Python check distinguishing an absent key from a key present with an empty string.

**Exercise 16 — Secrets outside plaintext environment.** In the lab, what does `POSTGRES_PASSWORD_FILE` contain? Why must you not run full `printenv` or `cat /run/secrets/db_password` to share debug output? What happens if you edit the secret file on an already initialized `PGDATA`?

**Exercise 17 — Wrong project.** Someone runs `up` with `-p staging` and then investigates using `docker compose ps` without `-p`. What signs reveal they are viewing containers from another project?

**Exercise 18 — Image `ENV`.** Given an image with `ENV APP_MODE=image-default`. If Compose sets `APP_MODE=production`, what does the container process see? If the app entrypoint overrides the variable itself, which layer do you inspect?

**Exercise 19 — Right runtime, wrong app behavior.** `exec printenv LOG_LEVEL` returns `warn`, yet app logs remain verbose. Name at least four possibilities at the application/framework layer—such as hard-coded logger, CLI flag, config file, cached config, or another running process.

**Exercise 20 — Incident report.** Write a short report for an environment bug: expected `FEATURE_FLAG=false`, rendered `true`, container `true`, API returns `true`. Identify the source to fix and the verification check **without including other secrets in the report**.

**Exercise 21 — CI policy.** Design assertions over the rendered Compose JSON model: API host port is loopback-only, DB publishes no host port, `DB_HOST=db`, `APP_MODE` is allowlisted, disallowed debug variables are absent, and secret grants target only the intended service. Why must you still run runtime integration tests?

**Completion criteria:** You can distinguish **CLI interpolation sources**, **service environments injected at container creation**, and **configs actually used by the application**; use `docker compose config`/`--environment`/`--no-interpolate`/`--no-env-resolution` properly where supported; safely check individual keys via `exec`; understand multi-file merging, `environment` vs. `env_file` precedence, `exec -e`/`run -e` differences, and why `restart` does not inject new environments; and keep secrets/inspect/config outputs out of public channels.

## Remember

**"What Compose YAML says" is not always "what the running container sees."** When investigating Docker Compose, verify the exact `-f` file set, project, profiles, and interpolation sources; use `docker compose config` to read the **effective model**, then compare against **container runtime** via `ps`/`exec`/`inspect` and application behavior. `.env`/`--env-file` primarily supply **interpolation** values, whereas `services.env_file` and `environment` supply variables **to the container**; `environment` overrides key by key, and omitting a key in an override does not necessarily delete it. `docker compose restart` does not inject a new environment; `up`/recreate is required when container-creation config changes. `exec -e` and `run -e` change only their respective test process or one-off container. Finally, **never print full environments, configs, or inspects containing secrets** just to debug a single variable: use allowlisted checks, inspect the right layer, and write properly safeguarded evidence-based conclusions.
