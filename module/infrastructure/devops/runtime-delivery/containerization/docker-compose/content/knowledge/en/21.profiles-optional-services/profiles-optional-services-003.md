# Activating Profiles via CLI or COMPOSE_PROFILES

In the **Profiles and Optional Services** chapter of the **DEVOPS_DOCKER_COMPOSE** module, a development stack often contains components that are **always needed**—such as web, API, database, and cache—as well as components **only used on demand**—such as diagnostic tools, admin pages, mock servers, smoke tests, or log collectors. Starting every service every time makes the environment heavy, slows startup, increases port collisions, and widens unnecessary access scope.

Docker Compose lets you attach **`profiles` per service**. When the corresponding profile is not activated, optional services are omitted from the default set of launched services. You can enable them using **`docker compose --profile <name> up -d`** or the **`COMPOSE_PROFILES`** variable, without maintaining multiple near-identical copies of your configuration just to add or remove a service.

This lesson walks through assigning profiles, activating them via CLI or environment variables, and verifying them in practice on a stack with Nginx, Redis, a debug container, and a smoke test. The examples include networks, named volumes, environment variables, and healthchecks so you can see that **profiles only govern service selection**, and do not replace DNS, readiness, secrets, or persistent data management.

## 1. What Problem Do Profiles Solve?

A Compose project can contain two kinds of services:

- **Default services**: do not declare `profiles`. They are selected when running commands like `docker compose up -d` without enabling any profile.
- **Optional services**: declare `profiles: ["debug"]` or `profiles: ["test"]`. Compose only selects them when an appropriate profile is activated or when **explicitly targeting the service** according to supported Compose rules.

Minimal example:

```yaml
services:
  web:
    image: nginx:stable-alpine

  toolbox:
    image: alpine:3.20
    profiles:
      - debug
    command: ["sh", "-c", "sleep 3600"]
```

When running normally:

```bash
docker compose up -d
```

Compose selects `web`; `toolbox` does not start automatically. When a debug tool is needed:

```bash
docker compose --profile debug up -d
```

Compose selects `web` **and** `toolbox`. You do not have to edit YAML just to turn on a temporary service.

### Visualizing the Selected Service Set

```mermaid
flowchart TB
    C["compose.yaml"]
    C --> W["web: no profiles"]
    C --> R["cache: no profiles"]
    C --> D["debug: profiles [debug]"]
    C --> T["smoke: profiles [test]"]
    A["No profile enabled"] --> W
    A --> R
    B["--profile debug or COMPOSE_PROFILES=debug"] --> W
    B --> R
    B --> D
    E["--profile test or COMPOSE_PROFILES=test"] --> W
    E --> R
    E --> T
```

**Profiles do not create a new project.** When sharing `name: profile-lab`, containers from core and optional services still belong to the same Compose project and can share networks and volumes as configured. To separate two independent environments, consider **project name** (`-p`), data paths, host ports, and networks—not just different profiles.

## 2. Declaring Profiles in the Right Location

`profiles` is a **service-level** attribute:

```yaml
services:
  web:
    image: nginx:stable-alpine

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]

  smoke:
    image: alpine:3.20
    profiles:
      - test
    command: ["sh", "-c", "sleep 3600"]
```

A single service can belong to **multiple profiles**:

```yaml
services:
  viewer:
    image: alpine:3.20
    profiles: ["debug", "test"]
    command: ["sh", "-c", "sleep 3600"]
```

In this case, activating **either profile** is enough to select `viewer`. A `profiles` list on a single service means **OR**, not a requirement to enable all profiles **simultaneously**.

| Service | `profiles` | No profile enabled | Enable `debug` | Enable `test` |
|---|---|---|---|---|
| `web` | Undeclared | Selected | Selected | Selected |
| `cache` | Undeclared | Selected | Selected | Selected |
| `debug` | `["debug"]` | Not selected | Selected | Not selected |
| `smoke` | `["test"]` | Not selected | Not selected | Selected |
| `viewer` | `["debug","test"]` | Not selected | Selected | Selected |

Profile names should use letters, digits, hyphens, underscores, or dots following Compose naming rules; for example `debug`, `test`, `dev-tools`. Use meaningful names consistently across developer machines, runbooks, and CI. Do not place `profiles` under `volumes:` or `networks:` expecting to toggle those resources like services.

**Omitting `profiles` does not mean a service cannot be stopped**; it simply means the service is always included in Compose's default model when selecting default services.

