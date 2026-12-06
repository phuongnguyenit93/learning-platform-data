# Distinguishing pause, unpause, stop, and restart

## Context and Objectives

Container engines provide multiple operations to control the container lifecycle. Four common operations are **pause**, **unpause**, **stop**, and **restart**. Although their names appear similar, their effects on processes differ substantially.

- **Pause** temporarily freezes processes inside the container. Execution halts, while memory state and process state remain preserved.
- **Unpause** lifts the frozen state so processes resume execution from where they left off.
- **Stop** asks the main process to terminate cleanly, then forces termination if the wait timeout expires.
- **Restart** stops the container and launches the same container again using its existing configuration.

Choosing the wrong operation can drop in-flight work, hold application locks too long, disrupt connections, or produce behavior contrary to maintenance goals. `pause` fits brief execution halts; `stop` fits shutdowns; `restart` fits reinitializing a process or applying changes that take effect when a container starts anew.

This lesson belongs to the **Running Containers and Process Lifecycle Management** chapter of the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module. The module helps learners understand how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images and managing networking, storage, resources, security, and deployment lifecycles.

After completing this lesson, learners can:

- Explain the effect of `pause` and `unpause` on container processes.
- Distinguish `pause` from `stop` at the process, memory, and container lifecycle levels.
- Describe how `stop` delivers signals and uses grace periods.
- Explain `restart` as stopping and relaunching an existing container.
- Distinguish the `restart` command from a restart policy.
- Select the right operation for maintenance, debugging, shutdown, and service recovery.
- Observe container states and practice these operations with Docker or Podman.

## The Four Operations and Container State

A container is normally managed around its main process. The engine tracks container state and coordinates with the runtime to carry out lifecycle operations.

| Operation | Effect on Processes | Container After Operation | Data in Memory |
|---|---|---|---|
| pause | Freezes processes inside the container | Paused | Retained |
| unpause | Allows processes to resume execution | Running | Retained and continues in use |
| stop | Requests process termination; may force-kill after timeout | Exited | No active running process state remains |
| restart | Stops then starts the same container | Running if startup succeeds | Old process state lost; new process created |

High-level state flow:

    Created
       |
       | start
       v
    Running <-------------------+
       |                        |
       | pause                  | unpause
       v                        |
    Paused ---------------------+
       |
       | stop (engine requests stop)
       v
    Exited
       |
       | start
       v
    Running

`restart` consists of stopping a running container and starting it again. If the container is already stopped, `start` launches it without needing a stop phase.

A `paused` container still exists and holds resources such as memory, filesystems, namespaces, and kernel structures. A `stopped` container has no running application process; its writable layer and container configuration remain until the container is removed.

## Pause: Temporarily Freezing Processes

### How Does Pause Work?

`pause` instructs the runtime to temporarily suspend execution of all processes belonging to the container. On Linux, container engines typically use the cgroups freezer mechanism to freeze the process group.

With cgroups v1, `freezer` is a dedicated controller. With cgroups v2, freezing is integrated into the unified hierarchy via the `cgroup.freeze` file; actual freeze status can be observed via `cgroup.events`. The runtime and engine handle these details, so users simply run the `pause` command.

When processes are frozen:

- The CPU stops executing instructions for processes in that group.
- Process memory state remains intact.
- Open file descriptors, sockets, and kernel structures held by the processes persist.
- Processes do not advance until unpaused or terminated.
- The container still exists and the engine reports its state as `paused`.

Example:

    docker pause web

With Podman:

    podman pause web

The command returns once the engine applies the pause request via the runtime. Processes inside the container stop handling requests or running background tasks while frozen.

### Pause Is Neither a Snapshot Nor a VM Suspend

`pause` does not dump memory to disk, save state for migration to another machine, or hibernate. Memory remains occupied on the host; processes still exist in the kernel while prevented from executing.

`pause` also does not close the container or delete its writable layer. Upon `unpause`, processes continue from their preserved state, just like a suspended process group resuming execution.

### Impact on Networking and Applications

`pause` focuses on freezing processes. The host network stack and kernel components are not shut down in tandem with application processes. Because the application is not reading sockets or serving requests while paused:

- Packets can continue arriving at the network namespace or socket queues.
- Buffers are finite; data can stall, queues fill up, or connections time out.
- Load balancers, clients, or peers may treat the service as unresponsive.
- Application-level heartbeats and health checks can fail.
- Held locks and open transactions can linger far longer than expected.

