# Distinguishing `run` (Creating One-Off Containers) from `exec` (Running Inside Existing Containers)

> **Chapter:** CLI and Lifecycle  
> **Module:** DEVOPS_DOCKER_COMPOSE — Declaring and operating multi-container stacks with services, networks, volumes, environment variables, dependencies, and healthchecks.

In a Docker Compose environment, a development team often needs to open a shell, run migrations, execute tests, or inspect application configuration. Two similar-looking commands — `docker compose run` and `docker compose exec` — actually affect **two different lifecycles**:

- **`run` creates a new container** from a service configuration to execute a task, typically used for jobs with a clear start and end.
- **`exec` spawns a new process inside an already running container**, leaving the main process and current container identity intact.

Confusing the two commands can lead to migrations running against the wrong database, temporary files disappearing when a one-off container is removed, host port conflicts, or debug commands failing because the main container has stopped. This lesson helps you choose the right command and verify behavior rather than relying on service names.

## 1. Objectives and Prerequisites

After this lesson, you will be able to:

1. Distinguish a **service**, the **main container created by `up`**, a **one-off container created by `run`**, and a **process launched by `exec`**.
2. Predict each command's effect on images, environment, networks, volumes, host ports, dependencies, and main process state.
3. Correctly use `--rm`, `--no-deps`, `--service-ports`, `-T`, `-e`, `-u`, `-w`, and `--index`.
4. Practice observing hostnames/container IDs and prove that a named volume can be shared by two containers.
5. Choose among `up`, `run`, and `exec` when running tests, migrations, app debugging, administrative tasks, or CI integration.

**Prerequisites:** Working Docker Engine or Docker Desktop with Docker Compose V2 installed. Check:

```bash
docker compose version
docker version
```

`docker version` must display both **Client** and **Server**. The first run of the examples may require internet access to pull `alpine:3.20`.

## 2. Lifecycle Diagram: `up`, `run`, and `exec`

Suppose a project has an `api` service:

```text
compose.yaml
   |
   +-- docker compose up -d api
   |       |
   |       +-- Container A of service api
   |               +-- PID 1: main application, long-running
   |               +-- Networks / volumes / host ports per service
   |
   +-- docker compose exec api COMMAND
   |       |
   |       +-- COMMAND runs as a new process inside Container A
   |           (PID 1 and Container A are not replaced)
   |
   +-- docker compose run --rm api COMMAND
           |
           +-- New Container B (one-off) from api configuration
                   +-- PID 1: COMMAND
                   +-- Networks / volumes per service
                   +-- Does not publish host ports by default
                   +-- COMMAND finishes -> Container B is removed due to --rm
```

| Criterion | `docker compose run SERVICE COMMAND` | `docker compose exec SERVICE COMMAND` |
|---|---|---|
| Target | **New container** for this run | **Running container** of the service |
| Precondition | Main container not required; needs Docker daemon and available image | Must have an active running service container |
| Process | `COMMAND` overrides service command **for the one-off container** | Starts a **new process**, without replacing PID 1 / original command |
| Environment/mounts/network | Taken from service configuration upon creating new container; some values can be overridden | Uses existing environment, filesystem, mounts/network of the running container |
| Host ports | Does not auto-publish ports in `ports` | Creates no new host ports; only uses existing mappings |
| Dependencies | Can start dependent services; `--no-deps` skips them | Does not automatically start dependencies |
| When `COMMAND` exits | One-off container stops; can auto-remove with `--rm` | Added process exits; main container keeps running if PID 1 stays alive |
| Typical use | Tests, migrations, CLI jobs, one-time tasks | Debug shell, inspecting state and files in a running app |

**Key distinction:** `exec` does not “replace the command” of a service. It creates an **additional** process inside an existing container. `run` does not automatically “enter” the container created by `up` just because you type the same service name.

### 2.1. Service Is Not Synonymous with Container Name

Example:

```yaml
services:
  api:
    image: alpine:3.20
    command: ["sleep", "3600"]
```

`api` is the **service name**. Compose can generate a container name like `project-api-1`; the actual container ID and name depend on the project, replica, and creation instance. `docker compose exec api ...` finds an active container belonging to the `api` service. `docker compose run api ...` reads the same service configuration yet creates a **different container**.

Therefore, when debugging, use `docker compose ps` or `docker compose ps -q api` to identify the current container rather than guessing names.

## 3. `run`: Create a One-Off Container from Service Configuration

Syntax:

```text
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

Example for service `api`:

```bash
docker compose run --rm api sh -c 'echo "Starting a task"; exit 0'
```

Compose uses the service's image and applicable settings, creates a new container, and runs the specified command. `COMMAND` passed after the service name overrides the `command` declared in Compose **for the one-off run**, while the service's `entrypoint` still applies unless overridden via `--entrypoint`. That is why some images reject arbitrary commands when their entrypoint is a script with specific logic.

If no `COMMAND` is passed, the one-off container uses the service's `command`. When that command runs a continuous server, `docker compose run api` can also run indefinitely. “One-off” refers to **how the container is created and used**, not a guarantee that the command finishes quickly.

### 3.1. Important Options for `run`

| Option | Effect | Example Usage |
|---|---|---|
| `--rm` | Removes the one-off container upon exit, even if the service has a restart policy | Short jobs, migrations, tests |
| `--no-deps` | Does not start dependent containers | Checking config when DB/cache are unneeded |
| `-T` or `--no-tty` | Disables pseudo-TTY allocation | Scripts, CI, pipes |
| `-e KEY=value` | Sets an environment variable for the new container | Increasing job log level |
| `-u USER` | Runs under the specified user/UID | Debugging file access permissions |
| `-w DIR` | Sets working directory in the new container | Running scripts with relative paths |
| `--entrypoint EXEC` | Overrides entrypoint for the one-off container | Running a binary instead of the image init script |
| `--service-ports` | Publishes all host ports of the service | One-off needing access from host |
| `-p HOST:CONTAINER` | Publishes a specific host port | Assigning a different port to avoid collision |
| `-d` | Runs detached, returning container ID | Background task to monitor/clean separately |

### 3.2. Why Doesn't `run` Publish Ports by Default?

Suppose a service declares:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
```

If `docker compose up -d web` already bound host port `18080`, a new container trying to bind that same port would cause a conflict. Thus `docker compose run --rm web COMMAND` **does not automatically publish** these host ports. When truly needed, use:

```bash
docker compose run --service-ports web COMMAND
```

or specify a custom mapping:

```bash
docker compose run -p 127.0.0.1:18081:80 web COMMAND
```

`COMMAND` in these two lines is merely a **placeholder illustrating syntax** and must be replaced with a valid command for the image. `run --service-ports` can still fail if the host port is already occupied. For tests/migrations that do not open an HTTP server, publishing ports is usually **unnecessary**.

### 3.3. `run` Can Start Dependencies

Example of an API depending on a database:

```yaml
services:
  api:
    image: example/api:1.0
    depends_on:
      db:
        condition: service_healthy
  db:
    image: postgres:16
    # Dependency illustration only; DB/healthcheck setup omitted
```

When running `docker compose run api ...`, Compose can start dependent services according to project configuration. If the command does not need them and you want to avoid starting DB/cache:

```bash
docker compose run --rm --no-deps api sh -c 'echo "Skipping dependencies"'
```

Image name `example/api:1.0` is illustrative only. This YAML snippet **is not a complete runnable PostgreSQL stack**. `--no-deps` does not supply a mock DB; the command will still fail if it requires a real database connection. With `depends_on.condition: service_healthy`, the dependency must have a proper healthcheck, though a passing healthcheck does not mean every business capability is ready.

### 3.4. `--rm` Only Removes the One-Off Container

