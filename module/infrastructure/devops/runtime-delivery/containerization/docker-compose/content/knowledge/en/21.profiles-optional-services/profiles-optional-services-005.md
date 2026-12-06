# Understanding Behavior When Directly Targeting a Profiled Service

A Docker Compose stack may include services needed only in certain situations: an administrative interface, a debugging tool, a data migration task, integration checks, or a log viewer. If every service starts every time `docker compose up` runs, the development environment wastes resources and easily exposes unnecessary ports or tools. Compose solves this with **`profiles`**: assigning one or more profile labels to optional services and activating them only when needed.

There is one special behavior that is very easy to misunderstand: **when explicitly targeting a profiled service with a suitable Compose command, you do not necessarily have to enable that profile first**. Compose allows operating on the directly targeted service, yet that **does not mean every service sharing the same profile will be started**. For container-creating/running commands like `up <service>` or `run <service>`, Compose evaluates the target service and its required dependencies rather than treating the entire profile as a mandatory group to launch.

This lesson belongs to the **Profiles and Optional Services** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The focus is accurately understanding **directly targeting a profiled service**, contrasting it with enabling profiles via `--profile` or `COMPOSE_PROFILES`, checking dependencies, and avoiding misuse in stacks with services, networks, volumes, secrets, healthchecks, and persistent data in development or integration testing environments.

## 1. How Does a Profiled Service Differ from a Default Service?

Consider a short configuration:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]

  debugger:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
    profiles:
      - debug
```

`api` **has no `profiles`**, so it belongs to the project's default service group. `debugger` has `profiles: [debug]`, making it an optional service under normal execution.

With no profile enabled and no target service specified:

```bash
docker compose up -d
```

Compose starts the default service group; in the example above, `api` is selected while `debugger` does not start automatically. That **does not mean the `debugger` definition was removed from the file**, nor does it mean it is forbidden to run. It remains a valid service that can be selected when needed.

If you enable the profile:

```bash
docker compose --profile debug up -d
```

Compose selects both default services and those belonging to the `debug` profile. The `profiles` field is responsible for **selecting the set of services participating in the runtime model**, not changing images, networks, or mount paths.

### A Profile Is a Service Selection Label, Not a Separate Project

A service can belong to multiple profiles:

```yaml
services:
  reporter:
    image: alpine:3.20
    command: ["sh", "-c", "echo REPORT"]
    profiles:
      - tools
      - integration
```

This service becomes eligible when **any one** of the `tools` or `integration` profiles is activated. Those labels do not create two independent containers or two different Docker networks. Project name, service name, and resource lifecycle are still governed by the Compose configuration and actual commands.

Profiles should not be treated as a security barrier. Once running, an optional container still retains the networks, mounts, environment variables, secrets, and host ports declared for that service. Profiles only control whether the service is selected to run; they **do not revoke privileges** of a running container.

## 2. Key Behavior: Directly Targeting a Profiled Service

Suppose three services share the same profile:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]

  debugger:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
    profiles: ["debug"]
    depends_on:
      - api

  inspector:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
    profiles: ["debug"]
```

Without enabling the `debug` profile, run:

```bash
docker compose up -d debugger
```

This is a **command directly targeting the `debugger` service**. Compose allows starting the targeted service even when its profile has not been activated, while also resolving its `api` dependency. `inspector`, despite belonging to the same `debug` profile, **is not started automatically just because it shares the label**.

Conversely:

```bash
docker compose --profile debug up -d
```

Because the `debug` profile is enabled for the full `up` command without restricting the target service, both `debugger` and `inspector` can be started alongside `api`.

**Two concepts must be kept separate:**

1. **Explicit targeting:** a service name appears as a command argument, such as `up -d debugger`. That service can be selected even if its profile is not enabled.
2. **Profile activation:** `--profile debug` or `COMPOSE_PROFILES=debug` allows **all matching services** to join the service set of an untargeted command.

In short: **"allowing a profiled service to run" does not mean "enabling every service in the same profile."**

### Comparison Table of Common Commands

Assume `api` is a default service, `debugger` and `inspector` both belong to `debug`, and `report` belongs to `tools`:

| Command | Service selection meaning |
| --- | --- |
| `docker compose up -d` | Starts default services and their dependencies; does not automatically select `debugger`, `inspector`, or `report`. |
| `docker compose up -d debugger` | Targets `debugger` and required dependencies; does not automatically run `inspector` just for sharing `debug`. |
| `docker compose --profile debug up -d` | Starts default services along with **all eligible services in the `debug` profile**. |
| `docker compose --profile debug up -d debugger` | Still a command **specifying `debugger`**; do not assume `inspector` is also started by a narrowly targeted command. |
| `docker compose run --rm report` | Creates a **one-off container** for `report` even when `tools` is not enabled; does not run all tools in the same profile. |
| `docker compose --profile tools up -d` | Selects the default group and services belonging to `tools`; differs from running a one-off job. |
| `docker compose ps -a` | **Observes** containers only without creating/starting them; may show containers created by earlier actions. |
| `docker compose exec debugger sh` | Executes a command **inside a running `debugger` container**; does not create a new service if the container is not running. |

The scope of dependencies and service selection is also affected by `depends_on`, active profiles, `--no-deps`, and the Compose version. When unsure which services were actually created, check `docker compose ps -a` in a fresh project instead of relying on profile names.

## 3. Distinguishing Three Layers: Definitions, Selected Service Set, and Existing Containers

A very common interpretation error is seeing a service in `docker compose config` and concluding it is running, or not seeing a service started by `up` and concluding it does not exist in the configuration.

```text
compose.yaml
   │
   ├─ Default services: api, datastore
   │
   ├─ Profile debug: debugger, inspector
   │
   └─ Profile tools: report
             │
             ▼
  Profile/arguments of Compose command
             │
             ▼
      Selected service set
             │
             ▼
    Actual containers in Docker
    (may remain from earlier runs)
```

| Concept | What to use to inspect? | What must not be inferred |
| --- | --- | --- |
| Service definition in file | Read Compose YAML, `docker compose config` | Does not prove containers were created. |
| Profile names in the model | `docker compose config --profiles` if CLI supports it | Does not prove profiles are active or services are running. |
| Effective configuration of files/profiles | `docker compose ... config` with exact `-f`, `--profile`, env | Does not prove runtime readiness. |
| Created containers and status | `docker compose ps -a`, logs, inspect | Containers may be leftover resources from earlier runs. |
| Service receives proper env/mounts and works | `exec`, healthcheck, smoke test from the right container | Does not imply other services in the same profile were started. |

In particular, **omitting a profile in a new command is not an operation that "deletes all old containers belonging to that profile."** If you ran `debugger` in the project during an earlier step, calling `docker compose up -d` without enabling the profile next time does not guarantee `debugger` will be stopped or removed. To clean up, run explicit stop/remove commands on the right resources/project.

This is why profile behavior tests should be performed with a **dedicated project name starting from a clean state**, especially in CI.

## 4. Lab: One Debug Service Targeted Directly, Another Debug Service Stays Off

This lab uses **a single `compose.yaml` file**, only the `alpine:3.20` image, no Dockerfile, no host-published ports, and no secrets. It defines five services:

- `datastore` and `app`: **default** services, no profile.
- `debugger` and `inspector`: both belong to the **`debug`** profile.
- `report`: one-shot service belonging to the **`tools`** profile.

The `datastore → app → debugger` chain shows that when directly targeting `debugger`, Compose can resolve real dependencies while **not pulling in `inspector`** merely for sharing the same profile.

### Step 1 — Create `compose.yaml`

Create a dedicated practice directory, such as `direct-profile-lab`, and save the configuration:

```yaml
services:
  datastore:
    image: alpine:3.20
    command: ["sh", "-c", "touch /tmp/ready; exec sleep 3600"]
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/ready"]
      interval: 3s
      timeout: 2s
      retries: 5

  app:
    image: alpine:3.20
    command: ["sh", "-c", "echo APP_STARTED; exec sleep 3600"]
    depends_on:
      datastore:
        condition: service_healthy

  debugger:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "echo DEBUGGER_STARTED; exec sleep 3600"]
    environment:
      ROLE: debugger
    depends_on:
      - app

  inspector:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "echo INSPECTOR_STARTED; exec sleep 3600"]
    environment:
      ROLE: inspector

  report:
    image: alpine:3.20
    profiles: ["tools"]
    command: ["sh", "-c", "echo REPORT_ONE_SHOT; cat /etc/alpine-release"]
```

