# Running Tests During Build Stages or Ephemeral Containers

A CI/CD pipeline can **build an image successfully while the application is still broken**: source code compiles, yet unit tests fail; the runtime image lacks a dependency; the service fails to listen on the right port; or the container only works on a developer's laptop because of a bind-mounted directory. Therefore, Docker testing is not just running `docker build`—it must prove **the right source code, the right artifact, the right environment, and the right release conditions**.

There are two complementary approaches:

1. **Testing during the build process** via a Dockerfile stage named `test` containing a `RUN` step that executes the test suite. BuildKit halts the build if the command returns a non-zero exit code; the runtime image is only released after passing the configured check gate.
2. **Testing via an ephemeral container** from mounted source or from the **actual image to be released**, using `docker run --rm` or `docker compose run --rm`. This evaluates container runtime behavior, networking, environment, healthchecks, and interactions with dependent services.

The two approaches **do not fully replace each other**. Build-time tests suit unit tests, compile/lint checks, and relatively environment-independent tests. Ephemeral containers suit smoke tests, integration tests, or contract tests needing networks and auxiliary services. A good pipeline can use both, combining secret security, caching behavior, exit codes, logs, image digests, and controlled cleanup.

This lesson belongs to the **CI/CD Integration** chapter of the Docker module (`DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`), connecting Dockerfiles, BuildKit/Buildx, Compose, images/layers, networking, volumes, resource limits, supply-chain security, and operations. Practical examples use the **Python standard library** so learners can verify everything without depending on a private package registry, production database, or real credentials.

> **Safety Scope:** Only create images/containers in an authorized Docker Engine or CI runner. Never run failure-inducing experiments on production or user-facing containers. Do not mount the Docker socket, host devices, host root filesystem, or production secrets for lab exercises. Cleanup commands target only containers/images/projects **created by the lab itself**; never run `docker system prune` or `docker compose down -v`.

## 1. Learning Outcomes and Decision Questions

After this lesson, you can:

1. Explain how testing in a **build stage** differs from testing in a **one-off container** in inputs, execution timing, access permissions, and outputs.
2. Create a multi-stage Dockerfile with `base → test → runtime`; design the dependency graph so the **runtime build genuinely depends on the test stage**.
3. Use `docker buildx build --target test`, `--target runtime`, `--progress=plain`, `--load`, and understand when BuildKit reuses cache.
4. Use `docker run --rm` and `docker compose run --rm -T` to run ephemeral tests, preserve exit status, and clean up within proper scope.
5. Design smoke/integration tests with `depends_on: condition: service_healthy` or appropriate retry/bounded-timeout mechanisms.
6. Integrate tests into a pipeline so **failing tests prevent pushing/deploying artifacts**, while preventing untrusted pull-request source from accessing release credentials.
7. Analyze limitations of testing in `RUN`: cache hits, networking, time, platform, non-determinism, and secret leakage through logs.
8. Identify evidence for a "tested" build: source revision, test report, image ID/digest, container image ID, runtime health, and approval policy.

## 2. Which Types of Tests Should Run Where?

| Test Type | Inputs and Dependencies | Typically Suitable Location | Evidence to Retain |
| --- | --- | --- | --- |
| Lint/static checks | Source/Dockerfile, pinned linter | CI job or `RUN` in `lint` stage | Warnings/errors, linter version |
| Unit tests | Functions/classes, mocked dependencies | `RUN` in `test` stage or `docker run --rm` | Exit code, test report, coverage |
| Compile/type checking | Compiler and dependency lockfile | Build stage before runtime | Binary/JAR/artifact hash |
| Integration tests | API + test database/cache/queue | One-off test container + Compose services | Per-service logs, test exit code |
| Contract/API tests | Image/service with network endpoint | Ephemeral container or isolated Compose project | Response schema/HTTP status |
| Image smoke test | **Exact image about to be released** | `docker run --rm` or Compose one-off | Image ID/digest + result |
| End-to-end tests | Multiple services, sandbox auth, browser | Isolated test environment/CI runner | Redacted screenshots/logs, test report |
| Security image scan | Image/SBOM and vulnerability database | CI policy gate after build | Scanner version, policy, and findings |
| Performance/load tests | Sufficiently resourced workload, synthetic data | Dedicated environment, never directly stressing production | Baseline, p95/p99, and thresholds |

**Running every test inside a Dockerfile is not always good.** A test calling external APIs, reading the real clock, or using a mutable database can produce **non-reproducible results**, complicate cache control, and require network access a builder should not have. Conversely, spinning up an entire database stack on every CI job just for standalone unit tests is unnecessarily slow and complex.

### 2.1. Two Primary Check Gates in a Pipeline

```mermaid
flowchart LR
    SRC["Source revision + lockfile"] --> TESTSTAGE["BuildKit test stage<br/>unit/lint/compile"]
    TESTSTAGE -->|PASS| RUNTIME["Build runtime image<br/>minimal artifact"]
    TESTSTAGE -->|FAIL| STOP1["FAIL CI<br/>do not publish"]
    RUNTIME --> TEMP["One-off container<br/>smoke/integration"]
    TEMP -->|FAIL| STOP2["FAIL CI<br/>do not deploy"]
    TEMP -->|PASS| META["Scan/SBOM/provenance<br/>record digest"]
    META --> RELEASE["Publish/promote/deploy<br/>trusted branch"]
```

**A test gate only protects a release when the release path depends on its result.** If a pipeline still pushes when the test command returns non-zero, or the production build does not depend on the test stage, you have "tests" but **no test gate**.

## 3. Approach A — Testing in a Multi-Stage Dockerfile

A Dockerfile can be split into independent or interdependent stages:

- `base`: environment and input source.
- `test`: runs mandatory tests, returning non-zero on failure.
- `runtime`: image used for deployment, without carrying the full test suite or test tools.

```mermaid
flowchart TD
    BASE["FROM python:3.13-slim AS base<br/>COPY app.py + tests"] --> TEST["FROM base AS test<br/>RUN unittest → exit 0/1"]
    BASE --> OTHER["Required runtime inputs"]
    TEST -->|COPY --from=test /test-passed| RUNTIME["runtime stage<br/>only app.py + small check marker"]
    OTHER --> RUNTIME
    TEST -->|nonzero| FAILED["Build FAILED<br/>no new runtime image"]
```

### 3.1. How `RUN` Turns Testing into a Build Gate

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim AS test
WORKDIR /src
COPY app.py .
COPY tests/ ./tests/

# Non-zero exit causes BuildKit to halt this target.
RUN python -m unittest discover -s tests -p "test_*.py" -v
```

If an assertion fails, `python -m unittest` exits non-zero → Dockerfile `RUN` fails → `docker buildx build --target test` fails. Image export for **that build** does not happen. Existing images/caches **from previous builds** are not automatically deleted; distinguish old artifacts from new ones when evaluating results.

### 3.2. Trap: Test Stage Not in Runtime's Dependency Graph

A Dockerfile pattern **insufficient to protect a release**:

```dockerfile
# ANTI-PATTERN ILLUSTRATION ONLY.
FROM python:3.13-slim AS base
WORKDIR /src
COPY app.py .

FROM base AS test
COPY tests/ ./tests/
RUN python -m unittest discover -s tests -p "test_*.py" -v

