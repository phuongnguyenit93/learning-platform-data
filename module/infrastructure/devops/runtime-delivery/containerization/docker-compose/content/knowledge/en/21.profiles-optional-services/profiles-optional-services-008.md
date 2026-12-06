# Designing Easy-to-Use Development, Testing, and Operations Profile Sets in Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chapter:** Profiles and Optional Services  
> **Lesson:** Designing Easy-to-Use Development, Testing, and Operations Profile Sets

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `profiles` controls **which optional services are included in a Compose run**, and why core services should usually not be given profiles.
2. Design three clear purpose-driven groups: **`dev`** for development tools, **`test`** for integration tests, and **`ops`** for controlled diagnostic/operational tools.
3. Activate profiles via `--profile` and `COMPOSE_PROFILES`, distinguishing profile selection from **explicit service targeting** on the CLI.
4. Predict which services run when no profile is enabled, when one or more profiles are enabled, and when directly calling a profiled service.
5. Design `depends_on` so core services do not depend on a service present only in an optional profile, avoiding inconsistent profile models.
6. Distinguish **selecting services via profiles** from **changing configuration across multiple `-f` files**: profiles do not automatically alter `ports`, `volumes`, or `environment` of running services.
7. Write and operate a dev/test/ops stack with an API, PostgreSQL, named volume, networks, secrets, and healthchecks; add dev proxy/Adminer, a smoke test job, and diagnostics via profiles.
8. Run one-off jobs with `docker compose run --rm` or `up --exit-code-from` flows, check exit codes, and clean up resources for the right project.
9. Review security risks, port conflicts, persistent data, parallel CI, and differences between laptops, runners, and operational environments.
10. Write a short runbook so teammates use the right profiles without having to memorize an unpredictable combination of commands.

## 1. The Problem: One Stack, Yet Not Every Service Is Always Needed

An application can have these components:

- **Mandatory:** API and PostgreSQL. They serve the primary flow and are always needed when starting the stack.
- **Development:** a proxy publishing the API on host loopback, Adminer to inspect the database, and a convenient shell for network checks.
- **Testing:** a container that runs smoke tests and then **exits** with a pass/fail exit code.
- **Operations:** a one-off DNS/HTTP diagnostic tool that does not need to run long-term.

If you dump everything into `compose.yaml` without separation, running:

~~~bash
docker compose up -d
~~~

can launch Adminer, diagnostic tools, and a one-off test container together. That causes several issues:

- Host ports for debug tools are published unnecessarily.
- A test job exiting `0` makes newcomers think a container crashed.
- CI or developers pull unused images, slowing down runs and coupling workflows to extra services.
- `ps` output becomes cluttered with components unrelated to the current task.
- An operational environment could accidentally expose an admin UI without proper authorization procedures.

**Compose profiles** solve the **service selection** part: only services needed for a given purpose are included in `up` or related commands.

However, profiles are **not** a firewall, user role, or security mechanism. They reduce accidental startup, yet anyone with Docker/Compose privileges can still intentionally run optional services.

### First Design Principle

> **Core is always ready, optional is enabled by purpose, and one-off jobs run via commands with a clear endpoint.**

The rest of this lesson shows how to turn that principle into a verifiable model.

## 2. What Is `profiles` and What Scope Does It Operate In?

Profile declarations live **inside a service**:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine

  debugger:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles:
      - dev
~~~

Here:

- `api` **has no `profiles`**, so it belongs to the core/unprofiled service group.
- `debugger` belongs to the active service set only when the `dev` profile is effective **or when that service itself is directly targeted** in supporting CLI operations.
- `profiles` is a **list of profile names**. Names typically use readable lowercase words and hyphens such as `dev`, `test`, `ops`.
- Profiles **do not rename services**. The service remains `debugger`; there is no new service named `dev_debugger`.

Running:

~~~bash
docker compose up -d
~~~

In a normal full-stack `up`, `api` is selected while `debugger` does not belong to any active profile and is not started.

Running:

~~~bash
docker compose --profile dev up -d
~~~

Both `api` and `debugger` are brought into the active service model via the `dev` profile.

### 2.1. Multiple Profiles on One Service Mean "OR"

~~~yaml
services:
  inspector:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles:
      - dev
      - ops
~~~

The `inspector` service is eligible when **`dev` or `ops`** is enabled. It **does not require both profiles to be enabled together**.

Do not assign both `dev` and `ops` thinking it means "only for developers with ops rights." Profiles have no authorization semantics, provide no AND condition, and perform no user authentication.

### 2.2. Unprofiled Services Do Not Mean Always Starting in Every Command

A core service without a profile is **eligible** during a full-stack `docker compose up`. Yet if you specifically run:

~~~bash
docker compose up -d api
~~~

Compose prioritizes the specified service and its required dependencies rather than necessarily starting every unrelated core service. Distinguish:

- **Eligibility**: is the service excluded by a profile?
- **Target selection**: does the command request the entire service set or a single service name?
- **Dependency graph**: which services does the selected service need to start?

These are three distinct factors.

### 2.3. Profiles Apply to Services, Not All Top-Level Resources

Sections such as:

~~~yaml
networks:
  backend: {}

volumes:
  dbdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

do not have a `profiles` field like services do. Profiles decide **which services participate**, while Compose creates/uses networks, volumes, and secrets according to references and their respective lifecycle rules.

Do not add `profiles` under `volumes.dbdata` expecting "the volume exists only when dev is enabled": that is not how standard profile organization works.

## 3. Designing an Easy-to-Remember Profile Set: `dev` / `test` / `ops`

A practical team convention:

| Group | Profile | Services that belong here | Common command | Principle |
| --- | --- | --- | --- | --- |
| Core | *Undeclared* | `api`, `db`, and required dependencies | `docker compose up -d` | Enough for the stack to run in minimal mode |
| Development | `dev` | Dev proxy, Adminer, debug shell | `docker compose --profile dev up -d` | Interactive convenience; never enabled by default in CI/ops |
| Testing | `test` | Smoke/integration test jobs | `docker compose --profile test run --rm integration-test` or `up --exit-code-from` | Clear exit code; do not pretend to be a daemon |
| Operations | `ops` | Controlled diagnostics/maintenance | `docker compose --profile ops run --rm diagnostics` | Task-driven; restrict privileges and scope |

### 3.1. Name by Purpose, Not by User Role

`dev` means **development purpose**, not "a service only developers may use." `ops` means **operational task**, not "only SREs can turn it on."

Real permissions come from Docker daemon access, CI/CD systems, secret stores, image registries, host/orchestrator policies, and application authentication.

### 3.2. Do Not Use Profiles to Replace Full Environment Configuration

A profile only selects services. It **does not automatically turn**:

~~~yaml
services:
  api:
    environment:
      LOG_LEVEL: info
~~~

into `LOG_LEVEL=debug` when `dev` is enabled, unless you explicitly design a different service/override. If the same `api` service needs different settings in dev and CI, use **Compose `-f` override files**, interpolation, or dedicated configuration mechanisms.

For example, they can be combined:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev up -d
~~~

Here:

- `-f` determines **the final model after merging files**.
- `--profile dev` determines **which profiled services are activated**.

Do not treat the two features as synonymous.

### 3.3. Name Single-Task Services by Action

Names like `integration-test`, `diagnostics`, or `migrate` are clearer than `helper1` or `extra`. If it is a one-shot job, give it a command that returns a clear exit code instead of adding `sleep infinity` just to make `up -d` look pretty.

For administrative tools capable of modifying data, beyond profiles you need approval workflows, backups, least privilege, and auditing.

## 4. Enabling Profiles via CLI and Environment Variables

### 4.1. The `--profile` Flag

~~~bash
docker compose --profile dev up -d
docker compose --profile test config
docker compose --profile ops run --rm diagnostics
~~~

Placing `--profile` at the `docker compose` command level before the subcommand is readable and consistent.

You can enable multiple profiles:

~~~bash
docker compose --profile dev --profile test config
~~~

This activates **the set of profiles** for that operation. Be careful when using `up` with multiple profiles because a one-off service in `test` could be run alongside dev tools.

### 4.2. The `COMPOSE_PROFILES` Variable

In Bash/Zsh:

~~~bash
export COMPOSE_PROFILES=dev
docker compose up -d
~~~

To enable multiple profiles, use a comma-separated list:

~~~bash
export COMPOSE_PROFILES=dev,test
docker compose config --quiet
~~~

In PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "dev"
docker compose up -d
~~~

When finished, **unset the variable** so subsequent Compose commands do not keep pulling in unintended profiles.

Bash/Zsh:

~~~bash
unset COMPOSE_PROFILES
~~~

PowerShell:

~~~powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
~~~

**Recommendation:** Use explicit `--profile` flags in READMEs, CI jobs, or runbooks so readers immediately see which profiles are active. `COMPOSE_PROFILES` is handy for continuous terminal sessions, yet leftover shell values easily cause later `up` commands to start extra services.

### 4.3. Inspecting Defined Profiles

~~~bash
docker compose config --profiles
~~~

This command is useful for viewing **profile names declared in the model**. A profile appearing in the configuration **does not mean all of them are enabled**.

To inspect the normalized model:

~~~bash
docker compose config
docker compose --profile dev config
~~~

After starting a stack, verify **which containers were created and their actual status** with:

~~~bash
docker compose ps -a
docker compose --profile dev ps -a
~~~

Do not infer solely from profile name lists or merely from pulled images.

### 4.4. Enabling All Profiles Is Not a Safe Default

Compose versions support wildcard activation via `--profile "*"`. That can include debug tools, one-off tests, and maintenance services all at once.

Do not use it as a shortcut to boot a development stack, especially in environments with Adminer or highly privileged diagnostic tools. Enable only **the profiles genuinely needed**.

## 5. Directly Targeting a Profiled Service: The Most Misunderstood Case

Suppose:

~~~yaml
services:
  api:
    image: nginx:1.27-alpine

  devshell:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: ["dev"]

  admin-ui:
    image: adminer:latest
    profiles: ["dev"]
~~~

When running:

~~~bash
docker compose up -d devshell
~~~

Compose allows **directly selecting `devshell` even without passing `--profile dev`** in matching service-targeting operations. Dependencies declared by that service are still evaluated per Compose rules.

What **must not be inferred**: a command targeting `devshell` will automatically start `admin-ui` just because both share the `dev` profile.

That is the difference between:

~~~bash
docker compose up -d devshell
~~~

and:

~~~bash
docker compose --profile dev up -d
~~~

The first is **targeting a specific service**. The second is **activating the entire eligible group of the `dev` profile** for a full-stack `up`.

### 5.1. Same Behavior for Test Jobs

~~~bash
docker compose run --rm integration-test
~~~

When `integration-test` declares the `test` profile, calling the service by name lets you run it without enabling the entire `test` profile. Other services in the same profile will not automatically launch merely for sharing the profile name.

For smoke tests, that is a convenient option: you only invoke the job you want to run, avoiding starting other test jobs added later.

### 5.2. Do Not Confuse "Direct Targeting" with "Every Service in the Profile"

| Command | Intent | What to watch for |
| --- | --- | --- |
| `docker compose up -d` | Core stack | Skips services present only in inactive profiles |
| `docker compose --profile dev up -d` | Entire dev group + core | Can start multiple debug services at once |
| `docker compose up -d devshell` | Target `devshell` and dependencies | Does not auto-start `admin-ui` in the same profile |
| `docker compose run --rm integration-test` | Run a one-off job | Does not mean every test service runs |
| `docker compose --profile test up` | Run services in the `test` profile | Can cause one-off jobs to exit while core keeps running |

