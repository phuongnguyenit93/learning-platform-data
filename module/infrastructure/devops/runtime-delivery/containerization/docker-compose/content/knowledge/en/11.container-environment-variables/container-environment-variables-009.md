# Recognizing Variable Changes That Require Recreating Containers Instead of Restarting

Suppose you change `LOG_LEVEL=info` to `LOG_LEVEL=debug` in your project's environment file, and then run `docker compose restart api`. The container restarts, yet the application still reads `info`. This is normal behavior: **environment variables are fixed in the container configuration at the time the container is created**. The `restart` command stops and starts **the exact same existing container**, so it does not reload new values from Compose YAML, `.env`, or `env_file`.

This lesson belongs to the **Container Environment Variables** chapter of the **DEVOPS_DOCKER_COMPOSE** module. Its goal is to identify when a change only needs a process restart, when it requires **recreating the container** with Docker Compose, and when it requires **rebuilding the image** before recreating. We will spin up a small service to verify this firsthand using effective configuration, container IDs, and internal environment values, then apply it to development or integration-testing stacks with multiple services, networks, volumes, secrets, and healthchecks.

## 1. Environment Variables Are Bound at Container Creation Time

Compose reads configuration and combines value sources to ask Docker Engine to create a container. At **create** time, Docker Engine stores the environment variable set in the container's configuration. Upon startup, the main process receives an environment constructed from that set.

```text
compose.yaml + .env + env_file + shell vars
                  │
                  ▼
        docker compose config
        (desired configuration)
                  │
                  ▼
       docker compose up -d
                  │ creates container
                  ▼
          Container ID = A
          Config.Env = version 1
                  │
        ┌─────────┴───────────┐
        │                     │
  docker compose          docker compose
  restart                 up -d (config changed)
        │                     │
        ▼                     ▼
  Still container A      Removes/recreates per
  Env still version 1    configuration changes
                              │
                              ▼
                       Container ID = B
                       Config.Env = version 2
```

In reality, an application may read a config file, database, or API on every startup; in that case, a restart can change **data re-read by the app**. That does not mean Docker modified the container's `Config.Env`. To change the **environment declared in Compose**, you must create a new container with the new configuration.

Three concepts to distinguish:

- **Restart:** stops and starts the existing container; its container ID and environment configuration are preserved.
- **Recreate:** replaces the old container with a new container based on the effective configuration; the container ID changes and new environment variables take effect.
- **Rebuild:** executes the Dockerfile to build a new image version. This is distinct from updating runtime environment variables; when an image changes, containers running the old image still need to be replaced or recreated to run the new image.

Docker Compose manages a **service** as a definition template; Docker Engine runs **containers** instantiated from that template at a point in time. Editing service definitions on disk does not automatically alter the configuration of previously created containers.

## 2. Which Commands Apply New Environment Configuration?

| Command or Action | Creates a New Container? | Applies `environment`/`env_file` Changes? | When to Use |
| --- | --- | --- | --- |
| `docker compose restart api` | **No** | **No** | Need to restart the process with its exact existing container config. |
| `docker restart <container>` | **No** | **No** | Restart a specific container outside the Compose command layer. |
| `docker compose stop api` then `start api` | **No** | **No** | Pause and resume the existing container. |
| `docker compose up -d api` | **Yes, if Compose detects config or image changed** | **Yes, when container is recreated** | Sync service state with current Compose file/variables. |
| `docker compose up -d --force-recreate api` | **Yes, even if config is unchanged** | **Yes** | Need to guarantee container recreation from effective config. |
| `docker compose up -d --no-recreate api` | **Does not recreate existing containers** | **No** for existing containers | Intentionally preserve existing containers; unsuitable for reloading variables. |
| `docker compose down` then `up -d` | **Yes** for project containers torn down | **Yes** | Recreate the entire project stack; weigh downtime impact. |
| `docker compose run --rm -e KEY=value api ...` | **Creates a one-off container** | Only the new container from `run` | Run temporary tasks/tests; does not update running service containers. |
| `docker compose build api` | **No**, does not automatically replace running containers | **No**, does not automatically alter runtime environment | Build image from Dockerfile; must still recreate containers to run the new image. |

In modern Compose V2, `up` compares desired config/images against created container state and typically recreates services when differences are detected. To avoid relying on Compose's change detection, `--force-recreate` is the explicit option. Depending on stack size, recreating containers can interrupt active connections; weigh healthchecks, dependencies, volumes, and deployment timing.

**Common misconception:** `docker compose restart` **does not** "re-read the Compose file and update env." It only restarts the container. `docker compose up -d` is what reconciles configuration and recreates when needed.

