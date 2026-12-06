# Running One-Off Commands with run vs. Existing Containers with exec

An engineering team needs to run a database migration before upgrading an API. One person runs `docker compose exec api python migrate.py`, while another runs `docker compose run --rm api python migrate.py`. Both commands look similar because they both run Python **with the `api` service configuration**, yet they are not equivalent: **`exec` starts an additional process inside a running service container; `run` creates a new container to perform a one-off task**.

This difference directly affects **environment variables, the executing image, filesystems, named volumes, networking, dependencies, published ports, main process state, logs, exit codes, and cleanup**. Choosing the wrong one can cause an administrative command to run against an older app version, miss files created in the main container's writable layer, contend on database writes, or accidentally open extra ports.

This lesson belongs to the **Compose Operations** chapter in `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Its content ties together Docker Engine, Dockerfile/BuildKit, images, container lifecycle, networking, volumes, resource limits, healthchecks, security, and troubleshooting. The goal is to **know when to choose `docker compose run`, when to choose `docker compose exec`, and verify that operations affect only authorized resources**.

## 1. Mental Model: Where Does the Command Execute?

Suppose Compose defines an `api` service already running an HTTP container.

```mermaid
flowchart TD
    CLI["Docker Compose CLI"] --> CHOICE{"Intent"}
    CHOICE -->|"exec api COMMAND"| RUNNING["Running api container"]
    RUNNING --> PROC["Spawn additional process COMMAND in same container"]
    CHOICE -->|"run api COMMAND"| NEW["Create new one-off container from api config"]
    NEW --> JOB["COMMAND runs as main process of one-off"]
    RUNNING --> SHARED["Can share named volumes / networks"]
    NEW --> SHARED
```

**`docker compose exec SERVICE COMMAND`:**

- Locates a **running service container** belonging to the selected Compose project.
- Starts an additional process inside that container.
- Shares the currently visible filesystem, mounts, network namespace, and current container resources.
- Does not create a new container and does not restart PID 1 simply because `exec` ran.
- Cannot normally execute if there is no running container for the service.

**`docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]`:**

- Creates a **new one-off container** based on the service configuration and available image.
- Runs the specified command in place of the service's default `command`; **`ENTRYPOINT` remains active** unless overridden.
- Has its own writable layer, own container ID, and own lifecycle/exit code.
- Can operate **even when the main service container has not been started**.
- Can use the service's declared volumes and networks, so shared data can still be impacted.
- **Does not publish the service's `ports:` by default**, unlike containers started via `up` in typical setups.

### Quick Comparison

| Criterion | `docker compose run` | `docker compose exec` |
| --- | --- | --- |
| Execution target | **New one-off container** | **Existing, running service container** |
| Needs `up` beforehand? | Not necessarily | **Yes**, or service already running |
| Writable layer | Fresh, isolated | Current container's writable layer |
| Attached named volumes | Can reattach per service config | Uses current mounts |
| Networking | Attaches per service config; DNS/aliases have special rules | Uses current namespace/network |
| `ports:` | Not published by default | Creates no new mapping; keeps existing mappings |
| Service `command` | Can be overridden by one-off command | PID 1 unchanged; only adds a process |
| `ENTRYPOINT` | Remains active unless `--entrypoint` is used | Does not re-run ENTRYPOINT |
| Command termination | One-off can stop; use `--rm` to remove | Exec process exits; main container can keep running |
| CI usage | Independent jobs, controlled test/lint/migration | Diagnosing a running instance |
| Can affect production data? | **Yes**, via volumes/networks/secrets | **Yes**, directly inside the live instance |

**Selection rule:** if your goal is to **run an independent task** with its own lifecycle, prefer `run`. If your goal is to **observe or act inside the exact running instance**, use `exec`. For risky data-modifying actions, permissions, consistency, and backups must still be evaluated regardless of which you choose.

## 2. Services, Containers, and Projects in Compose

A Compose service is a **definition** of how to create containers, not the unique name of an existing container.

Example:

```yaml
services:
  api:
    image: alpine:3.21
    command: ["sleep", "3600"]
```

After:

```bash
docker compose up -d api
```

Compose creates a container belonging to the project and service `api`. If you run:

```bash
docker compose exec api sh
```

Compose picks an eligible running container and runs a shell inside it. Conversely:

```bash
docker compose run --rm api sh
```

Compose initializes **another container** based on the `api` service definition. Both containers may share the same image and network, yet **do not share the same container ID**.

### Project Name Is the Identification Scope

When multiple Compose projects exist, the command:

```bash
docker compose -p demo-dev exec api sh
```

does not target the same object as:

```bash
docker compose -p demo-prod exec api sh
```

even if both projects exist and contain a service named `api`. Likewise, the **Compose file set** passed via `-f`, `COMPOSE_FILE`, CLI environment, and `--project-directory` determines which service configuration is used.

Before running critical tasks, explicitly verify:

```bash
docker context show
docker compose -f compose.yaml config --services
docker compose -f compose.yaml ps
```

`config --services` lists service names in the resolved Compose model without guaranteeing services are running. `ps` identifies instances, while `docker context show` avoids acting on the wrong local or remote Engine.

## 3. Basic Syntax of `run`

Syntax:

```text
docker compose run [OPTIONS] SERVICE [COMMAND] [ARGS...]
```

Example running a command that prints runtime info:

```bash
docker compose run --rm api sh -c 'id && pwd && env'
```

In this example:

1. Compose reads the `api` service config in the project.
2. Docker Engine creates a one-off container from the corresponding image.
3. `sh -c ...` overrides the service's default `command`.
4. The command executes inside the new container environment.
5. Once the command exits, `--rm` requests cleanup of the **one-off container**.

You cannot assume a command is safe merely because it runs once. If the service mounts a database volume or uses real credentials, the command can read or modify those resources.

### Running Without Passing a Command

```bash
docker compose run api
```

When no new command is supplied, the one-off uses the **default command** configured on the service/image per how Compose/Docker combine `command` and `entrypoint`. If the default command is a long-running web server, this is no longer a "short task" even though the command is named `run`.

Therefore, for migrations/tests/linting, specify the command and arguments explicitly, such as:

```bash
docker compose run --rm api python -m unittest
```

This command only works if the actual image includes Python and the corresponding test module; it is not a universal command for every image.

### ENTRYPOINT Does Not Automatically Disappear

Suppose an image defines:

```dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["serve"]
```

When you run:

```bash
docker compose run --rm api migrate
```

Docker can invoke the entrypoint with `migrate` as an argument, **without** skipping the entrypoint. If the entrypoint always starts a web server or runs heavy initialization, a one-off command may not behave as intended.

When permitted and the consequences are understood, you can override the entrypoint:

```bash
docker compose run --rm \
  --entrypoint /bin/sh \
  api -c 'echo one-off task'