## 6. `depends_on` with Profiles: Designing a Valid Model

Profiles can exclude a service from selection, yet dependencies remain **real relationships** in the configuration. This is where many initial designs break.

### 6.1. Good Pattern: Optional Depends on Core

~~~yaml
services:
  db:
    image: postgres:17-alpine

  api:
    image: nginx:1.27-alpine
    depends_on:
      - db

  adminer:
    image: adminer:latest
    profiles: ["dev"]
    depends_on:
      - db
~~~

In this example:

- `db` and `api` belong to core, with no profiles.
- `adminer` belongs to `dev` and depends on `db`.
- When `dev` is enabled, the DB is still selected as a core service, so the dependency direction is clear.

Note: this illustrates the **dependency graph**, not a complete DB configuration with passwords/volumes/healthchecks.

### 6.2. Anti-Pattern: Core Depends on a `dev`-Only Service

~~~yaml
services:
  api:
    image: nginx:1.27-alpine
    depends_on:
      - mock-gateway

  mock-gateway:
    image: nginx:1.27-alpine
    profiles: ["dev"]
~~~

Without enabling `dev`, `mock-gateway` is absent from the profile-selected service set while `api` still requires that dependency. The model can be treated as **inconsistent/invalid** when run in default mode.

Do not expect `depends_on` to automatically enable missing profiles to fix this configuration. Ways to improve it:

- If `mock-gateway` is always required, **remove its profile** to move it into core.
- If the API needs a real backend outside dev, configure per environment via overrides to swap dependencies/configs explicitly.
- If a mock service is needed only in dev, structure the model so **optional services depend on core**, or design services/profiles with consistent dependency sets.
- Revisit application-level logic: an API can tolerate a temporarily absent backend rather than turning its entire startup into a hard dependency.

### 6.3. Two Optional Services Depending on Each Other

Suppose `integration-test` belongs to `test` and needs `mock`:

~~~yaml
services:
  mock:
    image: nginx:1.27-alpine
    profiles: ["test"]

  integration-test:
    image: python:3.12-alpine
    profiles: ["test"]
    depends_on:
      - mock
~~~

Both belong to the same `test` profile. When `test` is enabled, they both sit inside a valid model under this condition.

If `mock` belonged only to `ops` while `integration-test` belonged only to `test`, enabling `test` alone could fail to satisfy the dependency. Specify **which set of profiles must be active together** rather than relying on "Compose will probably add it automatically."

### 6.4. Avoid Unpredictable Cross-Profile Dependency Chains

A model with tangled chains like `dev` → `test` → `ops` makes simple commands hard to read, especially when one-off jobs and background services are mixed.

Maintainable rules:

1. Core does not depend on optional.
2. Optional may depend on core.
3. If optional depends on another optional, they must have **compatible profile settings** or a documented, tested activation workflow.
4. Dependency readiness uses `healthcheck` and `depends_on.condition` where appropriate; never use profiles to simulate healthchecks.
5. If a test requires a test-only dependency, place both in the `test` profile or build explicit test fixtures.

## 7. Distinguishing Profiles from `--scale`, `-f`, and Project Name

| Feature | Answers the question | Example |
| --- | --- | --- |
| `profiles` | **Which services** are selected by purpose? | `dev`, `test`, `ops` |
| `-f` file merging | What is the **final configuration** of services/resources? | `-f compose.yaml -f compose.ci.yaml` |
| `--scale` | How many container replicas of a service? | `--scale worker=2` |
| `-p` / `COMPOSE_PROJECT_NAME` | Which **project** do resources belong to? | `-p shop_ci_42` |
| `depends_on` | Which services must be waited on/depended on at startup? | `condition: service_healthy` |
| `healthcheck` | Does the service pass its health probe? | HTTP `/ready` or `pg_isready` |
| `ports` | Is a container port published to the host? | `127.0.0.1:8088:80` |

A pipeline might use:

~~~bash
docker compose -p shop_ci_42 -f compose.yaml -f compose.ci.yaml --profile test up --abort-on-container-exit --exit-code-from integration-test
~~~

In that command:

- `-p` sets an isolated project namespace.
- Two `-f` files build the CI-tailored configuration.
- `--profile test` adds `integration-test` to the service set.
- `--exit-code-from integration-test` tells Compose to return the specified job's exit code when using `up` with the matching exit condition.

Profiles do not replace any of the other features.

## 8. Complete Lab: API + PostgreSQL with Optional `dev`, `test`, and `ops`

The lab intentionally features a **minimal core** and three optional groups:

<text color="secondary" size="sm">Assumed environment: Linux containers on Docker Engine or Docker Desktop with the Docker Compose plugin. Commands and paths for Windows containers must be designed separately.</text>

| Service | Profile | Role | Lifecycle |
| --- | --- | --- | --- |
| `db` | None | PostgreSQL, secret, named volume, healthcheck | Background |
| `api` | None | Python HTTP API, healthcheck, two internal networks | Background |
| `dev-proxy` | `dev` | Nginx publishing API on host loopback | Background during dev |
| `adminer` | `dev` | DB UI via host loopback | Controlled background |
| `devshell` | `dev` | Shell/network inspection utility | Background when needed |
| `integration-test` | `test` | HTTP and DB TCP smoke test | One-shot, exits |
| `diagnostics` | `ops` | DNS and HTTP checks over Compose network | One-shot, exits |

### 8.1. Directory Structure

~~~text
profiles-lab/
├── compose.yaml
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
├── dev/
│   └── nginx.conf
├── tests/
│   └── smoke.py
└── secrets/
    └── db_password.txt
~~~

Create directories in Bash/Zsh:

~~~bash
mkdir -p profiles-lab/{api,dev,tests,secrets}
cd profiles-lab
printf '%s' 'local-lab-secret-change-me' > secrets/db_password.txt
~~~

In PowerShell:

~~~powershell
New-Item -ItemType Directory -Force profiles-lab\api | Out-Null
New-Item -ItemType Directory -Force profiles-lab\dev | Out-Null
New-Item -ItemType Directory -Force profiles-lab\tests | Out-Null
New-Item -ItemType Directory -Force profiles-lab\secrets | Out-Null
Set-Location profiles-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) 'secrets/db_password.txt'),
  'local-lab-secret-change-me',
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

`.gitignore` file:

~~~gitignore
secrets/
.env
~~~

The password is a **local demo value**, never for production. Never put real secrets into Git or CI logs; having `profiles` does not restrict who can read source files if they already have host access.

### 8.2. `api/Dockerfile`

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`EXPOSE 8000` is metadata about the container port; it **does not publish** that port to the host. Here `api` declares no `ports`, and the `dev` profile provides the host path via a separate proxy service.

`api/.dockerignore` file:

~~~dockerignore
.git
.env
__pycache__
*.pyc
secrets/
~~~

### 8.3. `api/app.py`: Two Health Endpoints

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = int(os.getenv("DB_PORT", "5432"))


def database_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/live":
            code = 200
            payload = {"live": True}
        elif self.path == "/ready":
            ready = database_tcp_ready()
            code = 200 if ready else 503
            payload = {"ready": ready, "dbTcpReachable": ready}
        else:
            code = 404
            payload = {"error": "not found"}

        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"API listening on :8000; db={DB_HOST}:{DB_PORT}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

Explanation:

- `/live` proves the HTTP server is answering requests.
- `/ready` tests opening a **TCP** connection to `db:5432`, without authenticating the password or proving SQL execution succeeds.
- The API listens on `0.0.0.0:8000` inside the container so containers on the same network can reach it.
- There is no need to copy the DB password into the API image just to illustrate a TCP check.
- In real applications, readiness should reflect actual business requirements with reasonable timeouts.

### 8.4. `dev/nginx.conf` for the Dev Proxy

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Nginx sits **in front of the API** on the `frontend` network. `nginx.conf` is bind-mounted read-only from the host. `$host` and `$proxy_add_x_forwarded_for` are **Nginx** variables, not Compose variables: this file's contents are not YAML values subject to Compose interpolation.

### 8.5. `tests/smoke.py`

~~~python
import socket
import sys
import urllib.request

try:
    for path in ("/live", "/ready"):
        with urllib.request.urlopen(
            f"http://api:8000{path}",
            timeout=5.0,
        ) as response:
            if response.status != 200:
                raise RuntimeError(
                    f"{path} returned HTTP {response.status}"
                )
            print(f"PASS HTTP {path}: {response.status}")

    with socket.create_connection(("db", 5432), timeout=3.0):
        print("PASS TCP db:5432")

except Exception as exc:
    print(f"FAIL integration smoke: {exc}", file=sys.stderr)
    sys.exit(1)

print("PASS integration smoke")
~~~

The smoke test verifies:

- The API resolves via service name `api` on Docker DNS.
- `/live` and `/ready` return HTTP 200.
- PostgreSQL has a TCP listener on container port `5432`.

**Limitation:** TCP to Postgres is not authentication or a full SQL integration test. To test real queries, add a client/driver, a scoped test account, and isolated test data.

### 8.6. `compose.yaml`: Core + Three Profile Sets

~~~yaml
name: profiles_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pgdata:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 10s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: profiles-lab-api:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 10s

  dev-proxy:
    profiles: ["dev"]
    image: nginx:1.27-alpine
    volumes:
      - type: bind
        source: ./dev/nginx.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:8088:80"
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend

  adminer:
    profiles: ["dev"]
    image: adminer:latest
    environment:
      ADMINER_DEFAULT_SERVER: db
    ports:
      - "127.0.0.1:8089:8080"
    depends_on:
      db:
        condition: service_healthy
    networks:
      - backend

  devshell:
    profiles: ["dev"]
    image: alpine:3.21
    command: ["sleep", "86400"]
    networks:
      - frontend
      - backend

  integration-test:
    profiles: ["test"]
    image: python:3.12-alpine
    command: ["python", "/tests/smoke.py"]
    restart: "no"
    volumes:
      - type: bind
        source: ./tests/smoke.py
        target: /tests/smoke.py
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
      db:
        condition: service_healthy
    networks:
      - frontend
      - backend

  diagnostics:
    profiles: ["ops"]
    image: alpine:3.21
    command:
      - sh
      - -ec
      - "nslookup api; wget -qO- http://api:8000/live; wget -qO- http://api:8000/ready"
    restart: "no"
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pgdata: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.7. Why Is It Declared This Way?

**Core group:**

- `db` and `api` have no `profiles` → selected in default `up`.
- PostgreSQL has the `pgdata` volume to persist data across recreation; the secret file is granted per config.
- The API uses `depends_on.condition: service_healthy` to wait for DB healthcheck at initialization.
- The API has two networks; DB is only on `backend`. Only services attached to `backend` have a direct internal path to the DB in this topology.
- `backend.internal: true` increases external network isolation per driver/Engine, yet does not stop containers **on the same `backend`** from reaching the DB.

**`dev` group:**

- `dev-proxy` is a separate service publishing the API on host `127.0.0.1:8088`, without needing to alter `ports` on `api`.
- `adminer` publishes the DB UI on `127.0.0.1:8089`. This is a sensitive debug tool, so never enable it casually in operational environments.
- `devshell` helps run `wget`/`nslookup` or probe TCP between services in the lab.

**`test` group:**

- `integration-test` is a one-shot job, **exiting with code 0 or 1**.
- The test's dependencies are unprofiled `api` and `db`, so it is compatible when enabling only `test`.
- The test joins both networks to verify both HTTP API and DB TCP, without needing any host-published ports.

**`ops` group:**

