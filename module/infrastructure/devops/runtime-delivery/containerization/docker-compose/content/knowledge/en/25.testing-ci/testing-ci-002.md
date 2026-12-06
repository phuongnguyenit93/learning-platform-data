# Separating Test Configuration from Personal Development Environments

## 1. The Problem: "Works on My Machine" Does Not Mean It Works in CI

A team develops an API with Docker Compose. On a laptop, the API returns HTTP 200, PostgreSQL has all the tables, and developers can edit source code live through a bind mount. When the same repository runs in CI, tests fail due to missing data, occupied host ports, or a missing environment variable.

The usual root cause is that the **personal environment has accidentally become part of the test system**:

- Source code only exists on the developer's machine or via a bind mount, not packaged into an image from the commit.
- A PostgreSQL named volume on the laptop contains tables, migrations, and seed data created manually earlier.
- `.env`, shell variables, secret files, or host paths depend on a personal machine.
- Dev configuration opens host ports, enables debug mode, and mounts directories absent on the CI runner.
- CI calls `docker compose up -d` and treats the container management command's exit code as the test result.
- Multiple jobs share the same Compose project name, sharing or accidentally deleting each other's containers, volumes, and networks.

**The goal is to separate development convenience from the strict requirements for reproducible testing.** Both still share a base configuration for services, networks, volumes, environment variables, and healthchecks; however, each environment has its own overlay, secret source, data lifecycle, and verification steps.

The lesson **"Separating Test Configuration from Personal Development Environments"** belongs to the **Testing and CI** chapter of the **DEVOPS_DOCKER_COMPOSE** module. This module covers declaring and operating multi-container stacks, handling dependencies, secrets, persistent data, and runtime incidents. This lesson builds a Python API + PostgreSQL + test runner stack with Docker Compose and demonstrates that CI does not depend on developer bind mounts or volumes.

After this lesson, you will be able to:

1. Classify settings into **base**, **dev**, or **CI**.
2. Use the proper `-f` order and `docker compose config` to inspect the effective configuration.
3. Distinguish `--env-file`, `environment`, service `env_file`, and secrets.
4. Use dedicated project names to isolate containers, networks, and named volumes for each CI job.
5. Build images from source, initialize the test database from versioned fixtures, and test the API over the internal network.
6. Wait for services to become healthy and capture the **test runner's exit code**, rather than confusing it with `up -d`.
7. Collect logs and clean up only **disposable CI resources** without destroying dev data.

> **Scope:** The lab uses PostgreSQL with dummy data and a minimal Python HTTP server. All volume-deletion commands apply only to new test projects owned by the operator and not using external volumes. Never run these commands against real databases.

## 2. Comparing Dev and CI Requirements

| Category | Personal Development | Automated Testing |
| --- | --- | --- |
| Purpose | Fast feedback, debugging, editing source | Consistent results tied to commit and test contract |
| Code | May use bind mounts or Compose Watch | Built into image from Git checkout; no personal source mount dependency |
| Network | May publish HTTP on host loopback | Tests call `api:8000` and `db:5432` over the Compose network |
| Database | Named volume retains data across sessions | Dedicated volume and seed fixtures from repository |
| Env | `DEBUG=1`, `DEV_ONLY=1` | `DEBUG=0`, no `DEV_ONLY` |
| Secrets | Uncommitted local files | Secrets provisioned by the runner at runtime, not in Git |
| Readiness | Developer can inspect manually | CI waits on healthchecks with a deadline |
| Test | Run ad hoc | Bounded job; non-zero exit code fails the pipeline |
| Cleanup | Keep data needed for development | Collect evidence then remove disposable resources |

For example, an API might output:

```text
Dev: mode=dev, debug=1, dev_only=1
CI:  mode=ci,  debug=0, dev_only=unset
```

What matters is not just different values, but that **CI needs no knowledge of personal files or stale laptop data** to boot and test.

### 2.1. Base Should Hold Safe Shared Defaults

A base `compose.yaml` should describe services, build contexts, healthchecks, named volumes, and secret contracts. Local conveniences like host ports, debug flags, and source bind mounts belong in a separate dev file.

Avoid putting `container_name`, global `volumes.name`, absolute host source bind mounts, or `0.0.0.0:...` host ports in base unless needed. They make multi-project isolation harder, and a CI file layered later usually **does not automatically strip them** during merging.

### 2.2. CI Is Not "Dev Overlay Plus Tests"

Do not casually run:

```bash
docker compose -f compose.yaml -f compose.dev.yaml -f compose.ci.yaml up
```

Compose merges field by field according to rules; having CI listed last does not automatically wipe all dev ports and bind mounts. If the CI overlay omits `ports` and `volumes`, mounts and ports added by dev can remain in the effective model.

The right combinations here are **base + dev** or **base + CI**, never all three files at once.

## 3. File Separation and Execution Flow Diagram

```mermaid
flowchart TD
    A["Source + Dockerfile + versioned SQL fixture"] --> B["compose.yaml - shared base"]
    B --> C["compose.dev.yaml"]
    B --> D["compose.ci.yaml"]
    E["env/dev.env + dev secret file"] --> C
    F["env/ci.env + runner secret"] --> D
    C --> G["Project demo-dev<br/>bind source + host port + dev volume"]
    D --> H["Project ci-<job-id><br/>built image + fresh volume"]
    H --> I["API and DB healthy"]
    I --> J["One-off test: HTTP + SQL assertions"]
    J --> K["Exit code + logs/artifact + CI cleanup"]
```

Path for dev:

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

Path for CI:

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml config
```

Keep the **same `-p`, `--env-file`, `-f` file set, file order, profiles, and Docker context** across `config`, `build`, `up`, `run`, `logs`, and `down`. A `config` check from project A does not prove project B was created properly.

### 3.1. Why Pass Files Explicitly with `-f`?

A Compose project can automatically load a conventional override file like `compose.override.yaml` when no files are specified. CI needs an **auditable** model, so specify files explicitly:

```bash
-f compose.yaml -f compose.ci.yaml
```

Later files override/merge onto earlier ones per Compose rules. `environment` mappings may retain base keys not re-declared; `ports` sequences have their own uniqueness keys; mounts targeting the same path can have their source replaced. **Read the final output with `docker compose config`**, rather than guessing from individual files.

### 3.2. Project Name Is Also Part of the Environment Contract

With `-p demo-dev`, the named volume `db_data` is typically named `demo-dev_db_data`; with `-p ci-demo-001`, it is typically named `ci-demo-001_db_data`. Docker labels resources with the project.

However, `-p` does not isolate resources explicitly declared as global, such as:

```yaml
volumes:
  db_data:
    name: shared_db_data