FROM base AS runtime
CMD ["python", "app.py"]
```

When running `docker build --target runtime .`, BuildKit only builds stages that **runtime depends on**. Here, the `test` stage is an unused branch and **can be completely skipped**. Having `RUN unittest` inside the Dockerfile **does not prove** the runtime image ran tests.

Two common ways to enforce the gate:

1. **Gate in the CI workflow:** explicitly run `build --target test` (must succeed), and only then run `build --target runtime`; ensure the pipeline fails fast and does not set `continue-on-error`.
2. **Gate via dependency graph:** the runtime stage **depends directly on the test stage**, for example by copying a confirmation file created only after tests PASS. Because building runtime requires that output, the test stage must be resolved first.

**Do not confuse a PASS marker file with a security attestation.** A marker file only proves the Dockerfile path executed under a trusted configuration; it does not replace code review, test runner integrity, image signing, or provenance.

### 3.3. Choosing Based on Needs

| Criterion | CI Runs `test` Target Then `runtime` Target | Runtime Depends on `test` |
| --- | --- | --- |
| Test gate | Enforced by CI job order/status | Built into Dockerfile build graph |
| Running `docker build --target runtime` directly | Can skip tests if CI does not enforce | Must resolve test dependency first |
| Splitting multiple test types | Easy to separate lint, unit, integration jobs | Easy to gate environment-independent tests |
| With BuildKit cache | Test stage can cache hit | Test stage can cache hit |
| When tests need database/services | CI orchestration/one-off container fits better | `RUN` inside builder is generally a poor fit |
| Minimal runtime image | Easy to keep minimal | Can use small marker or bind mount from test stage without copying test framework |

## 4. Self-Contained Lab: A Small Python Service and Unit Tests

This is the **standard lab used throughout the following sections**. Create a new directory, e.g. `ci-container-tests-lab`, with this structure:

```text
ci-container-tests-lab/
├── Dockerfile
├── app.py
├── tests/
│   └── test_app.py
└── compose.yaml       # Created later in Section 8 for integration testing
```

There is no `requirements.txt` because the example uses only the **Python standard library**. To avoid junk in the build context, do not place the lab directory inside a large repository unnecessarily.

### 4.1. `app.py` — Simple HTTP Service with Separated Logic

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit


def greeting(name: str) -> str:
    clean = name.strip()
    return f"Xin chào, {clean or 'bạn'}!"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        url = urlsplit(self.path)

        if url.path == "/health":
            status, body = 200, b"ok\n"
        elif url.path == "/":
            query = parse_qs(url.query)
            name = query.get("name", [""])[0]
            status = 200
            body = (greeting(name) + "\n").encode("utf-8")
        else:
            status, body = 404, b"not-found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("HTTP service listening on 8080", flush=True)
    server.serve_forever()
```

Separating `greeting()` from the server lets unit tests verify logic without opening ports, creating an HTTP client, or starting a background process. `/health` is used for smoke/integration tests in later sections.

### 4.2. `tests/test_app.py` — Network-Independent Test Suite

```python
import unittest

from app import greeting


class GreetingTests(unittest.TestCase):
    def test_empty_name_uses_default(self):
        self.assertEqual(greeting(""), "Xin chào, bạn!")

    def test_whitespace_is_trimmed(self):
        self.assertEqual(greeting("  An  "), "Xin chào, An!")

    def test_unicode_name(self):
        self.assertEqual(greeting("Hà"), "Xin chào, Hà!")


if __name__ == "__main__":
    unittest.main()
```

This test suite requires no network, secrets, or database and writes no persistent data. It works both inside BuildKit `RUN` and inside an ephemeral container.

### 4.3. Complete Dockerfile: `test` as a Dependency of `runtime`

```dockerfile
# syntax=docker/dockerfile:1

FROM python:3.13-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /src
COPY app.py ./app.py
COPY tests/ ./tests/

FROM base AS test
RUN python -m unittest discover -s tests -p "test_*.py" -v \
    && printf 'passed\n' > /test-passed

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY --from=base /src/app.py /app/app.py

# Runtime depends on test stage: marker only exists after unit tests PASS.
# This small file is build-graph evidence, NOT a cryptographic attestation.
COPY --from=test /test-passed /app/.unit-tests-passed

USER 10001:10001
EXPOSE 8080
CMD ["python", "/app/app.py"]
```

**Key Points:**

- The `base` stage holds source and tests; the `test` stage invokes unittest.
- `&&` ensures `/test-passed` is written only after the test command exits 0. If a test fails, `RUN` fails and no new marker is created.
- The `runtime` stage uses `COPY --from=test`, forcing BuildKit to resolve the `test` dependency when building runtime; this is the intentional contrast to the anti-pattern in Section 3.
- Runtime **does not copy `tests/`** and needs no development test runner beyond standard Python.
- The runtime image carries a small public marker `.unit-tests-passed` containing no secrets; if you want to omit the marker entirely, you can bind the build graph using a BuildKit bind mount from the test stage instead of `COPY`.
- `USER 10001:10001` illustrates non-root execution; HTTP port 8080 requires no privileged bind capability. Real production images must pin the base digest and review filesystem permissions.

### 4.4. Build Only the `test` Stage

In the lab directory:

```bash
docker context show
docker buildx ls

# Build up to the test stage; RUN unittest must PASS or hit valid cache.
docker buildx build \
  --target test \
  --progress=plain \
  -t ci-test-demo:test \
  --load .
```

BuildKit prints unittest output when the step executes. Expect **3 tests PASS**. With a selected builder that does not auto-load images, `--load` places the `ci-test-demo:test` tag in the local Docker Engine; this is **not required for `RUN unittest` to execute**, but is useful if you want to inspect the test stage image as a temporary artifact. Depending on the backend, multi-platform images have limitations with `--load`.

### 4.5. Build `runtime`: The Dockerfile Test Gate Still Holds

```bash
docker buildx build \
  --target runtime \
  --progress=plain \
  -t ci-test-demo:runtime \
  --load .

docker image inspect ci-test-demo:runtime --format '{{.Id}}'
docker run --rm --entrypoint cat ci-test-demo:runtime \
  /app/.unit-tests-passed
```

Expect the image to contain the `passed` marker; the runtime image contains only `app.py` and the marker in `/app`, **without the lab's `tests` directory**. Because the `test` stage ran in the previous build, BuildKit may report `CACHED`; this is not evidence that the pipeline "skipped" the test stage, but rather that cache was reused when inputs matched.

### 4.6. Intentionally Fail a Test to Observe the Build Gate

On **the lab copy** (never edit production source code), change the assertion in `test_whitespace_is_trimmed` to an incorrect value, for example:

```python
# Temporarily edit one line in the lab's tests/test_app.py:
self.assertEqual(greeting("  An  "), "Intentional failure")
```

Then:

```bash
# Command is expected to return non-zero; no new runtime image is produced.
docker buildx build \
  --target runtime \
  --progress=plain \
  -t ci-test-demo:runtime \
  --load .
```

Observe `AssertionError`, `FAILED`, and build failure in the logs. **Do not assume the old image disappeared**: if tag `ci-test-demo:runtime` already existed from an earlier PASS build, Docker may retain the old image. The pipeline must **stop and neither push nor deploy** when the build command exits non-zero; never reuse an old tag as if it had just passed testing.

Restore the correct assertion before subsequent labs. Because `tests/test_app.py` actually changed, the test step's cache must be re-evaluated based on the `COPY tests/` input.

## 5. Build Cache: When Do Tests Re-Run, and When Do They Not?

BuildKit cache is a speedup feature. If source content, tests, base image, and inputs affecting the `RUN` step are unchanged, a second build **may reuse the prior PASS test result** without executing unittest again.

| Change | Re-Runs Test Stage? | Explanation |
| --- | --- | --- |
| Edit `app.py` | Usually yes | Base's `COPY app.py` input changed |
| Edit `tests/test_app.py` | Usually yes | `COPY tests/` changed |
| Change system clock only | Not necessarily | Clock is not part of the cache key by default |
| `touch` without changing file content | Not necessarily | `mtime` is not a checksum input for `COPY` |
| Test calls external HTTP endpoint that changed | Not guaranteed | External responses are not declared inputs |
| Change BuildKit secret value | Not guaranteed | Secret mount content does not participate in cache checksum |
| Change lockfile at expected path/context | Yes, if an actual stage input | Rebuilds dependency and test graph accordingly |
| CI switches to a different Buildx builder | Possible cache miss | Cache is managed per builder/backend |

**Seeing `CACHED` does not mean testing is invalid.** For unit tests with no external data dependencies, a cached PASS can be valid. For integration tests depending on external systems or latest state, tests should generally run in an **ephemeral container after build**, where per-run execution is easier to control.

### 5.1. Force Re-Running a Stage to Verify

```bash
# Bypass cache specifically for the stage named test.
docker buildx build \
  --no-cache-filter test \
  --target runtime \
  --progress=plain \
  -t ci-test-demo:runtime \
  --load .
```