## 3. Identifying Where New Variables Come From

Before recreating, verify that the new value actually resides in the **effective configuration**:

| Source | Role | When Does a Change Affect Runtime? |
| --- | --- | --- |
| `.env` or `docker compose --env-file ./lab.env` | Supplies values to **interpolate** expressions like `${LOG_LEVEL}` in Compose YAML | When that expression is used to compute `environment` or a container-affecting field; editing an unreferenced variable may change nothing. |
| `services.api.env_file: ./runtime.env` | Injects variables from the file into the service's environment | When Compose creates/recreates the container after env file contents change. |
| `services.api.environment` | Declares runtime variables directly, optionally interpolated from Compose sources | At container creation/recreation; for matching variable names, typically takes precedence over service `env_file`. |
| `ENV` in Dockerfile | Sets defaults baked into the image | When rebuilding the image with new `ENV` values and creating a new container from it; can be overridden by `environment`/`env_file`. |
| `ARG`/`build.args` | **Image build** parameters | Do not automatically become runtime variables. Rebuild to change artifacts; configure runtime separately to change runtime env. |
| `docker compose run -e` | Overrides variables for **one `run` command's container** | Affects only the new container created by that command; does not modify running service containers. |

Pay attention to two easily confused layers:

1. `.env` in the project directory, or the **CLI's** `--env-file` source, does not automatically push all variables into containers. Variables enter runtime only if consumed by `environment`/`env_file` or a matching runtime mechanism.
2. `env_file:` inside **service** configuration loads container environment variables. Compose can read this file to build the effective model, yet editing the file on the host does not update `Config.Env` inside an existing container.

A variable's final value can depend on precedence order: image environment from Dockerfile `ENV` acts as default; Compose `env_file` and `environment` override matching names; `run -e` can override for temporary containers created by `run`. Never inspect only one file and deduce actual runtime values.

## 4. Lab: `restart` Keeps Old Env, `recreate` Picks Up New Env

This lab uses Alpine to run a `probe` service and print three environment variables. It needs no Dockerfile, public network ports, private registry, or real secrets. You need Docker Engine/Docker Desktop running and Docker Compose V2; base image `alpine:3.20` may be pulled if not cached locally.

Create a dedicated lab directory containing:

```text
env-recreate-lab/
├── compose.yaml
├── .env
└── runtime.env
```

### Step 1 — Declare the Service and Two Variable Sources

`compose.yaml`:

```yaml
services:
  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while :; do sleep 60; done"]
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-blue}"
      LOG_LEVEL: "${LOG_LEVEL:-warn}"
    healthcheck:
      test: ["CMD-SHELL", "test -n \"$$APP_MODE\""]
      interval: 10s
      timeout: 3s
      retries: 3
```

Initial `.env`:

```dotenv
APP_MODE=blue
LOG_LEVEL=warn
```

Initial `runtime.env`:

```dotenv
REPORT_FORMAT=plain
LOG_LEVEL=from-file
```

The service sets `APP_MODE` and `LOG_LEVEL` via `environment`, while `REPORT_FORMAT` lives only in `env_file`. Because `LOG_LEVEL` appears in both places, `environment`'s `warn` overrides `from-file`.

`healthcheck.test` uses `$$APP_MODE` to keep `$APP_MODE` for the shell **inside the container**, whereas `${APP_MODE:-blue}` is interpolated by Compose from the CLI environment. Both expressions relate to variables, yet are resolved at **two different times**.

### Step 2 — Read Effective Configuration Before Running

From the directory containing all three files:

```bash
docker compose version
docker context show
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config --quiet
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config
```

With modern Compose CLI, `config` output shows effective environment values corresponding to `APP_MODE=blue`, `LOG_LEVEL=warn`, and `REPORT_FORMAT=plain`, while also allowing you to inspect the healthcheck. `config --quiet` only confirms the configuration parses/validates; it does not tell you whether values match **your intent**.

**Only public values are used in the lab.** In real projects, `config` output can include passwords/tokens from `environment` or `env_file`, so never post full output to CI logs, issues, or unauthorized chats.

### Step 3 — Create the First Container Version

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml up -d
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps -q probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml exec -T probe printenv APP_MODE LOG_LEVEL REPORT_FORMAT
```

The last three lines from `printenv` must be:

```text
blue
warn
plain
```

Record the **container ID** from `ps -q probe` for comparison. `exec -T ... printenv` starts a temporary process inside the running container and prints the variables received by that new process per container config. It does not by default read variables that the application process mutated inside its own memory after startup.

### Step 4 — Modify Both `.env` and `runtime.env` on the Host

Edit `.env` to:

```dotenv
APP_MODE=green
LOG_LEVEL=debug
```

Edit `runtime.env` to:

```dotenv
REPORT_FORMAT=json
LOG_LEVEL=from-file
```

Keep `compose.yaml` unchanged. Then run:

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config --quiet
docker compose --env-file .env -p env-recreate-lab -f compose.yaml config
```

