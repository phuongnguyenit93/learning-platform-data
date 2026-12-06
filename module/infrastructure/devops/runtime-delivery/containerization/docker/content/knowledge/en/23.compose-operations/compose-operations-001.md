# Distinguishing docker compose up, start, restart, and run

A Docker Compose project was started yesterday. Today you edit `compose.yaml` to change an environment variable, then type `docker compose restart`. The container restarts, yet the application still sees the old value. A colleague types `docker compose start` on a new machine and gets a message that there are no containers to start. Another person tries `docker compose run web`, sees the command execute, yet the HTTP port declared in the service is not published to the host.

All four commands—**`docker compose up`, `start`, `restart`, and `run`**—involve putting a process inside a container into a running state. However, they **do not share the same purpose and do not have the same effect on the Compose model, existing containers, changed configuration, network ports, or data**.

This lesson belongs to the **Compose Operations** chapter of the Docker module. The focus is on understanding the service lifecycle, distinguishing operations that ensure the desired state from operations on existing containers, running one-off tasks properly, controlling restarts, mounts/volumes, and limiting blast radius during deployment or incident response.

## Learning Objectives

After this lesson, you will be able to:

1. Choose the right command among `up`, `start`, `restart`, or `run` based on the scenario, rather than relying on the fact that all four names sound like "running."
2. Explain the difference between a **service** in a Compose file, a **created container**, an **image**, and a **one-off container**.
3. Know when `up` creates, starts, or **recreates** a service container; and how to use `-d`, `--build`, `--no-recreate`, and `--force-recreate` appropriately.
4. Understand that `start` only starts existing containers, while `restart` stops and starts existing service containers without applying a new configuration or image.
5. Use `run --rm SERVICE COMMAND` for short-lived tasks, clearly understanding that by default it **does not publish service ports**, still uses the service's network/volume/environment, and may start dependencies.
6. Distinguish `run` from `exec`, `stop`, `down`, `create`, `build`, and `pull`.
7. Observe container IDs, environment, logs, ports, and named volume persistence through a repeatable lab.
8. Build a safe Compose operational workflow, avoiding improper restarts after configuration changes, repeated migrations, or data loss via `down -v`.

## 1. First: A Service Is Not a Container

The `compose.yaml` file describes a **service**: image/build, command, environment, networks, volumes, ports, dependencies, healthcheck, and other constraints.

Example:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

Here, `web` is the **service name**. It is not the name of a specific container with an immutable lifecycle.

When Compose deploys a project:

- Docker Engine can create **one or more containers** corresponding to the `web` service.
- Each container has its **own ID**, state (`created`, `running`, `exited`, etc.), and configuration captured at creation time.
- A container references an **image**. An image can be pulled or built beforehand, but an image is not a running process.
- A **one-off container** created by `docker compose run` can use the `web` service configuration while **not being** the running `web` service container itself.

```mermaid
flowchart TD
    C["compose.yaml: web service definition"] --> U["docker compose up"]
    U --> S["Service container: web-1"]
    C --> R["docker compose run web ..."]
    R --> O["One-off container: custom command"]
    S --> D["Named volume: data"]
    O --> D
    S --> N["Project network"]
    O --> N
```

**Core concept:** Compose can read the same service definition to create **different containers**. The commands differ in whether they **use an existing container** or **create another container**, whether they update configuration, and whether they orchestrate the lifecycle of the entire project.

### Project Scope Matters Just as Much as Service

Compose groups resources into a **project**, typically determined from the directory name, top-level `name:`, the `COMPOSE_PROJECT_NAME` variable, or the `-p` option. Two commands executed under different projects can control **two separate sets of containers, networks, and volumes** even with the same configuration file.

Before concluding that `start` does not work or `up` creates duplicate containers, verify:

```bash
docker compose version
docker compose config --services
docker compose ps --all
docker compose ls
```

Check the correct working directory, `-f` file list, project name, and interpolation variable sources if the environment has multiple deployments.

## 2. Quick Comparison Table of the Four Commands

| Criterion | `docker compose up` | `docker compose start` | `docker compose restart` | `docker compose run` |
| --- | --- | --- | --- | --- |
| Primary purpose | **Bring services to the desired deployment state** | **Start existing service containers** | **Stop/start existing service containers** | **Run a one-time command in a new container** |
| Can create a service container if none exists? | **Yes** | **No** | **No** as its primary mechanism | **Creates a one-off container**, does not replace the service container |
| Can recreate when config/image has changed? | **Yes**, based on change detection and options | **No** | **No** | Creates a one-off from the model read on that invocation; the old service container is unchanged |
| Builds images? | Possible; use `--build` to require building before starting | No | No | Has a `--build` option on supported versions; does not rebuild the whole project by default |
| Uses the current service configuration? | Yes, to create/recreate according to the model | Does not update old containers | Does not update old containers | Yes, to create the one-off container according to the current model |
| Runs in the foreground? | **Yes** without `-d`; typically attaches logs | Issues start and returns | Performs restart and returns | **Yes**, attaches to the one-off command unless appropriate options are used |
| Are declared service ports published? | Yes for service containers per configuration | Reuses old container's ports | Reuses old container's ports | **No by default**; use `--service-ports` or `-p` if truly needed |
| Can named volume data be attached? | Yes | Attached since container creation | Attached since container creation | **Yes**, per service configuration; one-off can modify the same data |
| Typical use cases | Deploy or apply changes | Reopen a stopped project/service | Restart a process to handle a transient error | Migrations, diagnostic commands, batch jobs, one-time shells |

**In summary:** `up` targets the **deployment model**; `start` and `restart` act on **existing containers**; `run` creates a **one-off container** to execute a specific command.

### One-Line Mnemonic

```text
up      = ensure services are up; create/recreate if needed
start   = start existing stopped service containers
restart = stop/start existing service containers
run     = create a new one-off container for a command
```

The words "if needed" and "existing" account for most operational differences.

## 3. `docker compose up`: Ensuring Services Are Created and Running

A basic command:

```bash
docker compose up
```