`--no-cache-filter test` applies only to the named stage specified, while parts that do not need invalidation can still reuse cache. This is narrower than `--no-cache` for the whole build, and **completely different from clearing builder cache** with `docker builder prune` or `docker buildx prune`.

### 5.2. Properly Interpreting "Tests Ran"

In CI reports, distinguish:

- **Executed PASS:** the test step executed and returned 0 during this build.
- **Cache-reused PASS:** BuildKit reused output from a step with a matching cache key.
- **Not in graph:** the runtime target does not depend on the test stage; the test stage was not requested.
- **Suppressed failure:** tests actually failed, yet the pipeline ignored the exit code or used `|| true`.

If policy requires integration tests **to execute on every commit**, do not bury them in a cacheable `RUN` and assume they re-ran. Use a mandatory CI job/one-off container or selective policy-based invalidation.

## 6. Approach B — Testing with an Ephemeral Container from Source Code

Instead of embedding all tests in the Dockerfile, CI can run a container with the runtime/test toolchain, bind-mount source **read-only**, and remove the container automatically when the command exits.

```bash
# Run in the lab directory, Bash on Linux/macOS/WSL.
# Do not mount Docker socket; do not use production data/credentials.
docker run --rm \
  --network none \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 128 \
  --memory 256m \
  -e PYTHONDONTWRITEBYTECODE=1 \
  --mount "type=bind,source=$(pwd),target=/src,readonly" \
  -w /src \
  python:3.13-slim \
  python -m unittest discover -s tests -p "test_*.py" -v
```

**Purpose of each flag:**

- `--rm`: automatically deletes the one-off container when the process exits; does not delete host source.
- `--network none`: tests logic needing no network, reducing dependencies and attack surface.
- `--mount ... readonly`: container reads source in the lab directory and cannot modify source through that mount.
- `--read-only` + `--tmpfs /tmp`: prevents arbitrary writes to root filesystem while providing a dedicated scratch space.
- `--user 10001:10001`, `--cap-drop ALL`, `no-new-privileges`: reduces privileges for the test process.
- `--memory` and `--pids-limit`: constrains resources if supported by kernel/daemon.

**Important limitation:** The container still shares the Docker host/VM kernel and is **not a strong malware sandbox**. Never run untrusted code with production credentials or on a highly privileged shared daemon just because `--rm` is set. Read-only mounts depend on host read permissions; developers can accidentally leave secrets in the source tree. With remote Docker, the bind source path resolves **on the daemon host**, not on the controlling laptop; select the right Docker context.

### 6.1. How Test Commands Return Exit Codes

Per Docker CLI semantics, `docker run` runs a foreground container and normally returns the exit status of the containerized process (special codes 125/126/127 reflect Docker CLI/runtime/command-not-found errors). For unittest:

| Situation | Expected Exit Status | CI Decision |
| --- | --- | --- |
| All assertions PASS | `0` | Allow next step |
| Assertion/import error in Python unittest | Non-zero (usually 1) | Fail job |
| Image/daemon/command fails to start | Non-zero (e.g., 125/126/127) | Fail job and classify as infrastructure/config |
| Container OOM/time limit hit | Non-zero or runner timeout | Fail job, preserve diagnostic evidence |

CI is trustworthy only when it **does not accidentally swallow error codes**. Bash example:

```bash
set -euo pipefail

docker run --rm \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$(pwd):/src:ro" -w /src \
  python:3.13-slim \
  python -m unittest discover -s tests -p "test_*.py" -v

echo "Test passed; may proceed to the next CI gate."
```

If tests fail, Bash stops before `echo` because of `set -e`. **Never** write `docker run ... || true`, `exit 0` in a test script, or add `continue-on-error: true` to a mandatory gate.

### 6.2. `--rm` Containers Do Not Automatically Clean Up All Other Resources

`docker run --rm` removes the container object and its anonymous volumes per Docker's exit semantics, but **does not automatically remove** named volumes, bind-mounted directories, images, separate networks, or external resources created by tests. If tests wrote data to a named volume or DB service, that data can remain after the test container disappears.

To preserve logs on failure, CI must collect stdout/stderr/reports **before the container is deleted**; do not rely on running `docker logs` against a container already removed by `--rm`.

## 7. Testing the Actual Runtime Image, Not Just Source

Testing `python:3.13-slim` with bind-mounted source proves source compatibility with Python, but **does not guarantee** the runtime image has the right files, working directory, non-root permissions, dependencies, entrypoint, or port.

After building `ci-test-demo:runtime`, run a quick check directly from that image:

```bash
docker run --rm \
  --network none \
  --entrypoint python \
  ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("  An  ") == "Xin chào, An!"'
```

This overrides the entrypoint to run a quick assertion inside the **runtime image**. The image built in Section 4 has `/app/app.py` and `WORKDIR /app`, so `import app` works. If code/permissions/runtime are missing, the process returns non-zero.

**Limitation:** `--entrypoint python` bypasses the service's startup `CMD/ENTRYPOINT`; thus this is **not yet a real startup/port test**. Add an HTTP smoke test from another container or a client on the appropriate network, as in Section 8.

### 7.1. Testing the Exact Artifact That Will Be Pushed

If you test tag `ci-test-demo:runtime` and then **rebuild** with a different Dockerfile, different build args, or a newer mutable base image when pushing, the final artifact may differ from what was tested.

Safe flow:

1. Build the image **once** with controlled source revision/base/dependencies.
2. Run tests against that artifact's **image ID or digest**.
3. Scan/SBOM/provenance and push/promote the **exact verified artifact**.
4. Deploy by **immutable digest**, never relying on a tag that can move.
5. Verify the target environment container runs the matching image/digest.

With multi-platform Buildx, the image index and per-platform manifests differ; testing a `linux/amd64` runtime **does not prove** the `linux/arm64` binary has been executed and tested. Design a test matrix matching target platforms.

## 8. Realistic HTTP Testing with a Docker Compose One-Off Service

**Goal:** Start `app` from the built runtime image, wait for its healthcheck to pass, and run a **one-off** `smoke` service to send HTTP requests over the Docker network. These tests do not need to publish the app container's port to the host, avoiding port 8080 collisions on CI runners.

### 8.1. `compose.yaml` in the Same Lab Directory

```yaml
services:
  app:
    build:
      context: .
      target: runtime
    image: ci-test-demo:runtime
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 5s

  smoke:
    image: python:3.13-slim
    profiles: ["test"]
    depends_on:
      app:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        import urllib.request
        cases = [
            ("/health", "ok"),
            ("/?name=An", "Xin chào, An!"),
        ]
        for path, expected in cases:
            with urllib.request.urlopen("http://app:8080" + path, timeout=3) as response:
                body = response.read().decode("utf-8").strip()
                assert response.status == 200, (path, response.status)
                assert body == expected, (path, body, expected)
        print("SMOKE_TEST_PASS")
```

**Model Analysis:**

- `app` builds the `runtime` stage; the runtime Dockerfile depends on the test stage, so unit tests are also a build gate.
- The healthcheck runs **inside the app container** against its own `localhost`; no host port publishing is required.
- `smoke` is a test-only service; `profiles: ["test"]` prevents it from starting during normal `docker compose up` when the profile is disabled.
- `depends_on: condition: service_healthy` tells Compose to wait for `app`'s healthcheck before running `smoke`. This proves minimal endpoint readiness; it does not prove every business dependency is healthy.
- The one-off test container calls `http://app:8080` via **service name DNS** on the Compose network, not the test container's `localhost`.
- The Python script raises `assert` non-zero on a bad response. Under Python `-O` optimization, `assert` can be stripped; the lab uses default Python. In real projects, use a test runner/explicit checks instead of unconditional assertions in production code.

### 8.2. Validate the Model and Run on the Exact Lab Project

```bash
docker compose -p ci-test-lab config

# Build runtime stage; if unit tests fail, build halts.
docker compose -p ci-test-lab build app

# Start app and wait for healthcheck within the lab service scope.
docker compose -p ci-test-lab up -d app
docker compose -p ci-test-lab ps

# One-off test; returns Python's exit code and removes test container when done.
docker compose -p ci-test-lab run --rm -T smoke
```

