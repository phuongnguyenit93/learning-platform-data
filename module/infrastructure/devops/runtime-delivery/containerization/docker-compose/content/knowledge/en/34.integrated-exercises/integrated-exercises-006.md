# Running Integration Tests in CI and Returning the Test Suite's Exact Exit Code

A CI pipeline can run `docker compose up -d` successfully, observe the API and database turn `healthy`, and report green even though **the integration test suite failed**. The bug usually lies in shell control flow: the author ran `up -d` without executing tests, discarded the one-off container's exit code, piped output through `tee` without `pipefail`, appended `|| true` to keep the pipeline moving, or let a final cleanup command overwrite the test failure status.

Conversely, if the database fails to start and the test suite **never even ran**, the pipeline must report a **setup failure** instead of calling it "0 tests passed". If tests pass yet cleanup fails, the job should also surface the cleanup failure according to policy. Container state, healthcheck state, and assertion outcomes are independent layers.

This lesson belongs to the **Integrated Exercises** chapter of module **DEVOPS_DOCKER_COMPOSE**. We will use Docker Compose to build a **PostgreSQL + Python HTTP API + Python unittest runner** stack with two networks, a named volume, a secret, environment variables, healthchecks, and `depends_on`. The test container will call the API and verify real data inside the DB. You will then build a CI workflow that returns **the test suite's exact exit code**, captures logs on failure, and cleans up the project without disturbing the Docker host or other jobs.

> **Scope:** Examples target Docker Compose V2 and Linux containers on an approved test daemon/runner. Lab passwords are dummy values—never use them in production. The commands below are instructions for learners to run; in this step we do not execute Docker runtime commands or create demo files outside this Markdown document.

## 1. Which Exit Code Actually Decides Green vs. Red in CI?

Most CI runners treat a primary shell step exiting `0` as success and **non-zero** as failure, unless configured to ignore errors. With Python `unittest`, an assertion failure or error normally causes the test process to exit `1`. However, what CI actually sees is **the exit code of the final shell command/script**, not individual assertions directly.

```text
                   Python unittest
                        │
                PASS 0 / FAIL != 0
                        ▼
                   tests container
                        │
           docker compose run --rm -T tests
                        │
                  CLI exit code
                        ▼
              Bash script / CI runner
                        │
            trap, tee, logs, cleanup?
                        ▼
                CI job PASS / FAIL
```

| Command | What Its Exit Code Indicates | What It Does **Not** Prove |
| --- | --- | --- |
| `docker compose config --quiet` | Compose model can be parsed by CLI | Containers run, DB ready, tests pass |
| `docker compose build db api tests` | Images built successfully | Runtime behavior and data are valid |
| `docker compose up -d` | Start/orchestration accepted | Readiness and assertions passed |
| `docker compose up -d --wait` | Services reached running/healthy per wait | Business flow or end-to-end tests passed |
| `docker compose ps -a` | Status listing succeeded | Listed containers are healthy |
| `docker compose logs` | Log retrieval succeeded | Application or tests succeeded |
| `docker compose run --rm -T tests` | Usually reflects the test command's exit code in the one-off container | Non-zero is strictly an assertion failure (could also be build/daemon/setup) |
| `docker compose down` | Runtime teardown succeeded | Preceding tests passed |

Exit code `137` typically relates to `SIGKILL`; `143` typically relates to `SIGTERM`. Never conclude out-of-memory solely from seeing `137`: correlate `State.OOMKilled`, logs, events, and runner status. In a strict job, both setup failures and test failures must turn CI red, while logs clearly distinguish **which stage** failed.

## 2. Choosing `run`, `exec`, or `up --exit-code-from`

| Invocation | Target | Exit Code Behavior | Best For |
| --- | --- | --- | --- |
| `docker compose run --rm -T tests` | **New** one-off container for service `tests` | Waits for command completion and propagates exit code to CLI | One-shot integration tests independent of app lifecycle |
| `docker compose run --rm -T --no-deps tests` | One-off tester without auto-starting dependencies | Same as above; you must prepare dependencies beforehand | CI already ran `up --wait db api` |
| `docker compose exec -T api ...` | Process inside an already-running API container | Command's exit code inside container | Debugging or smoke checks inside an existing service |
| `docker compose up --exit-code-from tests` | Attached Compose `up` tied to service lifecycles | Takes exit code from `tests`, implies `--abort-on-container-exit` | Stacks specifically tailored to attached test-run flows |
| `docker compose up -d` | Background daemon services | Does not capture test assertions | Standing up dependencies, not running test suites |

This lesson chooses:

```text
compose config --quiet
       ↓
compose build db api tests
       ↓
compose up -d --wait db api
       ↓
compose run --rm -T --no-deps tests
       ↓
capture test exit code → logs on failure → scoped cleanup
```

**`-T`** disables pseudo-TTY allocation, suited for headless runners. **`--rm`** removes the one-off tester container afterward without touching the DB named volume. **`--no-deps`** prevents `run` from starting dependencies because the job already started DB and API. It does **not** make API/DB optional: running `--no-deps` without `up --wait` first will fail due to an uninitialized environment.

`--exit-code-from tests` is analyzed later: because it implies aborting when any container exits, avoid choosing it carelessly if the Compose model includes other one-off migration/seed jobs.

