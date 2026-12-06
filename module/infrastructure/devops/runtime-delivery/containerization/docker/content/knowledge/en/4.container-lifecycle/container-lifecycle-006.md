# Pausing and Resuming Processes with docker pause and docker unpause

## Learning Objectives

After this lesson, you will be able to:

- Describe accurately the effect of `docker pause` and `docker unpause` on processes inside a running container.
- Explain the role of the **freezer cgroup** on Linux, distinguishing pausing processes from sending a stop signal or terminating processes.
- Observe the `paused` state via `docker ps`, `docker inspect`, and logs, while confirming the container retains its identity and allocated memory.
- Analyze the impact of pausing on CPU, RAM, network connections, background jobs, timeouts, and dependent services.
- Practice pausing/resuming using the Docker CLI and Docker Compose, troubleshoot common errors, and know when not to use pause.

## 1. Placing pause/unpause in the Container Lifecycle

A Docker container is created from an image and has a **main process**. While the main process is running, the container is typically in the `running` state. Docker lets you temporarily suspend a container's processes **without terminating them**:

- `docker pause CONTAINER`: freezes running processes inside the container.
- `docker unpause CONTAINER`: unfreezes them so the processes become eligible for Linux kernel scheduling again.

A simplified state transition diagram:

~~~mermaid
stateDiagram-v2
    [*] --> created: docker create
    created --> running: docker start
    running --> paused: docker pause
    paused --> running: docker unpause
    running --> exited: docker stop / main process exits
    exited --> running: docker start
    exited --> [*]: docker rm
~~~

Within this lifecycle, **paused does not mean exited**. The container still exists, the main process has not been intentionally terminated, and associated objects such as the writable layer, mounts, volumes, and network attachments remain intact.

In `docker inspect`, a paused container can simultaneously display:

~~~text
State.Status  = "paused"
State.Running = true
State.Paused  = true
~~~

Here `Running=true` reflects that the container's process has not terminated; to determine whether the container is paused, inspect `Status` or `Paused`. Once unpaused successfully, `Status` normally returns to `running` and `Paused=false`.

> **Key idea:** Pause temporarily prevents processes from continuing execution; unpause lets them resume. Neither operation creates a new container, restarts the application, or saves a state snapshot.

## 2. Under the Hood: Freezer Cgroup Instead of Killing Processes

On Linux, Docker relies on the **control groups (cgroups) freezer mechanism**. A cgroup is a group of processes managed by the Linux kernel; the freezer enables the operating system to suspend execution of processes in that group and resume them later.

A visual representation:

~~~mermaid
flowchart TD
    CLI["docker pause api"] --> DAEMON["Docker Engine / container runtime"]
    DAEMON --> FREEZE["Linux cgroup freezer<br/>Freeze process group"]
    FREEZE --> P1["Main process"]
    FREEZE --> P2["Worker / child process"]
    FREEZE --> P3["Related threads"]
    CONTINUE["docker unpause api"] --> THAW["Thaw / unfreeze state"]
    THAW --> P1
    THAW --> P2
    THAW --> P3
~~~

When a container is paused:

1. Docker instructs the runtime/kernel to move the container's process group into the frozen state.
2. Processes in that group stop executing while paused; they stop handling requests or running CPU loops.
3. Processes **do not receive a regular application shutdown request** like `SIGTERM` merely because you called `docker pause`.
4. When `docker unpause` is called, the freeze is lifted and processes can continue executing from their existing state, subject to CPU scheduling and system conditions.

How this differs from Unix/Linux **`SIGSTOP`/`SIGCONT`**: sending traditional stop signals operates at the process level with signal semantics; Docker uses the freezer cgroup to suspend **the entire group**. In this way, application processes do not need to know they were frozen and cannot handle a custom signal to reject pausing. Likewise, calling `docker unpause` does not send a restart signal to the application.

### Cgroup v1 and v2

Depending on the host, the freezer may be exposed differently:

| Cgroup platform | Common representation | Meaning |
| --- | --- | --- |
| **Cgroup v1** | Freezer controller, `freezer.state` file | States corresponding to freezing/thawing the process group. |
| **Cgroup v2** | `cgroup.freeze` file, `frozen` field in `cgroup.events` | `cgroup.freeze=1` requests freezing, `0` requests unfreezing; `cgroup.events` helps observe effective state. |

