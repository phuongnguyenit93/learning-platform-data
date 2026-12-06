# Verifying Profile Combinations Do Not Create Missing-Dependency Configurations

## Lesson Objectives

In the **Profiles and Optional Services** chapter of the **DEVOPS_DOCKER_COMPOSE** module, many development and integration testing stacks do not need every service running at all times. Redis and the API may always run; debug tools are only needed when investigating errors; test suites only during CI; observability components only when profiling performance.

Docker Compose solves service selection with the **`profiles`** attribute. However, **filtering services by profile can leave dependencies missing from the running model**. A syntactically valid `compose.yaml` file is not guaranteed to be valid for every profile combination:

- The `test` profile enables a test service, yet that service depends on a service belonging solely to the `monitoring` profile.
- `docker compose --profile test up` does not automatically enable `monitoring` merely because `depends_on` exists.
- If an always-on service depends on an optional service, running Compose with no profiles can produce a missing-dependency model.
- Explicitly targeting a profiled service follows its own rules, distinct from enabling an entire profile group.

This lesson walks through checking **dependency graph closure** for each profile set, catching errors **before creating containers**, and verifying actual behavior with a Python API + Redis + optional services stack.

After this lesson, you will be able to:

1. Explain how profiles decide which services are included in the active Compose model.
2. Distinguish services **without profiles**, services **with one or more profiles**, and services **directly targeted on the CLI**.
3. Predict what happens when `depends_on` points to a service excluded by profile filtering.
4. Validate combinations with `docker compose config --quiet`, `--services`, and `--profiles` before `up`.
5. Design valid dependency graphs where `debug`, `test`, and `monitoring` work independently or together.
6. Recognize cases where `docker compose up SERVICE` **does not automatically enable every service in the same profile**.
7. Separate **missing-dependency model** errors from **unhealthy dependency** or broken application connectivity errors.
8. Integrate profile-matrix validation into CI without having to start every container for every case.

**Principle:** Enabling one profile does not mean other profiles turn on automatically via `depends_on`. Verify that **every selected service has all its required dependencies present in that combination's model**.

## 1. Profiles Filter Services, Not Create a New Docker Project

Example:

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  debug_shell:
    image: alpine:3.21
    profiles: [debug]
    command: ["sleep", "3600"]

  smoke_test:
    image: alpine:3.21
    profiles: [test]
    command: ["sh", "-c", "echo test-ok"]
~~~

In the default state **with no profiles enabled**:

~~~bash
docker compose up -d
~~~

Compose selects the two core services `cache` and `api`, without automatically creating `debug_shell` or `smoke_test`.

Enabling `debug`:

~~~bash
docker compose --profile debug up -d
~~~

The active model contains `cache`, `api`, and `debug_shell`; `smoke_test` remains filtered out.

Enabling multiple profiles:

~~~bash
docker compose --profile debug --profile test up -d
~~~

The model includes all four services. You can use `COMPOSE_PROFILES=debug,test` to select profiles via an environment variable, though avoid leaving it set unintentionally during testing.

### Key Characteristics to Remember

| Element | Behavior |
| --- | --- |
| Service **without** `profiles` | Always belongs to the selected set under standard profile activation |
| Service with `profiles: [debug]` | Selected when `debug` is active or when directly targeted |
| Service with `profiles: [debug, test]` | Selected when **at least one** of the two profiles is active |
| Top-level `volumes`, `networks`, `secrets`, `configs` | Not filtered out merely because services using them are profiled |
| `depends_on` | Describes dependencies and ordering/wait conditions; **not an instruction to enable all profiles** |
| Project name `-p` | Separates project identity; **does not replace** profile selection or fix dependencies |
| `--profile "*"` | Enables all declared profiles to inspect/run full scope; **insufficient to prove each subset is valid** |

Simple profile names such as `debug`, `test`, `monitoring` are easy to read. Per the Compose Specification, names must follow valid identifier rules (starting with a letter/digit, followed by letters, digits, underscores, hyphens, or dots).

**Avoid confusion:** profiles do not grant networks, secrets, or container privileges on their own. An enabled debug service can still receive whatever networks, volumes, and secrets its own config permits; toggling it is a deployment choice, **not a complete security boundary**.

## 2. A Valid Model Must Be "Closed" Under Dependencies

Think of services as nodes and `depends_on` as directed edges. If `report` depends on `metrics`, we write:

~~~text
metrics  ->  report
~~~

Given an active profile set `P`, let `S(P)` be the selected service set:

- Services without profiles are always in `S(P)`.
- Profiled services belong to `S(P)` when **at least one** of their profiles is in `P`.
- When **explicitly targeting** a service on the CLI, Compose applies rules for selecting that service and appropriate dependencies; analyze that separately rather than applying the full-stack formula blindly.

Easy-to-remember condition:

> For every **active** service, every **required** dependency it references must be present/validly resolved in that combination's model.

If `report` is active while `metrics` is excluded by profiles, the model-building command may report a missing-dependency or incompatible-profile error.

~~~mermaid
flowchart TB
    P["Select profile set P"] --> S["Filter active services S(P)"]
    S --> D{"Does each active service have<br/>all required dependencies?"}
    D -->|"Yes"| C["Dependency-valid model"]
    D -->|"No"| E["Inconsistent model<br/>Fix config or profile set"]
    C --> R["Check healthchecks, images,<br/>networks, and runtime next"]
~~~

This check **does not guarantee the application runs successfully**. Even with a valid graph, Redis can still be unhealthy, the API can use the wrong hostname, or published host ports can collide. However, early graph validation catches an entire class of errors before pulling images or creating containers.