Suppose a service has named volume `app_data:/data`. A command:

```bash
docker compose run --rm api sh -c 'echo "finished" >> /data/task.log'
```

if permitted to write, leaves `/data/task.log` **inside the volume**, even after the one-off container is removed. Data written to the container's own writable layer (outside volumes/bind mounts) is normally lost with the container.

`--rm` does not delete images, volumes, databases, files on bind mounts, or changes sent to an external API. **Do not treat `run --rm` as a zero-impact sandbox for data.** Migrations or cache flushes can affect the same database serving the application.

## 4. `exec`: Spawn a Process Inside a Running Container

Syntax:

```text
docker compose exec [OPTIONS] SERVICE COMMAND [ARGS...]
```

Example:

```bash
docker compose up -d api
docker compose exec api sh
```

The first command starts the service. The second opens a shell **inside the existing container** if the image includes `sh`. When you type `exit` to leave the shell, the main container continues running as long as PID 1 stays alive.

**`exec` does not pull images, create new containers, or replace CMD/ENTRYPOINT**, nor does it apply edits from `compose.yaml` to a previously created container. It lets you inspect and act inside the filesystem/network namespace **of the running container**.

### 4.1. Interactive Mode and Running in CI

`docker compose exec` defaults to interactive mode and allocates a TTY, suited for opening a shell:

```bash
docker compose exec api sh
```

In pipelines or scripts without an interactive terminal, use:

```bash
docker compose exec -T api sh -c 'echo "Checking inside container"'
```

`-T` disables pseudo-TTY; it does not stop the container and does not change the service command. When interactive input also needs disabling, Compose supports `--interactive=false` in applicable versions. Avoid interactive prompts in CI unless input is fed explicitly.

### 4.2. Common Options for `exec`

| Option | Effect |
|---|---|
| `-T` | Disables TTY for automation |
| `-e KEY=value` | Sets a variable **for the exec process**, without altering PID 1's environment |
| `-u USER` | Chooses user/UID for the new process |
| `-w DIR` | Chooses working directory for the new process |
| `--index N` | Selects the Nth replica of a scaled service |
| `-d` | Runs the command inside the container in the background |

Example:

```bash
docker compose exec -T -u 0 api id
```

`-u 0` runs `id` with UID 0 inside the container, and should only be used for specific administrative purposes. It does not change the default user of the container/image.

When scaled:

```bash
docker compose ps
docker compose exec --index 2 api sh
```

The second command only works **when the service actually has replica 2**. Choosing the right replica matters because each replica's writable layer, process state, and in-memory data can differ.

### 4.3. An `exec` Session Cannot Outlive the Container

`exec` spawns an additional process. It does not replace PID 1, does not alter `Config.Cmd`/`Config.Entrypoint`, and does not restart automatically if the container restarts. If PID 1 terminates, the `exec` process tied to that container cannot continue as an independent service.

A long-running worker or scheduler must be modeled as a **separate service** with its own command, restart policy, and healthcheck/monitoring. Do not rely on manual `docker compose exec -d` calls to create long-lived operational components.

## 5. Reproducible Lab: Same Service, Two Different Containers

Create a dedicated directory, e.g., `compose-run-exec-lab`, and a `compose.yaml` file:

```yaml
name: compose-run-exec-lab

services:
  app:
    image: alpine:3.20
    command: ["sleep", "3600"]
    environment:
      APP_MODE: "training"
    volumes:
      - lab_data:/data
    networks:
      - lab_net
    healthcheck:
      test: ["CMD-SHELL", "test -d /data"]
      interval: 10s
      timeout: 3s
      retries: 3

networks:
  lab_net: {}

volumes:
  lab_data: {}
```

Service `app` keeps the main container running via `sleep 3600` for convenient observation; the Alpine image includes `sh`, `hostname`, and `cat`. Both the main container and one-off containers can use the same named volume `lab_data`. The healthcheck only verifies that the `/data` mount directory exists and **does not represent the readiness of a real API or database**.