Expect `SMOKE_TEST_PASS` and exit code 0. `docker compose run --rm -T smoke` starts a new container from the service configuration and deletes it upon completion. Because `smoke` has a dependency, Compose ensures the dependency per `depends_on` semantics; starting `app` explicitly beforehand lets learners inspect logs/health.

**Do not use `docker compose exec app` as a full replacement:** `exec` runs an extra process inside the **existing app container**, whereas `run` creates a **new** container using the service config. For a test suite that modifies the filesystem, isolation and cleanup differ.

### 8.3. When Tests Fail, CI Must Fail

Change the expected value from `Xin chào, An!` to a wrong string in the **lab's `compose.yaml`**, then run:

```bash
# Expected non-zero exit; CI must halt release steps.
docker compose -p ci-test-lab run --rm -T smoke
```

You will see a traceback or assertion failure instead of `SMOKE_TEST_PASS`. Restore the right expected value and rerun. **Do not modify the real service** and do not use `docker compose run -d` when the pipeline needs to inspect the exit code: detached mode returns after starting the container rather than waiting for the test process to finish as intended.

### 8.4. Key Differences of `docker compose run`

| Option | Behavior | When to Use |
| --- | --- | --- |
| `run SERVICE COMMAND` | Creates one-off container; COMMAND overrides service **command** | Tests/maintenance jobs |
| `--rm` | Removes one-off container on exit, overriding matching restart policy | CI tests that do not need to keep the container |
| `-T` | Disables pseudo-TTY allocation | Non-interactive CI, clean logs |
| `--no-deps` | Does not automatically start linked/dependent services | Standalone unit tests or pre-started unchanged deps |
| `--service-ports` | Publishes ports declared on the service | Only when tests must access via host port |
| `-p/--publish` | Publishes specific ports for the one-off container | Testing from host with explicit mapping |
| `--build` | Builds image before running | Avoiding stale images during tests |
| `--entrypoint` | Overrides entrypoint | Running a tool/test runner different from service entrypoint |
| `-e/--env` | Supplies runtime env to one-off container | Non-sensitive test config; secrets need proper handling |

By default, `docker compose run` **does not publish service ports** to avoid conflicting with an already running app container. On the Compose network, `smoke` can still reach `app:8080` directly if networking permits; `-p 8080:8080` is unnecessary.

### 8.5. Clean Up Only Lab Resources

```bash
# Stop/remove app and network created by the lab project.
docker compose -p ci-test-lab down

# Remove lab images only if no service/container references them.
docker image rm ci-test-demo:runtime ci-test-demo:test
```

There is no database volume in this example. **Never run `down -v` out of habit**; in real projects that flag can delete volumes holding data to keep. If a runner is canceled mid-run, run cleanup in `finally`/`if: always()` with a unique per-job project name to avoid colliding with other jobs.

## 9. When to Use `docker compose run`, `exec`, and `up`?

All of these commands can run a command inside a container, but their **effects differ**:

| Command | Creates New Container? | Uses Running Container? | Best For |
| --- | --- | --- | --- |
| `docker run --rm IMAGE CMD` | **Yes**, a standalone container | No | Unit/smoke tests not needing Compose topology |
| `docker compose run --rm SERVICE CMD` | **Yes**, one-off container from service config | No (except dependencies may be started) | Unit/integration tests, controlled migrations |
| `docker compose exec -T SERVICE CMD` | No, new process in existing container | **Yes** | Read-only diagnostics, health/maintenance commands |
| `docker compose up -d SERVICE` | Creates/recreates service containers as needed | Runs modeled services | Preparing dependencies for integration tests |
| `docker compose up --abort-on-container-exit --exit-code-from TEST` | Creates modeled service containers | Manages lifecycle of a group of test services | Service-style test job in Compose; easy exit code capture |

**Never run destructive integration tests inside a production service container using `exec`.** If tests create tables, alter config, or modify the filesystem, they can impact live runtime data. Use isolated test databases/queues/namespaces and scoped credentials.

### 9.1. Test Commands and `ENTRYPOINT` Can Interact Unexpectedly

`docker compose run SERVICE COMMAND` overrides the service's **command**, not by default its **entrypoint**. If an image has:

```dockerfile
ENTRYPOINT ["python", "/app/app.py"]
CMD ["--port", "8080"]
```

then `docker compose run app python -m unittest` will not necessarily run the Python test suite as intended: the command is passed to the existing entrypoint, e.g., as arguments to `app.py`. You need a separate `tests` service with its own command/entrypoint, or:

```bash
# Example only for images that actually contain the test suite module.
docker compose -p PROJECT run --rm -T \
  --entrypoint python app \
  -m unittest discover -s tests -p "test_*.py" -v
```

**However, a minimal runtime image does not necessarily contain `tests/`.** If unit tests exist only in the build stage, run the `test` target or a separate test image; do not expect changing the entrypoint to materialize files absent from the image.

### 9.2. Using `up --exit-code-from` for Test-as-a-Service

In an isolated test pipeline, a `tests` service can run to completion and return its exit code. Docker Compose supports:

```text
# Illustration. Use only when the Compose file actually defines a tests service.
docker compose -p unique-ci-project up \
  --build \
  --abort-on-container-exit \
  --exit-code-from tests \
  tests
```

`--exit-code-from tests` makes Compose return the exit status of the `tests` service per CLI semantics, while stopping remaining containers when one exits. Depending on service structure, ensure **`tests` is indeed the service exiting with the status to check**, and no background/test process returns 0 before assertions finish.

For the lab in Section 8, `docker compose run --rm -T smoke` is simpler and avoids confusion over multi-service abort conditions.

## 10. Tests Requiring a Database, Queue, or Auxiliary API: Isolated Design

When an application needs PostgreSQL, Redis, or a queue for integration tests, use a Compose project **dedicated to that CI job**:

```mermaid
flowchart TD
    RUNNER["CI runner / dedicated project"] --> API["API container<br/>image under test"]
    RUNNER --> TEST["One-off test runner<br/>exit 0/nonzero"]
    DB["Test database<br/>schema + fixture data"] --> API
    DB --> TEST
    QUEUE["Test queue/cache"] --> API
    TEST -->|HTTP/service DNS| API
    TEST --> REPORT["Secret-scrubbed JUnit/log/report"]
    API --> CLEAN["docker compose down<br/>by project name"]
    DB --> CLEAN
    TEST --> CLEAN
```

Safety conditions:

1. **Assign a unique project name per CI job**; if a shared runner runs two pull requests concurrently, use non-colliding build/run IDs rather than a static `ci-test-lab` in production CI.
2. **Never reuse production database volumes**. Tests use an ephemeral database or dedicated datastore with synthetic fixtures containing no real PII/secrets.
3. **Use an internal Compose network**. The test runner calls `db:5432` and `api:8080`; avoid publishing the database port to the host unless an external client requires it.
4. **Wait for service readiness, not just container running state.** Use `depends_on: condition: service_healthy` or bounded retries with timeout; `depends_on` does not guarantee database migrations finished unless the healthcheck checks it.
5. **Bound retries and timeouts.** A test that hangs forever yields no trustworthy pipeline signal even if it never fails.
6. **Collect logs/reports before cleanup**, stripping tokens and sensitive data. Clean up job-scoped containers/networks when the job completes.
7. **Verify dependency isolation:** test code must not fall back to connecting to a production endpoint when an environment variable/connection string is empty.

### 10.1. Why `sleep 10` Is Not a Readiness Check

```bash
# FRAGILE, not recommended as a readiness gate.
sleep 10
docker compose -p PROJECT run --rm -T integration-tests
```

On a fast runner, the service might be ready in 1 second and CI wastes time waiting; on a slow runner or cold image pull, 10 seconds is not enough. Replace with a proper healthcheck plus bounded timeout and explicit failure:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: ci_db
      POSTGRES_USER: ci_user
      POSTGRES_PASSWORD: ci_demo_only_not_secret
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U ci_user -d ci_db"]
      interval: 3s
      timeout: 2s
      retries: 12

  integration-tests:
    image: example/test-runner:review-only
    depends_on:
      db:
        condition: service_healthy
    environment:
      DB_HOST: db
      DB_NAME: ci_db