### Broken Example: `test` Needs a Dependency Belonging Only to `monitoring`

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]

  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring]

  report:
    image: alpine:3.21
    command: ["sh", "-c", "echo reporting"]
    profiles: [test]
    depends_on:
      - metrics
~~~

Let's analyze:

| Profile set | `api` | `metrics` | `report` | Dependency outcome |
| --- | --- | --- | --- | --- |
| No profile | Yes | No | No | Valid: `api` only |
| `monitoring` | Yes | Yes | No | Valid |
| **`test`** | Yes | **No** | **Yes** | **Error:** `report` needs filtered-out `metrics` |
| `test` + `monitoring` | Yes | Yes | Yes | Dependency-valid |

This bug is very easy to miss if you only run `docker compose --profile "*" config --quiet`: **enabling everything** brings in `metrics` and masks the fact that `test` alone is still invalid.

## 3. How to Fix Missing Dependencies Caused by Profiles

There are three common solutions; choose based on **real business relationships**.

### Approach A: Keep Core-Required Dependencies Always Active

If `api` needs Redis in every environment, never put Redis behind an optional profile:

~~~yaml
services:
  cache:
    image: redis:7-alpine

  api:
    image: python:3.12-alpine
    depends_on:
      - cache

  debug_shell:
    image: alpine:3.21
    profiles: [debug]
~~~

When running with no profile or with `debug`, `cache` is always in the model. This is the simplest approach for **mandatory core databases/caches**.

**Reverse error to avoid:**

~~~yaml
services:
  cache:
    image: redis:7-alpine
    profiles: [data]

  api:
    image: python:3.12-alpine
    depends_on:
      - cache
~~~

Because `api` has no profile, it is always active, yet `cache` vanishes in the default state. If Redis is truly required, **remove `profiles: [data]` from `cache`** or redesign the whole group as truly optional.

### Approach B: Assign Multiple Profiles to a Dependency Needed by Multiple Profiles

Fixing the `report`/`metrics` example:

~~~yaml
services:
  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring, test]

  report:
    image: alpine:3.21
    command: ["sh", "-c", "echo reporting"]
    profiles: [test]
    depends_on:
      - metrics
~~~

Now **enabling `test` also enables `metrics`**, while `monitoring` can still enable `metrics` independently. Remember **`profiles: [monitoring, test]` is OR, not AND**; matching one profile suffices to select the service.

This is right when `metrics` is **genuinely required** by `report`/`test`. If it is only for debugging or optional telemetry, forcing `test` to always run `metrics` can waste resources unnecessarily.

### Approach C: Remove Unnecessary Dependencies or Implement Real Fallbacks

If `report` only **optionally** emits metrics when that service exists, yet test results do not depend on metrics, do not force a mandatory `depends_on`:

~~~yaml
services:
  report:
    image: alpine:3.21
    profiles: [test]
    command: ["sh", "-c", "echo test-without-metrics"]
~~~

The application must implement matching logic: use metrics if present, and run its required task cleanly if absent. Simply deleting the `depends_on` edge **does not automatically fix** commands/connections calling metrics.

Long-form Compose syntax supports `depends_on.required: false` in newer versions, yet that **is not a command to activate the dependency's profile** and should not be used as a trick to rubber-stamp a flawed graph. When using optional dependencies, test on your exact Compose version and verify the application handles the missing service gracefully.

### Guide for Choosing a Solution

| Real relationship | Recommended design |
| --- | --- |
| Core API always needs database | Database **has no profile** |
| Debug tool needs core API | Debug tool has a profile; API does not |
| Tests always need both reporter and metrics | Both active under the `test` profile |
| Metrics only useful during observation | Metrics has `monitoring`; tests **do not requiredly depend** on it |
| Optional worker needs a group-mate service | Both share at least one profile, or the dependency is always active |
| A combination must run only in CI | Set profiles and validate that combination in the pipeline, not just on a dev laptop |

## 4. Targeting a Service Directly Differs from Enabling the Whole Profile

Per Docker Docs, when explicitly specifying a profiled service, Compose can run that service **without typing `--profile`**:

~~~bash
docker compose up -d debug_shell
docker compose run --rm smoke_test
~~~

However, there are two limits:

1. **Only the targeted service and its declared dependencies** are handled; other services sharing only **the same profile** do not automatically start from a targeted command.
2. If a dependency sits behind **another inactive profile** and has no valid active basis, the model can still error. Targeting a `test` service **does not automatically turn on all other profiles** just because it declares `depends_on`.

Example:

~~~yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]

  debug_shell:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [debug]
    depends_on:
      - api

  debug_dashboard:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [debug]
~~~

If you run:

~~~bash
docker compose up -d debug_shell
~~~

Compose resolves `debug_shell` and `api`, yet **does not automatically start `debug_dashboard` just because the dashboard also has the `debug` profile**. Conversely:

~~~bash
docker compose --profile debug up -d
~~~

selects the entire `debug` profile, including `debug_dashboard`.

### Example Where Targeting Can Still Fail

~~~yaml
services:
  metrics:
    image: alpine:3.21
    profiles: [monitoring]

  report:
    image: alpine:3.21
    profiles: [test]
    depends_on: [metrics]
~~~

The command:

~~~bash
docker compose up report
~~~

should not be treated as a substitute for fixing `metrics`'s profile. Ensure dependencies are valid, such as activating `monitoring` when genuinely needed:

~~~bash
docker compose --profile monitoring up report
~~~

Yet if the goal is running the `test` profile standalone in CI, requiring `monitoring` in documentation **does not solve the root cause**. Use Approach A/B/C from section 3 so the graph matches that environment.