**Desired configuration is now `APP_MODE=green`, `LOG_LEVEL=debug`, `REPORT_FORMAT=json`.** However, the running container was created **before the files changed**. Therefore, the new `config` output and the old container's variables can differ without indicating a Compose bug.

### Step 5 — Try `restart`: Container ID and Env Remain Unchanged

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml restart probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps -q probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml exec -T probe printenv APP_MODE LOG_LEVEL REPORT_FORMAT
```

Expected:

```text
blue
warn
plain
```

The container ID still equals the ID recorded in Step 3 (assuming no independent action recreated the container). Restart reruns the main process inside the **old container**, without altering the environment variables saved in the container.

### Step 6 — Use `up` to Apply New Configuration

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml up -d --no-deps probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml ps -q probe
docker compose --env-file .env -p env-recreate-lab -f compose.yaml exec -T probe printenv APP_MODE LOG_LEVEL REPORT_FORMAT
```

Expected:

```text
green
debug
json
```

With standard Compose V2, `up` detects that the service configuration changed and **recreates** the container. Now the container ID differs from Step 3's ID; the new environment variable set was loaded when creating the new container. `--no-deps` in the lab merely scopes the operation to `probe`; this service has no dependencies. In real stacks, do not bypass dependencies without confirming they are still ready.

If `up` reports the service is unchanged yet you still want to force recreation to verify, run:

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml up -d --force-recreate --no-deps probe
```

`--force-recreate` always recreates the targeted container, even when configuration did not change. It is useful for diagnostics or changes that must guarantee a fresh container, though it can disrupt active requests; use thoughtfully in shared environments.

### Step 7 — Clean Up the Lab

```bash
docker compose --env-file .env -p env-recreate-lab -f compose.yaml down
```

`down` stops and removes project containers/networks. This lab declares no named volumes. In real projects with a database in a named volume, plain `down` **preserves volumes**, whereas `down --volumes` can delete data; never add volume-deletion flags just to reload environment values.

## 5. Distinguishing Desired Configuration from Actual Container State

There are two distinct sources of evidence:

1. **Effective configuration**: `docker compose config` shows which values Compose will read when instantiating services using the **current** files and variables.
2. **Configuration recorded in the container**: `docker inspect` shows the variables saved when the container **was created previously**; `docker compose exec ... printenv` shows the environment of a new `exec` process inside the running container.

In a real project, you can run:

```bash
docker compose -p <project> -f compose.yaml config --quiet
docker compose -p <project> -f compose.yaml config
docker compose -p <project> -f compose.yaml ps -q <service>