- `diagnostics` is a one-shot command; it runs DNS/HTTP checks on `frontend`, **without mounting `docker.sock`, DB secrets, or the host filesystem**.
- It is not designed as a forever-running daemon or with privileges to modify the database.
- If real backup/restore is needed, build a dedicated runbook with backup targets, RBAC, quotas, and restore verification checks; never just slap on a profile and consider it authorized.

## 9. Exercise 1 — Starting Only the Core

Ensure you are in `profiles-lab` and `COMPOSE_PROFILES` is unset:

Bash/Zsh:

~~~bash
unset COMPOSE_PROFILES
docker compose config --quiet
docker compose config --profiles
docker compose build api
docker compose up -d
docker compose ps -a
~~~

PowerShell:

~~~powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
docker compose config --quiet
docker compose config --profiles
docker compose build api
docker compose up -d
docker compose ps -a
~~~

**Expected observations:**

- `db` and `api` are created/running in project `profiles_lab`.
- `dev-proxy`, `adminer`, `devshell`, `integration-test`, and `diagnostics` **are not started by the default `up -d` command alone**.
- `docker compose config --profiles` may still print `dev`, `test`, `ops` because those are **defined profiles**, not proof they are active.
- The API has no published host port yet; that does not stop API and DB from communicating over the Docker network.

Check logs:

~~~bash
docker compose logs --tail=30 db
docker compose logs --tail=30 api
~~~

Wait for services to become healthy. If your Compose plugin supports `--wait`:

~~~bash
docker compose up -d --wait
~~~

Do not treat `up -d` succeeding as proof the database is ready to process SQL; healthchecks and application-level checks provide that signal.

## 10. Exercise 2 — Enabling the Development Group

### 10.1. Activating the `dev` Profile

~~~bash
docker compose --profile dev config --quiet
docker compose --profile dev up -d
docker compose --profile dev ps -a
~~~

`dev-proxy`, `adminer`, and `devshell` are brought in alongside `db` and `api`. Starting core the first time may require pulling/building and waiting for DB health; subsequent runs normally reuse existing resources.

### 10.2. Testing the API from the Host Through the Proxy

Bash/Zsh with `curl`:

~~~bash
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

This is the path:

~~~text
Host 127.0.0.1:8088
        │ host published port
        ▼
dev-proxy (nginx:80)
        │ Docker DNS / frontend
        ▼
api:8000
        │ backend network
        ▼
db:5432
~~~

When `dev` is turned off and only core runs, the API can still respond to containers on `frontend`, yet the host no longer has port 8088 because `dev-proxy` is not running.

### 10.3. Inspecting from `devshell`

~~~bash
docker compose --profile dev exec devshell nslookup api
docker compose --profile dev exec devshell wget -qO- http://api:8000/live
docker compose --profile dev exec devshell wget -qO- http://api:8000/ready
~~~

Here, **container port 8000** is used, not host port 8088. The API does not need to publish a host port for two containers on the same network to call each other.

### 10.4. Checking the Adminer UI

On the **host machine**, open:

~~~text
http://127.0.0.1:8089
~~~

If using Adminer with the demo PostgreSQL instance:

| Field | Value |
| --- | --- |
| System | PostgreSQL |
| Server | `db` |
| Username | `app` |
| Database | `appdb` |
| Password | Contents of the demo secret file on the host |

Adminer connects to the DB via the `backend` network; the host does not need to publish `5432`. In real environments, Adminer access must be controlled and audited; loopback binding **is not an authentication mechanism**.

### 10.5. Selecting Only One `dev` Service Instead of the Whole Profile

To see the difference, on a lab project where earlier `dev` services have been cleaned up, you can run:

~~~bash
docker compose up -d dev-proxy
~~~

Compose can select `dev-proxy` directly along with required dependencies even without `--profile dev`, **yet that does not mean Adminer/`devshell` in the same profile automatically start**.

If you previously ran all of `dev`, other `dev` services may still exist, so start from a clean state or use `ps`/`logs` and command history to explain results. Avoid concluding "targeting enabled the whole profile" just from old containers still running.

## 11. Exercise 3 — Running the Smoke Test as a Proper One-Off

### 11.1. Start Core First, Then Invoke the Test with `run --rm`

Ensure DB and API are healthy:

~~~bash
docker compose up -d --wait
~~~

If your CLI lacks `--wait`, substitute `docker compose ps` and polling with a timeout.

Then:

~~~bash
docker compose run --rm --no-deps integration-test
~~~

What to observe:

- `integration-test` is **selected directly** even though `--profile test` was not passed.
- `--no-deps` here means **do not start dependencies**, because they were already prepared in the previous step. Omit `--no-deps` if you want Compose to evaluate starting dependencies per `run` semantics.
- `--rm` removes the temporary job container after execution; it is not a command to delete `pgdata`.
- `smoke.py` checks `/live`, `/ready`, and TCP to PostgreSQL, then returns an exit code.
- Whether API/DB remain running is unaffected by the test script exiting.

Expected output:

~~~text
PASS HTTP /live: 200
PASS HTTP /ready: 200
PASS TCP db:5432
PASS integration smoke
~~~

If connectivity fails, the test prints `FAIL` and exits non-zero; CI tools should use that exit code to mark the job failed.

### 11.2. Enabling the `test` Profile for an Exit-Code `up` Run

In an **isolated CI environment**, instead of starting core first and then `run`, you can use:

~~~bash
docker compose --profile test up --build --abort-on-container-exit --exit-code-from integration-test
~~~

This approach:

1. Starts `db` and `api` per dependencies/healthchecks.
2. Runs `integration-test` from the `test` profile.
3. When a container exits, `--abort-on-container-exit` tells Compose to stop related services in the `up` session.
4. `--exit-code-from integration-test` causes the command's exit status to reflect the test job's exit code.

Choose this for a **runner/test environment**; do not use it on a shared dev stack you intend to keep up all day. If another job enabled by the same profile exits early, abort handling can affect stop timing; design the `test` profile with one clear exit target.

