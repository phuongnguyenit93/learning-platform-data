# Understanding Profiles for Selecting Service Groups to Activate

> **Chapter:** Profiles and Optional Services  
> **Module:** DEVOPS_DOCKER_COMPOSE — Using Docker Compose to declare and operate multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development or integration testing stacks, handling dependencies, secrets, persistent data, and runtime incidents.

A project typically has a **core group of services** always needed for development or testing: API, database, message broker, and main worker. However, you do not always need to start database viewers, monitoring dashboards, metrics collectors, debuggers, sample data seeders, or test runners. Putting every service into a single `docker compose up -d` command can make the stack slow, consume extra RAM/CPU, cause port conflicts, and accidentally enable inappropriate tools in another environment.

Docker Compose provides **profiles** to mark **optional services**. Services **without** `profiles` participate in the default model; services **with** `profiles` are generally only selected when the corresponding profile is enabled or when that service is explicitly targeted according to supported CLI behavior. As a result, a single Compose file can describe both the base stack and on-demand tool groups without maintaining multiple similar configuration files.

However, profiles are not permissions, not a security boundary, do not automatically manage the lifecycle of previously running containers, and **do not automatically fix all `depends_on` relationships**. This lesson goes from basic semantics to scenario tables, CLI operations, and a runnable Alpine lab.

## 1. Objectives and Prerequisites

After this lesson, you will be able to:

1. Explain the `services.<name>.profiles` field and distinguish **default** services from **optional** services.
2. Enable one or more profiles via `--profile` and `COMPOSE_PROFILES`; predict which services belong to the active model.
3. Understand that a service with multiple profiles uses **OR** logic: matching just **one** profile is enough to activate it.
4. Distinguish **enabling a project-wide profile** from **explicitly targeting a single service** via `up SERVICE` or `run SERVICE`.
5. Design a valid dependency graph between core and optional services; recognize errors when a required service is excluded from the model by an inactive profile.
6. Use `docker compose config --profiles`, `config --services`, `ps`, and `logs` to diagnose why a service was not selected.
7. Practice with a stack consisting of core services, debug tools, metrics, audit, and a test job, without needing credentials or a production application.
8. Apply profiles in development, CI, integration testing, and operational security without confusing them with multiple projects or access control mechanisms.

**Requirements:** Docker Engine or Docker Desktop running, Compose V2 available:

```bash
docker compose version
docker version
```

The lab uses the Linux image `alpine:3.20`; on the first run it may need to pull the image from the registry. CLI examples default to Bash unless PowerShell is explicitly noted.

## 2. Why Are Profiles Needed?

Suppose a system has:

```text
Application needed every day:
  api --------> db
   |
   +---------> queue
   |
  worker ----> db/queue

Only needed during development or diagnosis:
  admin-ui    (DB inspection interface)
  debug-cli   (in-network query tool)

Only needed for system observability:
  metrics
  dashboard

Only needed in integration tests:
  smoke-test
  seed-demo
```

If optional services run together by default, you may have to maintain additional ports, volumes, resources, and secrets even when they are not used. A Compose file with `debug`, `observability`, and `test` profiles lets you keep a **small core stack**, then selectively add what you need per working session.

**Mental model:**

```text
compose.yaml
  |
  +-- service without profiles --> belongs to default configuration
  |
  +-- service profiles: [debug] --> only selected when debugging is needed
  |
  +-- service profiles: [metrics] --> only selected when metrics are needed
  |
  +-- service profiles: [test] --> only selected when running tests
```

Profiles are a **service selection filter**, not a tool for changing the contents of a service per environment. To change images, ports, volumes, or environment variables across dev/staging/prod, you may need Compose override files, variable interpolation, or another deployment mechanism.

## 3. Declaring Profiles in the Right Place

### 3.1. Core Services Do Not Need a `profiles` Field

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  db:
    image: postgres:16-alpine
    # In practice, password, volume, and healthcheck must be configured.
```

The two services above **do not have** a `profiles` field, so they are selected in a normal `docker compose up -d` command (when you do not target a specific service and the model is valid). When adding `--profile debug`, they **still** remain in the set of allowed services; enabling a profile does not disable default services.

### 3.2. Optional Services Declare `profiles` as a List

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]

  debug:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles:
      - debug

  metrics:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["observability"]
```

Running `docker compose up -d` does not automatically start `debug` or `metrics` just because they are declared in the same `compose.yaml`. When `debug` is enabled, Compose includes the `debug` service in the active model; when `observability` is enabled, the `metrics` service is included.