## 3. Lab Topology: Tests Truly Flow Through API and Database

```text
            CI runner / Docker CLI
                     │
                Docker Engine
       ┌─────────────────────────────────┐
       │ app_net                         │
       │                                 │
       │  tests ── HTTP api:8080 ─► api  │
       │  unittest                       │
       │                                 │
       │                          data_net
       │                                 │
       │                            db:5432
       │                                 │
       │                         named volume
       │                            db_data
       └─────────────────────────────────┘

No host ports published: tester uses Compose DNS service "api".
DB attaches only to data_net; tester holds no SQL password.
```

Three services:

1. **`db`**: PostgreSQL 16; named volume stores PGDATA, init SQL creates marker `CI_OK` and a counter; password comes from a Compose secret.
2. **`api`**: Python HTTP server using Psycopg to read/write PostgreSQL; endpoints `/health/live`, `/health/ready`, `/api/state`, and `POST /api/counter`.
3. **`tests`**: Python `unittest` packaged into its own image; uses profile `test` when targeted directly, reaches the API over `app_net`, and receives **neither** the DB secret nor the Docker socket.

`GET /health/ready` queries the real DB instead of merely checking whether the HTTP process is alive; tests verify the marker and a counter write-then-read round trip. This is a true multi-container integration test rather than an internal unit test.

## 4. Preparing the Lab Directory and Dummy Secret

Create the files below inside a **dedicated practice directory** (not inside the documentation directory):

```text
compose-ci-lab/
├── compose.yaml
├── db/
│   ├── Dockerfile
│   └── 001-init.sql
├── app/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── tests/
│   ├── Dockerfile
│   └── test_integration.py
└── secrets/
    └── db_password.txt
```

On Bash/Zsh/WSL2:

```bash
mkdir -p db app tests secrets
printf 'ci-lab-password-only\n' > secrets/db_password.txt
```

On PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path '.\db', '.\app', '.\tests', '.\secrets' | Out-Null
Set-Content -Path '.\secrets\db_password.txt' -Value 'ci-lab-password-only'
```

This is a public dummy password strictly for the lab. In real CI, secret files must come from a secret manager or protected CI mechanism—never committed or printed to logs. Never use credentials with production write access for integration testing.

## 5. Complete `compose.yaml`

```yaml
services:
  db:
    build:
      context: ./db
    environment:
      POSTGRES_USER: ci_user
      POSTGRES_DB: cidb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - data_net
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U ci_user -d cidb"]
      interval: 3s
      timeout: 2s
      retries: 15
      start_period: 15s

  api:
    build:
      context: ./app
    environment:
      DB_HOST: db
      DB_PORT: "5432"
      DB_NAME: cidb
      DB_USER: ci_user
      DB_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    depends_on:
      db:
        condition: service_healthy
    networks:
      - app_net
      - data_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health/ready', timeout=3).close()"
      interval: 3s
      timeout: 4s
      retries: 10
      start_period: 10s

  tests:
    build:
      context: ./tests
    profiles: ["test"]
    environment:
      API_BASE_URL: http://api:8080
      EXPECTED_MARKER: CI_OK
    depends_on:
      api:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net: {}
  data_net:
    internal: true

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
```

Design decisions explained:

- **No `ports`:** tests traverse the Docker network without occupying host ports or depending on Docker daemon vs. CI runner placement.
- `data_net.internal: true` helps curb egress from the DB network, though it does not replace SQL grants or firewalls. `api` spans `app_net` and `data_net`; `tests` sits solely on `app_net`.
- `POSTGRES_PASSWORD_FILE` lets PostgreSQL bootstrap credentials from a secret file. Editing the secret file after the volume already holds a cluster **does not automatically change the role password**.
- Init SQL is `COPY`ed into the database image via `db/Dockerfile`; thus the tester and database do not depend on host bind-mount paths of a remote Docker daemon. Build `db` alongside `api` and `tests` before running.
- `db_data` is scoped to the Compose project; unique project names isolate each job's DB volume. Never set `external: true` or fixed `volumes.name` in a CI lab.
- DB healthcheck `pg_isready` only verifies connection acceptance, not schema or application credentials. API readiness executes real queries.
- `tests` uses profile `test` so `up -d db api` does not start it automatically. Targeting `build tests` or `run tests` directly still allows profiled services to run.
- `tests` defines **no** `restart` and does not run as a long-lived daemon; we want the test process to terminate with its true exit code.

## 6. SQL Fixture: `db/001-init.sql`

### `db/Dockerfile`

```dockerfile
FROM postgres:16-alpine
COPY 001-init.sql /docker-entrypoint-initdb.d/001-init.sql
```

The lab database image builds from official PostgreSQL 16 with the init script baked in. `COPY`ing into the image ensures the file is always in place whether Docker Engine runs locally or remotely. This **does not** re-run init SQL if PGDATA already contains a cluster.

### `db/001-init.sql`

```sql
CREATE TABLE IF NOT EXISTS public.ci_marker (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    marker TEXT NOT NULL
);

INSERT INTO public.ci_marker (id, marker)
VALUES (1, 'CI_OK')
ON CONFLICT (id) DO UPDATE SET marker = EXCLUDED.marker;