## 5. Selecting Profiles on the CLI and via Environment Variables

Common forms:

~~~bash
# Explicitly enable no profile:
docker compose up -d

# Enable one profile:
docker compose --profile debug up -d

# Enable multiple profiles:
docker compose --profile debug --profile test up -d

# Enable all profiles (* must be quoted in the shell):
docker compose --profile "*" up -d
~~~

Via environment variable in a POSIX shell:

~~~bash
COMPOSE_PROFILES=debug,test docker compose up -d
~~~

Via PowerShell:

~~~powershell
$env:COMPOSE_PROFILES = "debug,test"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
~~~

**Configuration trap:** `COMPOSE_PROFILES` can come from the shell environment or environment configuration Compose uses. If a dev/CI machine has this variable set, `docker compose config --quiet` without `--profile` **does not necessarily represent "no profile."** During matrix tests, set the profile set explicitly and check variable sources.

Another note: top-level `profiles` is not how you activate profiles; `profiles` normally lives on a **service** (and workload types supported by the Compose Specification). Active profiles are chosen **via the CLI or environment variables**.

## 6. Validating Every Combination Before Starting

Three commands are especially useful:

~~~bash
docker compose config --profiles
docker compose config --services
docker compose config --quiet
~~~

- `config --profiles`: lists **declared profile names** to identify which combinations must be tested.
- `config --services`: shows services belonging to the model Compose computed for the current profile selection context.
- `config --quiet`: validates the model **without printing full YAML**, commonly used as a gate step in CI.

**Do not confuse `config --profiles` with enabling profiles.** It only lists names; it does not run `up` for all of them.

### Why Do You Need a Matrix?

With three independent profiles—`debug`, `test`, `monitoring`—there are **8 subsets**:

| Combination | Active profiles |
| --- | --- |
| 1 | No profile |
| 2 | `debug` |
| 3 | `test` |
| 4 | `monitoring` |
| 5 | `debug` + `test` |
| 6 | `debug` + `monitoring` |
| 7 | `test` + `monitoring` |
| 8 | `debug` + `test` + `monitoring` |

In theory, `n` independent profiles produce **`2^n` subsets**, including the empty set. With many profiles, checking every subset can become expensive; prioritize product-supported sets, profile pairs with cross-dependencies, and automate validation to prevent regressions.

**Testing `--profile "*"` is only the final row of the table**, not a replacement for testing subsets.

### How to Read Results

Example:

~~~bash
docker compose --profile test config --quiet
~~~

If the command fails with a message about a missing dependency service, the error occurs **in the model**, before connecting to Redis or pulling images. If it passes yet `up` yields an unhealthy container, that is a separate **runtime/readiness error**.

Do not use `docker compose config --no-consistency` to "pass the test" when the graph lacks a dependency. That flag skips consistency validation and can produce operationally invalid configs.

## 7. Lab A: One Model Valid Across All 8 Profile Combinations

The lab uses six services:

- **`cache`**: unprofiled Redis, with a healthcheck and named volume `redis_data`.
- **`api`**: unprofiled Python HTTP API; waits for Redis healthy; exposes `/healthz`, `/readyz`, and `/`.
- **`debug_shell`**: optional tool in the `debug` profile, depends on healthy API.
- **`checks`**: one-shot check in the `test` profile, depends on healthy API, exits 0 or 1.
- **`metrics_view`**: simulates an observability tool in the `monitoring` profile, depends on healthy API.
- **`toolbox`**: optional service belonging to **both `debug` and `test`**, depends on healthy API; active when either profile is enabled.

Goal: **every optional service depends only on always-active core services**, so every profile subset has all its mandatory dependencies.

~~~mermaid
flowchart TD
    C["cache<br/>no profile"] --> A["api<br/>no profile"]
    A --> D["debug_shell<br/>profile debug"]
    A --> T["checks<br/>profile test"]
    A --> M["metrics_view<br/>profile monitoring"]
    A --> X["toolbox<br/>profile debug OR test"]
~~~

### Step 1: Create `compose.yaml`

In a dedicated lab directory, create `compose.yaml`:

~~~yaml
name: profiles-deps-lab

