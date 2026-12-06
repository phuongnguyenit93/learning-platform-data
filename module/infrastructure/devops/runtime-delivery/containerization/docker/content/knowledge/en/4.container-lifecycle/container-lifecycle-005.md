# Stopping, Restarting, and Force-Terminating Containers

A container may be serving traffic, paused, exited, or being restarted by Docker according to a policy. When performing maintenance, releasing a new version, or handling incidents, choosing the right operation—**stop (`stop`), start/restart (`start`/`restart`), or force-terminate (`kill`)**—determines whether the application has time to close connections, finish work, and persist data.

This lesson belongs to the **Container Lifecycle** chapter of the `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER` module. It bridges knowledge of Docker Engine, images, containers, networks, and volumes with safe deployment practices, resource control, system observability, and troubleshooting. The focus is on the lifecycle of **containers managed by Docker Engine**, especially Linux containers; OS signals and timeouts may differ on Windows containers or other runtimes.

## 1. Understanding Container State and Lifecycle Correctly

An **image** is a template used to create containers. A **container** is an instance with an ID, runtime configuration, writable filesystem layer, mounts, networks, and state. Docker creates a container when `docker create` or `docker run` is called; stopping a container does not mean deleting that container object.

Common states observed via `docker ps -a` and `docker inspect` include:

| State | Common meaning | Action to take |
| --- | --- | --- |
| `created` | Container has been created, but the main process has not run | Use `docker start` to launch it |
| `running` | The container's main process is running | Observe, `stop`, `restart`, or send signals if needed |
| `paused` | Processes are temporarily frozen by the runtime/cgroup mechanism | Use `docker unpause` before resuming normal handling |
| `restarting` | Docker is executing a restart under its management mechanism | Check exit code, logs, and restart policy |
| `exited` | Main process has terminated and the container is currently not running | Inspect reason, `start` again, or `rm` if unneeded |
| `dead` | Residual error state where Docker has not fully cleaned up the container | Investigate daemon/runtime and follow appropriate recovery steps |

The `running` state only indicates the main process is alive; it **does not guarantee the application is healthy**. If a healthcheck exists, `State.Health.Status` (e.g., `healthy`, `unhealthy`, `starting`) reflects a separate layer of status and does not automatically drive container lifecycle transitions in standalone Docker Engine.

```mermaid
stateDiagram-v2
    [*] --> Created: docker create
    Created --> Running: docker start
    Running --> Exited: stop / kill / process exit
    Exited --> Running: docker start
    Running --> Running: docker restart\n(stop then run same container)
    Running --> Paused: docker pause
    Paused --> Running: docker unpause
    Exited --> [*]: docker rm
```

The diagram outlines the main transitions; `docker run` combines create and start, while `docker restart` can also start a stopped container. Docker also has transitional and error states not all depicted here.

### Frequently Confused Commands

| Command | Effect | Deletes container? | Creates new container? |
| --- | --- | --- | --- |
| `docker create IMAGE` | Creates a container without running it | No | Yes |
| `docker run IMAGE` | Creates and starts a new container | No (unless `--rm` is added, after exit) | Yes |
| `docker stop CONTAINER` | Requests stop with a grace timeout | No | No |
| `docker start CONTAINER` | Runs an existing stopped container | No | No |
| `docker restart CONTAINER` | Stops and restarts an existing container; can also start a stopped one | No | No |
| `docker kill CONTAINER` | Sends a signal to the main process; defaults to `SIGKILL` on Linux | No | No |
| `docker pause CONTAINER` | Freezes processes while container is running | No | No |
| `docker rm CONTAINER` | Removes a stopped container object | Yes | No |
| `docker rm -f CONTAINER` | Force-terminates a running container and removes it | Yes | No |

Core takeaway: **`restart` is not `recreate`**. Restarting the same container preserves its ID and most configuration assigned at creation. If you rebuild the image or change runtime configuration, consider recreating the container according to your release workflow.

## 2. `docker stop`: Stopping with Time for Cleanup

Example:

```bash
docker stop my-api
```

In Docker Engine for Linux, the normal stop flow is:

1. Docker sends the **stop signal** to the container's main process (PID 1 in its isolated PID namespace). By default this is usually `SIGTERM`; it can be changed via `STOPSIGNAL` in the Dockerfile or `--stop-signal` when creating the container.
2. Docker waits up to the configured grace period for the application to exit on its own.
3. If the main process has not exited once the timeout expires, Docker forces termination, usually via `SIGKILL` on Linux.
4. The container transitions to a stopped state; Docker records the exit code and state metadata.

```mermaid
sequenceDiagram
    participant Operator as Operator
    participant Engine as Docker Engine
    participant App as Main process (PID 1)
    Operator->>Engine: docker stop my-api
    Engine->>App: Stop signal (usually SIGTERM)
    alt App cleans up and exits in time
        App-->>Engine: Exit code
        Engine-->>Operator: Container stopped
    else Timeout expires
        Engine->>App: Force terminate (usually SIGKILL)
        Engine-->>Operator: Container force-stopped
    end
```

The default wait time for `docker stop` depends on the platform and configuration. On Linux it is typically **10 seconds**; Windows containers may have a different default, often **30 seconds**. Set an explicit timeout whenever cleanup duration matters to your system.

```bash
# Give the application up to 30 seconds to wrap up work
docker stop --timeout 30 my-api

# Equivalent shorthand
docker stop -t 30 my-api
```

`--timeout` is the **wait duration before using forced termination**, not a delay timer forcing the container to wait a full 30 seconds. If the process exits in 1 second, the command finishes early. On Docker CLI versions supporting it, `-1` waits indefinitely, though this risks hanging the operation if the application never exits.

For an HTTP application, a graceful shutdown typically includes: stopping acceptance of new requests, allowing in-flight requests time to finish, closing listeners, stopping workers, flushing necessary buffers/logs, and releasing connections. These actions **must be implemented by the application**; Docker only sends the signal and waits.

### Custom stop signals

A Dockerfile can declare:

```dockerfile
STOPSIGNAL SIGTERM
```

At container creation, you can specify another signal if the application is genuinely designed to handle it:

```bash
docker run -d \
  --name my-api \
  --stop-signal SIGINT \
  --stop-timeout 25 \
  my-api-image:1.0
```

`--stop-signal` and `--stop-timeout` are settings bound to the container at creation time. Verify which signal the application handles; specifying an arbitrary signal name does not automatically teach the application how to shut down gracefully.

### Why PID 1 matters so much

In typical Linux containers with their own PID namespace, Docker sends the stop signal to the **main process**, usually PID 1 inside the container. If the Dockerfile uses **exec form**:

```dockerfile
CMD ["node", "server.js"]
```

then the Node.js process is typically the main process and receives the signal directly. With **shell form**:

```dockerfile
CMD node server.js
```

Docker may launch `/bin/sh -c ...` as the main process; shells do not always forward signals to child processes. Consequently, receiving `SIGTERM` and cleaning up may not occur as expected.

If a startup script is required, a common pattern is using `exec` so the shell hands over its slot to the application process:

```sh
#!/bin/sh
set -e

# Prepare required configs or data...
exec node server.js
```

Applications that spawn multiple child processes also need zombie reaping and signal forwarding. Where appropriate, `docker run --init` adds a tiny init process to handle signal forwarding and child reaping.

## 3. `docker start` and `docker restart`: Re-running the Same Container

**`docker start`** is used when a container already exists and is in a startable state:

```bash
docker start my-api

# View running and stopped containers
docker ps -a
```

This command reuses the existing **container ID, creation configuration, mounts, ports, and writable layer**. A new process starts per the `ENTRYPOINT`/`CMD` attached when the container was created. Mounted volumes retain their own lifecycle; data on a volume normally persists after the container stops.

**`docker restart`** can refresh an application process, for example after a service becomes unresponsive or when connections need to be closed and reopened:

```bash
docker restart my-api

# Set timeout for the stop phase
docker restart --timeout 25 my-api
```

For a running container, Docker stops and then starts **that exact container**; it does not assign a new ID. For a stopped container, Docker can start it. The command only guarantees Docker's operation completed under Engine rules—**it does not prove the API is ready for traffic**. Verify logs, healthchecks, or readiness endpoints according to application characteristics.

### Restart does not apply a new image or new configuration

