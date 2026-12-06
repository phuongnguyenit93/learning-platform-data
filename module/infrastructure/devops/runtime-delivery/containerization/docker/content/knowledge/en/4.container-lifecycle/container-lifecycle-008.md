# Removing Containers and Understanding When to Use `--rm`

## Objectives and Context

Within the **Container Lifecycle** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module, after learning how to create, run, stop, and restart containers, learners need to decide **when to keep stopped containers, when to remove them manually, and when to let Docker remove them automatically**. This decision directly affects log visibility, failure investigation, storage consumption, and data preservation.

Docker Engine manages container processes, images, networks, and volumes independently. Dockerfiles, BuildKit, and Compose help package and deploy applications; however, automatic container cleanup addresses only part of the operational lifecycle. Requirements for persistent storage, security, resources, and incident observability must still be designed separately.

After this lesson, learners will be able to:

1. Distinguish **stopping** (`docker stop`), **removing** (`docker rm`), **force-removing** (`docker rm -f`), and **auto-removing on exit** (`docker run --rm`).
2. Explain each operation's impact on the writable layer, metadata, logs, images, named volumes, anonymous volumes, and bind mounts.
3. Decide whether to use `--rm` for one-off commands, experiments, CI jobs, long-running apps, and containers needing failure investigation.
4. Distinguish `docker container prune`, `docker compose rm`, `docker compose run --rm`, and `docker compose down`.
5. Practice controlled container removal and verify which data remains using the Docker CLI.

> **Key idea:** `--rm` on `docker run` means "automatically remove the container after the container exits"—**not** "run and delete immediately," "delete the image," "delete all volumes," or "delete data written to bind mounts."

## 1. How Stopped Containers Differ from Removed Containers

A Docker image is a read-only template used to create containers. Each container has an identity (ID/name), configuration, process state, its own **writable layer**, and declared mounts. When the main process (PID 1) exits, the container moves from `running` to `exited` if no restart policy applies and auto-removal is not configured.

A stopped container can still retain:

- ID, name, configuration metadata, and exit code;
- the writable layer containing modifications written directly to the container filesystem;
- logs readable via `docker logs` if supported by the logging driver/storage;
- references to the image, networks/volumes, and related metadata.

When Docker removes a container, it deletes the container object and its writable layer. `docker start`, `docker logs`, and `docker inspect` can no longer access that object by its old ID. **The underlying image is not deleted simply because the container was deleted.**

```mermaid
flowchart LR
    A["Image"] -->|"docker create / docker run"| B["Container: created"]
    B -->|"docker start"| C["Container: running"]
    C -->|"PID 1 exits / docker stop"| D["Container: exited"]
    D -->|"docker start"| C
    D -->|"docker rm"| E["Container removed"]
    C -->|"docker rm -f"| E
    C -->|"run with --rm and exit"| E
    D -. "Writable layer, metadata remain" .-> D
    E -. "Images and named volumes exist separately" .-> A
```

The diagram illustrates primary transitions; real states also include `paused`, `restarting`, `dead`, and error cases. Removing a container does not delete images, registries, backups, or named volumes.

| Operation | Impact on process | Resulting container state | When to use |
| --- | --- | --- | --- |
| `docker stop NAME` | Sends graceful stop signal; may force-stop after timeout | Usually `exited`; can still `start` | Maintenance, controlled shutdown |
| `docker kill NAME` | Sends `SIGKILL` by default | Usually `exited`, unless restart policy restarts it | Unresponsive process or failure testing |
| `docker rm NAME` | Not used to stop running containers by default | Removes a stopped container | Cleaning up unneeded objects |
| `docker rm -f NAME` | Force-stops running container with `SIGKILL` and removes it | Removed | Intentional force-removal after assessing impact |
| `docker run --rm IMAGE ...` | Runs normally | **Auto-removed** when process terminates | One-off commands, experimental sessions |
| `docker container prune` | Does not stop running containers | Removes **all** stopped containers matching filters | Batch cleanup after inventory review |

By default, `docker stop` sends the signal configured on the image/container (`SIGTERM` if unspecified) and waits a grace period before sending `SIGKILL`. This gives the app a chance to close connections, flush buffers, and exit cleanly. `docker rm -f` gives the process no opportunity for graceful shutdown.