CREATE TABLE IF NOT EXISTS public.ci_counter (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    value BIGINT NOT NULL CHECK (value >= 0)
);

INSERT INTO public.ci_counter (id, value)
VALUES (1, 0)
ON CONFLICT (id) DO NOTHING;
```

The official PostgreSQL image executes `/docker-entrypoint-initdb.d` files **only when the data directory is empty and the cluster initializes for the first time**. `down`/`up` on the same named volume will not re-run init SQL. If project names or volumes are reused across jobs, tests can see stale state; use a fresh project per run ID for reproducibility.

## 7. Python API: Dockerfile, Requirements, and HTTP Endpoints

### `app/requirements.txt`

```text
psycopg[binary]==3.2.3
```

### `app/Dockerfile`

```dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py .

EXPOSE 8080
CMD ["python", "-u", "app.py"]
```

First builds require registry/package index access. For production, pin image digests, run as a least-privilege user, add TLS/auth, keep drivers updated, pool connections, and enforce resource limits. Here, readability of the integration flow takes priority.

### `app/app.py`

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import psycopg


def open_db():
    with open(os.environ["DB_PASSWORD_FILE"], encoding="utf-8") as stream:
        password = stream.read().strip()
    return psycopg.connect(
        host=os.environ["DB_HOST"],
        port=int(os.environ["DB_PORT"]),
        dbname=os.environ["DB_NAME"],
        user=os.environ["DB_USER"],
        password=password,
        connect_timeout=3,
    )


def read_state():
    with open_db() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT marker FROM public.ci_marker WHERE id = 1")
            marker = cur.fetchone()
            cur.execute("SELECT value FROM public.ci_counter WHERE id = 1")
            counter = cur.fetchone()
    if marker is None or counter is None:
        raise ValueError("fixture_incomplete")
    return {"marker": marker[0], "counter": counter[0]}


def add_one():
    with open_db() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "UPDATE public.ci_counter SET value = value + 1 "
                "WHERE id = 1 RETURNING value"
            )
            row = cur.fetchone()
    if row is None:
        raise ValueError("counter_missing")
    return row[0]


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/health/live":
            return self.respond(200, {"alive": True})

        if self.path in ("/health/ready", "/api/state"):
            try:
                state = read_state()
                return self.respond(200, {"ready": True, **state})
            except (psycopg.Error, OSError, ValueError) as exc:
                print("DB_READ_ERROR=" + type(exc).__name__, flush=True)
                return self.respond(503, {"ready": False})

        return self.respond(404, {"error": "not_found"})

    def do_POST(self):
        if self.path != "/api/counter":
            return self.respond(404, {"error": "not_found"})
        try:
            value = add_one()
            return self.respond(200, {"counter": value})
        except (psycopg.Error, OSError, ValueError) as exc:
            print("DB_WRITE_ERROR=" + type(exc).__name__, flush=True)
            return self.respond(503, {"error": "db_unavailable"})


print("API_LISTENING_8080", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

`GET /health/live` only proves the HTTP process still handles requests. `GET /health/ready` and `GET /api/state` run real SQL queries. `POST /api/counter` mutates the database via `UPDATE ... RETURNING`. Writing and reading back through the API provides far stronger integration proof than checking `running` containers. Note the lab's POST endpoint has no idempotency key: **do not retry blindly** after a timeout because the transaction may already have committed.

## 8. Python Test Runner: Exit Codes Must Come from `unittest`

### `tests/Dockerfile`

```dockerfile
FROM python:3.12-alpine

WORKDIR /tests
COPY test_integration.py /tests/test_integration.py

CMD ["python", "-m", "unittest", "discover", "-s", "/tests", "-p", "test_*.py", "-v"]
```

Tests are **`COPY`ed into the image**, not bind-mounted. That avoids depending on host paths of a remote CI Docker daemon. Exec-form `CMD` launches `unittest` directly without wrapping in a shell `|| true` that could swallow error codes.

### `tests/test_integration.py`

```python
import json
import os
import unittest
from urllib.request import Request, urlopen


BASE_URL = os.environ.get("API_BASE_URL", "http://api:8080").rstrip("/")
EXPECTED_MARKER = os.environ.get("EXPECTED_MARKER", "CI_OK")


def call(path, method="GET"):
    request = Request(BASE_URL + path, method=method)
    with urlopen(request, timeout=5) as response:
        status = response.status
        data = json.loads(response.read().decode("utf-8"))
    if status != 200:
        raise AssertionError("unexpected status: " + str(status))
    return data


class IntegrationTests(unittest.TestCase):
    def test_marker_from_real_database(self):
        data = call("/api/state")
        self.assertTrue(data["ready"])
        self.assertEqual(data["marker"], EXPECTED_MARKER)

    def test_counter_write_then_read(self):
        before = call("/api/state")["counter"]
        updated = call("/api/counter", method="POST")["counter"]
        after = call("/api/state")["counter"]
        self.assertEqual(updated, before + 1)
        self.assertEqual(after, updated)


if __name__ == "__main__":
    unittest.main()