Pausing a database mid-transaction or a service holding a distributed lock can cause operational fallout. Only use `pause` when you understand the workload's state and keep the freeze duration controlled.

### When Should You Use Pause?

`pause` is helpful in limited scenarios:

- Briefly suspending a workload to perform a controlled inspection.
- Freezing processes in a lab environment to observe state.
- Temporarily halting a container from consuming CPU while keeping its memory state intact.
- Supporting an administrative or debugging workflow requiring preserved process state.

`pause` is not a standard method for long-term service maintenance. To deploy a new version, alter startup configuration, or reclaim memory, shut down and relaunch through an appropriate workflow.

## Unpause: Resuming Paused Processes

`unpause` clears the freezer state so processes inside the container resume execution. It does not spawn new processes, re-read the image, or restart the application.

Example:

    docker unpause web

With Podman:

    podman unpause web

After `unpause`:

- Processes resume from their pre-pause execution state.
- Memory, file descriptors, and process state remain preserved.
- The application can resume servicing pending sockets and timers.
- Client requests or heartbeats that already timed out do not automatically recover.
- If the container was stopped or exited, `unpause` is not a substitute for `start`.

`unpause` applies only to containers currently in the `paused` state. If the command reports the container is not paused, check its current state rather than repeating the command.

## Stop: Controlled Process Termination

### How Does Stop Work?

`stop` asks a container to terminate. In Docker, the common command is:

    docker stop web

The engine sends a stop signal to the container's main process—commonly `SIGTERM` by default unless the image or container config specifies another signal. The engine waits for a grace period so the application can shut down. If the process has not exited by the end of the timeout, the engine sends `SIGKILL` to force termination.

You can specify the timeout:

    docker stop --time 30 web

Here, the engine waits up to 30 seconds before forcing termination. Actual timing also depends on version, runtime, and process state.

Podman has an equivalent command:

    podman stop --time 30 web

### Why Is Graceful Shutdown Needed?

Applications often need time to:

- Stop accepting new work.
- Finish or cancel in-flight requests.
- Flush data and logs.
- Close database, message broker, and socket connections.
- Release locks or leases.
- Stop child workers and reap process statuses.
- Persist final state before exiting.

Applications must register an appropriate handler for the stop signal. Without `SIGTERM` handling—or if PID 1 fails to forward signals properly—processes may fail to exit within the grace period and get hit with `SIGKILL`.

`SIGKILL` gives the application no chance to run cleanup handlers. Therefore, stopping with too short a timeout can terminate the application abruptly.

### Stop vs. Pause

`stop` terminates processes and releases their execution state. `pause` merely freezes processes and keeps their state intact.

After `stop`, the container enters `exited`. Users can inspect logs, inspect config, start it again, or remove it. After `pause`, the container stays `paused` and needs `unpause` to continue executing its old state.

`stop` is suitable when:

- Deploying a new application version.
- Changing startup configuration requiring container recreation.
- Shutting down a service for maintenance.
- Halting workloads no longer needed.
- Executing operational shutdown procedures.

## Restart: Stopping and Relaunching the Same Container

### How Does Restart Work?

`restart` stops an existing container and starts it again. Example:

    docker restart web

You can specify the wait timeout for the stop phase:

    docker restart --time 30 web

With Podman:

    podman restart --time 30 web

The restart process essentially follows these steps:

1. The engine asks the current process to exit using the `stop` mechanism.
2. The engine waits for the grace period.
3. If the process does not exit, the engine can send `SIGKILL`.
4. The runtime launches the container again using its saved configuration.
5. A new main process is created, and the container returns to `running` if startup succeeds.

`restart` does not restore the previous process's memory state. It creates a new process from the existing container's image and configuration. Data in the writable layer and volumes persists according to their respective lifecycles.

### Restart Is Not Recreate

`restart` relaunches the exact same container ID and saved container configuration. It does not automatically build a new image, pull an updated image tag, or apply edits from a Dockerfile/Compose file to the existing container.

If an image tag was updated on a registry, the existing container remains tied to the image ID it was created from. To use a newer image, pull the new image and recreate the container via an appropriate deployment workflow.

Similarly, changing creation-time flags such as port mappings, mounts, environment variables, or certain runtime options normally requires recreating the container. `restart` does not edit a container's saved configuration.

### Data After Restart