## 2. Inspecting State Before Deciding to Remove

To view all containers, including stopped ones:

```bash
docker ps
docker ps -a
docker ps -a --filter status=exited
docker ps -a --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}\t{{.Image}}'
```

`docker ps` lists only running containers by default; thus exited containers appear to "vanish" from `docker ps` while remaining visible in `docker ps -a`.

To inspect a specific object before removing it:

```bash
docker inspect --format '{{.State.Status}}' <container-id>
docker inspect --format '{{.State.ExitCode}}' <container-id>
docker inspect --format '{{json .Mounts}}' <container-id>
docker logs --tail 100 <container-id>
docker diff <container-id>
```

- `.State.Status` shows the Docker-managed lifecycle state.
- `.State.ExitCode` distinguishes successful completion (`0`) from failure (usually non-zero); the exit code alone does not explain the root cause.
- `.Mounts` lists mount names/sources and container targets; distinguish volumes from bind mounts.
- `docker logs` reads stdout/stderr captured by the logging driver and does not automatically collect internal log files.
- `docker diff` shows changes in the writable layer, not changes inside mounted volumes.

A good habit is **checking the target daemon** before cleaning up:

```bash
docker context show
docker context ls
docker info --format '{{.Name}}'
```

With Docker contexts or `DOCKER_HOST` pointing to another machine, delete commands can affect a remote host. On multi-user machines, verify exactly which project owns each container. Access to a rootful Docker daemon is sensitive and practically equivalent to host admin access in many scenarios.

## 3. Manual Container Removal with `docker rm`

### 3.1. Safe workflow: run → stop → inspect → remove

Example using `alpine:3.22`. Run only in a test environment with Docker Engine and image pull access; the `cl08-*` names are reserved for this lesson—confirm they are not already used by other apps.

```bash
# Create a container running in the background for 5 minutes.
docker run -d --name cl08-manual alpine:3.22 sleep 300

# Verify the running container.
docker ps --filter name=cl08-manual

# Stop cleanly; the container still remains.
docker stop cl08-manual
docker ps -a --filter name=cl08-manual

# Inspect metadata and final state.
docker inspect --format '{{.State.Status}}: {{.State.ExitCode}}' cl08-manual

# Remove the stopped container.
docker rm cl08-manual
docker ps -a --filter name=cl08-manual
```

After `docker stop`, you can re-run the **same object** using `docker start cl08-manual` as long as it has not been removed. After `docker rm`, the name `cl08-manual` is released and the old ID can no longer be used with `docker start`/`inspect`; running again requires creating a new container from the image.

`docker rm` does not trigger image deletion. `alpine:3.22` remains visible in `docker image ls`.

### 3.2. Attempting to remove a still-running container

```bash
docker run -d --name cl08-running alpine:3.22 sleep 300

# Normally returns an error: container is running.
docker rm cl08-running

# Preferred approach.
docker stop cl08-running
docker rm cl08-running
```

Docker refuses to remove a running container without the force option. This error is a safety guard: a process might be handling requests, writing data, or finishing transactions.

### 3.3. When is `docker rm -f` needed?

```bash
# Illustrative example, only for test containers with no critical data.
docker run -d --name cl08-force alpine:3.22 sleep 300
docker rm -f cl08-force
```

`-f` (`--force`) removes even a running container by sending `SIGKILL` to the main process. This differs from `docker stop` in lacking graceful shutdown. If an application is writing to a database/file, forced termination can interrupt operations, lose unflushed data, or force recovery on the next startup.

`-f` does not mean "delete the image," "delete all data," or "ignore all filesystem errors"; it only alters the **container removal** command's behavior. Do not make `-f` the default in cleanup scripts merely to avoid "container is running" errors.

### 3.4. Removing multiple stopped containers

```bash
docker ps -a --filter status=exited

# List only IDs and names for selective review.
docker ps -a --filter status=exited \
  --format 'table {{.ID}}\t{{.Names}}\t{{.Status}}'

# Remove only verified specific containers.
docker rm <container-id-1> <container-id-2>
```

The last command uses placeholders to show how to pass multiple IDs; substitute real IDs. While learning, remove containers by explicit ID/name instead of running host-wide bulk deletions.

## 4. `docker run --rm`: Docker Auto-Cleans on Exit