Compose reads the model, prepares the required resources, creates containers if they do not yet exist, starts the services, and **attaches** logs to the terminal in default usage. When you want the terminal to return control immediately while containers keep running:

```bash
docker compose up -d
```

`-d`/`--detach` runs in detached (background) mode. Use:

```bash
docker compose ps
docker compose logs --tail 50
```

to inspect status/logs after starting detached.

### `up` When the Project Has No Containers Yet

The first `docker compose up -d` typically needs to:

1. Read and resolve the Compose configuration.
2. Determine the images to use; pull or build as needed according to policy/flags.
3. Prepare networks/volumes.
4. Create service containers with environment, command, mounts, network attachments, and port mappings.
5. Start containers, following dependency order/conditions supported by Compose.

Not every service is **ready to serve traffic** the moment the command returns. A container showing `Up` only guarantees that the main process is running. If you need to wait for health, see `up --wait` and `depends_on` in a later section.

### `up` When Containers Already Exist

If the configuration and corresponding image have not changed as detected by Compose, `up` may simply ensure the container is running without creating a new one. If the **service definition or image has changed**, `up` can **stop and recreate** the service container to apply the new configuration.

This is very different from `start` or `restart`: neither creates a replacement container with the re-read service configuration.

Examples:

```bash
# Build images if services have a build: context in Compose.
docker compose up -d --build

# Recreate containers even when Compose detects no changes.
docker compose up -d --force-recreate

# If already existing, do not recreate even if config changed.
docker compose up -d --no-recreate
```

Only use `--force-recreate` when you understand the impact: old containers may be stopped, active connections dropped, processes reinitialized, and disruption may occur.

### `up --build` Does Not Mean Deleting Volume Data

For services with `build:`, `up --build` requests a build before starting. When Compose recreates a service container, **attached named volumes are normally preserved**, so application data remains if stored in the corresponding volume.

However:

- Data stored only in the **container writable layer** may be lost when the container is recreated.
- **Anonymous volumes** have their own retention/reuse rules; options like `--renew-anon-volumes` can renew them.
- Changing the mount path, volume name, or project name can cause the service to attach **a different volume**, making old data appear to "vanish."
- Rebuilding an image does not automatically upgrade a database schema; migrations must be coordinated separately.

## 4. `docker compose start`: Starting Existing Containers Only

The command:

```bash
docker compose start
```

is used when service containers **have already been created previously** but are currently stopped. It does not create new service containers from scratch.

Example:

```bash
docker compose up -d
docker compose stop
docker compose start
```

Under normal circumstances, `start` starts **the exact stopped containers**: container IDs stay the same, container creation configurations are not replaced, and volumes remain attached as before.

### Why Does `start` Fail on a New Machine?

If you just cloned a repository containing only `compose.yaml` and have never run `up` or `create` to create the project's containers, the command:

```bash
docker compose start
```

is **not** the way to perform an initial deployment. It does not automatically create a missing `web` container to satisfy the Compose model. For an initial launch, use `docker compose up`.

### When Does Using `start` Make Sense?

- You ran `docker compose stop` on services for brief maintenance.
- The containers still exist and you want to reopen **the exact old version/configuration**.
- You do not want Compose to evaluate and recreate based on file changes at this moment.

If you have edited `compose.yaml`, changed an image tag, `environment`, mount, or port, **`start` does not apply those changes**. Use `up` to deploy the new model.

### `start` and `up --no-start`

Compose provides the `create` command or the `up --no-start` option in supported versions to **create containers without starting them yet**:

```bash
docker compose create
docker compose start
```

This pattern can fit workflows that prepare containers before running. Do not use it as a substitute for application readiness waiting logic: `start` starts the process, and does not guarantee the service has finished warming up.

## 5. `docker compose restart`: Restarting Without Deploying New Config

The command:

```bash
docker compose restart
```

restarts **existing service containers**. You can specify a service:

```bash
docker compose restart web
```

When a container is running, Docker/Compose performs a cycle of **stopping the old process and starting it again** on the same container. The container ID and the configuration from when the container was created remain unchanged; the process start timestamp changes.

### Why Does Editing `environment` and Running `restart` Have No Effect?

An already-created container carries the environment and runtime configuration from **the time the container was created**. Suppose Compose initially had:

```yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_MODE: "development"
```

Later you edit it to:

```yaml
environment:
  APP_MODE: "production"
```

and run:

```bash
docker compose restart api
```

The old container **does not automatically pick up** `APP_MODE=production` just because the YAML file changed. `restart` does not recreate the container to apply the new environment configuration.

The way to deploy the new model:

```bash
docker compose config
docker compose up -d api
```

If Compose detects that the service configuration changed, `up` will recreate the necessary container. For images built from modified source code, add `--build`. When a change is needed that Compose does not detect in a specific situation, consider `--force-recreate` after checking the impact.

### Does `restart` Fix an Unhealthy Healthcheck?

Not by default. Docker Engine does not restart a container solely because its status is `unhealthy`, and manually restarting is only useful if the root cause can be resolved by reinitializing the process.

If the failure is due to an unreachable DB, wrong volume permissions, a missing secret, or stale configuration, restarting may repeat the error or make the system worse. Check logs, health history, resource limits, and dependencies first.

### `restart` Is Not an Image Update

`docker compose pull` downloads a new image into the local store. `docker compose restart` **does not switch an old container to the new image**. To run the new image, Compose must create a replacement container via `up` (or an equivalent release workflow).

## 6. `docker compose run`: Creating a Container for a One-Off Task

The command:

```bash
docker compose run --rm SERVICE COMMAND [ARGS...]
```

creates **a new container** based on the `SERVICE` configuration, replaces the default command with `COMMAND [ARGS...]`, runs it, and exits. `--rm` requests removing the one-off container after the command finishes as supported by the tool.

Common examples:

```bash
# Run a one-time migration using a service/image that has the supporting binary.
docker compose run --rm api ./app migrate

# Print the application version.
docker compose run --rm api ./app --version

# Open a one-off shell if the image includes a shell.
docker compose run --rm api sh
```

