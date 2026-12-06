# Verifying Dependencies Between Services Across Multiple Profiles in Docker Compose

In Docker Compose, not every service needs to run in every environment. A stack may always need `api` and `db`, yet only enable `debugger` when troubleshooting, `integration-test` during testing, or `seed-data` when preparing test fixtures. The **`profiles`** property marks **optional** services so Compose includes them in the model only when the corresponding profile is activated.

An easy pitfall is that **profiles and `depends_on` are two different mechanisms**. A service might be activated by the `test` profile while depending on a service placed in the `debug` profile. If the current configuration does not activate the dependency service, Compose may report an **invalid model** before even attempting a connection. Conversely, a service **without profiles** is always in the default set and is usually the right place for core dependencies.

This lesson belongs to the **Profiles and Optional Services** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is **verifying the entire dependency graph across every profile combination**, rather than merely reading each service's `profiles` list. You will build a small stack with a network, HTTP healthcheck, debug service, and test runner; observe the situation where **enabling only `test` misses the `debugger` dependency**, then fix it using the right profile combination or an architectural redesign.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Distinguish services **always active by default** from services with `profiles:`.
2. Explain why a service with `profiles: [debug, test]` is normally activated by **debug OR test**, rather than requiring both.
3. Predict which services join the model when using `--profile` or `COMPOSE_PROFILES`.
4. Identify which `depends_on` relationships are **valid, missing a dependency, or requiring extra profiles**.
5. Understand the difference between **enabling a profile**, **explicitly targeting a single service**, and **pulling in dependencies**.
6. Combine `depends_on: condition: service_started`, `service_healthy`, and `service_completed_successfully` for their intended purposes.
7. Separate errors caused by **a service filtered out by profiles** from DNS, network, credential, or unhealthy application errors.
8. Validate using `docker compose config`, `config --profiles`, `ps`, and a runnable lab.
9. Design profiles for debug, seeding, and integration tests without accidentally exposing ports or deleting persistent data.

**Prerequisites:** Working Docker Engine or Docker Desktop and Docker Compose plugin; ability to pull `python:3.12-alpine` and `alpine:3.20`. Commands and tokens in this lesson are strictly for a local lab; never use production data.

## 2. Profiles Determine Whether a Service Joins the Model

Simple example:

```yaml
services:
  api:
    image: python:3.12-alpine

  debugger:
    image: alpine:3.20
    profiles:
      - debug

  integration:
    image: alpine:3.20
    profiles:
      - test
```

Here:

- `api` **does not declare `profiles`**, so it belongs to the **default Compose model**.
- `debugger` joins the model only when a matching `debug` profile is activated or the service is explicitly targeted via CLI rules.
- `integration` works similarly for the `test` profile.
- Profiles are a **service filter when building the model**, not container environment variables, Docker networks, container labels, or access grant mechanisms.

When calling:

```bash
docker compose up -d
```

with no profile activated, default services like `api` are selected, while profiled services do not start automatically merely for being present in the YAML.

Activating `debug`:

```bash
docker compose --profile debug up -d
```

brings services matching the `debug` profile into the model, **alongside** unprofiled services.

### 2.1. Multiple Profiles on One Service Have OR Semantics

```yaml
services:
  telemetry:
    image: alpine:3.20
    profiles:
      - debug
      - test
```

The `telemetry` service is activated if **at least one** of the `debug` or `test` profiles is enabled.

| Enabled profile(s) | Is `telemetry` eligible for selection? |
| --- | --- |
| None | No |
| `debug` | Yes |
| `test` | Yes |
| Both `debug` and `test` | Yes |

**Do not confuse a profile list with an AND condition.** `profiles: [debug, test]` does not mean "start only when both `debug` and `test` are enabled." If a custom AND condition is needed, build external orchestration logic or split services/profiles appropriately.

### 2.2. Profiles Do Not Secure Services

A debug service with the `debug` profile **is not automatically protected** when the profile is enabled. If it declares:

```yaml
ports:
  - "8088:8080"
```

the host port may be published on multiple interfaces depending on Docker/platform settings. For tools intended only for local use, consider binding:

```yaml
ports:
  - "127.0.0.1:8088:8080"
```

or **not publishing any port** if only other containers on the same network need access. Profiles are an **activation** mechanism, not a firewall, RBAC, secrets manager, or authentication.

## 3. `depends_on` Creates Edges in the Dependency Graph

This declaration:

```yaml
services:
  api:
    image: python:3.12-alpine

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - api
```

means `integration` depends on `api`. If `integration` is selected, Compose must resolve the `api` dependency in the final model. Because `api` has no profile, it is a **profile-stable** dependency.

With long syntax:

```yaml
depends_on:
  api:
    condition: service_healthy
```