```

This syntax illustrates an image containing `/bin/sh`. Never override an entrypoint casually if it sets permissions, certificates, configuration, or lifecycle handling needed by the tool.

## 4. Basic Syntax of `exec`

Syntax:

```text
docker compose exec [OPTIONS] SERVICE COMMAND [ARGS...]
```

Example:

```bash
docker compose exec api ps
```

This succeeds only if service `api` has a running container and the image includes the `ps` utility. Many minimal images omit shells, `ps`, `curl`, or `bash`; an `executable file not found` error **does not** mean Docker Engine is broken.

### Process Added, PID 1 Unchanged

```bash
docker compose exec api sh -c 'echo diagnostic'
```

Docker asks the running container to spawn an `sh` process. When that process finishes:

- The main container can keep running.
- The container's `ENTRYPOINT` and `command` do not re-run.
- There is no new one-off container to clean up.
- Data written by the command into the current writable layer can directly affect the main instance.

### `exec` Cannot Revive an Exited Container

If the service is not running:

```bash
docker compose exec api sh
```

Compose reports an error such as no running container or container not in an eligible state. To restart an **existing instance** or create one per Compose config, use the appropriate lifecycle operation:

```bash
docker compose up -d api
```

Only then:

```bash
docker compose exec api sh
```

Do not start a production service merely to debug if doing so could cause side effects; assess its condition and safe alternatives first.

## 5. `run` Overrides Command Without Changing the Service Definition

Suppose:

```yaml
services:
  worker:
    image: python:3.12-alpine
    command: ["python", "/app/worker.py"]
    environment:
      APP_ENV: production
    working_dir: /app
    volumes:
      - worker-data:/data

volumes:
  worker-data:
```

With a real image containing `/app/worker.py`, `docker compose up -d worker` starts the worker with its default command. When invoking:

```bash
docker compose run --rm worker python /app/migrate.py
```

the one-off can still inherit service properties such as:

- Image and ENTRYPOINT.
- Configured runtime environment, working directory, and user.
- Volume mounts and network attachments.
- Certain appropriate runtime options and resource limits.

However, the chosen **COMMAND** is the migration script, not the worker command. Nor does the one-off container **become** the long-lived service instance managed by `up`.

Meanwhile:

```bash
docker compose exec worker python /app/migrate.py
```

runs the migration inside the active worker instance, where PID 1 might simultaneously be processing jobs. Both commands may hit the same database, yet their task isolation and contention risks differ.

**Do not equate Compose service config with all runtime state:** `exec` sees the real container state created earlier, whereas `run` uses the service config resolved at the new invocation. If config or images changed without recreating the running service, the two commands can use **different versions or environment variables**.

## 6. Big Difference: Writable Layer vs. Named Volumes

A container can see:

```text
/app/config.ini      -> image content or writable layer
/tmp/runtime.txt     -> container's own writable layer
/data/records.txt    -> named volume mounted at /data
```

**`exec`** runs inside the active container. If it edits `/tmp/runtime.txt`, the main process and subsequent `exec` invocations in **the same container** will see the updated file.

**`run`** creates a one-off container with a different writable layer. If it writes `/tmp/runtime.txt`, the main container will not see that file automatically. Once the one-off is deleted, data residing only in the one-off's writable layer can be lost.

Conversely, if the service declares:

```yaml
volumes:
  - app-data:/data
```

both the main container and the one-off can mount **the same named volume** `app-data`. Files created under `/data` can be visible from both containers.

```mermaid
flowchart TD
    IMG["Shared image"] --> A["Service container (up)"]
    IMG --> B["One-off container (run)"]
    A --> WA["Writable layer A"]
    B --> WB["Writable layer B"]
    A --> V["Named volume app-data"]
    B --> V
    E["compose exec"] -->|"Spawns process in A"| A
```

This point is critical for migrations, imports, or batch jobs: **a one-off is a new container, which does not mean application data is isolated**. Named volumes, database servers, or external storage may still be shared.

### Notes on Concurrent Writes

Not every application permits two processes or two containers to write concurrently to the same data directory:

- A database engine may refuse to run two servers opening the same data directory simultaneously.
- A migration may require a business lock or halting writers.
- An import task can create duplicate records if re-run.
- A batch job sharing cache/temp files can overwrite the main process's data.

**Backups, locks, idempotency, and downtime/rollback plans** are required per the task's nature; picking `run --rm` does not automatically solve these issues.

## 7. Networking and Published Ports Differences

`docker compose run` creates the container with the service's network settings applied per Compose mechanics, yet **does not publish ports declared under `ports:` by default**.

Example:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18099:80"
```

Using:

```bash
docker compose up -d web
```

in typical configurations creates a `web` container with a published port from host `127.0.0.1:18099` to container `80`.

However:

```bash
docker compose run -d web
```

creates a one-off container and **does not automatically publish host port 18099**. This prevents conflicts while the main web service already holds that host port.

### When You Genuinely Need to Publish Ports for a One-Off

Allow publishing ports from the service configuration:

```bash
docker compose run --service-ports web
```

Or specify a dedicated host port:

```bash
docker compose run \
  -p 127.0.0.1:18100:80 \
  web
```

These are two **illustrative** options; do not run simultaneously against an already-occupied published port. In production, publishing ports for a one-off job is usually **unnecessary** and can inadvertently expose a debug service to the LAN/Internet.

### `exec` Adds No Port Mappings

```bash
docker compose exec web sh
```

runs a command in the existing `web` container. It **creates no new host port**; all port mappings remain as configured when the container was created. To change a service's published ports, update the Compose model and recreate the container via the appropriate workflow.

### One-Off DNS Aliases Also Need Distinction

A one-off joins Docker networks per the service config, yet should not be assumed to advertise the exact same **network aliases/service DNS names** as the main instance. Docker Compose provides the option:

```bash
docker compose run --use-aliases SERVICE COMMAND
```

when the service's aliases are needed for the one-off on the corresponding networks. This option can introduce duplicate name/endpoint resolution and cause clients to hit a temporary one-off instead of the main service. **Do not use `--use-aliases` for migrations or temporary jobs without an explicit requirement.**

## 8. Effects of `depends_on` and `--no-deps`

A one-off service may need a DB, cache, or queue configured in Compose as a dependency:

```yaml
services:
  task:
    image: example/task:1.0
    depends_on:
      - db

  db:
    image: postgres:17-alpine
```