```

This is a **model template**: `example/test-runner:review-only` is not a runnable image; replace it with the project's actual test runner. The password value is **for demo illustration only, not a real credential**; when tests use real/cloud sensitive data, inject secrets from a secret manager. To prevent persistent accumulation, use isolated projects/networks and proper storage/cleanup policies.

### 10.2. Test Container Exits While the Database Keeps Running

The one-off test container is removed by `--rm`, but dependency containers started by Compose may **continue running**. Run `docker compose -p PROJECT down` or job-scoped CI cleanup after collecting logs.

**Do not share the same project name across unit tests and a teammate's dev stack**, as `down` would tear down their services in that project. Also avoid blindly forcing `down -v` in environments holding persistent databases; for ephemeral test projects, remove volumes only when the owner confirms all data is disposable.

## 11. Sample GitHub Actions CI Job: Build Gate + Smoke Gate

The example below applies to the **exact Python lab files from Section 4 and Compose file from Section 8**, running on a GitHub-hosted Ubuntu runner. It performs no registry login, no image push, no deploy, and **uses no credentials**; therefore it can serve as a pull-request test template once the organization verifies the runner trust model.

Create the workflow, e.g., `.github/workflows/container-tests.yml` in the **learner's repository**:

```yaml
name: Container tests

on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    timeout-minutes: 20
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v4

      - name: Build runtime (Dockerfile test stage is a dependency)
        run: |
          docker buildx build \
            --target runtime \
            --load \
            --progress=plain \
            -t ci-test-demo:ci .

      - name: Test the built runtime image
        run: |
          docker run --rm --network none \
            --entrypoint python ci-test-demo:ci \
            -c 'from app import greeting; assert greeting("  An  ") == "Xin chào, An!"'

      - name: Build and start Compose app
        run: |
          docker compose -p ci-example build app
          docker compose -p ci-example up -d app

      - name: Run ephemeral HTTP smoke checks
        run: docker compose -p ci-example run --rm -T smoke

      - name: Application diagnostics on failure
        if: failure()
        run: |
          docker compose -p ci-example ps -a || true
          docker compose -p ci-example logs --no-color --tail=100 app || true

      - name: Cleanup test project
        if: always()
        run: docker compose -p ci-example down
```

**Notes for real deployment:**

- Action tags (`checkout@v4`, `setup-buildx-action@v4`) are version examples; organizations should **pin commit SHAs** of actions per security policy and verify compatibility at time of use.
- Buildx is configured upfront; `--load` makes the runtime image available in the runner's Docker Engine for `docker run`. Compose then builds the same source and tag for the lab; in production CI, explicitly track **artifact IDs** to avoid "test image A, publish image B".
- A non-zero test step fails the job; normal subsequent steps do not run. Diagnostics/cleanup under `if: failure()`/`if: always()` still run.
- Use `|| true` **only in optional diagnostic collection steps**, never on test gate steps.
- GitHub-hosted runners are typically ephemeral, but if switching to a **self-hosted/shared runner**, use **per-job unique** project names and tags instead of a static `ci-example` for concurrent jobs, and isolate the Docker daemon and data. For example, in GitHub Actions Bash you can set `CI_TAG="ci-test-demo:${GITHUB_SHA}-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"` and `CI_PROJECT="ci-${GITHUB_RUN_ID}-${GITHUB_RUN_ATTEMPT}"`, then use them **consistently** across every build/Compose/cleanup command in that job.
- This workflow **does not push/deploy**. Release should be a separate workflow/job running only on a trusted branch or after approval, using the **exact image digest that passed tests** along with provenance/scan/signatures per policy.
- Shell commands are written for Linux runner Bash; switching to PowerShell/Windows containers requires adjusting syntax and evaluating platform differences.

### 11.1. How Must a Failing Gate Block Release?

```mermaid
flowchart TD
    CHECKOUT["Checkout commit SHA"] --> BUNIT["Build runtime<br/>test stage dependency"]
    BUNIT -->|nonzero| FAIL["FAIL job<br/>no push/deploy"]
    BUNIT -->|0| BSMOKE["Container runtime smoke"]
    BSMOKE -->|nonzero| FAIL
    BSMOKE -->|0| INTEG["Compose integration smoke"]
    INTEG -->|nonzero| FAIL
    INTEG -->|0| SCAN["Scan/SBOM/provenance<br/>policy gate"]
    SCAN -->|PASS + trusted approval| SHIP["Push/promote digest<br/>deploy with rollback"]
    SCAN -->|FAIL| FAIL
    FAIL --> CLEAN["Gather logs + cleanup"]
```

A downstream job depending on the test job can declare `needs: test`; when `test` fails, the release job is not triggered by default. Still, **pipeline configuration must be reviewed**: misusing `always()`, `continue-on-error`, or improper retry logic can silently bypass the release gate.

### 11.2. Never Give Production Secrets to PR Tests

A build stage or test runner reading source/scripts from an unapproved pull request can execute arbitrary contributor code. Therefore:

1. PR tests use public dependencies or **dummy/strictly scoped** credentials—never deploy tokens, cloud production keys, or a rootful Docker daemon socket.
2. Grant short-lived read-only credentials for fetching private dependencies only to **trusted jobs** past approval, with minimal scope.
3. If BuildKit needs a secret during `RUN`, use `--secret`/`RUN --mount=type=secret`, never `ARG`/`ENV`; **RUN code can still exfiltrate secrets** if untrusted.
4. Keep release/signing credentials out of build/test jobs running untrusted source; provide them only to the release job in a separate trust boundary.
5. Cache read/write access and runner hosts are also sensitive assets: do not allow PRs to overwrite caches imported by protected branches/releases without policy controls.

## 12. Java/Maven, Node/npm, and Go: Applying the Test Stage Pattern to Real Projects

### 12.1. Java/Maven: Test During Build, Runtime Needs Only the JAR

Template assuming the project already has Maven Wrapper, `pom.xml`, `.mvn`, and valid source/tests:

```dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jdk-jammy AS build-base
WORKDIR /src
COPY .mvn/ .mvn/
COPY mvnw pom.xml ./
RUN chmod +x mvnw
COPY src/ src/

FROM build-base AS test
RUN ./mvnw -B test
RUN printf 'passed\n' > /test-passed

FROM build-base AS package
RUN ./mvnw -B -DskipTests package

FROM eclipse-temurin:21-jre-jammy AS runtime
WORKDIR /app
COPY --from=package /src/target/app.jar /app/app.jar
# Runtime must depend on the test stage.
COPY --from=test /test-passed /app/.unit-tests-passed
USER 10001:10001
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

**Important conditions:** `target/app.jar` is an illustrative name; real projects may produce a differently named JAR, a Spring Boot executable JAR, or multiple modules. Avoid running `test` in a separate stage while building `package` independently of `test` and assuming runtime is gated. This template uses a marker to enforce stage dependency. In a real project, you might run `mvn verify` in a build-test stage, produce the tested artifact, and `COPY` only from that stage to runtime to avoid compiling twice.

**Never use `-DskipTests` for release unless another mandatory test gate covers it.** With Maven, skipping test compilation versus execution has distinct semantics (`-DskipTests` and `-Dmaven.test.skip=true` are not identical); understand your plugins and actual CI reports.

### 12.2. Node/npm: Lockfiles and Lifecycle Scripts

```dockerfile
# syntax=docker/dockerfile:1
FROM node:22-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM deps AS test
COPY src/ ./src/
COPY tests/ ./tests/
RUN npm test

FROM test AS build
RUN npm run build

# Runtime stage must take artifacts from the tested stage.
FROM node:22-alpine AS runtime
WORKDIR /app
COPY --from=build /app/dist /app/dist
CMD ["node", "/app/dist/main.js"]
```

This is a **sketch**: `package.json` must define `test` and `build` scripts, `dist/main.js` must exist, and any runtime `node_modules` needed if not bundled must be copied properly—otherwise the image will fail startup despite passing unit tests. `npm ci` runs package lifecycle scripts, so **never run untrusted dependencies alongside secrets or privileged runners**.

### 12.3. Go: Unit Tests Before the Runtime Binary

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26 AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN go mod download
COPY . .
RUN go test ./...
RUN CGO_ENABLED=0 go build -o /out/app ./cmd/app

