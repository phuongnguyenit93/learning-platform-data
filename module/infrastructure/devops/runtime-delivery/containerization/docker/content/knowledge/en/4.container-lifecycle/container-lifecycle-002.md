# Container States: created, running, paused, exited, and restarting

A **Docker container** is an object managed by Docker Engine with its own configuration, filesystem, metadata, and lifecycle. A container may be created but not yet running; it may be running, paused, terminated, or waiting for Docker to restart it automatically. Understanding these states helps operate applications accurately, especially when deploying with Docker Compose, setting resource limits, monitoring incidents, or configuring restart policies.

This lesson belongs to the **Container Lifecycle** chapter of the Docker module. The focus is on the five states `created`, `running`, `paused`, `exited`, and `restarting` in **Docker Engine**. The examples use Linux containers and the Docker CLI; on Docker Desktop, the Engine runs inside a Desktop-managed Linux environment. A container's state must be distinguished from the state of an image, an application process, and a healthcheck.

## 1. What Is Container State?

Docker stores lifecycle state within Engine-managed metadata. You can inspect it with:

```bash
docker ps
docker ps -a
docker inspect --format '{{.State.Status}}' <container-name-or-id>
```

- `docker ps` (or `docker container ls`) lists **active** containers by default, covering applicable states such as running/paused/restarting.
- `docker ps -a` shows **all** existing containers, including containers that have not started yet or have exited.
- `docker inspect` provides machine-readable status via `.State.Status` along with supporting fields such as exit code, PID, and start/finish timestamps.

Docker Engine also has additional status values such as `removing` and `dead`. They relate to container deletion or cleanup errors, whereas the five states in this lesson's title form the foundation for understanding container creation, execution, and self-recovery.

### Comparison Table of the Five Primary States

| `.State.Status` Value | Meaning | Is the main process executing? | Indicator in `docker ps -a` |
| --- | --- | --- | --- |
| `created` | Container object and configuration exist, but execution has not started | Not yet | `Created` |
| `running` | The container's main process exists and is not paused | Yes | `Up ...` |
| `paused` | Container processes are frozen by the pause mechanism | Processes exist, but they are not scheduled for normal execution | `Up ... (Paused)` |
| `exited` | The main process has terminated; the container remains for inspection or restart | No | `Exited (exit-code) ...` |
| `restarting` | Docker is processing an automatic restart according to the restart policy | Usually between two runs; can transition very quickly | `Restarting (exit-code) ...` |

**Note:** The `running` state only indicates that the main process is running; it **does not guarantee the application is ready** to accept requests. If the container has a healthcheck, the `starting`, `healthy`, or `unhealthy` outcome is stored in `.State.Health.Status`, which is a separate concept.

## 2. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> created: docker create
    [*] --> running: docker run
    created --> running: docker start
    running --> paused: docker pause
    paused --> running: docker unpause
    running --> exited: docker stop / app exits
    exited --> running: docker start
    running --> restarting: Process exits + restart policy applies
    restarting --> running: Docker restarts container
    restarting --> exited: Retries exhausted / policy stops
    exited --> [*]: docker rm
    created --> [*]: docker rm
```

The diagram illustrates **common paths**, not the entire internal state model. For instance, `docker restart` requests stopping and then restarting the **same container**; do not assume that issuing `docker restart` guarantees you will observe the `restarting` state. The `restarting` state primarily represents automatic restart handling driven by a **restart policy**.

### Commands That Change State

| Command | Meaning and typical state transition |
| --- | --- |
| `docker create IMAGE ...` | Creates a new container in `created` |
| `docker run IMAGE ...` | Combines create and start; container transitions to `running` if the process stays alive, or quickly to `exited` if the program finishes |
| `docker start CONTAINER` | Starts a container that is `created` or `exited` |
| `docker pause CONTAINER` | `running → paused` |
| `docker unpause CONTAINER` | `paused → running` |
| `docker stop CONTAINER` | Requests a controlled process stop; when the process exits, `running → exited` |
| `docker kill CONTAINER` | Sends a signal to the main process; defaults to `SIGKILL`, usually ending in `exited` unless a restart policy applies |
| `docker restart CONTAINER` | Stops and restarts the **same** container, keeping its container identity; differs from automatic restart policies |
| `docker rm CONTAINER` | Removes a stopped container object; afterward no state remains to inspect |

By default, `docker stop` sends a stop signal (`SIGTERM` on Linux unless another `STOPSIGNAL` is configured), waits for the specified grace period, and then sends `SIGKILL` if the process has not exited. Applications should implement signal handling to finish requests, close connections, and flush required data before stopping.

## 3. Understanding Each State and Practical Scenarios

### 3.1. `created`: container declared, not yet running

`docker create` prepares a container object from an image and runtime configuration (command, environment variables, mounts, resource limits, etc.). No main process is executing yet, though the container already has a name/ID and can be inspected with `docker inspect`.

```bash
docker create --name lifecycle-demo busybox:1.36 \
  sh -c 'trap "exit 0" TERM; while :; do echo tick; sleep 2; done'