This is an **illustrative model**, not a Compose set you can run verbatim: a database also needs credentials, storage, and policies.

When running:

```bash
docker compose run --rm task do-work
```

Compose can **start dependent services** per config if they are not already running before launching the one-off. With health-conditioned dependencies, readiness timing depends on Compose version/config and the healthcheck mechanism.

If the task is completely independent or you want to **avoid auto-starting dependencies**:

```bash
docker compose run --rm --no-deps task do-work
```

The `--no-deps` flag prevents Compose from automatically starting dependent services per command rules. It **does not** sever networking, remove mounts, strip credentials, block connections to already-running services, or restrict process privileges.

**Distinguish two needs:**

- "Don't automatically start a stopped DB" → consider `--no-deps`.
- "Must not be allowed to connect to the DB" → needs networking, ACLs, and application authorization; `--no-deps` **is not enough**.

An `exec` command has no role in creating new dependencies because it only spawns a process inside an existing container.

## 9. `--rm`: Cleans Up the One-Off, Not Shared Data

When using:

```bash
docker compose run --rm worker sh -c 'echo job completed'
```

Compose requests **removing the one-off container after the command exits**. This option prevents accumulating hundreds of `Exited` containers from small lint/test runs.

However:

- `--rm` **does not delete the service's named volumes**.
- `--rm` does not roll back changes to databases, object storage, or message queues.
- `--rm` does not guarantee wiping sensitive data written to external storage or host bind mounts.
- Dependency services started during `run` may remain running; do not infer `--rm` cleans up every component.
- Once the container is removed, the one-off's own metadata/logs may no longer be available for inspection.

For commands needing incident analysis, you can **omit `--rm`** and keep the container ID/name to inspect after exit. Doing so leaves behind resources that must be cleaned up intentionally.

### Cleaning Up a Named One-Off Explicitly

```bash
docker compose run \
  --name compose-ops-once \
  worker sh -c 'echo diagnostic task'
```

After the command finishes, if the container is retained:

```bash
docker container inspect compose-ops-once
docker logs compose-ops-once
docker rm compose-ops-once
```

**Do not run this example verbatim if the name already exists.** If the command succeeded yet the one-off was already deleted by another policy/flag, `inspect` will not find the object; check for this limitation before assuming an error.

## 10. Interactive TTY and STDIN: Use `-T` When Scripting in CI

Both `run` and `exec` can execute interactive commands. Example:

```bash
docker compose exec api sh
```

An interactive shell session uses a TTY for terminal interaction inside the container. However, CI pipelines lack a real terminal, causing errors like:

```text
the input device is not a TTY
```

### Disabling Pseudo-TTY

With `exec`:

```bash
docker compose exec -T api sh -c 'echo ok'
```

With `run`:

```bash
docker compose run --rm -T api sh -c 'echo ok'
```

`-T` means **disable pseudo-TTY allocation**. This is usually appropriate for CI/CD, shell pipelines, piping data via stdin, and whenever machine-readable output is needed.

### Passing Data Over STDIN

An example **without creating a source file on the host**:

```bash
printf 'first\nsecond\n' | \
  docker compose exec -T api sh -c 'cat > /data/import.txt'
```

The command writes a file to `/data/import.txt` in the running container. Ensure `/data` is the right mount and the data is demo data, as this performs a **real write** into service resources.

With a new one-off container:

```bash
printf 'hello\n' | \
  docker compose run --rm -T api cat
```

If the image includes `cat`, expected output is:

```text
hello
```

**Do not use a TTY for binary streams** if it can alter newlines, echoing, or encoding. For data imports, verify checksums, sizes, transactions, and read-only dry-runs where available.

### Interactive Shells Do Not Always Exist

`scratch`, distroless, or hardened runtime images may omit `/bin/sh`, `bash`, package managers, or `ps`. In those cases:

- Use administrative binaries intentionally included in the image.
- Use an approved debug image attached to the appropriate network.
- Use logs, metrics, and `docker inspect` from outside the container.
- Do not switch a production image to a tool-heavy base image just to work around a minor issue.

## 11. Overriding Environment, User, and Working Directory

Useful options when running short tasks or diagnostics:

```bash
docker compose run --rm \
  -e JOB_MODE=verify \
  -w /data \
  worker sh -c 'printf "%s %s\n" "$JOB_MODE" "$PWD"'
```

```bash
docker compose exec \
  -e DIAGNOSTIC=1 \
  -w /data \
  worker sh -c 'printf "%s %s\n" "$DIAGNOSTIC" "$PWD"'
```

Both examples assume the image has a shell and `/data` exists. Option syntax can vary by Compose version; cross-check `docker compose run --help` and `docker compose exec --help` if needed.

### Important Caveats

| Option | With `run` | With `exec` |
| --- | --- | --- |
| `-e` / `--env` | Overrides/adds env for the **one-off container** | Sets env for the **exec process**, does not alter PID 1's env |
| `-u` / `--user` | Selects user running the one-off | Selects user for the exec'd process |
| `-w` / `--workdir` | Sets working directory of the one-off | Sets working directory for the exec'd process |
| `-T` | Disables TTY for the one-off | Disables TTY for the exec'd process |
| `-d` / `--detach` | Runs the one-off in the background | Runs the exec process in the background where supported |
| `--rm` | Removes the one-off on exit | **Not applicable** since no new container is created |
| `--entrypoint` | Overrides entrypoint when creating the one-off | Not an equivalent option for `exec` |
| `--service-ports` | Publishes service ports for the one-off | Not applicable |

An environment variable set via `docker compose exec -e` exists only in the exec'd process and its child processes via process environment semantics. It **does not modify** the running container's environment configuration and cannot be used to permanently change runtime config.

### Execution Privileges

`-u 0` can run a command as root **inside the container** when permitted by the environment. Do not use privilege escalation as the default fix for `Permission denied`; distinguish UID/GID, mount ownership, user namespaces, SELinux, and host privileges. Administrative tasks should run under the least-privileged user capable of completing them.

## 12. Comparing with `docker run` and `docker exec`

Primitive Docker Engine commands share similarities yet have different scopes:

| Command | Target | Behavior |
| --- | --- | --- |
| `docker run IMAGE COMMAND` | Image | Creates a container from an image with specified runtime flags |
| `docker exec CONTAINER COMMAND` | Actual container ID/name | Spawns a process inside a running container |
| `docker compose run SERVICE COMMAND` | Compose service | Creates a one-off from service config |
| `docker compose exec SERVICE COMMAND` | Compose service | Selects a running service container and runs exec |