Compose is also instructed to wait for `api` to report healthy via its healthcheck **before starting** the dependent under that condition.

**Two separate questions:**

1. **Presence:** Is the target service of `depends_on` activated in the current service set?
2. **Readiness:** Once the service is present and started, is `service_started`, `service_healthy`, or `service_completed_successfully` satisfied?

If the dependency service is **absent due to profiles**, tweaking its healthcheck cannot fix the graph. First make the model **valid** by enabling the relevant profile or redesigning the relationship.

### 3.1. Dependency and Profile Diagram

```mermaid
flowchart LR
    A["api — no profile"] --> D["debugger — profile debug"]
    A --> T["telemetry — debug OR test"]
    A --> I["integration — profile test"]
    D --> I
```

Arrows in this diagram mean **"the service on the right depends on the service on the left"**.

- `debugger` needs `api`.
- `telemetry` needs `api`.
- `integration` needs **both `api` and `debugger`**.

This graph intentionally introduces a **cross-profile dependency**: `integration` has the `test` profile, whereas `debugger` has only `debug`. When enabling only `test`, you must spot the missing `debugger → integration` edge.

## 4. Matrix for Checking Each Profile Combination

Consider the four-service model:

| Service | Profile declaration | Dependencies |
| --- | --- | --- |
| `api` | Undeclared | None |
| `debugger` | `debug` | `api` |
| `telemetry` | `debug, test` | `api` |
| `integration` | `test` | `api` and `debugger` |

To analyze, apply this sequence:

1. Include **every service without a profile** in the selected set.
2. Add services that have **at least one profile** matching the enabled profiles.
3. For **each selected service**, check every required `depends_on` edge.
4. If a dependency was excluded from the model, that combination **fails dependency constraints** and can cause Compose to report an invalid project.
5. Once the model is valid, proceed to check readiness/healthchecks and runtime connectivity.

### 4.1. Result Table for the Lab

| Enabled profile(s) | Expected selected services | Graph evaluation |
| --- | --- | --- |
| No profile | `api` | **Valid** |
| Only `debug` | `api`, `debugger`, `telemetry` | **Valid** |
| Only `test` | `api`, `telemetry`, `integration` | **Invalid**: `integration` needs `debugger`, yet `debugger` is not activated |
| `debug` + `test` | All four services | **Valid** |
| All profiles | All four services | **Valid** |

**Important point:** this evaluates commands selecting **the entire activated application**, such as `docker compose --profile test up -d`. When **explicitly targeting a single service** (such as `run telemetry`), Compose uses a different targeting mechanism analyzed later; do not apply the table above mechanically to every command.

### 4.2. Why Does Enabling Only `test` Fail?

Because profile rules include `integration` in the model while excluding `debugger`. `depends_on` **is not a promise that every dependency's profile will be enabled automatically for the whole application**.

Across different profile combinations, a Compose file can completely legitimately be:

- Valid when **no profile is enabled**.
- Valid when **`debug`** is enabled.
- Invalid when **`test` alone** is enabled.
- Valid again when **both `debug` and `test`** are enabled.

Therefore, running `docker compose config --quiet` on only the default configuration **is not enough to prove** every profile combination is valid.

## 5. CLI: How to Enable Profiles and Discover Services

### 5.1. Enabling with `--profile`

```bash
# debug profile only
docker compose --profile debug up -d

# Both debug and test
docker compose --profile debug --profile test up -d
```

Use one `--profile` per profile name to activate. If you need to run all profiles for an overall check, Docker Compose supports wildcard syntax on appropriate versions:

```bash
docker compose --profile "*" config --services
```

Put `"*"` in quotes so the shell does not expand it into filenames. Avoid using **all** mode to deploy to production if the stack contains debug, migration, or database-reset services that must not run concurrently.

### 5.2. Enabling with `COMPOSE_PROFILES`

If a pipeline already holds a per-environment list of profiles, you can use `COMPOSE_PROFILES`:

```bash
# Example in POSIX shell
COMPOSE_PROFILES=debug,test docker compose config --quiet
```

Or in PowerShell:

```powershell
$env:COMPOSE_PROFILES = "debug,test"
docker compose config --quiet
```

Values are comma-separated; variable assignment syntax depends on the shell. **Do not mix multiple mechanisms at once and guess by intuition**: verify actual values in the CI environment and use `docker compose config` to inspect the model Compose processes.

A common CI mistake is a runner keeping `COMPOSE_PROFILES=test` from a prior step, causing `docker compose up -d` to accidentally launch the test runner even though the author thought it was running the default stack.

### 5.3. Using `config` Commands to Validate

```bash
docker compose config --quiet
docker compose config --profiles
docker compose config --services
docker compose --profile debug config --quiet
docker compose --profile debug --profile test config --quiet
```