docker inspect --format '{{.State.Status}}' lifecycle-demo
docker ps -a --filter name=lifecycle-demo
```

Expect the `created` state. The first command may pull the `busybox:1.36` image if no matching local image is present. Docker may pre-configure certain resources during container creation, but **the `sh` program has not started running**.

Separating `docker create` and `docker start` is useful when you want to verify configuration before launching. An important contrast:

```bash
docker run --name one-shot busybox:1.36 echo "done"
docker ps -a --filter name=one-shot
docker rm one-shot
```

The `one-shot` container typically transitions very rapidly from creation to running to `exited` because the `echo` command finishes. `docker run` **does not imply the container will stay in the running state long-term**.

### 3.2. `running`: main process is alive

Start the previously created container:

```bash
docker start lifecycle-demo
docker inspect --format 'status={{.State.Status}} pid={{.State.Pid}}' lifecycle-demo
docker ps --filter name=lifecycle-demo
docker logs --tail 5 lifecycle-demo
```

The expected status output is `running` and `pid` is typically greater than 0. This example prints `tick` every two seconds for easy observation. `docker start` does not attach a terminal to the process by default, so use `docker logs` to view stdout/stderr.

A `running` container can still suffer application-level failures: the HTTP server process remains alive but returns 500 errors, lacks database connectivity, or is not yet ready for traffic. Therefore, running status must be paired with logs, metrics, healthchecks, and application connectivity tests.

### 3.3. `paused`: temporarily freezing execution

```bash
docker pause lifecycle-demo
docker inspect --format 'status={{.State.Status}} running={{.State.Running}} paused={{.State.Paused}}' lifecycle-demo
docker ps --filter name=lifecycle-demo
```

Expect `status=paused` and `paused=true`. On Linux, Docker implements pausing using the cgroups freezer mechanism (implementation differs between cgroup v1 and v2). Processes temporarily stop getting scheduled to run, while retaining their state in memory.

**Pause is not stop:**

- `pause` does not ask the application to exit, does not release all container resources, and does not transition the container to `exited`.
- While paused, operations that require the application to execute (such as handling requests or starting new commands via `docker exec`) may block or fail; socket operations may stall.
- Do not use pause as a substitute for application shutdown, consistent data backup, checkpoint/recovery, or long-term resource throttling. It only temporarily freezes execution.

Resume execution:

```bash
docker unpause lifecycle-demo
docker inspect --format '{{.State.Status}}' lifecycle-demo
docker logs --tail 5 lifecycle-demo
```

Expect the status to return to `running` and `tick` lines to resume appearing. Before calling `docker stop` on a paused container, run `docker unpause` so it has a chance to handle the stop signal.

### 3.4. `exited`: main process has terminated

```bash
docker stop lifecycle-demo
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}}' lifecycle-demo
docker ps -a --filter name=lifecycle-demo
```

Expect `status=exited`. The exit code is usually `0` when the program exits cleanly; the example uses `trap` to handle `TERM` and exit 0. In practice, forced termination or application errors can produce non-zero codes.

The `exited` state **does not mean the container has been deleted**. Its metadata and writable filesystem layer still exist, and you can inspect logs, check the exit code, or start the same container again. When the application starts again, a new process is created; prior process memory is not preserved as it is during a pause.

```bash
docker start lifecycle-demo
docker inspect --format 'status={{.State.Status}} id={{.Id}} pid={{.State.Pid}}' lifecycle-demo
docker stop lifecycle-demo
docker rm lifecycle-demo
```

`docker start` preserves the **container ID** and creation configuration, while launching a **new process**. Removing the container with `docker rm` deletes its dedicated writable data layer; data in Docker named volumes or bind mounts has its own lifecycle, so design persistent storage appropriately for real applications.

### 3.5. `restarting`: Docker is automatically restarting the container

When the main process exits and a **restart policy** instructs Docker to restart it, the Engine may display the container in the `restarting` state during the wait/retry attempt. This state is often very brief; you may not always catch it with manual commands.

An example that intentionally triggers failure with a limited retry count:

```bash
docker run -d --name lifecycle-retry \
  --restart on-failure:2 \
  busybox:1.36 sh -c 'sleep 12; exit 2'

