# Profiles for Selecting Service Groups by Run Purpose

A Docker Compose project often has multiple components: the API and database are core services; a diagnostic shell is only needed during development; a test runner executes only in CI; an observability dashboard is only needed in certain environments. If you `docker compose up` everything indiscriminately, developer machines waste resources, ports get occupied, and unnecessary tools become additional attack surfaces to defend. Creating too many standalone Compose files, on the other hand, causes configuration duplication and maintenance overhead.

**Compose profiles** let you tag *optional* services and **select which service groups join the application model** on each CLI invocation. For example, `docker compose up -d` starts only the core application; `docker compose --profile dev up -d` adds the development environment; `docker compose --profile debug up -d` adds diagnostic tools without editing the Compose file.

This lesson belongs to the **Compose Configuration** chapter in the Docker module on Engine, images, containers, networking, volumes, Dockerfiles, BuildKit, and operations. You will practice selecting services via `profiles`, `--profile`, and `COMPOSE_PROFILES`, observe the effects of explicit service targets and `depends_on`, verify models with `docker compose config`, and design safe dev/test/debug/ops/CI workflows without mistaking profiles for access control or environment isolation.

**Scope:** Current Docker Compose v2 with Linux containers. This document explains behavior at the Compose CLI and Docker Engine levels; Docker Desktop includes a backend VM layer, yet service selection rules are fundamentally handled by the Compose CLI. The lab uses sample Python/Alpine images, a dedicated project, and host loopback ports. Before running, confirm the right Docker context, project name, and daemon permissions.

## 1. The Problem: Not Every Service Needs to Run All the Time

Suppose an application has the following roles:

| Service | Purpose | Requirement level |
| --- | --- | --- |
| `web` | Main API/website | Always needed |
| `db` | Application database | Always needed if app depends on it |
| `devshell` | Interactive tool shell for coding | Only during development |
| `debugshell` | HTTP/DNS probe, connectivity checks | Only when debugging |
| `inspector` | Tool for viewing state and running ops commands | When debugging **or** operating |
| `smoke` | End-to-end HTTP test | During testing/CI runs |

The standard pattern is to keep core services **without `profiles`** and attach profiles to auxiliary services. Accidentally putting `web` into the `dev` profile causes a default `docker compose up` to **skip running `web`**, misleading people into thinking the application failed.

```mermaid
flowchart TB
    C["Compose project"]
    C --> WEB["web<br/>no profile: core"]
    C --> DEV["devshell<br/>profiles: dev"]
    C --> DEBUG["debugshell<br/>profiles: debug"]
    C --> INSPECT["inspector<br/>profiles: debug, ops"]
    C --> TEST["smoke<br/>profiles: test"]
    DEF["No profile enabled"] --> WEB
    D["Enable dev"] --> DEV
    G["Enable debug"] --> DEBUG
    G --> INSPECT
    O["Enable ops"] --> INSPECT
    T["Enable test"] --> TEST
```

The diagram shows **service eligibility to run** in the model, not a guarantee that all corresponding containers are running at all times. The specific command (`up`, `run`, `stop`, `config`) and prior state still determine the final outcome.

## 2. `profiles` Syntax and Service Selection Rules

The `profiles` field belongs to each service and takes an **array of profile names**:

```yaml
services:
  web:
    image: nginx:1.28-alpine

  devshell:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["dev"]

  inspector:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "ops"]
```

Principles:

1. **No `profiles` declared:** the service is included in the model by default even when no profile is active. This is the right choice for core services.
2. **One profile:** the service is selected when that profile is active, or when the CLI **targets the service directly** in commands supporting that mechanism.
3. **Multiple profiles:** **OR** relationship, not AND. `inspector` is selected if **debug or ops** is enabled; both do not need to be active simultaneously.
4. **Multiple active profiles at once:** Compose takes the union of services matching any active profile, plus core services without profiles.
5. **Profiles do not create new project/network namespaces.** Selected services still belong to the **same Compose project** when you keep the same project name.
6. **Profiles do not modify service attributes.** The same service does not change its image, environment, ports, or memory limit simply because another profile is active; they primarily control **whether the service participates in the model**.

Profile names should be short, stable, and meaningful by purpose, such as `dev`, `test`, `debug`, `ops`, `tools`. Per the Compose Specification, names must match the allowed format of letters, digits, and certain `_`, `.`, `-` characters (with a suitable leading character); do not write names with spaces or arbitrary symbols. **Profile names are case-sensitive**, so teams should standardize on lowercase.

### Service Eligibility Table

| Active profiles | `web` (no profile) | `devshell` (dev) | `debugshell` (debug) | `inspector` (debug/ops) | `smoke` (test) |
| --- | --- | --- | --- | --- | --- |
| None | Yes | No | No | No | No |
| `dev` | Yes | Yes | No | No | No |
| `debug` | Yes | No | Yes | Yes | No |
| `ops` | Yes | No | No | Yes | No |
| `test` | Yes | No | No | No | Yes |
| `dev` and `debug` | Yes | Yes | Yes | Yes | No |
| All | Yes | Yes | Yes | Yes | Yes |

**This table shows the service set selected when evaluating the model for `up` without a specific service target**, not proof of running containers. When containers remain from a previous run, inspect the actual Docker Engine rather than assuming "not selected today = automatically stopped."

## 3. Three Ways to Activate Profiles

### 3.1. The `--profile` Flag on Docker Compose CLI

```bash
# Include core services + services in dev:
docker compose --profile dev up -d

# Include core services + debug + ops:
docker compose --profile debug --profile ops up -d
```

`--profile` is a **global option**, placed after `compose` and before the `up` subcommand. The flag can be repeated multiple times to combine groups. When inspecting models, replace `up -d` with `config --services` to avoid creating containers yet.

### 3.2. The `COMPOSE_PROFILES` Environment Variable

In Bash/POSIX shells:

```bash
# Applies only to this command; does not persist profile in shell afterward.
COMPOSE_PROFILES=dev docker compose config --services

# Enable two groups, comma-separated.
COMPOSE_PROFILES=dev,debug docker compose config --services
```

In Windows PowerShell:

```powershell
$env:COMPOSE_PROFILES = "dev,debug"
docker compose config --services

# Unset only in the current PowerShell session:
Remove-Item Env:COMPOSE_PROFILES
```

This variable only supplies the **active profile list to the Compose CLI**. It does not mean services receive an environment variable named `COMPOSE_PROFILES`: only variables configured on services or inherited per Compose rules enter containers.

### 3.3. Enabling All Profiles

```bash
# Inspect model only; do not start all services yet:
docker compose --profile "*" config --services
```

`"*"` is a wildcard to activate all profiles; **enclose it in quotes** so the shell does not expand it into a file list. In large applications, **never run `--profile "*" up` carelessly on a shared daemon**: debug tools, tests, or one-off jobs could all start together, consuming resources or colliding on ports.

### Global Option and Precedence

`--profile` passed on the CLI usually takes precedence over default profile settings via environment variables. To avoid terminals carrying `COMPOSE_PROFILES` from prior work, **check env state** when running labs or CI. For example, in Bash:

```bash
printenv COMPOSE_PROFILES

# To return to having no default profile:
unset COMPOSE_PROFILES
```

`printenv` returns a non-zero exit code when the variable does not exist; that is normal. Do not add `COMPOSE_PROFILES=debug` to a system-wide shell profile if it would cause every Compose project to accidentally launch debug services.

## 4. Inspecting the Model With `docker compose config` Before Running

The Compose CLI can **parse, merge, interpolate, and filter the model** before creating Docker Engine resources. This is the first step of every profile exercise:

```bash
docker compose version
docker compose config --profiles
docker compose config --services
docker compose --profile dev config --services
docker compose --profile debug config --services
docker compose --profile test config --services
docker compose --profile "*" config --services
```

Meaning:

| Command | Purpose |
| --- | --- |
| `config --profiles` | Lists **profiles declared** in the model |
| `config --services` | Lists **currently selected services** per active profiles/targets |
| `--profile dev config --services` | Views model when **dev** is active |
| `--profile "*" config --services` | Views all selected service groups |
| `config -q` | Validates without printing full YAML |
| `config --format json` | Outputs model in JSON for verification tools, if needed |

**Do not confuse `config --profiles` with a list of currently running profiles:** a project may declare `dev,debug,ops,test` in YAML while zero debug containers are actually running. `docker compose config` also **does not start containers**, check host port availability, or verify application health.

### When Multiple Compose Files Are Merged

```bash
docker compose -f compose.yaml -f compose.dev.yaml --profile dev config
```

Compose merges files according to configuration rules before applying profiles. When a service declares `profiles` in another file, read the **final model** rather than inferring from a single file. Passing `--profile` does not automatically load `compose.dev.yaml`; the two capabilities are completely distinct:

- `-f` selects and **merges configuration files**.
- `--profile` selects **which services in the merged model** are eligible to run.

### Metadata and Secrets in `config`

`docker compose config` can display interpolated environment values, host paths, and sensitive information if misconfigured. For real projects, prefer `config -q` or `config --services` in CI logs and avoid sharing raw `config` output containing tokens/secrets.

## 5. Lab Design: Core `web` With `dev`/`debug`/`ops`/`test` Groups

The lab uses **one `compose.yaml` file** to demonstrate profiles cleanly without writing a Dockerfile or extra source files. Create a test directory `ps006-profiles-lab` and put the following into `compose.yaml`.

**Prerequisites:** Docker Engine running Linux containers, Compose v2, permission to pull `python:3.13-alpine` and `alpine:3.23`, and port `127.0.0.1:18086` free. Confirm no valuable project already uses the name `ps006-compose-profiles` before calling `up`/`down`. Shell examples use Bash; on PowerShell run equivalent Docker commands while adapting env syntax to the shell.

```yaml
name: ps006-compose-profiles

services:
  web:
    image: python:3.13-alpine
    command:
      - sh
      - -ec
      - |
        mkdir -p /site
        echo hello-from-web > /site/index.html
        exec python -m http.server 8000 --bind 0.0.0.0 --directory /site
    ports:
      - "127.0.0.1:18086:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 5s

  devshell:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["dev"]
    depends_on:
      web:
        condition: service_healthy

  debugshell:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      web:
        condition: service_healthy

  inspector:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "ops"]
    depends_on:
      web:
        condition: service_healthy

  smoke:
    image: alpine:3.23
    command:
      - sh
      - -ec
      - |
        wget -qO- http://web:8000/ | grep -q "hello-from-web"
        echo "SMOKE PASS"
    profiles: ["test"]
    depends_on:
      web:
        condition: service_healthy
```

### Why Choose This Model?

- `web` is the **core service**, has no profiles, and is selected by default.
- `devshell` is only in `dev`; `debugshell` is only in `debug`.
- `inspector` uses **OR** between `debug` and `ops`, illustrating multiple profiles on one service.
- `smoke` belongs to `test`, running an HTTP probe with an exit code suitable for testing.
- All optional services depend only on **profile-less `web`**. Thus activating a single profile **never drops its dependency from the model**.
- Only `web` publishes a port to **host loopback**; tool containers expose no public ports.
- `depends_on: condition: service_healthy` makes tools wait for `web`'s healthcheck, though **it does not replace retries** if `web` fails after starting.

**This lab illustrates profiles, not production design.** The `sleep 3600` shells simply keep tool containers alive long enough for practice; they do not collect metrics, run automatic checks, or confer special security permissions. `smoke` is a basic HTTP check and does not prove the full application satisfies business requirements.

## 6. Lab 1 — Selecting Models by Profile Without Creating Containers

From the directory containing `compose.yaml`:

```bash
docker context show
docker compose version
docker compose config -q
docker compose config --profiles
docker compose config --services
```