```

`unittest discover` runs both test methods and exits `0` on pass; assertion failures or exceptions make the runner exit **non-zero**. The second test performs a write-then-read with a side effect, so run it strictly against an isolated CI database rather than concurrently with users mutating the same counter.

**Constraint to keep:** `tests` receives neither the PostgreSQL secret, nor `data_net` access, nor the Docker socket. The test client must go through the API using Compose service DNS `api`; never bypass the app with direct SQL and claim you tested the HTTP → API → DB flow.

## 9. Manual Baseline Run and Reading Exact Exit Codes

### Step 1 — Verify the Right Daemon and Project

```bash
docker context show
docker info --format 'name={{.Name}} id={{.ID}} os={{.OSType}}'
docker compose version
docker compose -p ci-lab-001 -f compose.yaml config --quiet
docker compose -p ci-lab-001 -f compose.yaml config --services
```

`config` validates only the Compose model, not test data or the target daemon. **Never run on a production/shared daemon** or a `ci-lab-001` project owned by someone else. A Docker context named `dev` or `default` does not guarantee it is a test machine.

### Step 2 — Build DB, API, and Tester First

```bash
docker compose -p ci-lab-001 -f compose.yaml build db api tests
```

This is a build step, **not running tests**. If the Dockerfile, registry, or package index fails, the pipeline must fail at the setup stage.

### Step 3 — Start DB/API and Wait for Healthchecks

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  up -d --wait --wait-timeout 120 db api

docker compose -p ci-lab-001 -f compose.yaml ps -a
```

`up --wait` on supporting Compose V2 releases waits until services reach `running`/`healthy` within the given seconds. The DB must pass `pg_isready`, and the API must query the marker and counter successfully. If an older CLI lacks `--wait`, upgrade or use bounded readiness polling; **never** drop in a fixed `sleep 5` and assume readiness.

**Warning:** Even when both containers report `healthy`, you have not tested business assertions yet. This is a pre-test readiness step, not the test suite result.

### Step 4 — Run the One-Off Tester in the Foreground

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests

echo "test_command_exit_code=$?"
```

In an interactive shell **without `set -e`**, expect the runner to print `Ran 2 tests ... OK` and the following `echo` to print `test_command_exit_code=0`. In CI with `set -e`, a non-zero test exit immediately aborts before `echo`; use a `trap` or status variable when collecting extra diagnostics.

`--rm` deletes the tester container once finished; its logs stream to stdout/stderr of **`run`**, so they are no longer available via `docker compose logs tests` after removal.

### Step 5 — Inspect DB Directly to Confirm Side Effects

```bash
docker compose -p ci-lab-001 -f compose.yaml exec -T db \
  psql -U ci_user -d cidb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, marker FROM public.ci_marker;'

docker compose -p ci-lab-001 -f compose.yaml exec -T db \
  psql -U ci_user -d cidb -v ON_ERROR_STOP=1 \
  -c 'SELECT id, value FROM public.ci_counter;'
```

Expect marker `CI_OK` and the counter incremented compared to pre-test. Do not assume the counter is always `1` if the volume was reused; the test itself compares values **before, after POST, and after GET**. In real CI, still allocate a fresh project/volume per run to avoid stale data.

## 10. "Red/Green" Drill: Intentionally Failing an Assertion

To verify CI does not just pass blindly, rerun the tester with a **wrong expected marker**. Real DB data remains untouched:

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps \
  -e EXPECTED_MARKER=NOT_CI_OK tests

echo "test_command_exit_code=$?"
```

In a shell without `set -e`, expected output includes lines like:

```text
FAIL: test_marker_from_real_database
AssertionError: 'CI_OK' != 'NOT_CI_OK'
FAILED (failures=1)
test_command_exit_code=1
```

Exact formatting varies by Python version, yet **`run` must return non-zero**. This is an intentional assertion failure, distinct from `Connection refused` when the API is down or an image build failure. Rerun without `-e EXPECTED_MARKER=...` to restore green status:

```bash
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests
```

**If the intentionally failing run still returns `0`**, do not trust your pipeline: inspect the tester's command/entrypoint, shell wrappers with `|| true`, `tee` without `pipefail`, or whether the runner is capturing a different command's exit code.

## 11. Shell Traps That Produce False-Green CI

### Trap A — Final Command Is `ps` or `down`

```bash
# ANTI-PATTERN: no set -e, test exit code not saved.
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests

docker compose -p ci-lab-001 -f compose.yaml ps -a
docker compose -p ci-lab-001 -f compose.yaml down
```

If `tests` returns `1` while `ps` and `down` return `0`, the script's final exit code is `0` and CI misreports success. **The exit code of listing or cleanup is not the exit code of assertions.**

### Trap B — `|| true` and Error-Swallowing Shell Wrappers

```bash
# ANTI-PATTERN: unconditionally masks test failures.
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests || true
```

Similar anti-pattern inside a Dockerfile:

```dockerfile
# ANTI-PATTERN: failure turns into success.
CMD ["sh", "-c", "python -m unittest discover -s /tests || true"]
```

When a shell wrapper is unavoidable, prefer:

```sh
#!/bin/sh
set -e
exec python -m unittest discover -s /tests -p 'test_*.py' -v
```

`exec` replaces the shell with the Python process so exit codes and signals propagate cleanly. Use `|| true` strictly on **auxiliary diagnostic commands** after saving the primary exit code—never on the test command itself.