The commands above are **illustrative only**: the `api` image must actually contain `./app` and support those arguments; not every image has a shell or migration tool.

### How Does a One-Off Differ from a Service Container?

Suppose `web` is already running via `docker compose up -d web`. When you run:

```bash
docker compose run --rm web sh -c 'echo hello'
```

Compose creates **another new container** running `sh -c 'echo hello'`. It does not "log into" the running `web` container to execute the command inside it.

A one-off container can use:

- The service's image.
- The environment and build/runtime settings applied to the service for that invocation.
- Network attachments according to how Compose executes `run`.
- Named volumes, bind mounts, and secrets/configs declared appropriately.

**Important consequence:** `run` is one-off in terms of **container lifecycle**, not one-off in terms of **impact on data**. If the command modifies a database or writes to a named volume, those changes can persist long after `--rm` removes the container.

### `run` Does Not Publish Service Ports by Default

This is a prominent difference:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
```

`docker compose up -d web` publishes the port according to the service configuration. However:

```bash
docker compose run --rm web nginx -v
```

only runs the `nginx -v` command inside a one-off container; it **does not automatically publish the service's `127.0.0.1:18080:80` mapping**.

If a one-off task genuinely needs to publish ports, options exist:

```bash
docker compose run --service-ports web
```

or specify a port with `-p` using supported syntax.

**Warning:** If the `web` service container already holds host port 18080, a one-off container publishing that same port may hit a **port conflict**. Do not enable `--service-ports` as a generic workaround: most migrations, diagnostic commands, and batch jobs **do not need** a host port.

### Dependencies in `run`

`docker compose run` can start required service dependencies according to the Compose configuration if they are not running yet. If you want to avoid starting dependencies during a one-off task, look at:

```bash
docker compose run --rm --no-deps api ./app --version
```

Do not use `--no-deps` for a migration that genuinely needs a running database if doing so causes the job to fail to connect. Conversely, do not allow a short diagnostic command to spin up an entire production stack by default.

### Command and Entrypoint

`run SERVICE COMMAND` **overrides the service's command**, but does not automatically replace an entrypoint configured on the image/service. If the entrypoint handles arguments specially, `COMMAND` may be passed as arguments to the entrypoint rather than executed as you expect.

In environments where permitted, you may need `docker compose run --entrypoint` to run a different binary; check your Compose version's options and the consequences of bypassing the entrypoint's initialization or privilege-drop steps.

## 7. `run` and `exec`: Two Different Task Models

A very common operational question: "I need to run a SQL command or inspect a file in the running API; should I use `run` or `exec`?"

| Property | `docker compose run --rm api COMMAND` | `docker compose exec api COMMAND` |
| --- | --- | --- |
| Creates a new container? | **Yes**, a one-off container | **No**, spawns a process inside the running container |
| Requires the service container to be running? | Not necessarily | **Yes**, there must be a running service container |
| Container filesystem writable layer | **Dedicated** to the one-off | Uses the existing container's writable layer |
| Named volume/bind mount | Can share the **same data** per service | Uses the existing container's mounts |
| Network endpoint/IP | Separate one-off endpoint | Same network namespace as the existing container |
| Service ports | Not published by default | Keeps the existing container's ports |
| Typical safe tasks | Planned migrations/jobs, testing commands in a service-like environment | Inspecting processes, checking files, printing version/runtime state |
| Risks | Job may write persistent data, start deps, contend for resources | Can directly alter state inside a production container |

Examples:

```bash
# View files inside the RUNNING web container.
docker compose exec web ls /data