Without an external `COMPOSE_PROFILES` or `--profile` option, `config --services` is expected to list only `web`. `config --profiles` is expected to list `debug`, `dev`, `ops`, `test` (print order may vary).

Check the variants:

```bash
docker compose --profile dev config --services
docker compose --profile debug config --services
docker compose --profile ops config --services
docker compose --profile test config --services
docker compose --profile dev --profile debug config --services
docker compose --profile "*" config --services
```

**Understand the results rather than memorizing output order:**

| Command | Expected service set |
| --- | --- |
| No profile active | `web` |
| `--profile dev` | `web`, `devshell` |
| `--profile debug` | `web`, `debugshell`, `inspector` |
| `--profile ops` | `web`, `inspector` |
| `--profile test` | `web`, `smoke` |
| `--profile dev --profile debug` | `web`, `devshell`, `debugshell`, `inspector` |
| `--profile "*"` | All five services |

While inspecting `config`, no container needs to run. If the Docker daemon is unreachable yet `config` still parses YAML, that reflects the difference between **CLI model inspection** and **Engine execution**; testing `up` still requires the daemon.

## 7. Lab 2 — Default `up` Runs Only Core Services

Before executing, list existing containers to avoid confusion:

```bash
docker compose ps -a
docker ps -a --filter 'label=com.docker.compose.project=ps006-compose-profiles'
```

Start:

```bash
docker compose up -d
docker compose ps
curl -i http://127.0.0.1:18086/
```

Expected:

- Container `web` is created, runs the HTTP server, and has a healthcheck.
- The URL returns `hello-from-web` once `web` is ready.
- No `devshell`, `debugshell`, `inspector`, or `smoke` containers are **newly created** by default `up`.
- A project network is created by the Engine so services can resolve each other's names later.

Note that `docker compose ps` shows the **actual state of containers belonging to the project**, not the full list of services declared in YAML. To verify each container, compare `docker compose config --services` with `docker ps -a --filter label=...`.

Finish this step and keep the environment clean for the next lab:

```bash
docker compose down
```

**Run `down` only inside the exact lab directory and project.** This removes project containers/networks and should not be run on projects holding active data.

## 8. Lab 3 — Enable `dev`, Call the API From the Development Shell

Start the development group:

```bash
docker compose --profile dev up -d
docker compose --profile dev ps
```

Once `web` is healthy, `devshell` starts. Test communication inside the Docker network:

```bash
docker compose --profile dev exec devshell \
  wget -qO- http://web:8000/
```

You will see `hello-from-web`. `devshell` does not need any published port, because the request from `devshell` to `web` uses the **service DNS name** and container port `8000` inside the Compose network.

### Verify `inspector` Does Not Auto-Start in the `dev` Group

```bash
docker ps --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker compose --profile dev config --services
```

The `dev` service set includes only `web` and `devshell`. Without `debug` or `ops` enabled, `inspector` is not selected.

### Why Do Profiled Services Still Share a Network?

A profile is not a network driver. When `devshell` is created, the Engine attaches it to the **same Compose project's default network** (per the lab model). To isolate service groups by trust level, declare separate **networks**, policies, firewalls, and user/secret permissions; never treat profiles as a firewall.

Clean up the right group:

```bash
docker compose --profile dev down
```

In Compose v2, active profiles affect which services are selected for lifecycle operations. Therefore, be **consistent with project and profile sets** when cleaning up the lab; do not assume `docker compose down` without profiles always catches and stops every profiled service run earlier.

## 9. Lab 4 — Enable `debug`, `ops`, and OR Profiles on a Single Service

### 9.1. The `debug` Group

```bash
docker compose --profile debug up -d
docker compose --profile debug ps

docker compose --profile debug exec debugshell \
  wget -qO- http://web:8000/

docker compose --profile debug exec inspector \
  wget -qO- http://web:8000/
```

With `debug` active, `web`, `debugshell`, and `inspector` are expected to be selected. `devshell` is absent because `dev` is off; `smoke` is absent because `test` is off.

Why `inspector` runs: `profiles: ["debug", "ops"]` means **debug OR ops**. Both profiles do not need to be enabled at once.

### 9.2. Inspect From Docker Engine

```bash
docker ps --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker network ls
```

Which services Compose selected and which containers the Engine **actually has running** are two related yet distinct questions. If a service shows `Exited`, inspect `docker compose logs` and why the process stopped. `config --services` does not prove containers are healthy.

Read specific container labels:

```bash
DEBUG_ID="$(docker compose --profile debug ps -q debugshell)"
docker inspect --format \
  'project={{index .Config.Labels "com.docker.compose.project"}} service={{index .Config.Labels "com.docker.compose.service"}}' \
  "$DEBUG_ID"
```

For a single instance, output should be project `ps006-compose-profiles`, service `debugshell`. **`profiles` is a Compose model attribute, not a container runtime security boundary**; service/project labels identify Engine-managed objects.

### 9.3. Clean Up `debug` and Run Only `ops`

```bash
docker compose --profile debug down

docker compose --profile ops up -d
docker compose --profile ops ps
docker compose --profile ops exec inspector \
  wget -qO- http://web:8000/
```

With `ops` enabled and `debug` off, only `web` and `inspector` are selected. `debugshell` is not a prerequisite for `inspector`; the two services are completely independent in the lab config.

After verifying:

```bash
docker compose --profile ops down
```

**Takeaway:** listing two names in a **single service's** `profiles` does not require both to be active together. If you truly need a feature group enabled only when two conditions both hold, Compose profiles alone do not offer a logical AND operator; redesign with separate override files or explicit conditional orchestration commands.

## 10. Direct Targeting: No Need to Enable the Entire Profile

This is the most important point when working with one-off debug/test tools. In Compose v2, a **service specified directly in a command** can be selected even if its profile is not active. Compose starts the targeted service and resolves its `depends_on` appropriately, yet **does not automatically start other services merely because they share the same profile**.