**You do not need to edit cgroup files directly to use Docker pause.** Docker Engine and the runtime are responsible for executing the operation appropriately for the host's kernel, cgroup driver, and permissions. Reading cgroup paths inside a container may differ from host paths due to cgroup namespaces; do not assume every machine shares identical paths.

**On Windows:** according to Docker documentation, only **Windows containers with Hyper-V isolation** support pause as described by the Docker CLI; behavior is not uniform with Linux containers. When running Linux containers on Docker Desktop for Windows/macOS, Docker Engine runs inside a virtualized Linux environment, so pausing belongs to the Linux kernel inside that environment.

## 3. Syntax and Prerequisites

Both Docker CLI commands can be written in short or full form:

~~~bash
docker pause container-name
docker unpause container-name

# Equivalent full form:
docker container pause container-name
docker container unpause container-name
~~~

Both commands accept one or more **container names/IDs**:

~~~bash
docker pause api worker
docker unpause api worker
~~~

For pause to succeed, the container must have a running process and the backend must support it. `docker unpause` targets paused containers; if the container does not exist, has stopped, or is not in a valid state, Docker returns an error. In that case, **check the state first** rather than repeatedly calling unpause or resorting to `docker rm -f`.

Prerequisites for practice:

- Docker Engine is running and the Docker CLI has permission to access the target daemon.
- An active container exists that you are authorized to control.
- When using Docker contexts, check the target daemon because `pause` executes **on the Docker Engine of the currently selected context**.

Example explicitly targeting a staging environment:

~~~bash
docker --context team-staging ps
docker --context team-staging pause container-name
docker --context team-staging unpause container-name
~~~

`team-staging` and `container-name` are illustrative values. Never run these commands against real applications without assessing the impact on users and dependent systems.

## 4. Step-by-Step Lab with a Test Container

This exercise uses an Alpine container running a loop that logs one line per second. The simple output makes it easy to observe directly when the process is executing.

**Preparation:** A Docker CLI able to connect to a Linux Docker Engine and pull `alpine:3.21` if not already cached. The examples below use single-line commands so they work across terminals; on Windows, verify Docker is in Linux containers mode.

### Step 1 — Create and run the container

~~~bash
docker run -d --name pause-lab --restart=no alpine:3.21 sh -c 'i=0; while :; do i=$((i+1)); echo "tick=$i utc=$(date -u +%H:%M:%S)"; sleep 1; done'
~~~

Explanation:

- `-d`: runs the container in the background; CLI returns the container ID.
- `--name pause-lab`: sets a name for easy reference in subsequent steps.
- `--restart=no`: prevents automatic restarts by a restart policy (this is also the default when no policy is set).
- `sh -c`: increments a counter, prints UTC time, and sleeps one second repeatedly.

Check status and a few log lines:

~~~bash
docker ps --filter name=pause-lab
docker logs --tail 5 pause-lab
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} PID={{.State.Pid}}' pause-lab
~~~

Before pausing, `Status` is typically `running`, `Running=true`, and `Paused=false`. `PID` is the process ID recorded by Docker Engine in the host/VM running the engine, not necessarily the PID seen inside the container.

### Step 2 — Freeze all processes

~~~bash
docker pause pause-lab
docker ps --filter status=paused
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} PID={{.State.Pid}}' pause-lab
docker logs --tail 5 pause-lab
~~~

Expected results:

- `docker ps` displays the container with a status like `Up ... (Paused)`.
- `docker inspect` shows `Status=paused`, `Running=true`, and `Paused=true`.
- Previously written log lines **remain readable**, while the loop process produces no new `tick` lines while frozen.
- Container ID and main process PID are **not replaced merely by pausing**.

You can inspect with `docker stats --no-stream pause-lab`; CPU usage of the application process generally drops sharply when paused, though readings depend on sampling windows, accounting, and environment. Memory held by the container **does not automatically vanish**.

Try running:

~~~bash
docker exec pause-lab sh -c 'echo hello'
~~~