# Run a command using a new container from the web definition.
docker compose run --rm web ls /data
```

Both outputs may see the same files in a named volume, yet **container ID, network endpoint, and writable layer** are not the same.

### Where Should Migrations Run?

A migration should be a **controlled, coordinated task**, with backups, concurrency locking, or idempotency as needed. `docker compose run --rm api ./app migrate` is a way to invoke the job, and does not by itself guarantee single execution across a cluster or business-level migration success.

**Do not run migrations with `restart`**: restart only re-runs the default command and does not change the command into a migration command. Nor should schema-mutating migrations be placed inside a healthcheck.

## 8. Related Commands: stop, down, create, build, pull, and logs

To pick the right command among the four, you need to know the commands commonly run before and after them:

| Command | Purpose | What Not to Confuse It With |
| --- | --- | --- |
| `docker compose stop` | Stops service containers while **keeping** them | Not `down` |
| `docker compose start` | Starts already-created stopped containers | Does not create new ones |
| `docker compose restart` | Restarts existing service containers | Does not update environment/image |
| `docker compose create` | Creates containers without starting them | No application process serving traffic |
| `docker compose up` | Creates/recreates/starts services as needed | Does not mean all apps are ready |
| `docker compose down` | Stops/removes service containers and project networks | Not just `stop` |
| `docker compose down -v` | In addition to `down`, removes scoped volumes | **Can cause data loss** |
| `docker compose build` | Builds service images | Does not create/run service containers |
| `docker compose pull` | Pulls service images | Does not replace running containers' images |
| `docker compose run` | Creates a one-off container for a command | Not `exec` |
| `docker compose exec` | Runs a process inside a running service container | Does not create another service container |
| `docker compose ps` | Lists service containers and states | Does not guarantee business runtime health |
| `docker compose logs` | Views supported stdout/stderr logs | Does not automatically enforce disk log retention |

### How Do `stop` and `down` Differ?

`stop` preserves container objects and the old runtime configuration, so `start` can later reopen those exact containers. `down` removes service containers and usually project-created networks; after `down`, `start` has no old containers to start. You need `up` to recreate them.

For **named volumes**, normal `down` **does not delete** data; `down -v` can delete project-declared named volumes and eligible anonymous volumes. Do not use `down -v` just to "reset a process" when databases or user files are present.

### Why Must `up` Follow `pull`?

When `pull` downloads a new image, a running container **still uses the image ID bound when it was created**. To run the new image, you must recreate the container via a deployment workflow. `restart` only restarts the old container.

## 9. Healthcheck, Dependencies, and Wait Conditions

Compose can coordinate service startup timing via `depends_on`. Example:

```yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD: "example-only-not-for-production"
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
```

This configuration **illustrates dependency logic**; the `example/api:1.0` image must actually exist when used. Do not use demo passwords in production; production requires proper secrets and dedicated storage/backups.

With `docker compose up`, Compose can wait for `db` to report `healthy` before starting `api` under `condition: service_healthy` on supported versions.

However, distinguish carefully:

- `depends_on` mainly assists **initial startup/coordination**, and does not guarantee a dependency remains healthy afterward.
- `docker compose start` does not recreate or fix an old container's healthcheck.
- `docker compose restart` does not turn into a mechanism keeping the API waiting for DB readiness after every kind of outage.
- `docker compose run` can start dependencies, but does not ensure a one-off command has retries, safe transactions, or compatible schemas.
- Docker Engine does not automatically restart a container solely because its health status becomes `unhealthy`.

### What Is `up --wait` Used For?

On supporting Docker Compose V2 versions:

```bash
docker compose up -d --wait
```

Compose waits for services to reach **running or healthy** status according to declared healthchecks, within supported timeouts/conditions. If a service lacks a healthcheck, **running** status does not mean the application is actually ready to accept traffic.

If business-level readiness waiting is required, design a `/ready` healthcheck with the proper contract, or use a gateway/orchestrator with readiness gating. `up --wait` does not make application endpoints valid on its own.

### One-Off Tasks Must Avoid Races

If two operators simultaneously invoke:

```bash
docker compose run --rm api ./app migrate
```

Compose does not automatically lock the migration so only one runs. Sharing the same DB/volume can create races or unsynchronized schema changes. Coordinate migrations in a CI/release pipeline, ensure appropriate idempotency/locking, and control permissions.

## 10. Self-Contained Lab: An HTTP Service and a Named Volume

This lab directly demonstrates the four commands using a simple HTTP service. It uses the `python:3.12-alpine` image and the Python standard library to avoid depending on whether a particular BusyBox applet is enabled.

**You need:** Docker Engine or Docker Desktop running Linux containers, Docker Compose V2, permission to pull the Python image if not cached, and host port **18088** unused. Main commands are written for Bash/WSL; PowerShell notes appear in the environment-change section.

**Data safety:** The lab uses project `compose-ops-lab` and a named volume `data` belonging to that project. If your machine already has a project/container/volume with those names from other work, change the top-level `name` in the Compose file before running. Do not delete data from projects outside the lab.

### 10.1. Create `compose.yaml`

In a new test directory, create:

```yaml
name: compose-ops-lab

services:
  web:
    image: python:3.12-alpine
    working_dir: /srv
    command:
      - sh
      - -c
      - |
        set -eu
        mkdir -p /www
        printf 'Hello from Compose\n' > /www/index.html
        exec python -m http.server 8080 --bind 0.0.0.0 --directory /www
    environment:
      APP_MODE: "${APP_MODE:-demo}"
    ports:
      - "127.0.0.1:18088:8080"
    volumes:
      - data:/data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=1).read()"
      interval: 5s
      timeout: 2s
      retries: 3
      start_period: 10s

volumes:
  data:
```

Explanation of key lines driving behavior:

- Service named **`web`**, Python Alpine image.
- `command` creates a simple HTML file and then starts an HTTP server on container port 8080.
- Host port **18088** is published only on the daemon host's loopback as supported by the Docker backend.
- `APP_MODE` is interpolated by Compose from shell variables or a dotenv source, falling back to `demo`.
- Named volume `data` is mounted at `/data`, used to verify that a one-off task can leave behind data.
- The healthcheck verifies HTTP using the Python standard library, without needing `curl`.

If using a remote Docker daemon, `127.0.0.1:18088` is the loopback of the **host running the daemon**, not necessarily the laptop running Docker CLI.

### 10.2. Inspect the Model Before Creating Resources

```bash
docker compose version
docker compose config
docker compose config --services
docker compose ps --all
```

If `docker compose ps --all` shows any existing service containers belonging to the lab project, confirm they are your own lab resources before proceeding; do not clean up or recreate someone else's containers.

`docker compose config` only shows the resolved model; **no containers are deployed yet**. If Compose cannot find the YAML file, check your working directory and the filename `compose.yaml`.

### 10.3. Initial `up`: Creating and Starting the Service

```bash
docker compose up -d web
docker compose ps
docker compose logs --tail 20 web
```

Test HTTP from the machine where the published port is reachable:

```bash
curl http://127.0.0.1:18088/
```

Expected content output:

```text
Hello from Compose
```

On Windows PowerShell, you can use `curl.exe http://127.0.0.1:18088/` or `Invoke-WebRequest` because `curl` may be an alias depending on the PowerShell version.

Retrieve the container ID:

```bash
docker compose ps -q web
```

Record this ID. It helps you distinguish **restarting the same container** from **recreating with a new container**.

### 10.4. `stop` Then `start`: Container ID Unchanged

In Bash/WSL:

```bash
BEFORE=$(docker compose ps -q web)

docker compose stop web
docker compose ps --all

docker compose start web
docker compose ps

AFTER=$(docker compose ps -q web)
test "$BEFORE" = "$AFTER" && echo "SAME_CONTAINER_AFTER_START"
```

Expected result:

```text
SAME_CONTAINER_AFTER_START
```

Reason: `stop` only stops, and `start` only restarts **the old container**; they do not need to create a new container.

**Observation:** If the HTTP service needs time to open its port after `start`, an immediate `curl` may briefly fail. `start` does not wait for full readiness. Check `docker compose ps` and the container's health status.

### 10.5. `restart`: Process Restarts, Container ID Preserved

Continuing while `web` is running:

```bash
BEFORE=$(docker compose ps -q web)

docker compose restart web

AFTER=$(docker compose ps -q web)
test "$BEFORE" = "$AFTER" && echo "SAME_CONTAINER_AFTER_RESTART"

docker compose logs --tail 20 web
```