**Remember:** `profiles` is a **per-service attribute**. You do not need to declare a top-level list of profiles in the Compose file like you do with `volumes` or `networks`. Profile names should be short, stable, free of spaces, and conform to the profile name format supported by the Compose Specification.

### 3.3. One Service with Multiple Profiles: OR Condition

```yaml
services:
  audit:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["debug", "observability"]
```

The `audit` service is included in the model when **`debug` OR `observability`** is activated. Both do not need to be enabled at the same time.

| Enabled profile(s) | Is `audit` eligible to participate? |
|---|---|
| No profile enabled | **No** |
| `debug` | **Yes** |
| `observability` | **Yes** |
| Both `debug` and `observability` | **Yes** |
| Only `test` | **No** |

If a task truly requires **two conditions simultaneously** (AND), do not express that requirement solely with `profiles: ["debug", "observability"]`. Model the condition using appropriate services/application logic/CI and checks instead of misusing profile semantics.

## 4. Three Ways to Activate Optional Services

### 4.1. Enabling with `--profile`

```bash
# Default services only:
docker compose up -d

# Add services belonging to the debug profile:
docker compose --profile debug up -d

# Add two groups:
docker compose --profile debug --profile observability up -d
```

Place `--profile` **before** the `up` subcommand because it is an option of `docker compose`. Each command invocation can activate one or more profiles, and a service is selected when **at least one of its profiles** matches. Enabling `debug` does not automatically enable `observability` unless a service is tagged with both profiles, such as `audit`.

### 4.2. Enabling via the `COMPOSE_PROFILES` Variable

In Bash:

```bash
COMPOSE_PROFILES=debug docker compose up -d
COMPOSE_PROFILES=debug,observability docker compose up -d
```

In PowerShell:

```powershell
$env:COMPOSE_PROFILES = "debug,observability"
docker compose up -d
Remove-Item Env:COMPOSE_PROFILES
```

`COMPOSE_PROFILES` lets you declare a comma-separated list of profiles. This is a configuration variable of the **Compose CLI**; it does not mean Compose will automatically pass the `COMPOSE_PROFILES` variable into every container.

If a terminal or CI runner has `COMPOSE_PROFILES` set, `docker compose up -d` may start additional services even if you **do not type `--profile`**. In environments using `.env` or multiple env files, you need to know where this variable is supplied from. Do not put debug/observability profiles containing sensitive tools into the default production env unintentionally.

### 4.3. Explicitly Targeting a Profiled Service

```bash
docker compose up -d debug
docker compose run --rm smoke
```

When **explicitly targeting** a profiled service in supported commands such as `up SERVICE` or `run SERVICE`, Compose can run that service **without needing to enable the profile via `--profile`**.

A very common point of confusion: this behavior **does not mean** Compose also starts **every other service in the same profile**. A service-targeted command only starts the specified service along with the dependencies Compose needs to resolve. Enabling a profile and explicitly targeting a service are **two different selection modes**.

For example, if `debug` and `audit` both belong to the `debug` profile:

- `docker compose --profile debug up -d`: selects all services belonging to the `debug` profile (plus default services).
- `docker compose up -d debug`: targets only `debug` and its required dependencies, **without automatically starting `audit`** just because it shares the same profile.

When the explicitly targeted service has `depends_on`, those dependencies must still be resolved and ready according to their configured conditions. Do not rely on a disabled profile to "skip" a required dependency.

### 4.4. Enabling All Profiles When Truly Needed

On Docker Compose V2 versions that support wildcards, you can use:

```bash
docker compose --profile "*" up -d
```

This command enables all optional groups. **Do not** use it as the default command in CI/production when the project contains test runners, debug tools, port-publishing services, or data-mutating jobs. Selecting all profiles can also launch unwanted one-shot services.

## 5. Table for Predicting Selected Services

Consider the model:

| Service | `profiles` | Role |
|---|---|---|
| `core` | None | Core service |
| `debug` | `["debug"]` | Debug tool |
| `metrics` | `["observability"]` | Metrics tool |
| `audit` | `["debug", "observability"]` | Tool usable in both contexts |
| `smoke` | `["test"]` | Finite test job |

Assuming no service-specific targeting command, the set of services **selected into the model** is:

| Command | Selected services |
|---|---|
| `docker compose up -d` | `core` |
| `docker compose --profile debug up -d` | `core`, `debug`, `audit` |
| `docker compose --profile observability up -d` | `core`, `metrics`, `audit` |
| `docker compose --profile test up -d` | `core`, `smoke` |
| `docker compose --profile debug --profile test up -d` | `core`, `debug`, `audit`, `smoke` |
| `docker compose up -d debug` | `debug` and required dependencies of `debug`, here `core` |
| `docker compose run --rm smoke` | One-off `smoke` and required dependencies; does not automatically start `debug`/`metrics` |

