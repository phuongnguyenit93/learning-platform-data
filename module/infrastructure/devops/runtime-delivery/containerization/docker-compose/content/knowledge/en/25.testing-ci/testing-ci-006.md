# Combining `--abort-on-container-exit` and `--exit-code-from` Properly

In the **Testing and CI** chapter, Docker Compose does more than spin up long-running services like an API, PostgreSQL, or a message broker. It can also launch a **one-shot test service**, wait for dependencies to become ready, run integration checks, and **return a pass/fail result to the pipeline**. Once tests finish, background services must also stop in a controlled way so containers are not left running indefinitely in CI.

Two `docker compose up` options are commonly used for this purpose:

~~~bash
docker compose up --abort-on-container-exit --exit-code-from tests
~~~

- **`--abort-on-container-exit`**: tells Compose to **stop all containers belonging to the `up` invocation** whenever **any container exits**. It answers the question: *when should the stack stop?*
- **`--exit-code-from tests`**: tells `up` to return the **exit code of the `tests` service container**, rather than treating stack shutdown as a generic test result. It answers the question: *which service supplies the pipeline's result?*
- **`--exit-code-from tests` implicitly enables `--abort-on-container-exit`**; writing both emphasizes intent and is **not two flags required for functionality**.

This is not a trick that magically makes tests "pass." You must design **a test service with clear exit codes**, healthchecks on long-running dependencies, prevent helper containers from exiting prematurely, preserve failure codes during cleanup, and separate CI behavior from production app lifecycles.

After this lesson, you will build a Compose stack with **PostgreSQL + Python API + Python smoke test**, observe three cases—**test pass (exit 0)**, **test failure (non-zero exit)**, and **a dependency exiting before tests finish**—and write a CI flow that captures the exit code and cleans up without accidentally wiping important data.

## 1. Why Might Plain `docker compose up` Never Terminate in CI?

A multi-container application typically contains at least two kinds of processes:

| Process type | Examples | Desired lifecycle |
| --- | --- | --- |
| **Long-running service** | PostgreSQL, API, Redis, Nginx | Keep running to serve requests/connections until told to stop. |
| **One-shot task** | Smoke test, integration tests, migration, or data check | Perform finite work and exit with an appropriate status code. |

Suppose `db` and `api` run continuously while `tests` finishes in 5 seconds. If you invoke:

~~~bash
docker compose --profile ci up
~~~

Compose runs in the **foreground**, attaches container logs, and has **no reason to finish** merely because `tests` exited, since `db` and `api` remain alive. The pipeline can hang until job timeout or manual cancellation.

Conversely, if you run:

~~~bash
docker compose --profile ci up --abort-on-container-exit
~~~

once any container exits, Compose starts stopping the rest. However, if you care about test PASS/FAIL, **using `--abort-on-container-exit` alone is not the most explicit way to pick the test exit code**. You need `--exit-code-from tests` so the pipeline receives the designated test service's exit status.

## 2. Exact Semantics of Both Options

### 2.1. `--abort-on-container-exit`: Stop the Stack When Any Container Exits

~~~bash
docker compose up --abort-on-container-exit
~~~

When any container in the `up` session terminates—even **successfully with exit code 0**—Compose stops the remaining running containers. This option fits when a **finite task marks the end of the session**, while background services need to stay up only while that task runs.

Consequences:

- `tests` exits 0: Compose still stops `api` and `db`.
- `tests` exits 1: Compose also stops `api` and `db`.
- `api` crashes before tests finish: Compose may begin stopping the entire stack **before `tests` completes**.
- A one-shot `migrate` or `init` service exits 0 early: **it can become the first container to terminate the `up` session**, before tests even finish.

Therefore, never throw multiple "one-shot" services into one `up --abort-on-container-exit` session without determining **which service is allowed to exit first**.

### 2.2. `--exit-code-from SERVICE`: Return One Service's Exit Code

~~~bash
docker compose up --exit-code-from tests
~~~

This flag picks service `tests` as the source of the Compose command's exit code. When `tests` exits:

- `exit 0`: `up` can return **0**, signaling passing tests.
- `exit 1` or another non-zero code: `up` returns `tests`'s failure code so the pipeline marks the job failed.

**`--exit-code-from` also implicitly enables `--abort-on-container-exit`.** You can write:

~~~bash
docker compose up --abort-on-container-exit --exit-code-from tests
~~~

or the shorter form:

~~~bash
docker compose up --exit-code-from tests
~~~

In the lab, both commands share the same core intent: **use the test as the result source and stop background containers when a container in the `up` session exits**. Writing both makes the two decisions visually explicit, though it does not make testing "twice as safe."

**Critical limitation:** if a dependency crashes **before `tests` starts or finishes exiting**, never assume Compose always yields a valid "test result." Read dependency logs/exit codes, check whether the test service actually ran, and treat broken setup as a CI failure. The exit-code flag does not replace startup error checks.

### 2.3. Comparing Execution Modes

| Command | When does it stop? | How should the pipeline interpret the outcome? |
| --- | --- | --- |
| `docker compose up` | Stays attached to logs until stopped or errored | Not a natural way to complete one-shot tests. |
| `docker compose up -d` | Returns control immediately upon creating/starting in detached mode | `up`'s return code is **not the final test result**. |
| `docker compose up --abort-on-container-exit` | When **any container** in the `up` session exits | Bounds lifecycle; does not name the test service as exit-code source. |
| `docker compose up --exit-code-from tests` | Implicitly aborts when any container exits | Returns `tests`'s exit code when tests run and complete as expected. |
| `docker compose up --abort-on-container-exit --exit-code-from tests` | Same as above | Explicitly states both stopping the stack and sourcing the test result. |
| `docker compose up --abort-on-container-failure` | When a container exits **non-zero** | Passing tests (`exit 0`) **do not stop the stack**, so it can hang. |
| `docker compose run --rm tests` | When the `run` container's process exits | Captures single-task exit code; does not auto-stop running dependencies. |