Suppose `my-api` was created from `my-api-image:1.0`. Later, CI builds a new image and re-tags it with the same `my-api-image:1.0`. Running:

```bash
docker restart my-api
```

still starts the old container with the image contents used when that container was created, along with its creation-time config. Docker **does not automatically swap the container's filesystem and metadata just because a tag changed**.

To adopt a new image or configuration, you must **create a new container** following an appropriate deployment strategy; in Compose you can use `docker compose up -d --build` and verify whether changes caused the service to be recreated, or force recreation with `--force-recreate` when warranted. Before replacing a stateful container, ensure critical data lives in a volume or external storage.

### Start/restart and data

| Data or config type | After `docker stop` + `docker start` or `docker restart` | After deleting the container and creating a new one |
| --- | --- | --- |
| **Container writable layer** | Usually preserved because it is the same container | Lost when the old container is deleted |
| **Named volume** | Persists and continues to be used if still mounted | Usually persists unless volume is deleted; must be mounted to the new container |
| **Bind mount** | Host data remains, subject to permissions and path | Host data remains unless deleted externally |
| **Ports, env, mounts, limits set at creation** | Retains old container configuration | Can be changed in the new container |
| **Image used at creation** | Retains base image/layers bound to the old container | New container uses the image selected at creation time |

Do not confuse data remaining in an **old container's** writable layer with the durability required for production. Data needing recovery, backup, and migration across releases should use explicitly designed storage.

## 4. `docker kill`: Sending Signals and Force-Termination

In Linux containers:

```bash
docker kill my-api
```

Docker sends **`SIGKILL` by default** to the main process. The kernel does not allow applications to catch, ignore, or delay `SIGKILL`, so the application typically cannot finish cleanup tasks as it would when receiving `SIGTERM`.

The `docker kill` command literally means **send a signal**; not every invocation is an immediate forced kill. For example:

```bash
# Send SIGTERM via docker kill; the application can catch and handle it
docker kill --signal SIGTERM my-api

# Request immediate termination on Linux
docker kill --signal SIGKILL my-api
```

When sending `SIGTERM` via `docker kill`, Docker does not execute the same **wait-then-SIGKILL** sequence as `docker stop`; it sends the signal and the process reacts per application design. Hence, `docker stop` is usually preferable when a time-bounded stop is desired.

**When should `docker kill` be used?** When a process ignores the stop signal, is wedged and requires rapid recovery, or when incident response procedures confirm immediate termination is required. When circumstances permit, save logs and check processes, connections, and the risk of losing in-flight work beforehand.

### `docker rm -f` vs. `docker kill`

```bash
docker kill my-api
```

Terminates the process; **the container object generally remains** for viewing logs, inspecting status, and potentially running `start` again.

```bash
docker rm -f my-api
```

Force-terminates the container if running **and removes the container object**. This can discard the container's writable layer; therefore, do not use it as a first resort if diagnostics or data preservation are needed. Named volumes are not removed by default by `docker rm -f`; volume-removal flags carry different consequences and should be checked separately.

If a container is already stopped and no longer needed:

```bash
docker rm my-api
```

This removes the old container. Deletion is not a mandatory part of stopping.

## 5. Choosing the Right Operation by Scenario

| Scenario | Recommended action | Explanation |
| --- | --- | --- |
| Planned maintenance, need to finish in-flight requests | `docker stop --timeout N` | Gives the process time for graceful shutdown |
| Container is stopped, want to run old configuration again | `docker start` | Reuses the same container |
| Need to refresh the process without changing image/config | `docker restart --timeout N` | Stops and restarts the same container |
| Process is unresponsive and must stop immediately | `docker kill` after assessing impact | Sends `SIGKILL` by default; no wait for cleanup |
| Want to freeze temporarily without letting the app exit | `docker pause` / `docker unpause` | Differs from stopping; does not restart the process from scratch |
| Just released a new image/configuration | Deploy a **new container** | `restart` does not swap the old container's image or metadata |
| Container is stopped, need to delete the object | `docker rm` | Releases the container, mindful of its writable layer |
| Need to force-delete even a running container | `docker rm -f` as an intentional decision | Force-stops and deletes; harder to inspect state afterward |