### 11.3. Why Not Use `up -d` for Every Test Job?

~~~bash
docker compose --profile test up -d
~~~

This command can start `integration-test` and have the job exit `0`. Someone looking at `ps -a` sees an `Exited (0)` container and may think the environment broke. More importantly, the job's exit code **does not automatically become the exit code of `up -d`** so CI knows whether tests passed or failed.

Therefore:

- Single one-off test: prefer `run --rm` and check its exit code.
- Full-stack test pipeline: use `up --abort-on-container-exit --exit-code-from ...` in an isolated environment.
- Real daemon: use `up -d`, healthchecks, and an appropriate restart policy.

## 12. Exercise 4 — Running Diagnostics via the `ops` Profile

### 12.1. Invoking the Designated Job

~~~bash
docker compose --profile ops run --rm diagnostics
~~~

The command asks `diagnostics` to execute:

~~~text
nslookup api
wget -qO- http://api:8000/live
wget -qO- http://api:8000/ready
~~~

This check runs **from inside the Compose network**, without needing to publish the API to the host. The `diagnostics` container receives no database secret file or Docker daemon privileges in the lab config.

It can be invoked directly:

~~~bash
docker compose run --rm diagnostics
~~~

In service-targeting operations supported by Compose, specifying the exact name can activate a profiled service without enabling all of `ops`. Still, using `--profile ops` explicitly in runbooks helps readers immediately understand the command's intent.

### 12.2. Why Keep Diagnostics Off by Default?

A diagnostic tool can:

- Generate unnecessary traffic or logs.
- Consume additional images, networks, or resources.
- Contain maintenance commands if expanded later.
- Hold privileges/secrets exceeding those of a normal application service.

Keeping it in `ops` prevents **automatic startup** when users only need core, yet **does not turn it into a permission-protected tool**. In production, operations still require authorization, auditing, and approvals.

### 12.3. Note: `up -d --profile ops` Does Not Turn a One-Off Job into a Daemon

If you run:

~~~bash
docker compose --profile ops up -d
~~~

`diagnostics` runs its command once and exits. That is the right behavior for the job's command. Never "fix" it with `restart: always` to force a diagnostic tool into an endless loop.

If a **long-running monitoring agent** is needed, that is a separate service with a command, resource limits, and healthcheck designed for a daemon—not changing the semantics of a diagnostics job.

## 13. A Profile Is Not an Isolated Environment

### 13.1. Profiles Do Not Create Separate Docker Compose Projects

Both:

~~~bash
docker compose up -d
docker compose --profile dev up -d
~~~

normally use the same project name from `compose.yaml` unless you change `-p` or `COMPOSE_PROJECT_NAME`.

Consequences:

- `db` and `api` can be reused across the two invocations.
- Named volume `pgdata` also belongs to the same project.
- Enabling the `dev` profile adds services; it **does not clone the whole stack**.
- `test` and `ops` can see the existing data environment if connected to the corresponding networks.

If you want a test database **isolated** from the dev database, use appropriate project names/networks/volumes/secrets—such as `-p` and CI-managed seed/test data. Simply adding the `test` profile does not isolate data.

### 13.2. Profiles Do Not Override Core Service Configuration

Suppose you want the API to use:

- `LOG_LEVEL=debug` in development.
- `LOG_LEVEL=warn` in operations.
- A mock endpoint during testing.

Enabling `--profile dev` **does not change those variables automatically**. You need override files, environment variables, or dedicated service designs. For example:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev config
~~~

The dev file can override `api.environment.LOG_LEVEL`; the `dev` profile brings in the proxy/Adminer. The two mechanisms complement each other rather than replacing one another.

### 13.3. Profiles Do Not Make Services "Unreachable"

Even when Adminer is not running, the `db` database can still be reached by containers attached to the `backend` network if application and network policies allow.

When Adminer is enabled, binding its host port only to `127.0.0.1` reduces exposure compared to all interfaces, yet **does not replace authentication, firewalls, or segmentation**. Using profiles as the sole security fence is wrong.

### 13.4. Profiles Do Not Solve Availability or Restarts

Healthchecks/restarts and profiles belong to different layers:

- Profiles decide whether a service is **selected to be created/started**.
- Healthchecks decide whether a running container passes its probes.
- Restart policies decide Engine behavior when the main process exits per policy conditions.
- `depends_on` coordinates startup order/conditions inside the application model, not service discovery or comprehensive self-healing.

Never add `profiles: [ops]` to a service just to cure a restart loop or `unhealthy` state.

## 14. CI and Operations: Designing Reproducible Workflows

### 14.1. CI Should Invoke the Right Profile and Capture Exit Codes

An integration testing pipeline typically needs to:

1. Create a job-specific project name, e.g., `-p shop_ci_42`.
2. Provide secret files and variables needing interpolation in the runner environment.
3. Run `docker compose config --quiet` with **the exact file/profile set** about to be used.
4. Build images with controlled tags/digests/platforms.
5. Enable only `test`, running `up --exit-code-from integration-test` or `run --rm`.
6. Collect logs/health/inspect on test failure without logging secrets.
7. Clean up the exact project and handle named volumes per test data policy.

Example on a runner with Docker and a script that exits on non-zero status:

~~~bash
docker compose -p shop_ci_42 --profile test config --quiet
docker compose -p shop_ci_42 --profile test up --build --abort-on-container-exit --exit-code-from integration-test
docker compose -p shop_ci_42 --profile test down
~~~

**Important:** the final cleanup command may not execute if the CI shell exits immediately on the failed test command. In real pipelines, place cleanup in a `finally`/`always` step or a properly designed trap, and preserve logs/artifacts before cleanup.

Never run `down -v` on data that must be kept; if the database is ephemeral on an isolated runner, volumes may be removed under a clear policy after verifying ownership.

### 14.2. Project Names Do Not Isolate Host Ports

