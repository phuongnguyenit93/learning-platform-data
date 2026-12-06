# Using `include` to Organize Multiple Models According to Version Support

## Objectives and Context

In the **Configuration Merging and Reuse** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a multi-container system can be split into parts managed by different teams: API, cache, database, queues, workers, and test tooling. Each team wants to keep its own Compose configuration alongside its source code, environment files, service configs, and mount paths; the higher-level application needs to **consume those models as complete building blocks**.

Docker Compose supports the top-level **`include:`** element to reference external Compose files. Per Docker Docs, this feature requires **Docker Compose 2.20.3 or later**. Unlike passing multiple `-f` flags, each included item is loaded as an **independent Compose model for resolving paths and defaults**, and its resources are then brought into the current application model. This lets teams maintain their own files without forcing every relative path to be written from the root Compose file's directory.

This lesson focuses on using `include` **with proper version support, proper scope, and verifiability**, without assuming every older Docker/Compose version or compatible tool supports it identically.

After studying this lesson, you will be able to:

- Identify when to choose `include`, multiple `-f` flags, or `extends`.
- Declare `include` in both short syntax and long syntax with `path`, `project_directory`, and `env_file`.
- Explain **each submodel's relative path resolution**, interpolation variable sources, and processing order.
- Understand how services, networks, volumes, configs, and secrets from submodels become resources of **one combined Compose application**.
- Diagnose **resource name collisions** that `include` does not automatically merge away.
- Use `docker compose config` to verify the final model before creating containers.
- Practice with a **Python API + Redis + observer** stack where the API and Redis reside in independent model directories with their own healthchecks, named volume, and env files.
- Evaluate support across Compose V2, legacy tools, CI runners, and remote include sources.

**Key principle:** `include` is built for **composing models with separate ownership boundaries**. It does not create a security isolation boundary or separate Docker projects per included file; all final resources still run inside **a single Compose application model** when you run `up`.

## 1. Why Does `include` Exist When `-f` Already Exists?

A development organization might have this layout:

~~~text
workspace/
├── compose.yaml
├── teams/
│   ├── api/
│   │   ├── compose.yaml
│   │   └── src/
│   └── data/
│       ├── compose.yaml
│       └── config/
└── tests/
    └── compose.yaml
~~~

The API team writes:

~~~yaml
# teams/api/compose.yaml
services:
  api:
    build:
      context: ./src
~~~

The data team also writes paths from **their own directory**. If the root uses multiple `-f` flags:

~~~bash
docker compose -f compose.yaml -f teams/api/compose.yaml -f teams/data/compose.yaml config
~~~

then under **`-f` merging**, relative paths across files resolve from the **first Compose file** (or specified base project directory). That can prevent `./src` from pointing to `teams/api/src` as the author intended.

With `include`:

~~~yaml
# compose.yaml in workspace/
include:
  - ./teams/api/compose.yaml
  - ./teams/data/compose.yaml
~~~

each included Compose file gets its **own project directory** defaulting to the directory containing it, so relative paths in the API model resolve from `teams/api/` and the data model resolves from `teams/data/`.

### Comparing the Three Mechanisms

| Mechanism | Best Fit | Core Behavior |
| --- | --- | --- |
| Multiple `-f` | One application with base + dev/test/debug overrides | Files are **merged in order**, with per-attribute override rules |
| `extends` | Reusing **one service's configuration** as a base | A service inherits from another service and can override its properties |
| `include` | Bringing a team's or domain's **submodel** into an app | Loads submodel with its own context and **copies resources into the final model**, without auto-merging colliding resource names |

All three organize YAML, yet they **are not arbitrarily interchangeable**. An `include` file defining an identical service name is not a way to swap `image` or append `ports` like an `-f` override.

## 2. Check Version Support Before Designing

According to Docker documentation on `include`:

- **Docker Compose 2.20.3 and later:** supports top-level `include` for Compose models.
- **Legacy `docker-compose` V1:** never assume `include` support; prefer `docker compose` V2 and verify versions.
- **Docker Engine, Docker Desktop, CI runners, and other Compose-compatible parsers:** **verify directly**; a file valid on an author's laptop may fail in a runner's parser.
- **Remote includes from Git/OCI:** supported in newer Compose releases, though syntax and access depend on version and environment. In this lesson, use **local paths** as the baseline approach; never treat remote includes as universal across all Compose installations.

Verification commands:

~~~bash
docker compose version
docker version
docker compose -f compose.yaml config --quiet
~~~

Here `docker compose version` is the most important check for the Compose parser. If Compose reports an unknown field `include` or file-handling error, confirm **the V2 plugin is actually being invoked**, verify the Compose version, and check environment support.

**Never fix compatibility errors by silently deleting `include`:** doing so can drop caches, secrets, volumes, or services the application depends on, leaving an incomplete model. When a runner lacks support, **upgrade Compose** or design a tested compatibility alternative, such as a pre-rendered Compose file produced under a controlled workflow.