You should normally see `SAME_CONTAINER_AFTER_RESTART`. The HTTP server process was restarted inside the same container, not a new container.

Use `docker inspect` to observe when the process/container transitioned states if you want deeper inspection:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format 'id={{.Id}} started_at={{.State.StartedAt}} status={{.State.Status}}'
```

`StartedAt` changes when the container restarts; the container ID remains the same. Do not rely solely on new log lines as the only proof of a restart.

### 10.6. `run --rm`: Different Container, Yet Sharing the Volume

Run a one-off command in a **new container**, taking configuration from `web`:

```bash
docker compose run --rm web sh -c '
  printf "created by one-off\n" > /data/from-run.txt
  printf "one-off container wrote: "
  cat /data/from-run.txt
'
```

Expected output:

```text
one-off container wrote: created by one-off
```

The `run` command **does not need** port publishing to run `sh`. Therefore it can still run while the `web` service holds host port 18088.

Inspect the file from the running **main service container**:

```bash
docker compose exec web sh -c 'cat /data/from-run.txt'
```

Result:

```text
created by one-off
```

Why? `run` created a different container, yet both the one-off container and `web` use **the same named volume** mounted at `/data`. The data does not vanish when `--rm` removes the one-off container.

**Limitation of this experiment:** The file created is non-sensitive lab data. In production, a one-off command can delete or modify a real database, queue, or data filesystem; appropriate permissions, backups, and auditing are required.

### 10.7. Changing Environment: `restart` Does Not Apply It, `up` Recreates

Initially, `APP_MODE` inside the service container is `demo`:

```bash
docker compose exec web sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

Now simulate an environment change **for just the Compose invocation**. In Bash/WSL:

```bash
APP_MODE=changed docker compose restart web

docker compose exec web sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

The result is still typically:

```text
APP_MODE=demo
```

Even though `APP_MODE=changed` was in the CLI environment when calling `restart`, Compose **did not create a new container** to apply that value.

Also in Bash/WSL:

```bash
BEFORE=$(docker compose ps -q web)

APP_MODE=changed docker compose up -d web

AFTER=$(docker compose ps -q web)
test "$BEFORE" != "$AFTER" && echo "RECREATED_BY_UP"

docker compose exec web sh -c 'printf "APP_MODE=%s\n" "$APP_MODE"'
```

Expected output is `RECREATED_BY_UP` and `APP_MODE=changed` because Compose detected that the service's environment in the model changed and **recreated** the container.

With PowerShell, before `restart` or `up` you can use:

```powershell
$env:APP_MODE = "changed"
docker compose up -d web
Remove-Item Env:APP_MODE
```

**Timing note:** After clearing `APP_MODE` from the shell, the default resolved configuration is `demo` again. A subsequent `docker compose up -d web` can recreate the container again back to `demo`; this is correct Compose behavior, not a stale cache bug.

Verify the volume data remains after `up` recreated the container:

```bash
docker compose exec web cat /data/from-run.txt
```

`from-run.txt` still exists because it resides on the named volume, not the old container's writable layer.

### 10.8. Cleaning Up Only the Lab Project's Resources

Stop and remove service containers and the lab project's network:

```bash
docker compose down
```

This command normally **preserves named volumes**. Check:

```bash
docker volume ls
```

You may see a volume named something like `compose-ops-lab_data` (exact naming follows Compose/project rules). Do not delete it if still needed or belonging to another project.

If you want to **delete all lab data**, only after verifying the exact project, containers, and volumes, you may consider:

```bash
# DELETES project volume DATA; use only for a verified lab project.
docker compose down -v
```

This is a cautionary example, **not a mandatory step** when finishing the lesson. If `down` was already run earlier, volume cleanup behavior depends on remaining resources/project and actual configuration; check the specific volume name before any delete operation.

## 11. Container State After Each Command

A systematic way to observe is looking **before and after each operation**:

```mermaid
flowchart TD
    F["Compose model"] --> U["up"]
    U --> R["Service container running"]
    R -->|"stop"| S["Service container stopped"]
    S -->|"start"| R
    R -->|"restart"| R
    F -->|"run SERVICE COMMAND"| O["One-off container"]
    O -->|"Command finishes + --rm"| X["One-off container removed"]
    R -->|"up when config/image changes"| N["New service container (recreated)"]
    N --> R2["New running service container"]
    R -->|"down"| Z["Service container removed"]