This is a **service-selection lab**, not a complete database/API application. `datastore` merely simulates a ready dependency via a marker file `/tmp/ready` inside the container; it **does not persist data**. `app` simply runs a `sleep` process so status is easy to inspect. By opening no `ports` and using no named volumes, learners can observe profile behavior without interference from stale data or host port conflicts.

**Reading the graph and profiles:**

```text
Default (no profile)           Optional: debug            Optional: tools

  datastore ──► app ─────────► debugger                   report
                                  │                         (one-shot)
                            same profile
                            but NOT a
                            dependency
                                  │
                              inspector
```

In the diagram, the line from `app` to `debugger` represents startup dependency. `inspector` below only indicates **sharing the same profile**, **not a `depends_on` edge**.

### Step 2 — Verify Configuration Source and Available Profiles

From the directory containing `compose.yaml`:

```bash
docker context show
docker compose version
docker compose -p direct-profile-lab -f compose.yaml config --quiet
docker compose -p direct-profile-lab -f compose.yaml config --profiles
docker compose -p direct-profile-lab -f compose.yaml config
```

`config --profiles` in Docker Compose V2 lists declared profiles in the configuration, expected to include `debug` and `tools`. Do not confuse the list of **defined** profiles with **enabled** profiles. `config` output also does not prove a container has actually started.

Before the next steps, ensure no `COMPOSE_PROFILES` variable is set in your shell or CI session. If a profile is set in the environment, the baseline `up -d` will no longer test "no profiles enabled." In Bash/Zsh you can run `unset COMPOSE_PROFILES`; in PowerShell use `Remove-Item Env:COMPOSE_PROFILES` if it exists.

### Step 3 — Default Run with No Profiles Enabled

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d
docker compose -p direct-profile-lab -f compose.yaml ps -a
```

Expect `datastore` and `app` containers running. No new containers for `debugger`, `inspector`, or `report` appear in a clean project. `app` waits for `datastore`'s healthcheck to become `healthy` before starting; that condition is unrelated to profiles and comes from `depends_on`.

If startup fails, inspect:

```bash
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml logs --tail=40 datastore app
```

Note: `docker compose ps -a` is an **observation** command, not a way to select/enable profiles.

### Step 4 — Without Enabling Profiles, Directly Target `debugger`

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d debugger
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml exec -T debugger printenv ROLE
```

Expected:

```text
debugger
```

`debugger` is running even though **`--profile debug` was not passed**. Both dependencies `app` and `datastore` are ready. Yet `inspector` **has not started automatically**, even though `inspector.profiles` is also `["debug"]`; `report` has not run either because it belongs to a different profile.

This is the key test: **explicit targeting selects only the profiled service itself, rather than automatically running the entire profile group**. If testing on a previously used project and `inspector` is still running, check whether that container was created by an older command; do not attribute its existence to the `up -d debugger` command you just ran.

### Step 5 — Actually Enable the `debug` Profile

```bash
docker compose -p direct-profile-lab -f compose.yaml --profile debug up -d
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml exec -T inspector printenv ROLE
```

Expected:

```text
inspector
```

Because `--profile debug` is enabled for the untargeted `up` command, `inspector` is now also selected to run. `debugger`, already running from step 4, may be kept as is if its configuration has not changed; do not judge profile selection by whether a container is recreated.

`report` is still not a member of the `debug` profile, so it is not selected by this command.

### Step 6 — Directly Run a `tools` Service Using `run`

```bash
docker compose -p direct-profile-lab -f compose.yaml run --rm report
```

Expected output contains:

```text
REPORT_ONE_SHOT
```

Following this line is the Alpine version from `/etc/alpine-release`. `report` has the `tools` profile which was not enabled, yet **is directly targeted in the `run` command**, so it can run once. `--rm` cleans up the one-off container once the command completes.

**Do not confuse `run` and `up`:** `run` creates a container for a one-off command (commonly used for migrations, seeding, reporting, or debug shells). By default, `run` does not publish service ports the way `up` does, and it can start dependencies unless `--no-deps` is passed. It does not necessarily create/maintain a background `report` service container like `up -d report`.

### Step 7 — Clean Up the Right Profiles for the Practice Project

```bash
docker compose -p direct-profile-lab -f compose.yaml \
  --profile debug --profile tools down
```