## 3. Activating with the `--profile` CLI Option

For Docker Compose V2, use the **`--profile` option at the Compose command level**, before subcommands like `up`, `config`, `ps`:

```bash
# No profile: select default services only.
docker compose up -d

# Activate debug along with default services.
docker compose --profile debug up -d

# Activate test along with default services.
docker compose --profile test up -d

# Enable two profiles simultaneously by repeating --profile.
docker compose --profile debug --profile test up -d
```

If the CLI supports the special syntax to enable all profiles, you can use:

```bash
docker compose --profile '*' up -d
```

Quotes around `*` keep the shell from expanding it into a list of filenames in the current directory. However, **only use enable-all in deliberate testing environments**: profiles may contain debug tools, one-off jobs, or services unsuitable for running concurrently.

### Viewing Declared Profiles

```bash
docker compose version
docker compose --help
docker compose config --profiles
```

`docker compose config --profiles` shows **the profile names declared** in the Compose configuration, not proof that containers for every profile are running. To confirm which services actually started, use `docker compose ps --all` and inspect logs.

Some commands support different flag sets depending on the CLI version; before automating, check `docker compose --help` and subcommand help on the target runner. In this example, we use Compose V2 and the common `docker compose --profile ...` syntax.

### When Using Multiple `-f` Files

If a project merges a base file and an override:

```bash
docker compose -f compose.yaml -f overlays/dev.yaml --profile debug up -d
```

These two things are **distinct**: `-f` determines which configuration files are merged, while `--profile debug` determines which profiled services are selected from the **effective configuration model**. Keep the same set of `-f` and `--profile` arguments when validating, starting, and collecting logs.

## 4. Activating with the `COMPOSE_PROFILES` Environment Variable

`COMPOSE_PROFILES` is an environment variable used by the Docker Compose CLI to select profiles. It can take the place of repeatedly typing `--profile` on every command within a session or pipeline.

### 4.1. Linux/macOS: Shell Environment Variables

In POSIX shells like Bash:

```bash
# Single profile.
export COMPOSE_PROFILES=debug
docker compose up -d

# Two profiles, separated by a comma.
export COMPOSE_PROFILES=debug,test
docker compose up -d

# Remove the profile setting from the shell when done.
unset COMPOSE_PROFILES
```

In the syntax above, `debug,test` represents **two profile names**, not one profile whose name contains a comma. You can pass it directly to **a single command** without persisting it for the whole session:

```bash
COMPOSE_PROFILES=debug docker compose up -d
```

If the CLI runs in another shell or another CI job, this variable may **not be inherited automatically**. Check the actual environment of the process running Compose instead of inferring from another terminal.

### 4.2. PowerShell on Windows

```powershell
$env:COMPOSE_PROFILES = "debug"
docker compose up -d

$env:COMPOSE_PROFILES = "debug,test"
docker compose up -d

Remove-Item Env:COMPOSE_PROFILES
```

PowerShell does not use `export COMPOSE_PROFILES=...` syntax like Bash. Conversely, do not copy `$env:COMPOSE_PROFILES = ...` into Bash and expect it to work.

### 4.3. Setting in `.env`

You can also place the CLI configuration variable in the `.env` file alongside the Compose project:

```dotenv
COMPOSE_PROFILES=debug
WEB_PORT=8091
```

Then:

```bash
docker compose up -d
```

When Compose loads the right `.env` file and no higher-precedence source overrides it, `debug` is activated without typing `--profile`. This is convenient for a **personal development environment**, yet can surprise teammates who assume `up -d` always starts only default services.

For team clarity and CI reproducibility, explicitly document which profiles are expected in scripts and docs. Avoid committing a `.env` file containing personal-machine profile choices unless the team intends to enable debug tools by default; for real applications, `.env` files containing credentials should also not be treated as a secure secret store.

### 4.4. Distinguishing `COMPOSE_PROFILES` from a Service's `env_file`