**Notes on the table:**

- "Selected into the model" and "currently running" are **two different concepts**. A one-shot service like `smoke` can be selected and then finish in the `exited (0)` state.
- `up -d SERVICE`/`run SERVICE` has a specific service scope, so it does not necessarily start all other services even if their profiles are enabled.
- Service state running from a **previous command** may still exist. The table describes **the services selected by the current command**, not a guarantee that Compose will automatically stop every container created in earlier runs.
- The final outcome also depends on `depends_on`, the `--no-deps` option, container state, and specific configuration. Always verify instead of treating profiles as a resource cleanup mechanism.

## 6. Profiles and `depends_on`: The Most Misconfigured Area

### 6.1. Dependency Direction Should Go from Optional to Core

A debug service typically needs the application/database already running:

```yaml
services:
  db:
    image: postgres:16-alpine
    # DB env, volume, healthcheck...

  inspector:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - db
```

This is a sound model: `db` is a default component, while `inspector` is only enabled when needed. Enabling or targeting `inspector` does not turn `db` into an optional service.

### 6.2. Avoid Having Default Services Depend Requiredly on Disabled Services

An example **with invalid-model risk**:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
    depends_on:
      - debug_helper

  debug_helper:
    image: alpine:3.20
    command: ["sleep", "3600"]
    profiles: ["debug"]
```

If you run `docker compose up -d` **without enabling `debug`**, `debug_helper` is filtered out of the activated service set while `api` still requires it as a mandatory dependency. Compose may report the model as **invalid** because the referenced dependency is absent from the active model.

Do not solve this by carelessly adding `required: false` if the API genuinely cannot operate without the dependency. Redesign instead:

- If the helper is **truly required**, remove the profile from the helper, or place the entire group so it only runs in an appropriately selected mode.
- If the helper is **only for debugging**, reverse the dependency direction: the optional helper depends on the API, rather than making the API depend on the helper.
- If a test-only configuration truly needs different dependencies, consider an override file / separate environment model and verify with `docker compose config`.

### 6.3. Two Services with Disjoint Profiles

```yaml
services:
  migration:
    image: alpine:3.20
    command: ["sh", "-c", "echo MIGRATION_ONLY_DEMO"]
    profiles: ["bootstrap"]

  smoke:
    image: alpine:3.20
    command: ["sh", "-c", "echo TEST_ONLY_DEMO"]
    profiles: ["test"]
    depends_on:
      migration:
        condition: service_completed_successfully
```

When only `test` is enabled, the `smoke` service is selected, but `migration` can be excluded because it only belongs to `bootstrap`. Compose is under no obligation to automatically activate every other profile when seeing such a reference; the model may be **invalid**.

The solution must be based on real requirements:

- If migration is **always required** before testing, you can leave migration without a profile (and control its effects through its lifecycle).
- If both belong solely to one test flow, assign them to an appropriate shared profile.
- If both `test` and `bootstrap` are needed together, run the command explicitly enabling both and verify the model.
- In CI, you can split the migration command and test command into separate steps that check exit codes, instead of using profiles as an orchestration mechanism.

### 6.4. `depends_on` Is a Dependency Graph, Not an Arbitrary Profile Trigger

In a selected optional service, dependencies must exist in the model and satisfy the corresponding `condition`:

```yaml
services:
  core:
    image: alpine:3.20
    command: ["sleep", "3600"]
    healthcheck:
      test: ["CMD-SHELL", "true"]

  smoke:
    image: alpine:3.20
    command: ["sh", "-c", "echo SMOKE_OK"]
    profiles: ["test"]
    depends_on:
      core:
        condition: service_healthy
```

`smoke` only runs after `core` is considered healthy within Compose's dependency handling flow. However, `profiles` **do not replace** `service_healthy` with readiness, and `service_healthy` **does not automatically enable** an excluded profile. The two mechanisms solve **two different problems**.

## 7. Selecting Service Groups Without Duplicating the Compose File

A common structure:

```text
compose.yaml
  core services (no profile):
    api
    database
    queue
    worker

  profile debug:
    db-admin
    diagnostic-shell

  profile observability:
    metrics-exporter
    dashboard

  profile test:
    smoke-test
    test-fixtures