This is an option on the **container create/run command**:

```bash
docker run --rm alpine:3.22 echo "hello from temporary container"
```

Docker creates the container, runs `echo`, and automatically deletes the container when the process exits. Because it is a one-shot command, no container remains afterward for `docker start` or `docker inspect`.

```bash
docker run --rm --name cl08-once alpine:3.22 \
  sh -c 'echo "step completed"'

# Container is not found because the command finished and Docker deleted it.
docker ps -a --filter name=cl08-once
```

**What actually triggers auto-removal:** the container's process **terminating** (whether cleanly, with an error, or via stop)—not whether the user closes the terminal. For a long-running application, the container persists and remains visible in `docker ps`.

### 4.1. `--rm` works with detached containers (`-d`)

```bash
docker run -d --rm --name cl08-temporary-bg \
  alpine:3.22 sleep 300

docker ps --filter name=cl08-temporary-bg
docker stop cl08-temporary-bg
docker ps -a --filter name=cl08-temporary-bg
```

While the container runs in the background, `--rm` **does not delete** it yet. Once `docker stop` runs, the container finishes and is removed automatically; no extra `docker rm` is needed. If the process exits on its own before you run `docker stop`, `docker stop` may report `No such container`: check `docker ps -a` and centralized logs if needed.

In certain Docker daemon stop/restart situations, containers flagged for auto-removal may also be cleaned up per Engine behavior. Do not rely on `--rm` containers to store state expected to survive daemon/host incidents.

### 4.2. When should `--rm` NOT be used?

If you need to inspect logs, exit codes, temporary files, or metadata **after a command completes**, create the container without `--rm`, investigate, and remove it only after collecting evidence:

```bash
docker run --name cl08-debug alpine:3.22 \
  sh -c 'echo "before failure"; exit 7'

docker ps -a --filter name=cl08-debug
docker logs cl08-debug
docker inspect --format '{{.State.ExitCode}}' cl08-debug

# Remove only after recording the error and needed evidence.
docker rm cl08-debug
```

`docker run --rm` still streams stdout/stderr to the terminal in foreground mode and passes the process exit status through the CLI, yet **does not preserve the container for later investigation**. In CI, `--rm` works well once the pipeline captures logs, artifacts, and exit codes externally; for hard-to-reproduce bugs, keep the container in a debug environment or export evidence before cleanup.

In a Linux shell (Bash), `echo $?` right after `docker run --rm ...` checks the Docker CLI's exit status:

```bash
docker run --rm alpine:3.22 sh -c 'exit 7'
echo $?
```

Normally this returns `7`. Distinguish this from exit codes produced by the Docker CLI itself when it fails to create/run the container; do not assume every non-zero status came from the application inside.

### 4.3. `--rm` and restart policies

```bash
# Invalid: two conflicting lifecycle mechanisms.
docker run --rm --restart unless-stopped alpine:3.22 sleep 300
```

`docker run --rm` cannot be combined with any `--restart` policy other than `no`. `--rm` wants to delete the container on stop, whereas a restart policy wants to retain the object to re-run it. For one-off workers or CI jobs, prefer `--rm` paired with job scheduler/pipeline retries; for long-running services, choose a restart policy and proper lifecycle management, removing containers via dedicated deployment/teardown workflows.

`--rm` is a **container creation-time** option; it is not part of `docker rm` syntax and cannot turn an existing container into an auto-removing one via `docker start`.

## 5. How Does Removing a Container Affect Data?

Docker distinguishes at least three data locations:

1. **Container writable layer:** tied to a specific container; deleted when the container is removed.
2. **Docker-managed volumes:** mounted from separate storage areas. Named volumes normally persist; anonymous volumes follow different cleanup rules.
3. **Bind mounts:** directly reference a host path; removing a container does not delete the mounted host file/directory.

Additionally, `tmpfs` stores temporary data in memory, disappearing when unmounted or when the container stops/is removed, and is not meant for persistent storage.