# Replace CONTAINER_ID with the actual ID obtained from ps -q
docker inspect CONTAINER_ID --format '{{json .Config.Env}}'
```

`<project>`, `<service>`, and `CONTAINER_ID` above are placeholders for real details, not copy-paste commands. When reading `docker inspect`, remember `Config.Env` may hold secrets, connection URLs, and internal details; inspect only on authorized terminals and avoid copying into public logs.

In real systems, an application may modify local process variables while running or read new config files; `docker compose exec printenv` does not necessarily show internal mutations inside PID 1. To verify **the app picked up new configuration**, observe logs, healthchecks, or corresponding application behavior in addition to container env.

### Signs That Recreation Is Needed

| Observation | Interpretation | Action |
| --- | --- | --- |
| `config` has `APP_MODE=green` yet `exec printenv` still shows `blue` | Desired config changed, but old container has not been replaced | `docker compose up -d <service>`; to guarantee fresh creation, use `--force-recreate`. |
| `config` still shows `blue` after editing `.env` | Shell variables, `--env-file`, paths/file sets, or defaults may be taking precedence | Fix the value source/expression first; recreating now would just reload `blue`. |
| Container ID did not change after `restart` | Normal `restart` behavior | To apply a new environment, use `up` to recreate. |
| Container ID changed yet variables stayed old | Service recreated, but effective config lacked new values, or you are looking at the wrong project/context | Compare `docker context show`, `-p`, `-f`, variable sources, and `config`. |
| `config` and `inspect` match yet app still behaves as before | App caches state internally, needs config reload, or is talking to the wrong service | Check entrypoint, logs, healthchecks, and application code. |

## 6. Changes That May Only Need Restart vs. Changes Requiring Rebuild

Not every configuration-related change lives in environment variables.

| Change | Is Restarting the Current Container Enough? | Appropriate Action |
| --- | --- | --- |
| Changed `environment.LOG_LEVEL` in Compose | **No** | Recreate service with `up`. |
| Changed effective values in service `env_file` | **No** | Recreate service with `up` or `--force-recreate`. |
| Changed `.env`, yet variable only feeds `build.args` | **No** | Rebuild image if the Dockerfile uses the arg, then recreate container from new image. |
| Changed `ENV` in Dockerfile | **No** | Rebuild image, then recreate container from new image, unless runtime config overrides it. |
| Changed a bind-mounted config file read by the app **at startup** | **Possibly** | Restart suffices if the app re-reads that file and neither mounts nor `Config.Env` changed. |
| Changed contents of a mounted file that the app **hot reloads** | **May not even need restart** | Depends on the app's hot-reload mechanism; verify actual behavior. |
| Changed `volumes`, `ports`, `networks`, or `user` in Compose | **No** | Recreate so Docker applies updated mounts/networks/permissions. |
| Changed image reference and want to run the new version | **No** | Pull/build the right image and recreate container; watch for data migrations. |

If an application reads a config file from a bind mount upon receiving a reload signal or watches file changes automatically, you can update **file contents** without recreating the container. However, **mount names, mount points, and environment variables pointing to file locations** remain container configuration and usually require recreation when altered.

For example, in a container with `ENV APP_MODE=production` baked into the image: if you edit the Dockerfile to `ENV APP_MODE=staging` without rebuilding, `docker compose up` cannot magically produce the new image content. Conversely, if Compose sets `environment.APP_MODE=local`, the runtime `local` value still wins even after building an image with a new default.

## 7. Watch Out for `run -e`, `exec`, and Shell Exports

Certain commands feel like they "changed a variable" without actually altering the service:

```bash
# Creates only a temporary container; does not edit the running service container
docker compose -p <project> -f compose.yaml run --rm -e APP_MODE=temporary <service> printenv APP_MODE