Docker Engine normally **rejects `docker exec` on a paused container** and asks you to unpause it first. This aligns with being unable to launch a new process inside a frozen container. This is an expected error in the exercise.

### Step 3 — Resume processes

~~~bash
docker unpause pause-lab
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}} PID={{.State.Pid}}' pause-lab
docker logs --tail 8 pause-lab
docker exec pause-lab sh -c 'echo container-is-running'
~~~

After unpausing, `Status` normally returns to `running`, `Paused=false`, and the loop continues incrementing the counter. UTC timestamps will show a **time gap** corresponding to how long you left the container paused. The exact gap length may vary slightly due to CPU scheduling, log buffering, and command timing.

Note: a `sleep 1` call that was waiting when paused may expire against the system clock while frozen. After unpausing, the process proceeds according to kernel and program behavior; **do not assume every timer "pauses alongside" the container**.

### Step 4 — Clean up

~~~bash
docker rm -f pause-lab
~~~

Make sure you have finished unpausing and observing before removing. `rm -f` terminates and deletes the **test container**; it does not remove the pulled Alpine image. If you need logs for analysis, read or export them before deleting the container.

## 5. How Pause Differs from Stop, Start, Restart, and Kill

| Command | What happens to processes? | State and resources | When to use? |
| --- | --- | --- | --- |
| `docker pause` | Suspends execution of all container processes using the Linux freezer; does not ask them to exit. | `paused`; RAM, PID, sockets, writable layer, and mounts remain attached to the container. | Short-lived processing halts, experiments, isolating workload impact. |
| `docker unpause` | Unfreezes processes so they continue running per kernel scheduling. | Returns to `running` if successful; keeps the current container. | Resuming a paused workload. |
| `docker stop` | Requests the main process to exit via an appropriate stop signal; may force-stop after timeout. | Transitions to `exited`; process is no longer running, application RAM is freed. | Controlled service shutdown for maintenance or deployment. |
| `docker start` | Starts the main process again from the stopped container's configuration. | `exited` → `running`; new process instance, writable layer may still be preserved. | Re-running a stopped container. |
| `docker restart` | Stops and then restarts the container per Docker's restart workflow. | Process is reinitialized; container ID usually stays the same, with a new PID. | Restarting an app to establish fresh startup state or recover from errors. |
| `docker kill` | Sends a signal to the main process; defaults to `SIGKILL` on Linux. | Process is normally terminated immediately when using the default kill signal. | Force-stopping an unresponsive process after assessing impact. |

Key comparison points:

- **Pause does not re-run the image's entrypoint or CMD**, nor does it reload application configuration as a restart does.
- **Pause does not mean saving RAM.** Allocated memory generally remains held and still counts against the container's memory limit.
- **Pause does not invoke normal shutdown hooks.** The application is not notified to close connections, flush state, or fail requests gracefully.
- **Stop/restart alter the process lifecycle**, whereas pause/unpause suspend and resume existing processes.

If you need to fully stop a paused container, **unpause it first and then evaluate calling stop** so the application has a chance to respond to the stop signal. Do not rely on the assumption that a frozen application will execute shutdown handlers; stopping a paused container may behave differently depending on Docker Engine and platform.

## 6. Practical Effects on CPU, RAM, I/O, and Network Connections

### CPU: work stops executing

A compute loop inside a container stops executing while the container is frozen. Host CPU becomes available for other workloads. However, **pause is not a CPU quota**; it shifts the entire process group to a non-runnable state rather than throttling usage to `0.5 CPU`.

If the goal is to let a service keep operating while consuming less CPU, consider `--cpus`, `--cpu-shares`, or appropriate queue/rate-limiting designs.

### RAM: process state remains allocated

Process memory regions, heap, stack, and associated kernel structures remain intact while paused. Memory accounting can continue reflecting held memory; the kernel still applies memory management and host-wide resource pressure rules. **Do not use pause expecting to return RAM to the host**.

For example: pausing a container holding 700 MiB of RAM does not mean that 700 MiB is immediately freed. If the host runs low on RAM, other applications can still face memory pressure.

### Networking: sockets stay open, yet the app does not reply

When pausing a web server:

- Application processes stop reading requests and writing responses.
- Container sockets and network resources are not automatically torn down simply because of pause.
- The kernel and external network components remain active; clients, reverse proxies, and load balancers may **time out**.
- After unpausing, the application may encounter closed connections, expired requests, or backlogged work.

**Do not equate "paused" with "traffic drained."** Load balancers may keep sending requests to the endpoint unless traffic is rerouted. In production systems, remove the instance from serving traffic via load balancer/orchestrator mechanisms before considering pause.

### I/O, files, and volumes: not a consistent state snapshot

While frozen, container processes stop writing logs, updating files, or running app tasks. **Data in the writable layer and volumes remains present**; file descriptors and mounts are not automatically closed.

However, pause **does not guarantee buffers are flushed to disk**, does not create a backup, does not ensure database transaction consistency, and does not convert process state into a checkpoint recoverable after a host shutdown. To back up databases, use consistent snapshot/backup mechanisms supported by the database engine and verify backups.

## 7. Time and Application Correctness After Unpausing

A common operational mistake is assuming "application time stops flowing too." In reality, **wall-clock time and external systems keep moving forward** while container processes are frozen.

Suppose a worker is processing an order:

1. The worker claims a task with a 30-second processing lease.
2. An administrator pauses the worker for 2 minutes.
3. The external queue system marks the task expired and reassigns it to another worker.
4. The old worker is unpaused and attempts to finish the task it still believes it owns.

Consequences can include duplicate processing, stale writes, lost leases, or transaction conflicts. This is why distributed systems need **idempotency**, bounded leases/locks, and state checks upon resuming, regardless of whether Docker pause is used.

| Component | What can happen while paused | What to verify after unpausing |
| --- | --- | --- |
| HTTP API | Client/proxy timeouts or closed connections. | Error rate, queued requests, connection pools. |
| Queue consumer | Heartbeats stop, leases expire, messages are redelivered. | Prevent duplicate processing; validate offsets/acks and task ownership. |
| In-container cron/scheduler | Processes miss scheduled execution times. | Whether missed runs should be skipped or caught up upon resume. |
| Database client | Connection timeouts, server-side transaction aborts. | Reconnect logic, rollbacks, retry handling. |
| Service discovery/health check | Endpoint stops responding while external monitors remain active. | Readiness/health status and automatic recovery behavior. |
| Timer-based tasks | Deadlines may elapse while the container is paused. | Callbacks and timeout logic upon resuming. |

There is no single default behavior across all frameworks or operating systems. Test short and long pauses in staging and measure actual impact before considering pause in operations.

## 8. Observing and Diagnosing Paused State

### Quick verification with the Docker CLI

~~~bash
# List paused containers
docker ps --filter status=paused

# View running, paused, and stopped containers
docker ps -a

# Inspect authoritative state from Docker Engine
docker inspect --format 'Status={{.State.Status}} Running={{.State.Running}} Paused={{.State.Paused}}' pause-lab

# Read older logs; frozen processes emit no new logs
docker logs --tail 20 pause-lab
~~~

`docker ps` usually displays something like `Up ... (Paused)`. `docker ps -a` finds containers including stopped ones, while `docker inspect` gives machine-readable fields suitable for scripts or monitoring tools.

### Watching Docker Engine events

Docker emits `pause` and `unpause` container events. In an observation terminal, run:

~~~bash
docker events --filter type=container --filter container=pause-lab
~~~

In a second terminal, run `docker pause pause-lab` and then `docker unpause pause-lab`. The observation terminal displays the corresponding events emitted by the daemon. Press **Ctrl+C** to stop watching; `docker events` is a continuous stream.

If you see no events because you opened the watch terminal after running the commands, remember that real-time event observation depends on the listening window and whatever event history the daemon retains. `docker inspect` is the more reliable check for effective state at read time.

### Observing resource usage

~~~bash
docker stats --no-stream pause-lab
docker inspect --format 'StartedAt={{.State.StartedAt}} FinishedAt={{.State.FinishedAt}} RestartCount={{.RestartCount}}' pause-lab
~~~

Notes:

- Near-zero `CPU %` after pausing is common, though **not guaranteed to read exactly 0** due to measurement intervals and kernel activity.
- `MEM USAGE` may remain high because process memory has not been freed.
- `StartedAt` and `RestartCount` normally **do not change solely from pause/unpause**; unpausing is not restarting the container.