services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import socket
        from http.server import BaseHTTPRequestHandler, HTTPServer

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def send_text(self, code, text):
                body = text.encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if self.path == "/healthz":
                    self.send_text(200, "alive\n")
                    return

                if self.path not in ("/", "/readyz"):
                    self.send_text(404, "not-found\n")
                    return

                try:
                    with socket.create_connection(
                        ("cache", 6379), timeout=2
                    ) as conn:
                        conn.sendall(b"PING\r\n")
                        reply = conn.recv(64)
                    ready = reply.startswith(b"+PONG")
                except OSError:
                    ready = False

                if not ready:
                    self.send_text(503, "cache-unavailable\n")
                elif self.path == "/readyz":
                    self.send_text(200, "ready\n")
                else:
                    self.send_text(200, "api=ok\ncache=+PONG\n")

        print("api: serving on port 8000", flush=True)
        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18186:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/readyz', timeout=3)"
      interval: 5s
      timeout: 4s
      retries: 5

  debug_shell:
    image: python:3.12-alpine
    profiles: [debug]
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("debug_shell: ready", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

  checks:
    image: python:3.12-alpine
    profiles: [test]
    command:
      - python
      - -u
      - -c
      - |
        import sys
        import urllib.request

        try:
            with urllib.request.urlopen(
                "http://api:8000/readyz", timeout=3
            ) as response:
                passed = response.status == 200
        except Exception:
            passed = False

        print("test_pass" if passed else "test_fail", flush=True)
        sys.exit(0 if passed else 1)
    depends_on:
      api:
        condition: service_healthy

  metrics_view:
    image: python:3.12-alpine
    profiles: [monitoring]
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("metrics_view: demo observer running", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

  toolbox:
    image: python:3.12-alpine
    profiles: [debug, test]
    command:
      - python
      - -u
      - -c
      - |
        import time
        print("toolbox: optional utility ready", flush=True)
        time.sleep(3600)
    depends_on:
      api:
        condition: service_healthy

volumes:
  redis_data:
~~~

**Intentional design choices:**

- `cache` and `api` **have no `profiles`**; they are core in every combination.
- All optional services declare only `depends_on: api`. The API is always active and already coordinated to wait for Redis healthy.
- `toolbox` has `[debug, test]` meaning **OR**: either `debug` or `test` selects it, without needing both.
- `checks` is a one-shot check, so it **exits cleanly** after printing `test_pass`. During `up` with the `test` profile, `checks` may show `Exited (0)`; this **does not mean** the profile model is broken.
- `metrics_view` is only an **illustrative stub** for testing combinations; it is not a real Prometheus/exporter.
- Redis does not publish port 6379 to the host; the API uses `cache:6379` on the Docker network. Only the API publishes host loopback `18186` for HTTP testing.
- The Redis named volume is preserved across normal `down`; never use `down -v` if you want to keep data.

**Requirements:** Working Docker Engine/Desktop and `docker compose`; ability to pull `redis:7-alpine`, `python:3.12-alpine`; free host TCP port 18186. Create a dedicated lab directory and use no production data.

### Step 2: Check Declared Profiles

~~~bash
docker compose version
docker compose config --profiles
docker compose config --quiet
docker compose config --services
~~~

`--profiles` is expected to show **`debug`**, **`test`**, **`monitoring`** (display order may vary). There is no profile named `toolbox`; service names and profile names are two different concepts.

If no `COMPOSE_PROFILES` variable is set in the shell or environment source, `config --services` in the unprofiled context normally reflects the two core services `cache` and `api`. If the output differs, **check profile activation sources and Compose version**, rather than assuming Compose ignored your declarations.

### Step 3: Validate All 8 Combinations with `config`

These commands **create no containers**:

~~~bash
# 1. No profile
docker compose config --quiet

# 2. debug
docker compose --profile debug config --quiet

# 3. test
docker compose --profile test config --quiet

# 4. monitoring
docker compose --profile monitoring config --quiet

# 5. debug + test
docker compose --profile debug --profile test config --quiet

# 6. debug + monitoring
docker compose --profile debug --profile monitoring config --quiet

# 7. test + monitoring
docker compose --profile test --profile monitoring config --quiet

# 8. debug + test + monitoring
docker compose --profile debug --profile test --profile monitoring config --quiet
~~~

**Expect all eight commands to return exit code 0.** For the "no profile" check to be meaningful, ensure `COMPOSE_PROFILES` is not enabling profiles unintentionally; in CI you can set it to an empty string right on the invocation.

Expected service set table by design:

| Active profile(s) | Selected services |
| --- | --- |
| No profile | `cache`, `api` |
| `debug` | `cache`, `api`, `debug_shell`, `toolbox` |
| `test` | `cache`, `api`, `checks`, `toolbox` |
| `monitoring` | `cache`, `api`, `metrics_view` |
| `debug` + `test` | `cache`, `api`, `debug_shell`, `checks`, `toolbox` |
| `debug` + `monitoring` | `cache`, `api`, `debug_shell`, `toolbox`, `metrics_view` |
| `test` + `monitoring` | `cache`, `api`, `checks`, `toolbox`, `metrics_view` |
| All three | **All six** services |

Use `--services` as well to inspect each case in detail:

~~~bash
docker compose --profile debug config --services
docker compose --profile test config --services
docker compose --profile monitoring config --services
docker compose --profile debug --profile test config --services
~~~

**Warning:** if `config` prints the full model containing sensitive data from environment or interpolated variables, do not post verbatim output to public CI logs. Here only non-sensitive demo values are used.

### Step 4: Default Run Without Profiles

Ensure `COMPOSE_PROFILES` is cleared in the test shell session, then:

~~~bash
docker compose up -d
docker compose ps -a
docker compose exec cache redis-cli PING
~~~

Expected results:

- `cache` becomes healthy after Redis replies `PONG`.
- `api` becomes healthy after `/readyz` connects to Redis.
- `debug_shell`, `checks`, `metrics_view`, and `toolbox` **are not created by this unprofiled `up` run**.

Test HTTP from the Docker host:

~~~bash
curl -i http://127.0.0.1:18186/readyz
curl -i http://127.0.0.1:18186/
~~~

Expect HTTP 200 with body `ready` and `api=ok`/`cache=+PONG`.

**Distinction:** `config --quiet` confirms the model is valid, whereas `ps`, Redis `PING`, and HTTP endpoints confirm **runtime**. A graph with complete dependencies can still break due to image, network, host port, or application issues.

### Step 5: Enable the `debug` Profile

~~~bash
docker compose --profile debug up -d
docker compose --profile debug ps -a
docker compose --profile debug logs --tail=20 debug_shell toolbox
~~~

Expect `debug_shell` and `toolbox` to be created, since both are active under `debug`; `cache` and `api` remain running. `checks` and `metrics_view` are not selected **in this `up` run**.

If you enabled another profile earlier, never assume an unselected container automatically vanishes; run `ps -a` and manage lifecycles for the right project. Toggling profiles is not an automatic `down` for previously created services.

### Step 6: Target `checks` Without Enabling `test`

Run once:

~~~bash
docker compose run --rm checks
~~~

Expect `test_pass` followed by exit code 0 when the API is healthy. Because `checks` is **explicitly named**, Compose can execute it even if `test` is not explicitly enabled; dependencies `api` and `cache` are resolved per the model.

This command **does not automatically start `toolbox` merely because `toolbox` also carries the `test` profile**. If `toolbox` was already running from step 5, it may still exist; do not confuse "already existed from earlier" with "pulled in by targeting in this run."

To see the whole `test` group, run:

~~~bash
docker compose --profile test up -d
docker compose --profile test ps -a
docker compose --profile test logs --tail=20 checks toolbox
~~~

`checks` is a one-shot task and may show `Exited (0)`; that is expected. `run --rm checks` fits when CI wants the check's direct exit code. When using `up -d`, verify **the test container's exit code/logs** instead of merely seeing `up` succeed.

### Step 7: Enable `monitoring` and Verify Independently

~~~bash
docker compose --profile monitoring up -d
docker compose --profile monitoring ps -a
docker compose --profile monitoring logs --tail=20 metrics_view
~~~

`metrics_view` is selected and running; it depends on core `api`, not on `checks` or `debug_shell`. Thus enabling `monitoring` alone causes no missing-dependency graph.

**Operational note:** because the lab activated multiple profile sets in earlier steps, containers may linger from previous runs. `config --services` predicts **the model for the selected profiles**, while `ps -a` reflects **actual project state**, including containers possibly created by other runs. Never delete volumes just to switch profiles.

### Step 8: Clean Up the Project After Testing Multiple Profiles

When multiple groups have been enabled in a project, the clear cleanup choice is specifying **all relevant profiles**:

~~~bash
docker compose --profile debug --profile test --profile monitoring down
~~~

`down` removes containers/networks of the selected model. Per Docker Docs, profiles also affect which services are considered during `down`; therefore **do not assume unprofiled `docker compose down` will always remove running optional services**.

Named volume `redis_data` is kept by default. Only after confirming this is a lab with no data worth keeping:

~~~bash
docker compose --profile debug --profile test --profile monitoring down --volumes
~~~

`--volumes` can delete the named volume containing Redis data. Never add this option to fix a profile error or merely to stop a debug service.

## 8. Lab B: Creating a Missing-Dependency Configuration and Verifying the Error

To prove why combinations must be checked, create a **separate file** `compose.broken.yaml` in the lab directory (do not overwrite the working file):

~~~yaml
name: profiles-broken-demo

services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]

  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring]

  report:
    image: alpine:3.21
    command: ["sh", "-c", "echo report-ready"]
    profiles: [test]
    depends_on:
      metrics:
        condition: service_started
