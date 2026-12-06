# Collecting Logs, Test Results, and Container Info on Failure with Docker Compose

## Learning Objectives

A Docker Compose pipeline can fail at many stages: invalid `compose.yaml`, image build errors, failure to create service containers, unready databases, abnormal process exits, healthchecks returning `unhealthy`, or a failed test assertion. If a pipeline merely prints `Job failed` and immediately runs `docker compose down`, operators may be left without enough evidence to pinpoint the root cause.

In the **Testing and CI** chapter, this lesson focuses on **collecting and preserving evidence when a multi-container Docker Compose stack fails**. The goal is not merely "having logs," but knowing **which logs to capture, when, from which service/container, and alongside which exit codes and test results**.

After this lesson, you will be able to:

1. Distinguish Compose CLI exit codes, container process states, Docker healthchecks, and test assertion results.
2. Design a failure artifact bundle including stdout/stderr, `docker compose logs`, `ps -a`, filtered `docker inspect` state, JUnit XML, JSON summary, and version metadata.
3. Capture evidence **before** `down`, `rm`, or container-removing cleanup steps; understand why `run --rm` requires redirecting output and writing result files out to the host.
4. Write Bash CI using `trap EXIT` and preserved error codes across build, startup, test, and cleanup failures.
5. Build a Python API + Redis + `tester` container lab using networks, named volumes, healthchecks, runtime secrets, and profile `tests`.
6. Trigger a controlled assertion failure, generate `junit.xml`/`summary.json`, and inspect the collected evidence to isolate the exact failing layer.
7. Diagnose exit codes, health status, OOM events, restart loops, DNS, host ports, mount permissions, and failures where tests never start.
8. Configure CI artifact uploads with appropriate retention and access controls while avoiding secrets or sensitive data in logs.
9. Record sufficient metadata for another engineer to reproduce the failure on a different machine or runner.

> Examples use Docker Compose v2 with Linux containers and Bash. Some CLI flags depend on version; verify with `docker compose version` and `docker compose --help`. Lab snippets use demo data and are not production configurations with full auth, monitoring, and backups.

## 1. Failures Do Not Always Belong to the Application Container

Saying "integration test failed" is only the pipeline's conclusion, not the root cause. There are at least four status layers:

| Layer | Measurement source | Question answered | What remains unproven |
|---|---|---|---|
| Compose CLI | Exit code of `config`, `build`, `up`, `run` | Did the invoked CLI operation succeed? | Whether the application behaves properly? |
| Process/container | `.State.Status`, `.State.ExitCode`, `RestartCount` | Is the main process still running or has it exited? | Whether real HTTP/SQL requests succeed? |
| Docker health | `.State.Health.Status` when healthcheck exists | Is the periodic probe passing or failing? | Whether all application features work? |
| Test runner | Exit code, test names, assertions, JUnit | Did the executed test cases meet expectations? | Whether untested paths also work? |

**Special note:** `docker compose logs` returns exit code 0 whenever reading logs succeeds, even if the logs contain errors. Similarly, `docker compose up -d` returning 0 does not mean integration tests passed.

~~~mermaid
flowchart TD
    A["Start CI job"] --> B["config -q"]
    B --> C{"Valid?"}
    C -->|No| F1["Compose model error<br/>no containers may exist"]
    C -->|Yes| D["build / up"]
    D --> E{"Created and started?"}
    E -->|No| F2["Build, image, port,<br/>volume, secret, or startup"]
    E -->|Yes| H["Health and dependencies"]
    H --> I{"Ready?"}
    I -->|No| F3["Running/unhealthy,<br/>exited, or timeout"]
    I -->|Yes| T["Run tests"]
    T --> U{"Assertions pass?"}
    U -->|No| F4["Business/test failure"]
    U -->|Yes| P["PASS within test scope"]
    F1 --> C0["Collect appropriate evidence"]
    F2 --> C0
    F3 --> C0
    F4 --> C0
~~~

### Evidence Selection by Failing Stage

| Failing stage | Primary sources to inspect | Sources that may not exist yet |
|---|---|---|
| `docker compose config -q` | `config` output, commit, Compose version, list of config files | Container logs, JUnit, Docker inspect |
| Image pull/build | `startup.log` with CLI output, Dockerfile and revision, registry/dependency errors | API runtime logs if the process never started |
| Container create/start | `up` output, `ps -a`, service logs, mounts/ports/networks, and container state | JUnit if `tester` never ran |
| Healthcheck/dependency | `ps -a`, health state, service logs, dependency status | Business assertions if Compose blocked `tester` |
| Test assertion | Test exit code, JUnit, test console, JSON summary, logs, and container state | Do not ignore runtime metadata just because JUnit exists |
| Cleanup | `cleanup.log` and preserved original exit code | Never replace the failure code with cleanup's code |

## 2. Minimum Diagnostic Artifact Bundle

A useful bundle for every CI run can contain:

~~~text
artifacts/
├── config-check.log
├── startup.log
├── test-console.log
├── unittest-output.txt
├── junit.xml
├── summary.json
├── compose-ps.txt
├── container-state.txt
├── services.log
├── metadata.txt
└── cleanup.log
~~~

| File | Source | Purpose |
|---|---|---|
| `config-check.log` | stdout/stderr of `docker compose config -q` | Explains invalid configuration if CI fails before startup. |
| `startup.log` | stdout/stderr of `docker compose up -d --build` | Pull, build, mount, port-binding, or container create/start failures. |
| `test-console.log` | stdout/stderr of `docker compose run` | Failures creating the test container, imports/tracebacks, or test output. |
| `unittest-output.txt` | Text runner inside `tester` container | Executed test names, assertion failures, and exceptions. |
| `junit.xml` | Structured reporter from test runner | Per-case results/failures/errors for CI UI display. |
| `summary.json` | Test runner | Total tests, failures, errors, skipped, duration, and PASS/FAIL. |
| `compose-ps.txt` | `docker compose ps -a` | Per-service/container state before teardown. |
| `container-state.txt` | Field-limited `docker inspect --format` | Status, exit code, OOMKilled, health, restart count, timestamps. |
| `services.log` | `docker compose logs --timestamps --no-color` | Service logs, dependencies, and runtime errors. |
| `metadata.txt` | UTC timestamp, commit, Docker/Compose version, exit code | Helps reproduce and compare CI runners. |
| `cleanup.log` | Teardown output | Shows whether project cleanup succeeded. |