| Data Type | After Restarting the Same Container |
|---|---|
| Process memory | Lost; the new process gets a fresh address space |
| Global variables and RAM state | Lost; the application must reinitialize |
| Files stored only in writable layer | Usually retained because the container is not removed |
| Named volume | Retained per volume lifecycle |
| Bind mount | Host data remains intact |
| Logs collected by engine | Remain viewable per logging driver |
| Open network connections | Closed when the process stopped; app opens new connections after restart |

`restart` can recover a hung process or force an application to reload state from storage, yet it does not preserve in-memory data. Applications need proper persistence mechanisms.

## Distinguishing the restart Command from a Restart Policy

These two features are easily confused.

**Restart command** is an operator-initiated action telling the engine to restart a container right now.

**Restart policy** is an engine rule applied when a container exits or the daemon restarts, depending on policy conditions. Example in Docker:

    docker run -d \
      --name worker \
      --restart unless-stopped \
      my-worker:1.0

Common policies:

| Policy | General Meaning |
|---|---|
| no | Do not restart automatically |
| on-failure | Restart when process exits with non-zero code; retries can be capped |
| always | Automatically restart when the container stops, per engine rules |
| unless-stopped | Automatically restart unless the container was intentionally stopped by a user as tracked |

Exact behavior may vary across engines and versions. A restart policy does not replace health checks, readiness checks, or orchestration. A container can restart successfully yet its application may still be unready to serve requests.

In Docker, update an existing container's policy with:

    docker update --restart unless-stopped worker

Choose policies matching application characteristics. If an application crashes repeatedly, an auto-restart policy can trigger a crash loop without resolving the underlying cause.

## Container States and How to Inspect Them

Use these commands to view status:

    docker ps
    docker ps -a

`docker ps` lists running containers, including paused containers per engine display formatting. `docker ps -a` includes stopped containers as well.

`inspect` reveals detailed status:

    docker inspect --format '{{.State.Status}}' web
    docker inspect --format '{{.State.ExitCode}}' web
    docker inspect --format '{{.State.Error}}' web

Common states in Docker include `created`, `running`, `paused`, `restarting`, `exited`, and `dead`. Not every state appears in every workflow.

View logs after stopping or restarting:

    docker logs --tail 100 web

Follow logs continuously:

    docker logs -f web

Interrupting log following does not stop the container. It is purely an output observation operation, separate from `pause`, `stop`, and `restart`.

## Summary Comparison

| Criterion | Pause | Unpause | Stop | Restart |
|---|---|---|---|---|
| Purpose | Temporarily freeze execution | Resume execution | Terminate process | Stop then re-run |
| Current process | Kept but not executing | Continues running | Terminated | Terminated; new process created |
| Memory | Preserved | Preserved and reused | Process memory released | New memory initialized |
| PID | Preserved while paused | Preserved | Old PID ends | New process usually gets a new PID |
| Network/sockets | Structures remain, app stops processing | Resumes processing | Process connections closed | App establishes new connections |
| Writable layer | Preserved | Preserved | Preserved | Preserved |
| Volume/bind mount | Preserved | Preserved | Preserved | Preserved |
| Graceful shutdown | No | No | Yes, via stop signal and timeout | Yes, during stop phase |
| Docker command | `pause` | `unpause` | `stop` | `restart` |

Remember by goal:

- Temporarily halt execution while preserving process state: `pause`.
- Resume frozen processes: `unpause`.
- Shut down an application cleanly: `stop`.
- Terminate and recreate the process inside the same container: `restart`.

## Practice with Docker

The steps below use an Nginx image to observe container states. Substitute `podman` for `docker` if your engine supports the corresponding operations.

### Step 1: Create a Background Container

    docker run -d --name lifecycle-web -p 8080:80 nginx:alpine

Check status:

    docker ps
    docker inspect --format '{{.State.Status}}' lifecycle-web

The container is normally in the `running` state.

### Step 2: Pause the Container

    docker pause lifecycle-web

Check status:

    docker inspect --format '{{.State.Status}}' lifecycle-web

The reported state is `paused`. Nginx processes stop executing while paused. Sending a request to port 8080 may stall or time out depending on the environment.

### Step 3: Unpause the Container

    docker unpause lifecycle-web

Check again:

    docker inspect --format '{{.State.Status}}' lifecycle-web
    curl --max-time 3 http://localhost:8080

The container returns to `running`, and Nginx resumes serving requests if the application remains healthy.

### Step 4: Stop the Container

    docker stop --time 10 lifecycle-web

Check status:

    docker ps -a
    docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' lifecycle-web