**Benefit of Compose:** avoids manually retyping every `--network`, `--volume`, `-e`, user, and resource flag, and avoids having to remember Compose-generated container names.

**Trade-off:** a service config with volumes, credentials, or privileged options grants those to the one-off as well. Never treat the operation as harmless just because Compose only takes a service name.

### Should You Use `docker exec` When Compose Has Multiple Replicas?

If you have the exact container ID:

```bash
docker exec CONTAINER_ID sh
```

targeting the exact object is helpful for investigation. With Compose, you can use the option to pick a replica index when a service is scaled:

```bash
docker compose exec --index 2 worker sh -c 'hostname'
```

This example only works when `worker` has a second running replica as supported by Compose. Do not assume `exec worker` acts simultaneously on **all replicas**; it normally targets one selected container (defaulting to the first replica if no index is specified).

## 13. Lab A: Comparing `run` vs. `exec` on the Same Service

This lab needs no application code or Dockerfile. It uses **Alpine** as a worker, **Nginx** as a web service to observe networks/ports, and a **named volume** to prove two different containers can still share data.

**Prerequisites:**

- Docker Engine or Docker Desktop supporting Linux containers and the Docker Compose plugin.
- Permission to pull `alpine:3.21` and `nginx:alpine`.
- A fresh directory dedicated to this lab, not conflicting with any running Compose project.
- Host port `18099` unused.
- Illustrated shell commands use Bash/sh; equivalent `docker compose` commands work in other terminals after adjusting pipe/quoting syntax.
- Do not use real system volumes or production databases for testing.

### 13.1. Create `compose.yaml`

```yaml
name: compose-run-exec-lab

services:
  worker:
    image: alpine:3.21
    working_dir: /data
    command:
      - sh
      - -c
      - "echo worker started; exec sleep 3600"
    environment:
      APP_ENV: lab
    volumes:
      - lab-data:/data
    networks:
      - labnet

  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18099:80"
    networks:
      - labnet

volumes:
  lab-data:

networks:
  labnet: {}
```

**Explanation:**

- `worker` defaults to running `sleep 3600` to keep the container alive for `exec` calls.
- `working_dir: /data` points to the named volume, where both one-offs and the service instance can view data.
- `web` uses the standard Nginx image with a host port mapping for the exercise.
- Both services share `labnet`, yet `run` does not publish `web.ports` by default.
- The Compose project name is fixed for the lab. If a project with that name already exists, rename it before running.

### 13.2. Validate Configuration Without Creating Containers

```bash
docker context show
docker compose version
docker compose config
docker compose config --services
```

Verify:

- Service names `worker` and `web`.
- Named volume `lab-data` and network `labnet`.
- Worker `working_dir`, `environment`, `command`.
- Web host port bound only to the Docker host loopback in typical setups.

`docker compose config` neither creates containers nor proves images can be pulled; it only validates the resolved Compose application model.

### 13.3. Run a One-Off Before Main `worker` Has Started

Before `up`, create a file using `run`:

```bash
docker compose run --rm worker \
  sh -c 'printf "written by run\n" > /data/from-run.txt; cat /data/from-run.txt'
```

Expected output:

```text
written by run
```

Why did this work?

1. Compose created a one-off container from the `worker` service.
2. It attached volume `lab-data` at `/data`.
3. `sh -c ...` replaced the `sleep 3600` command.
4. Once finished, `--rm` removed the one-off container.
5. The named volume persisted because it has an independent lifecycle.

Check service status:

```bash
docker compose ps
```

If `up` hasn't been called yet, no `worker` service container is running merely because the one-off ran. Because of `--rm`, the one-off was deleted and may not appear in the list.

### 13.4. Try `exec` When No Service Container Exists

While main `worker` is not started:

```bash
docker compose exec worker sh -c 'echo hello'
```

Expected to fail because **there is no running `worker` container** to exec into. This is an expected error in the lesson, not a reason to run data-deletion commands or alter the Docker daemon.

### 13.5. Start the Actual `worker` Service

```bash
docker compose up -d worker
docker compose ps
```

Inspect the main process:

```bash
docker compose exec worker sh -c 'ps'
```

Alpine images typically ship BusyBox's `ps`. If another tool or version displays differently, simply confirm `sleep 3600` is running and `docker compose exec` works.

### 13.6. Use `exec` to See Data Written by the One-Off

```bash
docker compose exec worker cat /data/from-run.txt
```

Expected output:

```text
written by run
```

This proves **the named volume is mounted into both containers**, not that the two containers share a writable layer.

Inspect environment:

```bash
docker compose exec worker sh -c 'printf "APP_ENV=%s\n" "$APP_ENV"'
```

Output:

```text
APP_ENV=lab
```

### 13.7. Write to `worker`'s Writable Layer via `exec`

```bash
docker compose exec worker \
  sh -c 'printf "only in running worker\n" > /tmp/worker-only.txt'
```

Read it back inside `worker`:

```bash
docker compose exec worker cat /tmp/worker-only.txt
```

Result:

```text
only in running worker
```

### 13.8. Use `run` to Try Reading `worker`'s `/tmp` File

```bash
docker compose run --rm worker \
  sh -c 'if [ -f /tmp/worker-only.txt ]; then echo "UNEXPECTED: file exists"; else echo "EXPECTED: file missing"; fi'
```

Expected output:

```text
EXPECTED: file missing
```

Because this is a **different one-off container** with its own writable layer, it does not inherit `/tmp/worker-only.txt` created via `exec` in the main worker's writable layer. Same image and same service config **do not mean sharing runtime-modified filesystems**.

### 13.9. One-Off and Worker Still Share the Volume

```bash
docker compose run --rm worker \
  sh -c 'printf "shared named volume\n" > /data/shared.txt'
```

```bash
docker compose exec worker cat /data/shared.txt
```

Expected output:

```text
shared named volume
```

In production, this is **useful for valid administrative tasks**, yet also a risk if two processes write to the same data without locking/consistency.

### 13.10. Clean Up Lab After Observing Enough

```bash
docker compose down
```

Normal `down` stops/removes project containers and networks; **named volumes are preserved** per typical Compose rules. Never add `-v` out of convenience when moving to systems with real data.

Only when certain this is the lab volume and its data is no longer needed can you remove it with an intentional project-scoped command. In production, deleting volumes must go through a separate backup/approval policy.

## 14. Lab B: One-Off Published Ports Differ from Service Containers

Use **the same `compose.yaml`** created in Lab A. If `web` is running from another step, stop or clean up **only the lab project** first; port `18099` cannot be bound simultaneously by two containers on the same host interface.