### Trap C — `tee` Succeeds Even When Tests Fail

```bash
# Without pipefail, Bash returns tee's exit code.
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests 2>&1 | tee test-output.log
```

By default, Bash returns the status of the last command in a pipeline, so `tee` can exit `0` even when `tests` exited `1`. Basic fix:

```bash
set -o pipefail
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests 2>&1 | tee test-output.log
echo "pipeline_exit_code=$?"
```

To inspect **the exact test code** separately from `tee`'s code, capture `PIPESTATUS` **immediately after the pipeline**:

```bash
set +e
docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests 2>&1 | tee test-output.log
statuses=("${PIPESTATUS[@]}")
set -e

test_rc="${statuses[0]}"
tee_rc="${statuses[1]}"
printf 'test_rc=%s tee_rc=%s\n' "$test_rc" "$tee_rc"

if [ "$test_rc" -ne 0 ]; then
  exit "$test_rc"
fi
if [ "$tee_rc" -ne 0 ]; then
  exit "$tee_rc"
fi
```

`PIPESTATUS` is Bash-specific and does not work directly in `/bin/sh` or PowerShell. If `tee` fails to write the log (e.g., disk full), the job may still need to fail even if tests passed; the snippet above distinguishes log-write errors from test failures. In minimal CI, streaming `run` stdout/stderr straight to the runner console avoids extra pipeline steps that might alter exit codes.

### Trap D — `!` Negates the Code Before Saving It

```bash
# WRONG IF YOU NEED THE ORIGINAL EXIT CODE:
if ! docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests; then
  echo "status after ! is $?"
fi
```

`!` inverts the command's exit status. To handle status manually without `set -e` aborting:

```bash
if docker compose -p ci-lab-001 -f compose.yaml \
  run --rm -T --no-deps tests; then
  echo "Integration tests passed"
else
  test_rc=$?
  echo "Integration tests failed: $test_rc" >&2
  exit "$test_rc"
fi
```

A command inside an `if` condition is handled intentionally even under `set -e`; the `else` branch captures the test exit code before `echo` overwrites `$?`.

## 12. Using `EXIT trap` to Preserve the Original Exit Code Across Logging and Cleanup

A Bash script can run tests, collect diagnostics on failure, and clean up while returning the right exit code:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

compose() {
  docker compose -p ci-lab-001 -f compose.yaml "$@"
}

on_exit() {
  primary_rc=$?
  trap - EXIT

  if [ "$primary_rc" -ne 0 ]; then
    compose ps -a || true
    compose logs --no-color --timestamps --tail=100 || true
  fi

  cleanup_rc=0
  compose down || cleanup_rc=$?

  if [ "$primary_rc" -ne 0 ]; then
    exit "$primary_rc"
  fi
  exit "$cleanup_rc"
}

trap on_exit EXIT

compose config --quiet
compose build db api tests
compose up -d --wait --wait-timeout 120 db api
compose run --rm -T --no-deps tests
```

Explanation:

1. `primary_rc=$?` is captured **before** `logs`, `ps`, and `down`.
2. `trap - EXIT` prevents the handler from invoking itself recursively on `exit`.
3. `|| true` appears only on **diagnostics** so a log-collection failure cannot erase the primary failure code.
4. If build, setup, or tests fail, the script exits with the **primary step's non-zero code**, even if cleanup returns `0`.
5. If tests pass yet cleanup fails, the script exits with cleanup's non-zero code—because leaked resources are also an operational failure.
6. `down` in this basic pattern **does not** remove named volumes; wiping disposable data must be an explicit decision.

This script illustrates exit-code preservation only; a static project name `ci-lab-001` is **unsafe for parallel CI**. Add unique project names and verify daemon/ownership before mutating or deleting resources.

## 13. Complete CI Script: Fail-Closed with Scoped Project Cleanup

Suppose a **self-hosted CI test runner** uses Docker context `ci-test` and a Docker daemon ID recorded in a trusted inventory. We require three environment variables:

- `CI_RUN_SLUG`: unique run/attempt ID supplied by CI, e.g., `12345-2`.
- `APPROVED_CONTEXT`: approved Docker context, e.g., `ci-test`.
- `EXPECTED_DAEMON_ID`: test daemon ID recorded **independently** by admins, never queried from the connected daemon itself within the same job.

Learners can create `scripts/integration-ci.sh` in the CI/lab repo:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

: "${CI_RUN_SLUG:?missing CI_RUN_SLUG}"
: "${APPROVED_CONTEXT:?missing APPROVED_CONTEXT}"
: "${EXPECTED_DAEMON_ID:?missing EXPECTED_DAEMON_ID}"

case "$CI_RUN_SLUG" in
  ''|*[!a-z0-9-]*)
    echo "REFUSE: invalid CI_RUN_SLUG" >&2
    exit 21
    ;;
esac

if [ -n "${DOCKER_HOST:-}" ] || [ -n "${DOCKER_CONTEXT:-}" ]; then
  echo "REFUSE: unexpected endpoint override" >&2
  exit 22
fi

actual_daemon_id="$(
  docker --context "$APPROVED_CONTEXT" info --format '{{.ID}}'
)"
if [ -z "$actual_daemon_id" ] ||
   [ "$actual_daemon_id" != "$EXPECTED_DAEMON_ID" ]; then
  echo "REFUSE: Docker daemon is not approved test host" >&2
  exit 23
fi

PROJECT="ci-$CI_RUN_SLUG"
compose() {
  docker --context "$APPROVED_CONTEXT" compose \
    -p "$PROJECT" -f compose.yaml "$@"
}

compose config --quiet

# Avoid `grep -q` in a pipeline under pipefail:
# early exit from grep can send SIGPIPE to the producer.
existing_containers="$(
  docker --context "$APPROVED_CONTEXT" ps -a -q \
    --filter "label=com.docker.compose.project=$PROJECT"
)"
if [ -n "$existing_containers" ]; then
  echo "REFUSE: existing project containers" >&2
  exit 24
fi
existing_volumes="$(
  docker --context "$APPROVED_CONTEXT" volume ls -q \
    --filter "label=com.docker.compose.project=$PROJECT"
)"
if [ -n "$existing_volumes" ]; then
  echo "REFUSE: existing project volumes" >&2
  exit 25
fi
existing_networks="$(
  docker --context "$APPROVED_CONTEXT" network ls -q \
    --filter "label=com.docker.compose.project=$PROJECT"
)"
if [ -n "$existing_networks" ]; then
  echo "REFUSE: existing project networks" >&2
  exit 26
fi

cleanup() {
  primary_rc=$?
  trap - EXIT

  if [ "$primary_rc" -ne 0 ]; then
    echo "Collect diagnostics for project=$PROJECT" >&2
    compose ps -a || true
    compose logs --no-color --timestamps --tail=150 || true
  fi

  # Valid strictly because this job's entire project and volume
  # are disposable and use NO production resources.
  cleanup_rc=0
  compose down --volumes --remove-orphans || cleanup_rc=$?

  if [ "$primary_rc" -ne 0 ]; then
    exit "$primary_rc"
  fi
  exit "$cleanup_rc"
}

trap cleanup EXIT

printf 'context=%s project=%s\n' "$APPROVED_CONTEXT" "$PROJECT"
compose build db api tests
compose up -d --wait --wait-timeout 120 db api
compose run --rm -T --no-deps tests
```

