# Reading Service Status with ps, ls, and Related Container Information

When a Docker Compose stack encounters an issue, the first question is usually: **"Which services are running, which have stopped, and which project do they belong to?"** However, the three statements "the container still exists," "the process is running," and "the application is serving business traffic normally" **are not synonymous**. A container can be `running` yet `unhealthy`; a job can be in the `exited` state with exit code `0` and have actually succeeded; or you might see no containers at all because you are using the wrong Docker context or Compose project.

Docker Compose provides two basic observability commands with different scopes: **`docker compose ps`** to view **containers/services within a single project**, and **`docker compose ls`** to view **Compose projects on the current Docker daemon**. When deeper investigation is needed, combine them with `docker ps`, `docker inspect`, `docker compose logs`, and related container metadata such as ID, exit code, healthcheck, ports, networks, mounts, and labels.

This lesson belongs to the **Observability and Diagnostics** chapter in the **DEVOPS_DOCKER_COMPOSE** module. The goal is to build a workflow for observing a multi-container stack with services, networks, volumes, environment variables, healthchecks, and dependencies; practice on a lab with a **running API**, a **successfully completed job**, and an **intentionally failing job**; and derive the right way to read status when standing up reproducible development or integration-testing environments.

> **Scope:** The examples use Docker Compose V2 and Docker Engine running Linux containers. Displayed output may vary slightly by Compose version, operating system, and observation timing. The commands in this lesson are practical instructions; in this STEP 4, no Docker runtime is actually executed.

## 1. Observation Map: Project, Service, and Container

A Compose file describes **services**, while Docker Engine operates the actual **containers**. A Compose project can contain multiple services, and each service can have multiple replicas. If containers have been removed, the definitions in `compose.yaml` remain, but there are no containers left for `ps` to observe.

```text
                 Docker context / Docker daemon
                              │
                    docker compose ls
                              │
              ┌───────────────┴────────────────┐
              ▼                                ▼
        Project observe-lab              Project another-lab
              │
        docker compose ps
              │
      ┌───────┼─────────────┐
      ▼       ▼             ▼
   service  service      service
     api      task        faulty
      │       │             │
      ▼       ▼             ▼
 container  container     container
  running    exited 0      exited 23
      │       │             │
      └───────┴─────────────┘
              │
         docker inspect
    state, health, exit code,
   labels, networks, mounts...
```

| Question | Command to Use First | Scope |
| --- | --- | --- |
| Which Compose projects exist on the connected daemon? | `docker compose ls` | Multiple projects |
| Does a stopped project still have containers? | `docker compose ls --all` then `docker compose ps -a` | Projects and stopped containers |
| Which containers currently exist for service `api`? | `docker compose -p ... -f ... ps -a api` | One service in one project |
| Only want to view running containers of the project? | `docker compose ps` | Current project |
| Why did a container exit? | `docker compose ps -a`, `docker inspect`, `docker compose logs` | Individual container |
| Are there non-Compose containers on the same daemon? | `docker ps -a` | Entire daemon |
| Which project/service does a container belong to? | `docker inspect` labels or `docker ps --filter label=...` | Container metadata |
| Is the application truly ready to serve? | Healthcheck plus business-level requests | Requires internal/network checks, not just `ps` |

**Principle:** Start from **Docker context → Compose project → service → container → application**. If you jump straight into the logs of an old container name, you may end up investigating the wrong environment, replica, or a container that has already been recreated.

## 2. What Does `docker compose ps` Answer?

Common syntax:

```bash
docker compose ps
docker compose ps -a
docker compose ps api
```

`docker compose ps` lists the containers belonging to the **currently selected Compose project**; by default, it typically displays running containers. `-a` or `--all` expands the list to stopped containers, including completed jobs and failed containers. The `api` argument restricts the list to that service.

Common columns in table mode include:

| Column/Attribute | Meaning | Notes |
| --- | --- | --- |
| `NAME` | Container name managed by Compose | Can change after recreate; avoid hard-coding the name as a durable identifier. |
| `IMAGE` | Actual image used to create the container | May differ from a tag just edited in YAML if not yet recreated. |
| `COMMAND` | Main command the container was created to run | May be truncated; insufficient to see all running processes. |
| `SERVICE` | Service name in the Compose model | A single service can have multiple replica containers. |
| `CREATED` | Time since the container was created | Not the time the application started serving requests. |
| `STATUS` | E.g., `Up`, `Up (healthy)`, `Exited (0)` | Engine/health state; not the result of business tests. |
| `PORTS` | Host ↔ container mapping if published | Does not show all internal connections or actual firewall permissions. |

Column names, widths, and additional details can vary across CLI versions. Do not write CI scripts by slicing table output by character position; when machine-readable output is needed, prefer **`--format json`** and verify the schema of the version in use.

### `ps` Is Not the List of Declared Services