- `config --quiet` validates the model/configuration without printing all rendered YAML.
- `config --profiles` shows defined profile names.
- `config --services` lists services in the selected model as supported by the CLI.
- To analyze the `test`-missing-dependency case, run `--profile test config --quiet` by itself and examine the **error or diagnostic from your Compose version** instead of assuming that profile always works.

**Security:** on real stacks, `docker compose config` without `--quiet` can print interpolated environment variable values. Never post full configs containing secrets to CI logs or public issues.

## 6. Explicitly Targeting a Profiled Service Differs from Enabling the Whole Profile

Docker Compose has a mechanism to **run a directly targeted service** with commands like:

```bash
docker compose run --rm telemetry sh -c 'echo telemetry-one-off'
```

Even though `telemetry` is profiled, a command **explicitly targeting `telemetry`** can select it without you manually enabling the profile. Compose still evaluates the target's required dependencies (`api` in the lab).

**Yet this is not a request to "start every service sharing a profile with `telemetry`."** Another service in the `debug` or `test` profile that is **not a dependency** does not automatically become a target just because it shares the profile name.

Distinguish three goals:

| Goal | Example command | What to expect |
| --- | --- | --- |
| Spin up every service matching `debug` | `docker compose --profile debug up -d` | All services selected by `debug` and defaults |
| Run one specific tool | `docker compose run --rm telemetry ...` | Runs a one-off container for the target, evaluating dependencies |
| Run all tools in `test` and `debug` | `docker compose --profile debug --profile test up -d` | All services eligible under both profiles |

**Cross-dependency note:** if the target needs a service located in another profile, the predictable and operationally recommended approach is to **explicitly enable all required profiles** and validate with `config --quiet`. Do not build critical workflows on the assumption that every service referenced in any configuration form will be activated automatically.

### 6.1. `run` Is Not the Same as `up`

`docker compose run --rm integration` creates a **one-off container** to execute a task; it is not the default way to stand up a long-running stack like `up -d`. Some behaviors such as publishing service `ports` differ between `run` and `up`, and `run --rm` removes the one-off container upon completion.

Use `run` for integration tests, migrations, or intentional administrative tools. Use `up` for background services like APIs, queues, and databases.

## 7. Hands-on Lab: Detecting Cross-Profile Dependencies with Four Services

The lab has one always-on HTTP API service, one debug tool, one shared observability service, and one test runner. We intentionally make the test runner depend on the debugger to observe **a model error when enabling only `test`**.

### 7.1. Creating `compose.yaml`

Create the `profile-deps-lab` directory and save only `compose.yaml`:

```yaml
name: profile-deps-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                status = 200 if self.path == "/health" else 404
                body = b"ready\n" if status == 200 else b"not-found\n"
                self.send_response(status)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, fmt, *args):
                print("http-request-handled", flush=True)

        print("api-started", flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:8080:8000"
    networks:
      - lab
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

  debugger:
    image: alpine:3.20
    profiles:
      - debug
    depends_on:
      api:
        condition: service_healthy
    command: ["sh", "-c", "echo debugger-started; while true; do sleep 3600; done"]
    networks:
      - lab

  telemetry:
    image: alpine:3.20
    profiles:
      - debug
      - test
    depends_on:
      api:
        condition: service_healthy
    command: ["sh", "-c", "echo telemetry-started; while true; do sleep 3600; done"]
    networks:
      - lab

  integration:
    image: python:3.12-alpine
    profiles:
      - test
    depends_on:
      api:
        condition: service_healthy
      debugger:
        condition: service_started
    command:
      - python
      - -c
      - |
        from urllib.request import urlopen

        with urlopen("http://api:8000/health", timeout=5) as response:
            if response.status != 200:
                raise SystemExit(1)
            print("integration-pass", response.status, flush=True)
    networks:
      - lab

networks:
  lab:
```

### 7.2. Explaining the Configuration