# Sets variable only inside the shell process spawned by exec
docker compose -p <project> -f compose.yaml exec -T <service> sh -c 'APP_MODE=temporary; export APP_MODE; printenv APP_MODE'
```

In both examples, `temporary` is scoped solely to the one-off container or the `exec`-spawned shell. It **does not** update `Config.Env`, does not edit Compose YAML, and does not give PID 1 of the running container a new environment. In real labs, substitute real names for `<project>`/`<service>`. To change a service's runtime env, update source configuration and recreate.

For services with multiple replicas, `docker compose exec` usually targets one selected container/replica; check `ps` and pick replicas as needed. Configuration changes must be applied to **all** relevant replicas, not just one `exec` into a single container.

## 8. Impact When Recreating Multi-Service Stacks

Recreation is normal Compose operation, yet it carries real operational effects:

- **Connections and requests:** the old container may be stopped, dropping active connections. For APIs/workers, plan updates and retries; local Compose does not automatically provide full zero-downtime orchestration.
- **Networking:** service names still let the new container join Compose networks per configuration, though container IP addresses may change. Other apps should connect by service name and implement reconnection logic.
- **Volumes and data:** named volumes/bind mounts normally persist independently of containers and reattach on recreate under the same config. Data written solely to the old container's writable layer is lost when that container is removed; use volumes or backups for important data.
- **Healthchecks and dependencies:** recreating a database can briefly disconnect APIs. `depends_on` does not replace application retry logic; use appropriate healthchecks and readiness conditions. When changing one service's config, review dependent services.
- **Secrets:** environment variables can be exposed via `inspect`, `exec`, and `config` output. Sensitive data should be managed with an appropriate secret store/Compose secrets mechanism; updating file-mounted secrets may behave differently from env vars, though the app still needs to reload new values.
- **Images:** changing runtime variables does not require rebuilding images; changing build args/Dockerfiles may require a fresh build. Never delete old images or volumes before confirming rollback capability and data safety.

In a stack with `api`, `worker`, and `db`, identify which variables belong to which service. Changing `LOG_LEVEL` on `api` is no reason to recreate `db` and disrupt the database. `up -d --no-deps api` can scope the change when dependencies are already running and healthy. Do not apply `--no-deps` blindly if a service needs new dependency initialization.

## 9. Fault Isolation and CI Update Workflows

| Symptom | Common Cause | Check or Resolution |
| --- | --- | --- |
| Edited `.env` and ran `restart`, yet env didn't change | Container restarted, not recreated | Check `config`, run `up -d` for the service needing changes. |
| Already ran `up -d`, yet env still holds previous value | Higher-precedence shell var, wrong `--env-file`, `-f` file, or context | Print names/files in use, inspect `docker compose config` in a safe environment. |
| Edited `runtime.env`, yet `config` didn't change | Service does not use that `env_file`, wrong path, or `environment` overrides the same key | Inspect effective config and precedence, verify exact variable name. |
| Rebuilt image, yet container still runs old image | Container not recreated, or viewing wrong project | Check `docker compose ps`, IDs/images, and run `up -d --build` when appropriate. |
| Files written at runtime disappeared after recreate | Data lived only in container writable layer, not mounted | Move persistent data to a volume/bind mount and prepare backups before changes. |
| Env is right, yet healthcheck fails | New value causes app error or healthcheck checks wrong condition | Check `ps`, `logs`, verify dependency reachability. |
| Another container unexpectedly restarted | Ran `down/up` on whole project or changed broad dependencies | Scope to target service, review deployment plan and exact Compose command. |
| Works in CI, fails locally | Differences in shell vars, Compose CLI, images, Docker context, or env sources | Record CLI version, interpolation sources, project/context, compare effective config. |

A safe runtime variable-update workflow for dev/testing environments:

1. Confirm the **Docker context, project name, and Compose file set** you intend to change.
2. Edit `environment` or `env_file` on the right service; verify `.env`/`--env-file` supplies interpolation values only where referenced.
3. Run `docker compose ... config --quiet`, then review **non-sensitive** values in the effective config.
4. Note container IDs and status before changes; identify which services must be recreated and which dependencies should stay up.
5. Run `docker compose ... up -d <service>`; consider `--force-recreate` when fresh creation must be guaranteed; add `--build` only if the image actually needs rebuilding.
6. Verify container IDs, non-sensitive runtime variables, healthchecks, logs, and application behavior. If wrong, re-examine variable sources and rollback options.
7. Clean up resources within the project scope; **never run `down --volumes`** just to reload the environment.

In CI, add a `docker compose config --quiet` step to catch configuration errors before starting the stack. When asserting runtime values, pick **non-sensitive test variables**; never dump full env or `docker inspect` into logs. For production, prefer a deployment process supporting rollback and tracking container recreation timestamps.

## 10. Checklist and Self-Check Questions

- [ ] Know that environment variables are stored in container configuration at **create** time and are not reloaded by Compose on `restart`.
- [ ] Distinguish restart, recreate, and rebuild, both in Docker commands and their effects on container IDs/images.
- [ ] Know that `.env` is an interpolation source and `env_file` passes runtime variables to services.
- [ ] Know that `environment` can override matching values in `env_file` or Dockerfile `ENV`.
- [ ] Know how to use `docker compose config` to inspect desired config and `exec printenv`/`inspect` to inspect current container state.
- [ ] Can explain why `up -d` applies env changes while `restart` does not.
- [ ] Know when to use `--force-recreate`, `--no-recreate`, `--no-deps`, and `--build`.
- [ ] Never mistake `run -e` or `exec export` for changing a running service's configuration.
- [ ] Know that recreating can change IP/container IDs and discard data stored only in a container's writable layer.
- [ ] Know how to protect secrets in env/config/logs and verify healthchecks after changes.

**Question 1:** You replace `LOG_LEVEL=info` with `LOG_LEVEL=debug` in `env_file` and run `docker compose restart api`. Why do logs still show `info`? **Because the old container retains the environment saved when it was created.** Verify the variable source in `config`, then use `up` to recreate the service.

**Question 2:** A variable changes in `.env` without being referenced in Compose YAML or another env-supplying source. Is recreation mandatory? **Not because of that change**: `.env` does not automatically push all variables into containers; check whether the effective configuration changed.

**Question 3:** After editing Dockerfile `ENV APP_MODE=green`, you run only `docker compose restart api`. Will the container use the new value? **No**. You must rebuild the image from the updated Dockerfile and recreate the container from that image; if `environment.APP_MODE` overrides it, the override remains the runtime value.

**Question 4:** What risk does `docker compose up -d --force-recreate api` pose to a database if the service writes data to the container's writable layer? **Data outside mounts can be lost when the old container is removed.** Use named volumes/bind mounts, maintain backups for important data, and check dependent service scope.

When Compose environment variables change, the reliable verification path is **new effective configuration → recreated container → confirmed actual environment and application behavior**. Restart is appropriate only when you genuinely want to rerun the process with its existing configuration. Clearly distinguishing restart, recreate, and rebuild makes multi-container configuration changes safer, reproducible, and less disruptive.