```

This snippet illustrates an **anti-pattern** when two independent jobs must run concurrently: a fixed name can direct both projects to the same volume.

## 4. Four Layers of Environment Configuration to Distinguish

### 4.1. `--env-file` and `.env` Serve Compose Interpolation

Example in base:

```yaml
secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE via --env-file}"
```

And in `env/ci.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/ci-db-password.txt
```

`--env-file env/ci.env` supplies variables for Compose to **interpolate paths** in `file:`. It does not embed the password inside the YAML, nor does it automatically inject every env-file variable into the application container.

Variables exported in the shell can take higher precedence than env-file values during interpolation. In CI, control runner environment variables; do not leave a leftover `DB_PASSWORD_FILE` from a personal shell.

### 4.2. `environment` Supplies Values at Container Creation

```yaml
services:
  api:
    environment:
      APP_MODE: ci
      DEBUG: "0"
```

This defines the runtime environment of the `api` container. It is distinct from shell variables of the operator running Compose. After editing `environment`, `docker compose restart api` does **not** update the old container's environment; you need `up` so Compose applies the model and recreates the container as needed.

### 4.3. Service `env_file:` Differs from CLI `--env-file`

```yaml
services:
  api:
    env_file:
      - ./env/runtime-api.env
```

A service's `env_file` adds environment variables to the container. It is not synonymous with the CLI `--env-file`. On key collisions, precedence rules and service `environment` apply. If the file contains real secrets, values can be exposed via `docker compose config` or runtime metadata; use secrets for sensitive data.

### 4.4. Secret Files and PostgreSQL's Run-Once Init Rule

The lab uses `POSTGRES_PASSWORD_FILE=/run/secrets/db_password` so PostgreSQL reads its password from the mounted secret. The host source path differs between dev and CI.

For a PostgreSQL cluster **already initialized on a volume**, changing the password file or `POSTGRES_DB` **does not automatically change** existing roles, passwords, or databases. These variables govern initial initialization. CI creates a fresh volume for a deterministic test state; dev can keep an existing volume with working data.

## 5. Lab Preparation and Directory Structure

### 5.1. Requirements

- Running Docker Engine and Compose V2 supporting `depends_on: service_healthy` and `up --wait`.
- Ability to pull `python:3.12-alpine` and `postgres:16-alpine`.
- Permission to use host port `127.0.0.1:8088` for dev testing; if occupied, pick another port consistently.
- Create a fresh lab directory, e.g., `compose-dev-ci-lab/`. Do not reuse a project name or named volume containing real data.
- Never use production passwords in examples, logs, or CI artifact files.

### 5.2. Complete Directory Tree

```text
compose-dev-ci-lab/
├── compose.yaml
├── compose.dev.yaml
├── compose.ci.yaml
├── .gitignore
├── env/
│   ├── dev.env
│   └── ci.env
├── secrets/                         # Do not commit
│   ├── dev-db-password.txt
│   └── ci-db-password.txt
├── api/
│   ├── Dockerfile
│   └── app.py
└── db/
    ├── Dockerfile
    └── init/
        └── 001-seed.sql
```

Create the directories in bash/zsh:

```bash
mkdir -p env secrets api db/init
```

### 5.3. `.gitignore` File

```gitignore
secrets/
artifacts/
*.dump
*.log
__pycache__/
*.pyc
```

`.gitignore` only reduces accidental commits; it **does not encrypt** secrets, protect against users with host read access, or scrub content already in Git history. Real pipelines require CI permissions, secret scanning, and rotation policies.

### 5.4. Two Env Files Containing Only Secret Paths

File `env/dev.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/dev-db-password.txt
```

File `env/ci.env`:

```dotenv
DB_PASSWORD_FILE=./secrets/ci-db-password.txt
```

Create two **dummy passwords exclusively for the local lab**:

```bash
printf '%s\n' 'lab-dev-password-change-me' > secrets/dev-db-password.txt
printf '%s\n' 'lab-ci-password-change-me' > secrets/ci-db-password.txt
chmod 600 secrets/dev-db-password.txt secrets/ci-db-password.txt
```

On Windows PowerShell, create text files in an editor with a single-line password, save as UTF-8, and manage permissions with ACLs instead of `chmod`. These dummy values are for test environments only; **never use them as real CI/production credentials**.

In real CI, the runner fetches the password from a secret store and writes the file to the right workspace path during the job; do not commit or print password values. Afterward, delete the secret file in an appropriate cleanup step.

## 6. Python API: Same Code, Different Responses per Environment

### 6.1. `api/app.py`

```python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/ready":
            body = b"ready\n"
        elif self.path == "/":
            body = (
                f"app=demo\n"
                f"mode={os.environ.get('APP_MODE', 'unset')}\n"
                f"debug={os.environ.get('DEBUG', 'unset')}\n"
                f"dev_only={os.environ.get('DEV_ONLY', 'unset')}\n"
            ).encode("utf-8")
        else:
            self.send_error(404)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