Suppose a file defines `api`, `task`, and `faulty`, where only `api` is running, `task` has finished, and `faulty` has not been created. `docker compose ps` may show only `api`; `docker compose ps -a` may show `api` and `task`; **it will not show `faulty` if no container has ever been created for it**.

To view service names in the Compose model, use:

```bash
docker compose config --services
```

This command reads the **service configuration**, not an inventory of live containers. A definition in the model does not prove the service was selected to run, is healthy, or even has its image pulled. For services with `profiles`, selection also depends on active profiles and the target of `up`/`run`; distinguish configuration from runtime.

### Useful Diagnostic Options

```bash
# Both running and stopped containers
docker compose ps --all

# Get IDs instead of a table
docker compose ps -q api
docker compose ps -a -q task

# View service names that have containers in the result scope
docker compose ps --services

# Filter by status if supported by the CLI
docker compose ps -a --status exited

# Script-processable format
docker compose ps -a --format json

# Do not truncate long values in the table, when supported by the version
docker compose ps -a --no-trunc
```

`-q` is commonly used to pass container IDs into deeper inspection commands. For exited jobs, remember to use **`-a -q`** so you do not get an empty string and conclude the container "disappeared." `--services` only displays service names from the observed results, not the replica count; if you need to count actual containers, use container IDs or JSON.

## 3. `docker compose ls` Answers Project-Level Questions

`docker compose ls` is not a shorthand for `ps`. It lists the **Compose projects** that Docker Compose can recognize on the **current Docker daemon**, typically along with the project name, aggregated status, and associated configuration files if metadata is available.

```bash
docker compose ls
docker compose ls --all
docker compose ls --format json
```

| Command | What Do You See? | Use Case |
| --- | --- | --- |
| `docker compose ls` | Active projects as recognized by the Compose CLI | Know which stacks currently exist on the daemon. |
| `docker compose ls --all` | Expanded to show projects with stopped containers when still recognized | Find projects that "disappeared from the running list." |
| `docker compose ls --format json` | Structured project metadata depending on CLI version | Generate CI reports or inventory multiple projects. |
| `docker compose ps -a` | **Containers** belonging to a specific project | Identify which services are running/exited. |

If a project has been brought down with `docker compose down` and its containers/networks have been removed, it will typically **no longer appear in `ls`**, even if an old named volume still resides on the daemon. That is why `ls` is not an inventory tool for **all volumes** or every Compose file on disk.

Conversely, `docker compose ls --all` can locate a project whose containers are all stopped but not yet removed. Project-level aggregated status **does not** tell you which API failed, which replica is unhealthy, or which job exited with code `0`; the next step is selecting the right `-p`/`-f` and running `ps -a`.

**Specifically:** Both `ls` and `ps` depend on the Docker context/daemon. If the CLI points to a different daemon, output may look "empty" even though the stack is still running on the original daemon. Do not infer from the absence of a project that data has been deleted.

## 4. Lab Setup: Having `healthy`, `Exited (0)`, and `Exited (23)`

We will create a dedicated Compose project named `observe-lab`. Three services:

1. `api`: A continuously running Python HTTP server with a healthcheck; uses a named volume to observe mounts.
2. `task`: A one-off command that prints a marker and **exits successfully** with exit code `0`.
3. `faulty`: A one-off command that **exits with an error** using exit code `23`; uses the `fault` profile so it does not run automatically in the baseline.

The lab needs no Dockerfile, database, or secrets. Only `api` publishes port `127.0.0.1:18086` for checks from the host itself. If this host port is already in use, change it **in the Compose file and all related check commands**; do not use `network_mode: host` to "fix" a port bind error.

### Step 1 — Create `compose.yaml`

In a new practice directory, save this exact content:

```yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_MODE: diagnostics
    command:
      - python
      - -u
      - -c
      - |
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import socket

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                ok = self.path == "/health"
                body = b"ok\n" if ok else b"not-found\n"
                self.send_response(200 if ok else 404)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        print("API_READY hostname=" + socket.gethostname(), flush=True)
        ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18086:8000"
    volumes:
      - type: volume
        source: scratch_data
        target: /data
    networks:
      - app_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  task:
    image: alpine:3.20
    command: ["sh", "-c", "echo TASK_COMPLETE; exit 0"]
    restart: "no"
    networks:
      - app_net

  faulty:
    image: alpine:3.20
    profiles: ["fault"]
    command: ["sh", "-c", "echo FAIL_ON_PURPOSE >&2; exit 23"]
    restart: "no"
    networks:
      - app_net

networks:
  app_net: {}

volumes:
  scratch_data: {}
```

Explanation:

- `api` runs a Python process serving `GET /health` and does not exit normally. `APP_MODE` is a demo variable, not a secret.
- `task` **intentionally exits with code 0**. Not every `exited` container should be treated as an incident; for one-off jobs, `Exited (0)` is normally a successful outcome.
- `faulty` **intentionally exits with code 23**, distinct from an out-of-memory crash or `SIGKILL`. It only runs when targeted directly or when the `fault` profile is enabled.
- `scratch_data` is a named volume to demonstrate `Mounts` information; it holds no critical data in the lab. Volumes may persist after a normal `down`.
- The healthcheck on `api` only confirms that the server returns `200` on `/health`; it **does not verify business logic** or database connectivity (this lab has no DB).
- `127.0.0.1` restricts port publishing to loopback on the host running Docker; when using Docker Desktop or a remote daemon, how the CLI machine accesses it depends on the platform's networking and the selected endpoint.

### Step 2 — Check Context and Model Before Running

```bash
docker context show
docker info --format '{{.Name}}'
docker compose version
docker compose -p observe-lab -f compose.yaml config --quiet
docker compose -p observe-lab -f compose.yaml config --services
```

`docker context show` shows the selected context; `docker info` shows the responding daemon. A context or daemon name that sounds like "dev" **is not absolute proof** that it is a safe environment; in work involving real data, verify the approved endpoint before running write/delete commands.

`docker compose config --quiet` verifies that Compose can parse the configuration. `config --services` lists services in the configuration model; do not confuse it with the list of created containers. A service under a profile can appear in the configuration output even if it has never run.

### Step 3 — Start the Baseline

```bash
docker compose -p observe-lab -f compose.yaml up -d
docker compose -p observe-lab -f compose.yaml ps
docker compose -p observe-lab -f compose.yaml ps -a
docker compose ls
```

Expected output, after processes have had time to start:

| Service | Default `ps` | `ps -a` | Explanation |
| --- | --- | --- | --- |
| `api` | Usually present, `Up`; later can become `healthy` | Present | HTTP server stays running; healthcheck transitions from `starting` to `healthy`. |
| `task` | Usually absent because it exits quickly | Present, usually `Exited (0)` | Job completed; not a crashed application. |
| `faulty` | Absent | Absent | Service was not selected because the `fault` profile is not enabled. |

`api` status may still show `health: starting` if you check too early. `task` might appear in `ps` at the exact moment before it exits; therefore, to draw conclusions, inspect `ps -a` and, when needed, re-read after a reasonable interval. **Do not evaluate tests based on row order, container names, or a single instantaneous snapshot.**

You can test:

```bash
curl -i http://127.0.0.1:18086/health
docker compose -p observe-lab -f compose.yaml port api 8000
```

Expect HTTP `200` with body `ok`. `docker compose port api 8000` reports the published host port for container port `8000` in the project, if the mapping is active. The `port` command supplements the `PORTS` column of `ps`; it does not itself verify that the application is actually listening or returning valid content.

## 5. Reading the `ps` Table: Exact Status of Each Service

### Expanding to Exited Containers

```bash
docker compose -p observe-lab -f compose.yaml ps -a
docker compose -p observe-lab -f compose.yaml ps -a task
docker compose -p observe-lab -f compose.yaml logs --tail=20 task
```

The `task` job printed `TASK_COMPLETE` and exited with code `0`. This means **the main process ended successfully by exit code convention**, not that the entire application passed all business tests. If this were a real migration, you would still need to verify the schema and data after the job ran.

For a long-running service, `running` only proves the main PID is alive; it could be deadlocked or returning HTTP 503. When `healthcheck` reports `healthy`, you can only assert that **the specific probe** passed. For instance, a healthcheck that only calls `/health` will not detect another endpoint returning bad data.

### Using `--status` to Narrow Scope

With a Compose CLI that supports it:

```bash
docker compose -p observe-lab -f compose.yaml ps -a --status running
docker compose -p observe-lab -f compose.yaml ps -a --status exited
```

Common Engine states include `created`, `running`, `restarting`, `paused`, `exited`, `dead`, and several transitional states. **`unhealthy` is not an Engine lifecycle state like `exited`**; it is a health status while the container is running. To check healthy/unhealthy, look at the status column with health text or `docker inspect .State.Health`.

If your CLI version does not support this exact option, check `docker compose ps --help` and use `ps -a --format json` combined with filtering on structured data; do not assume every version shares the same filters.

### A Service with Multiple Replicas

In another project, if `api` is scaled to three replicas:

```bash
docker compose ps -a api
docker compose ps -a -q api
```

You may get **three container IDs** for the same service name. `docker compose ps --services` still lists only the name `api` by service, not three replica rows. Distinguish **service definition**, **container/replica**, **running replica count**, and **healthy replica count**. Do not scale the current lab while it still has the fixed host port mapping `127.0.0.1:18086:8000`: replicas would contend for the same host port. To scale, remove the fixed backend mapping or place an appropriate gateway/load balancer in front.

## 6. Creating a Failing Container to Read the Exact Exit Code

We already have `task` in `Exited(0)`. Now create the `faulty` container, which belongs to the `fault` profile, by **explicitly targeting** the service:

```bash
docker compose -p observe-lab -f compose.yaml up -d faulty
docker compose -p observe-lab -f compose.yaml ps -a
docker compose -p observe-lab -f compose.yaml logs --tail=30 faulty
```

