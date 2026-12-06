# Running Tests with a Dedicated Service or One-Off Containers

## Lesson Objectives

After this lesson, you will be able to:

- Distinguish a **test service** in `compose.yaml` from a **one-off container** created by `docker compose run`; understand that they are complementary concepts, not mutually exclusive choices.
- Choose correctly among `docker compose run --rm -T tests`, `docker compose up --exit-code-from tests`, and `docker compose exec ...` depending on development, CI testing, or diagnostic goals.
- Recognize how Compose manages dependencies using `depends_on` and `condition: service_healthy`, while knowing that a healthcheck does not prove migrations or test data are ready.
- Design test commands that return a **non-zero exit code on failure**, preventing CI from reporting a false green simply because a container started successfully.
- Define the right image, `command`, `working_dir`, bind mounts, environment, network, and secrets for a one-off test runner.
- Understand the differences among `--rm`, `--no-deps`, `-T`, `--service-ports`, `--build`, profiles, and cleaning up containers, networks, and volumes after tests.
- Build a self-contained lab with Redis and Python `unittest`: run connection/data tests via a test service, repeat runs, and intentionally inject failures to observe exit codes.
- Package a CI workflow with a **dedicated project per job**, waiting for healthy dependencies, preserving test exit codes, collecting logs, and performing safe cleanup.
- Distinguish unit tests, integration tests, and end-to-end tests when using Docker Compose; understand Compose's limits around test isolation and persistent data.

This lesson belongs to the **Testing and CI** chapter in the **DEVOPS_DOCKER_COMPOSE** module. The module teaches using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; creating reproducible development or integration test stacks; and managing dependencies, secrets, persistent data, and runtime incidents. Here, the goal is to make a test suite **run in an explicitly defined environment**, fail accurately, and leave behind no unwanted resources or data on developer/runner machines.

## 1. Why Run Tests in Compose Instead of Only on the Host?

A test command that passes on a developer's laptop can fail in CI because:

- Python/Node/Java or client libraries on the host differ from the versions inside the application image.
- PostgreSQL/Redis/message brokers on the host use different ports, data, or settings.
- Environment variables, TLS CAs, secret files, or service hostnames do not match the container environment.
- Tests depend on leftover state from an earlier run without cleanup.
- Containers require building an image before running, while CI starts only with source code.
- Host-run test code tries `localhost:6379`, whereas the Compose environment uses `redis:6379` across containers.

Compose lets you define **dependent services and the test runner** on the same network with intentional images, versions, healthchecks, volumes, and environments. This is particularly useful for **integration tests**: verifying that application code/drivers truly interact with Redis, PostgreSQL, or internal APIs.

However, Compose **does not automatically guarantee test independence**:

- If two tests mutate the same database, you need fixtures, rollbacks, or separate projects/schemas.
- If the test image differs from the production runtime image, environment drift remains a risk.
- If seeds or migrations have not run, a healthy DB may still lack the expected schema.
- If tests do not propagate exit codes, CI cannot distinguish pass from fail reliably.

### 1.1. Three Testing Layers

| Testing layer | Scope | When is Compose useful? |
| --- | --- | --- |
| **Unit test** | Isolated functions/classes; dependencies mocked or faked. | Not strictly needed; can run directly in a test image or on the host. |
| **Integration test** | Drivers, real databases, Redis, brokers, service APIs over the network. | Very well suited: multi-service topology, healthchecks, test runner, and isolated resources. |
| **End-to-end test** | User flows across UI/APIs and multiple services. | Compose stands up the stack, though you still need browsers/test clients, data, and proper readiness waits. |

**Do not choose Compose just because "tests must run in Docker."** Choose it because it clarifies dependencies, isolation, and test lifecycles; for simple unit tests, running directly in the test framework can be faster.

## 2. Test Services and One-Off Containers Are Two Different Layers

### 2.1. A Test Service Is a Configuration in Compose

A test service may look like:

```yaml
services:
  tests:
    image: python:3.13-alpine
    working_dir: /tests
    command: ["python", "-m", "unittest", "discover", "-s", "/tests", "-v"]
    volumes:
      - ./tests:/tests:ro
    depends_on:
      redis:
        condition: service_healthy
```

Here `tests` describes **how to run tests**:

- Which image/runtime?
- Which command is the main program?
- Where do test sources or binaries live?
- Which services must be ready before tests begin?
- Which data, networks, and secrets can tests access?

This definition **is not yet a running container**. Compose creates a container only when you invoke `run`, `up`, or an equivalent command.

### 2.2. `docker compose run` Creates a One-Off Container from a Service

Example:

```bash
docker compose run --rm -T tests
```

Compose creates a **new container** based on the `tests` service definition and runs that service's command. `--rm` deletes the one-off container on exit; `-T` disables pseudo-TTY allocation, fitting non-interactive terminals/CI.

`run` can be invoked repeatedly:

```text
services.tests is the definition
        |
        +-- docker compose run --rm tests --> tests-run-A --> exit 0 --> remove
        |
        +-- docker compose run --rm tests --> tests-run-B --> exit 1 --> remove
        |
        +-- docker compose run --rm tests --> tests-run-C --> exit 0 --> remove
```

**Therefore, you can use both a dedicated test service and one-off containers together.** There is no need to keep a continuously running test container just to run `exec` into it every time.

### 2.3. `docker compose up` Creates and Manages Service Containers

`docker compose up` creates/starts containers for selected services, starts dependencies, and attaches logs; when a test service finishes, its container **stops with its corresponding exit code**.

To have CI capture the test service's exit code, use:

```bash
docker compose up --exit-code-from tests
```

Per Docker Docs, `--exit-code-from tests` returns the exit code of service `tests` and **implicitly enables `--abort-on-container-exit`**. When tests finish, Compose stops the related containers in that `up` session.

**Do not add `-d`** to this pattern: `--abort-on-container-exit` is incompatible with detached mode. And never run:

```bash
docker compose up -d tests
```

and treat `up -d`'s exit code as the test outcome: `up -d` can succeed **because containers were created/started**, even while the test process inside exits 1 a few seconds later.

### 2.4. `docker compose exec` Runs Inside an Existing Container

```bash
docker compose exec api pytest -q
```

`exec` requires the `api` service to already be running. It does not create a separate test container; the command executes **inside the existing API container**.

This is handy for manual debugging, but is not the best CI default because:

- Production images may omit `pytest` or testing tools.
- Tests may mutate data, files, or processes inside a long-running container.
- Clean state between two runs is hard to guarantee.
- There is no dedicated lifecycle for the test runner; the API container remains after tests.

If you need to test tools/commands on the app image itself, consider a **test service sharing the same image** or `docker compose run --rm api <test-command>` when the image genuinely contains test dependencies; never run data-mutating tests on a production service.

### 2.5. Quick Selection Table

| Invocation | Container used | Test exit code | When to use |
| --- | --- | --- | --- |
| `docker compose run --rm -T tests` | Fresh one-off based on service `tests`. | Returns the process exit status inside the one-off container. | CI and independent local tests; repeated runs. |
| `docker compose up --exit-code-from tests` | Service containers created/started by `up`. | Returns the exit code of the chosen `tests` service. | Running a full test stack over a Compose lifecycle and stopping once tests end. |
| `docker compose exec -T api pytest -q` | Already-running `api` container. | Returns the `exec` command status if executed. | Debugging inside a live container; avoid as default for isolated CI. |
| `docker compose run --rm -T api pytest -q` | One-off using `api`'s configuration. | Returns pytest's exit status when the container runs. | Using an app image that already has test dependencies; command after service overrides `command`. |
| `docker compose up -d tests` | Service container in background. | Orchestration exit code, **not reliably** the test exit code. | Never use alone to report CI results. |