```

**Advantages:**

- The Compose file expresses a single service graph sharing networks/volumes/secrets, reducing configuration duplication across dev/debug/test variants.
- Learners and CI can easily choose tool groups based on purpose.
- Every developer is not forced to run extra observability or debug services during normal work sessions.

**Limitations:**

- Profiles only **toggle service selection**; they do not change `image`, `ports`, or `environment` of core services per environment.
- When enabled, an optional service can still join project networks, mount volumes, receive declared secrets, and publish ports; profiles **are not a sandbox**.
- Enabling a profile in a project does not create an independent cluster/project. Core services, volumes, and networks may be shared across runs.
- With multiple CI jobs on the same host, you must manage separate **project names** and data/ports; two different profiles do not prevent jobs from accessing the same database if they share the same project/storage.

### 7.1. When Should You Split into Separate Compose Files?

If production must **not contain** debug configurations/ports/credentials in the shipped model, if completely different infrastructure is needed, or if independent policies must be enforced, using `-f` override files, separate projects, or a dedicated deployment system is usually clearer.

Profiles are well suited for **optional services of the same application**, but they are not a replacement for full multi-environment governance and access control.

## 8. Hands-on Lab: Toggling debug, observability, and test Groups

The lab uses only `alpine:3.20`. It runs no real database, publishes no host ports, provides no secrets, and requires no application code changes. The goal is to observe **service selection**, `depends_on`, and command lifecycle.

### 8.1. Preparation

Create a dedicated directory:

```text
compose-profiles-lab/
  compose.yaml
```

In Bash:

```bash
mkdir -p compose-profiles-lab
cd compose-profiles-lab
```

In PowerShell, you can use `New-Item -ItemType Directory -Force compose-profiles-lab` and then `Set-Location compose-profiles-lab`.

### 8.2. Complete `compose.yaml` Configuration

```yaml
name: compose-profiles-lab