Not every run produces every file. For example, if `config -q` fails before creating containers, no JUnit file can exist from tests that never ran. **A missing JUnit file must be interpreted by failing stage**, never as "zero tests failed."

### Preserving Collection Order

~~~mermaid
flowchart LR
    A["config/build/up"] --> B["Run tests"]
    B --> C{"Outcome?"}
    C -->|FAIL| D["Save original exit code"]
    D --> E["Capture ps, logs, inspect,<br/>and test results"]
    E --> F["Clean up containers/network"]
    C -->|PASS| G["Keep summary/test results<br/>per policy"]
    G --> F
    F --> H["CI receives ORIGINAL exit code"]
~~~

**Never run `down` before `inspect`:** `docker compose down` typically stops and removes the project's containers and networks. Afterward, `docker inspect` can return "No such object" and logs for removed containers are no longer readable via Compose.

**Do not expect `run --rm` to keep the test container:** it removes the one-off container on exit. Redirect stdout/stderr to the host, and write JUnit files to a bind mount or copy them out while the container still exists.

## 3. Multi-Container Lab: API, Redis, and Tester

The lab has three services:

- `redis`: stores a counter using named volume `redis_data`, healthcheck `redis-cli ping`, and no published host port.
- `api`: Python HTTP server connecting to Redis via DNS `redis`, exposing `/healthz`, `/greeting`, `/counter`, and a demo-token endpoint.
- `tester`: one-shot container in profile `tests`, waits for API healthy, runs `unittest`, and writes results into `/artifacts` bind-mounted from the host.

Network `backend` connects the services. The demo token is granted via Compose secrets **only** to API and tester. All lab data is synthetic.

### 3.1. Project Structure

~~~text
compose-ci-evidence/
├── compose.yaml
├── .env
├── .gitignore
├── api/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app.py
├── tests/
│   ├── run_tests.py
│   └── test_e2e.py
├── secrets/
│   └── api_token.txt
├── artifacts/
└── ci/
    └── run.sh
~~~

On Linux/macOS/WSL with Bash:

~~~bash
mkdir -p api tests secrets artifacts ci
umask 077
openssl rand -hex 24 > secrets/api_token.txt
~~~

If OpenSSL is unavailable, generate a random token with an equivalent secure tool. Never commit token values, even for this lab.

`.gitignore`:

~~~gitignore
secrets/
artifacts/
.env.local
__pycache__/
*.pyc
~~~

`.env`:

~~~dotenv
API_PORT=8080
~~~

`.gitignore` only prevents untracked files from being committed; it **does not revoke** secrets already committed earlier. Production requires rotation, access control, and real auditing.

## 4. Python API: Both Readiness and Testable Logic

`api/requirements.txt`:

~~~text
redis==5.2.1
~~~

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY app.py /app/app.py

EXPOSE 8000
CMD ["python", "-u", "/app/app.py"]
~~~

Installing dependencies before copying application code lets `pip install` reuse build cache when only `app.py` changes. This demo uses an image tag and one direct dependency; CI environments needing high reproducibility should pin digests and lock transitive dependencies.

`api/app.py`:

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import hmac
import json
import os

from redis import Redis
from redis.exceptions import RedisError

API_TOKEN = Path(
    os.environ["API_TOKEN_FILE"]
).read_text(encoding="utf-8").strip()

if not API_TOKEN:
    raise RuntimeError("demo API token is empty")

GREETING = os.getenv("GREETING", "xin-chao")

client = Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    decode_responses=True,
    socket_connect_timeout=2,
    socket_timeout=2,
)


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, value):
        data = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlsplit(self.path).path

        try:
            if path == "/healthz":
                client.ping()
                self.reply(200, {"status": "ready"})

            elif path == "/greeting":
                self.reply(200, {"greeting": GREETING})

            elif path == "/counter":
                current = int(client.get("demo_counter") or 0)
                self.reply(200, {"counter": current})

            elif path == "/private/ping":
                supplied = self.headers.get("X-Demo-Token", "")
                if hmac.compare_digest(supplied, API_TOKEN):
                    self.reply(200, {"ok": True})
                else:
                    self.reply(403, {"error": "forbidden"})

            else:
                self.reply(404, {"error": "not found"})

        except RedisError as exc:
            print("redis read error:", type(exc).__name__, flush=True)
            self.reply(503, {"error": "redis unavailable"})

    def do_POST(self):
        if urlsplit(self.path).path != "/counter":
            self.reply(404, {"error": "not found"})
            return

        try:
            value = int(client.incr("demo_counter"))
            self.reply(200, {"counter": value})
        except RedisError as exc:
            print("redis write error:", type(exc).__name__, flush=True)
            self.reply(503, {"error": "redis unavailable"})

    def log_message(self, fmt, *args):
        # Never log authorization headers or token contents.
        print("api:", fmt % args, flush=True)


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

| Endpoint | Function | Failures to distinguish |
|---|---|---|
| `GET /healthz` | `PING`s Redis before returning HTTP 200. | Process may be running while Redis timeout makes health unhealthy. |
| `GET /greeting` | Returns greeting from environment. | Test fails when expectation mismatches response despite healthy API. |
| `GET /counter` | Reads counter stored in Redis. | Stale volume data can leave counter non-zero. |
| `POST /counter` | Increments Redis counter. | Tests can verify relative increment. |
| `GET /private/ping` | Compares header against mounted demo token. | Wrong credential returns HTTP 403; never log token to debug. |