### Step 1 — Validate Config and Start the Service

```bash
docker compose config --quiet
docker compose up -d app
docker compose ps
docker compose ps -q app
```

`docker compose ps -q app` returns the main container's ID. Save this ID for comparison; if the image is not cached yet, `up` can pull it from the registry. After more than an hour, `sleep` may finish and you would need `docker compose up -d app` to restart it before `exec`.

### Step 2 — `exec` Inside the Main Container

```bash
docker compose exec -T app hostname
docker compose exec -T app sh -c 'echo from-exec >> /data/events.log'
docker compose exec -T app cat /data/events.log
```

Expected: `hostname` shows the main container's identity; `cat` prints `from-exec`. After these commands, the ID from `docker compose ps -q app` **remains unchanged**, because only new processes were spawned inside the same container.

### Step 3 — `run` in a One-Off Container

```bash
docker compose run --rm -T app hostname
docker compose run --rm -T app sh -c 'echo from-run >> /data/events.log'
docker compose exec -T app cat /data/events.log
```

Expected:

1. `hostname` from `run` differs from `exec`'s hostname in this example (with no shared hostname configured), because `run` created a different container.
2. The one-off container disappears after the command exits due to `--rm`.
3. `/data/events.log` now contains both `from-exec` and `from-run`: even though they were two distinct containers, both mounted the project's named volume.

You have just proved **separate container identity/lifecycle** alongside **shared mounted data**. If you write a file outside the volume, changes to the writable layer stay isolated in the container that performed the write.

### Step 4 — Compare Environment Variables

```bash
docker compose exec -T app printenv APP_MODE
docker compose run --rm -T app printenv APP_MODE
```

Both are expected to print `training`. If you later edit `APP_MODE` in Compose without recreating the main container, a new `run` can see the new value while `exec` into the old container still uses the creation-time configuration. This difference stems from **when the container was created**.

### Step 5 — Clean Up Lab Resources

```bash
docker compose down
```

By default, `down` stops/removes project containers and networks, but **does not automatically delete the named volume `lab_data`**. If you run the lab again, `events.log` data may still exist, demonstrating that volumes have their own lifecycle. Only delete volumes when you are certain the data can be discarded; on PostgreSQL stacks, do not run `down --volumes` casually.

## 6. Data, Networks, and Configuration: What Is Shared?

### 6.1. Writable Layer vs. Named Volume

A **container writable layer** holds file modifications private to that container: `exec` processes modify the running container's writable layer; `run` processes modify the one-off container's writable layer. The two writable layers **do not sync automatically** even when sharing the same image.

A **named volume/bind mount** is storage mounted outside the writable layer: both main and one-off containers can read/write to it. For example, if a backup command in `run --rm` writes `/tmp/backup.sql` while `/tmp` is unmounted, the backup file can be lost when the one-off container is removed. Write to a mount or export data properly and verify the file is readable.

For databases, the distinction is even clearer: running a new migration container with `run` can still connect to the **exact production database** via network and credentials. Deleting the migration container does not undo schema or data changes.

### 6.2. Networks and Host Ports

A one-off container joins networks per the service configuration, so it can still reach `db:5432` over the Compose network if the dependency is up and permissions allow; publishing ports to the host is unnecessary for container-to-container communication.

`exec` uses the existing container's network namespace. It does not add port mappings to a running container. To change `ports`, edit Compose and use an appropriate recreation workflow (typically `docker compose up -d`), after weighing the impact on active connections.

### 6.3. Environment and Secrets

- `run -e KEY=value` sets variables for the new one-off container without changing the main container's variables.
- `exec -e KEY=value` sets variables for **the `exec` command**, without updating PID 1's or the image's environment.
- Both can access secret mounts, volumes, and networks per the respective container's configuration/privileges.
- If `environment`, `secrets`, or mounts were just edited in YAML without recreating the old container, `exec` still sees the existing configuration rather than auto-updating.