### 14.1. Create a Background Nginx One-Off

```bash
docker compose run -d \
  --name compose-lab-web-once \
  web
```

This uses the Nginx image's default command to run a one-off web server. It is a **new container** and **does not automatically inherit the service's published port**.

Observe:

```bash
docker container inspect --format \
  'name={{.Name}} ports={{json .NetworkSettings.Ports}}' \
  compose-lab-web-once

docker port compose-lab-web-once
```

`docker port` output shows no host mapping for `80/tcp` under `compose run`'s default behavior, even though the image has `EXPOSE 80` and the Compose service defines `ports:`.

Distinguish **exposed container port metadata** from **published host ports**. Another container on the same eligible network can still reach the one-off on port 80 if it knows the endpoint and policy permits; one-offs do not get all service DNS aliases by default.

### 14.2. Clean Up the Specific One-Off Before Continuing

```bash
docker stop compose-lab-web-once
docker rm compose-lab-web-once
```

If this name was already used before, do not re-run the lab until confirming ownership of the object. Never run `docker rm -f` on containers outside the exercise.

### 14.3. Start `web` as the Main Service

```bash
docker compose up -d web
docker compose ps
```

Check:

```bash
docker compose port web 80
```

In typical configurations, output contains the host loopback and port `18099` (exact formatting varies by Compose version).

From the **Docker host** or suitable Docker Desktop forwarding:

```bash
curl --fail --show-error http://127.0.0.1:18099/
```

Expected to receive Nginx's default HTML.

The following `exec` command runs **inside the active service container**:

```bash
docker compose exec web sh -c 'echo command inside current web container'
```

It **does not create another Nginx service instance** and opens no new port.

### 14.4. When to Use `--service-ports`?

```bash
docker compose run --service-ports web
```

This illustrates the syntax when you **want the one-off to publish the exact ports configured for the service**. **Do not run while main `web` is already bound to `18099`**, as it will cause a host port conflict.

If you need a real one-off HTTP server for a test, choose another host port with `-p` and ensure loopback binding on the appropriate host:

```bash
docker compose run \
  -p 127.0.0.1:18100:80 \
  web
```

This runs Nginx in the foreground until stopped by the user; that is proper behavior for a web server, not a short batch task. Assess network exposure and cleanup before using.

### 14.5. Clean Up the Lab Service

```bash
docker compose down
```

Do not use `docker compose down -v` if you wish to keep Lab A's `lab-data` volume to observe later.

## 15. Lab C: STDIN, Exit Codes, and Tasks in CI

Reuse the lab project. Start main `worker` to test `exec`:

```bash
docker compose up -d worker
```

### 15.1. One-Off Commands Have Their Own Exit Code

```bash
docker compose run --rm -T worker \
  sh -c 'echo "job failed intentionally"; exit 23'
```

When Compose runs the command and propagates the one-off's exit code as normal, the shell/CI should observe the corresponding **non-zero code**. This is an **intentional failure** test.

In Bash you can verify:

```bash
docker compose run --rm -T worker sh -c 'exit 23'
echo "exit=$?"
```

Expected output:

```text
exit=23
```

Do not run `echo "$?"` after another intermediate command, as `$?` reflects the most recent command. In PowerShell, retrieving a native program's exit code differs from Bash (`$LASTEXITCODE`).

### 15.2. `exec` Also Returns the Exec'd Process's Exit Code

```bash
docker compose exec -T worker sh -c 'exit 7'
echo "exit=$?"
```

In normal environments, the command's non-zero exit code is returned so CI can detect it. Yet the `worker` container **can keep running**:

```bash
docker compose ps
```

A failing `exec` process does not mean PID 1 (`sleep 3600`) stopped.

### 15.3. Piping Data into an Existing Process

```bash
printf 'row-1\nrow-2\n' | \
  docker compose exec -T worker sh -c 'cat > /data/rows.txt'
```

Then:

```bash
docker compose exec -T worker cat /data/rows.txt
```

Data lands in the **named volume** under `/data`. Do not apply this pattern verbatim to production databases because `cat > ...` is a raw write lacking transaction/schema validation.

### 15.4. Piping Through a One-Off Without a Running Service

```bash
printf 'a,b,c\n' | \
  docker compose run --rm -T worker cat
```

Expected to print back:

```text
a,b,c
```

This is a clean CI pattern: a one-off is created, reads stdin, writes stdout, and is removed. No interactive TTY is needed and the main `worker` container does not need to be running.

### 15.5. Cleanup

```bash
docker compose down
```

When CI needs to save reports, **never** write files solely into a `--rm` one-off's writable layer, as they vanish upon removal. Write to a volume, bind mount, or artifact store with appropriate permissions and retention policies.

## 16. Running Database Migrations: Should You Choose `run` or `exec`?

Migrations are a classic example requiring more thought than picking the shortest command.

### Illustrative Model

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4.0
    depends_on:
      db:
        condition: service_healthy
    environment:
      DATABASE_HOST: db
    networks:
      - backend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  backend: {}
```

**This is purely a structural example**: the API/registry image is not guaranteed to exist, and the DB lacks credentials, volumes, healthchecks, and backup policies, so it **is not runnable verbatim**. In production, databases must be fully configured and protected.

### Running Migrations as a One-Off Job

```bash
docker compose run --rm \
  --no-deps \
  api /app/bin/migrate --apply