~~~

### Step 1: View Profiles and Test Each Combination

~~~bash
docker compose -f compose.broken.yaml config --profiles
docker compose -f compose.broken.yaml config --quiet
docker compose -f compose.broken.yaml --profile monitoring config --quiet
docker compose -f compose.broken.yaml --profile test config --quiet
docker compose -f compose.broken.yaml --profile test --profile monitoring config --quiet
~~~

Expected results:

| Command / profile set | Has `report`? | Has `metrics`? | Valid? |
| --- | --- | --- | --- |
| No profile | No | No | Yes |
| `monitoring` | No | Yes | Yes |
| **`test`** | **Yes** | **No** | **No** |
| `test` + `monitoring` | Yes | Yes | Yes |

In the **`test` only** row, the error occurs **right when Compose checks model consistency** because `report` needs `metrics`, yet `metrics` was excluded by profiles. No Redis or container needs to run to catch it.

**This error is intentional.** If a command returns non-zero in a shell with `set -e`, the script may halt immediately; that is proper for tests catching invalid configurations. In this lesson, observe the message rather than treating it as a reason to disable consistency checks.

### Step 2: Test Explicit Targeting and Distinguish Auto-Profiles

~~~bash
docker compose -f compose.broken.yaml up report
~~~

`report` is directly targeted so Compose evaluates it even though `test` is off, yet it **does not automatically enable `monitoring`**. The model may report `metrics` is missing from the valid service set.

To run the combination with complete dependencies:

~~~bash
docker compose -f compose.broken.yaml --profile monitoring config --quiet
docker compose -f compose.broken.yaml --profile monitoring up report
~~~

The second command should only be run in the **lab**, because it can create containers; `report` prints `report-ready` and exits. The first command only validates the `monitoring` model, **not the exact `report`-targeted context**. To be sure before running, run `docker compose ... config` with both `test` and `monitoring` profiles.

### Step 3: Fix the Design So `test` Is Self-Contained for Dependencies

If `metrics` is genuinely required every time `report` runs in CI, update its definition:

~~~yaml
  metrics:
    image: alpine:3.21
    command: ["sleep", "3600"]
    profiles: [monitoring, test]
~~~

Then verify:

~~~bash
docker compose -f compose.broken.yaml --profile test config --quiet
docker compose -f compose.broken.yaml --profile test config --services
~~~

Now `test` alone selects both `report` and `metrics`, satisfying the dependency.

**This fix is not always the one to pick.** If `metrics` is actually optional, modifying `report` so it has no hard dependency and uses a proper fallback is better. If `metrics` is system-core, remove its profile. The rule is **the model must reflect real requirements**, not merely seek ways to make `config --quiet` green.

### Step 4: Clean Up the Broken Lab If Containers Were Created