Both `--profile` options ensure the management model during cleanup covers services from both profiles used in the lab. Use the exact project name `direct-profile-lab`; never run `down` on a project containing real data. The lab has no named volumes, so `--volumes` is unnecessary, and do not use broad prune commands.

If you intentionally used other profiles/overrides outside the lab, inventory the project's resources before cleaning up. Never assume omitting a profile from an `up` command stopped containers created under an earlier profile.

## 5. Explicit Target and Dependencies: Which Services Get Pulled In?

In the lab, `debugger` needs `app`, and `app` needs `datastore`. When running:

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d debugger
```

Compose evaluates required dependencies too, not just the `debugger` container. If the project is clean and dependencies belong to the valid service set, they are created/started according to `depends_on` conditions. Specifying `debugger` targets that optional service **along with its actual dependencies**, without pulling in every service sharing the same profile.

However, do not infer "Compose will automatically enable every profile of every dependency" in all scenarios. A dependency belonging to a different profile that is not eligible to join the model can cause Compose to report an **invalid model**. In particular, **a default service should not requiredly depend on a service enabled only by a profile**.

### Counterexample: Default Service Depends on Optional Service

```yaml
# COUNTEREXAMPLE: default model can be invalid
services:
  api:
    image: alpine:3.20
    depends_on:
      - diagnostics

  diagnostics:
    image: alpine:3.20
    profiles: ["debug"]
```

Without enabling `debug`, `api` belongs to the default set while `diagnostics` is absent from that set. Since `api` requires `diagnostics` as a mandatory dependency, Compose may return an error instead of "silently adding diagnostics." This is a **profile dependency design error**, not a YAML ordering issue.

Typical fix: if `diagnostics` only serves observability/debugging, have it **depend on `api`** if needed, rather than making the production API depend on a debug tool. If the API truly cannot run without a given service, that service should belong to the required set or be explicitly enabled per environment.

### When a Dependency Belongs to Another Profile

```yaml
# COUNTEREXAMPLE requiring profile condition review
services:
  audit:
    image: alpine:3.20
    profiles: ["audit"]
    depends_on:
      - storage

  storage:
    image: alpine:3.20
    profiles: ["storage"]
```

Targeting `audit` directly is no guarantee that the `storage` profile is enabled for every other service. With such a model, **enable all necessary profiles or adjust the design so dependencies are valid**, then verify with `docker compose config --quiet` and `up` on the real Compose CLI. If `storage` is a core application requirement, it usually makes more sense to place it in the default group instead of a profile that might happen to be off.

If `audit` and `storage` genuinely form one optional bundle, they can share the `audit` profile for a clear relationship. When targeting a profiled service, dependencies must still be defined and satisfy their conditions properly, especially when using `service_healthy` or `service_completed_successfully`.

### `--no-deps` Is a Deliberate Choice, Not a Profile Error Fix

```bash
docker compose -p direct-profile-lab -f compose.yaml up -d --no-deps debugger
```

`--no-deps` requests not starting the target's dependencies automatically. Only use it when you know for sure `app`/`datastore` are already ready or skipping dependencies is intentional for testing. It does not fix dependency cycles or an invalid profile model, and can cause the debugger/app to fail at runtime when dependencies are missing.

## 6. Comparing `--profile` and `COMPOSE_PROFILES`

Two common ways to activate profiles:

**Passing on the CLI for a single run:**

```bash
docker compose --profile debug up -d
docker compose --profile debug --profile tools up -d
```

**Passing via environment variable of the Compose process (Bash/Zsh):**

```bash
COMPOSE_PROFILES=debug docker compose up -d
COMPOSE_PROFILES=debug,tools docker compose up -d
```

**In PowerShell:**

```powershell
$env:COMPOSE_PROFILES = "debug,tools"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
```

The examples above show general syntax; for the lab, add `-p direct-profile-lab -f compose.yaml` as in the earlier steps so you do not mix up projects. `COMPOSE_PROFILES` can be loaded from the shell environment or a `.env` source used by Compose; keep in mind CI environments and current interpolation files may differ from your laptop.

**Profile and target service arguments are two separate selection dimensions:**

- `--profile debug up -d`: allows the `debug` group to participate in a normal `up` command.
- `up -d debugger`: targets `debugger` specifically, without needing to enable the entire `debug` group.
- `--profile debug up -d debugger`: the target service is still `debugger` and required dependencies; `inspector` is not added by default.
- `--profile debug --profile tools up -d`: multiple profiles can be enabled together for an untargeted command.

Do not hard-code `COMPOSE_PROFILES=debug` in the CI configuration of every job. A job solely testing the API does not need `debugger`, `inspector`, or tools that could consume memory or access sensitive data. Document explicitly which profiles each workflow enables, why, and when its resources must be cleaned up.

## 7. Watch Out for `run`: One-Off Does Not Mean Running the Whole Profile

A common project scenario: a `migrate` service runs only when schema changes occur, tagged with the `tools` profile:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: "local-demo-only"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres -d postgres"]
      interval: 5s
      timeout: 3s
      retries: 12

  migrate:
    image: postgres:16-alpine
    profiles: ["tools"]
    depends_on:
      db:
        condition: service_healthy
    environment:
      PGPASSWORD: "local-demo-only"
    command:
      - sh
      - -ec
      - |
        psql -h db -U postgres -d postgres -v ON_ERROR_STOP=1 \
          -c 'CREATE TABLE IF NOT EXISTS sample_marker (id integer primary key);'
```