### Lab 5 — Directly Invoking `debugshell` With `run`

Ensure the previous lab is cleaned up or confirm the project contains only intended resources. Run:

```bash
# Not passing --profile debug at all.
docker compose run --rm debugshell \
  wget -qO- http://web:8000/
```

Expected behavior:

1. Compose **recognizes `debugshell` despite its `debug` profile** because the command targets it directly.
2. Due to `depends_on`, Compose ensures `web` is started and healthy per the declared condition.
3. A **one-off container** for `debugshell` runs `wget`, receives content from `web`, and exits.
4. `--rm` removes the one-off container upon completion.
5. Service `inspector` also carries the `debug` profile, yet **does not automatically start just because you targeted `debugshell`**.

Verify:

```bash
docker ps -a --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker compose logs --tail 25 web
```

On a previously cleaned project, no new `inspector` container exists. **If `--profile debug up` was run earlier without cleanup, `inspector` may still be running from that run**; its presence does not mean `run debugshell` started it.

### Targeting With `up`

Similarly:

```bash
# Target the service directly without enabling all of debug:
docker compose up -d debugshell
```

Compose is expected to start `debugshell` and its dependency `web`, without creating `inspector` unless selected by profile or another target. This command **starts normal service containers**, unlike `run` which creates a one-off container.

### Does `exec` Auto-Create a Container When Not Running?

No. `docker compose exec debugshell ...` executes a command inside an **existing running service container**; it is not used to create a service that has never started. If the service is not running, choose `up` or `run` as appropriate.

Clean up the right group after the lab:

```bash
docker compose --profile debug down
```

To verify accurately instead of guessing, inspect `docker ps -a --filter label=...` afterward. Do not run `down -v` on projects with data to preserve.

## 11. Lab 6 — The `test` Profile and One-Off Smoke Tests in CI

The `smoke` service is designed to **run to completion and exit**. If a learner runs `docker compose --profile test up -d`, the `smoke` container may end up in state `Exited (0)` after passing; that is **proper behavior for a one-shot job**, not a crashed web server.

### Run the Smoke Test

```bash
# Target smoke directly without enabling --profile test.
docker compose run --rm smoke
```

Because `smoke` is targeted directly and depends on `web`, Compose creates/starts the dependency if needed. Once `web` is healthy, the `smoke` container runs `wget`, checks that the response body contains `hello-from-web`, and prints:

```text
SMOKE PASS
```

If HTTP fails or the content does not match, `sh -ec` must exit non-zero per the lab's pipeline logic. `grep -q` checks **substring presence**, not full system readiness; real CI needs assertions on status codes, features, security, and appropriate dependencies.

### Why Is `run --rm` Better Suited Here Than `up -d`?

| Characteristic | `docker compose run --rm smoke` | `docker compose --profile test up -d` |
| --- | --- | --- |
| Container type created | One-off container for command | Normal service container |
| Exits when test ends | Yes, then removed via `--rm` | Container exits, yet resource remains for inspect/logs until cleaned |
| Capturing exit code in CI | Easily obtained directly from `run` | Needs separate wait/orchestration to check exit status |
| Other services in same profile | Do not auto-run unless targeted/enabled | Selected if `test` profile is enabled |
| Use case | One-off migrations/tests/utilities | Long-running services or custom-designed test groups |

### Enable `test` Explicitly When Inspecting the Model

```bash
docker compose --profile test config --services
docker compose --profile test config -q
```

Expected service set is `web` and `smoke`. Do not infer from an `Exited (0)` service that the `test` profile failed; verify **exit code, logs, and completion time**.

### Clean Up After Testing

```bash
docker compose --profile test down
docker ps -a --filter 'label=com.docker.compose.project=ps006-compose-profiles'
```

The goal is zero running containers left in the lab project. Never delete similarly named resources belonging to other projects. If old containers remain, check labels/project/profile and why they exist before deleting.

## 12. `depends_on` and Profiles: Dependencies Must Exist in the Model

**Profiles select services; they do not rewrite the dependency graph.** This causes configuration errors when a service in one profile references a service existing only in another profile.

### Broken Example: Debug Service Depends on Test-Only Service

**Standalone** example (do not alter the active lab file):

```yaml
services:
  web:
    image: nginx:1.28-alpine

  test-data:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["test"]

  debug-tool:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - test-data
```

If only `debug` is enabled, `debug-tool` enters the model, while `test-data` **does not** because it belongs solely to `test`. Compose **may report an invalid model because `depends_on` cannot find a selected service**. Do not rely on Compose automatically activating the `test` profile just because a dependency name appears.

Verify with a separate test file `compose.bad.yaml` if you create it per the example:

```bash
# Expected to fail with a dependency error for the standalone debug model.
docker compose -f compose.bad.yaml --profile debug config -q
```

Run the command above only if you **created the separate example file**; it is not part of the main lab. There is no need to create broken files inside a production repository to verify the lesson.

### Fix 1 — Make the Dependency a Core Service

If `test-data` is actually always required whenever `debug-tool` runs and is safe for all environments, **remove `profiles` from the dependency** so it always stays in the model:

```yaml
services:
  test-data:
    image: alpine:3.23
    command: ["sleep", "3600"]

  debug-tool:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - test-data
```

However, if `test-data` is only for testing and must not run in production, **do not remove its profile just to silence the error**; redesign the dependencies or environment files instead.

### Fix 2 — Dependency Shares the Same Profile

```yaml
services:
  test-data:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "test"]

  debug-tool:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug"]
    depends_on:
      - test-data
```

Now enabling `debug` includes both `debug-tool` and `test-data` in the model. Placing multiple profiles on the dependency means **OR**, so `test-data` also runs when enabling `test` alone. Accept that consequence intentionally.

### Fix 3 — Enable All Actually Needed Profiles

With the original broken example, if you have a **valid operational reason** to use both groups together:

```bash
docker compose -f compose.bad.yaml \
  --profile debug --profile test config -q
```

Once both profiles are active, the dependency in the model becomes valid. Yet this approach is appropriate only when the **`test` group** genuinely belongs alongside **`debug`**; do not blindly enable every profile to mask a design flaw.

### Other Reference Types Must Also Be Checked

Besides `depends_on`, `links`, `extends`, and shared namespace/resource references like `service:xxx` do not automatically activate services excluded by profiles. The Compose Specification requires references to be valid within the active model.

**Rule of thumb:** so a project never breaks when enabling any profile independently, every profiled service should depend either on **profile-less core services** or on services **enabled by at least one common profile** across all intended combinations.

## 13. There Is No "Profile AND"; Multiple Profiles Are a Union of Services

Beginners sometimes write:

```yaml
services:
  metrics:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["debug", "ops"]
```

expecting `metrics` to run only if **debug AND ops** are both active. That is a misconception: it only requires **debug OR ops**.

### Two Requirements to Keep Separate

| Requirement | Directly satisfied by Compose profiles? | Approach |
| --- | --- | --- |
| "Use tools during development" | Yes | `profiles: [dev]` |
| "Use tools during debug or ops" | Yes | `profiles: [debug, ops]` |
| "Only use tool when debugging AND on staging" | No built-in AND operator | Split override files or have CI script choose separate model |
| "When profile `test` is active, `web` must use mock DB instead of real DB" | Does not mutate a service | Use overrides/proper service declarations, check dependencies and networks |

### Options When Multiple Conditions Are Needed

Example using **different Compose files**:

```text
compose.yaml          # core services and safe defaults
compose.dev.yaml      # source mounts, watch, debug settings
compose.test.yaml     # test environment, mock services, and test commands
```

Combined:

```bash
docker compose -f compose.yaml -f compose.test.yaml \
  --profile test config
```

Using `-f` **merges/overrides model configuration**, unlike `--profile` which filters services. This example only illustrates organization; create files with valid service dependencies before running.

## 14. Profiles Are Not Namespaces, Permissions, or a Security Layer

Profiles keep **a group of services unselected by default**, yet provide no trust boundary:

- Anyone authorized to invoke Docker Engine/Compose can still **directly target** a profiled service and start it.
- Services in the same project can share the default network unless network separation is declared, regardless of profile.
- Top-level `networks`, `volumes`, `configs`, and `secrets` in Compose **do not become protected resources via profiles**; those definitions have their own management rules.
- Enabling `debug` may launch containers with network-probing or log-reading tools; maintain least privilege, avoid privileged mode, and avoid unnecessary Docker socket mounts.
- Never place API tokens, passwords, or private keys directly in a Compose file merely because the service carries a `dev` profile.
- Profiles **do not replace** authentication/authorization, firewalls, network segmentation, or secret management.

### Managing Ports and Resources of Tools

In the lab, only `web` has `ports: ["127.0.0.1:18086:8000"]`. Tool containers publish no ports, reducing port collisions and exposed debug interfaces. If adding a `debug UI` with a port, bind loopback for local labs, check daemon/OS/firewall rules, and require authentication whenever remote access is truly needed.

The `ops` profile also carries no implicit "read-only" privilege. If `inspector` runs as root or mounts sensitive host paths, **it still poses risk once started**. Use Compose security options and host policies rather than relying on profile names.

## 15. `COMPOSE_PROFILES` in `.env`, Shell, and CI

A project can store default profiles via `COMPOSE_PROFILES` in the environment used to run Compose, yet remember **profile selection is a CLI input**, not state permanently persisted in Docker Engine.

### Example on a Developer Machine

`.env` file:

```dotenv
# Use on developer machine only when intentionally enabling dev by default.
COMPOSE_PROFILES=dev
```

When invoking:

```bash
docker compose config --services
docker compose up -d
```

Compose can use `COMPOSE_PROFILES=dev` to activate `dev`, even when the operator did not type `--profile dev` in the command. **That is why two machines with identical `compose.yaml` files can launch different sets of services** if their environment variables differ.

### Shell Environment Can Alter Results

In many cases, variables exported in the shell can override defaults in `.env` per Compose's environment rules. Check:

```bash
printenv COMPOSE_PROFILES
docker compose config --profiles
docker compose config --services
```

`config --profiles` lists **defined** profiles, not necessarily currently active ones. `config --services` shows the selected service set after evaluating the active profile sources.

### Use Explicit Profiles in CI

In pipelines, it is better to specify explicitly:

```bash
docker compose -p ci-demo --profile test config -q
docker compose -p ci-demo --profile test config --services
```

In real CI environments, replace `ci-demo` with a **per-job** project name if jobs can run concurrently. Even in lab examples with a fixed top-level `name`, `-p` still overrides it to separate resources, provided the same `-p` is passed consistently to `up`, `run`, and `down`.

**Never treat profile names as a guarantee that production cannot run debug containers.** Anyone with CLI access can pass `--profile debug` or target a debug service directly.

## 16. Lifecycle When Switching From One Profile to Another

Profiles affect **service selection per Compose command**. They are **not a daemon automatically watching and stopping all containers no longer belonging to the new profile**.

### Easy-to-Misunderstand Scenario

Suppose you ran:

```bash
docker compose --profile debug up -d
```

And then ran:

```bash
docker compose up -d
```

The second command uses the default core model, yet **you cannot assume `debugshell` and `inspector` were definitely removed or stopped**. Containers may remain running from the earlier invocation depending on the action taken, profile selection, and how Compose manages resources/orphans.

Inspect **Engine state** instead of relying on differences between two `config --services` calls:

```bash
docker ps -a \
  --filter 'label=com.docker.compose.project=ps006-compose-profiles'
docker compose ps -a
```

`docker ps -a` with the project label reveals all Engine containers of the project, even when the current Compose command's filter excludes them from the selected service set.