FROM scratch AS runtime
COPY --from=build /out/app /app
USER 65532:65532
ENTRYPOINT ["/app"]
```

**This is not a self-contained lab**: the project must have its module, `./cmd/app`, and valid imports. On `scratch`, binaries needing dynamic libraries, CA certificates, or timezone data can fail; `CGO_ENABLED=0` is one step toward a static binary, not a guarantee for every runtime need. Testing the final image in an ephemeral container remains necessary.

### 12.4. Why Build-Stage Tests Are Not Enough

The Java/Node/Go examples above can pass unit tests yet fail at runtime due to missing:

- Native libraries, CA certificates, timezone/locale, fonts, or executable dependencies.
- Non-root permissions on files/directories.
- Environment variables, port bindings, and volume permissions.
- DNS and network reachability to dependencies.
- Matching target platform and CPU architecture when cross-building.

Therefore, add a **real smoke test of the runtime image** before publishing/promoting, especially for multi-stage, distroless, or `scratch` images.

## 13. Time Limits, Resource Limits, and Test Repeatability

A pipeline whose "tests started" but never finish is also a broken pipeline. Define timeouts and resource budgets for the **BuildKit test stage**, **one-off containers**, and the **CI job**.

| Risk | Symptom | Defense |
| --- | --- | --- |
| Hanging integration test | Job runs indefinitely when DB/HTTP stops responding | Per-request timeout + overall job deadline |
| Insufficient RAM | Process OOMs, exit 137, or container/task killed | Appropriate memory budget; log OOM state |
| Insufficient CPU/worker threads | Slow/flaky tests on shared runners | Right-sized CPU limits/reservations and controlled parallelism |
| Shared test database | Tests interfere with each other, leftover data from prior jobs | Per-project/job isolation + fixture reset |
| Clock/timezone dependence | Passes locally, fails in CI | Clock abstraction, explicit timezone, fixed test timestamps |
| Random seed | Flaky tests | Recordable seed, deterministic fixtures |
| Public Internet dependency | External registry/API outages, rate limits | Stubs/mocks for unit tests, dedicated integration sandbox |
| Arch/platform mismatch | Passes on amd64, fails on arm64 | Test matrix across target platforms |
| Artifact using mutable tag | Tests image A, deploys image B | Pin digest and promote the verified artifact |
| Unexpected cache reuse | `RUN` test does not re-execute | Check for `CACHED`; perform fresh validation in ephemeral container |

### 13.1. Resource Limits on Ephemeral Containers

```bash
# Example testing runtime image with restricted privileges/resources.
docker run --rm \
  --network none \
  --memory 256m \
  --cpus 1 \
  --pids-limit 128 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --entrypoint python \
  ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("") == "Xin chào, bạn!"'
```

These limits are **small lab values**. For a Java build or multi-threaded integration suite, blindly applying `256m` can trigger false OOM failures and flaky CI. Separate test resource limits from production configs while still validating the app within an appropriate budget.

### 13.2. Timeouts and Exit Codes Must Be Designed Together

In CI:

```bash
set -euo pipefail

# Runs on Linux runners with GNU coreutils timeout.
timeout 60s docker run --rm \
  --network none \
  --entrypoint python ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("CI") == "Xin chào, CI!"'
```

With GNU `timeout`, timing out typically exits 124 (or another status depending on signal options); on macOS/PowerShell use the corresponding tool/CI timeout. When a timeout interrupts the **client CLI**, a long-running workload container may need separate cleanup if it does not receive/handle the signal as expected; assign unique container names/IDs and manage their lifecycle.

CI should combine **job-level timeouts** with **request-level timeouts** instead of relying on fixed `sleep` calls.

## 14. Exit Status, Logs, and Test Reports: Evidence-Based PASS Criteria

**Three distinct information sources:**

1. **Exit code:** machine-checkable condition for pass/fail gates.
2. **Stdout/stderr:** aids investigation when assertions fail, image pulls fail, or services are not ready.
3. **Test report/artifact:** JUnit XML, coverage, traces, or screenshots for history/analytics, requiring sensitive-data and retention management.

### 14.1. Never Swallow Non-Zero in a Shell Pipeline

```bash
# AVOID: without pipefail, status may come from tee instead of the test.
docker run --rm IMAGE test-command 2>&1 | tee test.log

# Safer Bash for CI:
set -o pipefail
docker run --rm IMAGE test-command 2>&1 | tee test.log
```

`IMAGE test-command` is illustrative syntax and will not run without a matching test image. In shells without `pipefail`, capture output via native CI logging or collect and check the source process's exit code directly. Never put `|| true` on a test gate.

### 14.2. Saving Reports After a `--rm` Container Exits

A test runner can write reports to a **dedicated CI-managed bind mount path**, for example:

```bash
# Illustrative only; CI creates ./test-results with valid permissions beforehand.
docker run --rm \
  --mount "type=bind,source=$(pwd)/test-results,target=/reports" \
  test-runner:local \
  test-command --report /reports/results.xml
```

This assumes `test-runner:local` supports `--report`; it is not runnable directly with stdlib unittest. `--rm` only deletes the container; report files on the bind mount **remain on the host** for CI artifact upload.

With untrusted code, a writable bind mount grants write access to a host path on the runner: mount only a **dedicated reports directory containing no secrets**, with clear ownership/permissions and retention.

### 14.3. Passing Tests Do Not Mean Log Data Is Safe to Publish

Stack traces, request/response bodies, environment dumps, configuration paths, tokens, and database fixtures can leak into test logs. Limit log verbosity, mask secrets, control access and retention, and never post raw `docker inspect` output with full environment variables on a public PR comment. For failure diagnostics, collect only the necessary fields/log lines.

## 15. Common Pitfalls When Running Tests in Docker CI

| Symptom | Common Cause | How to Verify and Fix |
| --- | --- | --- |
| `docker build --target runtime` PASSes even when unit tests fail | Test stage is independent; runtime does not depend on it | Inspect `FROM/COPY --from` graph or enforce mandatory CI test job |
| Tests were modified yet build log shows `CACHED` | Cache key unchanged, wrong build context, or test files not COPYed | Check `--progress=plain`, `.dockerignore`, try `--no-cache-filter test` |
| Docker `RUN` fails yet pipeline continues | Script `|| true`, missing `set -e`, CI `continue-on-error` | Inspect exit status and gate dependencies |
| Building `test` target PASSes yet runtime image fails | Missing runtime deps/config, non-root permissions, wrong entrypoint/port | Smoke-test actual runtime image, read logs |
| `docker run` cannot find local image | Buildx builder did not export image to local store | Use `--load` or `--push` appropriately, inspect image |
| HTTP test from another container to `localhost:8080` fails | Localhost is the test container, not the app container | Call `http://app:8080` on the Compose network |
| `compose run` does not publish ports | Default behavior to prevent port collisions | Publishing is unnecessary when containers share a network; use `--service-ports` only if required |
| `compose run app test` starts server instead of test | ENTRYPOINT is not overridden by COMMAND | Use `--entrypoint` or a dedicated test service |
| `compose run --no-deps` cannot reach DB | Skipped startup dependencies | Use only for standalone tests or externally managed deps |
| Service is Running yet test connection fails | Startup not ready or misconfigured healthcheck | Use `service_healthy`, retries/timeouts, and logs |
| Unit tests PASS locally, CI hits Permission denied | Non-root user cannot read source/bind path or write read-only rootfs | Check ownership, tmpfs/writable report path |
| Tests exit non-zero yet job PASSes | `tee`/pipeline masks status, script ignores error | Enable `set -o pipefail`, verify status |
| Build finishes yet result report vanishes | Container used `--rm` and report lived only in writable layer | Configure test reporter to write to dedicated bind mount/CI artifact path |
| Two CI jobs corrupt each other's data | Shared Compose project/network/DB volumes | Use per-job unique project names and datasets |
| DB tests leave state behind after job | `--rm` deletes only the test container, not the DB service | Run project cleanup; follow approved volume policy |
| Node/JVM/Go build OOMs | Memory cap too low or parallelism too high | Inspect OOM/exit status, tune CI resources |
| Tested image has wrong platform | Tested only amd64, released arm64 too | Run per-platform test matrix, check manifest/digest |
| Token/credential leaked in test log | Code prints env/HTTP headers, debug enabled, public CI artifacts | Rotate secrets, disable sensitive logging, review trust boundary |
| Image pushed despite test failure | Release job does not depend on test job or `always` condition misused | Block release via workflow dependency/policy |
| `docker compose down` removes another team's service | Same project name on a shared daemon | Unique project names, context check, owner review |