| Mechanism | Who reads it? | Effect |
|---|---|---|
| `docker compose --profile debug up -d` | Docker Compose CLI | Activates the `debug` profile for that invocation. |
| `COMPOSE_PROFILES=debug` in the CLI execution environment | Docker Compose CLI | Selects profiles for Compose commands using that environment. |
| `COMPOSE_PROFILES=debug` in a `.env` file loaded by the CLI | Docker Compose CLI | Can set profile selection for Compose invocations. |
| `env_file: ./app.env` under a service | Compose loads vars **for the service container** | **Not** the default way to set `COMPOSE_PROFILES` for the Compose CLI process. |
| `environment:` under a service | Docker provides env vars to the **container** | Does not enable profiles for that service or others from inside the container. |
| `--env-file ./ci.env` on the CLI | Docker Compose CLI | Explicitly specifies the CLI's input env file; check `COMPOSE_PROFILES` and other env sources per environment. |

Example that **does not activate a profile due to a mistaken assumption**:

```yaml
services:
  web:
    image: nginx:stable-alpine
    environment:
      COMPOSE_PROFILES: debug
```

Here, the variable is only passed **to the `web` container** when it runs—too late to affect Compose's service selection in the model. To enable a profile, declare the variable **in the CLI's execution environment**, use a `.env` file loaded by Compose, or pass `--profile`.

### 4.5. Variable Sources, Precedence, and Surprises

If you set `COMPOSE_PROFILES=debug` in the shell while `.env` has `COMPOSE_PROFILES=test`, the shell value may take precedence for that run. If `--profile` is also passed, how Compose combines flags/variables must be confirmed against **the actual configuration and command being run**, not guessed from a single source.

The least error-prone practice in CI is **one consistent convention** (for example, always passing profiles via CLI flags in scripts or always configuring variables explicitly per job), checking whether `COMPOSE_PROFILES` exists in the runner environment, and logging the project and started services.

## 5. Runnable Lab: web + Redis + debug + smoke test

We will use a single `compose.yaml` file to run both **default** and **optional** modes without duplicating configuration.

- **`web`**: Nginx with an HTTP healthcheck and a loopback-bound host port for observation.
- **`cache`**: Redis with a `PING` healthcheck and a named volume `cache_data` for data persistence.
- **`debug`**: Alpine with `profiles: ["debug"]`, running in the background so learners can use `nslookup`/`wget` to inspect the network.
- **`smoke`**: Alpine with `profiles: ["test"]`, performing a simple HTTP check and keeping the container running for convenient log inspection.
- **`app_net`**: Shared Docker network for all four services when selected.

### 5.1. Preparing `compose.yaml`

Create a dedicated directory `profile-lab` and the `compose.yaml` file:

```yaml
name: profile-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8091}:80"
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/ || exit 1"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "PING"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WEB_URL: http://web:80
      CACHE_HOST: cache
    depends_on:
      web:
        condition: service_healthy
      cache:
        condition: service_healthy
    networks:
      - app_net

  smoke:
    image: alpine:3.20
    profiles: ["test"]
    environment:
      TEST_URL: http://web:80
    depends_on:
      web:
        condition: service_healthy
    command:
      - /bin/sh
      - -c
      - |
        if wget -q -O /dev/null "$${TEST_URL}"; then
          echo "SMOKE_PASS: web responded"
        else
          echo "SMOKE_FAIL: web unreachable" >&2
          exit 1
        fi
        while true; do sleep 3600; done
    networks:
      - app_net

volumes:
  cache_data:

networks:
  app_net:
```

The configuration is designed so **`docker compose up -d` with no profile enabled** remains valid: `web` and `cache` operate independently and **do not depend** on `debug` or `smoke`.

Explanation of key sections:

| Configuration snippet | Meaning |
|---|---|
| No `profiles` on `web`, `cache` | Both services are core and selected by default. |
| `profiles: ["debug"]` on `debug` | Only selected via the `debug` profile or when targeted explicitly. |
| `profiles: ["test"]` on `smoke` | Only selected via the `test` profile or when targeted explicitly. |
| `depends_on: condition: service_healthy` | When an optional service is selected, Compose waits for core dependencies to become healthy at startup. |
| `TEST_URL: http://web:80` | The smoke test uses **service name + container port** on the network; it does not use host port 8091. |
| `"$${TEST_URL}"` in `command` | `$$` prevents Compose from interpolating early; `/bin/sh -c` inside the container reads `TEST_URL`. |
| `127.0.0.1:8091:80` | Host port for testing from the host machine; not required for container-to-container communication. |
| `cache_data:/data` | Named volume persisting Redis data, not split per profile within the same project. |