For user-facing systems, also account for **traffic**: a successful `docker stop` does not mean a load balancer stopped sending new requests. You need proper readiness checks, connection draining, request timeouts, and client retry handling.

## 6. Reading Evidence: Status, Exit Code, Logs, and Timestamps

### 6.1. Viewing status

```bash
# Running containers
docker ps

# Include stopped containers
docker ps -a

# Filter for a specific container name
docker ps -a --filter "name=^/my-api$"

# View structured status information
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} started={{.State.StartedAt}} finished={{.State.FinishedAt}}' \
  my-api
```

In the Go template output, `ExitCode` shows the exit code recorded by Docker, `OOMKilled` flags whether the Engine recorded an OOM kill event, and `StartedAt`/`FinishedAt` help establish timing. For a running container, the exit code may not reflect the latest run because the process has not exited yet.

### 6.2. Reading logs and events

```bash
# Container logs remain readable after stopping, if supported by the logging driver
docker logs --timestamps --tail 100 my-api

# Watch container-related events in another terminal
docker events --filter "container=my-api"
```

Docker logs help determine whether the application logged `SIGTERM`, performed cleanup, closed listeners, or hit shutdown errors. `docker events` helps track stop, die, restart, and state changes; it primarily observes events occurring while you watch and does not replace a long-term audit log system.

### 6.3. Interpreting exit codes properly

| Common value | Suggested meaning on Linux | What to verify |
| --- | --- | --- |
| `0` | Process exited successfully per application convention | Did it actually finish required work? |
| `1` or other non-zero code | Process exited due to error or returned a failure code | Application logs and custom exit code conventions |
| `137` (`128+9`) | Typically related to process termination by `SIGKILL` | Was it `docker kill`, `stop` timeout, OOM, or another event? |
| `143` (`128+15`) | Typically related to `SIGTERM` | Did the app catch the signal and pick a different exit code? |

`137` is **not sufficient to conclude the container hit OOM**. Check `.State.OOMKilled`, cgroup memory events, kernel logs, and resource metrics where access permits. Conversely, an app with a `SIGTERM` handler can intentionally exit with `0`; thus the exit code alone does not prove how it stopped.

When a container keeps restarting, also check `RestartCount`, `State.Error`, `State.OOMKilled`, logs, and resources:

```bash
docker inspect --format \
  'restarts={{.RestartCount}} error={{.State.Error}} oom={{.State.OOMKilled}}' \
  my-api

docker stats --no-stream my-api
```

`docker stats` reflects resource usage at the moment of sampling and does not prove consumption at the time of an earlier failure.

## 7. Hands-On Lab: Handling `SIGTERM`, Graceful Shutdown, and Forced Termination

This section creates **a test container** running a small Python program that handles signals. You can run it on a Docker Engine supporting Linux containers from a terminal with Docker permissions. Steps only operate on the container created by the exercise; do not reuse this name if an important container already holds it.

### 7.1. Prepare the application code

Create a separate directory containing `app.py`:

```python
import signal
import time

stopping = False


def request_shutdown(signum, frame):
    global stopping
    print(f"Received signal {signum}; starting graceful shutdown", flush=True)
    stopping = True


signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

print("Application running; waiting for signal", flush=True)

while not stopping:
    time.sleep(0.2)

# Simulate closing connections, flushing buffers, or finishing tasks.
print("Cleaning up...", flush=True)
time.sleep(2)
print("Cleanup complete; exiting with code 0", flush=True)
```

The program catches `SIGTERM` or `SIGINT` via a handler, waits at most one loop tick, and runs a 2-second sample cleanup step. This is an illustrative example; real applications must manage in-flight requests, transactions, and their own shutdown deadlines.

Create a `Dockerfile` in the same directory:

```dockerfile
FROM python:3.12-alpine

WORKDIR /app
COPY app.py /app/app.py

# Exec form so Python is the main process and receives signals directly.
CMD ["python", "-u", "/app/app.py"]
```

### 7.2. Build and run the container

```bash
docker build -t lifecycle-demo:1 .

docker run -d \
  --name lifecycle-demo \
  --stop-timeout 5 \
  lifecycle-demo:1

docker ps --filter "name=^/lifecycle-demo$"
docker logs lifecycle-demo
```