See [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/), [docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/), and [FAQ on up/run/start](https://docs.docker.com/compose/support-and-feedback/faq/).

## 3. Lifecycle of a One-Off Test Container

### 3.1. Running a Service and Overriding Its Command

Suppose a service defines:

```yaml
services:
  tests:
    image: python:3.13-alpine
    command: ["python", "-m", "unittest", "discover", "-s", "/tests"]
```

The command:

```bash
docker compose run --rm tests
```

uses the defined `command`. Whereas:

```bash
docker compose run --rm tests python -m unittest -v test_example
```

**replaces `command`** with the arguments after the service name. Note that overriding `command` **does not automatically replace the image's `ENTRYPOINT`**; if an image defines a custom entrypoint, understand it before overriding.

### 3.2. What `--rm` Does and Does Not Do

- Removes the **one-off container** after the process exits.
- Does not remove dependency containers started for the tests.
- Does not automatically delete **named volumes**, host bind-mounted files, or data written into dependencies.
- Does not replace `docker compose down` at the end of a job.
- Does not preserve the container filesystem for post-failure inspection.

Therefore, if tests emit JUnit XML, screenshots, coverage, or log files, **never write artifacts solely into the container's writable layer while using `--rm`**. Bind-mount a safe artifact directory, rely on stdout, or upload files via the pipeline before removal.

### 3.3. `-T`, `--no-deps`, `--build`, and `--service-ports`

| Flag | Meaning | Proper use |
| --- | --- | --- |
| `--rm` | Removes the one-off container on exit. | CI and repeated local runs. |
| `-T` / `--no-tty` | Disables pseudo-TTY allocation. | CI, plain text logs, non-interactive runs. |
| `--no-deps` | Does not automatically start dependent services. | When dependencies are already started/awaited, or for pure unit tests. |
| `--build` | Builds the image before running if the service uses `build`. | When source/test images need a fresh build. |
| `--service-ports` | Publishes the service's defined ports during `run`. | Rarely needed for test runners; can cause collisions. |
| `-p` / `--publish` on `run` | Explicitly publishes a port for the one-off container. | Only when the test container opens a listener needed by the host. |
| `-e KEY=value` | Overrides an environment variable for the one-off run. | Non-sensitive config overrides; avoid passing real secrets in shell history. |
| `--entrypoint` | Overrides the image entrypoint for the run. | Advanced debugging; watch out for skipped setup scripts. |

**Notice there are two distinct `-p` flags:**

```bash
docker compose -p ci_job_42 run --rm -T tests
```

`-p` placed **before `run`** sets the Compose project name.

```bash
docker compose run --rm -p 127.0.0.1:18080:8080 tests
```

`-p` placed **after `run`** **publishes a port** on the one-off container. To avoid confusion, use `--project-name` at the Compose level and `--publish` at the `run` level.

### 3.4. Why Does `run` Not Publish Service Ports by Default?

Per Docker Docs, `docker compose run` **does not create host port bindings** from `services.<name>.ports`. This avoids conflicts when the regular service is already holding that port.

Example:

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:8080:8080"
```

`docker compose run --rm api <command>` will not bind an extra `8080` on the host, even though `api` configures a published port. If a port is truly needed, add `--service-ports` or `--publish` with an appropriate host IP.

**Never pass `--service-ports` for a runner that only calls PostgreSQL/Redis by service name:** a test runner needs no host ports to make **outbound** calls on the internal network.

### 3.5. One-Off Runs Also Respect Dependencies

Per Docker documentation, `run` can start dependencies declared by the test service unless `--no-deps` is passed. If the test service specifies:

```yaml
depends_on:
  redis:
    condition: service_healthy
```

Compose waits for Redis to report healthy before starting tests in Compose versions supporting that condition. Still:

- A healthy Redis **does not** prove the app ran migrations or seeded data properly.
- Redis can go down **after** tests begin; tests/drivers still need timeouts and controlled error handling.
- If tests require schemas or seed data, enforce explicit migration/seed steps and corresponding readiness checks.
- To control startup step by step in CI, run `up -d --wait redis` followed by `run --rm -T --no-deps tests`.

## 4. Organizing a Lean, Clear, Least-Privilege Test Service

A test service should carry the runtime and tools needed to execute tests, without needing to be the production image and **without** Docker daemon privileges.

Example layout:

```yaml
services:
  tests:
    image: python:3.13-alpine
    working_dir: /tests
    command: ["python", "-m", "unittest", "discover", "-s", "/tests", "-v"]
    volumes:
      - type: bind
        source: ./tests
        target: /tests
        read_only: true
        bind:
          create_host_path: false
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    depends_on:
      redis:
        condition: service_healthy
    profiles: ["test"]
    restart: "no"
```

### 4.1. Why Is `profiles: ["test"]` Useful?

`profiles` controls which **services** start by default. In the configuration above:

- A normal `docker compose up -d` starts only services **without a profile**.
- `docker compose run --rm tests` **targets `tests` directly**, so no separate profile flag is required.
- `docker compose --profile test up --exit-code-from tests` includes `tests` in the services managed by `up`.
- Profiles only control service inclusion in Compose commands; they are **not an access-control or isolation boundary**.

Do not attach `profiles: [test]` to a shared database just because you want the test runner omitted by default; if the runner depends on the database, keeping the database unprofiled makes dependency resolution clearer.

### 4.2. Avoiding Restart Policies That Loop Tests Infinitely

A short test suite must:

- Exit `0` on pass.
- Exit non-zero on test failures, exceptions, or environment errors.
- Avoid `restart: always`, which restarts tests even after passing.
- Avoid `sleep infinity` just to make a container look "running."
- Avoid `|| true` in the command, which hides failures.

Example **never to use**:

```yaml
command: ["/bin/sh", "-c", "python -m unittest || true"]
restart: always
```

This loop can falsely report success or spin uncontrollably. Let the test runner framework determine the exit status.

### 4.3. Building a Custom Test Image When Dependencies Are Needed

For real applications, build a test image with required packages and test frameworks:

```yaml
services:
  tests:
    build:
      context: .
      dockerfile: Dockerfile.test
    command: ["pytest", "-q", "tests/integration"]
    profiles: ["test"]
```

This is a **design pattern**, runnable only when `Dockerfile.test` exists with `pytest` installed. Note:

- Never bake passwords into `ARG`, `ENV`, or `COPY . .`.
- Use `.dockerignore` to exclude `secrets/`, sensitive `.env` files, and unnecessary artifacts.
- For dependencies needing a token **during build**, use BuildKit build secrets rather than hardcoding.
- Run `docker compose build tests` then `docker compose run --rm -T tests`, or `run --build` where supported by your CLI version.
- Record image versions/tags, dependency lockfiles, and source commits so CI remains reproducible.

### 4.4. Do Not Over-Privilege Tests with Excess Secrets or Capabilities

A test runner that only pings Redis does not need:

- `privileged: true`.
- Bind-mounting `/var/run/docker.sock`.
- Host network mode.
- Registry tokens, SSH keys, cloud credentials, or production passwords.
- Publishing Redis/debug ports on all interfaces.

If integration tests genuinely need PostgreSQL access, supply only a test secret and a least-privilege test role on an isolated database. Never copy the entire production service `environment` containing credentials into the test service.

## 5. Hands-On Lab: Redis and Python `unittest` Running in a Test Service

This lab uses only the Python standard library and Redis—**no pip packages**, no database password, and no host ports required. The test connects to Redis over the Compose network and runs `PING` + `SET/GET/DEL` against a unique test key.

### 5.1. Prerequisites and Structure

Requirements:

- Docker Engine/Desktop running Linux containers with an active Compose plugin.
- Ability to pull `redis:7-alpine` and `python:3.13-alpine`.
- Run on a Docker context intended for dev/CI, not a shared production Redis.
- Create the `tests` directory and test file before `up` because the mount uses `create_host_path: false`.
- Use dummy data only—no secrets or PII.

Structure:

```text
compose-testing-lab/
├── compose.yaml
└── tests/
    └── test_redis.py
```

**Do not expose Redis on a host port.** The `tests` service reaches `redis:6379` on the project's default network; `localhost:6379` inside `tests` refers to the test container itself, not Redis.

### 5.2. `compose.yaml`

```yaml
name: compose-testing-lab

services:
  redis:
    image: redis:7-alpine
    command: ["redis-server", "--save", "", "--appendonly", "no"]
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 3s
      timeout: 2s
      retries: 10
      start_period: 5s

  tests:
    image: python:3.13-alpine
    working_dir: /tests
    command:
      - python
      - -m
      - unittest
      - discover
      - -s
      - /tests
      - -p
      - test_*.py
      - -v
    environment:
      REDIS_HOST: redis
      REDIS_PORT: "6379"
    volumes:
      - type: bind
        source: ./tests
        target: /tests
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      redis:
        condition: service_healthy
    profiles: ["test"]
    restart: "no"
```

Analyzing these choices:

1. `redis:7-alpine` is a real dependency. `redis-cli ping` provides a healthy signal to prevent tests from starting too early.
2. `--save "" --appendonly no` disables snapshots/AOF in this **disposable Redis lab**. Never carry this setting into Redis instances that must persist data.
3. `tests` runs `python -m unittest discover`. The runner exits after passing/failing; it is not a daemon.
4. `./tests` is bind-mounted read-only at `/tests`, avoiding baking tests into an image just for a demo. Because it is a host bind, the path depends on the machine running Compose/daemon.
5. `REDIS_HOST=redis` uses service DNS; no container IPs or `ports` are needed.
6. `depends_on.redis.condition: service_healthy` waits for Redis to be healthy when starting tests.
7. `profiles: ["test"]` prevents `tests` from running during a plain `up`; `run tests` can still target it.
8. `restart: "no"` keeps one-shot semantics unambiguous.
9. No top-level named volume is declared; Redis test data is disposable. Some images declare default anonymous volumes: `--rm` or `down` does not guarantee all volumes are cleaned, so check cleanup policy on your daemon.

### 5.3. `tests/test_redis.py`

The Python code below implements a minimal Redis RESP client to avoid external libraries:

```python
import os
import socket
import unittest
import uuid

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))
TIMEOUT_SECONDS = 3.0