| Data type | `docker stop` | `docker rm` | `docker rm -v` | `docker run --rm` on exit |
| --- | --- | --- | --- | --- |
| Writable layer | Kept | Removed with container | Removed with container | Removed with container |
| Metadata/`docker logs` tied to container | Usually remains | Inaccessible by old ID | Inaccessible by old ID | Inaccessible by old ID |
| Base Docker image | Kept | Kept | Kept | Kept |
| Named volume | Kept | Kept | Kept | Kept |
| Anonymous volume attached to container | Kept | Usually kept | **Removes** attached anonymous volumes within `-v` scope | **Auto-removes** associated anonymous volumes |
| Host bind-mounted file/directory | Kept | Kept | Kept | Kept |

In this table, "removes anonymous volumes" applies to volumes Docker can clean up under that container's mount and reference rules; do not interpret it as guaranteeing erasure across external storage devices, plugins, or external systems.

**Note:** Preserving a named volume does not mean you have backups, replication, or disk-failure resilience. Conversely, deleting the writable layer of a database container without a mounted volume can destroy the database's only copy of its data.

### 5.1. Experiment: writable layer is lost after removal

```bash
docker run --name cl08-layer alpine:3.22 \
  sh -c 'echo "local only" > /tmp/marker.txt'

docker start -a cl08-layer
docker diff cl08-layer
docker rm cl08-layer

# A new container from the image does not have /tmp/marker.txt created by the old container.
docker run --rm alpine:3.22 \
  sh -c 'test -e /tmp/marker.txt && echo found || echo absent'
```

`docker start -a` in this example re-runs the `sh` command of `cl08-layer` itself before removal, showing the container can be restarted while it still exists. `docker diff` lists changes in the container's writable layer, such as files under `/tmp`. A fresh container from the clean image does not inherit files written only to the old container's writable layer.

### 5.2. Experiment: named volume persists after `--rm`

```bash
# Ensure this volume name does not already exist on your test machine.
docker volume create cl08-persistent-data

docker run --rm \
  --mount type=volume,source=cl08-persistent-data,target=/work \
  alpine:3.22 sh -c 'echo saved > /work/state.txt'

# The container above has been removed; the volume still exists.
docker volume inspect cl08-persistent-data

# A new container sees the data from the same named volume.
docker run --rm \
  --mount type=volume,source=cl08-persistent-data,target=/work,readonly \
  alpine:3.22 cat /work/state.txt
```

Expected output is `saved`. In real systems, evaluate storage driver type, file ownership, and concurrent access risks; a volume is neither a transactional engine nor an automatic backup system.

Only after finishing the lesson and confirming test data is no longer needed should you explicitly delete this volume:

```bash
docker volume rm cl08-persistent-data
```

The final command **deletes the demo volume's data**, so never run it on a production volume name or one that existed before the lab.

### 5.3. Experiment: anonymous volume and `docker rm -v`

If `-v` specifies only a **target path** without a volume name/source, Docker creates an anonymous volume:

```bash
docker run --name cl08-anonymous \
  -v /work \
  alpine:3.22 sh -c 'echo temporary > /work/state.txt'

# View the attached volume; note its .Name value for reference.
docker inspect --format '{{json .Mounts}}' cl08-anonymous

# Passing -v when removing the container also removes the associated anonymous volume.
docker rm -v cl08-anonymous
```

Unlike `docker rm -v`, running `docker rm cl08-anonymous` **without `-v`** can leave the anonymous volume behind on the host under an opaque ID needing separate cleanup. Use `docker volume ls`/`docker system df -v` to check rather than assuming the volume vanished.

With:

```bash
docker run --rm -v /work \
  alpine:3.22 sh -c 'echo temporary > /work/state.txt'
```

Docker automatically deletes both the container **and its associated anonymous volume** once the command exits. This also matters for images declaring `VOLUME` in their Dockerfile: unless you override with a named volume or bind mount, Docker may create an anonymous volume that `--rm` cleans up.

### 5.4. Experiment: bind mounts are not deleted

A mount from the host is used directly by Docker, so `--rm` does not delete the host path:

```bash
mkdir -p ./cl08-output

docker run --rm \
  --mount "type=bind,source=$(pwd)/cl08-output,target=/out" \
  alpine:3.22 sh -c 'echo keep-on-host > /out/report.txt'

cat ./cl08-output/report.txt
```

This example targets a Linux/Bash shell in the practice directory. `report.txt` remains on the host after the container disappears. Host file ownership may reflect the UID/GID of the writing process inside the container; check permissions before sharing the folder across accounts.