**Security note:** Redis in this lab sets no password and **is not published to the host**; use only in an isolated practice environment. Placing a debug tool on the same network gives it a network path to other services on that network. Therefore, do not assume the `debug` profile is a security boundary; do not mount the Docker socket or secrets into debug tools unnecessarily.

### 5.2. Checking Declared Profiles

Ensure the terminal **no longer has `COMPOSE_PROFILES` from another exercise**. In Bash run `unset COMPOSE_PROFILES`; in PowerShell run `Remove-Item Env:COMPOSE_PROFILES` if the variable exists. Do not create a `.env` file containing `COMPOSE_PROFILES` during the default test.

Run:

```bash
docker compose version
docker compose config --quiet
docker compose config --profiles
docker compose config --services
```

`config --profiles` normally lists the profile names `debug` and `test`. `config --services` lists service names according to how Compose displays the effective model; to conclude which services are **actually running**, inspect `ps --all` after starting.

### 5.3. Running the Default Configuration — No Profile

```bash
docker compose up -d
docker compose ps --all
```

The **core** services `web` and `cache` start. `debug` and `smoke` have no active profile, so they are not started **in a fresh stack creation**.

Test HTTP from **the machine running the Docker host**:

```bash
curl -I http://127.0.0.1:8091
```

You can check Redis using the tool inside the Redis container:

```bash
docker compose exec cache redis-cli PING
```

Once Redis is ready, the command returns `PONG`. If the Docker Engine is on a remote machine, `127.0.0.1` in the CLI terminal is not necessarily the host running the containers; check your Docker context and where ports are published.

### 5.4. Enabling the `debug` Profile from the CLI

```bash
docker compose --profile debug up -d
docker compose --profile debug ps --all
docker compose --profile debug exec debug nslookup web
docker compose --profile debug exec debug nslookup cache
docker compose --profile debug exec debug wget -qO- http://web:80
```

Expected results:

- `web` and `cache` remain selected; if already running under the same project, Compose can reuse existing containers.
- `debug` starts after both dependencies satisfy `service_healthy`.
- `smoke` does **not** start automatically, because the `test` profile is not enabled.
- `nslookup` from `debug` resolves `web`/`cache` via `app_net` DNS; `wget` fetches the Nginx page via `web:80`.

Run `docker compose --profile debug exec debug printenv WEB_URL` or `CACHE_HOST` to inspect provided variables. You do not need to publish a host port on Redis just so a debug container on the same network can reach it.

### 5.5. Enabling the `test` Profile via `COMPOSE_PROFILES`

To avoid interference from the earlier `debug` profile, you can tear down the lab with `docker compose --profile debug down` (scoped to this test project) and restart. `down` keeps the `cache_data` named volume by default.

In Bash:

```bash
export COMPOSE_PROFILES=test
docker compose up -d
docker compose ps --all
docker compose logs --tail=50 smoke
unset COMPOSE_PROFILES
```

In PowerShell, set `$env:COMPOSE_PROFILES = "test"` before running the Compose commands, and remove the variable when finished testing.

For a fresh project after `down`:

- `web`, `cache`, and `smoke` are selected.
- `debug` is not selected.
- `smoke` waits for Nginx to pass its healthcheck, performs an HTTP request, and logs `SMOKE_PASS: web responded` on success.
- `smoke` keeps sleeping so learners can read the logs. This **is not an optimal pattern for an immediately terminating CI job**; real test jobs should return an exit code reflecting the result and perform controlled cleanup.

You can read logs without re-enabling the profile via flag if `COMPOSE_PROFILES=test` is still present in the command's environment. If the variable was cleared, pass it explicitly:

```bash
docker compose --profile test logs --tail=50 smoke
docker compose --profile test ps --all
```

### 5.6. Enabling Two Profiles Simultaneously

```bash
docker compose --profile debug --profile test up -d
docker compose --profile debug --profile test ps --all
```

All four services—`web`, `cache`, `debug`, and `smoke`—can be selected. The equivalent approach when intentionally using a shell variable:

```bash
export COMPOSE_PROFILES=debug,test
docker compose up -d
docker compose ps --all
unset COMPOSE_PROFILES
```

If testing on a project already running from a previous step, **do not treat the absence of a profile in a new invocation as a command for Docker to automatically delete old profile containers immediately**. Check `docker compose ps --all`, manage service lifecycles explicitly, and run `down` with the appropriate profiles when cleaning up the lab.

## 6. Explicitly Targeting a Profiled Service