~~~bash
docker compose -f compose.broken.yaml --profile test --profile monitoring down
~~~

Do not use `--volumes` if a real file has databases or volumes to keep. In this minimal example there is no named volume, yet good cleanup habits must be preserved for real environments.

## 9. Automating Profile Matrix Validation in CI

Below is a POSIX shell example run inside the directory containing Lab A's `compose.yaml`. It **validates only the model**, creates no containers, opens no ports, and needs no image pulls:

~~~sh
#!/bin/sh
set -eu

# Do not let old profiles from shell/.env skew the combination under test.
# Set COMPOSE_PROFILES empty directly on each invocation.
echo "validate: none"
COMPOSE_PROFILES= docker compose config --quiet

echo "validate: debug"
COMPOSE_PROFILES= docker compose --profile debug config --quiet

echo "validate: test"
COMPOSE_PROFILES= docker compose --profile test config --quiet

echo "validate: monitoring"
COMPOSE_PROFILES= docker compose --profile monitoring config --quiet

echo "validate: debug + test"
COMPOSE_PROFILES= docker compose --profile debug --profile test config --quiet

echo "validate: debug + monitoring"
COMPOSE_PROFILES= docker compose --profile debug --profile monitoring config --quiet

echo "validate: test + monitoring"
COMPOSE_PROFILES= docker compose --profile test --profile monitoring config --quiet

echo "validate: all"
COMPOSE_PROFILES= docker compose --profile debug --profile test --profile monitoring config --quiet

echo "all profile combinations have consistent models"
~~~

**Why `set -eu`?** If any `config --quiet` command fails, the pipeline exits with an error rather than falsely claiming the whole matrix is valid. `COMPOSE_PROFILES=` clears the variable solely for that invocation; the `--profile` flags still choose the target set.

**You do not need to create a script file in the project for this lesson**; you can copy the snippet into a CI shell job per your team's workflow. On Windows/PowerShell, use matching environment variable syntax or call each command directly.

### When There Are More Than Three Profiles

The number of combinations is `2^n`, so not every project needs to run every one **at runtime**. A pragmatic strategy:

1. **Validate config** for every combination supported by the product.
2. Ensure **single-profile** combinations are included, especially if their services depend on another profile.
3. Check intersecting combinations of profiles that have cross-dependencies.
4. Check **no profile** to ensure core operates independently.
5. Check **all profiles** to catch obvious port/resource collisions in the model.
6. Select a few representative runtime scenarios for real integration testing; model checks cannot replace connectivity, secrets, readiness, or persistent data tests.

If a combination is unsupported for business reasons, document **selection constraints** clearly in docs/CI rather than letting operators guess. A matrix listing supported sets should live beside startup procedures.

## 10. Do Not Confuse "Filtered-Out Dependency" with "Unready Dependency"

Two different situations:

### Configuration Error

~~~text
Profile test enables report
report depends_on metrics
metrics only has profile monitoring
monitoring is not enabled
=> model is missing a dependency
~~~

Normally caught by:

~~~bash
docker compose --profile test config --quiet
~~~

Do not try to solve this by increasing healthcheck retries. First fix the **profile/dependency structure** or allowed profile set.

### Runtime / Readiness Error

~~~text
Profiles are right; cache and api are both present
cache is running yet has not replied PONG or is down
api depends_on cache: service_healthy
=> Compose waits / cannot start api per condition
~~~

Check instead:

~~~bash
docker compose ps -a
docker compose logs --tail=40 cache api
docker compose exec cache redis-cli PING
~~~

This is a **healthcheck, network, application, or data issue**, not necessarily a profile selection error.

| Observation | Error layer | What to check |
| --- | --- | --- |
| `config --quiet` reports missing `metrics` | Missing service in active model | `profiles`, `depends_on`, active set |
| `config` is valid yet `up` reports port allocated | Runtime host port | `ports`, other containers, host processes |
| Service appears in `config` yet container is unhealthy | Healthcheck/runtime | `ps`, health logs, network, database |
| API cannot reach `cache` despite both being active | Network/port/application | Shared network, DNS, container port, retries |
| Test runner `Exited (0)` | One-off task finished | This can be **success**; check logs/exit code |
| Debug tool not started when targeting `checks` | Targeting only pulls dependencies of `checks` | Use `--profile debug` if you want the whole group |
| Switched profiles yet old container still appears in `ps` | Container lifecycle left over from earlier command | Do not treat profiles as auto-cleanup |

## 11. References Beyond `depends_on` Must Also Be Checked

A Compose design may reference other services through mechanisms such as:

- `links` or supported legacy references;
- `network_mode: "service:service-name"`;
- `pid: "service:service-name"` or `ipc: "service:service-name"` where supported;
- `volumes_from` in service contexts;
- `extends` and other model references.

Per the Compose Specification, references to a service excluded by profiles **do not automatically activate the excluded service**. Error reporting and support for some attributes may vary by version/platform, so validate **the final model on your exact Compose version**.

Illustrative example:

~~~yaml
services:
  core:
    image: alpine:3.21
    command: ["sleep", "3600"]
    network_mode: "service:debug_tool"

  debug_tool:
    image: alpine:3.21
    profiles: [debug]
    command: ["sleep", "3600"]
~~~

When `debug` is not enabled, `core` remains active while the `service:debug_tool` reference becomes invalid. Never expect Docker Compose to turn on `debug` automatically just because `core` wants `debug_tool`'s network namespace.

**Better design:** if `debug_tool` is genuinely a mandatory dependency of `core`, it must not be an optional service; if it is strictly for debugging, design it so **the debug tool depends on core**, not core on the debug tool.