def redis_command(*args):
    """Send one simple Redis command, opening a fresh socket per call."""
    chunks = [f"*{len(args)}\r\n".encode("ascii")]
    for arg in args:
        data = str(arg).encode("utf-8")
        chunks.append(f"${len(data)}\r\n".encode("ascii"))
        chunks.append(data + b"\r\n")

    with socket.create_connection(
        (REDIS_HOST, REDIS_PORT), timeout=TIMEOUT_SECONDS
    ) as conn:
        conn.settimeout(TIMEOUT_SECONDS)
        conn.sendall(b"".join(chunks))

        with conn.makefile("rb") as stream:
            line = stream.readline()
            if not line:
                raise ConnectionError("Redis closed connection")

            kind = line[:1]
            payload = line[1:].rstrip(b"\r\n")

            if kind == b"+":
                return payload.decode("utf-8")
            if kind == b":":
                return int(payload)
            if kind == b"$":
                size = int(payload)
                if size == -1:
                    return None
                result = stream.read(size)
                if len(result) != size or stream.read(2) != b"\r\n":
                    raise ConnectionError("Incomplete Redis bulk reply")
                return result.decode("utf-8")
            if kind == b"-":
                raise RuntimeError(
                    "Redis returned an error reply"
                )
            raise RuntimeError("Unsupported Redis reply type")


class RedisIntegrationTests(unittest.TestCase):
    def test_ping(self):
        self.assertEqual(redis_command("PING"), "PONG")

    def test_round_trip(self):
        key = f"test:{uuid.uuid4().hex}"
        self.assertEqual(redis_command("SET", key, "demo-value"), "OK")
        try:
            self.assertEqual(redis_command("GET", key), "demo-value")
        finally:
            redis_command("DEL", key)


if __name__ == "__main__":
    unittest.main()
```

**Code sample limitation:** this is a minimal Redis RESP client solely for the lab; it does not handle the full protocol, authentication, TLS, cluster redirects, or connection pooling. In real projects, use an official/suitable Redis client, configure timeouts, and test behavior against the driver's API.

Choices making the test reproducible:

- `test_ping` confirms Redis accepts real commands beyond the initial Compose healthcheck.
- `test_round_trip` writes a UUID-unique key, reads it back, and **deletes the key in `finally`** to minimize residue across runs.
- `unittest` prints `Ran 2 tests` and exits `0` when all pass, or non-zero on error/failure.
- No sensitive data, no Redis host port, no interactive shell needed.
- The helper enforces connect/read timeouts: network errors cause **bounded failure**, not an infinite hang.

### 5.4. Step 1 — Validate Config, Context, and Images

From `compose-testing-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
```

Expect Compose to recognize `redis` and `tests` in the definitions. Whether profiled services appear in `config --services` depends on config/profile/version; what matters is that the test service resolves properly and does not auto-run when profile `test` is inactive.

**Do not conclude** from `config --quiet` that the Docker daemon already has the images or that the test script passes; that is only static validation.

### 5.5. Step 2 — Run Tests as a One-Off

```bash
docker compose run --rm -T tests
```

Because `tests` is targeted directly, Compose can start the `redis` dependency and wait for `service_healthy` per configuration before executing tests.

Expected log similar to:

```text
test_ping (test_redis.RedisIntegrationTests.test_ping) ... ok
test_round_trip (test_redis.RedisIntegrationTests.test_round_trip) ... ok

----------------------------------------------------------------------
Ran 2 tests in 0.0xxs

OK
```

Timing, module names, and formatting vary slightly by Python version; the key requirement is **2 tests pass and the command exits 0**.

Check the exit code in Bash:

```bash
docker compose run --rm -T tests
echo "test exit code: $?"
```

Note `$?` is the exit code **of the immediately preceding command**. Calling `docker compose ps` between the test command and `echo` overwrites `$?`.

PowerShell:

```powershell
docker compose run --rm -T tests
Write-Host "test exit code: $LASTEXITCODE"
```

### 5.6. Step 3 — Run the Tests Again

```bash
docker compose run --rm -T tests
```

Expect `OK` again. The new run is a **fresh one-off test container**; using a distinct UUID and cleaning the key in `finally` keeps the test independent of prior runs' data.

Because `--rm` removes the test container afterward, `docker compose ps -a` may not show removed one-offs. However, `redis` may remain running for subsequent tests, so run `down` when finished.

### 5.7. Step 4 — Intentionally Break Tests to Verify CI Behavior

Run once with an invalid hostname **for the test container only**:

```bash
docker compose run --rm -T \
  -e REDIS_HOST=does-not-exist.invalid \
  tests