`--abort-on-container-failure` is another useful option for certain workflows, yet is **not equivalent** to `--abort-on-container-exit`. When a test service finishes **successfully**, the "on failure" condition never triggers; background services stay up and the foreground command does not exit. Pick the flag matching your intended termination signal.

### 2.4. Do Not Combine These Flags with Detach/Wait

Patterns unsuitable for "wait for tests to finish and capture exit code":

~~~bash
# Do not combine with abort/exit-code-from:
docker compose up -d --exit-code-from tests

# --wait belongs to detached up behavior; does not substitute for test exit code:
docker compose up --wait --exit-code-from tests
~~~

Depending on the CLI version, combining `-d` or `--wait` with abort/exit-code flags may be rejected as incompatible. Rather than memorizing exact error messages, pick **one of two workflows**:

- **Foreground test workflow:** `up --exit-code-from tests`, where the command waits for test completion and returns the code to CI.
- **Detached long-running services workflow:** `up -d --wait`, then run tests separately via `run --rm tests` or another test command; capture the exit code separately and clean up cleanly.

Never treat the return code of `up -d --wait` as proof the entire integration suite passed, because `--wait` checks running/healthy per healthchecks and **does not execute `tests`'s business assertions for you**.

## 3. Timeline: Tests Finish, Then the Stack Stops

~~~mermaid
sequenceDiagram
    participant CI as CI runner
    participant C as Docker Compose
    participant DB as db (PostgreSQL)
    participant API as api (Python)
    participant T as tests (one-shot)
    CI->>C: up --exit-code-from tests
    C->>DB: Start db
    DB-->>C: healthy
    C->>API: Start api
    API-->>C: healthy
    C->>T: Start tests
    T->>API: HTTP assertions
    T-->>C: exit(0) or exit(1)
    C->>API: Request stop
    C->>DB: Request stop
    C-->>CI: Exit code from tests
    CI->>C: down / cleanup
~~~

This path is the **setup success scenario**. Compose coordinates startup using `depends_on.condition: service_healthy`, but cannot guarantee every dependency stays healthy throughout test execution. Tests need timeouts, real response/SQL checks, and non-zero exit codes on assertion failures.

A CI run has a clear sequence:

~~~text
START dependencies → WAIT readiness → RUN tests → GET test exit code
→ STOP dependencies → COLLECT results → REMOVE project resources
~~~

**`--abort-on-container-exit` handles STOP**, and **`--exit-code-from tests` handles GET test exit code**. Artifact collection, log saving, and cleanup must still be orchestrated by the pipeline.

## 4. Conditions for the Exit Code to Be Meaningful

### 4.1. Target the Exact Test Service

`--exit-code-from tests` references the **YAML service name**, not the Compose-generated container name. If YAML declares:

~~~yaml
services:
  tests:
    # ...
~~~

then `tests` is the exact name. Never pass `--exit-code-from project-tests-1` or a container ID unless your CLI version explicitly documents different semantics.

Do not scale a test service to multiple replicas expecting a single exit code to represent the whole matrix without an aggregation strategy. In this lab, **`tests` is a single container** running a finite task.

### 4.2. Tests Must Actively Exit 0 or Non-Zero

Some test scripts print `FAILED` yet still exit 0; with Docker Compose, the pipeline receives a "false pass."

Correct Python example:

~~~python
import sys

if test_condition:
    print("PASS")
    sys.exit(0)

print("FAIL", file=sys.stderr)
sys.exit(1)
~~~

In shell:

~~~sh
#!/bin/sh
set -eu
python -m unittest discover -s tests
~~~

`set -e` causes the shell script to exit when a critical command errors; avoid appending `|| true` after test commands, as it **swallows failure exit codes**. If a pipeline pipes through `tee` to record logs, configure `pipefail` or capture the exact exit code per shell rules—otherwise the pipeline exit status comes from `tee` rather than Docker Compose.

### 4.3. Keep Exactly One Clear Completion Milestone

Inside a single `up --abort-on-container-exit` session, if two one-shot services exist—such as `migrate` and `tests`—`migrate` exiting 0 early can trigger premature abort. Architectural options:

1. Run migrations in a **separate CI step before** `up --exit-code-from tests`, verify its exit code, and then run tests.
2. Use a **single `tests` service entrypoint script** that performs required setup and then executes tests in one finite process with an accurate exit code.
3. Use an **orchestrator test service** coordinating suites/fixtures so the container exits only after the whole suite completes.
4. If using `depends_on.condition: service_completed_successfully` for an init service in the same project, carefully verify how it interacts with `--abort-on-container-exit` when init exits; **do not assume** that configuration prevents premature abort.

### 4.4. Distinguish "Dependency Alive" from "Test Passed"

A healthy database **does not prove** tests can authenticate with the right user/password/schema. A healthy API **does not prove** business behavior or endpoint contracts are right.

Healthchecks solve **when it is safe to start**, while assertions inside `tests` solve **whether the contract passed**. A test service joining the right network yet lacking credentials or permissions must still exit non-zero.

## 5. Multi-Container Lab: PostgreSQL, API, and a `tests` Service

The lab uses **three services**, one internal network, and one data volume:

- `db`: PostgreSQL 16, credentials from a secret file, named volume `db_data`, and healthcheck.
- `api`: long-running Python HTTP API checking TCP connectivity to `db:5432` and returning JSON; has a healthcheck.
- `tests`: **one-shot** Python smoke test depending on API healthy, calling `http://api:8000` and exiting 0 if assertions pass or 1 if they fail.
- All three share `backend`; **no host ports need publishing** for CI because the test service calls the API via Docker DNS.