docker inspect --format 'status={{.State.Status}} restarts={{.RestartCount}}' lifecycle-retry
docker ps -a --filter name=lifecycle-retry
```

In this example, the program waits 12 seconds and exits with code 2. Docker can automatically restart it under `on-failure:2` and increment `RestartCount`. Once retries are exhausted, the container settles into `exited`. Before concluding that a restart policy is not working, observe long enough for the process to complete a run and for the policy to act.

To clean up the test container (run only against the container name created in the example):

```bash
docker rm -f lifecycle-retry
```

Depending on the Docker version, conditional restart policies begin monitoring after the container **starts up successfully** (Docker documentation mentions an uptime threshold of around 10 seconds). Using an instantaneously exiting process as an example might prevent learners from seeing the expected restart behavior; the `sleep 12` example makes it easier to observe.

## 4. Restart Policy: What Drives the Restarting State

A restart policy is configured when creating the container with `--restart` or updated via `docker update --restart`.

| Policy | When does Docker attempt to restart? | Notes |
| --- | --- | --- |
| `no` | Does not automatically restart when the process exits | This is the default if no restart policy is configured |
| `on-failure[:max-retries]` | When the main process exits with a **non-zero code** | Can limit retries with `:N`; does not auto-restart after a successful exit |
| `always` | Attempts to restart regardless of exit code, per Engine rules | After a manual stop, the policy is suppressed; container may still restart when the daemon restarts |
| `unless-stopped` | Similar to `always` when not manually stopped | Containers explicitly stopped by the user will not auto-start after a daemon restart |

An example for a service intended to run continuously:

```bash
docker run -d --name background-job \
  --restart unless-stopped \
  busybox:1.36 sh -c 'while :; do sleep 60; done'