```

| Before Operation | Command | Expected After Operation |
| --- | --- | --- |
| No service container yet | `up -d` | New running service container |
| Stopped container exists | `start` | Old container runs again |
| Running container, config unchanged | `up -d` | Usually remains the same container |
| Running container, Compose config changed | `up -d` | May recreate to apply the model |
| Running container | `restart` | Old container restarts; image/env/mount config unchanged |
| Running container | `run --rm svc cmd` | Additional one-off container runs command, then is removed on exit |
| Running container | `exec svc cmd` | New process runs inside the existing container itself |
| Running containers | `stop` | Containers stop but objects remain |
| Stopped containers | `down` | Service container objects are removed; volumes usually remain |

**Do not use container name as sole evidence:** Compose can recreate a container with a similar display name yet a **different container ID**. ID, `Created`, `StartedAt`, and image ID from inspect reflect the lifecycle more clearly.

## 12. Choosing Commands for Real-World Scenarios

### Scenario A – Cloning a Project on a New Laptop

You only have `compose.yaml`; images may not be present yet, and the project has no containers created.

**Use:**

```bash
docker compose config
docker compose up -d
```

`start` cannot create containers that do not exist yet. `run` is only suitable if you want to run a one-off command, not deploy the main services.

### Scenario B – Stopping for Maintenance, Then Reopening the Same Version

You ran `stop` on the project and have not changed the desired configuration or image.

**Use:**

```bash
docker compose start
```

This reduces the risk of accidentally recreating due to new config, though it also means **not applying any new changes** if present.

### Scenario C – Editing `.env` or `compose.yaml` and Wanting Services to Pick Up New Values

You changed `APP_MODE`, `ports`, volumes, healthcheck, or command.

**Use:**

```bash
docker compose config
docker compose up -d SERVICE
```

Do not use `restart` or `start` expecting the new environment to apply: they operate on existing containers.

### Scenario D – Source Code Edited, Need to Build a New Image

For a service with `build:`:

```bash
docker compose up -d --build SERVICE
```

Watch out for BuildKit cache and build context contents; if the container does not change, you may need to inspect image IDs rather than assuming every `up` automatically rebuilds all new source.

### Scenario E – Downloading a New Image from a Registry

```bash
docker compose pull SERVICE
docker compose up -d SERVICE
```

`pull` updates the local image, and `up` brings the service container in line with the model/image to deploy. To guarantee exact releases, use a **verified image digest** rather than a mutable tag alone.

### Scenario F – Running a Migration or One-Time CLI Task

```bash
docker compose run --rm api ./app migrate
```

Verify the command exists in the image, the migration has appropriate permissions, data is backed up, and concurrent-execution protection exists. Avoid `--service-ports` if the job does not accept host connections.

### Scenario G – Inspecting State Inside a Running Container

```bash
docker compose exec api ./app --version
```

`exec` acts inside the running container and does not create a one-off. Check shell availability, user, working directory, permissions, and impact if the command can modify data.

### Scenario H – Hung Process, Diagnosed and Needing a Restart

```bash
docker compose logs --tail 100 SERVICE
docker compose restart SERVICE
```

`restart` is an operational action that can help a process recover, but it is not a fix for misconfiguration, stale images, or persistently unavailable resources.

## 13. Effects on Ports, Networks, Volumes, and Processes

The commands interact with different resource layers:

| Resource | `up` | `start` | `restart` | `run` |
| --- | --- | --- | --- | --- |
| Container ID | Can change on create/recreate | Preserved | Preserved | **New ID for one-off** |
| Container image ID | Applied per new container on create/recreate | Unchanged | Unchanged | Image per invocation's model/runtime |
| Environment of old service container | Can be applied on recreate | Unchanged | Unchanged | One-off receives environment per invocation's model |
| Published ports | Per created service container | Reuses old configuration | Reuses old configuration | Does not publish service ports automatically |
| Docker networks | Ensured per service model | Uses old endpoint config | Uses old endpoint config | One-off gets its own endpoint/network per service |
| Named volumes | Preserved/attached per model, typically survives recreate | Preserved | Preserved | Can attach the **same named volume** |
| Writable layer | Fresh on recreate | Keeps old writable layer | Keeps old writable layer | Own writable layer, typically deleted with `--rm` |
| Healthcheck | Per new container config | Old configuration | Old configuration | Per applicable image/service; not a readiness substitute |
| Logs | New container has a new log lifecycle | Appends logs to old container | Appends logs to old container | Logs from one-off, typically short-lived |

### Data: What Outlives a Container?

A file written to `/data` inside a **named volume** can survive `stop`, `start`, `restart`, and `up` recreates. However, a file written to an unmounted path inside the **writable layer** is normally lost when the container is recreated or removed with `down`.

When creating a one-off with `run`, inspect the service's actual mounts. A job can modify DB volume data or host bind mounts. `--rm` **does not roll back filesystem changes**, transactions, or side effects on external APIs.

### Ports: Why Is `run` Different from `up`?

`up` creates service containers according to the `ports` configuration. `run` is designed for one-off commands and therefore **does not bind service host ports automatically**, avoiding conflicts while the main service is running. If a special job needs to listen on the host, you must explicitly pass `--service-ports`/`-p` and verify the host port is free.

### Network: One-Off Can Reach Dependencies Without Replacing the Main Service

A one-off container typically joins networks per the service config and can use DNS for services on the shared network. However, it has its **own endpoint/IP**; do not assume every alias or network identity of the main service container is identically applied. Certain cases require `run --use-aliases` on supporting versions; check `docker compose run --help` when that behavior is genuinely needed.

## 14. Useful Flags and Operational Pitfalls

### Flags for `up`

| Option | Meaning | When to Be Cautious |
| --- | --- | --- |
| `-d` / `--detach` | Run services in the background | Does not guarantee app readiness |
| `--build` | Build images before starting | Can produce new images, takes time/cache |
| `--pull` | Controls image pull policy on supporting Compose versions | Avoid accidentally updating mutable tags |
| `--no-build` | Do not build images even with build config | Can run a stale image |
| `--force-recreate` | Recreate even when no changes are detected | Causes disruption, loses writable layer |
| `--no-recreate` | Do not recreate existing containers | New configuration may remain unapplied |
| `--no-deps` | Do not start dependencies of selected services | Service may fail if dependencies are not running |
| `--wait` | Wait for running/healthy status as supported | Does not replace business readiness if healthcheck is missing/wrong |
| `--scale SERVICE=N` | Set container count for eligible services | Avoid fixing the same host port for multiple replicas |
| `--remove-orphans` | Remove service containers no longer in the current model of the same project | Verify the project to avoid deleting the wrong containers |

Do not stack multiple options in scripts without explaining their intent. For example, `--no-recreate` preserves old containers, which contradicts an expectation that "editing config applies immediately."

### Flags for `run`

| Option | Meaning |
| --- | --- |
| `--rm` | Remove the one-off container on exit; does not roll back volume data |
| `--no-deps` | Avoid automatically starting dependencies as supported |
| `--service-ports` | Publish the service's declared ports; **not default** |
| `-p` / `--publish` | Publish a specific port for the one-off |
| `-e` / `--env` | Pass/override environment variables for the one-off container |
| `--entrypoint` | Override entrypoint for the one-off command |
| `-T` | Disable pseudo-TTY when running automation or when no terminal is needed |
| `--build` | Request building the image before running the one-off on supporting versions |
| `--use-aliases` | Allow using the service's network aliases for the one-off on supporting versions |

Check the actual options available with:

```bash
docker compose up --help
docker compose run --help
docker compose restart --help
```

In CI, record the Compose version to avoid assuming modern flags exist in older environments.

## 15. CI/CD: Coordinating the Four Commands Without Creating Drift

A Compose pipeline typically separates steps:

```mermaid
flowchart TD
    A["Checkout source + approved config"] --> B["docker compose config"]
    B --> C["Build or pull release image"]
    C --> D["Run controlled one-off tests/migrations"]
    D --> E["docker compose up -d services"]
    E --> F["Check health/readiness and smoke test"]
    F --> G{"Passed?"}
    G -->|"Yes"| H["Record release + monitor"]
    G -->|"No"| I["Investigate/rollback per plan"]