For this app, `--stop-timeout 5` is comfortably larger than the ~2-second simulated cleanup time. You should see the log "Application running; waiting for signal".

### 7.3. Stop gracefully and verify state

```bash
docker stop --timeout 5 lifecycle-demo

docker logs lifecycle-demo

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  lifecycle-demo
```

Expected output includes logs "Received signal 15", "Cleaning up...", and "Cleanup complete; exiting with code 0"; status `exited` with exit code `0`. This interpretation is based on Linux and this test program; not every application exits with `0` after `SIGTERM`.

### 7.4. Restart the same container

```bash
docker start lifecycle-demo

docker inspect --format \
  'id={{.Id}} status={{.State.Status}}' lifecycle-demo

docker restart --timeout 5 lifecycle-demo

docker logs --tail 15 lifecycle-demo
```

`docker start` re-runs the Python program inside the existing container. `docker restart` stops the process with a signal and then starts a new process **inside the same container object**. Logs may contain multiple "Application running" and "Cleaning up" lines from previous runs.

### 7.5. Compare with forced termination

```bash
docker kill --signal SIGKILL lifecycle-demo

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  lifecycle-demo

docker logs --tail 20 lifecycle-demo
```

After `SIGKILL`, the program typically **does not print cleanup lines for the killed run** because it gets no opportunity to handle the signal. On Linux, the exit code is usually `137`, and `OOMKilled` is usually `false` when triggered manually rather than by kernel OOM.

Remember that logs retain history: cleanup lines from an earlier `restart` may still appear. Correlate timestamps/runs carefully to avoid mistakenly thinking `SIGKILL` allowed the program to clean up.

### 7.6. Properly clean up test resources

```bash
# Container is stopped; remove the container object
docker rm lifecycle-demo

# Test image can be removed when no longer needed
docker image rm lifecycle-demo:1
```

If the container has not stopped because an earlier command failed, check with `docker ps -a` and handle only the test container. Never apply forced operations to other system containers.

## 8. Graceful Shutdown and Timeouts in Deployment

A system with web APIs, background workers, message queues, and databases often needs different shutdown handling per component. Even though all use Docker, whether a timeout suffices depends on application behavior:

| Workload type | Work needed on stop signal | Consequence of premature `SIGKILL` |
| --- | --- | --- |
| Web API | Stop accepting new requests, finish in-flight requests, close listener | Lost responses, mid-flight connection drops |
| Queue consumer | Stop pulling new jobs, finish or requeue active job | Duplicate job execution, incomplete work |
| Batch job | Save checkpoint or progress state | Must restart from scratch or leave partial data |
| Database | Flush journals/buffers per DB engine rules, close connections | Longer recovery times, possible loss of unpersisted data depending on config |
| Reverse proxy | Drain connections and stop accepting new traffic | Users experience connection resets |

Timeouts should not be set "as long as possible" blindly. Excessively long timeouts delay deployments and incident recovery; overly short timeouts prevent applications from ensuring data consistency. Choose timeouts based on request timeouts, workload nature, peak load, and shutdown testing.

In load-balanced systems, the workflow usually follows: **mark unhealthy/not ready → stop routing new traffic → wait for active connections/jobs to finish → send stop signal → verify state**. Docker Engine does not automatically coordinate full traffic draining with external load balancers.

## 9. Restart Policy: When Does Docker Restart Automatically?

`docker restart` is a **manual command**; a **restart policy** is a configuration telling Docker Engine whether to automatically start a container under specific conditions.

Example creating a container with a policy:

```bash
docker run -d \
  --name worker-demo \
  --restart on-failure:3 \
  my-worker-image:1.0
```

Or updating the policy on an existing container:

```bash
docker update --restart unless-stopped worker-demo
```

| Policy | Purpose | Things to understand |
| --- | --- | --- |
| `no` | Do not auto-restart (default if unset) | Run `start` manually when needed |
| `on-failure[:max-retries]` | Restart when the process exits non-zero, optionally capped | Does not auto-start merely because the daemon restarted; fits certain error-handling workloads |
| `always` | Docker attempts to restart the container whenever it stops, per policy rules | Manual stop generally suppresses the policy until the container or daemon is restarted per matching behavior |
| `unless-stopped` | Similar to `always` but respects manual stops across daemon restarts | Fits services meant to stay running across reboots unless explicitly stopped |