With Docker Compose V2 supporting explicit targeting of profiled services, `up -d faulty` is allowed to select `faulty` even without passing `--profile fault`. It **does not automatically enable every service in the same profile**. In the lab, `faulty` prints `FAIL_ON_PURPOSE` to stderr and exits `23`, so `ps -a` is expected to show `Exited (23)`.

Comparison:

| Container | Expected Status | Meaning |
| --- | --- | --- |
| `api` | `Up (healthy)` after warm-up | Process is running and the HTTP probe succeeds. |
| `task` | `Exited (0)` | Job completed normally. |
| `faulty` | `Exited (23)` | Process exited with an error code intentionally produced by the program. |

To inspect it individually:

```bash
docker compose -p observe-lab -f compose.yaml ps -a faulty
docker compose -p observe-lab -f compose.yaml ps -a -q faulty
```

**A non-zero exit code is a signal, not a complete diagnosis.** Code `137` is often associated with `SIGKILL` and may stem from OOM or other causes; code `143` is often associated with `SIGTERM`. Do not infer solely from an exit code whether the root cause is definitely memory or a graceful shutdown timeout. Inspect logs, `OOMKilled`, and timestamps/events.

### If `ps` Does Not Show the Failing Container

Three common possibilities:

1. You omitted `-a`, so `exited` containers are filtered out of the default view.
2. `up -d faulty` failed to create the container due to an image error, configuration error, or wrong project.
3. The container was removed via `rm`, `down`, or created under a different project/daemon.

Verify `docker context show`, project name `-p observe-lab`, `ps -a`, and `logs` before concluding the failure did not happen.

## 7. `docker compose ls` Before and After Stopping a Project

While `api` is still running:

```bash
docker compose ls
docker compose ls --all
docker compose ls --format json
```

Project `observe-lab` should appear in the active projects list. The status column may summarize container states within the project, but you still need `ps -a` to see which specific service failed.

Now stop only the `api` service (this is an isolated lab):

```bash
docker compose -p observe-lab -f compose.yaml stop api
docker compose -p observe-lab -f compose.yaml ps
docker compose -p observe-lab -f compose.yaml ps -a
docker compose ls
docker compose ls --all
```

At this point `api` is stopped, and `task` and `faulty` have also exited, yet **the containers still exist**. Default `docker compose ls` may no longer list the project as an active project; `docker compose ls --all` is the right place to find projects whose containers are stopped. Only `ps -a` on the right project reveals each individual container.

Restart `api`:

```bash
docker compose -p observe-lab -f compose.yaml start api
docker compose -p observe-lab -f compose.yaml ps -a
```

`start` starts an existing container using the configuration stored on that container; it **does not automatically apply new YAML changes**. If you changed the image, mounts, environment, or command in the file, use `up` so Compose reconciles/recreates according to the effective configuration.

At the end of the lab, after inspecting all states, `down` will be used to remove containers and networks. At that point `ls --all` will typically no longer find the project, even though named volumes may remain on the Docker daemon.

## 8. When `ps` Is Not Enough: Inspecting the Right Container with `docker inspect`

`docker compose ps` is a summary layer; `docker inspect` lets you read Engine state and configuration recorded on **a specific container**. First retrieve the container ID:

```bash
docker compose -p observe-lab -f compose.yaml ps -a -q api
docker compose -p observe-lab -f compose.yaml ps -a -q task
docker compose -p observe-lab -f compose.yaml ps -a -q faulty
```

In the following examples, **replace `CONTAINER_ID` with the actual ID** returned by one of the commands above. Do not run the literal string `CONTAINER_ID`.

### 8.1. Viewing State, Exit Code, and Restart Count

```bash
docker inspect CONTAINER_ID \
  --format 'name={{.Name}} status={{.State.Status}} running={{.State.Running}} exit={{.State.ExitCode}} restarts={{.RestartCount}}'
```

Interpretation:

- `.State.Status`: Lifecycle state such as `running` or `exited`.
- `.State.Running`: Boolean indicating whether the container process is running according to the Engine.
- `.State.ExitCode`: Most recent exit code of the main process; for a **running** container, this value is not the pass code of a business test.
- `.RestartCount`: Number of times Docker Engine has restarted the container according to Engine records. It is not "how many times someone ran `docker compose up`," nor is it a measure of system readiness.

To check kill reasons further:

```bash
docker inspect CONTAINER_ID \
  --format 'exit={{.State.ExitCode}} oomKilled={{.State.OOMKilled}} error={{.State.Error}}'
```

`OOMKilled=true` is useful evidence when suspecting memory exhaustion; combine it with resource limits, events, and logs to understand the full cause. `State.Error` can be empty even when the application failed, because application errors normally appear in stderr/logs rather than Engine startup error metadata.

### 8.2. Reading Health Status and Healthcheck History

