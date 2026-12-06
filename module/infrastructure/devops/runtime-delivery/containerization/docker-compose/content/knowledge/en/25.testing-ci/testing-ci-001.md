# Testing and CI

## Creating an Integration Test Environment with Compose

A unit test can pass when mocking the database or cache, while the real application still fails because it **cannot connect to a service**, **starts in the wrong order**, **is missing environment variables**, **has an incorrect schema**, or **has leftover data from a previous run**. When moving an application to CI, we need a way to spin up a test environment that closely resembles how containers communicate in practice, while remaining **independent, reproducible, and equipped with a clear pass/fail signal**.

Docker Compose is well suited for declaring a **multi-service test stack** in one or more YAML files: the API, database/cache, required dependencies, and a **test runner container**. The runner calls the API through its **service name on the Compose network**, performs real actions rather than mere mocks, and exits with **exit code 0 on pass** or a **non-zero exit code on failure**.

This lesson belongs to the **Testing and CI** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module focuses on using Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, healthchecks, dependencies, secrets, and persistent data; practicing reproducible development or integration test stacks and troubleshooting. The topic of this lesson is **designing an integration test environment with Compose**, from local runs to integrating into a CI pipeline.

> **Key takeaway:** A reliable test stack needs at least four things: **the right services**, **waiting for real readiness**, **isolated test data**, and **propagating the test runner's exit code back to CI**. A container merely running or a healthcheck reporting healthy is **not enough** to declare that integration tests have passed.

### 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish unit tests, integration tests, and end-to-end tests by their scope of real dependencies.
2. Design a Compose model containing an **application service**, **Redis**, and a **one-shot test runner**.
3. Separate common configuration in **compose.yaml** from **compose.test.yaml** explicitly selected in CI.
4. Write healthchecks for Redis/API and wire **depends_on: condition: service_healthy** to reduce startup race conditions.
5. Call the API via **http://api:8000/** from the test container without relying on published host ports.
6. Execute an integration test that performs **real writes/reads through Redis**, rather than only checking that the HTTP server is alive.
7. Propagate the **runner's exit code** to the terminal/pipeline with **--exit-code-from tests**.
8. Use **-p/--project-name** to isolate containers, networks, and named volumes per test run.
9. Run two workflows: **step-by-step local debugging** and **one-shot CI with cleanup even when tests fail**.
10. Investigate healthcheck failures, service connection issues, unready dependencies, dirty test data, race conditions, and logs/secrets.
11. Understand why **down --volumes** should only be applied after verifying the exact isolated test project.
12. Identify the limitations of the test stack: unpinned image tags without digests, simulated workloads, and incomplete migration and security testing.

### 2. What Does an Integration Test Actually Test?

The three testing levels have different goals:

| Testing level | Real components | Primary question |
|---|---|---|
| **Unit test** | A single function/class; dependencies are typically mocked or faked | Is the local logic correct? |
| **Integration test** | At least two real components communicating, such as an API and Redis/PostgreSQL | Do protocol, configuration, network, and data state work together properly? |
| **End-to-end test** | Business flow traversing multiple layers close to a real user system | Can the user complete the required workflow? |

In this lesson:

- A Python API receives HTTP requests and sends **PING**, **GET**, and **INCR** commands to a real Redis instance.
- A **tests** container calls the API over the **internal Docker network**, without calling Python functions directly.
- The tests verify that **/health returns 200**, the **initial counter equals 0**, **POST increment actually increments the value in Redis**, and a **subsequent GET reads back the new value**.
- The test runner **exits** and returns an exit code that the pipeline can rely on.

This is an integration test because it exercises **HTTP → application → TCP/Redis → data → HTTP**. It is not a full end-to-end test with a browser, user interface, and authentication. A real system also needs tests for database schemas, migrations, queues, secrets, and appropriate business flows.

### 3. Test Stack Diagram and Success Conditions

~~~mermaid
flowchart LR
    CI["Local CLI / CI job"] --> Compose["Docker Compose<br/>select files + project name"]
    Compose --> Redis["cache: Redis<br/>PING healthcheck<br/>dedicated named volume"]
    Redis -->|"service_healthy"| API["api: Python HTTP<br/>GET /health<br/>GET /counter<br/>POST /counter/increment"]
    API -->|"service_healthy"| Tests["tests: Python unittest<br/>one-shot"]
    Tests -->|"HTTP via api:8000"| API
    API -->|"RESP via cache:6379"| Redis
    Tests --> Exit{"test runner exit code"}
    Exit -->|"0"| Pass["CI PASS"]
    Exit -->|"non-zero"| Fail["CI FAIL + logs"]
    Pass --> Cleanup["Cleanup exact test project"]
    Fail --> Cleanup
~~~

**Not every arrow is a data path:** **depends_on** controls startup ordering; the tests send HTTP over the network; the API sends Redis commands over TCP; CI reads the exit code. If the database/cache fails after the API is already healthy, **depends_on does not automatically recover the entire graph** — the application and tests still have to handle runtime errors.

### 4. Requirements for a Reproducible Integration Test Environment

| Requirement | How it is implemented in the lab | If omitted |
|---|---|---|
| **Clear service definitions** | Redis, API, and tests declared in Compose | CI must install parts manually or configuration drifts |
| **Consistent runtime** | Both API and tests run in Python Linux images | Host/CI has different Python or library versions |
| **Internal network** | Tests use service name **api**; API uses **cache** | Hardcoded IPs/host ports, parallel job collisions |
| **Readiness** | Redis PING, API /health; **service_healthy** | Tests start while dependency is running but not ready |
| **Clean data** | Each run uses a fresh project name/volume | Results depend on data from previous tests |
| **Reliable exit code** | One-shot tests and **--exit-code-from tests** | Pipeline stays green even when tests fail |
| **Diagnostic evidence** | **ps -a**, **logs**, health information | Hard to tell if the failure is in the app, cache, or runner |
| **Safe cleanup** | Cleanup scoped to dedicated project via trap in CI | Leftover containers/volumes or accidental deletion of other data |
| **Secrets & logs** | No credentials in code/logs; lab uses no real secrets | Sensitive info leaked in CI logs/artifacts |
| **Controlled versions** | Select image versions, keep source and tests in Git | "Worked today" but image drifts tomorrow |