**Note on manual state:** When an operator calls `docker stop` on a container with a restart policy, Docker does not immediately restart it via the policy. Automatic startup upon daemon restart depends on the policy; `always` differs from `unless-stopped` in how it treats containers that were manually stopped.

Restart policies **do not replace healthchecks** and cannot fix an app that stays `running` while unresponsive. A container repeatedly restarting due to misconfiguration, missing secrets, lost database connectivity, or OOM creates a **restart loop**. Inspect `RestartCount`, exit codes, logs, and dependencies; do not simply raise retry counts.

If a container can auto-restart by policy, avoid running `docker kill` experiments on production services without accounting for Docker restarting it and altering diagnostic evidence. In the Section 7 lab, we omitted a restart policy so observation remained straightforward.

## 10. Equivalent Operations in Docker Compose

For multi-service systems, Compose provides **project/service**-level operations, while still managing container lifecycles on the selected Docker Engine underneath.

Example `compose.yaml`:

```yaml
services:
  api:
    image: my-api-image:1.0
    stop_signal: SIGTERM
    stop_grace_period: 30s
    restart: unless-stopped
    ports:
      - "127.0.0.1:8080:8080"
```

In this example, `stop_signal` sets the stop signal, `stop_grace_period` grants cleanup time, and `restart` expresses the **container restart policy** in Compose syntax. This is a sample config; `my-api-image:1.0` and actual ports must match your real application.

| Compose command | Primary effect | Automatically applies new image/config? |
| --- | --- | --- |
| `docker compose stop` | Stops service containers while keeping container objects | No |
| `docker compose start` | Starts already-created, stopped service containers | No |
| `docker compose restart` | Stops and restarts existing service containers | No; edits in `compose.yaml` may not be applied |
| `docker compose kill` | Sends a signal, defaulting to `SIGKILL` on Linux | No |
| `docker compose up -d` | Creates/starts services and recreates when config or image changes per Compose rules | Potentially |
| `docker compose up -d --build` | Builds images before starting/updating services | Potentially |
| `docker compose down` | Stops and removes project containers and networks (per Compose rules) | Not a restart operation |

Example stopping and restarting only the `api` service:

```bash
docker compose stop api
docker compose start api

# Restart the service using its current configuration
docker compose restart api
```

If you just modified environment variables, image, or mounts in `compose.yaml`, run the update/recreate workflow:

```bash
docker compose up -d --build api

# When you need to explicitly ensure this service is recreated
docker compose up -d --force-recreate api
```

`docker compose down` can affect other services in the project and remove associated networks. Named volumes are not removed by default, though they will be affected if volume-removal flags are passed. Therefore, do not use `down` as a default shortcut to "quickly restart" a user-facing service.

Compose targets whichever daemon and context the CLI has selected. If the context points to a remote Engine, containers stopped/restarted/killed **reside on that remote Engine**, so verify the endpoint before operating.

## 11. Troubleshooting When Containers Stop or Restart Repeatedly

### Scenario A: `docker stop` waits until timeout expires

**Symptom:** command hangs for nearly the entire configured wait time, then the container terminates with a code commonly suggesting `SIGKILL`.

**Possibilities:** application does not catch `SIGTERM`; PID 1 is a shell that does not forward signals; handler hangs waiting on a lock or long request; cleanup takes longer than the stop timeout.

**Checks:**

```bash
docker inspect --format \
  'path={{.Path}} args={{json .Args}} stopSignal={{.Config.StopSignal}}' \
  my-api

docker logs --timestamps --tail 100 my-api
```

**Resolution:** verify exec-form `CMD`/`ENTRYPOINT`, signal handlers, shutdown logs, request deadlines, and appropriate grace periods. If you need to change `--stop-timeout` baked in at creation, consider recreating the container with updated settings; you can also specify a timeout directly on an immediate `docker stop` command.

### Scenario B: `docker restart` succeeds yet the service remains broken

**Possibilities:** application has a configuration or external dependency error; server is not ready; healthcheck is failing; memory limit is too small; an old image is still in use.