Only conclude a service is healthy again after **verifying actual application responses**, not merely seeing `Paused=false`.

## 9. Pausing Services with Docker Compose

When managing multi-service apps with `docker compose`, you can pause/unpause containers for **one service** or the services of a Compose project.

Suppose a lab directory contains `compose.yaml`:

~~~yaml
services:
  worker:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        i=0
        while :; do
          i=$$((i+1))
          echo "worker tick=$$i"
          sleep 1
        done
    restart: "no"
~~~

In a Compose file, `$$` represents a literal `$` passed through to the shell inside the container. Writing `$i` would make Compose attempt to interpolate an environment variable `i` on the CLI machine before creating the container. After Compose interpolation, the shell receives `$((i+1))` and `$i`.

Run in sequence:

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail 5 worker

docker compose pause worker
docker compose ps
docker compose logs --tail 5 worker

docker compose unpause worker
docker compose logs --tail 5 worker

docker compose down
~~~

**Scope:** `docker compose pause worker` pauses only the containers belonging to the `worker` service in the active Compose project; `docker compose unpause worker` resumes them. Omitting the service name targets applicable services in the project per Compose behavior.

**Do not confuse with:**

- `docker compose stop worker`: stops processes via the stop workflow; `compose start` can start them later.
- `docker compose restart worker`: restarts processes; can drop open connections.
- `docker compose down`: stops and removes project-managed containers/networks; an entirely different operation from pause.

When multiple projects or Docker Engines exist, always confirm the Compose file, project, and context first. For a staging context, syntax may look like:

~~~bash
docker --context team-staging compose -f compose.yaml -p demo-staging pause worker
docker --context team-staging compose -f compose.yaml -p demo-staging unpause worker
~~~

These names and paths are illustrative. Pause does not synchronize state across Docker Engines, does not alter images, and provides no rollback mechanism.

## 10. When Should and Shouldn't Pause Be Used?

| Scenario | Is pause/unpause appropriate? | Explanation |
| --- | --- | --- |
| Demonstrating the effect of suspending processes in a test environment | **Yes** | Easy to observe logs, state, and execution gaps without restarting. |
| Temporarily halting a time-insensitive worker already isolated from traffic | **Possibly** | Must verify queue leases, timers, RAM, and work resumption behavior. |
| Testing how an application tolerates brief stalls | **Yes** in staging | Helps test timeouts/retries, connections, and recovery resilience. |
| Reducing host RAM consumption | **Unsuitable** | Processes retain most of their state/memory. |
| Deploying a new image version or reloading startup config | **Unsuitable** | Pause does not restart/recreate containers or apply new images. |
| Stopping a production HTTP API serving live requests | **Usually unsuitable** | Requests can time out while health checks/routers keep sending traffic. |
| Performing consistent hot database backups | **Insufficient** | Does not guarantee buffer flushes or application-consistent snapshots. |
| Long-term maintenance stops or waiting on host repairs | **Usually prefer stop/orchestration** | Pause retains memory and sockets without creating a clean shutdown state. |

For user-facing production services, a more suitable flow is **removing the instance from traffic routing, waiting for in-flight requests to finish, and stopping/redeploying** via orchestration. Pause is only useful when real-time requirements and external system consequences are thoroughly understood.

## 11. Common Errors and Resolutions

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `docker pause` reports container is not running | Container is `created` or `exited`. | Run `docker inspect` to confirm; `docker start` if it actually should be running. |
| `docker unpause` reports container is not paused | Container is already `running` or another task changed its state. | Check `.State.Status` and `.State.Paused` before acting. |
| `docker exec` fails while paused | Docker blocks spawning exec processes inside a frozen container. | `docker unpause` and retry exec when appropriate. |
| After unpausing, app still does not respond | Sockets/connection pools timed out, health was affected, or app errored. | Check `docker logs`, ports, dependencies, retries, and readiness. |
| RAM does not drop while paused | Pause preserves process state and memory. | Use `stop` to release processes/RAM after evaluating downtime. |
| Container is running on an unexpected daemon | Docker context or `DOCKER_HOST`/`DOCKER_CONTEXT` points to a different endpoint. | Run `docker context show`, `docker context ls`, `docker info`, and pass `--context` explicitly. |
| `pause` reports a runtime/cgroup error | Current kernel, runtime, cgroup permissions, or platform lacks support in this setup. | Inspect `docker info`, daemon logs, and cgroup setup; avoid ad-hoc edits to host cgroups. |
| After unpausing, tasks double-process or expire | Leases, deadlines, retries, and heartbeats kept advancing outside the container. | Enforce idempotency, verify leases/acks, and check app state. |