The container transitions to `exited` after the main process terminates. Its writable layer still exists because the container has not been removed.

### Step 5: Start the Stopped Container Again

    docker start lifecycle-web
    docker ps

`start` relaunches the stopped container. A new Nginx process is spawned while the container ID and writable layer remain tied to the existing container.

### Step 6: Restart the Container

    docker restart --time 10 lifecycle-web
    docker inspect --format '{{.State.Status}}' lifecycle-web

`restart` performs `stop` followed by `start`. Check logs and status to confirm the process restarted.

### Step 7: Clean Up

    docker stop lifecycle-web
    docker rm lifecycle-web

If the container is running, `stop` ends the process; `rm` removes the stopped container. To remove a running container directly, use the appropriate force flag, though in lab exercises it is best to stop cleanly first.

## Practice with Podman

Podman offers similar commands:

    podman run -d --name lifecycle-web -p 8080:80 docker.io/library/nginx:alpine

    podman pause lifecycle-web
    podman inspect --format '{{.State.Status}}' lifecycle-web

    podman unpause lifecycle-web
    podman inspect --format '{{.State.Status}}' lifecycle-web

    podman stop --time 10 lifecycle-web
    podman start lifecycle-web
    podman restart --time 10 lifecycle-web

    podman stop lifecycle-web
    podman rm lifecycle-web

Depending on Podman version and backend, certain options or status displays may vary. Use `podman --help` and `podman inspect` to confirm syntax in your lab environment.

## Operational Scenarios and Choosing Operations

### Brief Maintenance Needing Preserved Process State

When needing to freeze a workload briefly for inspection or a controlled operation, `pause` can be appropriate. Account for client timeouts, health checks, locks, and the fact that the process stops serving requests while paused. Afterward, run `unpause` to resume.

### Deploying a New Version

If a new image has been built and pushed, stopping or restarting an existing container does not switch that container to the new image. Pull the new image and recreate the container via your deployment workflow so it runs the new image.

### Hung Application

Pausing and unpausing usually does not fix deadlocks or logic bugs; it simply suspends and resumes the old state. `restart` reinitializes the process yet discards in-memory state. Before restarting, inspect logs, exit status, health, and whether data has been persisted durably.

### Container Needing Safe Shutdown

Use `stop` with an adequate grace period. Verify that the application handles `SIGTERM`, completes transactions, and flushes data. Only raise timeouts when the application genuinely needs more time; long timeouts cannot substitute for proper graceful shutdown handling.

### Container Restarting Continuously

Check the restart policy, exit code, logs, health checks, and why the process exits. A policy like `always` keeps launching the container after every exit without fixing bad configuration or application bugs.

## Common Errors and Misconceptions

| Misconception or Error | Understanding and Resolution |
|---|---|
| `pause` is the same as `stop` | `pause` freezes processes and preserves memory; `stop` terminates processes |
| `unpause` is the same as `start` | `unpause` resumes an existing frozen process; `start` spawns a new process in a stopped container |
| `restart` preserves RAM state | `restart` creates a new process; old memory state is lost |
| `pause` frees memory resources | Memory remains allocated while paused |
| `restart` updates to a new image | `restart` uses existing image/container configuration; moving to a new image usually requires recreate |
| `stop` deletes the container | `stop` only terminates processes; container object and writable layer remain |
| A restart policy is the `restart` command | Policy is an automated rule; `restart` is an on-demand operator command |
| Pausing a service long-term is safe | Processes keep holding locks and sockets without servicing them; peers can time out |
| Raising stop timeout always fixes shutdown | The application still must catch the stop signal and finish cleanup |
| Unpausing an `exited` container | `unpause` applies only to `paused` containers; `exited` containers require `start` |

## Key Takeaways

`pause` uses the cgroup freezer to temporarily freeze processes inside a container while preserving memory state. `unpause` lifts the freeze so processes continue. Neither spawns a new process nor creates a snapshot.

`stop` requests orderly process termination via a stop signal, waits for a grace period, and may send `SIGKILL` if the process fails to exit. `restart` combines `stop` and `start` on the same container: the old process terminates and a new process launches, while the writable layer and volumes follow their respective storage lifecycles.

The `restart` command differs from a restart policy. `restart` also never switches a container to a newer image; changing the image or creation-time settings generally requires pulling and recreating. Choose operations based on real goals, verify state with `ps`/`inspect`, review logs, and verify graceful shutdown handling before deploying to critical environments.