### Use the Right Profiles When Cleaning Up

Per Compose guidance, `docker compose --profile debug down` applies to activated debug services and profile-less services in the project. Conversely, a `docker compose down` without profiles **should not be assumed to clean up every optional profiled service ever run**.

```bash
# For the LAB project, when cleaning all groups used:
docker compose --profile dev --profile debug \
  --profile ops --profile test down

# Verify result via Engine metadata:
docker ps -a \
  --filter 'label=com.docker.compose.project=ps006-compose-profiles'
```

Perform this only when the entire project is genuinely your lab. Some project-related objects may exist outside service containers (images, volumes, or externally managed networks). **Never run `docker system prune` or `docker volume prune`** merely because resources remain after `down`.

If you need to stop **one optional service** without affecting others:

```bash
docker compose --profile debug stop debugshell
```

This command only requests stopping the targeted service's container, rather than shutting down the entire debug profile on a running system. To remove stopped containers, use `docker compose rm` with appropriate scope/flags after confirming names.

### Consistency When Modifying Configuration

If you edit a service's `profiles` in YAML, or change the project name, old containers do not vanish automatically just because the file changed. A controlled release cycle requires:

1. Inspecting before/after models with `config --services` and `config --profiles`.
2. Inventorying existing containers/services by project label.
3. Deciding which services need create, restart, stop, or remove.
4. Running the appropriate Compose command with matching project name/context.
5. Re-verifying Engine state, logs, and business endpoints.

**Do not blindly pass `--remove-orphans`** right after switching profiles: containers outside the newly selected model may be treated as orphans or unexpectedly affected. Carefully review the meaning and resource list before deleting; for projects with real data, keeping or deleting must be intentional.

## 17. CI/CD: Selecting Test Groups Reproducibly

CI's goal is to run the **right** test services, capture the exit code, and clean up the exact project without touching other jobs' data.

### Bash Pipeline Example

```bash
#!/usr/bin/env bash
set -eu

# Only for an isolated CI job; never share a project name on a shared runner.
PROJECT="ci-profiles-example"

# Validate model before creating containers:
docker compose -p "$PROJECT" --profile test config -q
docker compose -p "$PROJECT" --profile test config --services

# Run smoke directly. Compose resolves the target service and dependency.
# smoke's exit code is returned by run on failure.
docker compose -p "$PROJECT" run --rm smoke

# Clean up services used in the job:
docker compose -p "$PROJECT" --profile test down
```

This **illustrates the main flow**, not a failure-proof CI script. Under `set -e`, if `run smoke` fails, the final `down` command **will not execute**. Real pipelines should use a cleanup/trap or a dedicated `always`/`finally` step:

```bash
#!/usr/bin/env bash
set -eu

PROJECT="ci-profiles-example"

cleanup() {
  docker compose -p "$PROJECT" --profile test down
}
trap cleanup EXIT

docker compose -p "$PROJECT" --profile test config -q
docker compose -p "$PROJECT" run --rm smoke
```

In a real CI system, generate a **unique project name per job** (e.g., from a sanitized job ID), avoid colliding fixed host ports, set job timeouts, and collect logs before cleanup on test failure. If the runner needs no host port, consider a CI override file that **drops `web`'s published port**; profiles alone **do not modify `web`'s `ports` attribute**.

### Fixed Project Name Issue in the Lab

The lab file uses `name: ps006-compose-profiles` for easy demonstration. When multiple CI jobs run concurrently on one daemon, **never share the same project name and host port `18086`**. `-p` changes the project name, yet **does not change host port 18086**; for true parallelism, parameterize the port or omit host port publishing in CI, then verify the merged model.

### Why a `test` Profile Does Not Replace a Test Runner

Profiles only decide which services **are selected**. They do not automatically:

- Know when tests should run.
- Capture exit codes of every job if only `up -d` is called.
- Block merges when assertions fail.
- Collect artifacts, logs, or coverage reports.
- Clean up images, volumes, or secrets per retention policy.

The CI platform or job script must still orchestrate those responsibilities.

## 18. When to Use Profiles vs. Multiple Compose Files?

| Problem | Are profiles suitable? | Suggestion |
| --- | --- | --- |
| Add a debug shell or analysis tool | **Very suitable** | Attach `profiles: [debug]` to auxiliary service |
| Run a one-off HTTP smoke test | **Suitable** | `profiles: [test]` and `docker compose run --rm smoke` |
| Enable an observability dashboard on certain runs | **Suitable**, if security/ports are designed | `profiles: [ops]` |
| Switch `DATABASE_URL` on the same `web` between dev/prod | **Insufficient** | Use environment-specific env/overrides/secrets |
| Replace dev source bind mount with immutable image in prod | **Insufficient** | Use `compose.dev.yaml`/`compose.prod.yaml` |
| Specify different CPU/RAM per environment | **Cannot do on its own** | Use override files or proper config tooling |
| Guarantee nobody can run a debug container in prod | **No** | Docker daemon permissions, CI policy, deployment controls |
| Deploy the same app across multiple hosts/clusters | **Not a profile feature** | Use an appropriate orchestration platform |

### Combining Profiles With Override Files

Example organization:

```text
project/
├── compose.yaml         # core services, networks, named volumes
├── compose.dev.yaml     # source bind, watch, ports, and debug settings
└── compose.ci.yaml      # reduce host ports, add test-specific options
```

Command:

```bash
docker compose -f compose.yaml -f compose.dev.yaml \
  --profile dev config
```

first **merges** the two files into one application model, and then applies the profile. Ensure service dependencies and post-merge configurations are valid; `docker compose up` by default does not automatically select `compose.ci.yaml` just because the `test` profile is enabled.

### Profiles Do Not Switch `build.target`

If you want to build different multi-stage Dockerfile targets for dev vs. prod, use `build.target`, `build.args`, and controlled override files or CI variables. `profiles` only selects services; it does not make Docker pick a different stage inside an already-declared `web` service.