### 15.1. Low-Impact Triage Playbook

```mermaid
flowchart TD
    A["CI test failed"] --> B{"Build stage or<br/>one-off container?"}
    B -->|"Build stage"| C["Read BuildKit RUN step,<br/>test output, stage graph"]
    B -->|"One-off"| D["Read exit code and logs,<br/>runtime image ID"]
    C --> E{"Did test actually run or CACHED?"}
    E -->|"CACHED"| F["Check source/context,<br/>test inputs; narrow invalidation"]
    E -->|"Executed"| G["Fix assertion/code/<br/>deps; never ignore failure"]
    D --> H{"Did test process run right<br/>image, network?"}
    H -->|"No"| I["Fix entrypoint, --load,<br/>service DNS, readiness"]
    H -->|"Yes"| J["Fix app/test fixture,<br/>timeouts/resources"]
    F --> K["Rebuild + retest<br/>exact source revision"]
    G --> K
    I --> K
    J --> K
    K --> L["Record evidence, cleanup,<br/>promote only on PASS"]
```

Never fix an error by wiping all caches/volumes or enabling `--privileged`. Gather evidence from **the step, image ID, exit code, namespace/network, service health, and logs**, then fix the exact layer at fault.

## 16. Supply-Chain Security and Privileges for Docker Tests

Docker testing **executes code**: Dockerfile `RUN`, package install scripts, test runners, and image entrypoints are all surfaces capable of running untrusted code. Understand the trust boundaries:

| Asset | Risk | Recommendation |
| --- | --- | --- |
| Rootful Docker socket/daemon | Process with broad API access can create privileged mounts/containers | Do not mount socket into test containers; use isolated runners |
| CI cloud credentials | Modified test code can exfiltrate them | Withhold from unapproved PRs; use short-lived OIDC/credentials |
| Registry write credentials | Test job could push/overwrite images/tags | Separate test and release jobs; pull-only when only reading |
| Build cache export | Cache contains private artifacts and can affect supply-chain integrity | Scope by trusted branches/tenants, ACLs, and retention |
| Runner filesystem | Writable bind mounts can be modified by tests | Read-only source, dedicated reports dir, ephemeral workspace |
| Host networking/devices | Unnecessarily expands test privileges | Do not use `--network host`, `--privileged`, or host devices for routine tests |
| Sensitive fixtures | Test logs/dumps could expose real data | Use synthetic datasets and scrub outputs |
| Public image tags | Mutable tags can swap artifacts after testing | Pin digests, record SBOM/provenance/signatures |

### 16.1. Build-Stage Tests Do Not Automatically Handle Secrets Safely

If the `test` stage needs private dependencies, use **BuildKit secret/SSH mounts only in the required step**—never place tokens in `ARG`, `ENV`, `COPY`, or shell traces. However, **a `RUN` given a secret can still copy/log/exfiltrate it over the network** if the Dockerfile/script is untrusted. Secret mounts alone do not solve untrusted code.

### 16.2. `docker build` Is Not a Sandbox Strong Enough for Intentional Malware

Anyone controlling the Dockerfile/test scripts can leverage the build environment's privileges, network, cache, and any provided secrets. Runners for untrusted PRs should be **ephemeral, free of production secrets**, and governed by strict network/cache/registry policies; never use a rootful Docker socket shared with production workloads.

**Non-root users, read-only rootfs, seccomp, and `no-new-privileges` reduce risk for ordinary test code, but do not turn a container into a full kernel-isolated VM.**

### 16.3. Test Data Management and Incident Cleanup

- Database fixtures use synthetic or explicitly approved data; never clone production data containing PII for automated PR runs.
- Retain CI logs long enough for diagnostics, but mask secrets/tokens; never dump raw environments.
- CI Docker Compose project names, networks, and volumes must carry proper owners, labels, and scope.
- Tests that manipulate data (migrations, deletes) require disposable resources; never allow empty fallback env vars to hit a production endpoint.
- After the job, clean up **only that project** and check for orphan resources; never run daemon-wide prune on multi-team hosts.

## 17. Pipeline Architecture Ensuring the Tested Artifact Is the Released Artifact

A trustworthy release pipeline must not merely pass unit tests; it must preserve **artifact identity**:

```mermaid
flowchart TD
    SOURCE["Commit SHA / source lockfile"] --> BUILD["Build runtime image<br/>test stage gate"]
    BUILD --> ID["Artifact ID/digest<br/>recorded in CI metadata"]
    ID --> SMOKE["Smoke test exact image/digest"]
    SMOKE --> SECURITY["Security scan / SBOM<br/>provenance + policy"]
    SECURITY --> PROMOTE["Promote same artifact<br/>trusted release job"]
    PROMOTE --> DEPLOY["Deploy pinned digest"]
    DEPLOY --> VERIFY["Verify container digest<br/>health + SLO"]
    BUILD -->|FAIL| STOP["Do not release"]
    SMOKE -->|FAIL| STOP
    SECURITY -->|FAIL| STOP
```

If the release flow rebuilds images for multiple platforms, **never claim every image byte was tested** just because a `linux/amd64` stage passed. Require a reproducibility policy, a test matrix, or per-platform digest promotion with provenance per build output.

### 17.1. Value of Build Checks and Static Analysis

Docker BuildKit provides `docker build --check .` to catch certain Dockerfile errors and best-practice violations. This is a **build configuration check**, **does not run unit tests**, and does not replace `RUN python -m unittest` or runtime image smoke tests.

```bash
docker build --check .
docker buildx build --target runtime --progress=plain --load -t ci-test-demo:runtime .
docker run --rm --network none --entrypoint python ci-test-demo:runtime \
  -c 'from app import greeting; assert greeting("CI") == "Xin chào, CI!"'
```

These commands serve distinct verification layers: **static check → test stage/build graph → runtime smoke test**. CI still requires real unit/integration coverage, dependency scans, and artifact verification per SLA.

### 17.2. Distinguishing Build Success, Test Success, and Deploy Success

| Claim | Minimum Evidence | Does Not Prove |
| --- | --- | --- |
| **Image builds** | Build CLI exits 0, image output exists | App works or tests PASS if stage is ungated |
| **Unit tests PASS** | Test command exits 0 or policy-accepted cache hit | Runtime image has required deps/permissions |
| **Runtime smoke PASS** | Ran image ID/digest, endpoint returned expected result | Full system integration or production load handling |
| **Integration tests PASS** | Test dependencies, assertions, and exit 0 | Production data/traffic matches sandbox identically |
| **Artifact released** | Registry digest, provenance/signature, release approval | Deployed to the right target |
| **Deployment healthy** | Running digest, health endpoint, metrics/error budgets | Data safety if backups/replication are unverified |

**Never equate test count with an absolute safety guarantee.** Test quality depends on coverage, CI trust, repeatability, and real-system observability.

## 18. Checklist for Implementing Docker Testing in CI/CD