Likewise, removing a container **is not a secure deletion of secrets**: tokens may linger in bind mounts, named volumes, CI outputs, centralized logs, registries, or image layers. Implement proper secret revocation and cleanup procedures.

## 6. Comparing `--rm` with Other Cleanup Mechanisms

### 6.1. `docker container prune`: removing stopped containers on the host

```bash
# Inspect objects before cleaning up.
docker ps -a --filter status=exited
docker system df

# Bulk cleanup - requires confirmation when prompted by Docker.
docker container prune
```

`docker container prune` deletes **all stopped containers** managed by the daemon, not just containers from this lesson or current repository. It does not remove all images and volumes, though it removes metadata/writable layers of pruned containers, which can wipe out evidence needed for incident investigation.

With labeling conventions, you can narrow the scope:

```bash
# Illustrative only: inspect before running prune.
docker ps -a --filter "label=learning.lab=cl08"

# Only stopped containers carrying this label and CREATED more than 24 hours ago.
docker container prune \
  --filter "label=learning.lab=cl08" \
  --filter "until=24h"
```

`until=24h` checks **container creation time**, not when the container last transitioned to `exited`. Docker only applies `prune` filters supported by the command. Passing `-f` to `prune` merely skips the confirmation prompt—**a different meaning** from `-f` on `docker rm`.

To create a labeled container for inventory tracking:

```bash
docker run --label learning.lab=cl08 --name cl08-labeled \
  alpine:3.22 echo "finished"

docker ps -a --filter "label=learning.lab=cl08"
docker rm cl08-labeled
```

Avoid setting up host-wide container cleanup cron jobs without retention rules for logs/evidence, backup policies, and label-to-owner verification.

### 6.2. `docker system prune` has a broader impact

```bash
# Inspect disk usage stats before cleaning.
docker system df -v

# Run only if an actual host-wide Docker garbage collection policy applies.
docker system prune
```

`docker system prune` can remove stopped containers, unused networks, unreferenced images per command rules, and build cache. `--all` expands image scope; `--volumes` can remove unused anonymous volumes. This command **is not equivalent to `docker rm <id>`**. In particular, never use `docker system prune -a --volumes` as a "catch-all troubleshooting command" on production machines.

### 6.3. Commands with different meanings in Docker Compose

With Compose, containers belong to a **project** and **service**, so consider networks, volumes, dependencies, and recreation. The table below covers typical Compose V2 behavior:

| Command | Affected containers/services | Data and networks |
| --- | --- | --- |
| `docker compose stop` | Stops service containers while keeping objects | Preserves networks/volumes; can start again |
| `docker compose start` | Restarts existing service containers | Reuses old configuration/containers |
| `docker compose rm` | Removes **stopped** service containers | Does not remove anonymous volumes by default; `-v` adds anonymous volume cleanup |
| `docker compose run --rm SERVICE COMMAND` | Creates a **one-off** container to run the command and deletes it on exit | Does not replace long-running services; mounted data keeps its own lifecycle |
| `docker compose down` | Stops and removes service containers and project-managed networks per Compose rules | Preserves named volumes and anonymous volumes by default |
| `docker compose down -v` | Same as `down`, plus deletes named volumes declared in `volumes:` and anonymous volumes attached to containers | **Can delete application/database data** |

Networks and volumes marked `external: true` are not removed by `docker compose down`; external resource lifecycles must be managed separately. Anonymous volumes left behind after `down` lack stable names for Compose to reattach on the next `up`, so important data should use **named volumes** or managed storage.

Compose example for a one-off job:

```yaml
# compose.yaml in a test directory
services:
  cleanup-demo:
    image: alpine:3.22
    command: ["sh", "-c", "echo job-finished"]
```

```bash
docker compose run --rm cleanup-demo
docker compose ps -a
```

`docker compose run --rm` spins up a **one-off container** for that execution and cleans it up upon completion, even if the service defines a restart policy in Compose. It does not behave like `docker compose down`: sibling project containers and related volumes are not automatically removed.

If you ran `docker compose up -d`, use `docker compose down` to tear down the project when appropriate. Do not add `-v` simply to free a container name; for a database backed by a named volume, `down -v` can wipe out its data.

## 7. Choosing Whether to Use `--rm` in Real Scenarios