## 19. Common Troubleshooting Table

| Symptom | Likely cause | Check/remediation |
| --- | --- | --- |
| `docker compose up` starts only `web`, missing `devshell` | `devshell` has a profile, yet `dev` is not enabled | `config --profiles`, `--profile dev up` |
| `--profile ops` includes `inspector` without `debugshell` | `inspector` has `["debug","ops"]` with OR logic | Check `profiles` list on each service |
| `--profile dev` did not change `APP_MODE` on `web` | Profiles do not modify service attributes | Use interpolation/overrides, inspect `config` |
| Enabling `debug` reports missing dependency | `depends_on` points to a service in another profile only | Move dependency into valid model or enable required profiles |
| Targeted `debugshell`, yet `inspector` did not start | Direct targeting does not start all services in that profile | Use `--profile debug up` if you want the whole group |
| `docker compose exec debug...` says service is not running | `exec` does not create/start containers | Deliberately use `up` or `run` |
| `docker compose run smoke` ran and exited | One-off job succeeded or failed | Inspect exit code/output, use `--rm` as needed |
| `up -d` ran `smoke` and left `Exited (0)` | `smoke` is a one-shot command | Use `run`/test job for exit status rather than expecting Up |
| `debug` not enabled, yet old debug container still seen | Leftover container from an earlier run not cleaned | `docker ps -a` by project label, clean right service/profile |
| `docker compose down` failed to remove all tool containers | Active profile set did not match earlier run | Enable all relevant profiles during `down`, check labels |
| `up` on another project collides on name/port | Wrong `-p`, `name`, Docker context, or fixed port | `docker context show`, `config`, `ps`, use allowed host port |
| Second CI job fails with `port already allocated` | Multiple jobs share host `18086` | Use override removing host port or dynamic/per-job ports |
| YAML has profiles, yet `config --profiles` misses them | Wrong Compose file, merge/override, or typo | Pass right `-f`, check `config`, verify `profiles` is an array |
| `COMPOSE_PROFILES` runs debug unexpectedly | Shell/`.env` still has it set | `printenv COMPOSE_PROFILES`, inspect model, unset |
| `config --services` is right, yet container fails to come Up | Build/pull/start/healthcheck/runtime error | `docker compose ps -a`, logs, inspect State |
| `test` profile ran, yet CI has no report | Profiles only select services, do not collect reports | Design CI script/collector/exit-code handling |
| Switching profiles "lost database data" | Actually changed project name or volume name/mount | Inventory volumes and labels; **do not prune** |
| Debug container reads another service's secrets | Shared mounts/networks/credentials and broad permissions | Separate secrets, mounts, networks, permissions; profiles do not protect |

## 20. Three Design Scenarios and How to Choose

### Scenario A — Developers Want Extra Tools When Debugging

Core `web` and `db` always run. DNS probes, shells, and inspectors are needed only when debugging.

**Solution:** keep `web`/`db` profile-less, assign optional tools to `debug`. Developers run `docker compose --profile debug up -d` when needing the whole toolkit or `docker compose run --rm debugshell COMMAND` for a single task.

**Trade-offs:** tool containers consume RAM, network, and access rights; do not publish debug ports publicly, and do not casually mount `docker.sock` or the host root.

### Scenario B — Pipeline Needs to Run Migrations Then Smoke Tests

Migrations and smoke tests do not need to run as permanent daemons.

**Solution:** if using one-off services, tag them `profiles: [tools]`/`profiles: [test]` respectively, invoking `docker compose run --rm migration` and `docker compose run --rm smoke` with clear dependencies. In Compose versions supporting dedicated **jobs**, you can evaluate job models, though that is a version-dependent feature unnecessary for the basic lab.

**Trade-offs:** you need idempotent migration/locking, exit codes, logs, and CI cleanup. Profiles do not dictate business migration ordering unless you declare and coordinate commands properly.

### Scenario C — Using One Project for Dev and Production

Production runs release images without source bind mounts, while dev needs hot reload and debugging.

**Solution:** separate config differences into `compose.dev.yaml`/`compose.prod.yaml`, and use `profiles` for **auxiliary tools** (shells, debug UIs, tests). Verify `docker compose ... config` for each combination and protect environment-specific secrets.