```

Expected:

- `socket.create_connection` fails to resolve or connect, marking the tests as errors.
- `unittest` reports `FAILED (errors=...)` and exits **non-zero**.
- `run` propagates that process exit code to the shell.
- Subsequent normal runs are unaffected because `-e` overrides only that **one-off run**, not the YAML source.

PowerShell single-line equivalent:

```powershell
docker compose run --rm -T -e REDIS_HOST=does-not-exist.invalid tests
Write-Host "test exit code: $LASTEXITCODE"
```

**Never "fix" pipelines with `|| true`** or `continue-on-error: true` by default: doing so lets CI pass even when tests fail.

### 5.8. Step 5 — Clean Up the Lab Project

```bash
docker compose down --remove-orphans
```

`--rm` removed the one-off test containers, but does **not** replace dependency cleanup. `down` stops and removes the Redis service and project network per Compose semantics. Since the lab holds disposable data, if you also want to remove Compose-managed anonymous volumes in **this exact lab project**, consider `down -v` after verifying context/project; **never apply `-v` casually to real databases**.

## 6. Second Approach: Running the Test Service via `up --exit-code-from`

With the same `compose.yaml` in the lab, you can run both Redis and `tests` under `up`'s lifecycle:

```bash
docker compose --profile test up --exit-code-from tests
```

What happens:

1. `--profile test` includes `tests` in the services to start.
2. Compose creates/starts Redis, waits for Redis healthy per `depends_on`, then runs `tests`.
3. Python `unittest` exits 0 on pass or non-zero on failure/error.
4. `--exit-code-from tests` tells Compose to **return `tests`'s exit code**, implicitly enabling `--abort-on-container-exit`.
5. Once `tests` stops, Compose stops the other services in the `up` session and exits.

**Never combine `-d` with `--exit-code-from`**: abort-on-container-exit is incompatible with detached mode. Afterward, stopped service containers and networks may remain. Clean up with:

```bash
docker compose --profile test down --remove-orphans
```

### 6.1. Comparing Both Lifecycle Choices

```text
A. docker compose run --rm -T tests
   ├── Based on services.tests definition
   ├── Creates new one-off container, runs unittest
   ├── Can auto-start Redis dependency
   ├── CLI receives test process exit code
   ├── Removes one-off container when done
   └── Redis/network remain; run down to clean up

B. docker compose --profile test up --exit-code-from tests
   ├── Starts services in profile and dependencies
   ├── Runs tests as a service container
   ├── CLI receives tests service exit code
   ├── When tests exit, Compose stops remaining containers
   └── Run down to remove containers/network
```

| Scenario | What to pick? | Why? |
| --- | --- | --- |
| Developer runs integration tests repeatedly against a running Redis | `run --rm -T tests` | Fresh one-off per run; Redis stays warm between runs. |
| Single CI run wanting the stack stopped when tests exit | `up --exit-code-from tests` | Service lifecycle and test exit code live in one command. |
| CI needs migration/seed steps before tests | `up -d --wait db` then `run --no-deps tests` | Step-by-step orchestration and per-step error checks. |
| Need to inspect/debug a live app container | `exec -T api ...` | Handy for debugging, though not isolated like a one-off. |

### 6.2. Preventing False-Green Results

**Do not do:**

```bash
docker compose --profile test up -d
echo "Tests passed"
```

`up -d` returns the container creation/start status, not `unittest`'s outcome. This is a classic mistake that causes CI to **report green even when tests fail**.

Likewise, do not pass `--abort-on-container-exit` alone and assume the desired test's exit code is chosen: `--exit-code-from tests` explicitly identifies **which service decides pass/fail**.

If a stack has multiple one-off jobs, never pick a long-running service like Redis as the exit-code source.

## 7. Separating Dependency Startup from Staged Test Execution

### 7.1. When to Use `--no-deps`

If you want CI to orchestrate dependency startup explicitly:

```bash
docker compose up -d --wait redis
docker compose run --rm -T --no-deps tests
```

- The first command starts Redis and waits for running/healthy via `--wait`; since Redis has a healthcheck, it waits for healthy before returning.
- The second **skips** auto-starting dependencies because of `--no-deps`, appropriate once Redis is ready.
- If Redis is not running or DNS is misconfigured, tests must **fail with a non-zero exit code**, never pass.

Distinguish two easily confused commands: `docker compose up --wait` waits for services to become running/healthy, whereas `docker compose wait` per the CLI reference waits for **containers to stop**, not readiness.

### 7.2. Migrate/Seed Before Integration Tests

Example workflow for a PostgreSQL stack:

```text
docker compose config --quiet
        |
        v
docker compose up -d --wait db
        |
        v
docker compose run --rm -T --no-deps migrate
        |
        v
docker compose run --rm -T --no-deps seed
        |
        v
docker compose run --rm -T --no-deps tests
        |
        v
Collect test reports and sanitized logs
        |
        v
docker compose down --remove-orphans
```

This is a **diagram**; `migrate`/`seed` run only if your Compose file defines those services with appropriate images, commands, credentials, and dependencies.

Why separate them?

- `pg_isready` means PostgreSQL accepts connections, not that schemas are migrated.
- Migrations can return an error exit code; when they do, the pipeline must **halt** instead of testing against a broken schema.
- Seeds should be idempotent (using unique constraints/transactions) so retries do not create duplicate rows.
- Tests must verify expected data exists instead of relying on fixed sleeps.
- Each step produces its own logs and exit code for easier diagnosis.

### 7.3. `service_completed_successfully` for Mandatory Setup Jobs

```yaml
services:
  tests:
    image: example/test-runner:1.0
    depends_on:
      db:
        condition: service_healthy
      migrate:
        condition: service_completed_successfully
```

This is a **conceptual** configuration; `db`/`migrate` must be declared with real images. Compose waits for `migrate` to exit 0 during startup per the configured condition.

**It does not guarantee migrations run only once over the lifetime of the database.** When a container/job reruns, the migration runner must track applied versions and handle retries safely.

### 7.4. Healthchecks Do Not Replace Business Tests

| Signal | What do you know? | What do you not know? |
| --- | --- | --- |
| DB container running | Main process started. | Whether DB accepts connections. |
| `service_healthy` | Defined healthcheck passed. | Whether schemas, permissions, and test data are ready. |
| `service_completed_successfully` | One-shot job exited 0. | Whether the job hid SQL errors or produced expected data. |
| `SELECT count(*)` in test | One real data condition holds. | Whether other business flows work. |
| Whole suite exits 0 | Defined tests passed. | Whether bugs exist outside test coverage. |

Never use `sleep 30` as your primary readiness mechanism when explicit status checks and timeouts are possible.

## 8. Networks, Volumes, Test Data, and Access Permissions

### 8.1. Connecting by Service Name

```text
Project Compose network
┌────────────────────────────────────────────┐
│ tests container                            │
│   REDIS_HOST=redis                         │
│         |                                  │
│         v                                  │
│ redis container :6379                      │
└────────────────────────────────────────────┘