## 3. Short Syntax: Including One or More Submodels

Root example:

~~~yaml
name: demo-app

include:
  - ./components/cache/compose.yaml
  - ./components/api/compose.yaml

services:
  worker:
    image: alpine:3.21
    command: ["sleep", "3600"]
    depends_on:
      - api
~~~

`include:` sits at the **top level**, alongside `services:`, `networks:`, `volumes:`, `configs:`, and `secrets:`, not inside the `worker` service.

Effect:

1. Compose parses `components/cache/compose.yaml` as one submodel.
2. Compose parses `components/api/compose.yaml` as another submodel.
3. Resources from both submodels are brought into the `demo-app` application.
4. Service `worker` can reference `api` via `depends_on`, even though `api` is defined in an included file.

This is **cross-service referencing** inside the final model. You do not need an external network just for `worker` to reach `api` if all share the application's default network without custom isolation.

### One Application Model, Not Three Separate `up` Runs

~~~mermaid
flowchart TD
    R["Root compose.yaml<br/>name: demo-app"] --> I["include cache model"]
    R --> J["include api model"]
    I --> C["Service cache<br/>Volume cache_data"]
    J --> A["Service api"]
    R --> W["Service worker"]
    C --> M["Final Compose model<br/>demo-app"]
    A --> M
    W --> M
    M --> U["docker compose up -d"]
~~~

Loading each include as its own model **serves parsing, path resolution, and interpolation**, rather than creating separate `cache_project`, `api_project`, and `demo-app` projects. Running `docker compose up -d` at the root creates and manages all services under the active project.

**Consequence:** `docker compose down` from root removes containers/networks of included services too; named volumes are usually preserved unless `--volumes` is passed. Never run `down -v` at root when submodels hold database data that must persist.

## 4. Path Rules for Included Models

This is the biggest advantage when splitting files by team or domain.

Suppose:

~~~text
workspace/
├── compose.yaml
└── components/
    └── api/
        ├── compose.yaml
        ├── app.py
        ├── api.env
        └── .env
~~~

In `components/api/compose.yaml`:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "/opt/app/app.py"]
    volumes:
      - ./app.py:/opt/app/app.py:ro
    env_file:
      - ./api.env
~~~

When the root includes `./components/api/compose.yaml`, paths `./app.py` and `./api.env` inside the API file resolve relative to **`components/api/`**, not `workspace/`.

This keeps the API file **path-independent** while the API team maintains its code and config.

| Path Source | With Multiple `-f` | With `include` |
| --- | --- | --- |
| Base file at root | Based on first file's base project directory | Root uses root's project directory |
| API file in `components/api/` | Paths in overrides usually follow **the first file's directory** | Paths in API model follow **API's project directory** |
| Bind mount `./app.py` in API file | Risks wrongly pointing to root `app.py` | Points to `components/api/app.py` by default |
| Service `env_file: ./api.env` | Resolved from `-f` set's base | Resolved from the included model's directory |
| Build context `./src` in API file | Needs recalculation from `-f` base | Defaults to inside the API directory |

**Note:** If a submodel uses absolute paths, symlinks, another Docker context, or long syntax explicitly setting `project_directory`, verify the actual resolved paths. Do not guess from your current terminal directory.

Check paths with:

~~~bash
docker compose -f compose.yaml config
~~~

The normalized output displays resolved bind sources, `env_file`, or build contexts. Once `up`, run `docker inspect` on real containers to verify mount sources. Never alter paths just because an included file "sits deeper."

## 5. Long Syntax: `path`, `project_directory`, `env_file`

When you need to customize how a submodel is parsed, use the mapping form:

~~~yaml
include:
  - path: ./components/api/compose.yaml
    project_directory: ./components/api
    env_file: ./components/api/.env
~~~

Meaning:

- `path` is **required in long syntax**, specifying the Compose file or list of files to include.
- `project_directory` sets the base directory for resolving relative paths inside the submodel; defaults to the directory of the included Compose file.
- `env_file` supplies default values for **variable interpolation inside the submodel**, defaulting to `.env` in that model's project directory.

In this example, both `project_directory` and `env_file` are written explicitly so maintainers can see the path and value sources clearly. When practicing, check `config` on your Compose version, especially across nested directories.

### 5.1. `path` Can Be a List of Files

A submodel can have its own dev variant:

~~~text
workspace/
├── compose.yaml
└── components/
    └── api/
        ├── compose.yaml
        ├── compose.dev.yaml
        └── .env
~~~

The root can include **one API model merged from multiple files**:

~~~yaml
include:
  - path:
      - ./components/api/compose.yaml
      - ./components/api/compose.dev.yaml
    project_directory: ./components/api
~~~

Within that include entry, API's `compose.yaml` and `compose.dev.yaml` merge **together** into the submodel under multi-file rules. Only then are the submodel's resources brought into the root model.