Two jobs with different project names that both enable `dev` will both try to publish:

~~~text
127.0.0.1:8088:80
127.0.0.1:8089:8080
~~~

on **the same Docker Engine**, causing a conflict. That is one reason CI should enable only the `test` profile when development UIs are unneeded.

If host ports are needed in CI, assign unique per-job ports or run test clients inside the network without publishing ports.

### 14.3. The `ops` Profile Must Not Be Enabled by Default in Production

A good operational runbook:

- States exact one-off commands, e.g., `docker compose --profile ops run --rm diagnostics`.
- Limits network connections, file mounts, secrets, and runtime privileges of `diagnostics`.
- Collects filtered, retention-bounded logs/events.
- Never mounts `/var/run/docker.sock` into diagnostic tools without clear justification, permissions, and safeguards.
- Adds rollback plans and approvals outside Compose if any tool has write/migration/backup capabilities.
- Never leaves `COMPOSE_PROFILES=ops` exported globally in a shell.

### 14.4. Combining `-f` When Configuration Genuinely Needs to Change

An advanced layout might use:

~~~text
compose.yaml        ─ core and optional profiles
compose.dev.yaml    ─ API overrides in dev (bind source, log level)
compose.ci.yaml     ─ overrides for test timeout, image digest, or test data
~~~

For dev:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev up -d
~~~

For CI:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml --profile test up --abort-on-container-exit --exit-code-from integration-test
~~~

When merging files, `-f` order matters; `docker compose config` is the checkpoint for the final model. If profiles are defined in an override file, ensure service names and the dependency graph remain consistent after merging.

## 15. Troubleshooting: When Profiles "Don't Behave" as Expected

| Symptom | Possible cause | Investigation step |
| --- | --- | --- |
| `up -d` does not create Adminer | Adminer sits in the disabled `dev` profile | `docker compose config --profiles`; run `--profile dev` |
| `up -d devshell` does not create Adminer | Targeted a specific service without activating peers in the same profile | Use `--profile dev up -d` when you want the whole group |
| Immediately after `up`, `integration-test` is `Exited (0)` | The `test` profile is enabled or the job ran earlier | Check `COMPOSE_PROFILES`, flags, command history |
| `depends_on` reports missing/invalid service | Core depends on optional excluded by profile, or incompatible profiles | Review dependency graph and profiles of both services |
| `config --profiles` lists `ops` yet `diagnostics` does not run | Command lists **defined** profiles, not active ones | Check command run and actual targets/profiles |
| Enabling `dev` fails because host `8088` is occupied | Another process/project publishes the same port | `docker compose ps`; adjust mapping or free port with proper authorization |
| `dev` is enabled yet `dev-proxy` returns 502 | API not ready, wrong DNS/port, or Nginx config | `docker compose logs dev-proxy api`; test `api:8000` from `devshell` |
| Adminer opens yet cannot log into DB | Wrong password, DB not ready, network/auth error | Check DB health, secret, and DB logs; do not blindly increase retries |
| Test fails yet CI still misses the failure | Used `up -d` instead of `run`/`--exit-code-from` | Check CI command's exit code capture |
| Enabling `test` stops core too | Used `up --abort-on-container-exit` in a shared dev project | Run tests in a separate CI project or use `run --rm` |
| Enabling `ops` causes `diagnostics` to exit immediately | Job is designed to run once | Check exit code/logs; do not force `restart: always` |
| Test data collides with dev data | Profiles share the same project/volume | Use a separate `-p`; seed/clean up test data |
| Same file behaves differently between shell and CI | Different `COMPOSE_PROFILES`, `-f`, project name, or env vars | Log exact command, `docker compose config`, and version |
| Old optional services persist after changing profiles | Containers created in an earlier run were never cleaned up | Inspect project containers; clean up right profile/project |
| `docker compose --profile "*" up` starts too much | Enabled all profiles, including sensitive tools/one-offs | Enable specific profiles; never use wildcard by default |
| Secret or volume behaves unexpectedly | Same project with different context/path, merged model, or wrong mount | `docker context show`, `docker compose config`, inspect mounts/secrets |
| Two CI jobs collide | Same project name, host port, or fixed-name volume | Separate project namespaces and minimize port publishing |

### Quick Diagnostic Flow

~~~text
Confirm exact command + COMPOSE_PROFILES + Docker context
                           │
                           ▼
docker compose config --profiles
                           │
                           ▼
Inspect profiles and depends_on of relevant services
                           │
                           ▼
docker compose --profile X config --quiet / config
                           │
                           ▼
If using -f, inspect merged model and interpolated variables
                           │
                           ▼
docker compose --profile X up/run according to service type
                           │
                           ▼
docker compose ps -a + logs + healthcheck
                           │
                           ▼
Verify network, ports, secrets, volumes, and exit code
~~~

Do not change `profiles`, `restart`, `depends_on`, and `ports` simultaneously before knowing which layer failed. Each change needs its own isolated check.

## 16. Profile Design Checklist for Real Projects

| Question | Passing criteria |
| --- | --- |
| With no profile enabled, is the minimal stack usable? | Core API/DB and mandatory dependencies start cleanly |
| Does core depend on optional? | **No**, or explicit override/dependency design exists |
| Does each profile have a concise purpose? | `dev`, `test`, `ops` documented in README |
| Do optionals depend properly on core? | Valid `depends_on` with healthchecks where needed |
| Do one-offs have clear exit codes? | Test/diagnostics return non-zero on failure |
| Are you using `up -d` for one-shot jobs? | Switch to `run --rm` or `--exit-code-from` |
| Do debug UIs start automatically on default `up`? | No |
| Do debug UIs publish broadly without need? | Loopback only when appropriate, still requiring auth |
| Do `ops` tools hold excessive privileges? | Never mount `docker.sock`/unneeded secrets |
| Are profiles used as security policy? | No; permissions live in infra/app layers |
| Do dev and test need separate DBs? | Use distinct project names/volumes/seeding |
| Are there host port collisions across jobs? | No; test internally over network when possible |
| Does CI pin command and file order? | Yes, `config --quiet` before running |
| Is `COMPOSE_PROFILES` cleared from the shell? | Yes, or explicit CLI flags are used |
| Does cleanup protect named volumes? | Never use `down -v` carelessly |
| Are startup/readiness checks present? | DB/API health and integration tests |
| Are instructions clear for targeting single debug services? | Specific targeting commands and dependency behavior understood |
| Are multiple profiles on one service needed? | If used, understood as OR, not AND |
| Is there a stop/recovery runbook? | Yes, without confusing `restart` with profile selection |