## 12. Profiles with `-f`, `include`, and Variable Interpolation

When a project uses multiple Compose files or `include`, services and profiles can come from multiple sources. What must be verified is not just one file's contents, but **the final model after merge/include and after profile selection**.

Example:

~~~bash
docker compose -f compose.yaml -f compose.dev.yaml config --profiles
docker compose -f compose.yaml -f compose.dev.yaml --profile debug config --quiet
docker compose -f compose.yaml -f compose.dev.yaml --profile test config --quiet
~~~

Use the exact same:

- `-f` file set and **file order**;
- `--env-file` or interpolation variable sources;
- `-p` project name;
- `--profile` profile set;
- Docker Compose version in CI and runtime environments.

**Syntax note:** `--profile` and `-f` are global `docker compose` options; they can appear before the `config`/`up` subcommand.

`include` has its own project directory rules for sub-models, yet ultimately included services still belong to one Compose deployment model when the root runs `up`. An included service can also reference a service filtered out by profiles, so it must still be checked against the same matrix.

If an override file alters a service's `profiles:` or `depends_on:`, **the matrix validated on the base file alone is no longer sufficient**. Re-run validation with the exact combination of files to be deployed.

## 13. Profiles Do Not Replace Secrets, Network, or Data Management

A debug service typically carries higher risk than normal services because it may include shell tools, extra networks, or mounts for observing the system. Relying solely on `profiles: [debug]` for security still lets anyone with Compose permissions enable it.

Safe practices:

1. **Never mount the Docker socket into a debug service** unless genuinely needed; control over the Docker Engine is high privilege.
2. **Never give a debug tool all secrets** from API/database just because it is in the same project. Secrets must be granted selectively per service.
3. **Never publish debug/database ports to the host by default**. When mandatory, restrict host IPs and firewall policies.
4. **Separate networks when security requires it**; profiles do not prevent two services on the same network from talking.
5. **Never run a `test` profile with production credentials**. Use test data and least privilege.
6. **Never treat `down --volumes` as a required step to switch profiles**: Redis/database named volumes can hold data that must be kept.
7. **Check host ports when running multiple projects**: `-p` separates resource names, yet cannot let two projects bind the same host IP/port/protocol.
8. **Never expose secrets in `docker compose config`/CI logs** when interpolated env vars or commands contain credentials.

Top-level volumes, networks, configs, and secrets remain defined in the model even when no active service uses them. That **does not mean** every volume has been created or every secret has been granted to all containers. Distinguish **model definitions**, **runtime-created resources**, and **per-service grants**.

## 14. Common Errors and Remedies

| Symptom | Cause | Fix |
| --- | --- | --- |
| `--profile test config --quiet` fails with missing `metrics` | Test service depends on `metrics` belonging solely to `monitoring` | Fix `metrics` profiles, fix dependency, or document required combination |
| `--profile "*"` is valid yet `--profile test` fails | Testing all accidentally enabled a dependency missing in the subset | Test every supported profile subset separately |
| Running unprofiled `up` still errors on dependency | Core service depends on a service with an optional profile | Move mandatory dependency to core or gate the consumer properly |
| `docker compose up debug_shell` does not start another dashboard | Targeting is not equivalent to enabling every service in that profile | Use `--profile debug up` when you want the whole group |
| `COMPOSE_PROFILES` in shell adds services to default | Environment variable activates profiles implicitly | Check `COMPOSE_PROFILES`; unset/override in test sessions |
| `config --profiles` lists `debug` yet `debug` does not run | Command only lists names, does not enable profiles | Pass `--profile debug` or target the service |
| Two-profile service does not get selected as expected | Confused OR with AND | Enabling just one matching profile suffices |
| `config --quiet` passes yet API is unhealthy | Readiness/runtime failure, not missing service name | Read `ps`, `logs`, healthchecks, and Docker networks |
| `Exited (0)` test container treated as an error | Test is a one-shot task | Read exit code 0 and log `test_pass` |
| Switched from profile A to B yet container A still shows | Previously created container was not auto-cleaned by changing profiles | Manage `stop`/`down` with accurate scope |
| Unprofiled `down` fails to remove all optional containers | Active set during cleanup differs from startup | Pass the `--profile` flags that were run; avoid deleting the wrong project |
| Bypassing consistency with `--no-consistency` causes late failure | Masked missing dependency in the model | Use standard validation and fix the root cause |
| CI differs from dev despite same YAML | Different Compose version, env, `-f`, profiles, or project name | Pin version and record exact invocation |
| Core service uses `network_mode: service:debug_tool` | `debug_tool` excluded when `debug` is off | Remove mandatory references to optional services |
| Increasing `depends_on.retries` to fix missing service | Confused model validation with healthchecks | Fix profile graph; retries apply only to readiness |
| Enabling `test` profile exposes database port unintentionally | Test service or override added `ports` | Review final model, networks, and host publishing |
| Debug tool reads unexpected secrets | Overly broad secret/mount grants | Narrow service secrets/volumes and container privileges |

### Layered Diagnostic Procedure

~~~bash
# 1. Right Compose version and profile names?
docker compose version
docker compose config --profiles

# 2. Is the selected model valid?
docker compose --profile test config --quiet
docker compose --profile test config --services

# 3. Model valid: are containers running/healthy?
docker compose --profile test ps -a
docker compose --profile test logs --tail=30

# 4. Are Redis and API responding?
docker compose exec cache redis-cli PING
curl -i http://127.0.0.1:18186/readyz
~~~