Do not pass real passwords/tokens on the command line of shared terminals or CI logs. Use secret stores or the stack's authorized secrets mechanism.

## 7. Choosing `run` or `exec` in Real-World Scenarios

### 7.1. Database Migrations

Example of a Python app with a `manage.py` script inside the image:

```bash
docker compose run --rm api python manage.py migrate
```

`run` creates a new container using `api`'s config and can access the system's **same database**. In environments with critical data, consider deployment timing, migration locks, backups, and compatibility between the new schema and the running API. `--rm` only removes the migration container; it does not roll back data.

### 7.2. Debugging a Running Service

```bash
docker compose ps -a
docker compose logs --tail=100 api
docker compose exec -T api sh -c 'pwd; ls -la'
```

`exec` fits when you want to inspect the exact filesystem/environment of the active API container. If the image lacks a shell (some minimal images), use an available executable, logs, or other debugging tools. If the service has `exited`, you cannot `exec` into a stopped container; first analyze logs, exit code, and dependencies, and consider `run` for diagnostic tasks that do not need the server process.

### 7.3. Integration Testing in CI

Example pipeline with a `test` service packaging test scripts:

```bash
docker compose up -d db
docker compose run --rm -T test sh -c './run-tests.sh'
```

This example assumes the script exists in the image and `db` is validly configured. `-T` avoids terminal errors in CI; `--rm` cleans up the test container afterward. Runners should use isolated test projects/databases because test containers can modify databases or volumes even when removed.

**Readiness note:** `up -d db` does not guarantee the DB accepts connections yet. Use healthchecks/`depends_on.condition: service_healthy` or appropriate wait logic before executing tests. A failing job returns a non-zero exit code; CI should let that exit code determine pass/fail.

### 7.4. Production Administration and Persistent Data

`exec` can directly alter a container serving live traffic. `run` can spawn a second instance concurrently reading/writing databases, volumes, queues, or external services. **Both can affect live systems.** Run administrative commands only after verifying project/context, DB endpoints, backup state, change authorization, and business rollback options.

Avoid using `exec -d` to deploy a long-lived worker: when the container restarts, the `exec` process is not recreated automatically. Declare a dedicated worker service in Compose with appropriate `command`, healthcheck, and restart policy.

## 8. Diagnosing Typical Issues

| Symptom | Common Cause | Resolution |
|---|---|---|
| `service "api" is not running` on `exec` | Never started, PID 1 exited, container crashed/restarting | `docker compose ps -a`, `docker compose logs api`; run `up` only when appropriate |
| `exec: "bash": executable file not found` | Image only has `sh` or has no shell | Pick an executable actually present in the image |
| `run` creates a different container even though service is running | Expected behavior of `run` | Use `exec` if the goal is entering the existing container |
| Temp file vanished after `run --rm` | File written to one-off writable layer was deleted | Write to a volume/bind mount and verify the path |
| Database changed even after `run --rm` finished | DB/volume lives outside the container | Back up, account for migrations and business rollback |
| `run --service-ports` reports port occupied | `up` or another process already published host port | Do not publish when unneeded; or change `-p` |
| `run` starts DB/cache unexpectedly | Service has dependencies | Check `depends_on`; use `--no-deps` if the task does not need them |
| `exec` sees old variables after YAML edit | Container not recreated yet | Check `docker compose config`; update/recreate with `up -d` when appropriate |
| `exec` TTY error in CI | No interactive terminal | Add `-T` |
| `exec sh -c '...'` behaves unexpectedly | Host shell or container shell quotes parsed differently than expected | Check arguments and escaping; use an explicit script when complex |
| `exec -d` command disappears after restart | Exec process is not restarted with container | Create a dedicated service/job managing its own lifecycle |
| Acted on wrong replica | Service has multiple containers | `docker compose ps` and `exec --index N` |

### Decision Flow for Choosing an Approach