**Trade-offs:** multiple override files add management overhead, yet remain far clearer than forcing `profiles` to do what they were not designed for (altering a service's environment or image).

## 21. Checklist Before Adopting Profiles in a Project

- **Were any core services accidentally tagged with a profile?** Core services should run when no profile is active.
- **Are profile names standardized?** Prefer `dev`, `test`, `debug`, `ops`, or team conventions.
- **Are multi-profile services understood as OR?** Do not mistake them for AND conditions.
- **Do services have valid `depends_on` across all supported profile combinations?** Especially cross-profile dependencies.
- **Do you need the whole group or a single service?** Choose `--profile up` or direct service targeting accordingly.
- **Does CI capture exit codes for smoke/migration runs?** Never use `up -d` and treat `Up` status as test pass.
- **Have models been checked with `config --profiles` and `config --services`?** Never test in production before knowing the selected service set.
- **Is `COMPOSE_PROFILES` set in the shell or `.env`?** Avoid activating groups unintentionally.
- **Are the project name, Compose files, and Docker context right?** A different project name can create completely new resources.
- **Are there services/ports that must not run concurrently?** Check host ports and machine resources.
- **Are profiles mistakenly treated as a firewall or permission policy?** Add networks, secrets, identities, and runtime hardening.
- **Do environment configurations need to change?** Use `-f`/env/config overrides; profiles do not edit service fields.
- **Are old containers from other profiles still around?** Inspect Docker Engine state, not just the current model.
- **Does cleanup have the matching scope?** Enable all relevant profiles, verify before/after, avoid `down -v`/prune.
- **Are test records reliable?** Preserve CI status, logs, and failure cases.

## 22. Self-Check Questions and Exercises

**Question 1.** If service `web` has no `profiles` and `devshell` has `profiles: [dev]`, which services are selected by running `docker compose up` with no profiles?

**Question 2.** Write a CLI command enabling both `debug` and `ops`, inspecting only the model without creating containers.

**Question 3.** Does `profiles: ["debug", "ops"]` on `inspector` mean OR or AND? If only `ops` is enabled, is `inspector` eligible to run?

**Question 4.** Distinguish `docker compose config --profiles` from `docker compose config --services`.

**Question 5.** What does `COMPOSE_PROFILES=dev,debug` do? Does it automatically pass that variable into the `web` container?

**Question 6.** If `--profile test` is passed without targeting a service, which services in the lab are selected?

**Question 7.** Why can `docker compose run --rm debugshell wget ...` run even when `debug` has not been enabled?

**Question 8.** When directly targeting `debugshell`, can you assume `inspector` in the same profile automatically starts?

**Question 9.** Does `docker compose exec debugshell ...` automatically create a container if `debugshell` has not been started?

**Question 10.** If `debug` is enabled yet `debug-tool` depends on `test-data` which has only the `test` profile, what error can occur? Give two ways to resolve it.

**Question 11.** When multiple profiles are active simultaneously, does Compose take the intersection or union of services?

**Question 12.** `docker compose up -d` is run without `debug` after a previous `--profile debug up -d`. Are old debug containers guaranteed to have been removed?

**Question 13.** Does `docker compose down` without profiles always clean up all services belonging to every profile ever run?

**Question 14.** Why does `--profile debug` not automatically create an isolated Docker network?

**Question 15.** Should `profiles: [prod]` be relied upon to prevent users from running debug containers in production?

**Question 16.** Does the `dev` profile automatically change `ports` or enable source-code bind mounts on `web`?

**Question 17.** If CI needs to run a one-off smoke test and capture its exit code, is `run --rm smoke` or `up -d` better? Why?

**Question 18.** Why can a Compose file with fixed host port `18086` collide when two CI jobs enable the `test` profile concurrently?

**Question 19.** Distinguish using `-f compose.dev.yaml` from `--profile dev`.

**Question 20.** Before removing old debug services, what evidence should you collect to avoid cleaning up the wrong project?

### Suggested Answers

1. Only `web`; services belonging to `dev` are not selected by default.
2. `docker compose --profile debug --profile ops config --services`.
3. **OR**; enabling `ops` alone is enough to select `inspector`.
4. `--profiles` lists declared profile names; `--services` lists services in the currently selected model.
5. Enables both groups in the Compose CLI; the variable does not automatically enter containers without corresponding variable-passing config.
6. `web` and `smoke`.
7. The command **directly targets** the service; Compose allows selecting a profiled service even when its profile is not active.
8. No. Direct targeting implies only that service and its required dependencies; other services sharing the profile do not auto-start.
9. No. `exec` requires an already-running service container; `run` creates a one-off container, and `up` creates/starts service containers.
10. `depends_on` references a service filtered out by profiles so the model is invalid; fix by making the dependency profile-less, sharing a common profile, or enabling all needed profiles.
11. **Union** of services selected by active profiles, plus core services.
12. No. Selecting a new model does not necessarily stop/remove all containers created in previous runs.
13. Do not assume so. Enable all relevant profiles when cleaning up and verify via `docker ps -a` with project labels.
14. Profiles are a service filter; networks are separate Compose resources requiring intentional segmentation declarations.
15. No. Anyone with Docker permissions can enable profiles or target services; access controls, policies, and Engine protection are required.
16. No. `profiles` does not mutate `web`'s attributes; use env/override files or appropriate service config.
17. `run --rm smoke` because a one-off job returns its exit code directly and removes the container upon exit.
18. Different project names do not change a fixed host port; two jobs compete for `127.0.0.1:18086` on the same host.
19. `-f` merges/modifies **model configuration**, while `--profile` selects **services** within that model.
20. Check Docker context, Compose project name, project/service labels, container IDs, running states/commands, and dependencies before stopping/removing.

## Official References

- [Docker Docs — Using profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/): service selection rules, enabling multiple profiles, direct targeting, and cleaning resources by profile.
- [Docker Docs — Compose Specification: Profiles](https://docs.docker.com/reference/compose-file/profiles/): active service model, dependencies, and invalid cases when profiles exclude targets.
- [Docker Docs — Compose services: profiles](https://docs.docker.com/reference/compose-file/services/#profiles): declaring `profiles` per service.
- [Docker Docs — Docker Compose CLI options](https://docs.docker.com/reference/cli/docker/compose/): `--profile`, `-p`, `-f`, and orchestration principles.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): `--profiles`, `--services`, `--format`, `-q`.
- [Docker Docs — Pre-defined environment variables](https://docs.docker.com/compose/how-tos/environment-variables/envvars/): `COMPOSE_PROFILES` and CLI environment variables.
- [Docker Docs — Docker Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off containers, `--rm`, service targets, and dependencies.
- [Docker Docs — Compose startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on`, `service_healthy`, and startup ordering limits.
- [Docker Docs — Compose merge](https://docs.docker.com/compose/how-tos/multiple-compose-files/merge/): multiple Compose files and merge ordering.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): removing resources and effects on volumes.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): default networks and service name DNS.
- [Docker Docs — Docker Engine contexts](https://docs.docker.com/engine/manage-resources/contexts/): selecting the right daemon when running Compose.

**Key takeaway:** `profiles` help **select service groups** by run purpose; they do not replace override files, do not adjust a service's configuration, and do not provide security boundaries. Without profiles, core services remain selected; enabling one or more profiles brings in matching services via **OR** logic. Directly targeting a service can launch it and its dependencies **without enabling the entire group**, yet dependencies are valid only when present in the model. Always check `docker compose config --profiles` and `docker compose config --services` before running, verify containers via Docker Engine, and clean up the exact project/profiles afterward.