This is a **standalone example**, not a default addition to the `direct-profile-lab` lab. The illustrative password is public and strictly for testing; real applications require secrets/a secret store and backed-up migration versioning.

When you want to execute the job:

```bash
docker compose run --rm migrate
```

With Compose V2 supporting targeting of profiled services, the command can create a **one-off `migrate` container** even if the `tools` profile is not enabled, and handle the `db` dependency as configured when needed. It **does not mean every other service tagged with `tools` also runs**. Production environments should restrict migration privileges, keep `db` ready, handle failures/exit codes, and avoid treating `run` as a multi-replica migration orchestrator.

### How Does `up migrate` Differ from `run migrate`?

- `docker compose up migrate` creates/starts the **service container** of `migrate` and appropriate dependencies; once the command finishes, the container may remain in `Exited` state for inspection/logs.
- `docker compose run --rm migrate` creates a **one-off container**, convenient for running a task and deleting the container upon completion; it does not replace the state of a running daemon service.
- `docker compose exec migrate sh` requires an already-running service container; it **does not create a new job**.
- `docker compose start migrate` only starts a previously created container, not a mechanism to initialize a service for the first time. For profiled services, whether the service exists must still be verified with `ps -a`.

To ensure database state is not wiped, never mechanically tack `down --volumes` onto the end of a migration script. Named volumes can hold critical data that must survive image or config changes.

## 8. Profiles in Multi-File Projects and CI Environments

In practice, a project may have a base `compose.yaml` along with `compose.dev.yaml`, `compose.test.yaml`, or CI-generated overrides. Final profiles only take meaning after Compose **merges and interpolates configurations across the set of files actually used**.

Example base file:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sh", "-c", "exec sleep 3600"]
```

Override file:

```yaml
services:
  debugger:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "exec sleep 3600"]