This example focuses on **test lifecycle and exit codes**. The API checks TCP reachability to PostgreSQL **without yet using a driver to run real SQL/authentication**. For integration tests verifying data correctness, add a database driver and SQL assertions; never infer from `db_tcp_reachable=true` that passwords or schemas are right.

### 5.1. Directory Structure

~~~text
compose-ci-flags-lab/
├── compose.yaml
├── api/
│   └── server.py
├── tests/
│   └── smoke.py
└── secrets/
    └── db_password.txt
~~~

Create `secrets/db_password.txt` with a **dedicated, non-empty, single-line lab password**. Never use production credentials, never commit secret files to Git, and never print password contents for debugging.

Create `api/server.py` and `tests/smoke.py` before running. If bind-mounted source files or folders are missing, Compose/Engine can fail or create the wrong path type, making a startup error look like a test error.

### 5.2. Python API Using the Container Runtime

Contents of `api/server.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


API_NAME = os.environ.get("API_NAME", "ci-api")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))


def db_tcp_reachable():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def write_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        if path == "/health":
            ready = db_tcp_reachable()
            self.write_json(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if path == "/info":
            self.write_json(200, {
                "api_name": API_NAME,
                "db_host": DB_HOST,
                "db_port": DB_PORT,
                "db_tcp_reachable": db_tcp_reachable(),
            })
            return

        self.write_json(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API serving internally on port 8000", flush=True)
    server.serve_forever()
~~~

The server accepts connections from peer containers because it binds `0.0.0.0:8000` **inside the container**. It does not open a host port; the lab omits `ports` on the API.

### 5.3. Python Smoke Test Producing Meaningful Exit Codes

Contents of `tests/smoke.py`:

~~~python
import json
import os
import sys
from urllib.error import HTTPError, URLError
from urllib.request import urlopen


API_URL = os.environ.get("API_URL", "http://api:8000")
EXPECTED_API_NAME = os.environ.get("EXPECTED_API_NAME", "ci-api")


def get_json(path):
    with urlopen(API_URL + path, timeout=5) as response:
        status = response.status
        payload = json.loads(response.read().decode("utf-8"))
    return status, payload


def main():
    status, health = get_json("/health")
    assert status == 200, f"/health returned {status}"
    assert health["status"] == "ok", "API health check failed"

    status, info = get_json("/info")
    assert status == 200, f"/info returned {status}"
    assert info["api_name"] == EXPECTED_API_NAME, (
        f"expected API name {EXPECTED_API_NAME!r}, "
        f"got {info['api_name']!r}"
    )
    assert info["db_host"] == "db", "unexpected DB_HOST"
    assert info["db_port"] == 5432, "unexpected DB_PORT"
    assert info["db_tcp_reachable"] is True, "database TCP unavailable"

    print("TESTS PASSED: service DNS, API response and DB TCP probe")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (AssertionError, HTTPError, URLError, OSError,
            ValueError, KeyError, TypeError) as exc:
        print(
            f"TESTS FAILED: {type(exc).__name__}: {exc}",
            file=sys.stderr,
            flush=True,
        )
        sys.exit(1)
~~~

When all checks pass, the script runs `exit 0`. If the API name mismatches, an endpoint returns invalid JSON, or connectivity fails, the script runs `exit 1`. There is no `|| true` or handler swallowing errors and returning 0.

The test uses `API_URL=http://api:8000` because it **executes inside the `tests` container** sharing the Docker network with the API. Running the script directly on the host without matching routing/DNS will fail to resolve `api` — that is the difference between in-container and host-run tests.

**Retry limitation:** this script queries each endpoint once with a 5-second timeout. Compose healthchecks reduce race conditions, yet if CI must tolerate expected transient errors, add bounded retries/backoff in the test. Never write an infinite loop that hangs CI when a dependency is broken.

### 5.4. Complete `compose.yaml`

~~~yaml
name: compose-ci-flags-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "ci_user"
      POSTGRES_DB: "ci_db"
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
    stop_grace_period: 20s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /work
    command: ["python", "-u", "/work/server.py"]
    environment:
      API_NAME: "ci-api"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api:/work:ro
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
    stop_grace_period: 15s

  tests:
    image: python:3.12-alpine
    profiles:
      - ci
    user: "10001:10001"
    working_dir: /tests
    command: ["python", "-u", "/tests/smoke.py"]
    environment:
      API_URL: "http://api:8000"
      EXPECTED_API_NAME: "${EXPECTED_API_NAME:-ci-api}"
    volumes:
      - ./tests:/tests:ro
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy
    restart: "no"

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

**Why are these fields present?**

| Field | Role in CI |
| --- | --- |
| `tests.profiles: [ci]` | Skips the one-shot test when bringing up the stack for development. |
| `tests.restart: "no"` | Test container exits once; never restarts and muddles exit code semantics. |
| `tests.command` | Entrypoint running assertions with explicit exit 0/1. |
| `tests.depends_on.api.condition: service_healthy` | Tests wait for API healthy on startup. |
| `api.depends_on.db.condition: service_healthy` | API waits for PostgreSQL to accept connections per healthcheck. |
| `API_URL: http://api:8000` | Tests call service name/port **inside the network**, needing no host port. |
| `EXPECTED_API_NAME` | Non-secret interpolation variable used to trigger deterministic PASS/FAIL cases. |
| `db_data` | PostgreSQL data sits in a named volume with a lifecycle independent of the test container. |
| `POSTGRES_PASSWORD_FILE` | Database reads password from secret file; no real password in Compose YAML. |
| `stop_grace_period` | Grace window for background services to stop once tests exit; not a test timeout. |