This **differs** from two separate submodels both declaring `services.api` and expecting Compose to merge them automatically. To override a single service, use a **`path` list inside one include entry** or a supported/verified override strategy.

### 5.2. `env_file` Can Be a List

~~~yaml
include:
  - path: ./components/api/compose.yaml
    project_directory: ./components/api
    env_file:
      - ./components/api/.env
      - ./components/api/dev.env
~~~

The env files here supply **values for interpolation** of the submodel. They do not inject every key as an environment variable inside the container.

Distinguish the three forms:

| Location | Effect |
| --- | --- |
| `include[].env_file` | Default values for **interpolating the included model** |
| `services.api.env_file` | Injects `KEY=VALUE` entries into the **`api` container environment** |
| `docker compose --env-file FILE` | Supplies variables for **CLI/project interpolation**; can override submodel defaults per source precedence |

If considering env files with real tokens, remember **interpolation is not a secret security mechanism**. `docker compose config` and container inspection can expose interpolated values in environment/commands. For secrets, use `secrets` and proper credential management.

## 6. Variable Interpolation Between Root and Submodels

According to Docker Docs, an included file can take default values from `.env` in the submodel's directory. **The calling project's environment can override those defaults.**

Suppose the API model has:

~~~dotenv
# components/api/.env
API_HOST_PORT=18195
APP_LABEL=team-api
~~~

And `components/api/compose.yaml`:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_LABEL: "${APP_LABEL:-api-default}"
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18195}:8000"
~~~

When root includes the model, these variables are used for interpolation. If a higher-precedence source exists in the invoking project or shell, values from the API model can be overridden.

**Do not confuse this with service `env_file`:** the `.env` file used for interpolation does not place `API_HOST_PORT` into the container. Here, `APP_LABEL` enters the container because it is declared under `services.api.environment`.

### Check Instead of Guessing

~~~bash
docker compose -f compose.yaml config
docker compose -f compose.yaml config --environment
~~~

`config` shows the interpolated host port and `APP_LABEL`. `config --environment` shows the variables used for Compose interpolation; it is **not** the full final environment list of every container.

If passing variables from the shell or `--env-file`, record the exact source used in CI. **Do not print sensitive values** into public terminal logs.

### Required Variables Should Fail Clearly

When a submodel requires a value:

~~~yaml
services:
  api:
    environment:
      API_BASE_URL: "${API_BASE_URL:?Set API_BASE_URL}"
~~~

If missing, Compose fails immediately during interpolation. This prevents deploying a broken stack. Across multiple teams, however, avoid marking variables required when not needed in every environment.

Interpolation resolves as Compose parses each model; you cannot assume the root file will "fix" missing-variable errors inside a submodel after inclusion starts.

## 7. Resource Name Collisions: `include` Is Not an Override Merge Mechanism

According to the Compose Specification, after processing the main model, Compose imports resources from each included model. **If resource names collide, Compose does not automatically merge those definitions as multiple `-f` flags would.** Depending on version, you will see a warning or an error; never treat name collisions as a guaranteed override mechanism.

Anti-pattern to avoid:

~~~yaml
# Root compose.yaml
include:
  - ./components/cache/compose.yaml

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", ""]
~~~

If `components/cache/compose.yaml` already defines `services.cache` and root redeclares `services.cache`, two sources fight over the same resource name. Do not expect root's `command` to safely override the cache file.

Instead:

- **Option 1:** edit the cache model owned by the cache team directly.
- **Option 2:** create a **submodel-specific override file** and use `include.path` as a list so they merge before inclusion.
- **Option 3:** where supported by your Compose version, use a documented global override mechanism and verify the final model; never rely on accidental name collisions.

### Types of Name Collisions to Watch For

| Resource Type | Collision Example | How to Prevent |
| --- | --- | --- |
| Service | Two teams both define `services.api` | Namespace by domain, e.g., `payments-api`, `catalog-api` |
| Network | Two includes both define `networks.backend` with different settings | Standardize domain network names or unify ownership |
| Volume | Two includes both define `volumes.data` | Use distinct logical names, or manage shared resources explicitly |
| Config/secret | Two includes both define `secrets.db_password` | Separate ownership; avoid duplicating secret declarations carelessly |
| Published host port | Two differently named services both bind host port `18195` | **Runtime collision**; `config` passes, yet `up` fails to bind |

**Two distinct collision layers:**

1. **Resource name collisions during include loading** can be caught by `docker compose config`.
2. **Host port, container name, or runtime resource collisions** may only surface during `up`.

Thus, inspect both **model** and **runtime**; a passing `config --quiet` does not guarantee every port is free.

## 8. Recursive Includes and Multi-Team Dependency Management

An included file can itself contain `include`:

~~~text
workspace/
├── compose.yaml
└── components/
    ├── api/
    │   ├── compose.yaml
    │   └── tracing/
    │       └── compose.yaml
    └── cache/
        └── compose.yaml