```

If you run:

```bash
docker compose -f compose.yaml -f compose.dev.yaml up -d debugger
```

`debugger` is explicitly targeted and can be selected even if the profile is not enabled. However, if you only run `docker compose -f compose.yaml up -d`, the model has no `debugger` definition at all because the override file was not loaded. **Profiles cannot conjure a service from a file not passed to the command.**

Similarly, if only `api` exists in the base file and you enable `--profile debug` without loading the file defining `debugger`, Compose cannot create an undefined service.

To know the exact final model, use:

```bash
docker compose -f compose.yaml -f compose.dev.yaml config --quiet
docker compose -f compose.yaml -f compose.dev.yaml config --profiles
docker compose -f compose.yaml -f compose.dev.yaml config
```

Only run that exact snippet when both example files exist. The main lab uses only a single `compose.yaml`.

### Enabling a Profile Does Not Automatically Change Environment or Data

Enabling `debug` does not automatically alter `DATABASE_URL`, image tags, networks, or named volumes. If a debug service is granted `volumes`, `secrets`, or `ports`, they take effect according to the service definition as soon as the service is created. When running multiple profiles on the same daemon, you should:

1. Check the project name and environment variable sources; never mix test data with a real database.
2. Avoid fixed `container_name`, colliding host ports, or unintended shared host bind mounts.
3. Verify whether optional services hold overly broad privileges such as the Docker socket, container privileges, or admin secrets.
4. Verify healthchecks and dependencies; profiles do not fix an unready backend.
5. Clean up optional services that ran earlier; do not assume they vanish when a later command omits the profile.

## 9. When Should You Use Profiles vs. Split Projects?

| Need | Is a profile suitable? | Reason |
| --- | --- | --- |
| Debugger enabled only when needed within the same app | **Yes** | Can use `up debugger` or `--profile debug up` in the same project. |
| Log viewer or test dashboard | **Yes**, after security review | Avoids running by default; easy to inspect and clean up per project. |
| One-time migration/seed task | **Yes** | `run --rm migrate` lets you target it by name without enabling the whole `tools` group. |
| Simulating integration tests with external mock services | **Possible** | Assign a dedicated profile, yet control dependencies and avoid colliding with real services. |
| Production and dev environments with completely isolated data | **Insufficient alone** | Requires separate project names, secrets, networks, volumes, and proper infrastructure isolation. |
| Two application versions running in parallel, each with its own DB | **Insufficient alone** | Profiles do not create a new namespace; use separate projects/stacks and dedicated resources. |
| Service required by the API in every environment | **Usually no** | Place in the default group to avoid missing dependencies when profiles are off. |
| Admin tool with dangerous privileges | **Profiles do not protect adequately** | Requires access control, networks, secret stores, and daemon privileges. |

A maintainable design keeps **core services** without profiles and uses `profiles` for **genuinely optional** components. That does not mean every dependency must be core; dedicated test groups can be valid if they share a profile and are only used in the matching scenario.

## 10. Common Errors and How to Isolate Them

| Symptom | Common cause | Check/Fix step |
| --- | --- | --- |
| `docker compose up -d` does not create `debugger` | `debugger` has `profiles: [debug]`, profile not enabled | For the whole group: `--profile debug up -d`; for `debugger` only: `up -d debugger`. |
| `up -d debugger` runs `debugger` yet not `inspector` | `inspector` only **shares the profile**, not a dependency | Expected behavior; use `--profile debug up -d` to run the whole group. |
| `config --profiles` displays `debug` yet `debugger` is not running | Command only lists **declared** profiles | Use `ps -a` to see real containers. |
| Profiled service still running even though subsequent command omitted the profile | Container was created in a prior command and never stopped/removed | Check `ps -a`; stop/down deliberately on the right project. |
| `docker compose exec debugger sh` reports service not running | `exec` does not create containers | Run `up -d debugger` first, then `exec`. |
| `run --rm migrate` finishes yet no daemon service is visible | `run` creates a one-off container and `--rm` deletes it on completion | Intended for a one-off job; inspect output/exit code. |
| Default `api` depends on `debugger` hidden by a profile | Required dependency absent from default model | Reverse dependency or make the dependency core if truly mandatory. |
| Targeting a profiled service triggers a dependency error in another profile | Dependency's profile ineligible or circular dependency config | Inspect DAG and enable matching profiles; never assume all profiles auto-enable. |
| Setting `COMPOSE_PROFILES` causes `up` to run extra services unexpectedly | Shell/`.env` still holds an old value | Check current env values; clear/reset before baseline commands. |
| Passing `--profile debug` yet service does not exist | File `-f` containing the service was not loaded or wrong service/profile name | Check file list and effective `docker compose config`. |
| Two profiles running together cause host port collision | Multiple services publish the same IP/protocol/port | Assign distinct host ports or use a reverse proxy; do not open ports indiscriminately. |
| CI `debug` profile accesses unintended secrets | Debug service granted mounts/secrets/privileges like production services | Audit per-service grants and isolate projects/secret stores. |
| `ps` shows running yet debug tool cannot connect | Backend not ready yet, wrong network, or wrong service hostname | Check DNS, container port, healthcheck, and logs; profiles only select services. |

Investigation order: **correct Docker context/project → `-f` file set and `COMPOSE_PROFILES` source → command target service → dependency/profile eligibility → `docker compose config` → `ps -a`/logs/runtime**. This distinguishes a service **not selected to run** from a service **selected yet failing to start**.

## 11. Review and Clean-Environment Testing Workflow

For projects using profiles to build development or integration testing stacks, use this workflow:

1. **Separate core and optional:** default services contain only core components; `debugger`/`report`/`migrate` belong to clear profiles.
2. **Test explicit targets:** run `up -d <optional-service>` or `run --rm <one-shot-service>` in a clean project and confirm **no unneeded same-profile services** are created.
3. **Test full-profile activation:** run `--profile <profile> up -d`, compare the real container list, and verify all expected services are eligible.
4. **Check dependencies:** catch core services depending on optional ones, cross-profile dependencies, dependency cycles, and broken healthchecks.
5. **Check environment variables:** prevent shell/CI `COMPOSE_PROFILES` from skewing baseline tests; record profile names and Compose commands in safe logs.
6. **Check permissions and resources:** host ports, networks, configs, secrets, volumes, healthchecks, and daemon privileges of every additionally enabled service.
7. **Check data lifecycle:** never use `down --volumes` to "turn off a profile" if databases/uploads must be kept; back up or isolate volumes per project/job.
8. **Clean up completely:** use the exact project and profiles used earlier; verify `ps -a` shows no leftover containers before finishing the CI job.

Concise verification command example for the **main lab**:

```bash
docker compose -p direct-profile-lab -f compose.yaml config --quiet
docker compose -p direct-profile-lab -f compose.yaml up -d
docker compose -p direct-profile-lab -f compose.yaml up -d debugger
docker compose -p direct-profile-lab -f compose.yaml ps -a
docker compose -p direct-profile-lab -f compose.yaml --profile debug up -d
docker compose -p direct-profile-lab -f compose.yaml run --rm report
docker compose -p direct-profile-lab -f compose.yaml --profile debug --profile tools down
```

To verify **exact behavior**, check `ps -a` after **each phase**, rather than running the entire chain and checking only the final state. In CI, add project-managed script assertions to fail if `inspector` is created before enabling the profile, or if the one-off `report` exits with anything other than `0`.

## 12. Self-Check Questions

**Question 1:** `debugger` and `inspector` both have `profiles: ["debug"]`. You run `docker compose up -d debugger` without enabling the profile. Does Compose necessarily start `inspector`? **No.** Explicitly targeting `debugger` allows it to run and pulls in required dependencies; sharing a profile creates no automatic co-start relationship.

**Question 2:** When will both `debugger` and `inspector` be selected alongside default services? **When enabling the `debug` profile for an untargeted `up` command**, e.g., `docker compose --profile debug up -d`, assuming valid dependencies.

**Question 3:** In the lab, `debugger` depends on `app`, and `app` depends on `datastore`. When targeting `debugger` from a clean project, is only the debug service created? **No.** Compose also resolves required dependencies `app` and `datastore` per `depends_on`, unless you intentionally use commands/options that alter dependency behavior.

**Question 4:** A `report` tool has profile `tools`. Does `docker compose run --rm report` require passing `--profile tools`? **Normally no** on Compose V2 supporting explicit targeting; it creates a one-off container for the targeted service, not the entire `tools` group.

**Question 5:** After enabling the `debug` profile and running `debugger`, you invoke `docker compose up -d` without profiles. Can you conclude `debugger` has stopped automatically? **No.** Profiles select services for the current command; containers already existing from an earlier command may keep running until explicitly stopped or removed.

**Question 6:** `api` always runs by default yet declares `depends_on: [diagnostics]`, while `diagnostics` belongs only to the `debug` profile. What goes wrong? **The default model can be invalid due to a missing required dependency.** Remove unnecessary dependencies, reverse the direction if appropriate, or ensure truly mandatory dependencies sit inside the selected model.

**Question 7:** Do profiles replace isolating production from dev or protecting secrets? **No.** You need project/resource isolation, networks, secret stores, access permissions, and data policies; profiles only help choose which services run.

**Conclusion:** Docker Compose lets you **directly target a profiled service** without activating the entire profile, yet that means **selecting the target service and appropriate dependencies**, not starting every service sharing the label. Distinguish `up <service>`, `run <service>`, and `--profile ... up`; verify the real model/containers on a clean project; avoid having core services requiredly depend on optional tools. That way, profiles become a reproducible tool for orchestrating development and integration test components without exposing extra services or corrupting operational state.