**Note:** `$$POSTGRES_USER` and `$$POSTGRES_DB` in the healthcheck are passed by Compose as literal `$POSTGRES_USER` and `$POSTGRES_DB` for **the shell inside the container** to expand. Using a single `$` in this YAML would make Compose interpolate from the host prematurely and produce wrong values.

No service defines `ports`. This is **intentional** to avoid host port collisions and let multiple CI projects run concurrently when each has its own name, network, and volume.

## 6. Checking Before Running: Preflight

From `compose-ci-flags-lab`:

~~~bash
test -f ./api/server.py
test -f ./tests/smoke.py
test -s ./secrets/db_password.txt
docker compose version
docker compose --profile ci config -q
docker compose --profile ci config
~~~

In an interactive shell, each `test` command merely returns a status code; if one fails and the user keeps typing, the shell does not halt. In CI scripts, enforce status checks or `set -e` deliberately to block startup when files are missing.

`config -q` checks the Compose model, does not run tests, and does not prove PostgreSQL is healthy. Verify key parts of the model:

- `db`, `api`, and `tests` all belong to network `backend`.
- `tests` is present only when profile `ci` is active or the service is targeted per CLI rules.
- `tests` runs `python /tests/smoke.py`, not an infinite server.
- `EXPECTED_API_NAME` defaults to `ci-api` unless overridden via another interpolation source.
- The database secret source and code/test bind mounts exist in the expected places; never print secret file contents.

### Checking Version and Support Scope

Flags and log formatting can vary by Docker Compose version. CI must run a Docker Compose CLI supporting `--abort-on-container-exit`, `--exit-code-from`, and profiles. To check your exact CLI:

~~~bash
docker compose version
docker compose up --help
~~~

Do not guess behavior on older Compose versions lacking the desired options; standardize the CLI version or pick a separate test workflow.

## 7. Scenario A: Test PASS → Stack Stops → CI Exits 0

**Run in foreground**:

~~~bash
docker compose --profile ci up --abort-on-container-exit --exit-code-from tests
~~~

Do not pass `-d`. This command will:

1. Create/start PostgreSQL.
2. Wait for `db` healthy per healthcheck.
3. Create/start API.
4. Wait for `api` healthy.
5. Run `tests/smoke.py` inside service `tests`.
6. Once `tests` exits 0, Compose stops background services.
7. Return the exit code collected from `tests`.

Sample expected log excerpt (illustrative; exact Compose formatting varies):

~~~text
db      | ... database system is ready to accept connections
api     | API serving internally on port 8000
tests   | TESTS PASSED: service DNS, API response and DB TCP probe
... stopping / stopped ...
~~~

Once the command exits, inspect the exit code in the **same terminal**:

~~~bash
echo $?
~~~

Expected output:

~~~text
0
~~~

**In PowerShell**, native command exit codes are read via `$LASTEXITCODE`; do not use `$?` to represent the raw native exit code:

~~~powershell
$LASTEXITCODE
~~~

Note: running any other command before reading `$?`/`$LASTEXITCODE` overwrites the exit code you meant to measure. In CI, **capture the exit code immediately after `up`** before running `ps`, `logs`, or `down`.

### `--exit-code-from tests` Alone Also Suffices

This shorter command shares the lab's core intent:

~~~bash
docker compose --profile ci up --exit-code-from tests
~~~

Because `--exit-code-from` **implies** `--abort-on-container-exit`, both flags are not strictly required for the behavior. However, this lesson separates the **stop trigger** from the **exit-code source** so you do not treat them as one single mechanism.

### Containers May Still Exist After `up`

`--abort-on-container-exit` means **stop containers**, not necessarily **remove all project resources**. Inspect:

~~~bash
docker compose --profile ci ps -a
docker compose --profile ci logs --tail=30 tests
docker volume ls --filter "label=com.docker.compose.project=compose-ci-flags-lab"
~~~

Seeing containers in `Exited` state is normal after Compose stops the stack. Named volume `db_data` may remain with the initialized database. To delete containers/networks, run `down` separately.

## 8. Scenario B: Test FAIL → Stack Stops → CI Exits Non-Zero

To trigger a failing test **without corrupting the database** or application source, override the interpolation variable `EXPECTED_API_NAME` when invoking Compose. In a POSIX shell:

~~~bash
EXPECTED_API_NAME=wrong-api \
  docker compose --profile ci up --abort-on-container-exit --exit-code-from tests
~~~

The Compose model passes `EXPECTED_API_NAME=wrong-api` to `tests`, while the API still returns `api_name=ci-api`. The assertion in `smoke.py` fails, printing a message like:

~~~text
TESTS FAILED: AssertionError: expected API name 'wrong-api', got 'ci-api'
~~~

Service `tests` exits 1; Compose stops `api`/`db` and returns `tests`'s exit code. If this was the immediately preceding command:

~~~bash
echo $?
~~~

expected output:

~~~text
1
~~~

**PowerShell** can set the variable for the test run and restore it afterward:

~~~powershell
$env:EXPECTED_API_NAME = "wrong-api"
docker compose --profile ci up --abort-on-container-exit --exit-code-from tests
$testExit = $LASTEXITCODE
Remove-Item Env:\EXPECTED_API_NAME
Write-Output $testExit
~~~

Avoid modifying `tests/smoke.py` directly or breaking the secret file just to test exit codes. `EXPECTED_API_NAME` is non-sensitive data providing a **predictable, reversible** failure.

### Why Might PostgreSQL/API Logs Still Look Healthy?

The test failed due to an **API name assertion**, not a network/DB outage. Thus logs can show:

- PostgreSQL healthy.
- API healthy.
- Test received HTTP responses successfully.
- Test still exited 1 because `api_name` did not match expectation.

This proves **healthchecks and integration assertions are not the same thing**. A pipeline checking only `docker compose up -d --wait` could report a healthy environment while business tests fail.