There is one surprising behavior: **when explicitly targeting a service that has declared a profile**, Compose lets you run that service even if its profile is not explicitly enabled.

For example, when the lab is clean and `COMPOSE_PROFILES` is unset:

```bash
docker compose up -d debug
```

Compose can activate what is needed for the **explicitly targeted** service and start dependencies via `depends_on`. You do not necessarily have to add `--profile debug` in this situation.

Similarly, an interactive or one-off task can be invoked:

```bash
docker compose run --rm debug nslookup web
```

The `run` command can start required dependencies according to command rules and creates a temporary container for the `debug` service. `--rm` cleans up the one-off container when the command exits; it **does not** remove running dependency services. If you need an interactive terminal, `docker compose run --rm debug sh` is another example.

### Targeting Does Not Enable the Whole Profile Group

Suppose you add a second service:

```yaml
services:
  metrics:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

When running `docker compose up -d debug`, Compose **does not automatically start `metrics`** just because it shares the `debug` profile; it focuses on the explicitly named service and its dependencies.

If your goal is to **run every service in the `debug` group**, use:

```bash
docker compose --profile debug up -d
```

This is the difference between **explicitly targeting a single service** and **activating a profile to select the entire group**.

## 7. Profiles and `depends_on`: Avoiding Reverse Dependencies on Optional Services

**Important principle:** Core services should function **without profiles**. If a core service `api` requires a `debug` service that only exists when the debug profile is enabled, a default run can produce an **invalid dependency model**.

### Good Design: Optional Service Depends on Core

```yaml
services:
  web:
    image: nginx:stable-alpine

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    depends_on:
      - web
    command: ["sh", "-c", "sleep 3600"]
```

With no profile enabled, only `web` runs. When `debug` is enabled, `debug` is selected and `web` is an available dependency.

### Error-Prone Design: Core Depends on a Service Excluded by a Profile

```yaml
services:
  web:
    image: nginx:stable-alpine
    depends_on:
      - debug

  debug:
    image: alpine:3.20
    profiles: ["debug"]
    command: ["sh", "-c", "sleep 3600"]