No need to publish Redis port to the Docker host.
```

Inside a container, `localhost` refers to that container itself. The `tests` container uses `redis:6379`; only a browser or test running **on the host** needs a host-published port to reach a service.

Do not publish DB/cache ports to the host solely for Compose integration tests: omitting them avoids port collisions across parallel projects and reduces exposed surface area.

### 8.2. A Fresh Test Container Does Not Mean a Clean Database

`run --rm` creates a new one-off container, yet tests may still interact with shared dependencies and persistent data:

- Redis/PostgreSQL services may still be running from an earlier run.
- Named volumes retain data across `down`/`up`.
- Bind mounts read/write host files per granted permissions.
- Concurrent tests may contend over rows/keys or overwrite fixtures.

For CI, use a **unique project name per job**, separate databases/schemas, per-test transaction rollbacks, unique keys, or deterministic cleanup steps. `--rm` only removes the test container; **it does not clean data inside dependency databases**.

### 8.3. Secrets and the Test Runner

If PostgreSQL needs a password, use file-based secrets:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: integration
      POSTGRES_DB: integration
      POSTGRES_PASSWORD_FILE: /run/secrets/test_password
    secrets:
      - test_password

  tests:
    image: example/test-runner:1.0
    environment:
      DB_HOST: db
      DB_PASSWORD_FILE: /run/secrets/test_password
    secrets:
      - test_password

secrets:
  test_password:
    file: ./secrets/test-password.txt
```

This is an **incomplete runnable model**: you need a real test image, code that reads `DB_PASSWORD_FILE`, the source secret file, and appropriate healthchecks/connection logic. The official PostgreSQL image supports `POSTGRES_PASSWORD_FILE`, whereas an arbitrary test runner **will not automatically understand** `DB_PASSWORD_FILE` unless programmed to read the file.

Rules:

- Use credentials **dedicated to test databases only**, never production credentials.
- Grant secrets only to services that need them and avoid logging secret contents.
- Never commit source secrets to Git or copy them into the Docker build context.
- Never pass real passwords via `-e DB_PASSWORD=...`, which leaks into shell history.
- Never grant `privileged: true` or mount the Docker socket into the test runner without approved justification.

### 8.4. Local Bind Mounts and Remote Daemons

The lab bind-mounts `./tests` to `/tests`. If the Docker daemon runs remotely, bind paths normally resolve on the **host running Docker Engine**, not the laptop running the CLI. Docker Desktop handles file sharing via its VM/backend, though access permissions still apply.

For remote CI, consider **building a test image** containing code and dependencies rather than relying on host bind mounts. `.dockerignore` must exclude secrets and sensitive artifacts. The goal is a test image reproducibly built from source and lockfiles.

## 9. CI Pipeline Patterns That Preserve Exit Codes

### 9.1. Required Sequence

1. Check out source at the exact commit.
2. Select Docker daemon/context and Compose files.
3. Choose a **unique project name for each CI job**.
4. `config --quiet` to validate the model.
5. Build/pull images as needed.
6. Start dependencies and wait for healthy.
7. Run tests without masking the exit code.
8. Collect sanitized logs/artifacts.
9. Clean up the exact project/volumes per policy.
10. Return the test exit code to CI.

### 9.2. Bash Script for the Lab

Example running on Linux/WSL/Bash with Docker Engine and Compose plugin:

```bash
#!/usr/bin/env bash
set -Eeuo pipefail

# CI should supply numeric IDs or valid characters, one project per job.
project="ci_${CI_PIPELINE_ID:-local}_${CI_JOB_ID:-1}"

cleanup() {
  status=$?
  docker compose -p "$project" logs --no-color --tail=80 redis || true
  docker compose -p "$project" down --remove-orphans || true
  exit "$status"
}
trap cleanup EXIT

docker compose version
docker context show

docker compose -p "$project" config --quiet
docker compose -p "$project" up -d --wait redis
docker compose -p "$project" run --rm -T --no-deps tests
```

**Why will the pipeline fail when tests fail?**

- `set -e` stops the script when `run` returns non-zero.
- `cleanup` captures `status=$?` before invoking any other command.
- `|| true` appears **only in log/cleanup commands**, never masking test errors.
- `exit "$status"` preserves the original failure status.
- No TTY is allocated; the test runner must exit cleanly on its own.

The fallback `ci_local_1` is strictly for sequential local runs. **In parallel CI, assign unique IDs**; never let two jobs share a project or volume.

### 9.3. Reference GitHub Actions Workflow

Assuming the runner provides Docker Engine and Compose:

```yaml
name: Compose integration

on:
  push:
  pull_request:

jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run integration tests
        shell: bash
        run: |
          set -Eeuo pipefail
          project="ci_${GITHUB_RUN_ID}_${GITHUB_RUN_ATTEMPT}"

          cleanup() {
            rc=$?
            docker compose -p "$project" logs --tail=80 redis || true
            docker compose -p "$project" down --remove-orphans || true
            exit "$rc"
          }
          trap cleanup EXIT

          docker compose -p "$project" config --quiet
          docker compose -p "$project" up -d --wait redis
          docker compose -p "$project" run --rm -T --no-deps tests
```

This is a **sample workflow**; not every organization provides a Docker daemon on hosted runners. Select action versions, pin SHAs if policy requires, control runner privileges, and **never give untrusted PRs access to credentials or privileged daemons**.

### 9.4. Never Lose Exit Codes When Piping Logs