| Scenario | Recommendation | Why |
| --- | --- | --- |
| Quick CLI test in an image (`alpine echo`, `python --version`) | `docker run --rm` | Short command, easily reproducible, no need to keep container |
| Running tests in CI where logs/artifacts are exported externally | Usually use `--rm` | Reduces container clutter; pipeline stores evidence |
| One-time database migration | Can use `docker compose run --rm` **after change control and backups** | Job container is cleaned up while DB changes persist |
| Investigating a non-reproducible bug | Temporarily **omit `--rm`** | Need to keep logs, exit code, writable layer, and metadata |
| Long-running API/web server | Rely on Compose/orchestrator lifecycle rather than standalone `docker run --rm` | Needs restarts, healthchecks, release management, and observability |
| Database writing into the writable layer | Should not be deployed this way | Removing the container can destroy the only copy of data |
| Container with a named volume needing long-term persistence | Use named volumes, backups, and separate teardown rules | `--rm` only cleans the container; it does not safeguard data |
| One-off data job writing output to a bind mount | Can use `--rm` after verifying permissions and paths | Output remains on host; avoid writing into sensitive directories |

In CI/CD, two opposite mistakes often happen:

1. **Never cleaning up short jobs:** after thousands of runs, exited containers and writable layers/logs fill up host disk.
2. **Cleaning up before capturing evidence:** the pipeline reports failure, yet logs or debug files inside the `--rm` container are already gone.

A sound workflow collects stdout/stderr, test reports, and artifacts to independent storage, checks the exit code, and then cleans up the container. If tests require post-failure state for debugging, design a controlled container retention or pre-exit export step.

## 8. Troubleshooting Common Errors and Misconceptions

### 8.1. "The container vanished" after running a command

First check whether the command that created the container included `--rm`; if so, this is normal expected behavior. Verify:

```bash
docker ps -a
docker context show
docker events --since 15m
```

`docker events` can provide a trail of recent events while the daemon retains history; it does not replace centralized audit/logging. When using `--rm`, capture stdout/stderr directly from the terminal or via your logging/CI system before the container exits.

### 8.2. "Conflict. The container name is already in use"

A container may be `exited` while still holding the name:

```bash
docker ps -a --filter name=cl08-manual
docker inspect cl08-manual
```

Check whether that container holds data/logs worth keeping before choosing `docker start`, `docker rename`, or `docker rm`. Never delete by name until confirming it belongs to the right project.

### 8.3. Cannot remove because the container is running

```bash
docker ps --filter name=<container-name>
docker stop <container-name>
docker rm <container-name>
```

If `stop` hangs, inspect `docker logs`, `docker inspect`, and process state; consider `docker rm -f` only after evaluating data risk. Avoid escalating privileges or force-deleting indiscriminately when a container is managed by Compose/an orchestrator, as the controller may simply recreate it.

### 8.4. "No such container" on `docker logs`/`docker inspect`

Typical causes are prior `docker rm`, `--rm` having been used, or the CLI targeting a different daemon. Absence from `docker ps -a` is strong evidence it is gone from the **current daemon**. Logs shipped to an external logging system (if configured) can still be queried using previously recorded metadata.

### 8.5. Removed containers yet disk is still full

Deleting containers does not clean every component on the host:

```bash
docker system df
docker system df -v
docker image ls
docker volume ls
```

Check shared image layers, build cache, remaining named/anonymous volumes, external logs, filesystem/inodes, and log rotation rules. Never delete volumes without verifying the owning service and recovery readiness. To prevent runaway logs going forward, configure log limits (such as the `local` logging driver or appropriate rotation options) on newly created containers in future deployments.

### 8.6. Confusing "container removed" with "application uninstalled"

A container may be deleted while its image remains, networks and volumes still exist, registries still host the image, and monitoring or an orchestrator may recreate a replacement container. With Compose services, inspect `docker compose ps` and project-level lifecycle. In Kubernetes, deleting a specific container does not delete the Deployment/Pod controller; the orchestrator reconciles the workload back to desired state.

## 9. Verified Comprehensive Practice Workflow

**Environment:** Docker Engine on a test machine, Linux shell, ability to pull `alpine:3.22`. Do not run the full exercise on a production daemon. Before each example, check `cl08-*` container/volume names to avoid colliding with existing resources.