This API is for local/CI use: Redis lacks authentication and the counter endpoint has no authorization. Publish only to loopback per Compose, and never use it as a production API holding user data.

## 5. Test Cases and Structured Results

`tests/test_e2e.py`:

~~~python
import json
import os
import unittest

from pathlib import Path
from urllib.request import Request, urlopen

BASE = os.getenv("BASE_URL", "http://api:8000").rstrip("/")


def request_json(path, method="GET", headers=None):
    request = Request(
        BASE + path,
        data=b"" if method == "POST" else None,
        headers=headers or {},
        method=method,
    )
    with urlopen(request, timeout=5) as response:
        return response.status, json.load(response)


class ComposeIntegrationTests(unittest.TestCase):
    def test_01_health(self):
        status, data = request_json("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ready")

    def test_02_greeting(self):
        status, data = request_json("/greeting")
        self.assertEqual(status, 200)
        expected = os.getenv("EXPECTED_GREETING", "xin-chao")
        self.assertEqual(data["greeting"], expected)

    def test_03_counter(self):
        _status, before = request_json("/counter")
        _status, after = request_json("/counter", method="POST")
        self.assertEqual(after["counter"], before["counter"] + 1)

    def test_04_demo_token(self):
        token = Path("/run/secrets/api_token").read_text(
            encoding="utf-8"
        ).strip()
        status, data = request_json(
            "/private/ping",
            headers={"X-Demo-Token": token},
        )
        self.assertEqual(status, 200)
        self.assertIs(data["ok"], True)
~~~

These four checks are **relatively independent**. The counter test avoids assuming Redis starts empty because a named volume may preserve prior state. The token test sends a header without printing the credential. `EXPECTED_GREETING` allows simulating a controlled assertion failure without breaking the API.

### Why Use JUnit Instead of Just an Exit Code?

A non-zero exit code only says the suite did not pass. `junit.xml` tells CI which specific test case failed/errored, while `unittest-output.txt` preserves tracebacks. `summary.json` gives a machine-readable overview. If the test container never started or the reporter crashed early, JUnit will be absent; in that case inspect `test-console.log` and `startup.log`.

Python's standard library `unittest` provides a text runner; the lab adds a small XML reporter to avoid external plugin dependencies.

`tests/run_tests.py`:

~~~python
import json
import sys
import time
import unittest
import xml.etree.ElementTree as ET

from pathlib import Path

OUTPUT = Path("/artifacts")
OUTPUT.mkdir(parents=True, exist_ok=True)


def flatten(suite):
    for value in suite:
        if isinstance(value, unittest.TestSuite):
            yield from flatten(value)
        else:
            yield value