In Bash:

```bash
docker compose run --rm -T tests | tee test.log
```

Without `pipefail`, the pipeline's exit code may come from `tee`, turning a test failure into a green CI run. Fix:

```bash
set -o pipefail
docker compose run --rm -T tests 2>&1 | tee test.log
```

Save logs/reports only after confirming no credentials, PII, or sensitive data appear in stack traces.

### 9.5. Test Artifacts Must Survive `--rm`

If tests write `/tmp/junit.xml` **only inside the container's writable layer**, the file disappears when `--rm` deletes the one-off container. For frameworks outputting JUnit reports, mount an artifact directory:

```yaml
# Pattern for an image with pytest installed and host directory test-artifacts/
services:
  tests:
    volumes:
      - type: bind
        source: ./test-artifacts
        target: /artifacts
        bind:
          create_host_path: false
    command: ["pytest", "-q", "--junitxml=/artifacts/junit.xml"]
```

**Do not run this snippet verbatim on the Python stdlib lab** because the lab image lacks `pytest`. The `test-artifacts` directory must exist beforehand and be writable by the container user. In CI, upload artifacts before the runner deletes the workspace.

## 10. Extending to PostgreSQL and API Tests

### 10.1. Migrate Before Testing

With PostgreSQL, steps typically separate as:

```text
DB container healthy
      |
      v
Migration job exit 0
      |
      v
Seed/fixture job exit 0
      |
      v
Integration test service exit 0
```

Separate `migrate`, `seed`, and `tests` services can be used. However:

- Migrate/seed require real images and programs; Compose does not provide them.
- A PostgreSQL cluster reusing an old named volume may skip `/docker-entrypoint-initdb.d`.
- Test secrets and database roles must never reuse production credentials.
- Seeds must be idempotent; test data must be isolated across suites.
- Every command must return an accurate exit status so CI knows when to halt.

### 10.2. Testing Internal APIs

If an `api` service serves HTTP inside Compose:

- The test container calls `http://api:<container-port>` via service DNS, avoiding host-published ports when unnecessary.
- If the API has a healthcheck, wait for `service_healthy` or use bounded client retries.
- Only publish the API port on `127.0.0.1` if a host browser truly needs access.
- Never open Node/debugpy/JDWP debug ports in shared CI environments without dedicated protections.
- For actions like placing orders or sending emails, use sandbox/fake providers, idempotency, and fixture cleanup to avoid affecting real systems.

### 10.3. Unit Tests Need No Dependencies

`--no-deps` can be used for unit tests that never touch databases. However, **the lab's test file is a Redis integration test**; running `--no-deps` without Redis up will fail, as it should. Pure unit tests should target a separate command/suite that does not require Redis.

Never omit a dependency and then treat network errors as an application bug if the test itself was not meant to depend on the network.

## 11. Troubleshooting Table

| Symptom | Likely cause | How to resolve |
| --- | --- | --- |
| `docker compose run tests` cannot find service | Wrong `-f` file, service name, or profile config. | Check `config --services`, files, and working directory. |
| Test reports missing script/module | Missing bind source, wrong target, missing dependency in image. | Check `volumes`, `working_dir`, build context, and source. |
| `localhost:6379` in test finds no Redis | `localhost` is the test container. | Use `REDIS_HOST=redis` and port `6379`. |
| Redis starts yet tests fail connection refused | Tests started before Redis was ready or Redis crashed. | Use `service_healthy`, client timeouts, and check Redis logs. |
| Redis healthy yet integration test fails | Logic, data, or permission bug; PING health is insufficient. | Inspect test assertions, driver, and actual dataset. |
| `run --no-deps tests` reports connection error | Dependency was not started. | Run `up -d --wait redis` first or omit `--no-deps`. |
| `up -d tests` exits 0 yet tests fail | CI inspected startup exit code instead of test process. | Use `run --rm -T tests` or `up --exit-code-from tests`. |
| `up -d --exit-code-from tests` rejected | Detached mode conflicts with abort-on-exit. | Remove `-d`. |
| `run` does not publish host ports | Default one-off behavior. | Usually unneeded; use `--service-ports`/`--publish` if required. |
| `--rm` makes test container disappear | Container removed by design. | Save reports/logs before removal; omit `--rm` when debugging. |
| Redis keeps running after `run --rm tests` | `--rm` does not clean dependencies. | Run `docker compose down` on the exact project. |
| Second test suite run fails randomly | Dependency data left in volume or uncleaned fixtures. | Test isolation, unique keys, rollbacks. |
| CI jobs collide | Same `-p`, host port, or external volume. | Unique project names, separate networks, avoid unneeded DB host ports. |
| `config --quiet` passes yet tests fail to start | Image/daemon/mount/runtime error; static validation is insufficient. | Inspect `ps`/`logs`, test build, and host file permissions. |
| `pytest: not found` | Test image lacks the framework. | Build the test image with proper dependencies and lockfiles. |
| Pipeline stays green after `\| tee` despite test failure | `pipefail` not enabled. | Enable `pipefail` or capture the test command's exit code directly. |
| JUnit/coverage disappears | Written inside one-off filesystem removed by `--rm`. | Bind-mount an artifact directory or upload before cleanup. |
| `docker compose exec tests` reports not running | One-off test exited; no running container exists. | Use `run` to repeat or debug in a separate container. |
| CI secrets appear in logs | Test/framework printed credentials or unsafe environment injection. | Use secrets, redaction, and rotate exposed credentials. |
| `down -v` wipes DB data | Cleanup deleted named volumes. | Check backups/restore; never use `-v` outside disposable projects. |

### 11.1. Ordered Diagnostic Steps