### Never Turn FAIL into PASS During Cleanup

A CI anti-pattern:

~~~sh
docker compose --profile ci up --exit-code-from tests
docker compose down
# The script then relies solely on down's final exit code.
~~~

If `up` fails while `down` succeeds, the runner sees only cleanup's exit 0. **Save the test failure code before** invoking subsequent commands, then return it to the pipeline.

## 9. Scenario C: A Dependency Exits Before Tests Finish

Suppose `api` crashes right after reporting healthy, or a helper container `init` exits early. With `--abort-on-container-exit`, the **first container to exit** triggers stopping all other containers.

Possible outcomes:

- `tests` never starts because its dependency is no longer healthy.
- `tests` starts but is stopped mid-assertion.
- API/DB logs hold the root cause; `tests` logs may not reveal enough.
- The exit code selected by `--exit-code-from tests` may **not accurately reflect the dependency failure** if tests never ran to completion.

**Never treat an abnormal run as PASS** if the confirmation line `TESTS PASSED` or a valid test artifact is missing. A robust CI workflow verifies **whether tests actually ran to completion**, checks container states, and treats setup errors or premature exits as failures.

### This Pitfall Is Especially Dangerous with One-Shot Init Services

The example below is strictly for **recognizing the hazard**, not an extra file to run in the lab:

~~~yaml
services:
  prepare:
    image: alpine:3.20
    command: ["sh", "-c", "echo prepared"]
    restart: "no"

  tests:
    depends_on:
      prepare:
        condition: service_completed_successfully
~~~

`prepare` runs quickly and exits 0. Inside an `up --abort-on-container-exit` session, that can trigger an abort signal **before `tests` finishes**. `service_completed_successfully` governs dependency startup ordering; it **does not exempt** an init service from the "container exit" trigger of abort mode.

A clearer design:

~~~text
CI Step 1: start dependencies needed for init, run init, verify its exit code.
CI Step 2: run exactly one finite test service via up --exit-code-from tests.
CI Step 3: collect logs/artifacts and run down under the same project scope.
~~~

If multiple suites exist, consider aggregating them inside one `tests` service or running independent stages checking each exit code, rather than hoping Compose aggregates multiple one-shot services automatically.

### Be Careful Not to Force Tests to Run Before Readiness

Removing `depends_on.condition: service_healthy` and starting tests immediately can make tests fail on startup races (exit 1) when API/DB only lag by a few seconds. The fix is not adding random sleeps; use meaningful healthchecks, bounded test timeouts/retries, and distinguish **setup failures** from **assertion failures**.

## 10. Why Does `--wait` Not Replace `--exit-code-from`?

Both contain the word "wait," yet wait on **different conditions**:

~~~bash
docker compose up -d --wait
~~~

`--wait` waits for services to reach running or healthy state per Compose mechanics; it fits the dependency preparation step. However, it **does not ensure `tests` runs to completion and supplies the result exit code**.

By contrast:

~~~bash
docker compose --profile ci up --exit-code-from tests
~~~

waits through the `up` container lifecycle and returns the specified `tests` service's exit code. When tests must wait for DB/API, express that via `depends_on: condition: service_healthy` and test timeouts. Both mechanisms can appear in **separate pipeline steps**, but do not mix conflicting lifecycle flags in one command.

### Two Valid CI Strategies

| Strategy | Command flow | When appropriate |
| --- | --- | --- |
| **Single foreground command with test service** | `up --exit-code-from tests` → save exit → `down` | One finite suite and long-running dependencies. |
| **Split startup and test steps** | `up -d --wait db api` → `run --rm tests` → save exit → `down` | Multiple suites, separate migrations, or keeping dependencies alive for inspection. |

In the second strategy, `docker compose run --rm tests` returns the `run` container's exit code on completion and typically does not stop `db`/`api`. That is **not a missing feature**, but an intentional difference: dependencies remain running until CI invokes cleanup.

## 11. POSIX Shell CI Example: Preserving Exit Codes and Scoped Cleanup

A script for runners using a POSIX shell can follow this structure:

~~~sh
#!/bin/sh
set -u

# Pick a unique project name for this CI run.
# Ensure the value contains only valid Compose project name characters.
PROJECT="ci_demo_123"

if ! docker compose -p "$PROJECT" --profile ci config -q; then
  echo "Compose configuration invalid" >&2
  exit 2
fi

# Leave set -e off here so we capture exit code when tests FAIL.
if docker compose -p "$PROJECT" --profile ci \
     up --abort-on-container-exit --exit-code-from tests
then
  test_status=0
else
  test_status=$?
fi

# Capture states before deleting containers.
docker compose -p "$PROJECT" --profile ci ps -a

# Down without --volumes to avoid deleting data unintentionally.
docker compose -p "$PROJECT" --profile ci down
cleanup_status=$?

# Prefer returning test code; if tests PASS yet cleanup FAILS,
# still inform the pipeline of the cleanup failure.
if [ "$test_status" -ne 0 ]; then
  exit "$test_status"
fi
exit "$cleanup_status"
~~~

**Essential takeaways:**

- `-p "$PROJECT"` creates an isolated **project scope**, reducing collisions across CI jobs on containers/networks/volumes.
- `--profile ci` enables `tests`; omitting the profile without targeting the test service can skip running tests as intended.
- `config -q` runs before startup; secret files and bind sources must already be prepared beforehand.
- `if ... then ... else ... fi` captures the failure exit code without letting the shell abort before cleanup.
- `ps -a` records container states after tests; save logs/artifacts before `down` if needed for debugging.
- `down` removes project-scoped containers/networks while **typically preserving** named volumes.
- The script omits `down --volumes` by default because deleting data is a separate, risky decision.