**Docker Compose is an environment provisioning tool**, not an assertion framework. Verifying real behavior must be performed by a test runner, such as Python **unittest**, pytest, Jest, or the project's testing tool.

### 5. Distinguishing Started, Healthy, and Tests Passed

These three signals must not be equated:

| Signal | Meaning | What it does not prove |
|---|---|---|
| **Container running** | The container's PID 1 is alive | That the service is accepting connections or business logic is correct |
| **Healthcheck healthy** | The probe command you wrote returned success | That behaviors outside the probe's scope are correct |
| **Test runner exit 0** | The assertion suite ran and passed per test logic | That the entire system has no other bugs |
| **Test runner non-zero exit** | A test failed, code errored, or test process errored | The exact root cause without inspecting logs |

An API healthcheck that only calls **/health** can be healthy while **POST /counter/increment** handles data incorrectly. Therefore, **tests** must verify a real effect on Redis, not just hit the health endpoint.

Furthermore, **unhealthy does not automatically restart a container by default**. A healthcheck is a readiness/health signal recorded by Docker; Docker's restart policy primarily watches the main process lifecycle. CI should fail clearly when readiness is not reached rather than restarting blindly to mask failures.

### 6. Choosing the Compose File Layout

The lab uses this structure:

~~~text
compose-integration-lab/
├── compose.yaml
├── compose.test.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── tests/
    ├── Dockerfile
    └── test_integration.py
~~~

Role of each file:

- **compose.yaml**: two long-running services **cache** and **api**, default network, Redis named volume, healthchecks, and dependencies. No ports published to the host.
- **compose.test.yaml**: adds the **tests** service dedicated exclusively to integration testing. Contains no database source changes or debug configuration.
- **api/Dockerfile**: packages the self-contained API using the Python standard library.
- **tests/Dockerfile**: packages the test code into its own image so CI runs the exact test file checked out.
- **tests/test_integration.py**: real assertions and standard Python unittest exit codes.

**Why name it compose.test.yaml instead of compose.override.yaml?** The **compose.test.yaml** file is a team-chosen name and **is not automatically merged merely because it exists**. CI must specify it explicitly:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml ...
~~~

This prevents default dev/override files from accidentally joining the test stack. For any **config/up/run/down** command, use the **same list of files in the same order** and the **same project name**.

### 7. Preparing the Environment

Requirements:

- A running Docker Engine and a modern Docker Compose v2 plugin.
- A terminal, an editor, sufficient disk space, and Internet access to pull images on the first run.
- A new lab directory that **contains no production data**.
- Permission to run Docker and create networks/volumes in an isolated project.

Verify:

~~~bash
docker version
docker compose version
docker info
~~~

The examples use **Linux containers** and images:

~~~text
python:3.12-slim
redis:7-alpine
~~~

These tags are convenient for the lesson but can receive patch changes over time. For production pipelines requiring high reproducibility, **pin digests**, control the registry, and use a tested image update process. Do not treat major/minor version tags as immutable artifacts.

Create the exact directory structure from Section 6. Run the Compose commands below **from the compose-integration-lab directory**, unless an example explicitly notes GitHub Actions.

### 8. Writing the API: Real HTTP and Redis Without External Libraries

We use the Python standard library to minimize installation dependencies while still speaking to Redis over TCP using the RESP protocol. The API has three endpoints:

| Endpoint | Behavior | Result when Redis is healthy |
|---|---|---|
| **GET /health** | Sends **PING** to Redis without writing data | HTTP 200 and ok status |
| **GET /counter** | Sends **GET** to read a key in Redis; a missing key is treated as 0 | HTTP 200, JSON containing **value** |
| **POST /counter/increment** | Sends **INCR**; Redis atomically updates the value | HTTP 200, JSON containing the new **value** |

Create **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


REDIS_HOST = os.environ.get("REDIS_HOST", "cache")
REDIS_PORT = int(os.environ.get("REDIS_PORT", "6379"))
COUNTER_KEY = os.environ.get("COUNTER_KEY", "integration:counter")


def redis_command(*parts):
    # RESP array of bulk strings, only for the lab commands.
    encoded = [str(part).encode("utf-8") for part in parts]
    request = f"*{len(encoded)}\r\n".encode("ascii")
    for item in encoded:
        request += f"${len(item)}\r\n".encode("ascii") + item + b"\r\n"

    with socket.create_connection((REDIS_HOST, REDIS_PORT), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(request)

        with conn.makefile("rb") as stream:
            prefix = stream.read(1)
            line = stream.readline().rstrip(b"\r\n")

            if prefix == b"+":
                return line.decode("utf-8")

            if prefix == b":":
                return int(line)

            if prefix == b"$":
                length = int(line)
                if length == -1:
                    return None
                value = stream.read(length)
                if stream.read(2) != b"\r\n":
                    raise RuntimeError("Invalid Redis response framing")
                return value.decode("utf-8")

            if prefix == b"-":
                raise RuntimeError("Redis returned an error")

            raise RuntimeError("Unexpected Redis response")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path not in ("/health", "/counter"):
            self.send_json(404, {"error": "not_found"})
            return

        try:
            if self.path == "/health":
                healthy = redis_command("PING") == "PONG"
                self.send_json(
                    200 if healthy else 503,
                    {"status": "ok" if healthy else "not_ready"},
                )
                return

            raw_value = redis_command("GET", COUNTER_KEY)
            value = 0 if raw_value is None else int(raw_value)
            self.send_json(200, {"value": value})

        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"error": "redis_unavailable"})

    def do_POST(self):
        if self.path != "/counter/increment":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            value = redis_command("INCR", COUNTER_KEY)
            self.send_json(200, {"value": value})
        except (OSError, ValueError, RuntimeError):
            self.send_json(503, {"error": "redis_unavailable"})