```

When the `debug` profile is not enabled, `web` is selected while `debug` is absent from the active model. Compose may report an error about an unavailable/invalid dependency instead of automatically starting `debug` as if it were no longer optional. **Do not design a mandatory dependency and put it behind an optional profile without handling the activation condition.**

If a service is truly a required dependency, remove its profile or place the related services into an intentionally designed mode. On Compose CLIs that support long-form syntax with `required: false`, you can describe an **optional** dependency; however, only use that when the application can safely operate if the dependency is absent and you have verified the CLI version.

### When Services Have Different Profiles

If `debug` belongs to the `debug` profile yet depends on `reporter` belonging only to `report`, enabling `debug` alone may not form a valid model. You need to review the **active profile set**, `depends_on` relationships, and explicit service targeting rules. Do not treat `profiles` as a tool that automatically enables arbitrary dependency trees regardless of profile scope.

Reasoning table:

| Scenario | What to verify |
|---|---|
| Core → core | Normally valid when both are selected by default. |
| Optional debug → core | Usually appropriate; debug runs only when needed, core is always present. |
| Core → optional debug | Risk of model error if debug is excluded while core still needs it. |
| Optional A → optional B in another profile | Requires compatible conditions/profiles; do not expect all profiles to be inferred automatically. |
| Directly targeting an optional service | That specific service and its required dependencies are evaluated per Compose's model/capabilities; does not automatically start all siblings in the same profile. |

**`depends_on` and `profiles` answer two different questions:** whether a service **participates** at all, and if so, which service must start **first**. Neither guarantees successful network connectivity or business readiness after startup.

## 8. Profiles Do Not Replace Networks, Healthchecks, Volumes, or Secrets

### Networks and DNS

When `debug` is enabled, it uses the `app_net` network just like `web` and `cache` in the lab. It can resolve `web` and `cache` by service name. **Profiles do not create separate networks**; if you want to restrict a tool to see only certain services, separate `networks` explicitly.

If a debug container is placed on a network with an internal database, it already has a network path to the database. Therefore apply **least privilege**, limit tools, and do not place credentials inside the debug container unless needed.

### Host Ports

In the lab, `web` publishes `127.0.0.1:8091:80`. Whether `debug` or `test` is enabled, the host port remains published by `web` because it is a core service. If an optional service also publishes the same host port, it can cause conflicts—especially when enabling **multiple profiles simultaneously** or running two projects side by side on one Engine.

Do not publish Redis's port just because a debug service needs to connect: two containers on the same network use `cache:6379` or an appropriate Redis client.

### Healthchecks and Readiness

`profiles` only filters services; it **does not** turn `running` into `healthy`. In the lab, `debug` uses `depends_on: service_healthy` to wait for `web` and `cache` to pass their healthchecks at startup. If a dependency loses connectivity later, tools and applications still need their own checks, timeouts, and retries.

`smoke` runs an HTTP check in `command`, yet **has no healthcheck of its own**. Seeing `smoke` running does not guarantee the test passed; you must read the `SMOKE_PASS` log or write a job with an exit code for CI to verify. If using `docker compose up --wait` on a CLI that supports it, remember that a service **without a healthcheck** is typically evaluated by its running state rather than business-level checks.

### Volumes and Data

`cache_data` is a **project** named volume, not a per-profile volume. Enabling `debug` and then `test` in the same project does not create two independent Redis databases. If you need a test environment completely isolated from dev, use a different project name and design volumes/data accordingly.

Example writing data:

```bash
docker compose exec cache redis-cli SET lesson:profiles retained
docker compose exec cache redis-cli GET lesson:profiles
```

When running `docker compose down` (without `--volumes`) and restarting in the same project, Redis AOF on the named volume typically preserves data. **Do not use `down --volumes` just to turn off the debug profile**, as it can delete the project's cache/database data.

### Secrets and Environment Variables

`COMPOSE_PROFILES` is a **Compose CLI** configuration, not a secret. It does not replace `environment` or `env_file` inside a service. For an optional tool to connect to an authenticated API, you still need a mechanism to supply credentials/secrets with minimal scope.

**Do not print secrets publicly with `printenv` or `docker compose config`**. Enabling a profile with a diagnostic tool should also not mount the Docker socket or an entire directory of sensitive config files into the tool by default.

## 9. Managing Lifecycle When Toggling Profiles Repeatedly

A realistic scenario:

1. `docker compose up -d` starts core.
2. `docker compose --profile debug up -d` adds debug.
3. Next time, only `docker compose up -d` is run without enabling debug.

**Do not treat step 3 as a command to "turn off all containers belonging to debug."** Compose has rules for service selection, identifying containers in a project, and detecting orphans depending on the model/command; the key is to **inspect existing containers before concluding a profile has been cleaned up**.

Clear management commands:

```bash
# Check project status.
docker compose --profile debug ps --all

# Stop only the debug service, keeping core services running.
docker compose --profile debug stop debug

# If you only need to remove a stopped debug container:
docker compose --profile debug rm -f debug

# Tear down the entire lab stack using the profiles that were run.
docker compose --profile debug --profile test down
```

`docker compose down` stops/removes containers and networks within the scope of the project/command—it does not mean "stop only the debug service." If core still needs to run, **do not use `down`**; deliberately use `stop debug` or `rm debug`.

Be cautious with `--remove-orphans`: it can remove containers detected as orphans within the project scope, including services from other profiles or configurations intentionally in use. Do not use it as a default cleanup action without checking the project and active services first.

### Do Not Forget Scope When Switching Docker Context or Project Name

`docker compose -p lab-a --profile debug up -d` and `docker compose -p lab-b --profile debug up -d` are two separate projects, even with the same Compose file. Forgetting `-p` during `down` can clean up **the wrong project** or fail to clean up the intended project. Check `docker context show`, `docker compose ps --all`, and pass consistent flags before destructive operations.

## 10. Combining Profiles with CI and Multiple Compose Files

Profiles are very useful when a pipeline only needs to add a **testing service** that normal development environments do not need. For example:

```bash
docker compose -p ci-example --profile test config --quiet
docker compose -p ci-example --profile test up -d
docker compose -p ci-example --profile test ps --all
docker compose -p ci-example --profile test logs --tail=50 smoke
```

Then run the pipeline's **actual assertions**. In this lab, the `SMOKE_PASS` log illustrates checking; a better CI setup uses a finite job that **exits 0 on pass and non-zero on fail**, with the pipeline capturing that exit code. Do not equate `up -d` succeeding with the test passing.

Cleanup in a pipeline must run **even if the test step fails** (for example via `finally` or `after_script`):

```bash
docker compose -p ci-example --profile test down
```

A command at the end of a Bash script **is not guaranteed** to run if the shell/CI aborts immediately on error. Configure the CI tool's actual teardown hook.

### Profiles Do Not Isolate CI Jobs into Independent Environments

If two jobs run on the same Docker Engine and differ only by `COMPOSE_PROFILES` without differing by project name, they can share networks/containers/volumes; that is unsuitable for independent testing.

A better design typically includes:

- **Per-job project name** via `-p`, passed consistently to `up`, `logs`, and `down`.
- **Clear profiles by purpose**: `test` for smoke/integration, `debug` for diagnosis when needed.
- **Non-overlapping host ports** across jobs, or avoiding port publishing when tests can run inside a container on the same network.
- **Properly scoped secrets/volumes** per job, never using production credentials.
- **Appropriate timeouts, healthchecks, and retries** to reduce startup races.
- **Diagnostic log collection on test failure**, without leaking tokens/passwords.

### Example Merging Overrides and Selecting the test Profile

```bash
docker compose -f compose.yaml -f overlays/ci.yaml \
  -p ci-example --profile test up -d