For the `api` container with a `healthcheck`:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}'
```

`healthy`, `unhealthy`, and `starting` are common healthcheck statuses. In containers **with no healthcheck declared**, `.State.Health` may be absent; the expression with an `else` branch avoids errors when reading a missing field.

To investigate why a healthcheck failed:

```bash
docker inspect CONTAINER_ID \
  --format '{{if .State.Health}}{{json .State.Health.Log}}{{end}}'
```

Healthcheck log entries can show the command, exit code, execution timestamps, and recent output. **Do not post raw logs/inspect output to public channels**: healthcheck commands or outputs can sometimes expose internal endpoints, secret paths, or application details.

**Do not confuse:** `.State.Health.Status=healthy` only means the healthcheck succeeded; it does not guarantee real requests through a reverse proxy or database queries with the right account will succeed. A container with `State.Status=running` and `State.Health.Status=unhealthy` still has its main PID alive.

### 8.3. Reading Labels to Identify Project and Service

Compose attaches metadata labels to containers. Two particularly useful labels are:

- `com.docker.compose.project`: The Compose project name.
- `com.docker.compose.service`: The service name the container belongs to.

Read the labels:

```bash
docker inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.project"}}'

docker inspect CONTAINER_ID \
  --format '{{index .Config.Labels "com.docker.compose.service"}}'
```

For the lab's API, expect `observe-lab` and `api`, respectively. For `task` or `faulty`, the service value will differ. Other Compose labels may indicate container-number, config hash, or internal metadata; **do not write automation that depends on every internal label remaining fixed across all CLI versions**.

Labels help verify whether a container truly belongs to the expected project/service, especially when multiple projects contain a service with the same name `api` on one daemon.

### 8.4. Reading Image, Restart Policy, Networks, and Mounts

```bash
docker inspect CONTAINER_ID \
  --format 'image={{.Config.Image}} restart={{.HostConfig.RestartPolicy.Name}}'

docker inspect CONTAINER_ID \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect CONTAINER_ID \
  --format '{{json .Mounts}}'
```

`.Config.Image` shows the image at the time the container was created; if you just edited the tag in `compose.yaml` without recreating, it may still reflect the old image. `.HostConfig.RestartPolicy.Name` is the Docker Engine policy on the container. `.NetworkSettings.Networks` shows networks and addresses within Docker Engine scope; `.Mounts` shows mount type, source, destination, and permissions.

In the lab, the API has a mount logically named `scratch_data`, typically created by Compose as the actual named volume `observe-lab_scratch_data`. Inspect the volume:

```bash
docker volume inspect observe-lab_scratch_data
```

Do not assume the `Mountpoint` path from Docker Engine is a host directory you can edit directly; with Docker Desktop, volume data may reside inside a VM. When you need to read/back up data, use an appropriate container or controlled backup tool rather than manipulating the daemon's internal directories directly.

### 8.5. When Full JSON Is Needed and What Not to Print

```bash
docker inspect CONTAINER_ID
```

This command can return a large amount of data, including network details, mounts, and **stored container environment variables**. In environments with secrets, avoid printing or copying the entire output into CI logs or tickets. Prefer `--format` to extract only needed fields and mask sensitive values. `docker compose config` can also contain interpolated environment values; the effective configuration is not a public-by-default document.

## 9. How Does `docker ps` Differ from `docker compose ps`?

`docker ps` is a **Docker Engine** command that inventories containers across the **current daemon**, not limited to a Compose project. It can see:

- Containers created by Compose project `observe-lab`.
- Containers from other Compose projects.
- Containers created directly with `docker run` or by other tools on the same Docker Engine.

```bash
docker ps
docker ps -a
```

Meanwhile:

```bash
docker compose -p observe-lab -f compose.yaml ps -a
```

views only containers belonging to **project `observe-lab`** within Compose's scope. When multiple stacks share one daemon, using plain `docker ps -a` can introduce noise and cause you to modify the wrong container. Filter by labels:

```bash
docker ps -a \
  --filter "label=com.docker.compose.project=observe-lab"

docker ps -a \
  --filter "label=com.docker.compose.project=observe-lab" \
  --filter "label=com.docker.compose.service=api"
```

The first command retrieves the project's containers; the second restricts to `api`. Labels are useful even when you no longer remember the exact Compose file directory, though you must still confirm the right Docker context and ownership before any change or deletion.

### `docker compose ls` Does Not Replace `docker ps -a`

`docker compose ls` only groups resources **recognized as Compose projects**. It is not a list of every container, process, or image on the daemon. Conversely, `docker ps -a` does not itself explain the full service structure, profiles, secrets, or how Compose files were merged. To understand "where this container belongs," use **labels** and compare against the right Compose project.

## 10. JSON Output for Scripting, CI Reports, and Inventory

When automation is needed, use JSON instead of whitespace-splitting table output:

```bash
docker compose -p observe-lab -f compose.yaml ps -a --format json
docker compose ls --all --format json
```

Depending on the Compose version, `ps --format json` may represent each container as an object with fields such as project, service, name, state, health, exit code, and port publishers; `ls --format json` contains project metadata. **Exact shape and JSON grouping must be verified on the CLI version in use.** Do not assume every version prints an identical JSON array or JSON Lines without testing the parser.

In Bash CI, a simple script:

```bash
set -eu