- `api` **has no profile**, so it is the core service with an HTTP healthcheck on container port `8000`.
- `ports: ["127.0.0.1:8080:8000"]` publishes the API only on the host loopback. Other services on the same Docker network still call `http://api:8000/health`.
- `debugger` is in the `debug` profile and depends on `api` reaching `service_healthy`.
- `telemetry` has **two profiles: `debug` and `test`**. It can be selected when **either** is enabled; it depends only on unprofiled `api`.
- `integration` is in the `test` profile and depends on `api` being healthy **and** `debugger` being started.
- `service_started` on `debugger` only requires the debug container to have started, **without requiring a healthcheck** (the lab's debugger defines no healthcheck).
- The `integration` container is a **short-lived test job**: it performs one HTTP request and exits with code `0` on success, rather than running permanently in the background.
- The services share the `lab` network to prove traffic and DNS are not obscured by multi-network configs. The profile error here is a **service-selection model error**, not a DNS error.
- There are no named volumes, real credentials, or real secrets. In real stacks, database volumes and secrets must be managed independently; profiles do not replace them.

### 7.3. Step A — Default Run

In the lab directory:

```bash
docker compose version
docker compose config --quiet
docker compose config --profiles
docker compose up -d
docker compose ps
```

**Expected:** `api` runs and after a few probes transitions to `healthy`. `debugger`, `telemetry`, and `integration` do not appear as running services merely for being defined in the file.

Test HTTP from the host:

```bash
curl -fsS http://127.0.0.1:8080/health
```

Result:

```text
ready
```

If your PowerShell aliases `curl`, call `curl.exe -fsS http://127.0.0.1:8080/health`. If host port `8080` is occupied, change the **host port** on the left side of `ports`; do not change target `8000` unless you also update the HTTP server and healthcheck.

### 7.4. Step B — Enable `debug`

```bash
docker compose --profile debug config --quiet
docker compose --profile debug up -d
docker compose --profile debug ps
```

**Expected:** `api`, `debugger`, and `telemetry` all run. `integration` belongs to `test`, so it is **not** selected by this command.

Inspect non-sensitive logs:

```bash
docker compose --profile debug logs --tail=20 debugger
docker compose --profile debug logs --tail=20 telemetry
```

You should normally see `debugger-started` and `telemetry-started`. This shows `telemetry` only needs **`debug` OR `test`** to be selected.

### 7.5. Step C — Enable Only `test` and Predict the Error Before Running

To evaluate the error profile, run the configuration check command:

```bash
docker compose --profile test config --quiet
```

**Expected with the lab model:** Compose detects that `integration` is enabled by `test`, yet its required dependency `debugger` belongs solely to `debug` and is absent from the active service set. The command may return an error equivalent to **service `integration` depends on `debugger`, which is excluded by profile**, though **the exact wording varies by Compose version**.

**You do not need `up` to prove this error.** Once `config --quiet` reports the project is invalid, fix the configuration/profiles before creating containers. Even if a particular Compose version does not error at `config`, still evaluate the graph, inspect the `up` outcome, and do not assume a filtered dependency becomes valid.

Why isn't `telemetry` the cause? It carries both `debug` and `test`, so it was eligible when `test` was enabled. **The broken edge is `integration → debugger`**, not `integration → api` or `telemetry → api`.

### 7.6. Step D — Enable Both `debug` and `test`

```bash
docker compose --profile debug --profile test config --quiet
docker compose --profile debug --profile test up -d
docker compose --profile debug --profile test ps -a
```

**Expected:**

- `api` is running and healthy.
- `debugger` is running.
- `telemetry` is running.
- `integration` runs once, prints a success message, and **may appear as exited with code 0** because it is a test job, not a background server.

Inspect the test log:

```bash
docker compose --profile debug --profile test logs integration
```

Expected result:

```text
integration-pass 200
```

**Do not call `integration` "broken" just because it `exited`** if its exit code is `0` and the test task finished. Distinguish a job completing successfully from a server crashing abnormally.

### 7.7. Step E — Intentionally Re-run the Integration Test

```bash
docker compose --profile debug --profile test run --rm integration
```

`run --rm` creates a one-off container for `integration` and deletes it upon completion; it still uses the `api` service network and relies on the appropriate dependencies. When the test passes, you will see:

```text
integration-pass 200
```

When a test runner needs to run multiple times in CI, `run --rm` is usually clearer than expecting `up -d` to automatically rerun an already-exited job container. Include the required profiles to avoid unpredictable dependency configurations.

### 7.8. Step F — Test Explicitly Targeting `telemetry`

When you need to run one specific tool without spinning up every service in the same profile:

```bash
docker compose run --rm telemetry sh -c 'echo telemetry-one-off'
```

Expected result:

```text
telemetry-one-off
```

This command **explicitly targets** `telemetry`. It does not mean every service belonging to `debug` or `test` must run just because `telemetry` is tagged with both. Depending on containers already started in earlier steps, you may still see services lingering from an old `up`; **do not treat pre-existing container state as proof that Compose automatically enabled additional profiles**.

### 7.9. Clean Up the Lab

Use the full set of profiles activated during the lab:

```bash
docker compose --profile debug --profile test down
```

This lesson declares no named volumes. When applying this to a real stack with PostgreSQL or Redis on persistent volumes, **never use `down -v` to "reset a profile"**, because it can wipe project data.

## 8. Three Ways to Handle Cross-Profile Dependencies

Current example:

```yaml
services:
  debugger:
    profiles: [debug]

  integration:
    profiles: [test]
    depends_on:
      - debugger
```

There are three design approaches depending on real requirements.

### 8.1. Approach 1 — Explicitly Enable All Related Profiles

If the integration test **genuinely needs** `debugger` to run:

```bash
docker compose --profile debug --profile test up -d
```

This fixes the **activation workflow** without modifying the file. Appropriate when tests are an internal task run only in a specific workflow; document this command in the pipeline so it is not forgotten.

**Drawback:** `--profile debug --profile test` starts **every** service carrying those profiles, potentially including unnecessary debug UIs/agents. Evaluate resources, network ports, and security.

### 8.2. Approach 2 — Keep Truly Core Dependencies Outside Profiles

If `debugger` is actually something every integration test always needs, consider extracting its **core capability** into an unprofiled service:

```yaml
services:
  test-support:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]

  debugger-ui:
    image: alpine:3.20
    profiles: [debug]
    depends_on:
      - test-support

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - test-support
```

This is an **illustrative architectural pattern**; the Alpine sleep commands simply keep containers alive to explain dependencies, not a real test system. The idea is moving **capabilities required by tests** into a stable `test-support` service so an optional debug UI does not become a mandatory dependency.

**Trade-off:** an unprofiled service is selected by default and can consume resources. If `test-support` is needed only in CI, it can instead use profiles tailored specifically to those workflows rather than running in every environment.

### 8.3. Approach 3 — Reorganize Profiles for Services Truly Used Together

If `debugger` must always run during testing, let it participate in both profiles:

```yaml
services:
  debugger:
    image: alpine:3.20
    profiles: [debug, test]

  integration:
    image: alpine:3.20
    profiles: [test]
    depends_on:
      - debugger
```

When `test` is enabled, both `debugger` and `integration` are selected together. The dependency graph becomes valid in that combination.

**Warning:** adding `test` to `debugger`'s profile also causes it to run on **every `test` activation**. Only make this change if that is your true operational intent. If the debugger exposes ports or holds high administrative privileges, separate roles or restrict networks/privileges instead of dragging a privileged tool into CI.

### 8.4. Do Not "Fix" by Blindly Deleting Dependencies

If a test genuinely needs a component, removing `depends_on` just so `config` stops complaining merely **pushes the problem from model-build time to runtime**: the test may call an unstarted service, fail to connect, or read unprepared data.

Similarly, passing `--no-deps` can bypass required orchestration for a one-off job, yet **does not prove** the system prepared dependencies properly. Only use it when the operator knows for certain dependencies already exist and are ready via another mechanism.

## 9. `depends_on` Has Three Distinct Conditions

For a dependency **already selected** in a valid model, the long syntax expresses wait levels:

| Condition | Meaning | Example |
| --- | --- | --- |
| `service_started` | Wait for the dependency container **to be started** | Debug tool without a healthcheck |
| `service_healthy` | Wait for the dependency to become **healthy** per healthcheck | API, database, message broker |
| `service_completed_successfully` | Wait for a dependency job **to finish successfully** | Migration, data seeding, init task |

Conceptual example for tests requiring a seed step:

```yaml
services:
  db:
    image: postgres:16-alpine
    # Must add proper init/healthcheck/secrets/volume configuration.

  seed:
    image: example/seed-job:1.0
    profiles: [seed]
    depends_on:
      db:
        condition: service_healthy

  integration:
    image: example/integration-tests:1.0
    profiles: [test]
    depends_on:
      seed:
        condition: service_completed_successfully
```

**Not a standalone runnable example:** `example/...` images are placeholders only; the DB is not fully configured. This relationship illustrates two distinct checks:

1. When enabling only the `test` profile, is `integration`'s `seed` dependency activated?
2. If both `test` and `seed` are enabled, does the `seed` job finish with **exit code 0** before `integration` starts?

Do not use `service_started` for a migration when the real requirement is **completing successfully**; nor misuse `service_completed_successfully` for a background service that never exits.

### 9.1. Neither Healthchecks Nor Profiles Replace Reconnection Logic

Starting `integration` after `api` is healthy does not guarantee every subsequent request succeeds. The API can still crash, the DB can drop connections, or tokens can expire. Applications and tests need bounded timeouts/retries, and healthchecks must be meaningful without leaking secrets.

Mechanisms to keep conceptually separate:

- **Profile:** is the service selected to join the model?
- **`depends_on`:** once selected, which dependencies must be ordered/waited on?
- **Healthcheck:** does the process/endpoint inside the container pass its probe?
- **DNS/network:** do two containers share a network and resolve service names?
- **Secrets/credentials:** is the consumer permitted to log in or call the API?
- **Volume:** is persistent storage still mounted at the expected path?
- **Restart policy:** how does the Engine respond when the main process exits? Unhealthy status does not trigger normal restart policies on its own.

## 10. Validating via the Graph Before Deployment

In a real multi-profile stack, do not test only the default `docker compose up -d` command. Build **a matrix of combinations the team actually uses**.

### 10.1. Evaluation Procedure

For each combination such as `none`, `debug`, `test`, `debug+test`, and `ci+seed`:

1. List **services without profiles**.
2. Add services with at least one enabled profile.
3. For each service, list `depends_on` and verify **target service names are selected**.
4. If a dependency is missing, classify it: **profile design bug** vs. **command argument error**.
5. If none are missing, verify `condition` (`started`, `healthy`, `completed successfully`).
6. Inspect `ports` and networks of all enabled services; debug profiles can expose unintended interfaces.
7. Inspect bind mount paths, secrets, and named volumes used by optional services.
8. Run `config --quiet` for that combination; only if valid should you run `up`/`run` as intended.

Validation commands:

```bash
docker compose config --profiles
docker compose config --quiet
docker compose --profile debug config --quiet
docker compose --profile test config --quiet
docker compose --profile debug --profile test config --quiet
```

The fourth command is the **intentional negative test case** in the lab: the error shows that the profile combination fails to satisfy dependencies.

### 10.2. Matrix Ready for CI Documentation

| Workflow | Profiles | Required dependencies | Verification tasks |
| --- | --- | --- | --- |
| Basic dev | None enabled | API and core components | `config --quiet`, HTTP smoke check |
| Debugging | `debug` | Debug tools → core API | `config --quiet`, inspect debug ports |
| Integration test | `test + debug` in lab | Test runner → debugger → API | Validate model, run test, read exit code |
| Seed data | `seed` and other profiles if required by job | Seed → healthy DB | Verify idempotency and preserved data |
| Full CI | Profiles allowed on runner | All required edges resolved | Pin CLI commands, images, and test data |

Do not enable `"*"` by default on every CI run. Profiles named `dangerous-tools`, `reset`, or `manual` may be restricted to specially approved workflows.

## 11. Common Errors and Remedies

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `docker compose up -d` does not start `debugger` | `debugger` has `profiles: [debug]`, profile not enabled | Use `--profile debug` or target explicitly if appropriate |
| Enabling only `test` reports missing dependency service | Test runner needs `debugger`, which belongs only to `debug` | Enable both profiles or reorganize dependencies |
| Service with `profiles: [debug, test]` runs when only `debug` is enabled | Matching one element suffices (**OR**) | Expected behavior, not a bug |
| Default `config --quiet` passes yet `--profile test` errors | Selected service sets differ | Check **every** real profile combination |
| `run telemetry` works yet `debugger` does not auto-start | Explicit targeting differs from enabling the whole profile group | If `debugger` is needed, declare a real dependency or enable the profile intentionally |
| Debug service still running after a command without the profile | Container from an earlier run persists; new command does not necessarily clean old state | Check `ps -a` and clean up the project deliberately |
| `depends_on: service_healthy` blocks optional service | Dependency not yet healthy or probe is wrong | Check healthcheck, logs, and tools present in the image |
| Test runner exits with code 0, `ps` shows exited | Short-lived job completed successfully | Inspect `logs` and exit code; do not treat `exited 0` as an error |
| Test runner gets `no such host` calling API | Could be wrong network/service name, **not necessarily a profile error** | Confirm API is selected, then check shared network/DNS |
| API is healthy yet integration gets 401 | Wrong credentials/permissions, not profiles | Inspect secrets and auth; do not log tokens |
| Debug tool accidentally exposes port to LAN | `ports` binds all interfaces when profile is enabled | Do not publish unless needed; use loopback, firewall, and auth |
| CI unexpectedly enables `test` profile | `COMPOSE_PROFILES` leftover in runner environment | Inspect actual env, pin CLI arguments |
| `--profile "*"` launches unwanted job | Wildcard selects all profiles | Use only in controlled validation environments |
| `--no-deps` causes migration/test failure | Skipped dependency preparation step | Use proper `depends_on` or confirm dependency is already ready |
| Edited YAML then ran only `docker compose restart` | Restart does not apply container/profile model changes | Use `up -d` for new configuration; inspect real containers |
| Deleted volume to "fix" profile dependency | Confused model structure with runtime data | Never use `down -v`; fix profiles or flags |

### 11.1. Short Diagnostic Sequence

1. **Read actual profiles:** which `--profile` flags are on the CLI; is `COMPOSE_PROFILES` set?
2. **Check the model:** `docker compose ... config --quiet` with the exact profile combination.
3. **Find the broken edge:** which service is activated and which unselected service does it `depends_on`?
4. **Fix the structure:** enable missing profiles or redesign services/profiles—do not mask with `--no-deps` when genuinely required.
5. **Check readiness:** are healthchecks passing? `docker compose ps -a` and `logs`.
6. **Check network/credentials:** if the model is valid yet the app still fails, verify DNS, target port, secrets, and permissions.
7. **Check data:** are named volumes and bind mounts pointing to the right paths?
8. **Clean up purposefully:** use `down` with the right profile combination; avoid wiping data with `-v` unless truly intended.

### 11.2. Distinguishing Three Error Types with Similar-Looking Messages

**Profile/model error:** Compose reports `integration` depends on `debugger`, which is not activated. Usually appears **before creating containers**.

**Startup/readiness error:** Compose selected both services, yet waiting for `api` to become healthy failed. Investigate endpoints, ports, healthchecks, and logs.

**Network/runtime error:** Both services are running, yet a client calling `http://api:8000/health` receives timeout/DNS error/401. Investigate networks, listening processes, credentials, and application code; enabling more profiles is unlikely to fix it.

Separating the layers prevents changing the wrong port, wiping volumes, or disabling healthchecks when the real issue is simply an incomplete profile combination.

## 12. Designing Profiles for Development and CI

### 12.1. Core and Optional Service Groups

A solid layout usually has:

- **Core** without profiles: services virtually every workflow truly needs, like `api` or `db` when the stack always relies on them.
- **Debug**: observability utilities, helper shells, admin GUIs; do not publish ports by default and never grant arbitrary Docker socket access.
- **Test**: test runners, mock services, fixture loaders; exit codes indicate test outcomes.
- **Seed/Migration**: data preparation or schema upgrade jobs; guarded against invalid reruns, with backups and scoped permissions.
- **Optional observability**: collectors or tracers enabled only when needed, potentially appearing in more than one profile if intended by design.

Do not force every component into a profile merely because "profiles feel more flexible." Putting a core service's required dependency into an environment-specific profile can make the default run **invalid**.

### 12.2. Profiles Do Not Create Isolated Security Environments

Enabling a profile does not grant a separate network, new volume, or new secrets unless declared. Two services can still share the same database/named volume and Docker host. Therefore:

- Do not use profiles to separate production credentials from test credentials; supply secrets per environment and service.
- Do not run destructive seeders against a shared named volume holding data that must be preserved.
- Publish debug dashboards only to loopback or controlled networks.
- Use appropriate volumes and project names so data does not bleed across test runs.
- Keep healthchecks meaningful; `service_healthy` only coordinates initial startup.
- Explicitly document allowed profiles per pipeline; avoid wildcards in uncontrolled environments.

## 13. Self-Check Exercises

**Question 1.** Is a service without `profiles` selected when calling `docker compose up -d` with no profiles enabled?

**Answer:** Yes. It is a default service and normally belongs to the set of services started in an application-wide `up` command.

**Question 2.** Does `profiles: [debug, test]` mean both `debug` and `test` must be enabled?

**Answer:** No. Matching **at least one profile** makes the service eligible for selection.

**Question 3.** `integration` has `profiles: [test]` and `depends_on: debugger`, while `debugger` has only `profiles: [debug]`. What is wrong with `docker compose --profile test up -d`?

**Answer:** `integration` is selected while `debugger` is filtered out of the model. This is an unsatisfied cross-profile dependency; Compose normally reports an invalid model.

**Question 4.** How does enabling `--profile debug --profile test` help in the example above?

**Answer:** Both `integration` and `debugger` are selected, so the dependency edge between them can be satisfied. Runtime/readiness still needs verification afterward.

**Question 5.** `telemetry` belongs to both `debug` and `test`, depending only on unprofiled `api`. Does enabling `debug` pull in `integration`, which belongs only to `test`?

**Answer:** No. Selecting `telemetry` via `debug` does **not** automatically select every service in `test`; only services eligible under active profiles and command targets are evaluated.

**Question 6.** Does default `docker compose config --quiet` passing prove `--profile test` also passes?

**Answer:** No. The selected service set changes per profile, so every profile combination actually used must be validated.

**Question 7.** Does explicitly targeting `docker compose run --rm telemetry ...` mean all services sharing profiles with `telemetry` run automatically?

**Answer:** No. Targeting a single service differs from enabling an entire profile; Compose evaluates the target and related dependencies without starting every service sharing a profile by default.

**Question 8.** Does `depends_on: api: condition: service_healthy` fix `api` being excluded from the model by a profile?

**Answer:** No. `api` must be present first; `service_healthy` only coordinates startup once the dependency is selected and has a healthcheck.

**Question 9.** A seed job must finish successfully before tests can start. Which condition should you use?

**Answer:** `service_completed_successfully`, while ensuring the seed job is activated in that profile combination and does not unintentionally alter data.

**Question 10.** If a test job shows `Exited (0)` in `ps -a`, can that be the expected result?

**Answer:** Yes. It is a short-lived job that completed successfully; unlike a crashed background server or a test returning an error exit code.

**Question 11.** Can `COMPOSE_PROFILES=test` in CI affect a `docker compose up -d` command that passes no `--profile` flag?

**Answer:** Yes. Environment variables can activate profiles; control the pipeline environment and inspect the model being processed.

**Question 12.** Why should you not add the `debug` profile to every CI job via `--profile "*"`?

**Answer:** Wildcards can activate services with admin ports, privileged tools, seed/reset tasks, or unauthorized jobs. Enable only the profiles needed.

**Question 13.** A service in the `test` profile cannot resolve hostname `db`. Can you immediately conclude the DB profile is missing?

**Answer:** No. First check whether the model selected `db`, then verify both services share a network, use the right name and port, and the DB process is ready.

**Question 14.** Why is `down -v` not a fix for dependency errors between profiles?

**Answer:** `down -v` can wipe data in named volumes, whereas profile errors are model and service-selection errors. Fix `profiles`, `depends_on`, or activation arguments instead.

## 14. Checklist for Reviewers and Operators

- [ ] Should core services genuinely **declare no profile**?
- [ ] Are profile names consistent across dev, CI, and CLI commands?
- [ ] Do I understand `profiles: [a, b]` is **OR**, not AND?
- [ ] Have all profile combinations actually used been validated with `config --quiet`?
- [ ] Is no selected service left with a mandatory dependency sitting in an inactive profile?
- [ ] Do all `service_healthy` dependencies have meaningful healthchecks that do not leak secrets?
- [ ] Do jobs that must finish use `service_completed_successfully` instead of only `service_started` when appropriate?
- [ ] Are one-off `run --rm` and stack `up -d` commands used for their intended purposes?
- [ ] Is it confirmed that `COMPOSE_PROFILES` or `--profile` flags in CI are not inherited unintentionally?
- [ ] Do debug services avoid publishing broad ports or holding unnecessary admin privileges?
- [ ] Are named volumes, bind mounts, and secrets prevented from being improperly shared between test profiles and production environments?
- [ ] Have profile model errors been distinguished from healthcheck, DNS, TCP, and authentication errors?
- [ ] Does environment cleanup avoid `down -v` when data must be preserved?

## 15. Summary

- **Profiles are a service selection filter**, not networking, access permissions, or a readiness mechanism.
- **No profile**: service is selected in the default model. **With profile**: service is selected when a matching profile is enabled or when explicitly targeted per CLI rules.
- **Multiple profiles on one service operate as OR**: matching just one profile suffices.
- **`depends_on` does not automatically enable all profiles**. When a service is activated while a required dependency is excluded, the profile combination can be invalid.
- **Test across a matrix**: default, debug, test, debug+test, and all real workflows used.
- **Service targeting and profile activation differ**: `run telemetry` does not start every same-profile service by default.
- **`service_started`, `service_healthy`, and `service_completed_successfully`** control different wait conditions and only apply after dependencies are selected.
- **A valid model does not guarantee the application works**: DNS/networking, healthchecks, secrets, volumes, and proper retries are still required.
- **Profiles do not protect debug tools** once enabled; publish only needed ports, control credentials, and prevent unintended destructive jobs.

### Official Docker Documentation

- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/): selecting profiles, `--profile`, `COMPOSE_PROFILES`, service targeting, dependencies, and `down` behavior.
- [Docker Docs — Compose Specification: Profiles](https://docs.docker.com/reference/compose-file/profiles/): active/inactive model, missing dependency examples on mismatched profiles, service references.
- [Docker Docs — Compose Services: `profiles`](https://docs.docker.com/reference/compose-file/services/#profiles): syntax, valid profile names.
- [Docker Docs — `docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): `--quiet`, `--services`, `--profiles`, and model validation.
- [Docker Docs — `docker compose` CLI reference](https://docs.docker.com/reference/cli/docker/compose/): profile and project selection, CLI environment.
- [Docker Docs — Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, healthchecks, and startup orchestration scope.
- [Docker Docs — Workload Specification: `depends_on`](https://docs.docker.com/reference/compose-file/workload-spec/#depends_on): short/long form, `service_healthy`, and `required`.
- [Docker Docs — `docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/): running one-off services and dependencies.
- [Docker Docs — `docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): resource cleanup and `--volumes` impact.

By checking **both the selected service set and `depends_on` edges** for every profile combination, you catch errors like "enabling only `test` misses `debugger`" right at model validation time instead of confusing them with network or healthcheck errors. That provides the foundation for Compose to manage optional services deliberately, reproducibly, and more safely.