~~~

Example:

~~~yaml
# workspace/compose.yaml
include:
  - ./components/api/compose.yaml
  - ./components/cache/compose.yaml
~~~

~~~yaml
# components/api/compose.yaml
include:
  - ./tracing/compose.yaml

services:
  api:
    image: python:3.12-alpine
~~~

Compose resolves `include` **recursively** to load deeper components. Each file continues using the directory/project directory of its own included model.

**Avoid circular includes:** A includes B, B includes A. While Compose detects and reports errors depending on version, circular file dependencies make no deployment sense and complicate maintenance. Also avoid including the same model via multiple paths, which causes resource name collisions.

### Practical Ownership Conventions

- Each team owns its domain's Compose file along with source files, env/configs, and verification instructions.
- Root only chooses **which domains to include** and coordinates cross-domain relationships, without duplicating service definitions.
- Service names follow conventions preventing collisions in the final model.
- Shared networks/volumes have **clear owners**.
- Every `include` uses portable relative paths; never hardcode machine-specific absolute paths.

**Remember:** recursive includes do not turn each branch into an isolated security zone. Services sharing a network can communicate; when network isolation is required, declare explicit `networks`. A root model can place services from multiple teams onto the **same default network**.

## 9. Lab: Root Including API, Redis, and Cross-Checking from Observer

This lab builds three services organized across **three separate file scopes**:

- **Root:** declares `include` for two components and adds an `observer` service to check startup.
- **Cache component:** declares Redis, healthcheck, and named volume `cache_data`.
- **API component:** declares a Python HTTP server, `app.py`, service `env_file`, interpolation `.env`, healthcheck, and published port.

When root runs `up`, all three services belong to one project named **`include-lab`**. The API can resolve hostname `cache` over the Docker network; `observer` can depend on `api` even though they live in different Compose files.

**Prerequisites:** Docker Engine/Desktop and Docker Compose **2.20.3+**, ability to pull `redis:7-alpine` and `python:3.12-alpine`, and TCP port `18195` free on the Docker host. Work in a dedicated lab directory without real data or real secrets.

### Step 1: Create the Directory Structure

~~~text
include-lab/
├── compose.yaml
└── components/
    ├── cache/
    │   └── compose.yaml
    └── api/
        ├── compose.yaml
        ├── .env
        ├── api.env
        └── app.py
~~~

Each source file sits **beside its domain's Compose file**. Specifically, `./app.py` and `./api.env` inside the API model resolve inside `components/api/`, not the root directory.

### Step 2: Create `components/cache/compose.yaml`

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 6

volumes:
  cache_data:
~~~

Redis uses a named volume to persist data across container recreations. The cache model **does not publish port 6379 to the host**; the API connects via hostname `cache` and container port `6379`.

### Step 3: Create the API Model's Environment Files

**`components/api/.env`** (defaults for interpolation inside the included model):

~~~dotenv
API_HOST_PORT=18195
APP_LABEL=team-api
~~~

**`components/api/api.env`** (loaded into the container environment by the service):

~~~dotenv
APP_MODE=development
~~~

Distinction:

- `APP_LABEL` is interpolated into the API service's `environment:`.
- `API_HOST_PORT` only controls the **host port** in Compose; it does not appear inside the container automatically.
- `APP_MODE` enters the container via `services.api.env_file`.
- All three values are **non-sensitive**; never place real tokens or passwords into demo files.

### Step 4: Create `components/api/app.py`

~~~python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Do not print headers or sensitive data in the lab.
        pass

    def send_text(self, code, body):
        payload = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_text(200, "alive\n")
            return

        if self.path not in ("/", "/readyz"):
            self.send_text(404, "not-found\n")
            return

        try:
            with socket.create_connection(
                (os.environ.get("CACHE_HOST", "cache"), 6379),
                timeout=2
            ) as connection:
                connection.sendall(b"PING\r\n")
                reply = connection.recv(64)
            ready = reply.startswith(b"+PONG")
        except OSError:
            ready = False

        if not ready:
            self.send_text(503, "cache-unavailable\n")
            return

        if self.path == "/readyz":
            self.send_text(200, "ready\n")
            return

        label = os.environ.get("APP_LABEL", "missing")
        mode = os.environ.get("APP_MODE", "missing")
        self.send_text(
            200,
            f"label={label}\nmode={mode}\ncache=+PONG\n"
        )