docker inspect --format '{{.HostConfig.RestartPolicy.Name}}' background-job
docker inspect --format '{{.RestartCount}}' background-job
docker stop background-job
docker rm background-job
```

**Distinguish three different things:**

1. `docker restart NAME` is an **operator-invoked command** to stop and start an existing container.
2. `--restart on-failure` and other policies are **conditions under which Docker auto-restarts** after the main process exits.
3. Orchestrators like Kubernetes or Docker Swarm have their own lifecycle management mechanisms; the Docker container policies covered here cannot substitute for all rules in those systems.

Docker also has specific behaviors across daemon restarts and manual container stops. When validating production logic, verify the active policy alongside actual Docker Engine logs and events rather than relying on a single `docker ps` snapshot.

## 5. Reading State with docker inspect, docker ps, logs, and events

For an existing container, `docker inspect` provides structured data for troubleshooting:

```bash
docker inspect --format '{{json .State}}' <container-name-or-id>
docker inspect --format 'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' <container-name-or-id>
docker inspect --format 'started={{.State.StartedAt}} finished={{.State.FinishedAt}}' <container-name-or-id>
docker inspect --format 'restarts={{.RestartCount}} policy={{.HostConfig.RestartPolicy.Name}}' <container-name-or-id>
```

| Field | Usage |
| --- | --- |
| `.State.Status` | Lifecycle status name; prefer this in scripts |
| `.State.Running`, `.State.Paused`, `.State.Restarting` | State-related boolean flags; distinguish paused from normal running |
| `.State.ExitCode` | Return code of the main process on its most recent exit; interpret only in proper lifecycle context |
| `.State.Error` | System error recorded by Docker if one occurred |
| `.State.OOMKilled` | Indicates whether the Engine recorded the container being killed due to out-of-memory |
| `.State.Pid` | Main process PID from the Linux Engine's perspective; on Docker Desktop this PID belongs to the Engine environment |
| `.State.StartedAt`, `.State.FinishedAt` | Start and finish timestamps recorded by the Engine |
| `.RestartCount` | Number of times Docker has restarted the container; useful for spotting restart loops |
| `.HostConfig.RestartPolicy` | Restart policy configured on the container |

Examples filtering containers by status:

```bash
docker ps -a --filter status=created
docker ps -a --filter status=running
docker ps -a --filter status=paused
docker ps -a --filter status=exited
docker ps -a --filter status=restarting
```

In another terminal, you can watch events in real time:

```bash
docker events --filter type=container --filter container=lifecycle-demo
```

Then run `start`, `pause`, `unpause`, or `stop` against an existing container to observe the corresponding events. `docker events` continuously streams waiting for events; press `Ctrl+C` to stop watching. If you completed the earlier exercise and deleted `lifecycle-demo`, recreate it before watching.

`docker logs NAME` primarily reads the application's stdout/stderr when supported by the logging driver; logs may not capture errors from **failing to create the task or failing to start the process**. In such cases, inspect the CLI error message, daemon/`containerd` state, and Engine operational logs.

### What do exit codes mean?

| Value | Common interpretation | Additional checks |
| --- | --- | --- |
| `0` | Process exited successfully by convention | Does not prove business logic had no errors; review logs and application intent |
| Non-`0` | Application reported an error or was stopped by a signal, depending on case | Read logs, exit timestamp, signals, restart policy |
| `137` | Often associated with `SIGKILL` (128 + 9) | Check `.State.OOMKilled`, RAM limits, OOM events, and whether someone ran `docker kill` |
| `143` | Often associated with `SIGTERM` (128 + 15), when the process or shell returns that value | Check whether `docker stop` or an intentional shutdown occurred |

Do not conclude a container suffered OOM solely from code `137`. Similarly, do not assume `exited` indicates an error if the container was designed to run a one-time task like a migration job or `hello-world`.

## 6. Lifecycle State vs. Application Health State

Docker can probe an application via `HEALTHCHECK` in a Dockerfile or runtime healthcheck options. When a healthcheck is configured, the main process may still be running while the service check fails.

```mermaid
flowchart LR
    A["State.Status = running"] --> B{"Has HEALTHCHECK?"}
    B -->|No| C["No State.Health"]
    B -->|Yes| D["State.Health.Status"]
    D --> E["starting"]
    D --> F["healthy"]
    D --> G["unhealthy"]
```

Example commands for inspecting a **container that actually has a healthcheck**:

```bash
docker inspect --format '{{.State.Status}}' <container-with-healthcheck>
docker inspect --format '{{.State.Health.Status}}' <container-with-healthcheck>
```

If a container does **not** have a healthcheck, the `.State.Health` field may not exist; do not assume the second command always returns `healthy`. In standalone Docker Engine, the `unhealthy` status **does not automatically cause a restart policy to restart the container**: restart policies primarily depend on the main process exiting.

This matters when operating APIs: a container that is `running` yet `unhealthy` may require checking readiness, database dependencies, environment variables, listening ports, or healthcheck design rather than repeatedly calling `docker restart`.

## 7. Common Troubleshooting Scenarios

| Symptom | Possible explanation | Appropriate verification steps |
| --- | --- | --- |
| `docker run -d` immediately shows `exited` | Main process finished or crashed right after starting | `docker ps -a`, `docker logs`, `docker inspect` |
| Stuck in `created`, `docker start` fails | Invalid mount, permissions, runtime config, image/entrypoint, or cgroup limits | Read full error from `docker start`, `.State.Error`, and daemon logs |
| `paused`, application unresponsive | Processes are frozen | `docker inspect` checking `.State.Paused`; use `docker unpause` if appropriate |
| Repeatedly `restarting`, service never comes up | Application keeps exiting and restart policy triggers | `.RestartCount`, `.State.ExitCode`, `docker logs`, and restart policy |
| `running` but healthcheck reports `unhealthy` | Process is alive but probe fails | `.State.Health`, application logs, healthcheck config, and dependency connectivity |
| Container has `exit=137` | Could be manual kill, exceeding RAM limit, or another cause | `.State.OOMKilled`, host logs, cgroups, operation logs |
| `docker start` cannot find old container | Container was removed, or CLI is targeting a different Engine | `docker ps -a`, `docker context show`, check `--rm` |
| Image updated but `docker restart` still runs old app | Restart only re-runs the existing container with its old filesystem/config | Recreate container from the new image; with Compose typically use `docker compose up -d` after updates |

**Read errors in order:** verify the right Docker context → check whether the container name/ID exists → retrieve `State.Status` → inspect `State.ExitCode`, `State.Error`, `RestartCount` → read logs and events. This avoids changing configurations or deleting data before determining why the container stopped.

## 8. Connection to Docker Compose and Persistent Data

In Compose, a service can declare a restart policy:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sh", "-c", "while :; do sleep 60; done"]
    restart: unless-stopped
```