```

This example only applies if the image contains `/app/bin/migrate`, the database is running/ready, and the application supports the migration command. `--no-deps` prevents Compose from accidentally starting additional dependencies for this command; it does not block connections to an already-running DB.

**Advantages of one-off:**

- Cleanly separates the migration lifecycle from the web process.
- Captures the exit code so CI/rollout can decide whether to proceed or halt.
- Does not require the main `api` service to already be running.
- Avoids running tools directly inside the writable layer of a traffic-serving instance.
- Can use an approved image artifact to run the migration tool.

**Limitations:**

- Still shares database, network, and credentials, so it can cause disruption.
- If service config changed without testing, the one-off could run a different image than the old instance.
- `--rm` removes the container afterward, so CI must capture stdout/stderr, results, and logs.
- Non-idempotent migrations or incompatible schemas can cause downtime even if the command exits 0.

### When to Use `exec`?

```bash
docker compose exec api /app/bin/migrate --status
```

Usually better suited when you need to **read status** using the exact runtime image/env/container currently serving traffic. **Applying migrations** inside a request-serving container can create database contention or schema-version mismatches. In many systems, a **dedicated migration job with a controlled workflow** is preferable.

### Checklist Before a Data-Writing Migration

1. Confirm the right Docker context, project, image digest, and environment.
2. Verify the DB endpoint and credentials belong to **the right environment**.
3. Have a consistent backup and a tested recovery/rollback plan.
4. Review schema backward/forward compatibility with old and new API versions.
5. Have leader election, advisory locking, or serialization so migrations cannot run concurrently.
6. Have timeouts, logging, auditing, exit codes, and failure alerting.
7. Do not expose ports or grant unnecessary privileges to the job.
8. Verify data/schema state after migration **before** upgrading the entire application.
9. Know how to handle partial migrations, retries, and irreversible steps.
10. Do not treat `run --rm` as a transaction or backup mechanism.

## 17. Image and Compose Config Differences During Deployment Updates

Suppose a developer edited `Dockerfile` or `compose.yaml`, yet the old service container is still running.

```bash
docker compose exec api /app/bin/version
```

This runs the binary **inside the old container** (if present). It neither builds a new image nor applies the modified runtime configuration.

Meanwhile:

```bash
docker compose run --rm api /app/bin/version
```

creates a new container based on the Compose service config resolved at this invocation; which image it uses still depends on **existing artifacts, pull/build policy, and command flags**. Do not assume `run` automatically builds new code.

### If You Actually Need to Build First

```bash
docker compose build api
docker compose run --rm api /app/bin/version
```

This works in development when the Compose service defines `build` and building succeeds. `docker compose build` only creates the artifact; **it does not automatically recreate** the running service container.

### If You Need to Update the Main Service

```bash
docker compose up -d --build api
```

Or deploy an approved image from a registry via `image:`/digest and `up -d` per release policy.

**Do not use `exec` to "prove new source is deployed"** if the container hasn't been recreated. Conversely, **do not use `run` to infer the current production instance runs the same code** as the one-off you just launched. Compare container IDs, image IDs/digests, and runtime config.

## 18. Properly Observing Containers/Processes and Logs

### For a Running Service

```bash
docker compose ps
docker compose logs --tail=100 api
docker compose exec -T api sh -c 'pwd; id'
```

`exec` uses the shell inside the service container itself, if the image has one. PID 1 logs and exec'd process logs/output can flow differently. **Do not assume stdout from every exec'd process is captured into `docker compose logs api`**; for interactive commands, output typically goes straight to the terminal.

### For One-Offs

When running:

```bash
docker compose run --rm api COMMAND
```

output goes to the terminal/CI, yet the container is removed once the command finishes. If you need to investigate:

```bash
docker compose run \
  --name compose-job-debug \
  api COMMAND
```

Then:

```bash
docker container inspect compose-job-debug
docker logs compose-job-debug
docker rm compose-job-debug
```

`compose-job-debug` is an example name; avoid name collisions. For still-running jobs, **do not remove them before collecting enough evidence**. `docker compose ps -a` may display some one-off containers depending on version and project scope; for exact lists, use inspect/filters on the Engine directly.

### Events and Container Identity

You can use:

```bash
docker compose ps -q api
```

to get the service container ID, then compare it against the ID of a one-off created by `run`. Two different IDs are proof of **two separate containers**; sharing a service name in Compose config does not make them share a writable layer.

## 19. Security: Both `exec` and `run` Carry Real Impact Privileges

A one-off command is sometimes dismissed as "just temporary, harmless." Yet Compose can still grant the one-off the same **mounts, networks, and environment secrets** defined on the service. Meanwhile, `exec` runs directly inside the live instance, able to read runtime secrets or alter application state.

### Risks to Evaluate

| Risk | With `run` | With `exec` |
| --- | --- | --- |
| Secret exposure from env/mounts | One-off can inherit service config | New process can see secrets inside current container |
| Accidental writes to DB/volume | Yes if sharing endpoints/volumes | Yes, operating directly from the live instance |
| Writing to writable layer | Only in one-off, lost after `--rm` | Writes into the service instance's writable layer |
| Opening host ports | Not by default, yet possible with `--service-ports`/`-p` | Does not create new host ports |
| Untraceable artifacts | One-off may be deleted quickly | Changes runtime state diverging from the image |
| Operator privileges | Can leverage Docker daemon access | Can leverage Docker daemon access |
| Resource contention | One-off consumes separate CPU/RAM on shared host | Exec process shares cgroup/container resource limits |

### Do Not Mount the Docker Socket Just to Run Jobs

A path like:

```text
/var/run/docker.sock
```

is a highly privileged resource in many environments. A container with Docker API access can manage containers, networks, mounts, and host resources. **Never add a Docker socket mount to a service/one-off just for command convenience**, unless an approved architecture and access controls require it.

### Least Privilege and Script Execution

- Never run unvetted shell commands from untrusted sources inside containers holding production credentials.
- Avoid passing passwords directly on the command line where possible; process arguments and logs can leak data.
- Never default to `-u 0`, `--privileged`, or root just to bypass permission errors.
- Restrict network memberships and volumes on dedicated job services.
- Use verified image digests in critical migration/release pipelines.
- Collect logs, exit codes, and audit trails without writing secrets/PII to stdout/stderr.
- For jobs with DB write access, use a least-privileged DB account and revoke when no longer needed.
- Never run `docker compose run --service-ports` on a public host to spin up temporary admin APIs or debug UIs.

## 20. Why Can a Separate Service for Jobs Be Safer Than Sharing `api`?

Instead of running every administrative command from the `api` service with broad mounts/credentials, you can separate a dedicated service for jobs.

Structural example:

```yaml
services:
  api:
    image: registry.example.com/team/api:1.4.0
    networks:
      - backend

  migrate:
    image: registry.example.com/team/api:1.4.0
    entrypoint: ["/app/bin/migrate"]
    profiles:
      - ops
    networks:
      - backend

networks:
  backend: {}
```

This is a **conceptual template**: image and binary are unverified, DB is undeclared, and credentials/secrets, storage, and migration policies are omitted. With Compose profiles, a directly targeted service can run per profile semantics without starting every other service in that profile.

Run the job intentionally:

```bash
docker compose run --rm migrate --status
```

Because `entrypoint` is already `/app/bin/migrate`, `--status` becomes an argument to the entrypoint. Do not copy this verbatim if your migration tool lacks that flag.

### Benefits of a Dedicated Job Service

- Easier to grant **fewer secrets/mounts** than the API service.
- Can omit host `ports` completely.
- Can apply dedicated resource limits and timeout policies.
- Can pin the image digest matching the release.
- Easier to enforce separate logging, auditing, and approval.
- Placing `migrate` under `profiles: [ops]` prevents it from auto-starting on default `up`.

**However:** profiles are not a security boundary; an authorized Docker operator can still run the service. Enforce authz, CI approvals, and RBAC outside Compose per organizational architecture.

## 21. Resource, Availability, and Time-Limit Impacts

With `exec`, the extra process runs **inside the existing service container**, generally sharing resource constraints/cgroups with PID 1:

```text
Service api:
  Container CPU/memory limit
  ├── PID 1: HTTP server
  └── Exec process: migration/debug