```text
Need to work with a service?
  |
  +-- Want to inspect/adjust a running container's state?
  |       |
  |       +-- Container running? -- Yes --> docker compose exec SERVICE COMMAND
  |       |                       |
  |       |                       +-- No --> ps -a / logs first, fix startup error
  |
  +-- Want to run a separate task (test, migration, one-off shell)?
          |
          +-- docker compose run --rm [-T] SERVICE COMMAND
          +-- Check dependencies, shared data, and permissions
          +-- Publish ports only when truly needed
```

To expand diagnostics, use:

```bash
docker compose config --quiet
docker compose ps -a
docker compose logs --tail=100
docker compose images
```

These commands separate configuration errors, stopped container issues, images, and runtime errors. Do not use `exec` to “rescue” a dead PID 1; it cannot exist independently of the container lifecycle.

## 9. Further Comparison of Lifecycle Management Commands

| Command | Effect |
|---|---|
| `docker compose up -d` | Creates/starts services, can recreate containers when configuration or images change |
| `docker compose start` | Only starts previously created containers that are currently stopped |
| `docker compose stop` | Stops containers while keeping them so they can be started again |
| `docker compose restart` | Restarts current containers; does not apply all new Compose edits like environment variables |
| `docker compose run --rm SERVICE COMMAND` | Creates a one-off container, runs the task, deletes container when done |
| `docker compose exec SERVICE COMMAND` | Spawns an additional process inside a running service container |
| `docker compose down` | Stops/removes containers and project networks; named volumes kept by default |

In shared environments, project-level commands like `up`/`down` can affect multiple services. Always verify directory, project name, and Docker context before acting; use dedicated projects for experiments to avoid affecting other stacks.

## 10. Checklist and Self-Check Questions

- [ ] I know which service and what state its containers are in (`docker compose ps -a`).
- [ ] Do I need a **new container** for a job (`run`) or a **process inside a running container** (`exec`)?
- [ ] With `run`, I considered `--rm`, dependencies, and host ports.
- [ ] With `exec`, the container is running, the executable exists, and the right replica is selected.
- [ ] In CI, I use `-T` when no TTY is needed and handle job exit codes.
- [ ] I understand writable layers differ from volumes/bind mounts/databases; I do not treat `--rm` as undoing all changes.
- [ ] I know existing containers do not auto-adopt `compose.yaml` edits without recreation.
- [ ] I know how to inspect `ps`, `logs`, `config` and properly clean up lab resources.

**Self-Check Questions**

1. `docker compose up -d api` is already running. Why does `docker compose run --rm api python manage.py migrate` not run **inside the serving API container**?
2. If `api` has `exited`, does `exec` work? Which step should come before running diagnostic commands?
3. Why can `run --rm` still modify PostgreSQL data even after the one-off container disappears?
4. Why can `run --service-ports` cause a port conflict while `run` does not publish by default?
5. Why might `exec` into an old container still show an old `APP_MODE` after the Compose file was edited?
6. Why should `-T` be added to `docker compose exec` and `docker compose run` in CI scripts?
7. Should a background worker that runs continuously and handles stop signals be a separate Compose service or a manual `exec -d` command? Why?

## Official References

- [Docker Compose CLI — run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Compose CLI — exec](https://docs.docker.com/reference/cli/docker/compose/exec/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Compose CLI — start](https://docs.docker.com/reference/cli/docker/compose/start/)
- [Docker Compose CLI — down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Compose — FAQ: up, run, start](https://docs.docker.com/compose/support-and-feedback/faq/)
- [Docker Compose — Startup order, depends_on and healthchecks](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Engine CLI — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/)
- [Compose file reference — services](https://docs.docker.com/reference/compose-file/services/)

**Core takeaway:** `run` creates a **new container** to run a task; `exec` spawns a **new process** inside a **running container**. When choosing, identify which container is being used, where data resides, and which lifecycle ends when the command completes.