This example illustrates a service named `worker`. Running `docker compose up -d` creates/starts containers matching the configuration; `docker compose ps -a` shows their states. When configuration or images change, Compose may **recreate** containers; this differs from `docker compose restart`, which mainly restarts existing containers and does not apply every new configuration change.

Operators need to distinguish:

- **Restarting** a container: reuses existing metadata/configuration and writable layer (as long as the container has not been deleted).
- **Recreating**: deletes/replaces the container with a new object; new configuration and image take effect, though data stored solely in the old writable layer can be lost.
- **Persistent data**: use appropriate named volumes or bind mounts; data has a lifecycle independent of the container, which must be kept in mind when running `docker compose down -v` or deleting volumes manually.

For long-running services, combine restart policies, healthchecks, logging, resource limits, and managed volumes to evaluate both **process lifecycle** and **actual service availability**.

## 9. Self-Check Questions and Exercise

1. Why does a container in the `created` state appear in `docker ps -a` yet have no application process running?
2. A container is `running` and you call `docker pause`. What happens to the processes, RAM, and pending requests? Why should you `unpause` before performing further lifecycle operations?
3. After `docker stop`, when can you start the same container again? Which operation actually deletes the container object?
4. Why are `docker restart` and the `restarting` state not identical concepts?
5. Suppose a container has `State.Status=running` but `State.Health.Status=unhealthy`. What should you check before concluding deployment succeeded?
6. A container is continuously `restarting` and `RestartCount` keeps increasing. Which fields and logs help determine whether it is an application error or a configuration issue?
7. Why is `exit=137` insufficient on its own to confirm the application was OOM-killed?

**Hands-on Exercise:** Create a container named `lifecycle-demo` with `docker create`, observe `created`; perform `start → pause → unpause → stop → start → stop`, recording the output of `docker inspect --format '{{.State.Status}}' lifecycle-demo` at each step. Then remove it with `docker rm lifecycle-demo`. Finally, run the `--restart on-failure:2` container from Section 3.5, watch `RestartCount`, and explain when it transitions to `restarting` and `exited`.

## References

- [Docker Docs — Container lifecycle](https://docs.docker.com/engine/containers/start-containers-automatically/): automatic restart policies and the effect of manual stops.
- [Docker CLI — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): states in container listings and the `status` filter.
- [Docker CLI — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): `State` details and using `--format`.
- [Docker CLI — docker container pause](https://docs.docker.com/reference/cli/docker/container/pause/) and [unpause](https://docs.docker.com/reference/cli/docker/container/unpause/): mechanism for pausing and resuming processes.
- [Docker CLI — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/) and [restart](https://docs.docker.com/reference/cli/docker/container/restart/): controlled stopping and restarting containers.
- [Docker Docs — Dockerfile HEALTHCHECK](https://docs.docker.com/reference/dockerfile/#healthcheck): distinguishing process state from health checks.
- [Docker Docs — Compose file services](https://docs.docker.com/reference/compose-file/services/#restart): the `restart` field in service definitions.