```

In this example, `run` can execute migration commands **where appropriate**, while `up` deploys long-running services. Never use `restart` as the deployment step for a new image.

### Common Automation Risks

**Risk 1 – Using `restart` after updating an image tag.** Containers keep running the old image because they are not recreated.

**Risk 2 – Using `run` for a web service to "bring the app up."** A one-off has different command, port, and lifecycle semantics from a service. It does not replace running the stack with `up`.

**Risk 3 – Running `up -d` and immediately firing integration tests.** Containers may still be cold-starting. Use `up --wait` when an appropriate healthcheck exists, or an actual readiness/smoke check.

**Risk 4 – Running `run migrate` concurrently across multiple runners.** There is no built-in locking/idempotency; the schema can suffer concurrent updates.

**Risk 5 – Using `down -v` to "reset a deployment."** This can wipe databases and volumes that needed to be preserved.

**Risk 6 – Changing project/context.** The same command can create or stop resources in a different project if `-p`/`COMPOSE_PROJECT_NAME`/working directory changes. Always verify scope.

### Rollback Capability

If an image was deployed using a mutable tag, `restart` does not roll back the image, and `up` might pull/recreate against a tag now pointing elsewhere. Reference **approved digests**, record configuration and migration data, and roll back via an **explicit model deployment**. Database data may be incompatible with an older image; rolling back a container does not roll back data.

## 16. Symptom-Based Troubleshooting

| Symptom | Likely Cause | Diagnostic Step |
| --- | --- | --- |
| `docker compose start` does not start on a new machine | No service containers exist yet | `docker compose ps --all`, use `up` initially |
| Env remains old after `restart` | Container was not recreated | `docker inspect`/`docker compose exec env`, then `up` after verifying model |
| Image remains old after `restart` | Pull/build does not replace old containers | `docker compose images` or `docker inspect` image ID, deploy with `up` |
| `up -d` does not build new code | Missing `--build` or unexpected build context/cache | `docker compose config`, `up --build`, check image ID |
| `up` unexpectedly recreates and loses files | Config/image changed; files were in writable layer | Check mounts, back up, move persistent data to volumes |
| `run` succeeds but host port is not open | One-off does not publish service ports by default | Use `--service-ports` only when truly needed and port is free |
| `run --service-ports` fails binding port | Main service already holds the host port | Don't publish for jobs; or deliberately choose another port |
| DB data changed even after `run --rm` | One-off attached real volume/database | Backups, transaction policy, permissions; `--rm` is not rollback |
| `exec` reports service not running | No suitable running service container | `docker compose ps`, `up`/`start` as appropriate |
| First requests after `up -d` return 503 | Process running but app not ready yet | Healthcheck, `up --wait`, gateway readiness |
| `up --wait` still doesn't prove app works properly | Healthcheck missing or too shallow | Design end-to-end readiness/smoke tests |
| `restart` doesn't fix DB connection error | Dependency/credential/network/volume still wrong | Logs, DB health, routes, TLS/auth |
| `start` does nothing after `down` | `down` removed the containers | Use `up` to recreate them |
| `down -v` lost data | Volumes were deleted | Backup/restore workflow; avoid `-v` when unnecessary |
| `up` creates a different set of containers than expected | Different project name, `-f`, `.env`, working dir | `docker compose ls`, `config`, `ps --all` |
| A `run` command accidentally starts the DB | Dependencies started by Compose per configuration | Consider `--no-deps` for jobs not needing deps |
| `run -e APP_MODE=x` didn't change main service env | Override applies only to one-off | Update config source, `up` recreate to change service |
| Scaling service fails on port | Multiple replicas trying to publish same fixed host port | Design proxy/load balancer and appropriate ports |
| Service changes ignored due to `--no-recreate` | Recreation intentionally suppressed | Remove option to deploy changes |
| New container's logs differ from old container | Recreate starts a new container/log lifecycle | Record container IDs, centralize logging and release metadata |

### Safe Diagnostic Command Set

```bash
docker context show
docker compose version
docker compose config
docker compose ps --all
docker compose logs --tail 100 SERVICE
docker compose images
docker compose ls
```

For a chosen container:

```bash
docker inspect CONTAINER_ID \
  --format 'id={{.Id}} image={{.Image}} created={{.Created}} started={{.State.StartedAt}}'

docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
```

If the container lacks a healthcheck, `.State.Health` may not exist. When debugging production, avoid printing raw full environment/secrets from `docker inspect` or `docker compose config` into public logs.

## 17. Decision Rules

```mermaid
flowchart TD
    A["What do you need to do?"] --> B{"Run a one-time command?"}
    B -->|"Yes"| R["run --rm SERVICE COMMAND"]
    B -->|"No"| C{"Are service containers already created?"}
    C -->|"No"| U["up -d"]
    C -->|"Yes"| D{"Config/image changed or need to deploy?"}
    D -->|"Yes"| UD["config + up -d (and --build/pull if needed)"]
    D -->|"No"| E{"Are containers stopped?"}
    E -->|"Yes"| S["start"]
    E -->|"No"| F{"Need to restart process after diagnosis?"}
    F -->|"Yes"| RR["restart"]
    F -->|"No"| G["Use ps/logs/exec to observe; no change needed"]