if __name__ == "__main__":
    print("API listening on 0.0.0.0:8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Explanation of key details:**

1. **REDIS_HOST=cache** is the Compose service name, resolved by Docker DNS inside the project network. Do not hardcode container IPs.
2. **redis_command** builds RESP commands and parses the return types needed for **PING/GET/INCR**. This is a minimal client for the lab, **not a production Redis client**: real applications should use a library that supports pooling, reconnects, TLS/authentication, and full protocol handling.
3. **/health** measures whether Redis actually responds to PING. It writes no data, making it suitable as a lightweight probe.
4. **/counter/increment** mutates Redis state; the test will verify the new state via a separate request.
5. If Redis is unavailable, the API returns **503** instead of reporting false success.
6. The API listens on **0.0.0.0:8000** inside the container so the tests service on the network can reach it; **no host port needs to be published**.
7. **COUNTER_KEY** is the test stack's key. An isolated Redis project per run ensures the initial key is not polluted by another run.

Note: This API has no authentication and is used solely inside the test network. **Do not expose demonstration write endpoints or unauthenticated Redis to the Internet**. Production requires proper auth, authorization, input validation, telemetry, and shutdown handling.

Create **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

**EXPOSE 8000** is only image metadata and **does not publish a host port**. The **ports:** field in Compose performs host mapping when needed, which this lab intentionally omits.

### 9. Declaring compose.yaml: API and Redis

Create **compose.yaml**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 2s
      timeout: 2s
      retries: 15
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      REDIS_HOST: cache
      REDIS_PORT: "6379"
      COUNTER_KEY: "integration:counter"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 2s
      timeout: 3s
      retries: 15
      start_period: 5s

volumes:
  cache_data:
~~~

**Why is there no top-level name or container_name?** We will pass **-p/--project-name** from the CLI to namespace resources separately per test run. Hardcoding **container_name** easily causes collisions in parallel runs and limits scaling. Do not set a fixed **volumes.cache_data.name** or **external: true** in the lab, as multiple projects could accidentally share data.

**Why does cache have a named volume?** This models stateful behavior similar to many real applications. We must manage the volume lifecycle in integration tests rather than assuming state disappears when the test process exits. By default, **down** preserves named volumes; only in a **verified isolated test project** should cleanup use **--volumes** to reset completely.

**Why do healthchecks run inside the container?** Redis **redis-cli ping** runs inside the cache service. The API healthcheck uses **127.0.0.1:8000** inside the API container, whereas the runner calls **api:8000** over the network. These are two addresses for two different contexts.

**Do not publish Redis 6379 or API 8000 to the host** in the default test stack. Services can still communicate on the default Compose network.

### 10. Writing the One-Shot Test Runner

Create **tests/test_integration.py**:

~~~python
import json
import os
import unittest
import urllib.request


API_BASE_URL = os.environ.get(
    "API_BASE_URL", "http://api:8000"
).rstrip("/")


def request_json(path, method="GET"):
    data = b"" if method == "POST" else None
    request = urllib.request.Request(
        API_BASE_URL + path,
        data=data,
        method=method,
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        payload = json.load(response)
        return response.status, payload


class ApiRedisIntegrationTests(unittest.TestCase):
    def test_health_uses_real_redis(self):
        status, body = request_json("/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")

    def test_counter_changes_real_redis_state(self):
        status, before = request_json("/counter")
        self.assertEqual(status, 200)

        # Critical requirement: data must come from a clean test project.
        self.assertEqual(before["value"], 0)

        status, incremented = request_json(
            "/counter/increment", method="POST"
        )
        self.assertEqual(status, 200)
        self.assertEqual(incremented["value"], 1)

        status, after = request_json("/counter")
        self.assertEqual(status, 200)
        self.assertEqual(after["value"], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
~~~

This suite uses Python's built-in **unittest**, so no pytest or external dependencies need to be installed. **unittest.main** returns exit code **0** when tests pass and **non-zero** on assertion failures or unhandled exceptions, providing a reliable signal for Compose/CI.

The two checks measure **two different things**:

- **test_health_uses_real_redis**: the real HTTP health endpoint connects to the real Redis instance.
- **test_counter_changes_real_redis_state**: observes the initial value 0, writes via **INCR**, then reads back 1 in a separate request; verifying the full path HTTP → API → Redis.

**Why assert the initial value equals 0?** We also want the test to detect an **unclean environment**. If a named volume is reused after a passing run, the counter may already be 1 and the check will fail — proving the test is reusing stale data. In CI, each run must have an independent project/volume or an explicit fixture reset. In real projects, use test fixtures, transaction isolation, tenant/key namespaces, or separate databases to avoid unintended ordering/repeat dependencies.

The test suite does not reset Redis through an API endpoint, because a public reset endpoint can create a dangerous attack surface. Data cleanup belongs to the **test environment lifecycle**, not to production application features.

Create **tests/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /tests
COPY test_integration.py .

CMD ["python", "-u", "test_integration.py"]
~~~

**The test code is packaged into an image** via Dockerfile. CI builds the test image from the exact commit checkout being tested; there is no need to bind mount a workstation test path. This also lets tests run on the Compose network without requiring Python on the host.

### 11. compose.test.yaml: Adding the Test Runner

Create **compose.test.yaml**:

~~~yaml
services:
  tests:
    build:
      context: ./tests
      dockerfile: Dockerfile
    environment:
      API_BASE_URL: http://api:8000
    depends_on:
      api:
        condition: service_healthy
    restart: "no"
~~~

There is no need to copy the **cache/api** definitions from the main file. When combined:

~~~bash
docker compose -f compose.yaml -f compose.test.yaml config
~~~

Compose produces a model containing **cache**, **api**, and **tests**. **tests** only appears when **compose.test.yaml** is in the selected list; it is not loaded automatically by a naming convention.

**depends_on condition: service_healthy** ensures tests is not created before the API reaches healthy status during Compose's dependency startup flow. The API in turn waits for Redis to be healthy, forming the chain:

~~~text
cache healthy
    ↓
api created → api healthy
    ↓
tests created → assertions → process exit 0/non-zero
~~~

**restart: "no"** matters for a one-shot runner: once tests finish, we want to preserve the exit code and not restart the test suite indefinitely. Redis and the API are long-running services during the test run, while **tests** is expected to **exit**.

**The healthy condition does not replace test assertions.** Redis can be healthy while the INCR logic is broken; tests must still verify the data. Also, if the API loses connectivity after passing the healthcheck, test requests can fail. That must turn the pipeline red, not be masked by always returning exit 0.

### 12. Preflight: Inspecting the Model and Service Selection Before Running

From the lab directory:

~~~bash
docker compose -f compose.yaml config --quiet
docker compose -f compose.yaml config --services

docker compose -f compose.yaml -f compose.test.yaml config --quiet
docker compose -f compose.yaml -f compose.test.yaml config --services
~~~

Expected:

| File list | Services in the effective model |
|---|---|
| **-f compose.yaml** | **cache**, **api** |
| **-f compose.yaml -f compose.test.yaml** | **cache**, **api**, **tests** |

**config --quiet** validates the Compose model; it does not run healthchecks and does not prove the test code is correct. **config --services** lists service names in the effective configuration; it does not assert that containers have been created.

When using multiple files, **the order of -f matters**: base first, test extensions afterward. In a repo that also has **compose.override.yaml** for development, explicitly passing **-f compose.yaml -f compose.test.yaml** prevents unintended loading of the default override.

### 13. Isolation by Project Name

Compose uses the project name to namespace managed resources, typically including networks and named volumes. In the lab, we avoid hardcoding a project name in YAML so creating new runs is easy:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml config --quiet
~~~

Project **it-lab-01** uses separate networks/volumes from **it-lab-02**, provided there are no external or fixed-name resources.

Example of two independent runs:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml config --services
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml config --services
~~~

The two commands above do not create resources yet, but show how to specify the project across all test commands.

**What -p does not automatically isolate:** published host ports, bind mounts to the same host directory, external volumes/networks, resources with a fixed **name**, or external systems like a shared database. The lab intentionally **publishes no ports** and uses internal volumes without fixed names so parallel runs do not collide on host ports.

**Do not create test data in a production database** or share a real Redis volume. A test that writes data needs scoped permissions inside an isolated environment.

### 14. Local Workflow A: Start Dependencies First, Run Tests Afterward

This workflow is useful when you want to inspect per-service logs and keep containers running for debugging.

**Step 1 — Build both images.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml build api tests
~~~

Redis uses a public image and is pulled as needed. The test image packages **test_integration.py** at build time.

**Step 2 — Start cache and API, and wait until healthy.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml up -d --wait cache api
~~~

In modern Docker Compose v2 plugins, **--wait** waits for the targeted long-running services to reach the appropriate running/healthy state and returns an error if the wait fails or times out. Here we **specify cache api**, without running **tests** as a daemon.

If your environment/version does not support **--wait**, you can run **up -d cache api** and observe health via **docker compose ps** or a bounded readiness loop. Do not substitute a fixed **sleep 30** as your sole reliability mechanism.

**Step 3 — Inspect.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml ps -a
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml logs --tail=60 cache api
~~~

Expect **cache** and **api** to be running and healthy; **tests** has not been created in this workflow.

**Step 4 — Run the test runner once.**

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml run --rm --no-deps tests
~~~

Explanation:

- **run** creates a one-off container from the **tests** service and executes the Python unittest command.
- **--rm** removes the one-off test container upon completion, without removing API/Redis.
- **--no-deps** is intentional because cache and API **were already started and verified healthy in Step 2**. If you skip that step, do not blindly pass --no-deps.
- The **run** command returns the test process's exit code; a test failure must be treated as a failure in scripts/CI.

Expected output on the first run of a clean project:

~~~text
test_counter_changes_real_redis_state (...) ... ok
test_health_uses_real_redis (...) ... ok

----------------------------------------------------------------------
Ran 2 tests in ...

OK
~~~

Test order is determined by unittest; **...** stands for timings/details that vary by runtime. If a test fails, the output shows **FAIL/ERROR** and the process returns a non-zero exit code.

**Important note:** The test intentionally asserts the initial counter is 0. **If you rerun the same test on the same project/volume**, the second run can fail because Redis already stored counter = 1. That is not a Compose network bug; you need a clean project/fixture per test run, or test data isolation designed for your project's needs.

### 15. Local Workflow B: Single Command Returning the Exact Tests Exit Code

This workflow is better suited for CI: Compose starts dependencies, runs tests, stops services when the test process exits, and returns the **exit code of tests**.

Use **a new project** compared to local workflow A, such as **it-lab-02**:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
~~~

Do not add **-d** to this command; we want a **foreground** command that follows execution until the test runner exits and returns the result to the terminal.

Flag breakdown:

| Flag | Role |
|---|---|
| **-p it-lab-02** | Creates a separate project, avoiding reuse of it-lab-01's volume |
| **-f compose.yaml -f compose.test.yaml** | Selects the exact base and test models |
| **up --build** | Builds configured images and creates/runs the stack |
| **--abort-on-container-exit** | Stops remaining containers when any container exits |
| **--exit-code-from tests** | Returns the exit code of the **tests** container as the Compose command's exit status; this option also implies aborting on container exit |

**Expected:** Compose waits for Redis to become healthy, starts the API, waits for the API to become healthy, and runs tests. When tests print **OK** and exit 0, the Compose command returns 0; if an assertion fails, the result must be non-zero. Afterward, long-running services are stopped due to **abort-on-container-exit**.

**Do not confuse stopped containers with failed tests.** In this workflow, Redis/API stopping after tests finish is intentional; check the **exit code of tests** to determine PASS/FAIL.

You can inspect the aftermath:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml ps -a
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml logs --tail=100 tests api cache
~~~

Containers typically remain in stopped/exited state until cleanup. **down** removes containers/networks; **down --volumes** additionally removes project-managed named volumes, appropriate only when you are sure it is an isolated test project with no data to keep.

### 16. Accessing Services: Internal Network, No Host Ports Needed

A common mistake is assuming every port must be published for integration tests to reach services.

In the lab:

~~~yaml
services:
  api:
    # No ports

  tests:
    environment:
      API_BASE_URL: http://api:8000
~~~

From the **tests container**, the hostname **api** resolves via the Compose network and port **8000** is the service port inside the container. The API connects to Redis via **cache:6379**. **No published port is required** for two services on the same network to communicate.

Key paths to distinguish:

| Caller → Target | Appropriate URL/address | Why |
|---|---|---|
| **tests → api** | **http://api:8000/** | Docker DNS resolves the service name |
| **api → cache** | **cache:6379** | Redis is on the Compose network |
| **api healthcheck → api itself** | **http://127.0.0.1:8000/health** | Probe runs inside the API container |
| **host → api** | **No default mapping** | The lab publishes no ports to the host |
| **host → cache** | **No default mapping** | Unnecessary for tests, reduces attack surface |

If you want to view the API from a host browser during an **intentional** debug session, you can create an extra **compose.debug.yaml** file with:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8086:8000"
~~~

Then specify it explicitly:

~~~bash
docker compose -p it-debug-01 -f compose.yaml -f compose.debug.yaml up -d --build
~~~

On the host machine, the URL is then **http://127.0.0.1:8086/health**. Do not include that debug override in CI commands unless needed. Published host ports can cause collisions when multiple jobs run in parallel; binding to loopback reduces exposure but **does not replace authentication**.

### 17. Ensuring Tests Return Accurate Exit Codes

In CI, pass/fail must rely on the **test runner's exit code** rather than merely scanning logs.

Example of an intentionally failing test:

~~~python
self.assertEqual(after["value"], 999)
~~~

If you change the final assertion in **tests/test_integration.py** to 999 and rerun with a **new project**, unittest must report FAIL and return a non-zero exit code. Restore the correct assertion after observing; do not leave an intentionally broken test in the repository.

With one-shot Compose:

~~~bash
docker compose -p it-fail-demo -f compose.yaml -f compose.test.yaml up --build --abort-on-container-exit --exit-code-from tests
~~~

The command must fail if **tests** fails. **Do not swallow exit codes** by appending **|| true** to the test command or running tests inside a shell script that always finishes with **exit 0**.

Especially in shells with pipelines:

~~~bash
# Example prone to error if the shell/pipeline does not propagate errors properly:
docker compose ... up ... | tee test.log
~~~

In some shells, the pipeline's default exit status reflects **tee** rather than the Compose command. If you need to save logs to a file in Bash, enable **set -o pipefail**, or capture **PIPESTATUS**/exit code properly. The GitHub Actions lab below **does not use a tee pipeline** to avoid shell-specific pitfalls.

**--exit-code-from tests** depends on the **service name** literally being **tests**. If misspelled or if the selected file set omits tests, Compose cannot return the right result. Always check **docker compose ... config --services** before running CI.

### 18. GitHub Actions Example: Build, Integration Test, Logs, and Cleanup

This is an example workflow to place in **.github/workflows/compose-integration.yml** in your repository **when implementing outside this lesson**. The lesson does not require creating an actual workflow file; the snippet below is illustrative content you can adapt for your project.

~~~yaml
name: Compose integration tests

on:
  push:
  pull_request:

jobs:
  integration:
    runs-on: ubuntu-latest
    timeout-minutes: 20

    steps:
      - name: Checkout source
        uses: actions/checkout@v4

      - name: Check Compose availability
        run: docker compose version

      - name: Run isolated integration tests
        shell: bash
        run: |
          set -Eeuo pipefail

          # Dedicated project name for this run/attempt.
          project="it-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"
          compose=(
            docker compose
            -p "$project"
            -f compose.yaml
            -f compose.test.yaml
          )

          cleanup() {
            # Safe ONLY because the project is dedicated exclusively to CI tests.
            "${compose[@]}" down --volumes --remove-orphans || true
          }
          trap cleanup EXIT

          "${compose[@]}" config --quiet
          "${compose[@]}" config --services

          set +e
          "${compose[@]}" up \
            --build \
            --abort-on-container-exit \
            --exit-code-from tests
          result=$?
          set -e

          "${compose[@]}" ps -a || true
          "${compose[@]}" logs --no-color --tail=150 || true

          # Preserve the test runner's real result.
          exit "$result"
~~~

**Key points of the workflow:**

1. **Checkout** provides the Compose files, API source, test source, and Dockerfiles from the exact commit being tested.
2. **Docker Compose version** helps distinguish a missing plugin from an application failure.
3. **A dedicated project name** prevents reusing named volumes from previous runs on the same host. If multiple jobs or matrix entries share a Docker Engine, append a unique suffix per job/matrix entry.
4. The Bash array **compose=(...)** keeps the same project name and file set across **config**, **up**, **ps**, **logs**, and **down**.
5. **set +e** temporarily allows collecting results/logs after **up** fails; **result=$?** preserves the exact exit code.
6. **ps -a** and **logs** run for diagnostics; **|| true is only used in diagnostics/cleanup**, never to mask test results.
7. **trap cleanup EXIT** runs when the shell leaves the CI step, even when tests return a normal error. It invokes **down --volumes --remove-orphans** for the **dedicated test project**.
8. **exit "$result"** returns the real exit code of **tests** (via Compose) to CI, turning the job red when tests fail.

**Note on runners:** GitHub-hosted **ubuntu-latest** typically has Docker/Compose preinstalled, though runner images change over time. The **docker compose version** step detects missing tooling; with self-hosted runners, the organization must manage Docker Engine, Compose, permissions, and task isolation. Do not assume every CI platform provides a Docker daemon or permission to create containers.

**Note on logs:** The lab has no real credentials. In production systems, logs or **docker compose config** may contain secret paths, interpolated variables, or sensitive output. Do not publish full logs/artifacts publicly without reviewing storage and access policies.

### 19. Why Must Cleanup Be Planned From the Start?

Integration tests typically create:

- **Redis** and **API** containers.
- An exited **tests** container.
- The Compose project's default network.
- Named volume **cache_data** holding the incremented counter.
- Built images kept in Docker's local cache.
- Logs and other temporary data depending on the environment.

If you only run:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml down
~~~

Compose removes the project's containers and networks, but **preserves the named volume cache_data by default**. When rerunning with the same project name, Redis may still hold counter=1; the test expecting an initial value of 0 will fail.

**Two clear, intentional solutions:**

**A — Create a new project name each run:** e.g. **it-lab-03**, **it-lab-04**, each with its own network/volume, then clean up intentionally. Avoid letting old volumes accumulate indefinitely.

**B — Reset the exact test project confirmed to hold no data worth keeping:**

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml down --volumes --remove-orphans
~~~

**Use this command only if it-lab-02 is a test project you created and it shares no volumes with any other system.** The **--volumes** flag can delete the project's declared named volumes and associated anonymous volumes; it is not a default cleanup method for databases with real data.

Before cleanup, identify the project and volumes:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml ps -a
docker volume ls
~~~

**Do not copy a down -v command from CI to production.** In production, deleting PostgreSQL/Redis volumes can destroy data; use backups, retention, and dedicated procedures instead.

### 20. Isolation Is More Than Just Project Names

Reproducible CI tests require controlling multiple sources of cross-contamination:

| Source of cross-contamination | Situation | Solution |
|---|---|---|
| **Reused named volume** | Counter from previous run still exists | Dedicated project/intentional test volume cleanup |
| **Fixed host port** | Two jobs both publish 8080 | Avoid publishing when runner uses internal network; otherwise use isolated ports |
| **Fixed container_name** | Two projects both want container named api | Avoid hardcoding container_name |
| **Shared external network/volume** | Test accidentally touches production infrastructure | Do not use external without explicit intent and permissions |
| **Shared bind mount** | One job writes files read by another | Avoid shared mutable workspaces or use per-job directories |
| **Unreset test data** | Unit/integration tests depend on execution order | Fixtures/idempotent setup/unique databases or keys |
| **Mutable image tags** | Today's CI pulls a different dependency than yesterday's | Pin digests/versions, manage build cache |
| **Shared secrets** | Multiple tests have overly broad permissions | Use narrow-scoped test credentials, rotation, and log masking |
| **Shared runner/daemon** | Another job deletes the wrong project's volumes | Unique project names, scoped cleanup, separate permissions when needed |
| **Unstable external APIs** | Tests fail due to rate limits or external systems | Use controlled sandboxes/fakes where appropriate, separate contract tests |

**A different project name does not isolate fixed-name resources.** If Compose declares **container_name: api**, a volume with **name: production_db**, or an **external** network, services can still collide across projects. The lab intentionally avoids those settings.

### 21. Test Data: Clean State or Fixture Reset?

Two strategies are commonly used.

**Clean environment per run:** Each job gets a fresh project/volume namespace, creates initial seed data, and runs tests. Pros: easy to reason about, reduces history dependence; cons: startup time and disk usage if cleanup is poor. This lab uses that approach.

**Reset fixture per test:** A database scoped to a job is cleaned between individual tests, e.g. transaction rollback, table truncation, per-test schema/database, or key namespacing. This can be faster, but you must ensure tests leave no side effects outside the transaction (queues, files, Redis keys, webhooks).

For the lab's Redis, the assertion:

~~~python
self.assertEqual(before["value"], 0)
~~~

is designed to **detect a dirty volume**. When running the suite multiple times against the same project, you must reset the test cache properly or create a new project. **Do not loosen the assertion to "any value is fine" just to hide shared test state** if your goal is to verify initial data.

In systems with PostgreSQL, database init scripts only run against an empty PGDATA. **docker compose restart db** does not reset schemas; test fixtures and migrations must be managed deliberately. All database wipe commands must stay strictly confined to test environments and never share production credentials.

### 22. How Do You Know a Healthcheck Is Strong Enough?

A healthcheck should measure readiness **sufficient to begin testing**, without trying to replace all integration tests.

Examples of levels of evidence:

| Probe | What it proves | What it does not prove |
|---|---|---|
| PID 1 running | The process exists | Port/Redis/API is usable |
| TCP 8000 open | The server is listening | Business endpoints work |
| **GET /health** API returns 200 | API and Redis PING succeed per lab code | GET/POST counter works properly |
| **GET /counter** returns 200 | API can read Redis keys | INCR updates properly |
| **POST /counter/increment** then GET returns 1 | The lab's end-to-end data write/read path passes | All other business flows work |

**Do not use a healthcheck command that mutates data unboundedly**. If a healthcheck runs every 2 seconds and increments the counter itself, it makes tests non-deterministic. The lab keeps **/health as PING-only** and reserves **INCR** for the one-shot test runner.

**Distinguishing service_healthy from retries:** The gate reduces premature startup errors, but after the API becomes healthy, Redis can still stop or the network can fail. For production apps and large integration suites, implement timeouts, bounded retries for transient errors, and avoid unconditionally retrying non-idempotent POST operations.

### 23. Common Errors and How to Investigate

| Symptom | Possible cause | How to verify |
|---|---|---|
| **tests** is never created | API or Redis failed to become healthy | Check **ps -a**, **logs api/cache**, and healthchecks |
| Compose reports dependency unhealthy | Wrong probe command, Redis not ready, or API /health returning 503 | Run the probe inside the container, check **docker inspect Health.Log** |
| **Connection refused** from tests | API not listening yet, wrong hostname/port, or app bound to 127.0.0.1 | Verify API binds **0.0.0.0:8000**, DNS **api**, health |
| **Name or service not known: api** | Tests not on the same network or calling wrong service name | Inspect Compose model, networks, and service names |
| Host curl **localhost:8000** fails while tests pass | API does not publish a host port | Intended design; tests call **http://api:8000** |
| **Initial counter = 1** | Redis volume still has data from a previous run | Create a new test project or reset the isolated test volume |
| Tests fail but CI stays green | Exit code swallowed by shell, **|| true**, or missing **--exit-code-from tests** | Capture/return the real exit code of the test command |
| **tests exited (0)** while other containers stopped | **--abort-on-container-exit** stopped the stack after tests | Normal behavior; evaluate tests exit code |
| Test image misses code changes | tests image was not rebuilt | Use **--build** or rebuild tests |
| API has new code but tests are stale | Different build/test file set or image cache | Check context, Dockerfile, commit, and build output |
| Bind mount overrides test code/image | Dev override auto-loaded or wrong mount | Use **-f compose.yaml -f compose.test.yaml**, inspect config |
| Containers healthy but counter test fails | App logic or Redis data bug, not startup gate | Read assertions, responses, Redis keys, and API logs |
| Test service keeps restarting | Restart policy set on one-shot runner | Use **restart: "no"**, check process exit |
| Two CI jobs fight over port 8080 | Fixed host port in model | Avoid publishing host ports or design isolation |
| Two projects still share data | External volume or fixed name | Check volumes, project name, actual mounts |
| **docker compose down** leaves data behind | Named volumes are kept by default | Expected behavior; reset only in dedicated test project when needed |
| **down -v** deletes unintended data | Run against wrong project or production stack | Verify project/file set, backups, and cleanup scope |
| GitHub Actions reports missing docker compose | Runner lacks Compose plugin/daemon | Configure per runner administration or pick supported runner |
| Logs contain tokens/credentials | Test/app printed environment variables or secrets | Stop printing sensitive data, rotate secrets, control artifact/log access |

Follow this investigation order:

1. **Confirm the exact project name and file set** across all commands.
2. **docker compose ... config --quiet / config --services** to inspect the model.
3. **docker compose ... ps -a** to see which services were created, healthy, or exited.
4. **docker compose ... logs cache api tests** to inspect application errors and assertions.
5. Test the actual health probe and, when needed, **docker inspect .State.Health**.
6. Separate **startup errors**, **connection errors**, **data/fixture errors**, **assertion errors**, and **pipeline exit-code propagation errors**.
7. Fix only the root cause and rerun on a **clean test project**; do not delete production volumes.

### 24. Inspecting Status and Health Logs from Docker

Get the container ID by service name, e.g., for project **it-lab-01**:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml ps -q api
~~~

Replace **CONTAINER_ID** with the actual ID:

~~~bash
docker inspect --format '{{.State.Status}}' CONTAINER_ID
docker inspect --format '{{.State.Health.Status}}' CONTAINER_ID
docker inspect --format '{{json .State.Health.Log}}' CONTAINER_ID
~~~

To probe the API from inside its own container:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
~~~

Expect **200** when Redis is healthy. To check Redis:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml exec cache redis-cli ping
~~~

Expect **PONG**.

If **run --rm** already removed the one-off test container, that container may no longer exist for inspection. Check the test runner output or rerun with a clean project and an appropriate logging strategy. With the **up --exit-code-from tests** workflow, the tests container typically remains visible in **ps -a** until down.

**Security note:** Health.Log and application logs can contain errors with paths, responses, or sensitive data. The lab uses no real tokens; in real projects, filter/redact logs according to policy before storing or sharing.

### 25. CI Scenarios More Complex Than the Lab

When deploying real services, you may need:

**Migrations before the API:** If a database like PostgreSQL needs a migration job, consider **depends_on: condition: service_completed_successfully** for a one-shot job that completes migrations before the API starts. **A healthy database does not mean the schema is on the latest version**. The migration job needs clear exit codes and logs; the test runner should not execute when schemas mismatch.

**Secrets:** A test stack may require database passwords. Avoid committing credentials, avoid printing them in YAML output/logs, and use an appropriate secret mechanism such as **secrets** with protected source files or a CI secret store. Do not treat local Compose file-backed secrets as an encrypted vault.

**Multiple databases and uploads:** If an API writes to PostgreSQL, Redis, and object storage, tests must verify consistency across components. A test checking only Redis PING is insufficient.

**Multi-job CI testing:** One job can run standalone unit tests, another builds images, another runs Compose integration tests, and another runs security or smoke tests. Define pipeline ordering/dependencies clearly and avoid uncontrolled shared mutable state.

**Timing and flakiness:** Use healthchecks, bounded timeouts, meaningful readiness, service DNS, and fixed datasets. Never use **sleep 30** as your sole check. If tests fail intermittently, classify race conditions, timeouts, and data issues before raising retries.

**Test reports:** With frameworks supporting JUnit XML or HTML reports, you can generate artifacts for CI display; ensure report files are copied out of the container before cleanup, manage permissions, and exclude secrets. The lab uses unittest console output to focus on core Compose mechanisms.

### 26. Practice Exercises

**Exercise 1 — Identifying the integration boundary.** In the lab, which parts are real: test runner, HTTP API, Redis, network? If you mock Redis inside app.py, does the test still prove real API → Redis communication?

**Exercise 2 — File selection.** Why does **docker compose -f compose.yaml config --services** omit **tests**, while **-f compose.yaml -f compose.test.yaml** includes it? Why not rely on an automatically loaded compose.override.yaml for the CI test runner?

**Exercise 3 — Readiness.** The Redis container is running but Redis PING has not passed yet; the API has **depends_on: cache: condition: service_healthy**. When does Compose create the API? Why is a fixed sleep weaker than a readiness probe?

**Exercise 4 — Networking.** The test runner in the same Compose project wants to call the API. Should it use **http://api:8000** or **http://localhost:8000**? Without **ports** declared, can the two services still talk?

**Exercise 5 — Writing assertions with side effects.** Add a test that sends **POST /counter/increment** then GET to confirm Redis changed. Why is checking only HTTP 200 on POST not enough?

**Exercise 6 — Reproducing dirty data.** Run local workflow A twice with the same **it-lab-01** without resetting the volume. Why might the second run fail expecting 0? Propose an isolated new-project or fixture-reset approach.

**Exercise 7 — CI exit code.** Remove **--exit-code-from tests** and see how the pipeline can receive the wrong status. Explain why **--abort-on-container-exit** alone does not specify which test determines the job outcome.

**Exercise 8 — Failure injection.** In a separate lab project, temporarily change an assertion to a wrong value and run **up --exit-code-from tests**. What exit code does the job return? Which logs distinguish an assertion failure from Redis unavailable? Restore the assertion afterward.

**Exercise 9 — Parallel isolation.** Two CI jobs on the same host use different project names but both publish host port 8080. Why do they still collide? How do you structure a no-ports test network to avoid this?

**Exercise 10 — Safe cleanup.** Distinguish **down** from **down --volumes**. When is --volumes acceptable in CI? Why shouldn't it be run against a production Compose project?

**Exercise 11 — Increasing reproducibility.** List factors outside Compose YAML that affect test results: image digests, source checkout, lockfiles, timezone, Docker/Compose versions, external APIs, and seed data.

**Exercise 12 — Migrations and CI.** If the API needs PostgreSQL migrations before tests, describe the chain **db healthy → migration completed successfully → api healthy → tests exit code**. Which Compose condition fits each edge, and why does the test runner still need assertions?

**Exercise 13 — Security.** For a test database with credentials and synthetic customer data, list what should not be printed into logs, artifacts, or the repository; describe network isolation and Docker Engine admin permissions.

**Exercise 14 — Healthcheck accuracy.** Suppose the API healthcheck calls an endpoint returning a fixed 200 while Redis is stopped. Why might tests still be created yet fail? Propose a more meaningful readiness probe that does not mutate data.

### 27. Completion Checklist

- [ ] I can distinguish unit tests and integration tests by real dependencies.
- [ ] I understand Compose provisions the environment; the test framework handles assertions and exit codes.
- [ ] I use **compose.yaml** for dependencies/application and **compose.test.yaml** for the test runner.
- [ ] I select multiple files with **-f** in an intentional order.
- [ ] I do not confuse **config --services** with actual container state.
- [ ] I can write meaningful healthchecks for Redis and the API.
- [ ] I use **condition: service_healthy** to reduce startup race conditions.
- [ ] I understand healthy does not replace integration assertions or runtime retries.
- [ ] I call the API using **api:8000** from tests without publishing host ports.
- [ ] I do not hardcode container IPs or misuse **localhost** in the wrong namespace.
- [ ] I can write GET/POST tests proving Redis actually changes state.
- [ ] I know a passing one-shot runner must exit **0**, and failures must exit non-zero.
- [ ] I know **--exit-code-from tests** ensures CI receives the right result.
- [ ] I do not mask test failures with **|| true** or pipelines lacking pipefail.
- [ ] I use **-p** with a dedicated project name per test run.
- [ ] I understand project names do not isolate host ports or fixed-name external volumes.
- [ ] I know how to control initial test data and why reusing a Redis volume causes flakiness.
- [ ] I know how to inspect **ps -a**, **logs**, and **docker inspect Health.Log**.
- [ ] I implement safe CI cleanup even when the test step fails.
- [ ] I only use **down --volumes** on verified isolated test projects.
- [ ] I do not print secrets or sensitive data in logs or reports.
- [ ] I understand the lab's limitations and how to extend it for database migrations, security, and reports when needed.

### 28. Ending the Lab and Protecting Non-Test Data

After local workflow A, if this is **definitely the lab project it-lab-01** with no data to preserve, you can clean up all test resources:

~~~bash
docker compose -p it-lab-01 -f compose.yaml -f compose.test.yaml down --volumes --remove-orphans
~~~

After local workflow B, do the same for project **it-lab-02**:

~~~bash
docker compose -p it-lab-02 -f compose.yaml -f compose.test.yaml down --volumes --remove-orphans
~~~

Both commands are **cleanup examples strictly for isolated integration test projects**. Before running on any other system, verify the project name, file set, volumes, and data. If you do not want to delete data, run **down** without **--volumes**. Do not run CI cleanup commands against real databases/volumes in production environments.

**Expected outcome:** You can stand up a Compose stack with **Redis, a Python API, and a Python test runner**, wait for dependency readiness, execute tests performing real Redis writes/reads, propagate the **tests exit code** to the shell/CI, and clean up the exact project's resources. You understand that reliable integration testing requires an **isolated environment, controlled data, verifiable test evidence, and a clear cleanup lifecycle**, not merely "all containers are running".