def main():
    suite = unittest.defaultTestLoader.discover(
        start_dir="/tests",
        pattern="test_*.py",
    )
    cases = list(flatten(suite))
    start = time.perf_counter()

    with (OUTPUT / "unittest-output.txt").open(
        "w", encoding="utf-8"
    ) as stream:
        result = unittest.TextTestRunner(
            stream=stream,
            verbosity=2,
        ).run(suite)

    duration = time.perf_counter() - start

    failures = {test.id(): message for test, message in result.failures}
    errors = {test.id(): message for test, message in result.errors}
    skipped = {test.id(): reason for test, reason in result.skipped}

    xml = ET.Element(
        "testsuite",
        name="compose-integration",
        tests=str(result.testsRun),
        failures=str(len(result.failures)),
        errors=str(len(result.errors)),
        skipped=str(len(result.skipped)),
        time=f"{duration:.3f}",
    )

    for test in cases:
        node = ET.SubElement(
            xml, "testcase",
            classname=test.__class__.__name__,
            name=test._testMethodName,
        )
        if test.id() in failures:
            ET.SubElement(
                node, "failure", message="assertion failed"
            ).text = failures[test.id()]

        if test.id() in errors:
            ET.SubElement(
                node, "error", message="execution error"
            ).text = errors[test.id()]

        if test.id() in skipped:
            ET.SubElement(
                node, "skipped", message=skipped[test.id()]
            )

    ET.ElementTree(xml).write(
        OUTPUT / "junit.xml",
        encoding="utf-8",
        xml_declaration=True,
    )

    summary = {
        "tests": result.testsRun,
        "failures": len(result.failures),
        "errors": len(result.errors),
        "skipped": len(result.skipped),
        "duration_seconds": round(duration, 3),
        "status": "PASS" if result.wasSuccessful() else "FAIL",
    }

    (OUTPUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print(json.dumps(summary, ensure_ascii=False), flush=True)
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
~~~

**Remember:** this reporter demonstrates basic JUnit output without per-testcase timing or all metadata of a full-featured JUnit plugin. It upholds one critical invariant: **when `result.wasSuccessful() == False`, the process exits non-zero**, never writing XML and then exiting 0.

Files written to `/artifacts` land on a host bind mount, so they survive even after `docker compose run --rm` deletes the `tester` container.

## 6. Complete Compose File

`compose.yaml`:

~~~yaml
name: compose-ci-evidence

services:
  redis:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    networks:
      - backend
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: compose-ci-evidence-api:local
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
      GREETING: xin-chao
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 8
      start_period: 5s

  tester:
    image: python:3.12-alpine
    profiles: ["tests"]
    command: ["python", "-u", "/tests/run_tests.py"]
    environment:
      BASE_URL: http://api:8000
      EXPECTED_GREETING: "${EXPECTED_GREETING:-xin-chao}"
    volumes:
      - ./tests:/tests:ro
      - ./artifacts:/artifacts
    secrets:
      - api_token
    networks:
      - backend
    depends_on:
      api:
        condition: service_healthy

networks:
  backend:

volumes:
  redis_data:

secrets:
  api_token:
    file: ./secrets/api_token.txt
~~~

Here:

- API calls Redis at `redis:6379`, and tester calls API at `api:8000`. These are **container ports** on `backend`, not host ports.
- Redis defines no `ports`; only API publishes `127.0.0.1:8080` for local debugging.
- API sets `API_TOKEN_FILE` to read the secret file; both API and tester receive `api_token`. Redis does not.
- `depends_on: service_healthy` makes tester wait for API readiness at startup. It **does not guarantee assertions will pass**, nor replace post-startup application retries.
- `redis_data` preserves the counter across recreates. If a CI job needs completely clean state, use a separate project/volume.
- Profile `tests` prevents tester from running on a normal `up -d api`; the service can still be targeted explicitly.

## 7. Running Manually and Capturing Test Output

Validate config and start the stack:

~~~bash
docker compose version
docker compose config -q
docker compose up -d --build api
docker compose ps -a
docker compose logs --no-color --timestamps --tail=80 redis api
~~~

Test the API from the host:

~~~bash
docker compose port api 8000
curl -i http://127.0.0.1:8080/healthz
curl -i http://127.0.0.1:8080/greeting
curl -i http://127.0.0.1:8080/counter
~~~

Expect `/healthz` to return HTTP 200, `/greeting` to return `xin-chao`, and counter to be an integer (possibly non-zero if the volume already holds data).

Run tester:

~~~bash
mkdir -p artifacts
docker compose --profile tests run --rm -T tester
~~~

On success, `summary.json` shows `"status": "PASS"` and `junit.xml` lists all `testcase` elements. To preserve both stdout/stderr of the one-off container:

~~~bash
if docker compose --profile tests run --rm -T tester \
    > artifacts/test-console.log 2>&1; then
  test_rc=0
else
  test_rc=$?
fi

printf 'tester exit code: %s\n' "$test_rc"
~~~

The `if` wrapper prevents shells running with `set -e` from exiting early before saving the exit code. After `run --rm`, the `tester` container is removed; never assume `docker compose logs tester` or `docker inspect tester` will still yield full details.

### Triggering a Controlled Assertion Failure

In Bash:

~~~bash
if EXPECTED_GREETING=sai-khac \
    docker compose --profile tests run --rm -T tester \
    > artifacts/test-console.log 2>&1; then
  test_rc=0
else
  test_rc=$?
fi
printf 'tester exit code: %s\n' "$test_rc"
~~~

Expected result:

- `test_02_greeting` fails: API returns `xin-chao`, while test expects `sai-khac`.
- `junit.xml` contains a `failure` element; `summary.json` records `FAIL`.
- `unittest-output.txt` records the assertion mismatch; `test-console.log` captures the Compose/test output.
- Tester returns non-zero, while API/Redis may remain running/healthy. This shows **test assertions** and **Docker health** are independent forms of evidence.

Inspect:

~~~bash
cat artifacts/summary.json
grep -n 'failure' artifacts/junit.xml
docker compose ps -a
docker compose logs --timestamps --no-color --tail=80 api redis
~~~

## 8. CI Script with `trap EXIT` and Exit Code Preservation

A dangerous pitfall:

~~~bash
docker compose --profile tests run --rm -T tester
docker compose down
exit $?
~~~

Here the final `$?` usually reflects `down`'s exit code, not `tester`'s. If tests fail yet cleanup succeeds, the pipeline can **report a false PASS**. With `set -e`, the script may exit immediately when tests fail before collecting logs.

`ci/run.sh` below solves both issues:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

mkdir -p artifacts
compose=(docker compose -f compose.yaml)

collect_on_exit() {
  local original_rc="$1"
  trap - EXIT

  # Metadata for reproduction; never dump full environment.
  {
    printf 'finished_utc=%s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)"
    printf 'git_commit=%s\n' \
      "$(git rev-parse --short=12 HEAD 2>/dev/null || printf unknown)"
    docker compose version
    docker version --format 'engine_version={{.Server.Version}}' \
      2>/dev/null || true
    printf 'pipeline_exit_code=%s\n' "$original_rc"
  } > artifacts/metadata.txt 2>&1 || true

  if [ "$original_rc" -ne 0 ]; then
    echo "Collecting failure evidence (exit=$original_rc)" >&2

    # MUST collect before down deletes containers.
    "${compose[@]}" ps -a \
      > artifacts/compose-ps.txt 2>&1 || true

    "${compose[@]}" logs --timestamps --no-color --tail=300 \
      > artifacts/services.log 2>&1 || true

    # Pick specific status fields; never dump full docker inspect in CI.
    : > artifacts/container-state.txt
    container_ids="$("${compose[@]}" ps -a -q 2>/dev/null || true)"

    for cid in $container_ids; do
      docker inspect --format \
        '{{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
        "$cid" >> artifacts/container-state.txt 2>&1 || true
    done
  fi

  # Whether cleanup succeeds or fails, it MUST NOT overwrite the original error.
  "${compose[@]}" --profile tests down --remove-orphans \
    > artifacts/cleanup.log 2>&1 || true

  exit "$original_rc"
}

trap 'collect_on_exit "$?"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

"${compose[@]}" config -q \
  > artifacts/config-check.log 2>&1

"${compose[@]}" up -d --build api \
  > artifacts/startup.log 2>&1

if "${compose[@]}" --profile tests run --rm -T tester \
    > artifacts/test-console.log 2>&1; then
  cat artifacts/test-console.log
  echo "Integration tests passed"
else
  test_rc=$?
  cat artifacts/test-console.log >&2 || true
  echo "Integration tests failed (exit=$test_rc)" >&2
  exit "$test_rc"
fi
~~~

### Explaining the Script's Invariants

1. `set -Eeuo pipefail` stops normal execution if a required command fails.
2. `trap 'collect_on_exit "$?"' EXIT` receives the exit code the script is carrying on exit.
3. `original_rc` is stored in its own variable. Log-collection and cleanup commands carry `|| true` so diagnostic failures do not mask the primary failure.
4. `ps -a`, `logs`, and `inspect` run **before** `down`. After `down`, containers may no longer exist to inspect.
5. `docker inspect --format` extracts only status, exit code, OOM, health, restarts, and timestamps; it never dumps full environments or mounts.
6. stdout/stderr of `up` and `run` are captured **directly from the Compose CLI**, ensuring errors occurring before the application logs anything still leave artifacts.
7. JUnit/summary files live on a bind mount. If `tester` never ran due to config/build failure, those files will not exist; inspect `config-check.log` or `startup.log`.
8. Finally `exit "$original_rc"` returns the real PASS/FAIL status of the mandatory stage to CI.

`docker compose logs -f` is **unsuitable** inside this trap because it follows logs indefinitely and hangs the job. Take a finite snapshot with `--tail` and omit `-f`.

### Running the Script

~~~bash
# Passing case:
bash ci/run.sh

# Controlled failing case:
EXPECTED_GREETING=sai-khac bash ci/run.sh
~~~

In the failing case, the script must exit non-zero while preserving test output, logs, `ps`, and container metadata **before `down`**.

**Important about previous runs:** the lab writes artifacts to fixed filenames. In real CI, use a dedicated workspace/artifact path per job/run; rerunning in the same folder can leave an old `junit.xml` behind when a new run fails **before `tester` starts**. Never attribute stale artifacts to a new run merely because the file exists. Use clean workspaces or safely validated run-ID paths.

## 9. Reading Artifacts in Order, Not Just the Largest File

After a job fails, inspect in order:

1. **`metadata.txt`**: commit, Compose/Docker versions, UTC timestamp, original exit code.
2. **`config-check.log` and `startup.log`**: did the pipeline pass config/build/startup?
3. **`summary.json`/`junit.xml`/`unittest-output.txt`** if the test runner ran: which test failed, and was it an assertion or an exception?
4. **`compose-ps.txt`/`container-state.txt`**: which container exited, went unhealthy, or entered a restart loop; exit code, OOM, health?
5. **`services.log`**: dependency, readiness, connection errors, or exceptions around the failure timestamp.
6. **`test-console.log`**: errors creating the test container, stdout/stderr exceptions, or failure writing artifacts.
7. **Source at the matching commit**: verify test config, allowed environment variables, and reproduction steps.

For example, a run might record:

~~~text
summary.json:
  status=FAIL, failures=1, errors=0

unittest-output.txt:
  test_02_greeting assertion: xin-chao != sai-khac

container-state.txt:
  api status=running health=healthy
  redis status=running health=healthy
~~~

This is illustrative output, not a live run from the current machine. Reasonable diagnosis: **a test assertion mismatched the returned data**, with no evidence Redis crashed. Check `EXPECTED_GREETING` before restarting Redis.

Conversely, if `startup.log` shows a host port binding failure and `junit.xml` is absent, the failure occurred **before tests ran**. Never report "0 test failures → PASS."

## 10. `docker compose logs`: Choosing the Right Logs and Timing

### 10.1. Basic Commands

~~~bash
docker compose logs
docker compose logs api redis
docker compose logs --no-color --timestamps --tail=100 api redis
~~~

| Invocation | Benefit | Limitation |
|---|---|---|
| `logs api redis` | Focuses on services related to dependency errors. | Can miss errors in other services if narrowed too tightly. |
| `--timestamps` | Correlates event timing across services. | Clocks, buffers, and flush delays can still differ. |
| `--no-color` | Cleaner logs for grepping and CI display. | Does not redact sensitive data. |
| `--tail=100` | Prevents overly large artifacts. | Can truncate root causes from early startup. |
| `--since` when supported | Captures only a relevant time window. | Requires consistent UTC/timezone handling. |
| `-f`/`--follow` | Interactive live tailing during debugging. | **Never place in a finite collection trap** without a timeout. |

During local development, you can run:

~~~bash
docker compose logs -f --tail=50 api
~~~

However, `-f` keeps streaming as long as the service runs. Placing it inside a CI `EXIT` trap without stopping causes the pipeline to **hang at the failure-collection step**. The lesson script intentionally takes a bounded `logs --tail` snapshot instead of following.

### 10.2. Process Logs Differ from Compose CLI Output

`docker compose logs api` mainly captures stdout/stderr from processes inside the container per the logging driver. It does not guarantee capturing:

- Compose syntax errors occurring before containers exist.
- Dockerfile, `pip install`, image pull, or registry errors.
- Host port collisions, network/volume creation failures, or missing secret files.
- Failures creating the one-off `tester` container before Python starts.
- Output of `tester` removed by `run --rm` unless redirected to the host.

Therefore `config-check.log`, `startup.log`, and `test-console.log` are **mandatory supplements**. Service logs alone are insufficient when a pipeline fails to stand up the stack.

### 10.3. When `services.log` Is Empty

Do not assume the application had no errors. Ask: were containers even created? Did `docker compose down` run too early? Are you using the exact project name and Docker context? Does the logging driver allow reading logs back via Docker CLI? Did the process crash before writing a single line?

When needed, check Docker Engine's logging/rotation policy and your organization's centralized logging system. Some logs may be rotated or outside `docker compose logs`'s scope. Capturing `up` output from the start reduces reliance on whether containers ever ran.

### 10.4. Timestamps and Correlation IDs

Timestamped logs alone do not prove strict causal ordering across containers. Where the application supports it, use request/trace IDs to link gateway, API, and worker entries:

~~~text
gateway request_id=r42 path=/api/items status=503
api     request_id=r42 redis_operation=INCR result=timeout
redis   ... resource pressure ...
~~~

This is an illustrative log format, not lab output. Never put passwords, tokens, or sensitive user data inside correlation IDs. Standardize on UTC and log levels to simplify comparing CI runs.

## 11. Collecting Container Info with `ps` and `inspect`

### 11.1. `ps -a` Must Run Before Cleanup

~~~bash
docker compose ps -a
docker compose ps -a -q
~~~

The `-a` flag reveals exited containers, not just running ones. When Compose fails to create containers due to config/build failures, an empty list is expected — **it never means all tests passed**.

### 11.2. Scope `docker inspect` to Explicit Fields

The following command is unsuitable as a default artifact uploader:

~~~bash
docker inspect "$cid" > artifacts/full-inspect.json
~~~

It can expose environment variables, labels, mounts, host paths, and internal metadata. In the lab, extract only state fields:

~~~bash
cid="$(docker compose ps -a -q api)"
docker inspect --format \
  '{{.Name}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}} health={{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' \
  "$cid"
~~~

Sample output:

~~~text
/compose-ci-evidence-api-1 status=running exit=0 oom=false restarts=0 health=healthy
~~~

Checking `if .State.Health` avoids assuming every container defines a healthcheck. `inspect` succeeds only while the container still exists. For a `tester` container removed by `run --rm`, container metadata cannot be queried afterward — which is why exit code, test console, and JUnit must be captured during execution.

### 11.3. Distinguishing Exit Codes, OOM, and Health

| Signal | Careful interpretation | Additional checks needed |
|---|---|---|
| `Exited (0)` | Process exited reporting success. | Did tests actually run assertions; what does JUnit say? |
| `Exited (1)` | Process reported a general error. | Tracebacks, logs, config, and mount/secret permissions. |
| `Exited (137)` | Usually terminated by `SIGKILL` (128 + 9). | OOM, stop timeout, manual kill, or another cause. |
| `Exited (143)` | Usually terminated by `SIGTERM` (128 + 15). | Intentional stop vs. crash; did app clean up cleanly? |
| `running + unhealthy` | PID 1 is alive, health probe is failing. | Probe logic, timeouts, DNS, dependencies, and app logs. |
| `restarting`/rising restart count | Runtime is restarting the process per policy. | Repeated startup, configuration, or resource errors. |

**Exit code 137 alone does not prove an OOM kill.** Cross-check `.State.OOMKilled`, runtime events, memory limits, and host conditions. Docker health status `unhealthy` does not make Docker Engine restart the container under normal restart policies.

Healthchecks can store output in `.State.Health.Log`, which might expose URLs/tokens if a probe was poorly written. Default artifacts should collect only health **status**; if collecting detailed health logs, control their contents and access carefully.

## 12. Failure Scenarios and Their Matching Evidence Sources

### A — Invalid Compose Configuration

The snippet below intentionally uses an invalid field type:

~~~yaml
services:
  api:
    ports:
      invalid_key: "8080:8000"
~~~

If `docker compose config -q` fails, do not look for API logs or JUnit; containers were likely never created. Read `config-check.log`, commit revision, and Compose version. Fix YAML in a lab copy; never delete named volumes just to fix syntax errors.

### B — Image Pull/Build Failure

If a Python dependency fails to download, the registry errors, or Dockerfile syntax is invalid, `startup.log` matters far more than `services.log`. The API process may never have started to write any logs.

### C — Container Running Yet Healthcheck Fails

If API is running while the Redis hostname is wrong or Redis times out, `depends_on` can block `tester` from starting. Inspect `compose-ps.txt`, `container-state.txt`, and `services.log`; missing JUnit on that run is not a reporter bug.

### D — Tester Fails While API/Redis Are Healthy

When `EXPECTED_GREETING=sai-khac`, `test_02_greeting` reports an assertion mismatch. Read JUnit and the test's **non-sensitive** expected environment. Do not jump to "Redis crashed" merely because the test runner exited 1.

### E — Tester Cannot Write Artifacts

Possible causes: the `tester` container was never created, `./tests` mounted wrong, `/artifacts` is not writable, disk is full, or the reporter crashed before writing. `test-console.log` and `docker compose run`'s exit code are the primary sources. Missing JUnit **never** means 0 failures.

### F — Cleanup Also Fails

Inspect `cleanup.log`, yet always preserve `original_rc`. If tests exited 1 and `down` exited 0, the job must still FAIL. If tests passed yet cleanup failed, CI policy must decide whether leaked resources should fail the job; never ignore it silently in real operations. The lab script prioritizes preserving the original test status while logging cleanup separately.

## 13. Uploading Artifacts Even When Tests Fail

GitHub Actions example on a Linux runner:

~~~yaml
name: Compose integration evidence

on:
  push:
  pull_request:

permissions:
  contents: read

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - uses: actions/checkout@v4

      - name: Run Compose integration
        run: bash ci/run.sh

      - name: Upload test results and diagnostics
        if: ${{ always() }}
        uses: actions/upload-artifact@v4
        with:
          name: compose-evidence-${{ github.run_id }}-${{ github.run_attempt }}
          path: artifacts/
          if-no-files-found: warn
          retention-days: 7
~~~

- `run.sh` exits non-zero on config/build/start/test failure; artifact upload must not alter that failure status.
- `if: always()` ensures the upload step runs even if an earlier step failed. If the runner is killed or force-cancelled, upload may still not run: **never treat it as an absolute guarantee**.
- Naming artifacts with run ID/attempt avoids colliding across reruns.
- `retention-days: 7` is illustrative; align with your team's policy.
- `if-no-files-found: warn` warns when files are missing; tighten it if missing artifacts should fail the step.
- Never grant production secrets to workflows running untrusted pull requests. Control artifact download permissions and retention.

In GitLab CI/Jenkins or other platforms, use the equivalent `always`/`on_failure` mechanism to upload results. The logical order remains **test → collect → cleanup → upload → return original failure**.

### Guarding Against Stale Artifacts from Previous Runs

The lab uses fixed names `junit.xml` and `summary.json`. If a previous run wrote JUnit and the next run fails at `config` before starting `tester`, old JUnit files may remain. Real CI should use a fresh workspace per job/run or a verified run-ID output folder, record metadata, and never assume "JUnit exists = `tester` ran in this run."

Never execute recursive deletes against dynamic paths without verifying project ownership.

## 14. Metadata for Reproducing Failures on Other Runners

When a teammate receives a "Redis timeout" log, they also need to know the execution conditions:

| Category | Data to record | Purpose |
|---|---|---|
| Source | Commit/revision, build ID | Identifies exact code at failure time. |
| CI | Run ID, attempt, failing stage, UTC | Links exact pipeline run and artifacts. |
| Docker | Engine/Compose versions, relevant context | Detects runtime upgrades or wrong daemon. |
| Compose | `-f` files and order, project name, profiles | Reproduces the exact effective model. |
| Images | Verified tag/digest/platform | Avoids mutable tags or mismatched multi-arch images. |
| Inputs | Seed/state, non-sensitive vars, flags | Distinguishes environment and dataset. |
| Resources | CPU/RAM/disk limits if set | Investigates OOM, timeouts, performance. |
| Outputs | Original exit code, test summary, log files | Pinpoints failing stage and test case. |

**Never** dump by default:

~~~bash
env > artifacts/full-environment.txt
docker inspect "$cid" > artifacts/full-inspect.json
docker compose config > artifacts/full-config.yaml
~~~

These files can leak credentials, mount paths, tokens, or sensitive infrastructure details. Prefer allowlisting only needed fields and protecting artifact channels.

## 15. Parallel CI: Unique Projects Alone Are Not Enough

### 15.1. Consistent Project Names

Example dedicated project with a sanitized ID:

~~~bash
docker compose -p ci-evidence-42 config -q
docker compose -p ci-evidence-42 up -d --build api
docker compose -p ci-evidence-42 --profile tests run --rm -T tester
docker compose -p ci-evidence-42 down
~~~

Use the **exact same `-p`** for config/up/logs/inspect/down. Switching projects mid-run yields empty logs or tears down another stack.

The lab script uses top-level `name: compose-ci-evidence` for simplicity. On a shared CI runner, extend the script to accept a controlled job-unique project name.

### 15.2. Host Ports Can Still Collide

Two distinct projects can still attempt to bind `127.0.0.1:8080` on the same host. When `tester` calls `api:8000` internally, CI can use an override omitting host ports or assign unique/dynamic host ports. When host access is needed, query the actual mapping with `docker compose port api 8000`.

### 15.3. Named Volumes and External Volumes

The default `redis_data` volume is prefixed per project. Using `external: true` with a fixed name lets multiple projects touch shared data, causing flaky tests and breaking isolation.

`docker compose down` preserves named volumes by default; long-lived runners need a controlled cleanup workflow for **job-owned disposable** data. Never run `down -v` or global `prune` on shared daemons without verifying impact.

## 16. Access Control and Protecting Artifacts

A diagnostic evidence bundle can hold more sensitive data than a standard test report.

| Risk | Mitigation |
|---|---|
| Assertions print emails/IDs/PII in tracebacks | Use synthetic or masked data; limit payload dumps in failure messages. |
| App logs print secrets/cookies/headers | Suppress sensitive logging at source; redact before upload. |
| Full inspect/config leaks env and host paths | Save only allowlisted fields; never dump raw by default. |
| Healthcheck output embeds tokens | Keep secrets out of probes; limit extracting Health.Log. |
| Anyone can download artifacts | Enforce role-based access, encryption, and retention limits. |
| Untrusted CI PR receives real credentials | Separate environments and scopes; never grant production tokens. |
| Artifacts grow too large | Bound log tails, time windows, and verbosity. |
| Cleanup wipes a volume holding valuable data | Verify project/ownership; never blindly append `down -v`. |

If credential exposure is suspected, follow incident response and rotate/revoke per policy. Deleting an artifact does not prove a credential was never copied.

## 17. Incident Handoff Runbook on Failure

1. Read `metadata.txt` for run/commit/versions/original exit code.
2. Read `config-check.log` and `startup.log` to see how far the pipeline got.
3. If tests ran, read `summary.json`/`junit.xml` to distinguish assertion failures from execution errors.
4. Read `compose-ps.txt` and `container-state.txt` for exited, unhealthy, OOM, or restarting containers.
5. Check `services.log` around the failure timestamp, correlating request IDs and dependencies.
6. Check source at the matching commit, network/DNS, ports, secret grants, Redis state, and healthchecks.
7. Clearly separate **confirmed observations**, **hypotheses**, and **next verification steps**; never present guesses as root causes.

Sample handoff:

~~~text
Run: ci-evidence-42 / attempt 2
Source: revision recorded in metadata
Stage: integration tester
Original exit code: 1
Symptom: test_02_greeting assertion failed
Observed: actual "xin-chao"; expected "sai-khac"
Container snapshot: API/Redis running, healthy
Evidence: junit.xml, summary.json, test-console.log,
          services.log, container-state.txt
Next step: verify EXPECTED_GREETING passed to the CI invocation
~~~

This is illustrative data. In real reports, state only verified values and keep secrets/PII out of issues and artifact names.

## 18. Quick Diagnostic Reference

| Symptom | Possible cause | Sources to read |
|---|---|---|
| `config -q` fails, no JUnit | Invalid YAML/schema/interpolation variable. | `config-check.log`, source, and versions. |
| Build fails, `services.log` empty | API process never started. | `startup.log` and Dockerfile. |
| Tester never starts | API health not reached or test image pull failed. | `startup.log`, `test-console.log`, `compose-ps.txt`. |
| API running yet unhealthy | Broken healthcheck, Redis unreachable, timeout. | `container-state.txt`, logs, readiness checks. |
| JUnit fails though Redis healthy | Assertion mismatch or business/test-data bug. | `junit.xml`, `unittest-output.txt`. |
| Missing JUnit, test console shows mount error | Tester could not write file/bind mount. | `test-console.log`, host paths/permissions. |
| JUnit belongs to earlier run | Reused workspace without isolated output. | Run ID and metadata timestamps. |
| `docker compose logs tester` empty | `run --rm` already removed container. | Redirected test console and bind-mounted JUnit. |
| `inspect` says No such object | Container already removed by `down` or `--rm`. | Fix collect → cleanup ordering. |
| Exit 137, OOM uncertain | Could be SIGKILL from another source. | `OOMKilled`, events, resource limits. |
| `logs -f` hangs CI | Follow stream never terminates. | Use bounded logs snapshot without `-f`. |
| CI PASSES despite test failure | Cleanup/tee exit code overwrote test status. | `original_rc`, `trap EXIT`, `pipefail`. |
| Cleanup fails | Daemon/network error or permission issue. | `cleanup.log`, preserve original exit. |
| Multiple CI jobs clash on port/volume | Shared host port, project, or external volume. | Startup log, project name, mappings. |
| Artifact contains token | Logger/test printed sensitive data. | Restrict access, redact, rotate if needed. |

## 19. Practice Exercises

### Exercise A — Simulate an Assertion Failure

Run:

~~~bash
EXPECTED_GREETING=sai-khac bash ci/run.sh
~~~

Identify the failing test name, exit code, JUnit file, summary, and container states. **Passing criteria:** Do not claim the API crashed when only the test expectation differed.

### Exercise B — Failure Before Any Container Exists

In a **copy of the lab**, intentionally introduce an invalid `ports` type in Compose. Run the CI script, inspect `config-check.log`, and explain why no JUnit from the new run exists.

### Exercise C — Build Failure

Replace `redis==5.2.1` with a nonexistent package in a lab copy. Read `startup.log` and explain why `docker compose logs api` lacks the root cause.

### Exercise D — Unhealthy API

Change `REDIS_HOST` to a nonexistent name, rebuild/restart, and observe health and logs. Explain why a healthy Redis does not prove the API uses the right hostname.

### Exercise E — Distinguish Exit 137 from OOM

A container reports `exit=137` and `oom=false`. List at least three alternative hypotheses and the evidence needed to verify each.

### Exercise F — Collecting After Cleanup

In a disposable lab, try running `down` before `inspect` and compare what evidence remains. **Passing criteria:** Know which metadata disappears once containers are removed.

### Exercise G — Preserving the Test Exit Code

Analyze this flawed snippet:

~~~bash
docker compose --profile tests run --rm -T tester
docker compose down
exit $?
~~~

Rewrite it using `test_rc` or `trap EXIT` so it always exits non-zero when tests fail, even if cleanup succeeds.

### Exercise H — JUnit File from One-Shot Tester

Run `run --rm` and verify `artifacts/junit.xml` persists on the host. Explain the roles of bind mounts and stdout/stderr redirection.

### Exercise I — Artifact Security

Suppose a test accidentally logs an Authorization token in a failure message. Design the response policy: stopping logging at source, access controls, retention, incident response, and token rotation/revocation.

### Exercise J — Parallel CI Runs

Two jobs share a daemon and host port 8080. Design unique project names, options to drop/isolate host ports, separate test volumes, log preservation, and avoiding cross-project cleanup.

### Exercise K — Analyzing a Flaky Test

Once every 30 runs, the counter test times out while the Redis snapshot shows healthy. Propose correlation IDs, timestamps, metrics, bounded timeouts/retries, and controlled reproduction. **Passing criteria:** Never treat a `PING` healthcheck snapshot as proof Redis had no issues at the moment of failure.

### Exercise L — Fixing a `set -e` Script

This snippet loses evidence when tests fail:

~~~bash
#!/usr/bin/env bash
set -e
docker compose up -d --build
docker compose --profile tests run --rm -T tester
docker compose logs > artifacts/services.log
docker compose down
~~~

Fix it so failures in config, build, up, or run still capture available evidence, collect a log snapshot, and preserve the first failure code.

## 20. Review Questions

1. Why is `docker compose up -d` returning 0 insufficient to conclude integration tests PASSED?
2. Which event types distinguish `docker compose logs api` from `startup.log`?
3. Why must `ps -a` and `inspect` run before `down`?
4. When `tester` uses `run --rm`, what two mechanisms preserve JUnit and stdout/stderr?
5. Why does `docker compose logs` succeeding tell you nothing about test assertion exit codes?
6. Which failure types do JUnit `failure` and `error` represent?
7. Why does a missing `junit.xml` not mean there were zero errors?
8. How do `running` and `healthy` differ from business test results?
9. Why is `logs -f` unsuitable inside a single-run collection trap?
10. How do `--timestamps` and `--no-color` help when archiving logs?
11. Why must `original_rc` be preserved across cleanup?
12. Is `exit=137` enough to conclude an OOM kill occurred?
13. Why should full `docker inspect` output not be uploaded as a default artifact?
14. What happens if `artifacts/` is not properly bind-mounted into `tester`?
15. Why are unique run IDs/workspaces needed to avoid stale JUnit files?
16. How does `if: always()` help artifact uploads, and when can it still fail to run?
17. Why do unique project names alone not resolve host port or external volume conflicts?
18. Which metadata is needed to reproduce a failure on a runner with different Docker/Compose versions?
19. Which kinds of secrets can leak in logs, test tracebacks, and health outputs?
20. When should you inspect `config-check.log` first versus JUnit first?
21. Distinguish symptom, hypothesis, and root cause with a concrete example.
22. Why shouldn't you run `down -v` or `prune` solely to "clean up after an error"?
23. What information belongs in a concise yet complete failure handoff?

**Takeaway:** **Failed CI runs must leave behind evidence, not just a line saying "failed."** Capture config/build/start output, test exit codes, JUnit/JSON, one-off container stdout/stderr, and service states/logs **before tearing down the stack**. Use `trap EXIT` to preserve the original exit code instead of returning `logs` or `down`'s status. Record reproducible metadata, scrub sensitive data, and upload artifacts under strict access and retention controls.