print("API starting on port 8000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

`/ready` serves the HTTP healthcheck. The `/` endpoint returns `APP_MODE`/`DEBUG`/`DEV_ONLY` so tests can verify configuration. The demo API **does not connect to the DB**, so the test job actively verifies PostgreSQL separately. In a real application, API readiness may need to check essential dependencies.

### 6.2. `api/Dockerfile`

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py /app/app.py
EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
```

The Dockerfile packages `app.py` from the source checkout into the image. CI runs the image built from code/commit; no host source bind mount is needed. Dev can still bind mount `api/` onto `/app` for rapid code edits.

**Note:** This Python script has no autoreloader. A bind mount makes new files visible in the container, but replacing already-imported/running Python code still requires a restart or a suitable dev watcher.

## 7. Versioned PostgreSQL Seed in the DB Image

### 7.1. `db/Dockerfile`

```dockerfile
FROM postgres:16-alpine
COPY init/001-seed.sql /docker-entrypoint-initdb.d/001-seed.sql
```

The script is baked into the image rather than only bound from a personal folder. CI can stand up the cluster and initial data using an image built from the repository.

### 7.2. `db/init/001-seed.sql`

```sql
CREATE TABLE ci_marker (
    id integer PRIMARY KEY,
    note text NOT NULL
);

INSERT INTO ci_marker (id, note)
VALUES (1, 'seed-v1');
```

With the official PostgreSQL image, scripts in `/docker-entrypoint-initdb.d/` execute during **new cluster initialization**, not as migrations re-run on every `up`. Therefore:

- CI uses a fresh volume → gets the `ci_marker` table and one `seed-v1` row.
- Old dev volume → keeps the actual data in the dev volume; editing the script does not rerun it automatically.
- Recreating the container does not automatically create a fresh named volume.

CI tests will verify both content and row count:

```sql
SELECT note FROM ci_marker WHERE id = 1;
-- seed-v1

SELECT COUNT(*) FROM ci_marker;
-- 1
```

In real projects, test data needs versioning, a migration workflow, and clear business assertions; never use developer data as the default fixture.

## 8. Base Configuration `compose.yaml`

```yaml
services:
  api:
    build:
      context: ./api
    environment:
      APP_MODE: base
      DEBUG: "0"
    expose:
      - "8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - |
          import urllib.request
          urllib.request.urlopen(
              "http://127.0.0.1:8000/ready", timeout=2
          ).close()
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 3s
    restart: "no"

  db:
    build:
      context: ./db
    environment:
      POSTGRES_DB: appdb
      POSTGRES_USER: appuser
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U appuser -d appdb"]
      interval: 3s
      timeout: 3s
      retries: 15
      start_period: 10s
    restart: "no"

volumes:
  db_data:

secrets:
  db_password:
    file: "${DB_PASSWORD_FILE:?set DB_PASSWORD_FILE via --env-file}"
```

**Explanation of configuration choices:**

- Base publishes no host ports and bind-mounts no personal source. Services on the same network communicate via `api:8000` and `db:5432`.
- `api` uses a Python healthcheck calling `127.0.0.1:8000/ready` **inside the container itself**, not through the host.
- `db` uses `pg_isready` to check PostgreSQL's ability to accept TCP connections. It does not confirm tables or fixtures exist; SQL assertions are required.
- `db_data` is a named volume, project-namespaced by default; no global `name` is set.
- `POSTGRES_PASSWORD_FILE` points to the secret mount inside the container; the host source file is selected by the interpolated variable.
- `restart: "no"` lets process failures surface clearly in the lab; production restart policies are a separate concern.
- `expose` does not publish host ports; inter-service network connectivity does not depend on host port mappings.

The demo API does not require the DB to serve requests, so base does not declare an artificial `api.depends_on: db`. The test runner genuinely depends on both services and uses `service_healthy`.

## 9. Dev Overlay `compose.dev.yaml`

```yaml
services:
  api:
    environment:
      APP_MODE: dev
      DEBUG: "1"
      DEV_ONLY: "1"
    ports:
      - "127.0.0.1:8088:8000"
    volumes:
      - type: bind
        source: ./api
        target: /app
        read_only: true
        bind:
          create_host_path: false
```

Only dev includes:

- `APP_MODE=dev`, `DEBUG=1`, `DEV_ONLY=1` for convenient inspection.
- Host port `8088` bound only on loopback `127.0.0.1`, not open on all interfaces.
- Bind mount `./api:/app:ro` so editor changes appear inside the container.
- `create_host_path: false` to avoid silently creating an empty host directory if the source does not exist.

Because source is bind-mounted, editing `api/app.py` on the host updates the file in the container; however, Python does not automatically reload running code. You can run `docker compose restart api` or use an appropriate Compose Watch workflow. If you change `ports`/`environment` in Compose YAML, you must run `up` to apply the new container configuration, not just restart.

## 10. CI Overlay `compose.ci.yaml`: A Test Job That Truly Returns Failure Codes

```yaml
services:
  api:
    environment:
      APP_MODE: ci
      DEBUG: "0"

  test:
    image: postgres:16-alpine
    profiles: ["test"]
    restart: "no"
    depends_on:
      api:
        condition: service_healthy
      db:
        condition: service_healthy
    environment:
      EXPECTED_MODE: ci
    secrets:
      - db_password
    entrypoint: ["/bin/sh", "-ec"]
    command:
      - |
        set -eu
        export PGPASSWORD="$$(cat /run/secrets/db_password)"

        note="$$(psql -h db -U appuser -d appdb -tA \
          -v ON_ERROR_STOP=1 \
          -c 'SELECT note FROM ci_marker WHERE id = 1')"
        if [ "$$note" != "seed-v1" ]; then
          echo "TEST_FAIL: seed marker mismatch" >&2
          exit 31
        fi

        count="$$(psql -h db -U appuser -d appdb -tA \
          -v ON_ERROR_STOP=1 \
          -c 'SELECT COUNT(*) FROM ci_marker')"
        if [ "$$count" != "1" ]; then
          echo "TEST_FAIL: database is not clean" >&2
          exit 32
        fi

        body="$$(wget -q -O - http://api:8000/)"
        printf '%s\n' "$$body" |
          grep -Fx "mode=$$EXPECTED_MODE" >/dev/null || {
            echo "TEST_FAIL: wrong API mode" >&2
            exit 33
          }
        printf '%s\n' "$$body" |
          grep -Fx "debug=0" >/dev/null || {
            echo "TEST_FAIL: debug must be disabled" >&2
            exit 34
          }
        printf '%s\n' "$$body" |
          grep -Fx "dev_only=unset" >/dev/null || {
            echo "TEST_FAIL: dev-only config leaked into CI" >&2
            exit 35
          }

        echo "TEST_PASS: API and database match CI contract"
```

**Meaning of easily overlooked details:**

1. `test` appears only in the CI overlay; dev never loads it.
2. `profiles: ["test"]` prevents the test runner from starting during a default `up`; the pipeline selects the profile explicitly when running the job.
3. `depends_on: service_healthy` requires API and DB to pass healthchecks during dependency startup. Assertions must still run to verify actual data/runtime mode.
4. `entrypoint: ["/bin/sh", "-ec"]` runs the script via shell, stopping on critical command errors. A single-element list `command` supplies the entire script body to `-c`.
5. `postgres:16-alpine` includes `psql`; the example also uses Alpine's `wget` and `grep` utilities. If you change the test image, verify which tools are actually installed.
6. `PGPASSWORD` is read from the secret file **inside the test container**, not hardcoded in YAML. It may still be visible to users with privileges over the process/environment; production systems should evaluate stronger secret solutions.
7. The `$$` in Compose `command` **is not a typo**: it is how Compose escapes `$` so the shell inside the container receives `$note`, `$EXPECTED_MODE`, or `$(...)` as intended rather than Compose interpolating from the runner's shell.
8. Exit codes `31`–`35` are **defined by this test script** to distinguish failure types, not Docker Engine error codes.
9. Tests call `http://api:8000/` and `db:5432` on the project's default network, **with no host ports published**.

The test runner verifies the SQL marker, fixture row count, API mode, debug flag, and absence of the dev flag. This is the difference between "services started" and "the stack satisfies the test contract."

## 11. Reading the Final Configuration Before Running

### 11.1. Dev Preflight

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config --quiet

docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml config
```

Inspect the final model:

| Property | Dev |
| --- | --- |
| `api.environment.APP_MODE` | `dev` |
| `api.environment.DEBUG` | `1` |
| `api.environment.DEV_ONLY` | `1` |
| `api.ports` | Mapping `127.0.0.1:8088:8000` present |
| `api.volumes` | Bind source `./api` → `/app` present |
| `secrets.db_password.file` | Dev password file |
| `test` service | Absent from dev model |

### 11.2. CI Preflight

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --quiet

docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config
```

Inspect the final model:

| Property | CI |
| --- | --- |
| `api.environment.APP_MODE` | `ci` |
| `api.environment.DEBUG` | `0` |
| `api.environment.DEV_ONLY` | **Absent** |
| `api.ports` | **No host ports published** |
| `api.volumes` | **No dev source bind mount** |
| `db.volumes` | Named volume scoped to project `ci-demo-001` |
| `secrets.db_password.file` | CI password file provisioned by runner |
| `test` service | Has assertion script, profile `test`, depends_on healthy |

**Do not print the full `config` to public CI logs** if a real model contains passwords, tokens, or sensitive paths in environment variables. Use `config --quiet` to validate and extract only the fields truly needed.

### 11.3. Optional Invariant Check via JSON

On runners with `jq`, an optional check can be used:

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --format json |
  jq -e '
    .services.api.environment.APP_MODE == "ci"
    and .services.api.environment.DEBUG == "0"
    and (.services.api.environment.DEV_ONLY == null)
    and ((.services.api.ports // []) | length == 0)
    and ((.services.api.volumes // []) | length == 0)
  '
```

`jq -e` returns non-zero if the invariant fails. This lets the pipeline detect early if dev host ports/bind mounts leak into CI. `jq` is not required for the lab; if unavailable, read the YAML/JSON output and check manually.

**Limitations of `config`:** It does not build images, grant permission to read secret files, bind host ports, run healthchecks, or prove the database has fixtures. The next sections must verify runtime behavior as well.

## 12. Running Dev and Confirming Personal Settings Apply Only to Dev

### 12.1. Standing Up the Dev Project

In the lab directory:

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  up -d --build --wait --wait-timeout 120 db api

docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml ps

curl -fsS http://127.0.0.1:8088/
```

`up -d --build` builds both images from source and starts API/DB. Depending on the system, Docker may use build cache; this does not remove the requirement that code exist in the build context. `--wait` waits for services with healthchecks to become healthy per the Compose model.

If Windows PowerShell aliases `curl` to `Invoke-WebRequest`, use:

```powershell
curl.exe -fsS http://127.0.0.1:8088/
```

Expected response:

```text
app=demo
mode=dev
debug=1
dev_only=1
```

HTTP is published on `127.0.0.1:8088` on the Docker host; inside the container, the server listens on port 8000. Another service on the same Compose network calls `api:8000`, not `127.0.0.1:8088`.

### 12.2. Checking That Dev PostgreSQL Is Seeded

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "TABLE ci_marker;"
```

Expected output on a **newly created volume**:

```text
 id |  note
----+---------
  1 | seed-v1
```

Here `psql` runs **inside the PostgreSQL container itself**, using a local connection per the lab image's default authentication configuration. The CI test runner later connects over TCP from a different container and reads the secret file to authenticate.

If the table is missing even though DB reports healthy, inspect the DB Dockerfile, init SQL, logs, and whether the dev volume is truly new. Do not delete the volume before confirming it holds no data worth keeping.

### 12.3. Intentionally Adding Dev-Only Data

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec -T db psql -U appuser -d appdb -v ON_ERROR_STOP=1 \
  -c "INSERT INTO ci_marker (id, note) VALUES (2, 'dev-only');"

docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "SELECT COUNT(*) FROM ci_marker;"
```

Dev now has **2 rows**. This is an intentional step to create personal state. If CI is truly isolated, the CI database will **still have only one `seed-v1` row**.

If you rerun the lab on a dev volume that already has row `id=2`, the INSERT may fail on primary key collision; do not fix this by unconditionally deleting the volume. Inspect existing data, or pick a fresh dev lab project name if you want to rehearse from scratch.

### 12.4. Verifying the Bind Mount Exists Only in Dev API

Bash/zsh:

```bash
cid="$(docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml ps -q api)"

docker inspect --format '{{json .Mounts}}' "$cid"
```

With PowerShell:

```powershell
$cid = docker compose -p demo-dev --env-file env/dev.env -f compose.yaml -f compose.dev.yaml ps -q api
docker inspect --format '{{json .Mounts}}' $cid
```

In `.Mounts`, you will see a host source pointing to the `api` directory, destination `/app`, and read-only permission. This is an **intentional difference** solely for dev. If you later see the same bind source in the CI project, check the `-f` file set: CI loaded the wrong overlay.

## 13. Running Isolated CI on the Same Docker Engine

### 13.1. Choosing an Unused Project Name

In the lab we use:

```text
dev project = demo-dev
CI project  = ci-demo-001
```

Before running, make sure `ci-demo-001` is not an existing project holding data you need to keep. In real CI, derive a unique name from a valid run/job ID, e.g. `ci-4821-2`, and never reuse it across parallel jobs.

### 13.2. Validating the Exact CI Model

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --quiet
```

Because `--env-file env/ci.env` is specified, `DB_PASSWORD_FILE` is interpolated from the CI source, **unless the shell has a higher-precedence value**. Check for that if the output shows an unexpected secret path.

### 13.3. Building and Waiting for Both Backend Services

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test \
  up -d --build --wait --wait-timeout 120 db api

docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test ps
```

Explanation:

- `--build` tells Compose to build services with a build context according to the current build and cache workflow; CI images carry code/SQL from the repository, **without needing developer bind mounts**.
- `--wait` waits for API/DB to reach running/healthy per their healthchecks.
- `--wait-timeout 120` sets a 120-second deadline. If DB initialization is too slow or healthchecks fail, the CLI returns failure.
- Specifying `db api` prevents `test` from running automatically in this step even though its profile is enabled.
- CI publishes no HTTP port to the host, so do **not** test with `curl http://127.0.0.1:8088` to verify the CI API. Port 8088 belongs to the **dev project**.

**A scenario that causes a false positive:** If you check `curl :8088` after bringing up CI, the HTTP response will still be `mode=dev` because the request hits the dev project. That is why CI tests must run **from a container in the same project**, calling `api:8000` by service DNS.

### 13.4. Running the Test Job and Capturing the Real Exit Code

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test \
  run --rm --no-deps test
```

When all assertions pass:

```text
TEST_PASS: API and database match CI contract
```

This output comes from the **test runner**, not from Docker creating the container. If the SQL seed is wrong, test data is dirty, or dev flags leak into CI, the shell exits with `31`, `32`, `33`, `34`, or `35`. The pipeline must treat any non-zero code as a failure.

`--no-deps` is appropriate here because we already started `db` and `api` and verified readiness with `up --wait`. If running the test directly from scratch without bringing up the backend first, omit `--no-deps` so Compose handles dependencies, or implement an equivalent setup step.

**Important about `--rm`:** The one-off container is removed once finished. Save stdout/stderr and the exit code of `run` in CI logs/artifacts **before** they are lost; do not rely on `docker compose logs test` being able to read a deleted container.

### 13.5. Verifying No Shared Dev Data

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  exec -T db psql -U appuser -d appdb \
  -c "SELECT COUNT(*) FROM ci_marker;"

docker volume ls --filter label=com.docker.compose.project=demo-dev
docker volume ls --filter label=com.docker.compose.project=ci-demo-001
```

Expected:

- `demo-dev` may have two rows if you inserted `dev-only`.
- `ci-demo-001` has exactly **one** row from the fresh cluster seed.
- Named volumes are typically named `demo-dev_db_data` and `ci-demo-001_db_data`, with the same mount target but **different sources**.

To compare both runtime containers:

```bash
api_id="$(docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml ps -q api)"

db_id="$(docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml ps -q db)"

docker inspect --format '{{json .Mounts}}' "$api_id"
docker inspect --format '{{json .Mounts}}' "$db_id"
```

The CI API is expected to have no host bind source `./api`. The CI DB uses the CI project's named volume. Do not print the full `.Config.Env` if it could expose sensitive information.

## 14. Test Data Lifecycle: Init, Migration, Seed, and Cleanup

### 14.1. Why Does CI Need a Fresh Database?

Dev databases accumulate state over time: developer-created rows, previously migrated schemas, altered roles/passwords, caches, or sequence IDs. Tests run against it can suffer from:

- **False positives:** Passing because tables/rows already exist, even though the new version's init/migration is broken.
- **False negatives:** Failing because personal data violates constraints or causes duplicate keys.
- **Flakiness:** Two developers or test jobs writing to the same database.
- **Security risks:** Uncontrolled test data that may contain real user information.

CI should use versioned fixtures reproducible from a known state.

### 14.2. PostgreSQL Init Scripts Are Not Repeatable Migrations

In the lab, the SQL file is `COPY`ed into the DB image, yet only runs when the official entrypoint initializes a fresh cluster. Therefore:

- Editing `001-seed.sql` and rebuilding the DB image **does not wipe or re-seed a named volume that already has a cluster**.
- `docker compose up --force-recreate db` only recreates the container; it does not create a fresh volume.
- `docker compose down` preserves named volumes by default.
- `docker compose down --volumes` can delete data; use it only after confirming the resources are **disposable CI** resources.

This is why independent project names and isolated volumes matter more than "running `up` repeatedly."

### 14.3. Migrations and Fixtures Should Have Explicit Versions

In a real system, a typical flow looks like:

```text
CI builds DB image
      |
      v
Initialize test cluster
      |
      v
DB passes basic healthcheck
      |
      v
Migration job (exit 0) → expected schema version
      |
      v
Versioned seed fixture (and idempotency check if needed)
      |
      v
API and test runner execute integration assertions
```

A bounded migration job can use `depends_on: condition: service_completed_successfully` ahead of services that need the schema. Do not use `service_started` or `pg_isready` alone to claim migrations finished. Real migrations must manage transactions, locking, permissions, rollbacks, and schema compatibility.

### 14.4. Use a New Project to Test From Scratch

If you rerun CI with `-p ci-demo-001` while the old volume remains, data may persist and skew tests. For a fresh rehearsal:

1. Pick a new project name with no existing volume.
2. Use the exact SQL/source versions and images.
3. Build, initialize, and check fixtures.
4. Run tests and collect logs.
5. Clean up only the disposable project for **that run**.

Do not set a global volume name that forces projects to share storage, and do not manually tweak data until tests pass: doing so hides bootstrap/migration bugs.

## 15. Readiness and Exit Codes Are Two Independent Gates

### 15.1. Container Started Is Not Application Ready

A PostgreSQL container can be `running` while still initializing its cluster. A Python API can be running before opening its HTTP listener. Thus, short-form `depends_on` lists or `condition: service_started` only guarantee the dependency started first — **not** that it is ready to handle requests.

For services needing specific readiness, use `condition: service_healthy` with a suitable healthcheck. The lab has:

- An API HTTP healthcheck against `/ready`.
- A DB `pg_isready` healthcheck over TCP.
- A test runner depending on both healthchecks.

Healthchecks reflect only what they measure; a healthy DB does not prove `ci_marker` exists, so tests still require SQL checks.

### 15.2. `up --wait` Is Not a Passing Test

`up -d --wait` waits for started services to reach running/healthy per Compose logic, **without checking**:

- Whether `APP_MODE=ci` or `DEBUG=0`.
- Absence of `DEV_ONLY`.
- Whether seed data is accurate.
- Whether schemas/roles/permissions fit the business flow.
- Whether HTTP requests continue succeeding over time.

You must run the test runner after readiness; conversely, do not use a test script with `sleep 30` to cover up a missing healthcheck.

### 15.3. `docker compose wait` Does Not Wait for Healthy

`docker compose wait db` waits for the `db` container to **stop**, not for the database to serve traffic. With a long-running PostgreSQL service, that command can block indefinitely even when DB is healthy. Use `up --wait` for readiness and check the exit code of a **bounded job** for test results.

### 15.4. CLI Exit Codes Can Mislead Pipelines

`docker compose up -d` can return 0 because it launched containers, while the API or test runner fails later. In CI scripts, `docker compose run --rm test` runs in the foreground and returns the job's exit code, making it suitable as the pipeline pass/fail gate.

Do not let subsequent `echo`, `logs`, or `down` commands overwrite the test exit status before you save it.

## 16. Sample CI Shell Script Preserving Status and Safely Cleaning Up

In a real pipeline, you can create `ci/run-compose-tests.sh` with the illustrative content below. Assume the runner provides `CI_RUN_ID` and `CI_JOB_ID`, has provisioned `secrets/ci-db-password.txt` from a secret manager, and is running in the directory containing the Compose files.

```sh
#!/bin/sh
set -eu

: "${CI_RUN_ID:?CI_RUN_ID is required}"
: "${CI_JOB_ID:?CI_JOB_ID is required}"

project="ci-${CI_RUN_ID}-${CI_JOB_ID}"
case "$$project" in
  *[!a-z0-9_-]*)
    echo "Invalid CI project name" >&2
    exit 2
    ;;
esac

mkdir -p artifacts

cleanup() {
  original_status=$$?

  # Collect service logs before deleting containers.
  docker compose -p "$$project" \
    --env-file env/ci.env \
    -f compose.yaml -f compose.ci.yaml \
    --profile test logs --no-color --timestamps \
    > artifacts/compose.log 2>&1 || true

  # Valid ONLY for a fresh, disposable CI project.
  docker compose -p "$$project" \
    --env-file env/ci.env \
    -f compose.yaml -f compose.ci.yaml \
    --profile test down --volumes --remove-orphans \
    || true

  exit "$$original_status"
}

trap cleanup EXIT

docker compose -p "$$project" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test config --quiet

docker compose -p "$$project" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test up -d --build --wait --wait-timeout 120 db api

docker compose -p "$$project" \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test run --rm --no-deps test \
  > artifacts/test.log 2>&1

cat artifacts/test.log
```

**Why is this script safer than copy-pasted commands?**

1. `set -eu` fails the job when a critical command returns non-zero or a required variable is missing.
2. The project name has a CI prefix, embeds run/job IDs, and is validated for allowed characters before use. For runners using UUIDs/uppercase/special characters, normalize deterministically.
3. `trap cleanup EXIT` runs when the shell exits normally or when a command fails. For hard-killed runners, the CI platform should also provide an `always/finally` step and job timeout.
4. `original_status=$?` is captured immediately upon entering cleanup, so `logs` or `down` will not make a failing test report as passing.
5. `run --rm` removes the one-off test container; its output is already saved to `artifacts/test.log` before removal.
6. API/DB `logs` are saved separately before cleanup; they help diagnose health, init SQL, memory, or DNS errors.
7. `down --volumes` is appropriate only because the project is created **exclusively for the CI job and uses disposable volumes**. Do not run this script against a dev project or shared external volume.

### 16.1. Output Artifacts Can Contain Secrets

Test logs and Compose logs can contain passwords, internal URLs, secret paths, or customer data accidentally printed by code. In real CI, store artifacts with access controls, retention limits, and secret masking/redaction, and **never include secret files in artifacts**.

The script assumes the runner provisioned the CI secret file. Never hardcode real passwords in shell scripts or `env/ci.env`. If a secret leaks, execute rotation and assess blast radius.

### 16.2. Common Cleanup Mistakes

Anti-pattern:

```sh
docker compose ... run test
docker compose ... down
echo "finished"
```

These three lines **only illustrate an erroneous structure**, contain placeholders, and are not runnable verbatim. Without `set -e` or preserving exit status, the final `echo` usually returns `0`, hiding test failures.

If managing status manually:

```sh
docker compose ... run test
test_status=$$?
docker compose ... down || true
exit "$$test_status"
```

In a real script, replace `...` placeholders with the exact parameter set. In the complete example above, `trap` handles both status preservation and cleanup.

### 16.3. When Must You **Not** Delete Volumes Automatically?

- The project name might collide with someone else's active project.
- The volume has a global `name` or `external: true` and is not exclusively owned by the CI job.
- Data was copied from production or needs to be preserved for investigation.
- The job is testing a database upgrade and source/target volumes must remain for analysis.
- Logs/backups/artifacts have not yet been saved per policy.

In these situations, stop to verify ownership and retention. A failing pipeline **does not grant permission to delete data of unknown ownership**.

## 17. Compose Project Names Isolate Resources, Not as an Absolute Security Sandbox

### 17.1. Typically Namespaced Resources

```text
project=demo-dev:
  default network: demo-dev_default
  named volume: demo-dev_db_data

project=ci-demo-001:
  default network: ci-demo-001_default
  named volume: ci-demo-001_db_data
```

Services in two projects can both listen on container port `5432` without conflict. Without publishing the same host port, multiple pipelines can share the same Docker Engine more easily.

### 17.2. Fields That Break Isolation

| Configuration | Why dangerous when multiple jobs run concurrently? |
| --- | --- |
| `container_name: app-db` | Global container name can collide |
| `volumes.db_data.name: shared_db` | Fixed resource name can cause shared data |
| `external: true` on network/volume | Resource lives outside the project lifecycle |
| Fixed host-path bind mount | Two jobs read/write the same host directory |
| `ports: ["8088:8000"]` across multiple jobs | Host port 8088 contention |
| `network_mode: host` | Reduces container network namespace isolation |
| Using the same DB outside Docker | No data isolation despite different project names |
| `image: myapp:latest` with parallel builds | A mutable tag can be overwritten/raced |

The lab avoids `container_name`, global volume names, and external networks. Images built by Compose can be named per project, reducing collisions when two jobs build from the same repository.

### 17.3. Practical Limits of Isolation

Projects on the same daemon still share CPU, RAM, disk, the Docker image store, build cache, and Docker daemon privileges. Anyone who controls the daemon generally holds broad privileges on the host. When running untrusted code or handling sensitive data, consider ephemeral runners/VMs, least privilege, and stronger network/resource isolation.

Project names are primarily an **operational partitioning mechanism**, not a multi-tenant security guarantee.

## 18. Diagnosing When Dev Passes but CI Fails

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Dev sees new code but CI runs old code | Developer did not commit; dev uses bind mount | Check Git checkout, Dockerfile `COPY`, image ID |
| CI has dev host port or bind mount | `compose.dev.yaml` loaded by mistake | Check `-f` order and `config` output |
| CI returns `DEV_ONLY=1` | Dev overlay or shell env leaked into CI | Inspect effective model and controlled runtime env |
| CI DB lacks tables | Init script omitted from image, volume already initialized, or init errored | Check DB build/logs, mounts, `psql` schema |
| CI DB has more than one row | Old volume reused or job wrote extra rows | Check project name, volume source, and seed |
| DB `healthy` yet SQL errors | `pg_isready` does not verify schemas/roles | Run real assertions, check migrations |
| `up -d` returns 0 but tests fail | Reading CLI exit code instead of test job | Run `run --rm test` foreground, capture status |
| CI port allocated | Host port from overlay or another job | Remove host publishing and use service DNS |
| Test connection refused | DB/API not ready, wrong network, or endpoint | Healthchecks, `up --wait`, logs, service DNS |
| Compose cannot find secret file | Runner did not create file or bad `DB_PASSWORD_FILE` interpolation | Check path/permissions and shell env precedence |
| Edited code and `restart` still uses old env | Container not recreated after YAML change | Run `up -d` with same files/env |
| Test logs gone after cleanup | `run --rm` removed one-off container | Capture stdout/stderr while running |
| CI job deleted dev volume by mistake | Shared project name or overly broad cleanup | Guard project ID, avoid global volumes |
| Tests pass only on second run | Init/migration race, stale state makes test pass | Use fresh project, collect startup logs, fix readiness |
| Tests flaky under concurrency | Shared host/DB/network, resource contention | Separate runners/projects, proper timeouts, resource limits |
| CI uses wrong image architecture | ARM/AMD64, native binaries, or different platform from dev | Record platform, image digest, toolchain |

### 18.1. Non-Destructive Investigation Commands

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test ps -a

docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test logs --timestamps --tail=100 db api

docker volume ls --filter label=com.docker.compose.project=ci-demo-001
docker compose version
docker context show
```

If the job has already cleaned up, you cannot inspect deleted container IDs. Use the CI console, `test.log`, `compose.log`, and saved artifacts. Do not recreate an old project and treat the new container state as evidence of the prior failure.

### 18.2. Comparing **Intentional** Differences

```text
Property            Dev                  CI
APP_MODE            dev                  ci
DEBUG               1                    0
DEV_ONLY            1                    absent
api.ports           8088 loopback        none
api.volumes         ./api:/app:ro        none
db_data             demo-dev namespace   ci-... namespace
test service        absent               present
secret source       dev file             CI runner file
```

If differences appear outside this table, inspect `-f` file order, shell exports, `.env`, `COMPOSE_FILE`, profiles, working directory, project name, Docker context, and the actual image.

### 18.3. Do Not "Fix" Tests by Keeping Old Volumes

A test that only passes on the second run may depend on a table/row created during the first run. Keeping the old volume to make the pipeline "more stable" actually hides a bootstrap bug. Test with a new project name, fresh volume, startup logs, and schema checks; fix the seed/migration/health root cause instead of turning hidden state into a prerequisite.

## 19. Scenario Evaluation Exercises

### Question 1. Uncommitted Code on Laptop

A developer edits `api/app.py`; local passes due to a bind mount, CI builds from an older commit and the response does not change. Is Compose CI broken?

**Suggested answer:** Not necessarily. CI reads the commit checkout, not uncommitted laptop files. Commit the changes to versioned source and build the image from the right commit.

### Question 2. CI Suddenly Publishes the Dev Port

The pipeline loads `compose.yaml`, `compose.dev.yaml`, and `compose.ci.yaml`. The CI file omits `ports`, yet the output still contains host port 8088. Why?

**Answer:** Merge rules do not automatically delete `ports` added by the dev overlay. Change the CI file set to **base + CI**, or use a reset syntax supported by your Compose version if truly necessary.

### Question 3. Two Projects Still Point to One Volume?

Dev uses `-p demo-dev`, CI uses `-p ci-1`, yet the model sets `volumes.db_data.name: global_db`. Is the data guaranteed to be independent?

**Answer:** No. A global volume name can cause both projects to share the same source. Remove the global name for disposable volumes or provision verified separate volumes.

### Question 4. `pg_isready` Passes but Table Does Not Exist

PostgreSQL reports healthy, the test runs SQL and gets `relation ci_marker does not exist`. Will simply increasing `start_period` fix it?

**Answer:** Unlikely. The DB healthcheck only checks connectivity; check whether the DB Dockerfile `COPY`ed the init SQL, whether the data directory was empty, init logs, migrations, and the actual schema.

### Question 5. CI Has Dev Data

Dev inserted `id=2, note=dev-only`. How many rows should a properly designed CI run have, and why?

**Answer:** One row (`seed-v1`) because CI uses a fresh project/volume and repository fixtures. If CI has two rows, investigate volume reuse or an unintended write job.

### Question 6. Secret Path Is Not Secret Content

`env/ci.env` contains `DB_PASSWORD_FILE=./secrets/ci-db-password.txt`. Does that mean the password was committed to the env file?

**Answer:** No. That is a path for interpolation. The password content lives in the file created by the runner and mounted via `secrets`. Still, avoid exposing even sensitive paths in public config logs.

### Question 7. Runner Shell Has a Stale Variable

The CI shell exports `DB_PASSWORD_FILE=./secrets/dev-db-password.txt` before running a command with `--env-file env/ci.env`. Is there a risk CI uses the dev path?

**Answer:** Yes, because variables exported in the shell can take precedence during interpolation. Sanitize/control the runner environment and inspect the final config.

### Question 8. `up --wait` Returned 0, So Skip Tests?

CI waited for API/DB to become healthy. Can we skip the test job and treat the build as passing?

**Answer:** No. Healthchecks do not verify seed data, runtime mode, debug flags, or business logic. Only the test runner confirms the concrete contract.

### Question 9. One-Off Test Logs Lost

The test runner used `run --rm` and exited 33. Afterward, `docker compose logs test` lacks the needed details. Why?

**Answer:** The one-off container was deleted. Save `run`'s stdout/stderr and exit code directly into CI artifacts instead of relying on the removed container.

### Question 10. Cleanup Targets the Wrong Project

A CI script copies `docker compose -p demo-dev down --volumes`. Is that safe?

**Answer:** No. The dev volume may hold data worth keeping. Cleanup must use the job's unique project ID and delete only verified disposable resources.

### Question 11. Edited YAML Then Restarted

A dev changes `APP_MODE` in Compose YAML from `dev` to `ci` and runs `docker compose restart api`, yet HTTP still prints `mode=dev`. Why?

**Answer:** Restarting an existing container does not apply a new runtime environment; run `up` with the right files/env/project to recreate when configuration changes.

### Question 12. Test Exit Code vs. Cleanup

The test job returns code 34, then `down` succeeds with code 0. What status must the pipeline return?

**Answer:** Failure (preserving code 34 or a corresponding non-zero code), never replaced by cleanup's 0. `trap` preserves `original_status` in the sample script.

### Question 13. Must Host Ports Be Opened for Tests?

The test runner wants to call PostgreSQL and the API within the same Compose project. Is adding `ports: ["5432:5432"]` to the DB required?

**Answer:** No. Tests use `db:5432` and `api:8000` over the internal Compose network. Host publishing is unnecessary and creates collisions/attack surface.

### Question 14. Is the Same Docker Daemon Completely Isolated?

Two CI jobs have different project names and use no external volumes. Are they guaranteed not to affect each other in any way?

**Answer:** No. CPU/RAM/disk, daemon privileges, image store, and build cache can still be shared. For stronger guarantees, use isolated runners/VMs and resource limits.

## 20. Pre-Pipeline Compose Checklist

- [ ] I separate **base**, **dev overlay**, and **CI overlay**, keeping personal host ports/bind mounts out of base.
- [ ] I preserve the exact `-f` file set and order across `config`, `up`, `run`, `logs`, and `down`.
- [ ] I understand `--env-file` is for Compose interpolation, while `environment`/`env_file` supply runtime variables per their respective rules.
- [ ] I control shell env and `COMPOSE_FILE` so CI does not inherit personal environments.
- [ ] Secret values are never stored in Git, images, Compose YAML, or public logs.
- [ ] CI images include required code/fixtures from checkout without relying on local source bind mounts.
- [ ] CI opens no unnecessary host ports; tests use service DNS and container ports.
- [ ] No `container_name`, global volume name, or external resource causes unintended data sharing.
- [ ] CI project names are unique, valid, and distinct from dev/production.
- [ ] CI databases use disposable volumes/datasets with versioned seeds/migrations.
- [ ] I do not confuse PostgreSQL init scripts with migrations that rerun on existing volumes.
- [ ] I have appropriate healthchecks and wait for readiness before running tests.
- [ ] I understand `pg_isready` does not verify schemas or fixtures.
- [ ] The test runner performs real assertions and returns **non-zero** on failure.
- [ ] Test exit codes are preserved across log-collection and cleanup commands.
- [ ] Stdout/stderr of one-off tests are captured before `--rm` deletes the container.
- [ ] Artifacts/logs enforce access control, retention, and redaction.
- [ ] `down --volumes` is used only on disposable CI projects with verified ownership.
- [ ] I know how to distinguish a new container from an old volume when rerunning jobs.
- [ ] I validate with `docker compose config --quiet` and review intentional dev/CI differences.
- [ ] CI always tests from an explicit commit/source without requiring hidden state on a developer's laptop.

## 21. Properly Scoped Lab Cleanup and Summary

### 21.1. Cleaning Up Disposable CI

After saving test output and logs and verifying `ci-demo-001` is genuinely a **one-time lab project**, clean it up:

```bash
docker compose -p ci-demo-001 \
  --env-file env/ci.env \
  -f compose.yaml -f compose.ci.yaml \
  --profile test \
  down --volumes --remove-orphans
```

This command can delete project-managed named volumes. Do not run it against other projects, databases with data to keep, or resources of unclear ownership. If a global/external volume was accidentally used, evaluate it separately before cleanup.

### 21.2. Cleaning Up Dev While Preserving Data

```bash
docker compose -p demo-dev \
  --env-file env/dev.env \
  -f compose.yaml -f compose.dev.yaml down
```

By default, `down` keeps dev's named volume, so the `dev-only` row remains in the database next time you start it. This is the **desired difference** between developer data and test data lifecycles.

### 21.3. Key Evidence From Both Runs

| Evidence | What it proves |
| --- | --- |
| Dev HTTP `mode=dev, debug=1, dev_only=1` | Dev overlay is active, only on the dev project |
| Dev has host port 8088 and `./api` bind | Local conveniences are absent from base |
| CI HTTP tested as `mode=ci, debug=0, dev_only=unset` | CI does not inherit the dev overlay |
| CI API has no host port/bind | Tests do not depend on a browser/IDE or personal source mount |
| Dev DB has 2 rows, CI DB has 1 row | Test data is not drawn from a personal named volume |
| Test prints `TEST_PASS` and exits 0 | Real assertions ran, not just a successful `up` |
| CI cleanup uses a dedicated project | Tests can be cleaned up without harming dev volumes, given no shared resources |

**Remember:** Separating test configuration from personal development is more than creating `compose.ci.yaml`. You must separate **source/images, env/secrets, host ports/bind mounts, databases/fixtures, projects/networks, readiness, exit codes, and cleanup**. Share one controlled base `compose.yaml`, explicitly choose **base + dev** or **base + CI**, verify with `docker compose config`, and prove it with a test job on a fresh stack. A reliable pipeline must run **without needing any hidden state from a developer's laptop**.