### Part A — Retain container to inspect failure

```bash
docker run --name cl08-inspect alpine:3.22 \
  sh -c 'echo "error for inspection"; exit 12'

docker ps -a --filter name=cl08-inspect
docker logs cl08-inspect
docker inspect --format '{{.State.ExitCode}}' cl08-inspect
docker rm cl08-inspect
```

**Expected:** container is in `exited` state, exit code `12`, logs readable prior to removal. After `rm`, no object remains to inspect.

### Part B — Auto-remove while still capturing command status

```bash
docker run --rm --name cl08-short alpine:3.22 \
  sh -c 'echo "short job"; exit 0'

echo $?
docker ps -a --filter name=cl08-short
```

**Expected:** the shell receives exit code `0`, while `cl08-short` is gone once the command completes. If a scheduler needs a test report, it must store output/exit status outside the container.

### Part C — Verify named volume independence from containers

```bash
docker volume create cl08-final-volume

docker run --rm \
  --mount type=volume,source=cl08-final-volume,target=/data \
  alpine:3.22 sh -c 'echo order-123 > /data/order.txt'

docker run --rm \
  --mount type=volume,source=cl08-final-volume,target=/data,readonly \
  alpine:3.22 cat /data/order.txt
```

**Expected:** prints `order-123`. Only when certain test data is no longer needed:

```bash
docker volume rm cl08-final-volume
```

### Self-Assessment Table

| Verification question | Answer to explain with evidence |
| --- | --- |
| After `docker stop`, is the container still in `docker ps -a`? | Yes, unless removed/auto-removed; final state can be inspected |
| Does `docker rm` delete the `alpine:3.22` image? | No; confirm with `docker image ls` |
| Does `docker run --rm` always delete the container immediately on creation? | No; only when the container exits |
| When `--rm` and a named volume are used together, does the data remain? | The volume remains; verify with a new container |
| What differs between `rm -f` and `stop` then `rm`? | `rm -f` force-kills with `SIGKILL`, bypassing graceful shutdown |
| Why is `prune` riskier than `rm <id>`? | Broad scope: multiple stopped containers can be removed at once |
| Why should `compose down -v` be reviewed carefully? | It can delete project named volumes and the data inside them |

## 10. Operational Takeaways

Before removing anything, always confirm **the right daemon, right container, right state, and right data locations**. For easily reproducible short jobs, `docker run --rm` keeps hosts tidy. For failures needing investigation, keep the container or export logs/artifacts first. For long-running services, rely on deployment workflows with controlled stop/teardown, monitoring, and dedicated storage policies.

A container is merely one lifecycle object in Docker Engine. Images are managed separately, volumes are managed separately, networks are managed separately, and bind-mounted data belongs to the host filesystem. Understanding those boundaries enables using Dockerfiles, BuildKit, Compose, resource management, and supply-chain security without accidentally deleting vital evidence or critical data.

## References

- [Docker Docs — `docker container rm`](https://docs.docker.com/reference/cli/docker/container/rm/): manual removal, `-f`, `-v`, and behavior with anonymous volumes.
- [Docker Docs — `docker container run`](https://docs.docker.com/reference/cli/docker/container/run/): `--rm`, interaction with detached mode, restart policies, and volumes.
- [Docker Docs — `docker container stop`](https://docs.docker.com/reference/cli/docker/container/stop/): stop signals and wait duration before forced kill.
- [Docker Docs — `docker container ls`](https://docs.docker.com/reference/cli/docker/container/ls/): `docker ps -a`, status filters, and size reporting.
- [Docker Docs — `docker container prune`](https://docs.docker.com/reference/cli/docker/container/prune/): bulk cleanup and filtering by label and creation time.
- [Docker Docs — Prune unused Docker objects](https://docs.docker.com/engine/manage-resources/pruning/): scope across containers, images, volumes, networks, and cache.
- [Docker Docs — `docker compose rm`](https://docs.docker.com/reference/cli/docker/compose/rm/), [`docker compose run`](https://docs.docker.com/reference/cli/docker/compose/run/), [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): managing containers by project/service and effects of `-v`/`--rm`.
- [Docker Docs — Volumes](https://docs.docker.com/engine/storage/volumes/): data existing outside container lifecycles and mount types.