### 13.1. Outcomes by Stage

| Scenario | What the Script Does |
| --- | --- |
| Wrong daemon ID | Fails **before creating or deleting** any resources |
| Project has pre-existing resources | Fails closed without overwriting anyone else's resources |
| `compose build` fails | Setup failure; tests never ran |
| `up --wait` times out | Readiness failure; dumps DB/API logs, tests never ran |
| Tester exits `1` | Collects logs, performs scoped cleanup, returns tester's non-zero code |
| Tester exits `0`, cleanup exits `0` | Exits `0` |
| Tester exits `0`, cleanup fails | Exits with cleanup's non-zero code |
| Tester fails and cleanup also fails | Preserves original non-zero test code, notes cleanup error |

### 13.2. Boundaries of the Script

This is a **logic template**, not a complete Docker authorization solution. Between the inventory check and `up`, another job could create colliding resources if the runner is not isolated; Docker labels are not a security boundary, and external volumes need not carry project labels. Provision a **dedicated test daemon/VM** or infrastructure-level locking/ownership for CI. Never take `EXPECTED_DAEMON_ID` from untrusted pull request inputs; SSH/TLS endpoint authentication must still happen outside this guard.

`down --volumes --remove-orphans` is safe here only because the lab uses no external resources and the DB holds **disposable fixture data**. If you need to preserve the DB for debugging, export artifacts/backups before cleanup; if a project holds real data, **never run this command**. Never replace scoped cleanup with `docker system prune` or `docker volume prune --all` on a shared daemon.

### 13.3. What About Ephemeral Runners with Changing Daemon IDs?

Hosted CI runners may spin up a fresh Docker Engine/VM per job, making the daemon ID dynamic. **Do not** "fix" the guard by querying the runtime ID and assigning it as the expected ID, as that validates the endpoint against itself. With ephemeral hosted runners, rely on the CI platform's isolation guarantees (dedicated VM/daemon, network rules, test-only privileges) plus appropriate endpoint verification; the template above fits **fixed-inventory runners**.

## 14. Example GitHub Actions Calling the Script and Preserving Exit Code

A minimal workflow for a **self-hosted Linux test runner** configured with context `ci-test`:

```yaml
name: Compose integration

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: [self-hosted, linux, docker-test]
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - name: Run integration suite
        shell: bash
        env:
          CI_RUN_SLUG: "${{ github.run_id }}-${{ github.run_attempt }}"
          APPROVED_CONTEXT: ci-test
          EXPECTED_DAEMON_ID: "${{ vars.CI_TEST_DAEMON_ID }}"
        run: bash scripts/integration-ci.sh
```

To run, the runner needs Docker Engine/CLI/Compose V2, context `ci-test`, and a valid test secret file provisioned before the script step. `CI_TEST_DAEMON_ID` must be administrator-managed and protected. A self-hosted runner executing untrusted pull request code with Docker daemon access holds broad host privileges; **never treat the `docker-test` label as a security boundary**. Enforce PR policies, network isolation, minimal credentials, and dedicated runners.