Within the `DEVOPS_DOCKER_COMPOSE` module, this checklist ensures services, networks, volumes, environment variables, secrets, and healthchecks are used **appropriately for their purpose**, backed by a single reproducible core configuration.

## 17. Questions and Practice Exercises

**Exercise 1 — Identifying core/optional.** An application has an API, PostgreSQL, Adminer, and a one-off backup container. Which services should have no `profiles`? Which should belong to `dev` or `ops`? Explain.

**Exercise 2 — Predicting behavior.** A config has unprofiled `api`, plus `devshell` and `adminer` both with `profiles: [dev]`. Compare `docker compose up -d`, `docker compose --profile dev up -d`, and `docker compose up -d devshell`.

**Exercise 3 — One service with multiple profiles.** Does `inspector.profiles: [dev, ops]` require enabling both `dev` and `ops` to run? If the goal is restricting who is allowed to use `inspector`, can profiles solve that?

**Exercise 4 — COMPOSE_PROFILES.** Write how to enable the `dev` profile in Bash and PowerShell, and how to clear the variable afterward. Why can a lingering variable in the shell cause subsequent `up` commands to unexpectedly start extra services?

**Exercise 5 — Valid `depends_on`.** Why is a core `api` service having `depends_on: [mock]` risky when `mock` belongs only to the `dev` profile? Propose a fix without forcing production to run a mock service.

**Exercise 6 — One-off test.** Write the command to run `integration-test` once after API/DB are healthy, obtain its exit code, and delete the test container. Why is `up -d` not the best way to check pass/fail in CI?

**Exercise 7 — Full-stack test.** Write the command enabling the `test` profile using `--exit-code-from integration-test` so CI receives the exit code and stops related services when the job finishes. Explain when you must not run this style against a shared dev stack.

**Exercise 8 — Lab practice.** Create all files in section 8. Run `docker compose up -d` with `COMPOSE_PROFILES` unset and record running services; enable `dev`, inspect the API via the Nginx proxy, and compare results.

**Exercise 9 — Networks and ports.** Why does `devshell` use `http://api:8000/live` instead of `http://api:8088/live`? When `dev` is off, is the API still reachable from containers on the right network?

**Exercise 10 — Adminer and security.** Name three risks if Adminer is enabled by mistake in an operational environment. Why are `profiles: [dev]` and `127.0.0.1` insufficient to replace authentication and Docker access controls?

**Exercise 11 — Ops workflow.** Run `diagnostics` once, check DNS and HTTP, and inspect its exit code. Why should you not force the `diagnostics` job to run forever with `restart: always`?

**Exercise 12 — Profiles do not split data.** When running `--profile test` in the same project as dev, does `pgdata` automatically switch to a new volume? If tests need separate data, how would you use `-p` and seeding/cleanup?

**Exercise 13 — Profiles vs. override files.** To have Adminer only in dev and change `api`'s `LOG_LEVEL` in CI, would you use `profiles` or `-f` files for each requirement? Write an illustrative pair of commands.

**Exercise 14 — Dependency error.** A `test`-profiled service depends on a mock in `ops`, yet you enable only `test`. Explain how the model can become inconsistent and how to redesign it.

**Exercise 15 — Parallel CI.** Two jobs use different `-p` names yet both enable `dev` and publish port 8088 on the same Engine. Why do they still collide? Propose how to avoid publishing host ports for tests.

**Exercise 16 — Lifecycle.** After enabling `dev` and later running a command with no profile, are previously created `dev` containers guaranteed to be deleted automatically? State how to observe state and clean up the right project without deleting `pgdata`.

**Exercise 17 — Profile review.** Write a minimal checklist so a teammate using the module for the first time knows how to: run core, enable dev, run a one-off test, run ops diagnostics, inspect logs/ps, and clean up safely.

**Exercise 18 — Incident scenario.** CI reports pass yet users discover `integration-test` never actually ran. Investigate `COMPOSE_PROFILES`, `--profile test`, `up -d`/`run`, exit codes, and logs. Specify what must change so the pipeline properly fails whenever the smoke test fails.

**Completion criteria:** You keep core **unprofiled**, design `dev`/`test`/`ops` by purpose, distinguish profile activation from service targeting, keep the dependency graph valid, run one-off jobs with commands that expose exit codes, and demonstrate the core stack still works when optional tools are turned off.

## Conclusion

Docker Compose profiles are a clean way to **select service groups by purpose** without duplicating the entire stack for development, testing, and operations. An ergonomic design typically keeps **core API/DB unprofiled**, `dev` for proxy/UI/debug shell, `test` for exit-code test jobs, and `ops` for one-off diagnostics. `--profile` and `COMPOSE_PROFILES` activate groups; **directly targeting a single service** selects only that service and its required dependencies rather than automatically enabling every service in the same profile. In particular, `depends_on` must match the selected service set. Profiles **do not automatically alter configs or separate data**, are not an authorization mechanism, and do not replace healthchecks/secrets/network segmentation. When combined properly with project names, override files, healthchecks, named volumes, and CI cleanup, teams get a reproducible, easy-to-use Docker Compose stack with low risk of accidentally enabling optional tools.