1. Are Docker context, project name, Compose files, and profiles right?
2. Did `config --quiet` pass; do the test command, mounts, and image match expectations?
3. Are dependencies truly healthy; are schemas/fixtures ready?
4. Are tests calling the right internal service DNS and port?
5. Does the framework/runner return accurate exit codes?
6. Were containers and logs preserved long enough to inspect errors?
7. Were needed artifacts written outside the one-off container before `--rm`?
8. Are volumes/projects isolated and cleaned safely?
9. Does rerunning in a clean environment reproduce the failure?

## 12. Design Anti-Patterns to Avoid

| Bad design | Risk | Replace with |
| --- | --- | --- |
| `sleep 30` before tests | Slow when DB is ready early, still fails if DB is slower. | Healthcheck/`--wait` + client timeouts. |
| `pytest \|\| true` | Hides failures, false-green CI. | Run framework as main process and preserve exit code. |
| `up -d tests` for test result | Exit code reflects startup only. | `run --rm` or `up --exit-code-from`. |
| `restart: always` on a one-off test service | Tests loop indefinitely. | `restart: "no"` or clear job lifecycle. |
| Shared database without cleanup | Cross-test data pollution, flaky CI. | Dedicated project/database/schema, rollbacks. |
| `run --service-ports` for all tests | Host port contention, unnecessary exposed interfaces. | Service-to-service traffic without publishing. |
| Mounting Docker socket/prod secrets into tests | Over-privileged test code. | Least privilege and CI-dedicated secrets. |
| Wiping real volumes for "clean tests" | Data loss beyond test scope. | Isolate disposable environments from the start. |
| Using `localhost` inside test containers | Wrong network namespace. | Service DNS `redis`, `db`, `api`. |

## 13. Self-Assessment Exercises

### Question 1 — Service vs. One-Off Container

`services.tests` exists in YAML, and you run `docker compose run --rm -T tests`. Do these two concepts conflict?

**Answer:** No. `tests` is the configuration definition; `run` creates a fresh one-off container from that definition, and `--rm` removes it upon completion.

### Question 2 — False-Green CI

CI runs `docker compose up -d tests` and treats exit code 0 as passing tests.

**Answer:** Incorrect. `up -d`'s exit code does not reflect the test process completing; use `run --rm -T tests` or `up --exit-code-from tests`.

### Question 3 — Redis Hostname

`REDIS_HOST=localhost` inside the test container gets connection refused while Redis is healthy.

**Answer:** `localhost` in the test container is not Redis. Use `redis:6379` on the Compose network.

### Question 4 — When Is `--no-deps` Used?

You run `run --no-deps tests` before Redis has started.

**Answer:** That flag skips starting Redis so tests will fail; run `up -d --wait redis` first or omit `--no-deps`.

### Question 5 — Does `--rm` Clean Up Everything?

After `run --rm tests`, Redis is still running and test data remains in the DB.

**Answer:** Expected behavior. `--rm` removes only the one-off test container, not dependencies/volumes; use `down` and scoped fixture cleanup for the project.

### Question 6 — Parallel CI Data

Two jobs share project name `integration` and the same named volume.

**Answer:** Likely container/volume collisions and flaky tests. Use distinct project names, separate DBs/schemas, or rollback fixtures.

### Question 7 — Port Publication

Service `api` defines `ports`, yet `docker compose run api sh` opens no host port.

**Answer:** `run` does not publish service ports by default. Pass `--service-ports`/`--publish` if needed; internal integration tests usually do not need them.

### Question 8 — Lost JUnit XML

Tests write `/tmp/result.xml` inside the container while running with `--rm`; CI cannot find the file.

**Answer:** The file was deleted with the container's writable layer. Bind-mount a writable report/artifact directory or copy/upload before cleanup.

### Question 9 — Healthcheck and Migrations

PostgreSQL is healthy, yet tests report missing tables.

**Answer:** `pg_isready` does not check schemas. Run migration jobs to completion, seed, verify data, and then run tests.

### Question 10 — Pipeline Loses Exit Code

The test command pipes into `tee` and CI reports 0 even when tests fail.

**Answer:** In Bash enable `set -o pipefail` or capture the test command's exit code directly; never use `|| true` to hide errors.

### Completion Checklist

- I distinguish a test service defined in YAML from a one-off container created by `run`.
- I know `run --rm -T tests` returns the test process's exit code and does not clean up dependencies.
- I know `up --exit-code-from tests` stops the stack and returns the test exit code; do not combine `-d` with it.
- I know `run` does not publish host ports by default.
- I use `--no-deps` only after dependencies are ready, never indiscriminately.
- I understand `profiles` control which services run, not security isolation.
- I understand the Python `unittest` + Redis lab and confirmed hostname errors yield non-zero exits.
- I know a healthy database does not prove migrations/fixtures are complete.
- I preserve CI exit codes, report artifacts, and clean up the exact project.
- I never delete real volumes or expose production secrets to test runners.

## References

- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/) — one-off commands, `--rm`, `-T`, `--no-deps`, `--service-ports`, and exit status.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/) — `--exit-code-from`, `--abort-on-container-exit`, `--wait`, and `-d`.
- [Docker Docs — FAQ: up/run/start](https://docs.docker.com/compose/support-and-feedback/faq/) — purpose and lifecycle of each command.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/) — toggling services via profiles and explicit targeting.
- [Docker Docs — Startup order](https://docs.docker.com/compose/how-tos/startup-order/) — `depends_on`, `service_healthy`, `service_completed_successfully`.
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/) — service DNS, internal ports, and network isolation.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/) — cleaning containers/networks and `-v`'s effect on volumes.
- [Docker Docs — Compose build specification](https://docs.docker.com/reference/compose-file/build/) — building test images.
- [Docker Docs — Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) — supplying test credentials via files.
- [Python — unittest](https://docs.python.org/3/library/unittest.html) — test discovery, results, and exit status.
- [Redis — RESP protocol](https://redis.io/docs/latest/develop/reference/protocol-spec/) — `PING`, `SET`, `GET` commands over sockets in the lab.