docker compose -p observe-lab -f compose.yaml config --quiet
docker compose -p observe-lab -f compose.yaml ps -a --format json
docker compose ls --all --format json
```

This is only **evidence collection**, not status assertions. For accurate CI checks, the script must parse the JSON against a verified schema, check expected container counts, state/health/exit codes, and return a non-zero exit code if unmet. Do not mark a job green merely because `ps` or `ls` returned exit code `0`: those commands can succeed while listing **a failed container**.

### Why You Should Not Rely on Default Container Names

Compose can name containers based on project, service, and replica index, but naming conventions can change by CLI, version, or custom configuration. When a container is recreated, **the container ID is definitely a new object**; if you keep an old ID in a script, `docker inspect` will inspect a container that no longer exists.

In automation, prefer fetching IDs dynamically with `docker compose ps -a -q SERVICE` or filtering by labels, and add a guard verifying the result matches the expected count. When scaling to multiple replicas, a service has multiple IDs; never grab the first ID and claim it represents the whole service.

## 11. Using Status and Logs to Distinguish Operational Errors from Application Errors

`ps` and `inspect` tell you **what state** a container is in; `logs` helps explain **what led to that state**:

```bash
docker compose -p observe-lab -f compose.yaml logs --tail=50 api
docker compose -p observe-lab -f compose.yaml logs --tail=50 task
docker compose -p observe-lab -f compose.yaml logs --tail=50 faulty
```

| Observation | Initial Interpretation | Next Step |
| --- | --- | --- |
| `api Up (healthy)` | Process is running and health endpoint passes | Test `curl /health` or run business tests through the proper entrypoint. |
| `api Up (unhealthy)` | PID is still running; healthcheck repeatedly fails | Inspect health log, app logs, internal port, dependencies. |
| `task Exited (0)` | One-off task completed normally | Verify expected output/side effects; do not restart needlessly. |
| `faulty Exited (23)` | Programmatically simulated error | Check stderr, command, exit code. |
| `Restarting` | Docker Engine is attempting restarts per policy | Check exit code, RestartCount, and recurring errors. |
| `Created` but not running | Container was created but start failed or was not called | Check start errors and runtime configuration. |
| Service missing from `ps -a` | No container yet or looking at the wrong project/daemon | Check `config --services`, `-p`, `-f`, profiles, and Docker context. |

### Healthcheck Differs from Liveness and Business Logic

An application can return `GET /health` 200 even when its database is unreachable. Docker still reports `healthy`, yet the order-creation flow fails. A sound observability workflow is therefore layered:

```text
Container exists?     → compose ps -a / docker inspect
Process running?      → State.Status / Running
Healthcheck passing?  → State.Health.Status / Health.Log
Service reachable?    → port / DNS / HTTP / TCP probe
Business flow correct?→ request + database/queue state readback
```

Write meaningful healthchecks, but do not turn them into data-writing transactions every few seconds. For stacks with a database or queue, healthchecks should reflect appropriate readiness, and integration tests should separately verify business flows with side effects.

## 12. State Transitions and Container Lifecycle During Restart, Recreate, and Down

Operational commands affect observed results differently:

| Action | Typical Impact on Container | What Will You See? |
| --- | --- | --- |
| `docker compose stop api` | Stops current container without removing it | Default `ps` may hide it; `ps -a` shows `Exited`. |
| `docker compose start api` | Starts the stopped container again | Container ID usually stays the same; state returns to `running`. |
| `docker compose restart api` | Stops then starts current container | Does not reload new YAML/env; healthcheck must warm up again. |
| `docker compose up -d api` | Converges service config; may recreate if config/image changed | ID may change if the container is recreated. |
| `docker compose up -d --force-recreate api` | Forces container recreation | New ID; data only in the old writable layer is not carried over automatically. |
| `docker compose rm task` | Removes stopped container of the specified service | `task` no longer appears in `ps -a`. |
| `docker compose down` | Stops and removes project containers/networks | `ps -a` has no project containers; `ls` typically drops the project. |
| `docker compose down --volumes` | In addition to `down`, removes certain managed volumes | **Can delete persistent data**; do not use to "clean up observation state." |

After completing the lab checks, run:

```bash
docker compose -p observe-lab -f compose.yaml down
docker compose ls --all
docker volume inspect observe-lab_scratch_data
```

With a lab that keeps project/volume names unchanged, the named volume `observe-lab_scratch_data` typically persists after a normal `down`. Do not interpret `docker compose ls --all` no longer listing the project as meaning volume data was deleted. If you want to clean up test volumes, verify the **exact Docker daemon, project, volume name, and authorization for data loss** before running removal commands.

**Do not use `docker system prune` or `docker volume prune` to solve "project missing from ls."** Those commands are daemon-wide and can affect resources of other projects.

## 13. Troubleshooting Matrix for Reading Compose Status

| Symptom | Possible Cause | Diagnostic Action |
| --- | --- | --- |
| `docker compose ls` does not show expected stack | Wrong Docker context or project stopped/down | `docker context show`, `ls --all`, check the right daemon. |
| `docker compose ps` is empty while `config --services` lists services | Containers not created, stopped, or profile-gated services not run | `ps -a`, intentional `up` if permitted. |
| `ps` misses a job that just ran | Job `exited` and is hidden by default | `docker compose ps -a task`, logs, and exit code. |
| `ps -a` shows `Exited (0)` but CI fails | Job exited cleanly yet business assertion failed | Read output and inspect actual data; do not treat exit code 0 as complete proof. |
| `ps -a` shows `Exited (23)` | Application/script intentionally returned an error | Logs and inspect `State.ExitCode`; locate the failing command. |
| `api running` yet HTTP is unreachable | App bound only to loopback in container, wrong port mapping, or network/firewall | `docker compose port`, logs, URL, and bind address. |
| `api running` yet `unhealthy` | Wrong health endpoint, timeout, failing dependency, or still in start period | `inspect .State.Health.Log` and app logs; do not assume Engine will auto-restart. |
| Container name in docs does not exist | Container recreated, name changed, or different project | Use `ps -a -q SERVICE` to obtain the new ID. |
| `docker ps -a` shows unfamiliar containers | Daemon-wide list, not just the Compose project | Filter by label `com.docker.compose.project`. |
| Two services named `api` across two stacks | Same service name, different projects | Check `-p`, `com.docker.compose.project` label, and Docker context. |
| `docker compose ps --services` shows one name despite three replicas | Option returns service names, not container count | `ps -a -q api` and inspect container numbers. |
| `ls --all` omits project after `down` yet volume remains | Container/project resources removed, named volume persists | `docker volume inspect` on the right project volume. |
| `ps -a --format json` fails to parse as script expects | CLI version/JSON shape differs from assumption | Inspect actual output and write schema-aware parser; avoid manual table parsing. |
| `OOMKilled=false` yet container exited nonzero | Application error, signal, or other cause | Logs, exit code, `State.Error`, timestamps, and events. |
| `docker compose restart` done but env is still old | Restart does not recreate container from edited YAML | `docker compose config` and controlled `up -d` to apply changes. |
| Volume/port in `ps` differs from edited file | Current container was created from an older model | Compare `docker compose config` with `docker inspect` of the live container. |
| `ps` shows no error yet app still does not serve | `ps` only queries Engine state, not a business test | Call the endpoint through a real client path, verify readiness and data. |

### Ordered Troubleshooting Workflow

```bash
# 1. Confirm you are looking at the right Docker daemon.
docker context show
docker compose ls --all