services:
  core:
    image: alpine:3.20
    command:
      - sh
      - -ec
      - |
        echo CORE_STARTED
        touch /tmp/core-ready
        exec sleep 3600
    healthcheck:
      test: ["CMD-SHELL", "test -f /tmp/core-ready"]
      interval: 2s
      timeout: 2s
      retries: 5
      start_period: 2s

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-c", "echo DEBUG_STARTED; exec sleep 3600"]

  metrics:
    image: alpine:3.20
    profiles: ["observability"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-c", "echo METRICS_STARTED; exec sleep 3600"]

  audit:
    image: alpine:3.20
    profiles: ["debug", "observability"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-c", "echo AUDIT_STARTED; exec sleep 3600"]

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    depends_on:
      core:
        condition: service_healthy
    command: ["sh", "-ec", "nslookup core >/dev/null; echo SMOKE_OK"]
    restart: "no"
```

**Why is this example easy to verify?**

- `core` has no `profiles`, so it is selected by default. It creates a marker file for the healthcheck to become healthy, then keeps the process alive.
- `debug` and `metrics` use separate profiles, each depending on `core` being healthy.
- `audit` is tagged with **two profiles**, demonstrating the OR condition.
- `smoke` is a **finite** job; it uses the `nslookup` tool built into Alpine's BusyBox to verify service name resolution for `core` on the Compose network, then exits 0.
- `smoke` has `restart: "no"` so a successful test run does not loop indefinitely.
- The `sleep 3600` services are for short-term observation; after roughly an hour, the process can exit, so this lab should not be treated as a long-running production daemon.
- The configuration has no `ports`, `secrets`, or business data volumes; it can be used in an isolated test environment.

### 8.3. Checking the Profile List and Default Model

```bash
docker compose config --quiet
docker compose config --profiles
docker compose config --services
```

Expect `config --profiles` to list the **declared** profiles: `debug`, `observability`, and `test`. This command does not mean all of them are activated.

In a context with no profiles enabled, `config --services` shows the services of the active model; with current Compose V2 and no profile variable in the environment, you should see `core`. Compare with:

```bash
docker compose --profile debug config --services
docker compose --profile observability config --services
docker compose --profile test config --services
```

You can observe the shift from `core` to `core + debug + audit` or `core + metrics + audit`; do not confuse configuration output with the state of created containers.

If the result does not match expectations, check whether `COMPOSE_PROFILES` is set in your shell or Compose env configuration, and confirm you are using the right `compose.yaml` and project.

### 8.4. Default Startup: Core Services Only

```bash
docker compose up -d
docker compose ps -a
docker compose logs --no-color core
```

Expect `core` to be created and running; `debug`, `metrics`, `audit`, and `smoke` are not started automatically. Initially `core` may be in the `starting` state before the healthcheck reaches `healthy`.

The command above **is not an operation that removes services outside the profile** if you already ran them in a previous session. Start with a fresh lab to observe accurately, or verify prior state with `ps -a`.

### 8.5. Enabling the debug Profile: A Service with Two Profiles Is Also Selected

```bash
docker compose --profile debug up -d
docker compose --profile debug ps -a
docker compose --profile debug logs --no-color debug audit
```

Expected:

- `core` remains the shared component.
- `debug` is selected because it has the `debug` profile.
- `audit` is **also** selected because the list `["debug", "observability"]` only requires matching one element.
- `metrics` is not selected because it only belongs to `observability`.
- `smoke` is not selected because it only belongs to `test`.

This directly demonstrates that **multiple profiles on a single service mean OR, not AND**.

### 8.6. Observing Targeting: Calling debug Alone Without Starting audit

Stop the running optional services to create a clear scenario:

```bash
docker compose --profile debug stop debug audit
docker compose --profile debug ps -a
```

Then explicitly target `debug` without passing `--profile`:

```bash
docker compose up -d debug
docker compose --profile debug ps -a
```

Expect `debug` to start again; `core` is a required dependency, while `audit` stays stopped because it is **not the target** and not a dependency of `debug`. Having `audit` in the same profile does not cause a command targeting `debug` to start it.

The "stopped" status of `audit` can still appear if you call `ps -a` with the corresponding profile. The key is comparing `Status`, not merely counting service names.

### 8.7. Enabling the observability Group

```bash
docker compose --profile observability up -d
docker compose --profile observability ps -a
docker compose --profile observability logs --no-color metrics audit
```

Expect `metrics` and `audit` to be selected. `debug` does not belong to the `observability` profile, but **the `debug` container from the previous run is not necessarily stopped/removed automatically**. If you no longer want to use it:

```bash
docker compose --profile debug stop debug
```

**Proactively** stop unneeded services. Do not assume switching from the `debug` profile to `observability` performs a "full-stack swap."

### 8.8. Running a One-Shot Test by Service Name

`smoke` belongs to the `test` profile but can be invoked directly:

```bash
docker compose run --rm smoke
```

Expect output:

```text
SMOKE_OK
```

This command creates a **one-off container** for `smoke`, executes the command, and removes it upon completion. Compose may also start required dependencies such as `core`. The `debug`, `metrics`, and `audit` services do not start automatically just because `smoke` was explicitly targeted.

This is a useful way to run a diagnostic tool, smoke check, or manual job **without enabling the entire test group**. However, `run --rm` does not guarantee the command runs only once in history; users/CI can invoke it again, so tasks with side effects still require idempotency.

### 8.9. If You Want to Enable the test Profile for the Whole Group

```bash
docker compose --profile test up -d
docker compose --profile test ps -a
docker compose --profile test logs --no-color smoke
```

Here `smoke` is selected in the `up` run. Because its command is finite, the `smoke` container can be **`exited (0)`** while `core` remains running. `up -d` is not the best way for CI to obtain a job's exit code and decide pass/fail.

If CI needs to return the exit code of a test service and stop the remaining services when the job finishes, consider:

```bash
docker compose --profile test up --abort-on-container-exit --exit-code-from smoke
```

Only use the command above in a **dedicated** test project: it coordinates stopping containers in the stack when one container exits and returns the exit code of `smoke` as requested; do not use it in a project serving other users. If `smoke` already exited in an earlier run, check state/recreate when rerunning the test rather than assuming `up` always reruns a completed container.

### 8.10. Cleaning Up the Lab Safely

```bash
docker compose --profile debug --profile observability --profile test down
```

This is a **lab project without critical data volumes**; `down` stops/removes containers and networks belonging to the Compose project within Compose's supported scope. Do not habitually add `-v` in projects that have a database/named volume.

Important: `docker compose --profile debug down` is **not** a safe way to "turn off only the debug group" when the same project has active core services; `down` is a **project-level** operation. To stop only optional services, use `stop debug audit` or an operational procedure designed for those services.

## 9. Profiles and Resource Lifecycle: Selecting Differs from Cleaning Up

Profiles are evaluated when Compose resolves the model/command, not as a continuous policy ensuring a service will automatically stop when a profile is "no longer enabled."

Imagine this sequence of operations:

```bash
docker compose --profile debug up -d
docker compose up -d
```

The second command omits `--profile debug`, yet **that makes no guarantee** that the previously running `debug` container will stop on its own. With Compose, a project containing containers from different runs is a state you must track; use `ps -a` and deliberate stop/remove operations.

### 9.1. What Profiles Do Not Do

| Misconception | Reality |
|---|---|
| "Omitting a profile in a new command kills every earlier service in that profile" | No such guarantee; inspect and stop specifically |
| "The debug profile creates its own network and volume" | Does not automatically create project isolation; services can share configured networks/volumes |
| "Enabling the metrics profile automatically turns off debug" | Not a mechanism to replace running services |
| "Putting a job in the test profile makes it run only once" | Profiles only select services; reruns depend on lifecycle and command |
| "Running `down` with the debug profile removes only debug" | `down` is a project operation and can affect core services |
| "An inactive profile means no credentials or artifacts remain on the host" | Source env/secret files, volumes, images, and logs can still exist |

### 9.2. Project Name Establishes a Stronger Resource Boundary Than Profiles

When you need two independent test environments on one Docker Engine:

```bash
docker compose -p integration-a --profile test up -d
docker compose -p integration-b --profile test up -d
```

Different project names help Compose separate most project-scoped resource names. However, if both configure publishing the same fixed host port, use the same host path bind mount, share the same external volume, or share the same external network, they **can still conflict or share**.

**Lab note:** The `compose.yaml` in the previous section has `name: compose-profiles-lab`. The `-p` option on the CLI takes precedence in setting the project name for that command invocation. In CI, use the exact same project name across every create/log/cleanup step and avoid accidentally cleaning up another project.

## 10. Security: Profiles Are Not a Permission Boundary

A service tagged `profiles: ["debug"]` may contain a diagnostic shell, a web admin UI, or the ability to read volumes/databases. Anyone with permission to run `docker compose --profile debug up` or `docker compose up debug` can still activate it.

### 10.1. Do Not Use Profiles to Control Secrets

**Risky** example:

```yaml
services:
  debug:
    image: alpine:3.20
    profiles: ["debug"]
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
    # Mounting the Docker socket grants very powerful privileges over the daemon;
    # it must not be considered safe just because the service belongs to the debug profile.
```

A profile disabled during a default `up` **does not make Docker socket access safe**. Once the service is activated, it can hold very broad privileges. Only mount the socket or sensitive host paths if there is approved authorization, isolation, and auditing; in many cases it is better not to mount them at all.

### 10.2. Ports and Networks Still Require Review

If an optional admin UI publishes `0.0.0.0:8080:80`, enabling the profile can expose that port on the host. Firewall and bind address policies must be evaluated. For dev tools serving only locally, consider restricting the host bind like `127.0.0.1:8080:80` when appropriate:

```yaml
services:
  admin_ui:
    image: example/admin:demo
    profiles: ["debug"]
    ports:
      - "127.0.0.1:8080:80"
```

This is an example illustrating port safety, **not a runnable image**. Binding localhost does not replace application authentication or other network access policies, and behavior may differ on Docker Desktop/remote daemons.

### 10.3. The Compose File Still Contains Inactive Service Configurations

Even if a service is not run, anyone with read access to `compose.yaml` can still see paths, inline environment variables, secret names, and described images. Therefore:

- Do not hard-code passwords/tokens into YAML or `.env` just because the service is placed in a rarely used profile.
- Grant secrets only to services that genuinely need them, following the principle of least privilege.
- Protect CI runners and the Docker daemon; anyone who can control the daemon can enable optional services.
- Do not print `docker compose config` verbatim when the file contains interpolated sensitive data.
- For production, consider removing debug services altogether or using a separate configuration, rather than merely leaving the profile off by default.

## 11. Profiles in CI, Integration Tests, and One-Shot Jobs

A pipeline may need the core stack to run unit/integration tests, without needing observability dashboards or an admin UI.

### 11.1. Controlled Selection Pattern

```text
Local development:
  docker compose up -d
  -> Runs core services

Diagnosing issues:
  docker compose --profile debug up -d
  -> Adds needed debug tools

Integration testing:
  docker compose --profile test ...
  -> Activates test job or explicitly targets test service

Observability:
  docker compose --profile observability up -d
  -> Adds observability stack (if resources/ports fit)
```

In CI, intentionally set `COMPOSE_PROFILES` and `-p` within the same job, validate with `config --quiet` before `up`, collect redacted logs, and clean up after the job completes.

### 11.2. Do Not Let Default Services Depend on an Optional Test Job

If the app always depends on `seed-demo`, yet `seed-demo` is excluded when the test profile is off, `docker compose up -d` can produce an invalid model. Make seeding optional only if the app genuinely operates without it. If migration is mandatory before the API, a one-shot init job **without an optional profile** using `service_completed_successfully` is usually clearer.

### 11.3. Test Runners Need Exit Codes and Idempotency

`profiles: ["test"]` only controls whether a service is selected. It does not guarantee:

- That the test runner removes itself upon success.
- That CI receives the job's exit code when running `up -d`.
- That the test database automatically resets between two runs.
- That a seed script does not produce duplicate data when invoked again.
- That two CI jobs do not share an external DB/volume.

Use `docker compose run --rm test_service` or `up --exit-code-from test_service` according to the goal, inspect the result, and implement separate cleanup. A one-shot command with side effects must still handle retries/idempotency like any other job.

## 12. Diagnosing Why a Service Was Skipped or Ran Unexpectedly

| Symptom | Common cause | Check/Fix |
|---|---|---|
| `docker compose up -d` does not create `debug` | `debug` has `profiles: ["debug"]` and the profile is not enabled | Use `--profile debug` or target `up -d debug` |
| Service with two profiles runs when only one is enabled | **OR** semantics | Inspect the service's `profiles` list |
| Calling `up -d debug` does not start `audit` in the same profile | Only the target service and dependencies run, not the whole group | Use `--profile debug up -d` if you want the whole group |
| Enabling `test` reports a dependency does not exist / is not selected | Dependency belongs to another inactive profile | Fix the graph or enable the required profiles |
| Default service fails to run because it depends on an optional helper | Default service references an excluded service | Make the helper an optional dependency of a debug service or fix the architecture |
| Command without `--profile` still starts an optional service | `COMPOSE_PROFILES` may be set in shell/`.env` | Check configuration variables and resolved model |
| An optional service is running even though the profile is now off | Container was created in an earlier run and did not auto-stop | `ps -a`, then `stop SERVICE` if needed |
| `docker compose --profile debug down` stops the whole app | `down` is project-scoped, not stop-only-profile | Avoid using `down` just to turn off debug tools |
| `docker compose --profile test up -d` finishes and test is exited | Test is a finite job | Check logs/exit code; use `run --rm` or `--exit-code-from` |
| Enabling debug hits a port conflict | Optional service publishes an already-used host port | Inspect `ports` and occupied ports |
| Enabling metrics runs out of RAM | Optional services still consume real resources | Set resource limits and select only needed groups |
| CI job A affects job B despite different profiles | Same project name, external volume/network, port, or backend | Separate project name/storage and avoid shared fixed resources |
| Reading `config --profiles` and thinking profiles are active | Command lists **declared** profiles | Compare `config --services` with `--profile` and container state |
| Explicit target command still fails to run service | Wrong service name, invalid dependency, or source/image/port error | Check `config --quiet`, logs, Compose version, and graph |

### 12.1. Safe Investigation Command Sequence

```bash
docker compose version
docker compose config --profiles
docker compose config --services
docker compose --profile debug config --services
docker compose ps -a
docker compose --profile debug ps -a
```

When checking whether a service receives the proper mounts, volumes, or environment, use `docker compose config` while keeping in mind that the output may contain **sensitive interpolated variable values**. Do not upload this output verbatim to public CI artifacts.

### 12.2. Decision Flow When Encountering "service not found"

```text
docker compose cannot find/run the service?
  |
  +-- Is the service name in compose.yaml of the right project?
  |      |
  |      +-- No -> check -f file, cwd, service name
  |      |
  |      +-- Yes -> does the service have profiles?
  |                  |
  |                  +-- Yes -> is the profile enabled or the service targeted?
  |                  |
  |                  +-- No / enabled -> check depends_on graph
  |                                           |
  |                                           +-- Dependency disabled by profile?
  |                                           +-- Missing healthcheck/readiness?
  |                                           +-- Port/volume/image error?
  |
  +-- Finally verify the actual running container with ps/logs
```

## 13. Common Myths

### 13.1. "Without profiles, Compose runs nothing"

False. Services **without** `profiles` are selected in the default model. Profiles are mainly for **optional service groups**, not a requirement that every service carry a profile label.

### 13.2. "A service must match every declared profile"

False. With `profiles: ["debug", "observability"]`, enabling **either one** is enough. It is **OR**.

### 13.3. "Targeting one profiled service enables the whole profile"

False regarding the set of started services. Targeting allows the target service to run without passing the profile, but does not automatically start every other service in the same group. Check the target's actual dependencies.

### 13.4. "Turning off a profile automatically stops running services"

There is no such guarantee. Containers can persist from a previous command; use `stop` or a deliberate cleanup procedure.

### 13.5. "Profiles also solve security and multi-environment needs"

False. Optional services can still publish ports, mount secrets, and access networks when running; there is no new permission boundary. When major environment differences or security requirements exist, use appropriate Compose overrides/deploy policies/project isolation.

### 13.6. "Just having the test profile makes migration run only once"

False. Profiles choose when a service is permitted to run; they do not provide a version ledger or guarantee exactly-once execution. For init jobs, use proper exit codes, a migration framework, and appropriate idempotency.

## 14. Profiles Design Checklist

- [ ] I clearly distinguish **core** services from **optional** services; core services are not given profiles just to "make YAML look nice."
- [ ] Profile names are short and purpose-driven such as `debug`, `observability`, `test`; no vague or confusing names.
- [ ] I know `profiles` is a list on a **service**, not a top-level resource.
- [ ] I understand a service with multiple profiles is **OR**, not AND.
- [ ] I know how to enable one or more profiles via `--profile` or `COMPOSE_PROFILES`.
- [ ] I know profile variables can come from the shell/`.env`, so I verify before running in production.
- [ ] I distinguish `docker compose --profile debug up` from `docker compose up debug`.
- [ ] I have checked `depends_on`: default services do not requiredly depend on a service disabled by a profile.
- [ ] Optional services with real dependencies use `service_healthy` or `service_completed_successfully` when needed, instead of relying solely on profiles.
- [ ] I do not place mandatory migrations in a profile that is off by default, causing the API to fail valid startup.
- [ ] I do not treat profiles as a permission boundary: I still review `ports`, `secrets`, bind mounts, and the Docker socket.
- [ ] I do not treat omitting a profile in a new command as stopping already-running containers.
- [ ] I do not use `down` as a command to remove only an optional group; I understand it is project-scoped.
- [ ] I separate project names, volumes, host ports, and data sources when CI jobs require isolation.
- [ ] I have checked `docker compose config --quiet`, `config --profiles`, `config --services`, and actual state via `ps -a`.
- [ ] For one-shot test runners, I capture exit codes properly and handle retries/idempotency rather than just `up -d`.
- [ ] I have a safe cleanup procedure and do not run `down -v` or prune on a shared Docker Engine without checking first.

**Self-Check Questions**

1. Is a service without `profiles` selected when running `docker compose up -d`? What if `--profile debug` is also enabled?
2. What is the difference between `profiles: ["debug"]` and `profiles: ["debug", "observability"]`?
3. If `debug` and `audit` both belong to the `debug` profile, why can `docker compose up -d debug` start only `debug` and its dependencies?
4. How do you enable both `debug` and `observability` from the CLI? How via `COMPOSE_PROFILES`?
5. Why can having a core `api` service requiredly depend on a `helper` service that only belongs to the `debug` profile make the default model invalid?
6. A `smoke-test` belongs to the `test` profile and depends on `core` being healthy: when calling `docker compose run --rm smoke-test`, what happens to the target service and its dependency?
7. If a service belongs to two profiles, does Compose require both to be enabled or just one? Is this AND or OR?
8. Why is running `docker compose up -d` after previously enabling `debug` insufficient to confirm the debug container has been stopped?
9. What is the difference between `docker compose --profile debug stop debug` and `docker compose --profile debug down`?
10. Why do profiles not protect an admin UI with a published port or a service granted the Docker socket?
11. When using the `test` profile in CI, why do you still need a separate `-p` project and to avoid shared external resources?
12. Why is `docker compose config --profiles` not proof that a profile is currently activated or a service is running?

## Official References

- [Docker Compose — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)
- [Compose Specification — Services: profiles](https://docs.docker.com/reference/compose-file/services/#profiles)
- [Docker Compose — Enable profiles through CLI/environment variables](https://docs.docker.com/compose/how-tos/profiles/#start-specific-profiles)
- [Docker Compose — Environment variables: COMPOSE_PROFILES](https://docs.docker.com/compose/how-tos/environment-variables/envvars/#compose_profiles)
- [Docker Compose CLI — docker compose](https://docs.docker.com/reference/cli/docker/compose/)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — stop](https://docs.docker.com/reference/cli/docker/compose/stop/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Compose Specification — Services: depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on)
- [Docker Compose — Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/)

**Remember:** **Profiles select optional service groups for a single Compose invocation.** Services without `profiles` are used by default; multiple profiles on the same service mean **OR**. `--profile`/`COMPOSE_PROFILES` enables a group, while explicitly targeting `up SERVICE` or `run SERVICE` selects the **target and its dependencies**, without automatically starting every service in the same profile. Profiles do not fix a broken dependency graph, do not automatically stop previously running containers, do not create a security boundary, and do not replace project isolation or data lifecycle management.