print("api: listening on 8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

The app provides **two probe levels**:

- `/healthz`: checks only whether the Python HTTP server responds.
- `/readyz`: checks that Redis replies to `PING` within the timeout, suited for an API that depends on Redis.

The API uses no real credentials. Endpoint `/` prints demo variables and Redis PING status only; in production systems, never expose internal config values or secrets in HTTP responses.

### Step 5: Create `components/api/compose.yaml`

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/demo/app.py"]
    volumes:
      - ./app.py:/opt/demo/app.py:ro
    env_file:
      - ./api.env
    environment:
      CACHE_HOST: cache
      APP_LABEL: "${APP_LABEL:-api-default}"
    ports:
      - "127.0.0.1:${API_HOST_PORT:-18195}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
~~~

**Important path point:** the API Compose file says `./app.py` and `./api.env`, not `./components/api/app.py`. With `include`, both resolve inside the API directory thanks to the submodel's own context.

**Important `depends_on` point:** even though `cache` is defined in a different Compose file, `api` can declare a dependency on `cache` inside the **combined final model**.

### Step 6: Create Root `compose.yaml`

~~~yaml
name: include-lab

include:
  - ./components/cache/compose.yaml
  - ./components/api/compose.yaml

services:
  observer:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("observer: api healthy", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy
~~~

Root does not redeclare `cache` or `api`. It **selects both submodels**, then adds the `observer` service depending on API.

No `networks:` block is needed in this example because all three services share the combined app's default network, though real systems often split `frontend`/`backend`. When splitting networks, verify that communicating services share a network.

### Step 7: Use `config` to Verify the Model Before Running

Inside `include-lab/`:

~~~bash
docker compose version
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --volumes
docker compose -f compose.yaml config
~~~

Expected:

| Check | Expected Result |
| --- | --- |
| `config --services` | Includes `cache`, `api`, `observer` |
| `config --volumes` | Includes `cache_data` |
| Cache image | `redis:7-alpine` |
| API and observer images | `python:3.12-alpine` |
| API volume source | **`components/api/app.py`** |
| API service `env_file` | **`components/api/api.env`** |
| API environment `APP_LABEL` | `team-api` from included `.env`, unless overridden by a higher-precedence source |
| API published port | Host loopback `18195` → container `8000` |
| API dependency | `cache` healthy |
| Observer dependency | `api` healthy |

**Do not run `up` if `app.py` resolved to root**, if services are missing, or if ports look wrong. `config` is the critical check proving the difference between `include` and `-f`.

If your shell or root project already has `API_HOST_PORT` or `APP_LABEL` set, those values can override the submodel's `.env`. Check variables in the Compose calling environment and `config` output before blaming `include`.

### Step 8: Start and Verify Inter-Service Communication

~~~bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml ps
docker compose -f compose.yaml logs --tail=25 cache api observer
docker compose -f compose.yaml exec cache redis-cli PING
~~~

Results:

- Redis turns healthy once `redis-cli ping` succeeds.
- API starts after `cache` is healthy; API healthcheck polls `/readyz`.
- Observer starts after API is healthy; logs print `observer: api healthy`.
- Redis publishes no host port; API connects via Docker DNS `cache:6379`.

Test from Docker host:

~~~bash
curl -i http://127.0.0.1:18195/healthz
curl -i http://127.0.0.1:18195/readyz
curl -i http://127.0.0.1:18195/
~~~

Expected `/` response:

~~~text
label=team-api
mode=development
cache=+PONG
~~~

This is non-sensitive demo data. If using a remote Docker context or overridden port, query the host address/port confirmed by `docker compose port api 8000` on the right host.

### Step 9: Prove the Bind Mount Resolved Against the API Directory

Fetch API's container ID:

~~~bash
docker compose -f compose.yaml ps -q api
~~~

Substitute the **actual ID** from above:

~~~bash
docker inspect --format '{{range .Mounts}}{{println .Type .Source .Destination}}{{end}}' <API_CONTAINER_ID>
~~~

Expected `bind` mount:

~~~text
.../include-lab/components/api/app.py   /opt/demo/app.py
~~~

The exact host prefix varies by OS and Docker context, but **it must end with `components/api/app.py`**, not `include-lab/app.py`.

Check non-sensitive app variables inside the API container:

~~~bash
docker compose -f compose.yaml exec api python -c "import os; print(os.getenv('APP_MODE'), os.getenv('APP_LABEL'))"
~~~

Expected output: `development team-api`. Never run a full `printenv` on real apps containing credentials.

### Step 10: Test Overriding Submodel Interpolation Variables

Without editing paths, adjust interpolation sources **in the Compose calling environment** or via root `--env-file` intentionally.

For example, in a POSIX shell, just to **inspect `config`**:

~~~bash
API_HOST_PORT=18196 APP_LABEL=api-from-root docker compose -f compose.yaml config
~~~

In the printed model, `api` updates to `APP_LABEL=api-from-root` and host port `18196`, because the calling environment takes precedence over the included model's defaults.

**Do not run `up` on the same project with a changed port without previewing the impact**: when port mappings change, Compose recreates the API container. In PowerShell, environment variable syntax differs; set variables in your shell session scope and clear them after testing.

To test long syntax, you can update root `include` to:

~~~yaml
include:
  - path: ./components/cache/compose.yaml
  - path: ./components/api/compose.yaml
    project_directory: ./components/api
    env_file: ./components/api/.env
~~~

Then re-run `config --quiet` and `config`. Because the lab already places `.env` inside the API directory, long syntax is not required unless you need to change `project_directory` or variable sources.

### Step 11: Verify Redis Data Survives Normal `down`

Write a key:

~~~bash
docker compose -f compose.yaml exec cache redis-cli SET include_lesson "persisted"
docker compose -f compose.yaml exec cache redis-cli GET include_lesson
~~~

Stop and remove the project:

~~~bash
docker compose -f compose.yaml down
~~~

Root `down` manages services coming from includes as well. The named volume `cache_data` is kept by default. Bring it back up:

~~~bash
docker compose -f compose.yaml up -d
docker compose -f compose.yaml exec cache redis-cli GET include_lesson
~~~

Redis returns `"persisted"` thanks to AOF and the named volume. **Do not confuse Redis having its own Compose directory with Redis data being immune to `down -v`.**

Only when lab data is completely disposable, clean up:

~~~bash
docker compose -f compose.yaml down --volumes
~~~

This removes the project's named volume and Redis data. Never pass `--volumes` on systems holding data you must preserve.

## 10. Collision Experiment and Proper Fix

Suppose you add this to root (test in a separate file only; do not alter the running lab model):

~~~yaml
# compose.conflict.yaml — config test only
name: include-lab

include:
  - ./components/cache/compose.yaml

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--save", ""]
~~~

Test **only `config`**:

~~~bash
docker compose -f compose.conflict.yaml config
~~~

Compose reports a name conflict on `cache` or emits a warning/error depending on version; **never rely on this as a supported override**. Do not run `up` on a model with ambiguous behavior.

To customize Redis within **that submodel's scope**, create `components/cache/compose.dev.yaml`:

~~~yaml
services:
  cache:
    environment:
      CACHE_MODE: dev
~~~

Then root uses:

~~~yaml
name: include-lab

include:
  - path:
      - ./components/cache/compose.yaml
      - ./components/cache/compose.dev.yaml
    project_directory: ./components/cache
  - ./components/api/compose.yaml

services:
  observer:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy
~~~

Here `cache` is **merged inside the same include entry** before entering the root model, so adding `CACHE_MODE` to `cache` is an intentional customization. Note that the demo variable `CACHE_MODE` **does not alter Redis behavior on its own**; the image/app must read and handle that variable.

This is far cleaner than redeclaring `services.cache` at root and hoping for an unsupported automatic merge.

## 11. `include`, Multiple `-f` Flags, and Application-Wide Overrides

A complex application can combine both concepts:

- **Root `include`** for submodels with clear ownership boundaries.
- **Root `-f`** to layer dev/test/debug configurations onto the root when your Compose version supports that combination as documented.
- **`include.path` as a list** when overriding a submodel directly **before** copying it into the root model.

However, separate three distinct phases:

~~~mermaid
flowchart TD
    A["Root compose.yaml + root -f overrides"] --> B["Parse, interpolate, and merge root"]
    C["Include API submodel<br/>own project_directory"] --> D["Parse/merge API model"]
    E["Include Cache submodel<br/>own project_directory"] --> F["Parse/merge Cache model"]
    B --> G["Bring included resources into final model"]
    D --> G
    F --> G
    G --> H["Check for resource name collisions"]
    H --> I["docker compose config"]
    I --> J["docker compose up"]
~~~

Compose docs state that includes are processed **after the main model is parsed/merged**. Overriding a service **coming from an include** has specific behavior detailed in the multi-file docs; if you rely on advanced override variants, write a `docker compose config` test for your exact deployment version. Never assume every combination of root overrides, recursive includes, and profiles works identically across all parsers.

A maintainable design guideline:

- **Use `-f`** when files are truly layers **of the same model** needing ordered overrides.
- **Use `include`** when team/domain models have **separate paths, default variables, and source lifecycles**.
- **Use `extends`** when the goal is strictly inheriting/reusing a single service.
- **Do not treat `include` as a namespacing mechanism.** Services, volumes, and networks can still collide in name once combined into the application.

## 12. Networks, Volumes, and Secrets with `include`

### 12.1. Networks

When services share the default network in the final model, API reaches Redis via `cache`. However, if submodels define isolated networks:

~~~yaml
services:
  api:
    networks: [api_private]

networks:
  api_private:
    internal: true
~~~

and `cache` sits only on `cache_private`, API **cannot reach** `cache` unless they share a network. `include` does not automatically bridge networks just because a service declares `depends_on`.

When splitting frontend and backend networks, design network definitions and attachments under clear ownership, then verify both the model and live connectivity.

### 12.2. Volumes and Persistent Data

The cache model declares:

~~~yaml
volumes:
  cache_data:
~~~

When included at root, `cache_data` becomes a resource of the combined model. Compose-managed named volumes are typically prefixed with the **root project name**, e.g., `include-lab_cache_data`, rather than being namespaced by `components/cache`.

- `docker compose down`: keeps named volumes by default.
- `docker compose down --volumes`: **deletes** named volumes and Redis data.
- `external: true`: resource lives outside the project and is not deleted by `down -v`, though it must exist and be managed separately.

If two included models both declare `volumes.data`, fix the **logical name collision** or ownership convention; never rename Compose files expecting volumes to namespace themselves.

### 12.3. Secrets and Configs

An API model might declare:

~~~yaml
services:
  api:
    secrets:
      - api_token

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

The secret file path `./.private/api_token.txt` in the API model resolves relative to the API's project directory. However, **`include` does not encrypt secret files on the host**, revoke tokens, or restrict users with Docker Engine admin access.

Similarly, `configs` are copied into the root model and granted to matching services. Check for `configs`/`secrets` name collisions, never commit real secrets to Git, and never share `config` or `inspect` outputs containing sensitive data.

## 13. Remote Includes and Supply-Chain Risks

Recent Docker Compose versions support referencing Compose files from **Git or OCI artifacts**. While useful for versioned model reuse, consider:

1. **Support:** check actual version and syntax; never introduce remote includes into legacy pipelines without testing `config`.
2. **Trusted sources:** remote models can request privileged containers, Docker socket mounts, published ports, secrets, or host access.
3. **Reproducibility:** pin immutable versions, digests, or commit SHAs rather than moving branches, as supported by the remote provider.
4. **Reachability:** CI runners may lack network access or credentials to fetch remote sources.
5. **Silent upstream changes:** an updated remote file can change services, images, ports, and volumes without any change to the root file.
6. **Inspect loaded config:** review upstream source, run `config` in a safe environment, and enforce checks on images, secrets, and mounts.

Remote include is **not** a security boundary. For critical stacks, apply trust, pinning, code review, and release controls just like any other code dependency.

## 14. Diagnostic Guide When `include` Fails

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `include` rejected as unsupported/unknown field | Compose plugin too old or non-supporting parser | Check `docker compose version`; upgrade to Compose 2.20.3+ |
| Included file not found | Wrong path in root or `project_directory` | Verify actual file location; use clear relative paths |
| API cannot find `app.py` | Confused `-f` vs. `include` path rules; wrong bind mount | Check `config`, `inspect .Mounts`, source relative to submodel directory |
| `APP_LABEL` differs from API's `.env` | Root/shell environment overrides submodel defaults | Check interpolation sources and `config --environment` |
| API lacks `APP_MODE` | Confused `include[].env_file` with `services.api.env_file` | Set variables in service `env_file` or `environment` |
| Two includes both declare `services.api` | Resource name collision | Namespace by domain or merge overrides **within one `include.path`** |
| Root service cannot reach `cache` | No shared network, Redis unhealthy, or wrong service name | Check `networks`, `depends_on`, Redis `PING`, and Docker DNS |
| `config` succeeds, yet `up` fails on host port | Port conflict with another container/process | Run `docker ps`, change host port; `config` does not reserve ports |
| Teams think each include has an isolated project/volume | `include` does not create separate Docker projects | Check root project, final networks/volumes, and data ownership policy |
| `down -v` wipes Redis data | Root model manages the cache volume too | Back up/check volumes and pass `-v` only when reset is authorized |
| Recursive include causes collisions | Same model loaded twice or circular references | Deduplicate includes, standardize ownership, avoid cycles |
| Included file works locally, fails in CI | Different Compose version, paths, env sources, or runner permissions | Pin minimum version and test `config --quiet` in CI |
| Switching from `include` to `-f` breaks bind mounts | `-f` resolves paths from the first file | Adjust paths or keep `include` when domains need separate paths |
| Remote include fails to fetch | Missing network, auth, or unsupported syntax | Check version/access; use pinned local sources when needed |
| Final model includes unexpected secret mounts | A submodel granted secrets or overly broad mounts | Audit included files, `config`, runtime mounts; enforce least privilege |

### Recommended Verification Sequence

~~~bash
# 1. Does version support include?
docker compose version

# 2. What does root include, and is the final model valid?
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config

# 3. Which services/networks/volumes are included?
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --networks
docker compose -f compose.yaml config --volumes

# 4. Once up, what is the live container state?
docker compose -f compose.yaml ps -a
docker compose -f compose.yaml logs --tail=30
~~~

If `config` output contains sensitive interpolated values, never paste raw output into public issues or chat. For secrets, prefer verifying **paths and permissions** rather than printing values.

## 15. Team and CI Adoption Conventions

A sustainable organizational layout:

- **Root Compose file:** chooses which domains are active plus integration/observer services.
- **Per-domain Compose files:** define services, mounts, env/configs/secrets, and healthchecks owned by that domain.
- **Paths inside domains:** use relative paths from the domain directory so files stay self-contained and reusable.
- **Service and resource names:** follow naming conventions to prevent collisions after inclusion.
- **Environment sources:** separate `.env` for interpolation from service `env_file`; keep production credentials out of dev files.
- **Version requirement:** specify Docker Compose 2.20.3+ in system requirements and verify on CI runners.
- **Configuration review:** run `docker compose config --quiet` before `up`, inspecting ports, networks, mounts, volumes, and secret grants.
- **Data lifecycle:** remember root `down` affects all included services; never automate `down -v` for stateful projects.
- **Reproducibility:** record Docker context, project name, root file, Compose version, and include sources in operational docs.
- **Security:** include only trusted models, audit privileged settings/host mounts/ports, and control remote sources.

For parallel integration-test jobs sharing a Docker Engine, assign unique project names, for instance:

~~~bash
docker compose -p integration_42 -f compose.yaml config --quiet
docker compose -p integration_42 -f compose.yaml up -d
docker compose -p integration_42 -f compose.yaml ps
docker compose -p integration_42 -f compose.yaml down
~~~

**Warning:** `-p` isolates default container/network/volume names, **not host ports**. If two parallel jobs both include an API publishing `18195`, they still collide on the host port. For parallel CI, use dynamic ports or run tests internally without static published ports.

## 16. Knowledge Self-Check

**Question 1.** Starting with which Docker Compose version is top-level `include` supported per Docker Docs?  
**Answer:** Docker Compose **2.20.3 and later**. Always verify the actual plugin on your machine/CI.

**Question 2.** Do `include` and multiple `-f` flags share the same relative-path rules?  
**Answer:** No. `include` gives each submodel its own project directory based on its file location by default; multiple `-f` flags resolve relative paths against the first file's base directory.

**Question 3.** When root includes `components/api/compose.yaml`, where does `./app.py` inside the API file resolve?  
**Answer:** Normally `components/api/app.py` unless `project_directory` is overridden.

**Question 4.** If two included models both define `services.api`, does Compose merge them automatically like `-f` overrides?  
**Answer:** No. Compose treats that as a resource name conflict rather than a guaranteed override merge.

**Question 5.** Can a root service `observer` use `depends_on` for service `api` from an included file?  
**Answer:** Yes, because included resources enter the **final combined Compose application model**.

**Question 6.** Does `include[].env_file` automatically inject all variables into the API container?  
**Answer:** No. It supplies defaults for interpolating the included model; to pass variables into the container, use `services.api.env_file` or `environment`.

**Question 7.** Can a single include entry reference a list of Compose files to merge the submodel first?  
**Answer:** Yes, using `include[].path` as a list of files; the merged submodel is then brought into root.

**Question 8.** Does `include` support recursion?  
**Answer:** Yes. Included files can declare `include` themselves; avoid circular references and duplicate names.

**Question 9.** Does each included file create its own separate Docker project?  
**Answer:** No. They load independently for parsing, yet the combined resources form a single Compose application when root runs `up`.

**Question 10.** After running `down --volumes` at root, can the Redis volume from an included cache model be deleted?  
**Answer:** Yes, if it is a named volume managed by the final model; having a separate Compose file directory does not protect the data.

**Question 11.** Why can `config --quiet` succeed while `up` still fails on a port error?  
**Answer:** Model validation does not reserve host ports; another container/project or host process may already bind that port.

**Question 12.** When should you choose `extends` over `include`?  
**Answer:** When your goal is reusing/inheriting **a single service's configuration**, rather than pulling an entire submodel into the application.

**Question 13.** Why shouldn't you include unpinned remote models without version control?  
**Answer:** Upstream changes can silently alter services, images, mounts, privileges, and ports without touching the root file; vet sources, check compatibility, and pin versions.

**Question 14.** If CI runs a Docker Compose version too old for `include`, what is the safe fix?  
**Answer:** Upgrade Compose or supply a tested compatible model—never strip out `include` silently, which drops dependencies, volumes, or secrets.

**Remember:** `include` lets you organize Compose models **by domain/team with independent paths**, then assemble them into **one application**. Manage version compatibility, avoid resource name collisions, distinguish env sources, and verify with `docker compose config` before running.

## References

- Docker Docs — [Use include to modularize Compose files](https://docs.docker.com/reference/compose-file/include/): short/long syntax, `path`, `project_directory`, `env_file`, recursion, paths, resource collisions.
- Docker Docs — [Include](https://docs.docker.com/compose/how-tos/multiple-compose-files/include/): Docker Compose 2.20.3+, multi-model organization, overrides, remote sources.
- Docker Docs — [Use multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): comparing `-f` merge, `extends`, and `include`.
- Docker Docs — [Merge Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): `-f` order and base-path rules when merging.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): `-f`, `-p`, `--project-directory`, and variable sources.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): inspecting final model, services, networks, volumes, and interpolation.
- Docker Docs — [Environment variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): interpolation sources and `--env-file`.
- Docker Docs — [Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): service discovery across networks inside one application.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): impact of project cleanup and `--volumes`.