**Checks:** `docker inspect`, `docker logs`, healthcheck, resources, image ID used by the container, and test requests to the readiness endpoint.

**Resolution:** fix the root cause, update image/configuration, and recreate the container if needed. Repeating `docker restart` on the same config will not fix underlying errors.

### Scenario C: container keeps restarting automatically

**Possibilities:** restart policy combined with an erroring exit; missing secrets; port conflict; startup failure; OOM or dependency failure.

**Checks:**

```bash
docker inspect --format \
  'restartPolicy={{json .HostConfig.RestartPolicy}} restartCount={{.RestartCount}}' \
  my-api

docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  my-api

docker logs --tail 100 my-api
```

**Resolution:** investigate why the process is exiting. While fixing the bug, you may intentionally stop the container per procedure so auto-restart behavior does not interfere with inspection.

### Scenario D: container does not stop even with `SIGKILL`

Normally `SIGKILL` forces Linux processes to terminate, yet a process in uninterruptible sleep (`D` state, often waiting on certain kernel I/O operations) may not be cleaned up immediately. Runtime/daemon bugs, filesystem issues, storage driver failures, or host problems can also cause Docker commands to error.

**Resolution:** inspect daemon status, kernel logs, process states, and storage/host health per administrative privileges. Do not assume every case is fixed by repeating `docker kill`, and do not reboot the host without evaluating impact on other workloads.

### Scenario E: command targets the wrong container/host

If a user has multiple Docker contexts or Docker Desktop/remote Engines, running `docker stop api` might stop a container named `api` in an unintended environment.

Before making changes:

```bash
docker context show
docker context inspect
docker info
docker ps --filter "name=^/my-api$"
```

When working in sensitive environments, specify the context explicitly:

```bash
docker --context staging ps
docker --context staging stop my-api
```

This example targets a container on the `staging` Engine; run only after confirming it is the intended environment and the container is authorized to be stopped.

## 12. Operational Checklist Before and After Stopping Containers

Before stopping, verify **daemon/context, container ID, application, and reason for the action**. Assess uncompleted data, connected users, restart policies, and traffic routing. Where possible, collect logs, resource metrics, and readiness state before making changes.

During execution, prefer `docker stop` with a timeout sufficient for shutdown; use `docker restart` when you need to re-run the same container; use `docker kill` only when forced termination is justified. For image/config changes, deploy a new container so the intended version takes effect.

Afterward, inspect `docker ps -a`, `docker inspect`, `docker logs`, healthcheck/readiness, and actual service behavior. For recurring incidents, document the exit code, OOM or signal cause, stop duration, and remediation so future deployments can adjust accordingly.

## 13. Self-Check Questions

1. Why is `docker stop` preferred over `docker kill` during maintenance of a web API processing live requests?
2. When running `docker stop --timeout 30`, does Docker always wait a full 30 seconds? What happens if the app has not exited by the deadline?
3. Why do PID 1 and exec-form `CMD`/`ENTRYPOINT` affect an application's ability to receive signals?
4. How do `docker start`, `docker restart`, and `docker run` differ regarding creating new containers and preserving container IDs?
5. After rebuilding an image with the same tag, why can `docker restart` still run old code?
6. Does `docker kill --signal SIGTERM` behave identically to `docker stop`?
7. Is exit code `137` enough to prove a container was OOM-killed by the kernel? What additional evidence should you check?
8. How do a container's writable layer, bind mounts, and named volumes behave across `stop`, `restart`, and container removal?
9. How does `restart: unless-stopped` in Compose differ from manually running `docker compose restart`?
10. When a container is `running` yet healthcheck is `unhealthy`, will `docker restart` definitely fix the error?
11. For a worker reading a message queue, what job-processing issues can immediate termination with `SIGKILL` cause? What design reduces that risk?
12. Why must you check Docker context before using `stop`, `kill`, or `rm -f` in multi-host environments?

**Takeaway:** `docker stop` sends a stop signal and gives the application time to clean up; `docker start` runs an existing container; `docker restart` stops and re-runs the **same container**; `docker kill` sends a signal and defaults to forcing termination with `SIGKILL` on Linux. Safe lifecycle management requires proper signal handling in the application, appropriate timeouts, understanding restart policies, protecting data, and verifying actual service health.