**Never reuse a fixed project name across concurrent jobs.** `ci_demo_123` is illustrative only; real pipelines need unique, normalized names per job/run. If concurrent jobs share a project name or volume, one job's cleanup breaks the other.

### Controlling Volumes in CI

The lab uses named volume `db_data`, leaving a `<project>_db_data` volume after `down`. In multi-job CI, choose between two options:

1. **Keep the volume temporarily for investigation** after failure, then delete per procedure, TTL, and permissions.
2. **Use a strictly ephemeral project holding no valuable data**, and clean up with `down --volumes` **only after verifying the exact project/job and accepting deletion of that project's data**.

Never run `down --volumes` on development projects or shared databases just to avoid resource leaks in CI. If you always want a fresh DB, assign isolated project/volume names and build deliberate cleanup rather than risking someone else's data.

### CI Runner Killed Mid-Run

A cleanup block at the end **is not guaranteed to execute** if the runner is killed, loses power, times out, or has its process tree terminated. CI platforms should enforce job timeouts, platform-level always-run cleanup stages, TTLs on ephemeral resources, and label/project-scoped janitors. That goes beyond the two `up` flags yet is vital for long-term CI operations.

## 12. PowerShell Example: Saving Native Exit Code Before Cleanup

On a Windows runner driving Docker Linux containers, you can use:

~~~powershell
$project = "ci_demo_123"

docker compose -p $project --profile ci config -q
if ($LASTEXITCODE -ne 0) {
    throw "Compose configuration is invalid"
}

docker compose -p $project --profile ci up --abort-on-container-exit --exit-code-from tests
$testExit = $LASTEXITCODE

docker compose -p $project --profile ci ps -a
docker compose -p $project --profile ci down
$cleanupExit = $LASTEXITCODE

if ($testExit -ne 0) {
    exit $testExit
}
exit $cleanupExit
~~~

Unlike POSIX shells, PowerShell reads native command exit codes via `$LASTEXITCODE`. If you run `docker compose down` before saving `$LASTEXITCODE`, you accidentally capture cleanup's exit code instead. Always save it right after `up`.

In real CI, ensure a unique project name, secure secret provisioning, no sensitive output in logs, and avoid PowerShell command pipelines that lose native test exit codes.

## 13. Keeping Logs and Artifacts Without Corrupting Result Codes

When tests FAIL, before calling `down`, inspect:

~~~bash
docker compose --profile ci ps -a
docker compose --profile ci logs --tail=100 tests
docker compose --profile ci logs --tail=100 api
docker compose --profile ci logs --tail=100 db
~~~

In real CI, every command must use the **exact same `-p PROJECT`, `-f` set, and profile** as `up`. Otherwise you may read logs from a **different project** and misdiagnose.

**Never pipe `up ... | tee log.txt` and read `$?` directly** in shells lacking proper pipefail handling; the pipeline exit code may come from the logging utility. Use CI-provided log capture or shell mechanisms that preserve exit status. Test artifacts (JUnit XML, JSON reports, screenshots) must be written to a runner-accessible path—such as a bind-mounted job artifact folder—with appropriate file/path permissions.

For secrets, never log full environments, `docker compose config` containing embedded YAML credentials, or requests/responses carrying tokens. Keep logs **informative enough to diagnose** without leaking secrets.

### Verifying the Test Service Truly Completed

Running:

~~~bash
docker compose --profile ci ps -a
~~~

should show `tests` in `Exited (0)` or `Exited (1)`. If `tests` **does not exist**, **never ran**, or exited after being stopped by a dependency failure, treat the run as a **setup/runtime failure** rather than passing tests.

Never rely solely on a `PASSED` text string in logs—it could appear prior to a later crash. Require that the test process **ran to completion**, all assertions finished, and the CI-recorded exit code is **0**.

## 14. Controlling Timeouts for Job, Test, and Shutdown

`--abort-on-container-exit` imposes **no maximum duration on the test suite**. If the test process deadlocks or loops forever, no container exits and `up` can hang indefinitely.

Distinguish the timeouts:

| Timeout | Example | Scope |
| --- | --- | --- |
| **HTTP/DB request timeout** | `urlopen(..., timeout=5)` | Single test request. |
| **Test suite timeout** | Runner-specific deadline | Entire suite, preventing non-terminating cases. |
| **CI job timeout** | CI-provider configured deadline | Hard cap on whole job including image pull/setup/cleanup. |
| **Docker `stop_grace_period`** | `15s` for API, `20s` for DB | Wait window for graceful shutdown when Compose stops containers. |
| **CLI stop timeout `-t`** | `up`/`stop` option where supported | Affects container stop wait window during shutdown. |
| **Healthcheck interval/retries** | `5s`, `10 retries` | Evaluates healthy/unhealthy status, not an overall job deadline. |

Never mistake `stop_grace_period: 10s` for a 10-minute test timeout. It applies only **when Docker starts stopping containers**, not when tests must finish.

In CI, when a test hangs, let the **runner cancel the job on timeout**, collect logs, and run cleanup per platform support. For tests with side effects, design recovery/idempotency; stop signals do not guarantee in-flight transactions complete cleanly.

## 15. Combining with Builds, Code Changes, and Multi-File Configs

In practice, API and test runners are often built from source:

~~~bash
docker compose --profile ci up --build --exit-code-from tests
~~~

`--build` builds images for services declaring `build:` before starting. **In this lab all three services use prebuilt `image:` references with no `build:`**, so adding `--build` performs no application build; do not treat it as proof fresh code was built.

When using multiple Compose files:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml --profile ci \
  up --exit-code-from tests
~~~

use the **exact same file set, order, profile, and project name** for `config`, `up`, `ps`, `logs`, and `down`. An override file can retain ports/volumes/environment from the base file per merge rules; verify with:

~~~bash
docker compose -f compose.yaml -f compose.ci.yaml --profile ci config
~~~

You do not need `compose.ci.yaml` to run the **main lab**; it illustrates projects with a dedicated CI override. Before enabling in a pipeline, verify `tests` is enabled and `--exit-code-from` points to the exact service name.

### Using Profiles Properly

If the test service sets:

~~~yaml
profiles: ["ci"]
~~~

then a plain `up` may omit it. Therefore:

~~~bash
# Only db/api (per service selection), not a CI test run:
docker compose up -d

# Enable profile to test:
docker compose --profile ci up --exit-code-from tests
~~~

Do not hide tests behind a profile and forget to activate it in CI, leaving the pipeline verifying only that containers start. Targeting a service directly like `docker compose run tests` follows Compose's explicit targeting rules; this lesson passes `--profile ci` to **state intent clearly and avoid ambiguity**.

## 16. Deep Comparison: Single `up` vs. `run --rm tests`

Both can drive a test stack, but their lifecycles differ.

### Approach A — One-Shot Test Inside a Foreground `up`

~~~bash
docker compose --profile ci up --exit-code-from tests
~~~

Pros:

- One command starts dependencies and tests per Compose configuration.
- Once the test container exits, Compose stops background services.
- CI receives `tests`'s exit code without scraping logs.
- Fits a **single-run finite suite** with few helpers exiting early.

Cons:

- Prone to premature abort if another dependency/helper exits first.
- Inconvenient when you want API/DB left running after a suite to run additional suites or debug.
- Still requires explicit container/network/volume cleanup afterward.

### Approach B — Bring Up the Stack First, Run Test Tasks Separately

~~~bash
docker compose up -d --wait db api
docker compose --profile ci run --rm tests
# Immediately capture test exit code, then clean up.
docker compose down
~~~

Pros:

- Fits multiple sequential test groups and separate migrations/seeds.
- Dependencies remain running after each `run --rm tests`, handy for diagnostics or further checks.
- Can capture separate exit codes per test command and aggregate in the CI script.

Cons:

- Script must manage **startup, waiting, test results, logs, and cleanup** itself.
- Forgetting cleanup leaves background containers running.
- Must not read `up -d --wait`'s exit code as the test result.

**Recommendation:** choose Approach A when **`tests` is a single task designed as the termination milestone**. Choose Approach B when you need **multiple suites, separate setup tasks**, or want dependencies left running for post-test investigation.

## 17. Common Pitfalls When Combining Both Flags

| Symptom | Likely cause | How to verify and fix |
| --- | --- | --- |
| CI hangs even though tests printed PASS | Plain `up` without abort; API/DB stay running | Use `--exit-code-from tests` or split `run --rm tests` then clean up. |
| CLI rejects `-d --exit-code-from` | Detached mode conflicts with abort/exit-code | Run in foreground without `-d`. |
| CLI rejects `--wait --exit-code-from` | `--wait` targets running/healthy, not waiting for test exit | Split startup wait and tests, or use foreground `--exit-code-from`. |
| `--abort-on-container-failure` does not stop on test PASS | Aborts only on non-zero exit | Use `--abort-on-container-exit`/`--exit-code-from tests` to stop on PASS too. |
| `migrate` exits 0 and stops tests early | "Any container exits" triggered | Separate migration from the aborting `up` or combine tasks. |
| Pipeline PASSES despite failure in test logs | Test script returned 0 or shell swallowed error | Fix script, verify real 0/1 exit, remove `\|\| true`. |
| Pipeline PASSES despite `up` FAIL | `up` exit code overwritten by `down` or `tee` | Save test exit code immediately and return it to CI. |
| `tests` missing during `up` | Forgot `--profile ci` or wrong service name | Check `config --services`, profiles, and service names. |
| `tests` exits non-zero because API is unready | Waited only for running, not API readiness | Healthchecks + `depends_on`, client timeouts/retries. |
| DB healthy yet tests still FAIL | Behavior/credential/schema assertions differ from healthcheck | Read test logs; never patch the database ad hoc. |
| API crashes before tests; confusing exit code | Non-test container exited first causing abort | Check `ps -a`, API/DB logs; treat setup failure as failure. |
| CI passes once; next run sees stale DB data | Named volume persists after `down` | Unique projects, controlled fixtures/resets; never wipe shared volumes. |
| Multiple CI jobs collide | Shared project name/port/volume | Unique project names, avoid publishing host ports. |
| Tests call `localhost:8000` and fail to connect | `localhost` is the `tests` container, not API | Use `http://api:8000` on the shared network. |
| CI job hangs when tests deadlock | Abort triggers only when a container exits | Set test/job timeouts; handle cancel/cleanup. |
| Containers stop yet resources remain | Abort stops containers; does not perform `down` | Collect logs then `down` by project scope. |
| `down --volumes` wipes dev data | Cleanup deleted named volumes out of scope | Use plain `down` by default; delete volumes only in verified ephemeral projects. |

### Quick Check Sequence

~~~bash
docker compose --profile ci config -q
docker compose --profile ci config --services
docker compose --profile ci ps -a
docker compose --profile ci logs --tail=100 tests
docker compose --profile ci logs --tail=100 api
docker compose --profile ci logs --tail=100 db
docker compose --profile ci down
~~~

If `-p` or `-f` was passed to `up`, **pass those exact flags** to every inspection command. Never cite logs from another project as evidence for the current CI run.

## 18. Decision Guide: Which Flags Fit Which Scenario?