```

This is a **syntax pattern** assuming a real project has `overlays/ci.yaml`; that file is not part of the runnable lab in section 5. `-f` merges the model, `--profile` selects services, and `-p` sets the project name. Relative paths in merged configs should be verified under multi-`-f` rules, which typically use the first file's directory as the base.

## 11. Diagnosing Profiles That Fail to Run or Run the Wrong Services

| Symptom | Possibilities to check | How to verify |
|---|---|---|
| `debug` does not run when calling `up -d` | The `debug` profile is not enabled. | Check `profiles: ["debug"]`; use `--profile debug` or `COMPOSE_PROFILES=debug`. |
| `debug` runs without typing `--profile` | `COMPOSE_PROFILES` left in shell/`.env`; service may be targeted directly or left over from a previous run. | Check CLI environment, `.env` file, command history, and `ps --all`. |
| Only one debug service runs; others in the same profile do not | You may have targeted `up debug` or `run debug` explicitly. | Use `docker compose --profile debug up -d` to select the whole group. |
| `up` reports invalid/missing dependency | A core service depends on an optional service excluded by profile. | Inspect `depends_on`, profiles on both sides, and the effective model. |
| `COMPOSE_PROFILES=debug,test` has no effect | Variable set in container `environment` or in another shell, not the Compose CLI process. | Check where the variable is exported, `.env` path, or `--env-file`. |
| Profile enabled, yet `debug` cannot connect to Redis | Wrong network, wrong service name, Redis not healthy yet, or missing permissions. | `nslookup cache`, `ps`, `logs cache`, healthchecks, and credentials. |
| `smoke` is running, yet test logs fail | Testing is a runtime step; `up -d` does not verify assertions. | Check `logs smoke`, actual exit code/healthcheck; fix test or dependency. |
| Enabling two profiles triggers `bind: address already in use` | Two services or projects publish the same host port. | Inspect `ports` and selected services; use distinct ports or internal networking. |
| Profile "turned off", yet old container still appears | Changing profile variables does not clean up runtime state. | Use `ps --all`, stop/remove specific services, or clean up the project explicitly. |
| `docker compose config --profiles` lists names, yet `up` does not start their services | `config --profiles` displays declared profiles, not an activation command. | Check `--profile`/`COMPOSE_PROFILES` of the `up` command itself. |

Quick investigation sequence:

```bash
docker compose version
docker compose config --quiet
docker compose config --profiles
docker compose ps --all