Short diagnostic workflow:

1. Confirm the right daemon: `docker context show` and `docker info`.
2. Check if the container exists: `docker ps -a`.
3. Check authoritative status: `docker inspect --format '{{.State.Status}} {{.State.Paused}}' NAME`.
4. If paused and resuming is intended, run `docker unpause NAME` and re-read status.
5. Verify the application via logs and real requests; watch dependencies that may have timed out while paused.

Avoid sending rapid sequences of `pause`, `unpause`, or `restart` before finding the root cause: consecutive actions can mask true symptoms and make recovery harder.

## 12. Self-Check Exercises

**Question 1.** A paused container has `.State.Running=true` and `.State.Paused=true`. Is this contradictory?

*Suggested answer:* No. The container's processes still exist, suspended by the freezer cgroup. Use `State.Status` or `State.Paused` to distinguish it from normal execution.

**Question 2.** A worker holds 600 MiB of RAM and you run `docker pause worker`. Is the host guaranteed to reclaim 600 MiB for other programs?

*Suggested answer:* No. Pause does not free heap/process state as stopping does. RAM remains accounted for and memory pressure must still be monitored.

**Question 3.** A reverse proxy sends requests to a paused API. What can happen?

*Suggested answer:* The API cannot process requests while frozen; the proxy or clients may time out. Pause does not automatically deregister an instance from a load balancer.

**Question 4.** After calling `docker unpause api`, are the image or entrypoint re-executed from the beginning?

*Suggested answer:* No. Existing processes are allowed to continue; unpause is neither a restart nor a container recreation.

**Question 5.** In a Compose project with two services `api` and `worker`, you want to freeze only `worker`. Which command should you use?

*Suggested answer:* `docker compose pause worker`; when ready to resume, run `docker compose unpause worker` in the right project/context.

**Question 6.** A queue consumer is paused for 5 minutes and then unpaused, but the broker only grants a 30-second lease. Why shouldn't it blindly finish the task it held?

*Suggested answer:* The lease may have expired and the broker may have reassigned the task to another consumer. Task ownership must be re-verified and processing must be idempotent.

## 13. Knowledge Summary and Operational Connection

The `docker pause` and `docker unpause` commands provide the ability to **suspend and resume existing processes** inside a container. On Linux, Docker uses the freezer cgroup: processes stop executing while paused, yet typically retain their RAM, sockets, filesystem, and identity. This is a container lifecycle state transition—**not a stop, restart, CPU quota, or backup**.

When practicing or troubleshooting, observe `docker inspect`, `docker ps`, logs, CPU/RAM, and request handling. For multi-service systems, assess timeouts, leases, connections, and traffic before pausing. Understanding this mechanism leads to more accurate container lifecycle management and prevents surprises when deploying Docker and Docker Compose applications in real environments.

## References

- [Docker Docs — docker container pause](https://docs.docker.com/reference/cli/docker/container/pause/): syntax and freezer cgroup mechanism.
- [Docker Docs — docker container unpause](https://docs.docker.com/reference/cli/docker/container/unpause/): resuming suspended processes.
- [Docker Docs — docker container exec](https://docs.docker.com/reference/cli/docker/container/exec/): behavior when running `docker exec` on a paused container.
- [Docker Docs — docker compose pause](https://docs.docker.com/reference/cli/docker/compose/pause/) and [docker compose unpause](https://docs.docker.com/reference/cli/docker/compose/unpause/): operating on services in a Compose project.
- [Docker Docs — docker container ls](https://docs.docker.com/reference/cli/docker/container/ls/): filtering container lists by status.