| Goal | Approach | Why? |
| --- | --- | --- |
| Run one finite test suite, stop stack when done, return exact exit | `up --exit-code-from tests` | This flag already enables abort-on-container-exit. |
| Explicitly show both stop rule and result source | `up --abort-on-container-exit --exit-code-from tests` | Equivalent in intent, easy to review. |
| Only "stop when any job finishes," no dedicated result service | `up --abort-on-container-exit` | Bounded lifecycle, though needs a separate result evaluation policy. |
| Stop only if some service errors | `up --abort-on-container-failure` | Different goal; success does not stop long-running services. |
| Bring up environment for manual testing | `up -d --wait` | Does not immediately return a single test exit code. |
| Run multiple suites and keep DB/API up | `up -d --wait` then `run --rm tests` | Collect per-suite exit codes, clean up last. |
| Have a one-shot migration before tests | Run migration separately, check exit, then test | Prevents migration exit 0 from triggering premature abort. |
| Tests may take a while or hang | Add test timeout + CI job timeout | Abort alone imposes no deadline. |

No single choice fits every CI pipeline. What matters is **knowing exactly which container may exit first, what stop behavior you want, and whose exit code forms the pipeline contract**.

## 19. Practice Exercises

**Exercise 1 — Separating flag roles.** Explain the difference between `--abort-on-container-exit` and `--exit-code-from tests`. Which decides when containers stop, and which picks the test result returned to CI? Why does `--exit-code-from tests` alone still stop the stack?

**Exercise 2 — Building the lab.** Create `compose.yaml`, `api/server.py`, `tests/smoke.py`, and the secret file. Run `docker compose --profile ci config -q`, then `up --exit-code-from tests`. Observe the services and exit code after tests.

**Exercise 3 — Passing test.** With `EXPECTED_API_NAME=ci-api`, predict `tests`'s exit code and the Compose command's exit code. Why are PostgreSQL/API stopped even though tests passed?

**Exercise 4 — Failing test.** Use `EXPECTED_API_NAME=wrong-api` to force an assertion failure. Compare test logs, `tests`'s exit code, and Compose's exit code. Why do DB/API healthchecks still report healthy?

**Exercise 5 — Comparing short and long forms.** Run both `up --exit-code-from tests` and `up --abort-on-container-exit --exit-code-from tests` on a properly reset lab. What differs in intent and expected outcome?

**Exercise 6 — `--abort-on-container-failure`.** Switch to `up --abort-on-container-failure` when tests PASS. Why do API/DB containers stay running and why may the foreground command not exit? Which flag should you use to stop even on PASS?

**Exercise 7 — Forgetting the profile.** Omit `--profile ci` and run `docker compose up`. Why might `tests` fail to start? How do you verify with `docker compose config --services`?

**Exercise 8 — Wrong exit code from test.** Modify a hypothetical test script to print `FAILED` yet `exit 0`. What does the pipeline observe under `--exit-code-from`? Rewrite it so failed assertions make the container exit non-zero.

**Exercise 9 — Helper exits early.** Add a `prepare` service running `echo prepared` then exiting 0 into an `up --abort-on-container-exit` session. Describe the risk of aborting before tests finish and redesign using a separate CI step.

**Exercise 10 — Dependency crash.** Suppose the API crashes mid-test. Explain what triggers abort, which evidence to inspect in `ps -a`/logs, and why an incomplete test's exit code cannot be treated as a full conclusion.

**Exercise 11 — Detached mode.** Why is `up -d --exit-code-from tests` inappropriate? Design the two-step `up -d --wait db api` and `run --rm tests` flow for running multiple suites.

**Exercise 12 — Preserving error codes during cleanup.** Write a shell script that saves `up --exit-code-from tests`'s return code, displays `ps -a`, runs `down`, and exits with the original test code when tests FAIL. What goes wrong if it returns `down`'s final exit code?

**Exercise 13 — Project isolation.** Two CI jobs share a repository/Compose project name. List risks to networks, containers, and named volumes; propose using unique `-p` names and avoiding unnecessary host port publishing.

**Exercise 14 — Named volumes.** After `up --exit-code-from tests`, does the DB volume still exist? What about after `down`? Distinguish `down` from `down --volumes` and state when deleting a CI job's volume is permissible.

**Exercise 15 — Timeouts.** Tests deadlock while API/DB stay healthy. Why doesn't `--abort-on-container-exit` save CI from hanging? Design request, suite, and job timeouts alongside controlled cleanup.

**Exercise 16 — CI security.** The database password comes from a secret file, whereas `EXPECTED_API_NAME` is non-sensitive. List which data must never be logged, why passwords must not go into CLI arguments or Compose YAML, and how secret files should be permissioned for the runner.

**Exercise 17 — Writing a pipeline checklist.** Order: provisioning source/secrets, preflight, selecting project/profile, running `up --exit-code-from tests`, preserving exit code, safely collecting logs/artifacts, `down`, and returning the result code. If migrations and multiple suites are added, which strategy would you switch to?

**Passing criteria:** you correctly apply **`--abort-on-container-exit` to stop services when a container exits** and **`--exit-code-from tests` to select the `tests` service's result code**; know the second implies the first; distinguish them from `-d`, `--wait`, and `--abort-on-container-failure`; design a one-shot test service with sensible healthchecks/`depends_on`, avoid early-exiting helpers, preserve exit codes across cleanup, and clean up CI resources within scope.

## Takeaways

**For Compose integration testing in CI, design a `tests` service with a reliable termination point and exit code.** Use `docker compose --profile ci up --exit-code-from tests` when you want Compose to **start dependencies, wait for tests to complete, stop the stack, and return `tests`'s exit code**; add `--abort-on-container-exit` if you want the stopping mechanism stated explicitly, since `--exit-code-from` implies it. Never equate test PASS with healthy containers, never use `-d`/`--wait` in place of a test exit code, and never let early-exiting migration/helper containers trigger premature aborts. Once done, **save the exit code before cleanup**, safely collect logs/artifacts, use a CI-unique project, and delete named volumes only when certain they are temporary resources with no data to preserve.