docker compose --profile debug up -d
docker compose --profile debug ps --all
docker compose --profile debug logs --tail=100 debug
docker compose --profile debug exec debug nslookup web
docker compose --profile debug exec debug wget -qO- http://web:80
```

If `debug` has not been created/started because `web` or `cache` is not yet healthy, `docker compose exec debug ...` cannot run yet. Inspect the dependency's logs/healthchecks first instead of rushing to change DNS service names or hard-code IPs.

If your environment does not support the profile option or behavior being used, check `docker compose version`, `docker compose --help`, and the documentation/tests for the specific CLI version deployed. Do not conflate the legacy `docker-compose` tool with Compose V2 in automation.

## 12. Practice Exercises and Self-Check Questions

**Exercise 1 — Predicting default services.** In the lab containing `web`, `cache`, `debug`, and `smoke`, which services does `docker compose up -d` select on a clean project with `COMPOSE_PROFILES` unset? Why do the other two services not start?

**Exercise 2 — CLI vs. environment variable.** Compare `docker compose --profile debug up -d` with setting `COMPOSE_PROFILES=debug` and then calling `docker compose up -d`. How do they differ in the scope of the profile selection?

**Exercise 3 — Multiple profiles.** To enable both `debug` and `test`, write one command using two `--profile` flags and one approach using `COMPOSE_PROFILES`. Does `profiles: ["debug","test"]` on **a single service** require both to be active?

**Exercise 4 — Two kinds of `.env`.** Why does `COMPOSE_PROFILES=debug` in a `.env` file loaded by the Compose CLI enable the profile, whereas `COMPOSE_PROFILES` inside `web`'s `environment:` does not change which services are selected?

**Exercise 5 — Debug inspection.** Enable `debug`, then run `nslookup web`, `nslookup cache`, and `wget http://web:80` from the debug container. What do those commands prove about networking, DNS, and readiness? Does Redis need a host port published?

**Exercise 6 — Explicitly targeting a service.** After unsetting `COMPOSE_PROFILES`, run `docker compose up -d debug`. Why can `debug` still start? If you add a `metrics` service in the same `debug` profile, does `metrics` start automatically from that targeted command?

**Exercise 7 — Reverse dependency.** If `web` has no profile yet sets `depends_on: [debug]`, while `debug` belongs only to the `debug` profile, what can happen during a default run? What dependency design is safer?

**Exercise 8 — Smoke test and exit code.** Why does `smoke` remaining running after printing `SMOKE_PASS` not guarantee CI receives verified test results? How would you design a finite job and capture its exit code?

**Exercise 9 — Volumes and profiles.** Write data into Redis while the `debug` profile is enabled, then switch to `test` in the same project. Does `cache_data` automatically clone into two separate copies? If you want tests isolated from dev, what factor should you change?

**Exercise 10 — Debug security.** A debug container is attached to the database network and mounts the Docker socket along with a password file. What are the risks? Why does the `debug` profile not create a security boundary by default?

**Exercise 11 — Scoped service cleanup.** After enabling `debug`, you only want to stop `debug` while keeping `web`/`cache` running. Why should you not call `docker compose down`? Which command is more suitable, and what should you check before running `rm`?

**Exercise 12 — Parallel CI.** Two CI jobs run on the same Engine, one enabling `test` and the other enabling `debug`, yet both share `name: profile-lab` and host port 8091. Identify the risks and explain how to use `-p`, separate networks/volumes/ports, and consistent cleanup.

**Exercise 13 — Combining multiple files.** A project has `compose.yaml` and `overlays/ci.yaml`. Explain the roles of `-f`, `--profile test`, and `-p ci-run` in the same command, as well as how to avoid relative-path errors and cleaning up the wrong project.

### Cleaning Up the Lab After Practice

If multiple profiles were enabled, from **the directory containing `compose.yaml`**, run:

```bash
docker compose --profile debug --profile test down
```

By default, `down` stops/removes containers and networks within the Compose project scope while **preserving the `cache_data` named volume**. When you only want to turn off `debug` while keeping core running, choose `stop debug` or deliberately remove only the debug container—**do not run `down` for the entire stack**.

Do not add `--volumes` unless you truly want to delete the Redis test data. If you ran with a different `-p`, pass that same `-p` during cleanup.

## 13. Key Takeaways

- **`profiles` are service selection labels**: services without profiles run by default; services with profiles are only selected when an active profile matches or when explicitly targeted per Compose rules.
- **Use `docker compose --profile debug up -d` or `COMPOSE_PROFILES=debug`** to enable a profile. For multiple profiles, repeat `--profile` or comma-separate names in `COMPOSE_PROFILES`.
- **`COMPOSE_PROFILES` is a CLI setting**, not a variable set inside a container via a service's `environment` or `env_file`.
- **Activating a profile differs from targeting a service directly**: `up -d debug` does not automatically select every other service that also carries the `debug` profile.
- **Profiles do not replace `depends_on`, networks, healthchecks, secrets, or volumes**. Core services should not requiredly depend on optional services excluded when profiles are off.
- **Clean up by actual project and profile**; toggling variables does not guarantee removing old containers. Check `ps`, use `stop` when stopping only a tool, `down` when tearing down the stack, and protect named volumes.