```

Use this decision tree as an **operational guide**, not an automated production policy. Before touching critical services, also confirm project scope, permissions, backups, downtime requirements, health/readiness, and ownership.

## 18. Self-Check Questions and Exercises

**Exercise 1 – New machine.** A repository has `compose.yaml`, yet `docker compose ps --all` shows no containers. Do you choose `start`, `restart`, `run`, or `up` to bring both the API and database up? Why?

**Exercise 2 – Unchanged env.** Service `api` was running with `APP_MODE=dev`. You edit Compose to `APP_MODE=prod` and call `restart`. The container still reports `dev`. Is this a bug? Which command applies the new value?

**Exercise 3 – Comparing container IDs.** You run `stop web` → `start web` → `restart web`. Should the container ID change or stay the same? What about `up -d web` when the service definition changes?

**Exercise 4 – One-off port.** Service `web` declares `ports: ["18088:8080"]`. While main `web` is running, `docker compose run --rm web sh -c 'echo test'` succeeds, yet requests to the one-off's host port find no separate server. Explain why.

**Exercise 5 – Run vs. exec.** You want to view a temporary file `/tmp/runtime.txt` that exists only in the writable layer of the currently running web service. Should you use `run web cat ...` or `exec web cat ...`? Why?

**Exercise 6 – Volume data.** A one-off job creates `/data/report.csv` with `/data` mounted to a named volume, and then `--rm` removes the container. Does the file remain? Under what circumstances could it be lost?

**Exercise 7 – Updating an image.** CI runs `docker compose pull api` followed by `docker compose restart api`. Is the service guaranteed to run the new image? Propose the correct sequence of steps.

**Exercise 8 – Stop vs. down.** Compare `stop`/`start` with `down`/`up` regarding container ID, writable layer, and named volumes.

**Exercise 9 – Startup.** `docker compose up -d` succeeds, yet clients keep getting HTTP 503 for 20 seconds. What does this tell you about what `up` verifies? What mechanism should be added?

**Exercise 10 – Concurrent migrations.** Two runners simultaneously call `docker compose run --rm api ./app migrate`. Does `--rm` protect the DB? What operational strategy is required?

**Exercise 11 – Different projects.** Two terminals share the same source checkout, yet one uses `-p prod` and the other uses `-p test`. If you run `down` in the second terminal, which set of service containers is affected?

**Exercise 12 – Flags.** Explain the difference between `up --force-recreate`, `up --no-recreate`, and `restart` when service configuration has changed.

**Exercise 13 – One-off environment.** You run `docker compose run --rm -e LOG_LEVEL=debug api ./app check`. The main `api` service runs with `LOG_LEVEL=info`. Does the main service's value change after the job?

**Exercise 14 – Diagnosis.** After `restart`, the system still throws `Permission denied` when writing to a named volume. Why is restarting not a solution? What should you check?

### Suggested Answers

1. `up`: it creates and starts service containers when the project has none yet. `start` has no existing containers to start.
2. No. `restart` does not recreate with the new environment. Check `docker compose config` and run `up -d api`; add build/pull if needed.
3. `stop/start/restart` normally preserve container IDs; `up` can recreate when config/image changes, in which case the ID changes.
4. `run` creates a separate one-off container and does not publish service ports by default; the `echo` command also has no HTTP server listening. `--service-ports` if truly needed could conflict with the host port already in use.
5. `exec`, because it runs inside the existing container itself and reads that container's writable layer. `run` has a different writable layer.
6. Files on a named volume typically remain after `--rm`; they could be lost if the volume is deleted, the wrong volume/project is targeted, or the command itself deleted the file.
7. No. `pull` does not change an existing container's image; after pulling, use `up -d api` so Compose applies the new image and verify the image ID/digest.
8. `stop/start` keep the container and writable layer; `down/up` remove/create containers so ID/layer change. Named volumes are typically preserved unless `-v` or a separate remove command is used.
9. `up` confirms Compose deployment/process startup, not business readiness. Use meaningful healthchecks, `up --wait` where appropriate, and readiness/smoke tests via the real access path.
10. No. `--rm` only cleans up the one-off container. Locking, idempotency, backups, and single-execution coordination per release are needed.
11. It affects the `test` project matching the command, not `prod`, assuming project config and scope match what was stated. Check `docker compose ls`/`ps` before cleaning up.
12. `--force-recreate` forces creating new containers; `--no-recreate` keeps existing containers even if config changed; `restart` stops/starts old containers without applying the new model.
13. No. `-e` on `run` only overrides the one-off container's environment. To change the main service, update its config and recreate.
14. Data permissions belong to the filesystem/volume and do not change on process restart. Check UID/GID, owner/mode/ACLs, read-only mounts, SELinux, and rootless/user namespaces.

## References

- [Docker CLI – docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): create/recreate/start, attach/detach, and deployment flags.
- [Docker CLI – docker compose start](https://docs.docker.com/reference/cli/docker/compose/start/): starting already-created service containers.
- [Docker CLI – docker compose restart](https://docs.docker.com/reference/cli/docker/compose/restart/): restarting and limitations with configuration changes.
- [Docker CLI – docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off commands, ports, and options.
- [Docker CLI – docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): running processes inside a running container.
- [Docker CLI – docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): cleaning up project resources and volume scope.
- [Docker Docs – Control startup/shutdown order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` and healthcheck.
- [Docker Docs – Using Compose in production](https://docs.docker.com/compose/how-tos/production/): managing configuration, changes, and service operations.

## Conclusion

The four Compose commands are not interchangeable:

- **`up`** reads the model and ensures service containers are created, running, and can be **recreated** when configuration/image changes.
- **`start`** starts **existing containers** after a stop, without creating new ones or applying new configuration.
- **`restart`** stops/starts **existing containers**, without updating image/environment from a new Compose definition.
- **`run`** creates a **one-off container** to execute a command; it does not publish service ports by default, yet can still access the same networks/volumes and modify persistent data.

In real operations, start with `docker compose config`, `ps`, and `logs`; choose `up` for deployments or updates, `start` when simply reopening old containers, `restart` once you have verified a process needs restarting, and `run --rm` for controlled one-time jobs. Also distinguish `exec`, `stop`, and `down` so you never delete the wrong containers or volumes.