If `cache` is not running, `exec cache` will fail—that is essential observational data, not a reason to wipe volumes or enable every profile in production.

## 15. Pre-Deployment Review Checklist

1. **List actual profiles:** `docker compose config --profiles`, including profiles from overrides/includes.
2. **Identify core services:** never attach profiles to databases/APIs required in every environment.
3. **Map the dependency graph:** for each optional service, record which profiles its dependencies belong to.
4. **Validate single sets:** no profile, and each individual profile separately.
5. **Validate cross combinations:** especially profile pairs with `depends_on` edges between them.
6. **Do not check only all:** because `--profile "*"` can mask missing dependencies in subsets.
7. **Check explicit targets:** `up SERVICE`/`run SERVICE` is not equivalent to `--profile NAME up`.
8. **Separate config errors from runtime errors:** `config --quiet` first, healthchecks/connectivity next.
9. **Record CI context:** Compose version, `-f`, `--env-file`, `-p`, `COMPOSE_PROFILES`.
10. **Review networks and secrets:** profiles do not isolate access or hide sensitive data.
11. **Manage cleanup:** use the right profiles/project for `down`; avoid `down -v` if data must stay.
12. **Document valid matrix:** operators should never have to guess which combinations are supported.

A good configuration does not have to support **every** profile set if business rules restrict them, yet **every combination declared valid must be verified automatically**.

## 16. Knowledge Self-Check

**Question 1.** When no profile is enabled, which services does Compose select by default?  
**Answer:** Services **without `profiles`**; profiled services are normally filtered out unless directly targeted.

**Question 2.** Does `profiles: [debug, test]` mean both `debug` and `test` must be enabled for the service to run?  
**Answer:** No. This is an **OR** relationship; having just one active suffices.

**Question 3.** Service `report` belongs to `test`, depending on `metrics` belonging solely to `monitoring`. If only `test` is enabled, is the model guaranteed valid?  
**Answer:** No. `metrics` is filtered out, leaving `report` missing a required dependency.

**Question 4.** Does enabling `--profile "*"` and seeing a valid model prove the `test` profile runs standalone?  
**Answer:** No. Enabling everything can mask a missing dependency when only a subset is enabled.

**Question 5.** What is the best fix if `api` always needs Redis yet Redis has profile `data`?  
**Answer:** Normally remove the profile from Redis so it becomes a core service, or redesign the whole group if that capability is genuinely optional.

**Question 6.** Does `docker compose up debug_shell` automatically start every service in the `debug` profile?  
**Answer:** No. It targets that specific service and appropriate dependencies, rather than enabling the entire `debug` group.

**Question 7.** Which command lets you validate combinations without pulling images or creating containers?  
**Answer:** `docker compose [--profile ...] config --quiet`; use `config --services` to inspect the service set.

**Question 8.** Does `docker compose config --profiles` enable the listed profiles?  
**Answer:** No. It only lists profile names.

**Question 9.** If `config --quiet` succeeds yet Redis is unhealthy, is that a missing-dependency error caused by profiles?  
**Answer:** Not necessarily. The service is present in the model yet unready at runtime; inspect healthchecks and the application.

**Question 10.** Can a test service finishing with `Exited (0)` be considered a success?  
**Answer:** Possibly yes. For a one-shot test, exit code 0 normally means success; inspect logs and test output.

**Question 11.** Does `COMPOSE_PROFILES=debug,test` differ conceptually from passing two `--profile` flags?  
**Answer:** Both choose the profile set; however, pay attention to precedence between environment variables, CLI flags, and the Compose invocation context.

**Question 12.** Is a debug tool sharing a network with the API automatically restricted in permissions just by sitting in the `debug` profile?  
**Answer:** No. Profiles govern whether a service is selected; protecting access requires networks, secrets, user/capabilities, and other policies.

**Question 13.** Why must the exact `-f` flags be used when running the profile matrix in CI?  
**Answer:** Overrides can alter `profiles` or `depends_on`; validating only the base file does not represent the final model.

**Question 14.** When cleaning up a stack that enabled `debug`, `test`, and `monitoring`, should you automatically run `down -v`?  
**Answer:** No. Clean up using the right project and used profiles; `-v` can wipe Redis/database volumes.

**Remember:** Selecting profiles means selecting **a set of services**. Every valid set must have **all required dependencies**. Validate `config --quiet` for every important combination before checking healthchecks, networking, and application behavior at runtime.

## References

- Docker Docs — [Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/): selecting profiles, `--profile`, `COMPOSE_PROFILES`, service targeting, dependencies, and `down` behavior.
- Docker Docs — [Compose Specification: Profiles](https://docs.docker.com/reference/compose-file/profiles/): active/inactive model, missing dependency examples on mismatched profiles, service references.
- Docker Docs — [Compose Services: `profiles`](https://docs.docker.com/reference/compose-file/services/#profiles): syntax, valid profile names.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--quiet`, `--services`, `--profiles`, and model validation.
- Docker Docs — [`docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): profile and project selection, CLI environment.
- Docker Docs — [Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, healthchecks, and startup orchestration scope.
- Docker Docs — [Workload Specification: `depends_on`](https://docs.docker.com/reference/compose-file/workload-spec/#depends_on): short/long form, `service_healthy`, and `required`.
- Docker Docs — [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/): running one-off services and dependencies.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): resource cleanup and `--volumes` impact.

By verifying **both the selected service set and `depends_on` edges** for every profile combination, you prevent errors like "enabling only `test` misses `debugger`" right at model-building time instead of confusing them with network or healthcheck issues. That is the foundation for Compose to manage optional services proactively, reproducibly, and more safely.