GitHub Actions uses the exit code of `bash scripts/integration-ci.sh`. Never set `continue-on-error: true` when integration tests are a merge gate. GitLab, Jenkins, and Azure Pipelines follow the same rule: avoid `allow_failure` or wrappers that coerce error codes to `0`.

### JUnit Reports Do Not Replace Exit Codes

The lab's `unittest` prints to stdout/stderr without emitting JUnit XML. If your test framework generates a report, CI can publish pass/fail counts, yet **reports do not replace the process exit code**. If the test command ends with `|| true`, the job can still turn green despite failures inside the report. When running `run --rm`, the container's writable layer disappears on exit: stream, copy, or upload report artifacts **before the container is removed**, or write to a dedicated artifact volume/store with proper permissions and retention.

## 15. Comparing `run tests` vs. `up --exit-code-from tests`

Compose can run the full stack attached and propagate the exit code from a designated service:

```bash
# Illustrative syntax on an ISOLATED TEST project.
docker compose -p ci-alt-001 -f compose.yaml \
  --profile test \
  up --build --exit-code-from tests
```

`--exit-code-from tests` **implicitly enables `--abort-on-container-exit`**. Whenever any container in the `up` session exits, Compose stops the remaining containers—quite different from standing up DB/API in the background and executing a one-off `run` tester.

| Scenario | `up -d --wait` then `run --rm -T tests` | `up --exit-code-from tests` |
| --- | --- | --- |
| DB/API are long-running services | Clear setup and readiness phase | Can work when the graph is tailored for it |
| One-off test without keeping container | `run --rm` is clean | Test is a service container in `up` lifecycle |
| Includes one-off migration exiting 0 | Run migration setup first, assert exit 0 | `--abort-on-container-exit` can abort early when migration exits |
| Need DB/API alive to fetch logs on test fail | DB/API stay running prior to cleanup | Stack may stop immediately under abort semantics |
| Need `up --wait` with timeout | Dedicated `--wait-timeout` phase | Detached `--wait` is not attached exit-code-from flow |

**Do not use `--exit-code-from` as a shortcut to grab status when multiple one-off services exist** without carefully checking which container exits first. For this lab, **build → up --wait → run** is easier to observe and less error-prone.

## 16. Diagnostic Matrix for Test and CI Failures

| Symptom | Possible Fault Layer | Investigation Step |
| --- | --- | --- |
| `up -d` returns `0`, CI green yet no test output | Ran setup only | Add foreground `run --rm -T tests` |
| `build tests` fails | Dockerfile/registry/package index | Fix setup; never mark tests as passing |
| `up --wait` times out | DB/API never turned healthy | `ps -a`, app/DB logs, `Health.Log` |
| `pg_isready` healthy yet API unhealthy | DB accepts TCP, yet SQL/schema/password wrong | Check init SQL, DB credentials, API readiness |
| `unittest FAILED (failures=1)` | Real assertion/fixture failure | Compare response/data against expected marker |
| `unittest ERROR`, HTTP 503 | Dependency lost mid-test | API/DB logs, network, secret, queries |
| `Could not resolve host: api` | Different networks, wrong service/project | `compose config`, inspect networks |
| `Connection refused` at `api:8080` | API not listening or exited | `ps -a api` and app logs |
| Test fails yet CI turns green | `|| true`, `tee` missing pipefail, cleanup overwrite | Preserve `$?` or `PIPESTATUS` |
| Test passes yet CI fails cleanup | `down` failed to remove resources | Report cleanup code separately; check ownership |
| `Ran 0 tests OK` | Wrong discovery path/pattern or tests missing from image | Check build/`COPY` and expected test count |
| Non-reproducible parallel CI failures | Shared project/volume/host port, data race | Unique run-ID projects, remove host ports |
| Test output lost after `--rm` | One-off container already removed | Capture stdout/stderr during `run` |
| Exit code 137 | SIGKILL/OOM/cancellation or other cause | Inspect `OOMKilled`, runner resources/events |
| Tests hang forever | Unbounded retries, TTY hang, stuck daemon | Test/CI timeouts, `-T`, foreground invocation |
| DB data differs from previous run | Reused volume; init SQL runs only on empty PGDATA | Fresh project/volume; never wipe others' data |

### Read-Only Commands for Gathering Evidence

```bash
docker compose -p ci-lab-001 -f compose.yaml ps -a
docker compose -p ci-lab-001 -f compose.yaml logs --tail=100 db api
docker compose -p ci-lab-001 -f compose.yaml ps -q api
```

Replace `CONTAINER_ID` with the current API ID:

```bash
docker inspect CONTAINER_ID \
  --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

`running` does not mean `healthy`, and `healthy` does not mean business tests pass. Never treat `ps` or `logs` exiting `0` as a green CI signal.

## 17. Data, Secrets, Artifacts, and Cleanup Limits

**Test data must be test data:** `POST /api/counter` has side effects. Never point `DB_HOST` at staging/production DBs, never supply real cloud tokens to testers, and never mount the Docker socket. `db` and `api` read the password from a Compose secret; `tests` accesses only the API over the network and has no DB password.

**State isolation:** Every job/attempt should get a fresh project name. Standard `down` preserves named volumes, so retrying an old project can retain data and skew results. `down --volumes` deletes test data only when the project is verified disposable; if you need the DB for debugging, export/back up before cleanup. Never run `docker volume prune --all` or `docker system prune` on a shared Docker daemon.

**Artifacts:** `docker compose run --rm` stdout/stderr streams to the CI console. If producing JUnit XML, design a dedicated artifact path/volume or extract files before the one-off container is removed. Never print full `docker inspect .Config.Env` or secret contents to CI logs; test logs can also leak sensitive responses if pointed at the wrong environment.

**CI cancellation:** An `EXIT trap` is not guaranteed to execute if the runner is hard-killed, loses power, or loses daemon connectivity. Large CI setups need TTL/reaper jobs scoped by project ownership or ephemeral runner VMs—never blind host-wide pruning.

## 18. Checklist and Self-Test Questions

- [ ] Test Docker context/daemon verified; no production/shared DB with real data used.
- [ ] Unique project name per CI run/attempt; no `container_name` or uncontrolled external volumes.
- [ ] Compose model defines `db`, `api`, `tests`, healthchecks, networks, and service-scoped secrets.
- [ ] `tests` runs as a one-off process with no restart policy or error-swallowing wrapper.
- [ ] Executed `config --quiet`, `build db api tests`, and `up -d --wait` before invoking the tester.
- [ ] `run --rm -T --no-deps tests` executes in the foreground and propagates its exit code to CI.
- [ ] Verified both a **passing test** and an **intentional failing test**, confirming `0` vs. non-zero CLI exits.
- [ ] No `|| true` on test commands; `pipefail`/`PIPESTATUS` used whenever `tee` is present.
- [ ] Final `ps`, `logs`, or `down` never overwrites the original test exit code.
- [ ] `EXIT trap` saves `$?` immediately, collects logs on failure, and performs scoped cleanup per policy.
- [ ] Passing tests with failing cleanup are reported distinctly rather than masked as green.
- [ ] `Ran 0 tests` is never accepted as PASS; test discovery and assertion counts are verified.
- [ ] Secrets stay out of repos/logs and testers lack Docker socket access.
- [ ] DB named volume / SQL fixture is isolated to the CI run, and data is not deleted before needed artifacts are collected.
- [ ] Timeouts and resource cleanup plans exist for cancelled runners.

**Q1:** `up -d --wait db api` returns `0`. Has the integration test suite passed? **No.** That only confirms setup/readiness; you still must run `tests` and check its assertion exit code.

**Q2:** `docker compose run tests` returns `1`, then `down` returns `0` and CI turns green. Why? **The script returned cleanup's final exit code** instead of preserving the tester's failure code.

**Q3:** What do `-T` and `--rm` do? **`-T` disables pseudo-TTY allocation in CI**, and `--rm` removes the one-off tester container on completion without deleting the DB named volume.

**Q4:** Why shouldn't `--no-deps` be used before starting DB/API? **Because it stops Compose from starting dependencies**, causing tests to fail against an unready environment.

**Q5:** `tests` has profile `test`; is calling `run tests` directly valid? **Yes.** Explicitly targeting a service lets Compose run profiled services.

**Q6:** Can `compose run tests | tee log.txt` mask exit `1` with `tee`'s exit `0`? **Yes**, unless `pipefail` is set or `PIPESTATUS` is captured.

**Q7:** Is `up --exit-code-from tests` always better than `run`? **No.** It implicitly enables abort-on-container-exit; a migration job exiting early could prematurely tear down the `up` session.

**Q8:** The API container stays `running` yet its healthcheck is `unhealthy`; tests fail. Should you just increase `sleep`? **No.** Inspect health logs, DB init, credentials, readiness, and the root cause.

**Q9:** A POST API request committed on the server, yet the client timed out; is an automatic retry safe? **Not by default.** Without an idempotency key, retrying can double-increment the counter.

**Q10:** Does exit code `0` from `docker compose logs` prove the suite passed? **No.** It only proves reading logs succeeded.

**Q11:** Why does the tester call `http://api:8080` instead of `localhost:8080`? **`localhost` inside the tester is the tester container itself**, whereas service-name DNS `api` resolves the API over the Compose network.

**Q12:** If tests pass yet `down --volumes` fails, what should CI report? **Cleanup failure** per policy; never claim the entire job succeeded cleanly.

**Q13:** Does having no `tests` container left after `run --rm` mean the test didn't run? **No.** The test ran as a one-off and was removed; stdout/stderr appear in the CI console.

**Q14:** Is `Ran 0 tests OK` trustworthy? **No.** Check `COPY` files, discovery paths/patterns, classes/methods, and expected test counts.

**Q15:** Should CI jobs clean up via `docker system prune -af --volumes`? **Never on a shared daemon.** Use unique project names and scoped cleanup.

**Conclusion:** Running Docker Compose integration tests in CI requires **bringing dependencies to readiness**, **running a one-off tester in the foreground**, and **propagating the test process's exact exit code** to the shell/CI job. `run --rm -T --no-deps tests` cleanly separates setup from assertions; `set -e`, `EXIT trap`, and `pipefail` stop logging, `tee`, or cleanup from overwriting error codes. Combine isolated projects/volumes, least-privilege secrets, verification of both passing **and intentionally failing** runs, and controlled cleanup to prevent false-green pipelines.