| Review Question | Target Criterion |
| --- | --- |
| Are source revision and build context accurate? | Checked out immutable commit; context/Dockerfile verified |
| Where do unit tests run? | `test` stage or one-off runner with exit gate |
| Does runtime truly depend on the test gate? | Explicit CI job dependency or Dockerfile stage dependency |
| Can BuildKit skip the test stage? | Checked build graph/`--target` and `--progress=plain` |
| Is cache reuse permitted? | Deterministic unit tests may cache; live integration runs per policy |
| Are you testing the exact runtime image? | Image ID/digest, platform, entrypoint/user/port recorded |
| Is the test runner deleted after running? | `--rm`, job-scoped resource cleanup |
| Are exit codes preserved? | No `|| true`/`continue-on-error` on gates |
| Are reports/logs retained? | Redacted JUnit/coverage/logs, clear CI artifact/retention |
| Are dependencies isolated? | Dedicated Compose network/project, synthetic DB fixtures |
| Do services wait for readiness? | Healthcheck/retry+timeout, no fixed `sleep` |
| Are resource limits/timeouts sensible? | Memory/CPU/PIDs, job/request timeouts without false flakiness |
| Can concurrent CI runs collide? | Unique per-job project names/tags/ports/volumes |
| Is the secret trust boundary safe? | No production secrets for PRs, no Docker socket mounts |
| What multi-platform testing is needed? | Target architecture matrix/strategy and verified digests |
| Is the released image the tested image? | Promote exact digest, no uncontrolled rebuild/retag |
| Does cleanup preserve important data? | Clean lab project only; no prune/`down -v` on out-of-scope storage |
| Is rollback possible? | Previous image digest, restore/migration plan, app health check |

## 19. Practice Exercises and Self-Assessment Questions

### 19.1. Controlled Practice Exercises

1. Create `app.py`, `tests/test_app.py`, and `Dockerfile` from Section 4. Explain why unit tests can run without Internet or a database.
2. Build `--target test` and save `--progress=plain` output. Identify which command ran the assertions and where exit status 0 appears.
3. Build `--target runtime`; verify the `.unit-tests-passed` marker and compare runtime image contents with the test stage.
4. Temporarily modify an assertion in the lab to fail and rebuild runtime; explain why the old artifact may remain even when the new build fails.
5. Run `--no-cache-filter test` for runtime; distinguish executed tests from cache-reused tests.
6. Run unit tests via `docker run --rm --network none` from a read-only source bind mount. Explain how read-only, non-root, and resource limits reduce risk.
7. Run a smoke test from the **runtime image** with `--entrypoint python`, then explain why that does not prove the HTTP server opens port 8080.
8. Add `compose.yaml` from Section 8, run `docker compose build app`, `up -d app`, and `run --rm -T smoke`. Verify `SMOKE_TEST_PASS`.
9. Change the expected response in the smoke container to an incorrect string and inspect the exit status; restore the right value.
10. Compare `docker compose run`, `exec`, and `up --exit-code-from` for an integration suite you write.
11. Design an ephemeral Compose project with a test database. Specify healthcheck conditions and scoped cleanup that will not delete other apps' data.
12. Port the GitHub Actions sample to another CI platform (GitLab/Jenkins/Azure), keeping **build gate → smoke gate → cleanup → release on trusted branch**.
13. Write a test matrix plan for `linux/amd64` and `linux/arm64`, distinguishing cross-platform compilation from actually running the binary/container on the target architecture.
14. Design an alert for when a test runner exits non-zero yet the pipeline reports success; propose fixes via `pipefail`/`needs` and CI job flow.
15. Create a review checklist for CI running fork PRs: source code trust, Docker daemon/socket, secrets, registry permissions, and cache writes.
16. Propose a way to save JUnit XML/reports on a bind-mounted **dedicated results directory** while still using `--rm` and avoiding credential leaks.

### 19.2. Reasoning Questions

1. Why does a successful `docker build` not automatically guarantee unit tests ran?
2. If a `test` stage exists in the Dockerfile but `runtime` does not depend on it, is BuildKit required to run that stage?
3. What are two ways to make tests a release gate? What are their pros/cons?
4. How does a non-zero exit from `RUN unittest` affect the build? Is a tag from a previous build automatically deleted?
5. Why can `RUN` reporting `CACHED` be valid for deterministic unit tests yet unsuitable for tests calling external APIs?
6. How does `--no-cache-filter test` differ from `docker builder prune`?
7. Why does testing a source mount with `docker run --rm` not prove the runtime image is correct?
8. Why should you test the **exact image digest** to be released instead of rebuilding from a mutable tag after testing?
9. Does `docker compose run --rm smoke` automatically publish service ports? Which hostname should the test container use to call another service?
10. What is the difference between `docker compose run` and `docker compose exec`?
11. What effect does `--no-deps` have when tests depend on an unstarted database?
12. Why is startup-order `depends_on` insufficient when tests need a ready DB?
13. When a test container is deleted via `--rm`, are named volumes and files on bind mounts automatically removed?
14. Why does testing a function via `--entrypoint python` not replace testing server startup?
15. How should test process exit codes, Docker CLI errors, and network/daemon errors be distinguished?
16. Why can `docker run ... | tee log.txt` allow a failing test to make the shell exit 0 if `pipefail` is absent?
17. How do Buildx `--load` and `--push` differ in output?
18. Why does an amd64 PASS not automatically prove an arm64 runtime image PASSes?
19. What risks arise when testing untrusted Dockerfile/source on a runner with a rootful Docker socket and release secrets?
20. Can a pipeline running only `docker build --check` be considered to have tested business logic?
21. Why do CI integration tests need per-job project names/fixtures/volumes?
22. What minimum evidence must a release job depend on to ensure "failing tests block deployment"?

## 20. Summary and References

### 20.1. Quick Decision Table

| Question | Good Starting Choice |
| --- | --- |
| Pure unit tests, no network? | `RUN` in `test` stage or one-off `docker run --rm --network none` |
| Want Dockerfile itself to gate runtime build? | Create a verified `runtime → test` dependency |
| Want CI to separate unit tests and image build? | `build --target test` PASSes first, then `build --target runtime` |
| Need to test the actual runtime image? | `docker run --rm IMAGE` and entrypoint/port smoke test |
| Need auxiliary DB/queue/API? | Dedicated Compose project, healthcheck, and `run --rm -T tests` |
| Tests must re-run every single time? | One-off runner or policy-based stage invalidation; never rely blindly on cache |
| Want CI to fail when assertions fail? | Propagate exit status, `pipefail`, and release job dependencies |
| Want to reduce risk from test code? | Isolated runner, non-root, read-only, no production socket/secrets |
| Want to retain reports after `--rm`? | CI artifact/scoped report bind mount |
| Ready to publish? | Only after gates PASS, promote the **tested artifact digest** |

**Conclusion:** **Testing in a Dockerfile stage** catches defects early and can make tests a mandatory dependency of the runtime image; **testing in ephemeral containers** verifies the actual runnable image and dependencies/networking in a realistic environment. A reliable strategy combines **exit codes as gates**, **logs/reports as evidence**, **artifact digests as release identity**, **accurate understanding of cache**, and **controlled cleanup/secret isolation**. Never equate "build succeeded" with "ready for release".

### 20.2. Official Docker Documentation

- [Docker Docs — Multi-stage builds](https://docs.docker.com/build/building/multi-stage/): stages, `--target`, how BuildKit treats unused stages.
- [Docker Docs — Docker Build GitHub Actions: Test before push](https://docs.docker.com/build/ci/github-actions/test-before-push/): workflow to build, test, and only then push.
- [Docker Docs — Buildx build CLI](https://docs.docker.com/reference/cli/docker/buildx/build/): `--target`, `--load`, `--push`, `--progress`, and cache controls.
- [Docker Docs — Build cache invalidation](https://docs.docker.com/build/cache/invalidation/): when `RUN/COPY` cache-hit, `mtime`, and secrets.
- [Docker Docs — Build checks](https://docs.docker.com/build/checks/): `docker build --check` validates Dockerfile configuration rather than executing application tests.
- [Docker CLI — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--rm`, exit status, volumes, and runtime limits.
- [Docker CLI — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off command, `--rm`, `-T`, `--no-deps`, service ports, entrypoint.
- [Docker CLI — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): running commands inside an already running container.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): `--build`, `--abort-on-container-exit`, `--exit-code-from`.
- [Docker Compose — Startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and `service_healthy`.
- [Docker Docs — Docker Build GitHub Actions](https://docs.docker.com/build/ci/github-actions/): Buildx setup, build-push-action, build/test/push workflows.
- [Docker Docs — Build secrets](https://docs.docker.com/build/building/secrets/): secret/SSH mounts for trusted builds.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): capabilities/namespaces and container trust boundaries.
- [Docker Docs — Supply-chain attestations](https://docs.docker.com/build/metadata/attestations/): SBOM/provenance for images.