```

If the exec'd process consumes heavy RAM, the whole container can face memory pressure or OOM. A CPU-heavy `docker compose exec` can also spike HTTP latency.

With `run`, the one-off launches as a separate container, yet still consumes resources on **the same Docker host/VM**, competing for CPU, RAM, I/O, network, and database capacity. It does not magically escape service resource limits or host capacity.

### Choosing a Controlled Approach

| Need | Approach to Consider |
| --- | --- |
| Inspect config/logs of a live instance | `exec` with read-only commands, restricted privileges |
| Run time-bounded tests/linting | `run --rm -T` in a test project |
| Controlled independent migration | Dedicated one-off job, approval, locks/backups |
| Diagnose a high-RAM process | Read metrics first; avoid heavy `exec` processes |
| Multi-hour batch job | Dedicated service/job lifecycle and logging/monitoring; do not treat as a quick shell command |
| Need results as CI artifacts | One-off + appropriate mount/artifact export; never write only to writable layer |
| Must terminate by a deadline | Outer tool/orchestrator timeout, graceful stop, retry policy |
| High availability | Orchestrator/replicas, readiness, backpressure; not just `run` or `exec` |

Neither `run` nor `exec` **defines business timeouts**, idempotency, or rollback on its own. If a job could hang indefinitely, wrap it with tested deadline/timeout controls and post-timeout handling.

## 22. Common Errors and How to Diagnose Them

| Symptom | Possible Cause | Inspection / Fix |
| --- | --- | --- |
| `exec` reports service not running | Not `up` yet, main process exited, or wrong project | `docker compose ps -a`, logs, verify project/context |
| `run` works when `exec` fails | `run` creates a one-off; `exec` requires a running instance | Choose command per lifecycle |
| `run` creates a file yet `exec` doesn't see it | File is in the one-off's writable layer | Inspect mounts; use a named volume if sharing is needed |
| `exec` creates a file in `/tmp`, `run` doesn't see it | Two different writable layers | Use `exec` in the same container or a valid shared mount |
| `run --rm` finishes and output file is gone | File saved only in removed writable layer | Use named volume, bind mount, or artifact store |
| Re-running migration hits duplicate error | Job lacks idempotency or locks | Add migration locks, schema state checks, and backups |
| `run` unexpectedly starts the DB | Service has Compose-managed dependencies | Use `--no-deps` when appropriate; check policy |
| `--no-deps` used yet job still accesses DB | Flag does not block network or credentials | Enforce network policy and authz |
| `run web` unreachable via host port | `run` does not publish `ports` by default | Use `-p` / `--service-ports` only when truly needed |
| `run --service-ports` fails with port already allocated | Main service already uses the host port | Don't open two listeners on the same host IP:port |
| `exec` exits yet service keeps running | Exec process is separate, doesn't replace PID 1 | Expected behavior |
| `exec` doesn't see new env in Compose | Old container not recreated | `up -d` after config update; don't expect `exec -e` to change PID 1 |
| `run` uses a different image than main service | Unrolled-out image/build/config change | Compare image IDs/digests, Compose model, and container IDs |
| `sh` / `bash` command not found | Minimal/distroless runtime image | Use the proper binary or an approved debug image |
| CI reports TTY error | Compose tried to allocate pseudo-TTY without a TTY | Pass `-T` |
| Piped data echoed or newlines mangled | TTY and shell quoting | Pass `-T`, test checksums and data format |
| `docker compose exec -e` didn't change API variables | Env override applies only to exec process | Recreate container to change runtime env |
| `exec` returns code 7 yet container stays healthy | Exit code belongs to exec'd process | Check PID 1 and health status separately |
| Cannot find logs of `run --rm` job | Container already deleted | Capture stdout/stderr in CI; omit `--rm` for forensics |
| Job causes OOM/CPU contention in service | Exec process shares cgroup/resources | Isolate via one-off, proper sizing, and load control |
| One-off locks DB despite separate container | Shared database or shared volume | Scheduling, transactions, locks, and concurrency policy |
| Command applied to wrong environment | Wrong Docker context, `-p`, `-f`, env interpolation | Verify context/project/config and IDs |
| `docker compose exec --index 2` not found | Service has only one replica or replica 2 isn't running | `docker compose ps`, scale, and index |
| `--entrypoint sh` fails to run | Image lacks shell or wrong path | Check image entrypoint and included utilities |
| `run` command triggers startup scripts | Image ENTRYPOINT still runs | Use a dedicated job image/service or controlled override |
| `Exited` one-off containers clutter host | Omitted `--rm`, no cleanup policy | Remove only identified one-offs; don't prune whole host |
| Accidentally exposed one-off to Internet | Broad `-p` binding or `--service-ports` | Restrict host IP/firewall, audit exposure |
| `docker compose run` fails due to missing image | Registry auth, network, or build not completed | Pull/build intentionally and verify digest |
| `docker compose exec` fails during service recreation | Old container replaced and not yet ready | Bounded retries, health/readiness, target right ID |

### Diagnostic Order

1. **Clarify goal:** an independent task or an operation inside a live instance?
2. **Confirm Engine and project:** `docker context show`, `docker compose -f ... config`, project name, profiles.
3. **Read state:** `docker compose ps -a`, is the service running, replica count, health.
4. **Verify image:** does the running service use the same artifact as a fresh one-off?
5. **Inspect data:** is `/data` a named volume, bind mount, or writable layer? `docker inspect .Mounts`.
6. **Inspect network/ports:** does the one-off publish ports, are DNS aliases scoped properly?
7. **Inspect execution context:** ENTRYPOINT, command, `-e`, `-u`, `-w`, TTY/STDIN.
8. **Collect exit codes/logs and resource metrics:** do not remove the one-off before capturing needed evidence.
9. **Fix precisely:** recreate services, adjust flags, or split jobs only when evidence warrants it.

Never run `docker compose down -v`, `docker system prune -a`, `--privileged`, or mount the Docker socket to work around a simple `run`/`exec` mistake. Those actions can wipe data or weaken security.

## 23. Operational Command Decision Table

| Situation | Usually Appropriate Choice | Why |
| --- | --- | --- |
| Print actual env vars of running API | `docker compose exec -T api env` | Reads the exact live instance |
| Check a runtime-created file in `/tmp` | `docker compose exec api ...` | Uses the same current writable layer |
| Run tests from service image without running service | `docker compose run --rm -T api TEST_COMMAND` | One-off has an independent lifecycle |
| Run a prepared/controlled migration | `docker compose run --rm migrate ...` | Separates from web process |
| Write a shared file into a named volume | Both `run` and `exec` work | Must manage concurrency and permissions |
| Run command inside second replica | `docker compose exec --index 2 SERVICE ...` | Targets the specific service instance |
| Run admin tool needing stdin from CI | `docker compose run --rm -T ...` or `exec -T` | Avoids TTY in pipelines |
| Update image after editing Dockerfile | `docker compose up -d --build SERVICE` | `run`/`exec` do not roll out source |
| Change service environment/runtime flags | `docker compose up -d SERVICE` with recreation | `exec -e` only sets env on new process |
| Check service's published port | `docker compose port SERVICE PORT` | `run` does not use default port mappings |
| Debug startup crash when service stopped | Logs/inspect first; consider separate tool `run` | `exec` cannot run in exited containers |
| Create temporary HTTP debug instance | Controlled `run -p HOST_IP:HOST_PORT:PORT` | Must evaluate host port exposure |
| Task needing cleanup after failure | `run --rm` plus external log/artifact capture | Container cleanup does not roll back data |
| Task that can modify production data | Approval/backup process + proper command | No Compose command guarantees safety alone |

**How to write good runbooks:** instead of writing "run `docker compose run api ...`," specify **Docker context, project, file set, service, image digest, command, inputs/outputs, backup/rollback, and success criteria**.

## 24. Checklist Before Running a Manual Command

| Question | Required Evidence |
| --- | --- |
| Is this a one-off job or in-place diagnostic? | Pick `run` or `exec` per goal |
| Right Docker Engine/host? | `docker context show`, server info |
| Right Compose project and file set? | `-p`, `-f`, `docker compose config --services` |
| Is the service running? | `docker compose ps`, required if using `exec` |
| Exact image/container version? | Image ID/digest and rollout state |
| Does command pass through ENTRYPOINT? | Review image `ENTRYPOINT`/Compose `entrypoint` |
| Where does persistent data live? | Named volume, bind mount, external storage, writable layer |
| Does shared storage have concurrent writers? | Locks, transactions, idempotency, safe migrations |
| Should dependencies start? | Understand `--no-deps`, readiness, and healthcheck |
| Is publishing a port truly necessary? | Avoid `--service-ports`, restrict host IP if needed |
| Is CI handling TTY properly? | `-T` when noninteractive/piped |
| Are env/user/workdir appropriate? | `-e`, `-u`, `-w`; never pass secrets in args/logs |
| Are deadline and resource budget set? | CPU/memory, timeout, backoff, and scheduling |
| Is a backup taken before data changes? | Snapshot/transaction-safe backup, restore tested |
| Are logs/artifacts/exit code saved? | Don't delete container before gathering evidence |
| Are approval/audit required? | Operator, ticket, environment, and permissions |
| Will command outcome be verified? | Functional test or post-task data verification |
| Is there a cleanup plan? | `--rm` or remove specific job container; don't delete volumes |
| Are unintended side effects prevented? | DB permissions, networking, filesystem, secret scope |
| Is failure recovery ready? | Recovery/rollback strategy prepared |

## 25. Self-Check Questions

1. What is the core difference between `docker compose run` and `docker compose exec`?
2. Why doesn't `docker compose run api python migrate.py` require the main API instance to already be running?
3. Why does `docker compose exec api sh` fail when the service has no running container?
4. Does a command passed to `run` replace the image's `ENTRYPOINT`?
5. If a service has `command: ["sleep", "3600"]`, which command does `run SERVICE sh -c 'echo hi'` execute?
6. Does `exec` spawn an additional process or restart PID 1?
7. Why doesn't `/tmp/worker-only.txt` created via `exec` show up in a new `run` one-off?
8. Why can files inside a named volume be seen by both `run` and `exec`?
9. Does `run --rm` delete named volumes or roll back transactions?
10. Why shouldn't two database servers normally write to the same shared volume simultaneously?
11. Why doesn't `run` publish the service's `ports:` by default?
12. When is `--service-ports` used, and what is the risk when the main service already holds the host port?
13. Does a one-off container automatically get every service network alias like the main instance?
14. In what scenarios can `--use-aliases` cause clients to reach the wrong container?
15. What does `--no-deps` prevent, and what does it **not** prevent?
16. Why doesn't `run` creating a new container automatically mean it runs the newest image?
17. After editing a Dockerfile, why does `exec` inside an old container still invoke the old binary?
18. Does `docker compose build api` automatically replace the running API container?
19. How is the `-T` flag important for CI and data piped over stdin?
20. Does `docker compose exec -e DEBUG=1` change PID 1's environment?
21. `-u` controls the spawned process's user; what constraints still govern volume permissions?
22. When is `docker compose exec --index 2` used?
23. Does exit code 7 from an exec'd process mean the service container has stopped?
24. Why is `run --rm` unsuitable when you need to read container metadata after a failure?
25. When a migration fails, what evidence must be collected before retrying?
26. Why can a dedicated `migrate` service reduce risk compared to running jobs from `api`?
27. Why are `profiles` not a security authorization boundary?
28. If a command works in the running service yet a one-off cannot find a file, what should you check?
29. Why can running `exec` in production trigger OOM or increase latency for live requests?
30. When a `run` one-off unexpectedly starts a dependency, which flag prevents that behavior?
31. Beyond exit code, what information should a CI `run` command record?
32. Why do `docker compose port` or `docker inspect` help distinguish a service's published port from a one-off container?
33. If Compose config changed yet the container wasn't recreated, how can `run` and `exec` see two different environments?
34. Before running a command that mutates production data, what backup, approval, and verification steps cannot be skipped?

**Key Takeaway:** **`docker compose run` creates a new one-off container**, suited for controlled linting, testing, migrations, and standalone tasks. **`docker compose exec` spawns an additional process inside a running service container**, suited for inspecting state, checking files, and running diagnostics on the exact live instance. A one-off **does not share a writable layer** with the service container yet **can share named volumes, networks, credentials, and databases**, so it still carries real impact. `run` does not publish `ports:` by default; `--rm` only removes the job container; `--no-deps` only adjusts dependency startup; `-T` fits noninteractive CI. Before any operation, verify **context, project, service, image, mounts, permissions, and result-capture/recovery plans**.