# 2. Confirm the right file/project and valid Compose model.
docker compose -p observe-lab -f compose.yaml config --quiet

# 3. View stopped containers too, then narrow down by service.
docker compose -p observe-lab -f compose.yaml ps -a
docker compose -p observe-lab -f compose.yaml ps -a api

# 4. Inspect logs of the service under investigation.
docker compose -p observe-lab -f compose.yaml logs --tail=80 api

# 5. Get the ID to inspect state/health/mounts/networks.
docker compose -p observe-lab -f compose.yaml ps -a -q api
```

Do not start by deleting containers or volumes. **Observe first, identify the exact target, and then choose a remediation step.** In environments with databases, queues, and secrets, the wrong project/daemon can cause data loss or touch a live system.

## 14. Using Observation in CI Without Turning "Good Status" into a False Conclusion

For integration tests, a minimal check sequence:

1. **Verify the dedicated test daemon and project.** Do not use a production Docker context; the project name must be unique enough not to collide with another stack on the same daemon.
2. **Read the effective configuration:** `docker compose -p ... -f ... config --quiet` before creating containers.
3. **Start expected services:** `docker compose up -d`; if readiness is needed, wait for healthchecks using a bounded-timeout mechanism rather than a fixed sleep alone.
4. **Record actual containers:** `ps -a --format json`, count per service, verify state/health/exit codes.
5. **Run business tests:** call the API through the gateway or run a one-off tester, verifying responses and stored data. Do not check `ps` alone.
6. **Collect logs and state on failure:** include `exited` containers to read exit codes; do not put secrets into artifacts.
7. **Scope-appropriate cleanup:** use the job's project name; keep or remove test volumes per policy, never prune the entire daemon.

Example **information collection** (not full assertions):

```bash
docker compose -p observe-lab -f compose.yaml config --quiet
docker compose -p observe-lab -f compose.yaml up -d
docker compose -p observe-lab -f compose.yaml ps -a --format json
docker compose -p observe-lab -f compose.yaml logs --tail=50 api
```

`up -d` can return exit code `0` before healthchecks finish. `ps` can return exit code `0` even if `task` exited and a `faulty` container failed. CI tests need explicit assertions for **daemon services running/healthy**, **one-off jobs exiting 0**, and **correct business flow**; each type has distinct pass criteria.

A common pattern is **fail-closed**: if the expected container ID is not found, replica counts mismatch, health status is not reached within the deadline, or a job exit code differs from expectations, CI must fail and preserve evidence—while still avoiding printing environment variables and secrets into public logs.

### Observing Multiple Replicas at Scale

When an API is scaled, `docker compose ps -a api` may return multiple containers in different states: two `healthy`, one `restarting` or `unhealthy`. **Aggregated status in `ls` lacks the granularity** to decide the whole backend is ready.

In CI, count existing containers, running containers, and healthy containers separately, and test the real endpoint clients hit. A gateway might still route traffic to a failing replica if upstream discovery has not updated. End-to-end results matter more than merely seeing all containers listed in `ps`.

## 15. Checklist and Self-Check Questions

- [ ] Distinguish **`docker compose ps`** (containers/services of one project) from **`docker compose ls`** (Compose projects on the daemon).
- [ ] Know that **`docker ps`** inspects the entire daemon, not automatically scoped to a Compose project.
- [ ] When missing failed containers or finished jobs, remember to use `docker compose ps -a`.
- [ ] Understand that `docker compose config --services` shows configured service definitions, not running containers.
- [ ] Know that `running`, `exited`, and `restarting` states differ from `starting`/`healthy`/`unhealthy` health statuses.
- [ ] Do not treat an `Exited (0)` job as a failure merely because the container is no longer running.
- [ ] Do not treat `healthy` as proof that every business flow works.
- [ ] Know how to use `ps -a -q SERVICE` to get the exact ID of a stopped container.
- [ ] Can read `State.Status`, `State.ExitCode`, `State.OOMKilled`, `RestartCount`, and `State.Health.Status` via `docker inspect`.
- [ ] Know how to use `com.docker.compose.project` and `com.docker.compose.service` labels to verify container ownership.
- [ ] Can inspect `.Mounts`, `.NetworkSettings.Networks`, `.Config.Image`, and restart policy on an actual container.
- [ ] Distinguish `docker compose port` (mapping) from actual HTTP or TCP probes.
- [ ] Recognize that `docker compose ls --all` is not guaranteed to list leftover named volumes after `down`.
- [ ] When scripting CI, prefer `--format json` and verify the actual schema rather than parsing table columns.
- [ ] Do not run `down --volumes`/`prune` to work around observation issues without verifying which resources are safe to delete.

**Question 1:** `docker compose ps` does not show `task`, while `docker compose ps -a` shows `Exited (0)`. Does that mean `task` failed? **No.** That is typically the normal completion of a one-off job; check output and any expected business side effects.

**Question 2:** `docker compose ls` does not show project `observe-lab` after all containers stopped, even though you did not run `down`. What should you check next? **Run `docker compose ls --all` and `docker compose -p observe-lab -f compose.yaml ps -a`**, and also confirm the Docker context.

**Question 3:** Why does `docker compose config --services` list `faulty`, whereas `docker compose ps -a` omits it on the baseline startup? **Because `faulty` is only a definition in the file, belongs to an optional profile, and has not been instantiated as a container.**

**Question 4:** `api` shows `Up (healthy)`, yet an order-placement request returns `503`. Is that a contradiction? **No.** The healthcheck may only test HTTP `/health` without verifying the database, permissions, or business logic.

**Question 5:** You want to know whether a container truly belongs to project `observe-lab`. What should you inspect? **The `com.docker.compose.project` and `com.docker.compose.service` labels** via `docker inspect` or `docker ps` filters.

**Question 6:** Container `faulty` reports `Exited (23)`. Can you conclude it was an OOM? **No.** The lab intentionally exits with code `23`; in real cases check logs, `OOMKilled`, exit code, and Engine events.

**Question 7:** `docker compose down` removed the containers, yet `docker volume inspect observe-lab_scratch_data` still returns info. Is that abnormal? **No.** Named volumes normally persist across default `down`; container lifecycle and data lifecycle are separate layers.

**Question 8:** Why should CI not determine success solely from exit code `0` of `docker compose ps`? **Because the listing command can succeed even when containers inside are `exited` or `unhealthy`.** CI must parse state, health, and exit codes, and run business tests.

**Conclusion:** To read Docker Compose status accurately, start with **`docker compose ls` to locate projects**, then use **`docker compose ps -a` to inspect each container**, and **`docker inspect` to verify state, health, exit code, labels, networks, and mounts**. `docker ps` adds a daemon-wide view; logs and HTTP/SQL probes provide root-cause and business evidence. Separating these layers helps detect unstarted services, completed jobs, failed containers, or wrong Docker contexts without deleting resources or equating a "healthy container" with a "working application."
