# One Container, Its Main Process, and Supporting Processes

## 1. Purpose and Context

A Docker container **does not mean there is only a single process**. Inside the same container, there can be a main process, workers, child processes, programs launched temporarily via `docker exec`, and sometimes a tiny init process. Crucially, Docker tracks the lifecycle of the container's initial process, whereas a failure in a supporting process does not necessarily terminate the container.

This lesson belongs to the **Processes and Signals** chapter of the **DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER** module. Understanding the process model helps configure Dockerfiles and Compose properly, control resources, operate services with workers, handle signals when stopping or redeploying containers, and diagnose cases where the application fails while Docker still shows `running`.

After this lesson, you will be able to:

- Explain the meaning of **main process**, **PID 1**, **child process**, **supporting process**, and the difference between a container PID and a host PID.
- Distinguish `CMD`, `ENTRYPOINT`, `exec` form, and `shell` form in Dockerfiles, especially their impact on receiving signals.
- Describe when a container exits, how `docker exec` creates additional processes, and the limits of restart policies.
- Know when to handle signals, call `wait`, reap zombies, or enable `--init` / `init: true`.
- Use Docker CLI and Compose to inspect processes, send signals, and test shutdown reproducibly.

## 2. Containers as Execution Environments for Processes

Docker creates a container from an image and runtime configuration, then instructs the runtime to spawn a process inside an isolated environment. On Linux, key mechanisms include:

- **PID namespace:** scopes process visibility and assigns a separate PID mapping inside the container.
- **Mount namespace and filesystem:** provides the directory tree assembled from the image, container writable layer, and mounts.
- **Network namespace:** provides network interfaces, addresses, routing, and port space per configuration.
- **Cgroups:** tracks or limits resources such as CPU, memory, and process/task counts as supported.
- **User namespace, capabilities, seccomp, and other security mechanisms:** alter permissions and system behavior depending on configuration.

Containers share the kernel of the Linux environment running Docker Engine; they do not carry a separate kernel like a full virtual machine. On Docker Desktop for macOS/Windows, Linux containers normally run inside a managed Linux environment. The PID, POSIX signal, and `/proc` examples in this lesson target **Linux containers**; Windows containers have their own mechanisms and should not be treated identically.

One image can instantiate many containers; each container has its own process environment and state. A container may hold multiple processes, yet the software should have **one clear operational responsibility** so monitoring, restarts, and log management remain straightforward.

### 2.1 Process Diagram Inside a Container

```mermaid
flowchart TB
    D["Docker daemon / container runtime"] --> P1
    subgraph NS["Container: PID namespace + cgroups"]
        P1["PID 1: container's initial process"]
        P1 --> W1["Worker A"]
        P1 --> W2["Worker B"]
        P1 --> H["Supporting process"]
        E["Process spawned by docker exec"]
    end
    CLI["Docker CLI: run, top, exec, stop"] --> D
    K["Linux kernel"] --- NS
```

The diagram illustrates a main process spawning its own child processes; a process launched via `docker exec` can reside in the same namespace without **necessarily being a direct child** of the PID 1 application process. Actual parent–child relationships must be verified using PID/PPID inspection tools.

Not every container shares this layout. A simple application may run just one process, whereas Nginx runs a master and workers, or an application server may spawn multiple processes and threads. Threads are not identical to processes, and cgroup/PID limits may count tasks according to kernel mechanics.

## 3. What Is the Main Process, and Why Does PID 1 Matter?

### 3.1 The Initial Process Determines Container Lifecycle

Docker runs the command defined by the image and container creation settings. In a Linux container with its own PID namespace, the first process is numbered **PID 1 within that namespace**.

In the standard model:

1. Docker instructs the runtime to start the process from `ENTRYPOINT`/`CMD` or a command overridden on `docker run`.
2. The process starts running; Docker marks the container as `running` once initialization succeeds.
3. The main process may spawn child processes: workers, monitoring tasks, shell helpers, or programs launched via fork/exec.
4. When the initial process exits, the container's execution lifecycle ends. In an isolated Linux PID namespace, the exit of the namespace init (PID 1) also terminates all remaining processes in that namespace.
5. Docker records the container's status/exit code and may then apply a **restart policy** if configured and conditions are met.

Consequently, keeping only a shell or process supervisor alive while the actual application has died can leave Docker reporting the container as `running`. Docker does not automatically know whether the service is still handling requests properly.

### 3.2 A Container PID Can Differ from the Host PID

A process can appear as PID 1 **inside** the container while holding a different PID when viewed from the **host**. For example:

```bash
docker exec demo ps
docker top demo
```

`docker exec ... ps` runs inside the container's namespace and therefore usually shows PIDs from the container's perspective. `docker top` queries container processes via the Docker daemon and typically displays host-perspective PIDs on Linux, depending on platform and formatting. The two tables can show different PID numbers while describing the exact same process.

Never assume "the application process is always PID 1." If `--init` is used, a tiny init holds PID 1 and the application is a child process. If PID namespace sharing is configured—such as `--pid=host` or `--pid=container:<name>`—PID mapping and process visibility change; those are special configurations requiring access and isolation review.

### 3.3 PID 1 Has Special Responsibilities

Inside an isolated Linux PID namespace, PID 1 has properties that differ from ordinary processes:

- **Signals:** signals whose default action is termination may be ignored for PID 1 when the process has not installed a signal handler. Thus, an application at PID 1 must intentionally handle `SIGTERM`/`SIGINT`, or use an init capable of forwarding signals.
- **Reaping child processes:** exited child processes must have their parent call `wait` to collect their status and prevent zombies. PID 1 may also adopt orphaned processes when their parents exit, unless a suitable subreaper exists.
- **Lifecycle:** PID 1 exiting carries special consequences for the container. Never let the main process exit while only supporting processes remain running.

Docker's `--init` feature and lightweight inits like Tini handle signal forwarding and child reaping, but do not automatically fix application business bugs.

## 4. `ENTRYPOINT`, `CMD`, and Launch Forms

### 4.1 Who Is the Main Process When Running an Image?

A Dockerfile defines default commands:

```dockerfile
FROM alpine:3.21
CMD ["sleep", "300"]
```

When running:

```bash
docker run --name proc-main-008 alpine:3.21 sleep 300
```

`sleep 300` at the end of `docker run` overrides the Alpine image's default `CMD`. In this simple example without init or wrappers and with a private PID namespace, `sleep` is the container's main process.

When an image defines both `ENTRYPOINT` and `CMD`, `ENTRYPOINT` typically specifies the executable to run while `CMD` supplies default arguments (under exec form). Arguments passed to `docker run image ...` generally override `CMD`; `--entrypoint` is the mechanism to replace the entrypoint when truly needed.

### 4.2 Exec Form and Shell Form

These two Dockerfile forms have different consequences:

```dockerfile
# Exec form: the program process is executed directly
CMD ["node", "server.js"]

# Shell form: typically executed via /bin/sh -c on Linux
CMD node server.js
```

These are **alternatives**; do not place two `CMD` instructions like that in a real Dockerfile because Docker uses only the last `CMD`. The same rule applies to `ENTRYPOINT`.

In **exec form**, the runtime executes the stated program directly; when init is off and the PID namespace is not shared, that program normally becomes PID 1. This lets Docker send stop signals directly to the program and avoids an unnecessary shell layer.

In **shell form**, a shell typically becomes the initial process and runs the application as a child process; Docker sends signals to the initial process. Depending on the shell, execution optimizations, and specific script, signals may not reach the application properly. Do not assume every shell automatically forwards every signal.

**Prefer exec form** for the application's main process when shell syntax parsing is not needed. If an entrypoint script is required to prepare the environment, hand over process control using `exec`.

### 4.3 Entrypoint Scripts with `exec`

Example `entrypoint.sh`:

```sh
#!/bin/sh
set -eu

echo "Checking configuration before starting application"
# Additional validation checks can go here; do not log secrets.
exec "$@"
```

Illustrative Dockerfile for a Node.js application with an existing `server.js`:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY --chown=node:node server.js ./
COPY --chmod=755 entrypoint.sh /usr/local/bin/entrypoint.sh
USER node
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["node", "server.js"]
```

With this setup, the preparation script runs first. `exec "$@"` **replaces the shell process** with `node server.js`, making the application the main process when `--init` is not used. The script does not stay running concurrently as a process manager.

This illustrative Dockerfile requires Docker Engine/BuildKit support for `COPY --chmod` and a build context containing both files. Example tags should be replaced with organization-approved, digest-pinned, security-checked base images for production. You do not need to create these files just to understand the process rules.

When a wrapper must run multiple processes in parallel, merely ending with `exec` is not enough: the wrapper or init/supervisor must handle signals, termination, process reaping, and error states for **all** involved processes.

## 5. How Can Supporting Processes Be Spawned?

| Process source | Example | Who manages it directly? | Lifecycle notes |
| --- | --- | --- | --- |
| App spawns its own workers | Nginx master spawns workers | Application / parent process | Failed workers may be respawned by app; Docker sees only container status |
| Script launches child tasks | Shell starts a daemon and runs `wait` | Shell or supervisor | Must forward signals and call `wait` |
| Tiny init process | Docker `--init` | Init receives signals and manages children | Init is neither a healthcheck nor an orchestrator |
| `docker exec` | Running `ps`, diagnostic shell, or maintenance command | Docker runtime and the exec'd command itself | Extra command does not replace ENTRYPOINT/CMD; does not keep container alive if initial process exits |
| Runtime/healthcheck | Periodic healthcheck command if configured | Docker Engine and check binary | Healthy/unhealthy result is separate; does not automatically restart container |

### 5.1 Child Processes and Independent Processes in the Same Namespace

An application can use fork/exec or equivalent libraries to spawn child processes. These processes normally share the container's namespaces and resource limit group, yet have distinct PIDs. When a worker exits, the application itself or a supervisor must detect and handle it; Docker does not apply separate restart policies per worker.

A process launched with `docker exec` is an **additional process** inside an already running container. It shares most of the container's runtime environment (namespaces, filesystem, limits), yet the exec command has its own process and exit status; it does not become the new CMD/ENTRYPOINT.

```bash
docker exec -it my-container sh
docker exec my-container ps
```

The first command opens an interactive shell if the image contains `sh` and the terminal supports a TTY. Exiting that shell usually **does not stop the container** as long as the initial process remains running. Conversely, if the initial process has already exited, Docker cannot keep the container running solely for an exec'd shell.

### 5.2 Do You Need a Process Supervisor Inside a Container?

The common model is **one primary service responsibility per container**, though that responsibility may involve multiple processes—for example, an Nginx master managing workers. If the application already manages its child processes, adding a separate supervisor is usually unnecessary.

When forced to run multiple independent applications in the same container, a supervisor can manage startup, shutdown, signals, and error reporting; in exchange, shutdown, logging, resource accounting, and liveness become more complex. An alternative is splitting applications into separate containers/services and using Compose or an orchestrator to manage their connections. Choose the model based on operational boundaries and deployment needs rather than a rigid slogan like "only one process per container."

## 6. Zombies, Orphans, and the Role of Init

### 6.1 How Do Zombies Form?

When a child process terminates, the kernel retains a small status entry for the parent process to read via `wait` or an equivalent API. If the parent fails to collect that status, the child can remain visible as a **zombie** (stopped executing, yet not reaped).

Zombies typically **do not keep consuming CPU like a running process**, but they occupy process/PID management entries. Accumulating many zombies can cause resource exhaustion and confuse monitoring tools.

Typical sequence:

```text
Parent process spawns child process
           |
Child process terminates
           |
Kernel retains exit status
           |
Parent calls wait()/waitpid()
           |
Status is collected, zombie disappears
```

If the parent exits before the child, the surviving child process may be adopted by PID 1 or a process configured as a subreaper in the namespace, depending on the environment. When a shell serves as PID 1 without proper reaping behavior, child tasks can accumulate as zombies.

### 6.2 What Do `--init` and `init: true` Do?

Docker provides an option to add a lightweight init as the first process:

```bash
docker run --rm --init alpine:3.21 sleep 3
```

In this mode, a tiny init process (typically Tini-based Docker init in Docker Engine) holds PID 1 and runs `sleep` as a child process. Init can:

- Receive signals from the runtime and forward them to the managed application process.
- Collect exit status from adopted child processes, reducing the risk of zombie accumulation.
- Exit when its main application process exits, preserving consistent container lifecycle behavior.

In Compose, the corresponding option is:

```yaml
services:
  worker:
    image: alpine:3.21
    init: true
    command: ["sleep", "300"]
```

`--init` **does not replace** application error handling and does not guarantee every child process stops cleanly if the application spawns complex multi-level process trees. If a program runs multiple workers, design proper signal handling and cleanup inside the application or supervisor.

## 7. How Does Docker Send Signals?

### 7.1 `docker stop`: Requesting Controlled Termination

When running `docker stop`, Docker sends the configured stop signal to the container's initial process, then waits for the grace period. On Linux, the default signal is usually **SIGTERM**; if still running when the timeout expires, Docker may send **SIGKILL** to force termination.

```bash
docker stop --time 20 my-container
```

This example waits up to 20 seconds before potentially forcing a stop. The default is usually **10 seconds for Linux containers**, whereas Windows containers have separate defaults and behavior. Depending on image metadata, Dockerfile `STOPSIGNAL`, `--stop-signal`, or orchestrator settings, the initial stop signal may differ from SIGTERM.

**SIGTERM** is a termination request an application can catch to shut down cleanly. **SIGKILL** cannot be blocked or handled the same way; when killed, the application may lack time to write checkpoints, close transactions, or release resources cleanly.

### 7.2 `docker kill`, `docker restart`, and Signals

```bash
docker kill --signal=SIGTERM my-container
docker kill --signal=SIGKILL my-container
docker restart --time 20 my-container
```

The lines above illustrate **alternative options**, not a sequence of commands to run back-to-back in a live environment:

- `docker kill` uses SIGKILL by default; with `--signal=SIGTERM` it sends the specified signal without forcing an immediate kill.
- `docker restart` stops the container and then starts it again, respecting the configured stop signal and timeout.
- Sending SIGTERM does not guarantee the program stops if it lacks a handler or if the main process fails to forward signals to workers.

Sending a signal via `docker kill --signal` differs from running `docker stop` with its default grace period. Never use `docker kill` in place of graceful shutdown when transactions must be preserved.

### 7.3 Application Graceful Shutdown

A service application should handle SIGTERM in sequence:

1. Receive the signal and mark shutting-down status; remove itself from incoming request routing if supported by the architecture.
2. Stop accepting new work, close listeners, or flip readiness state.
3. Allow in-flight requests or tasks to finish within a bounded time limit.
4. Close connection pools, flush data/logs as feasible, and acknowledge messages at the right time.
5. Exit with an exit code reflecting shutdown outcome.

Minimal Node.js example illustrating a signal handler:

```javascript
const http = require('node:http');

const server = http.createServer((_req, res) => {
  res.writeHead(200, { 'content-type': 'text/plain' });
  res.end('ok\n');
});

server.listen(8080, '0.0.0.0');

function shutdown() {
  const timeout = setTimeout(() => process.exit(1), 15000);
  timeout.unref();
  server.close(() => {
    clearTimeout(timeout);
    process.exit(0);
  });
}

process.once('SIGTERM', shutdown);
process.once('SIGINT', shutdown);
```

This is a minimal example; real applications must also manage long requests, databases, queues, multiple listeners, and duplicate shutdown triggers. When configuring `stop_grace_period` or `--stop-timeout`, Docker's allotted window must be long enough for the application to clean up. Node.js on Linux must actually receive SIGTERM via ENTRYPOINT, PID 1, or init.

### 7.4 Stop Settings in Dockerfiles and Compose

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY --chown=node:node server.js ./
USER node
STOPSIGNAL SIGTERM
CMD ["node", "server.js"]
```

```yaml
services:
  api:
    build: .
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: unless-stopped
```

The Compose snippet is a separate deployment model; it requires an appropriate Dockerfile and source files in the project directory to run. `init: true` adds a tiny init, while `stop_grace_period` grants the application a shutdown window before Docker forces termination. `restart: unless-stopped` manages container lifecycle after exit per policy and **does not replace** SIGTERM handling in the application.

## 8. Observing Processes, Signals, and Resources

### 8.1 Essential Command Set

| Command | Target observed | Key limitations |
| --- | --- | --- |
| `docker ps -a` | Running, exited, and other container states | Shows container state, does not list internal workers |
| `docker top <container>` | Container processes as seen by Engine | PIDs and format depend on host/platform |
| `docker exec <container> ps` | Process list from container perspective | Requires running container and `ps` inside image |
| `docker inspect <container>` | Metadata: entrypoint, args, host PID, exit code, health, mounts | Avoid sharing ENV/secrets from output |
| `docker logs <container>` | Logs collected by the logging driver | Not guaranteed to capture stdout/stderr of `docker exec` processes |
| `docker stats <container>` | Point-in-time CPU, memory, network, and PID metrics | Does not replace historical metrics or error tracing |
| `docker events` | Container lifecycle and resource events | Filter/bound by time to avoid excessive output |
| `docker kill --signal=...` | Sends signal to container's initial process | Must know app handles the signal and verify exact target |

Observation commands normally talk to the daemon selected by your Docker context. If the CLI points to a remote Engine, PIDs and metrics belong to the remote host/Engine.

### 8.2 Inspecting the Main Process and Container State

```bash
docker inspect --format '{{.Path}} {{json .Args}}' my-container
docker inspect --format '{{.State.Status}} {{.State.Pid}} {{.State.ExitCode}} {{.State.OOMKilled}}' my-container
docker top my-container
```

- `Path` and `Args` indicate the startup program and arguments recorded by the Engine.
- `State.Pid` is normally the **host-perspective** PID of the initial process on a Linux Engine; it does not necessarily match the PID shown inside the namespace.
- `State.ExitCode` is meaningful once the process/container has exited; `OOMKilled` is a key indicator when suspecting a memory kill.
- Exit code `137` is commonly associated with SIGKILL, but not every `137` is caused by OOM; cross-check `OOMKilled`, logs, and events.

### 8.3 Resource Limits Apply to the Process Group

On Linux, cgroups generally apply across the container's set of processes, not just PID 1. For example:

```bash
docker run --rm --memory 256m --cpus 1 --pids-limit 128 alpine:3.21 sleep 30
```

This command illustrates limits supported by the Engine/kernel. If an application spawns many workers or threads, aggregate usage can still hit the container limit and trigger process kills or block new process/task creation.

- `--memory` caps cgroup memory, rather than reserving dedicated memory per worker.
- `--cpus` sets a relative CPU budget (e.g., 1 CPU) per runtime scheduling, rather than restricting the program to one thread.
- `--pids-limit` caps total tasks/processes, helpful if an application accidentally fork-bombs; exact limits depend on runtime/kernel.

A child process dying from OOM or an isolated error may not immediately cause PID 1 to exit. Inspect both application state and container-wide metrics before changing memory limits or restart policies.

### 8.4 Healthchecks and Restart Policies Do Not Monitor Individual Workers

If the main process stays alive while a vital worker dies, Docker may continue showing `running`. A well-designed healthcheck can detect that the service is no longer serving requests and mark it `unhealthy`; however, standalone Docker Engine **does not automatically restart a container solely because its healthcheck turns unhealthy**.

Restart policies such as `on-failure`, `always`, and `unless-stopped` act on container lifecycle exits, not automatically on individual child processes. If individual workers must be supervised and restarted, the application, supervisor, or orchestration platform must implement that mechanism.

## 9. Hands-On Lab: PID 1, Additional Processes, and Stopping Containers

**Prerequisites:** A test Docker Engine running, CLI access to the Engine, and ability to pull `alpine:3.21` if needed. Commands work in standard terminals using CLI syntax; PID examples focus on Linux containers.

### Step 1 — Verify the Selected Engine

```bash
docker context show
docker version
```

Confirm the Engine before creating containers. If the CLI points to a remote Docker context, lab containers will be created on the **remote Engine**, not on your laptop.

### Step 2 — Create a Container with a Simple Main Process

```bash
docker run -d --name proc-lab-008 alpine:3.21 sleep 300
docker ps --filter name=proc-lab-008
docker top proc-lab-008
docker exec proc-lab-008 ps
```

Observations:

- `docker run -d` creates and starts the container in detached mode; `sleep 300` is the main process per the command configuration.
- `docker top` displays the container's process list through the Engine.
- `docker exec proc-lab-008 ps` runs `ps` inside the container. In a private PID namespace, `sleep` usually appears as PID 1, while the temporary `ps` command gets another PID.

If `ps` is absent from an image, use an image or diagnostic tool that provides it; Alpine normally includes BusyBox `ps`. Observed PIDs can differ when init is enabled or PID namespaces are shared.

### Step 3 — Spawn a Supporting Process via `docker exec`

```bash
docker exec -d proc-lab-008 sleep 60
docker top proc-lab-008
docker exec proc-lab-008 ps
```

Now there are typically two `sleep` processes (300s and 60s) plus the short-lived `ps` process during each inspection. The extra `sleep 60` process **does not replace** the main process. Nor does it keep the container alive independently if the initial process exits.

To avoid confusion, distinguish **child processes spawned by the application itself** from **processes exec'd into the container**; both share the container environment, yet do not necessarily share a direct parent relationship.

### Step 4 — Stop the Container and Inspect Results

```bash
docker stop --time 5 proc-lab-008
docker ps -a --filter name=proc-lab-008
docker inspect --format '{{.State.Status}} {{.State.ExitCode}}' proc-lab-008
```

The stop command sends the stop signal to the initial process; if it does not respond within 5 seconds as Docker requires, Docker may force-stop it. Because a Linux PID 1 program without a signal handler can ignore default signals, **do not guess exit codes solely from using `sleep`**.

A stopped container rejects new `docker exec` calls; stopping the initial process also terminates all remaining processes inside the isolated PID namespace.

### Step 5 — Compare with `--init`

```bash
docker run -d --init --name proc-init-008 alpine:3.21 sleep 300
docker exec proc-init-008 ps
docker top proc-init-008
```

In this container, the lightweight init occupies PID 1 and `sleep` is typically a child of init. Through signal forwarding, init can help the application receive signals and handle reaping appropriately.

Finish the exercise:

```bash
docker stop --time 5 proc-init-008
docker rm proc-lab-008 proc-init-008
```

If an earlier command failed and a container was never created or was already removed, cleanup may report "No such container"; check `docker ps -a` and remove only the remaining test objects. Pulled images are not removed by `docker rm`.

### Step 6 — Predict Before Re-Running

1. If PID 1 exits while a worker is still running, will Docker keep the container `running`? In a standard isolated PID namespace, **no**; the container lifecycle ends and remaining processes are terminated.
2. If you run `docker exec -it proc-lab-008 sh` and exit the shell, does the container stop? **No**, as long as PID 1 is still running.
3. When `--init` is enabled, is the application still PID 1? **No**; init holds PID 1 and the application is usually a child process.
4. If a container is `running` yet one worker dies, will Docker's restart policy automatically revive that worker? **No**; the application, supervisor, or orchestrator must handle that.

## 10. When Should Supporting Processes Be Split into Separate Containers?

| Organization pattern | Example | Benefits | Trade-offs |
| --- | --- | --- | --- |
| Single main process managing child workers | Nginx master/workers, server spawning worker subprocesses | Matches app architecture, easy to package | Must monitor workers and handle SIGTERM/reaping |
| Single container with lightweight init | App forks subprocesses or runs via wrapper | Forwards signals and reaps orphans/zombies | Does not handle business failures or health |
| Single container with multi-process supervisor | Legacy system forced to run tightly coupled binaries | Can deploy monolithically | Harder to manage logs, error states, and per-process lifecycles |
| Multiple containers for separate roles | API, background worker, scheduler | Independent deployment, observability, resource limits, and recovery | Requires networking, volumes, Compose/orchestrator, and dependency handling |

For instance, a system has an HTTP API and a queue worker. If they have different deployment cadences, load profiles, and recovery requirements, splitting them into **two containers** usually makes it easier to scale workers independently, assign distinct memory limits, and pinpoint which container failed. They can still share the same image with different commands if appropriate, communicating over a network and external data/queue services.

Conversely, do not split Nginx workers into separate containers when the Nginx master already manages workers for that exact purpose. The right boundary is **operational unit and responsibility**, not an absolute PID count.

## 11. Diagnosing Process and Signal Failures

| Symptom | Causes to inspect | Verification / Action |
| --- | --- | --- |
| Container `running` yet API does not respond | Dead worker, hung app, broken listener, or failed dependency | `docker top`, `docker exec ... ps`, healthcheck, logs, and port check |
| `docker stop` takes a long time then kills container | PID 1 ignores SIGTERM, wrapper drops signal, or cleanup exceeds timeout | Inspect Dockerfile ENTRYPOINT/CMD, add `exec`/signal handler, review shutdown timeout |
| Container stops when startup script exits | Script was main process, backgrounded app, and exited | Have script `exec` main app, or `wait`/supervise properly |
| Container stays running despite critical app dying | PID 1 is a living shell/supervisor unaware of child failure | Make main process reflect workload state; add healthcheck/alerts |
| Many processes in state `Z` | Parent process fails to reap exited children | Inspect PID/PPID, fix `wait` logic, consider `--init` |
| `docker exec` fails | Container stopped or image lacks target binary | `docker ps -a`, check command and permissions; never rely on exec to keep container alive |
| `docker logs` lacks output from diagnostic exec commands | Exec output uses separate streams and isn't always captured in container logs | Inspect exec output directly, or route app logs to stdout/stderr/driver |
| Exit code 137 | SIGKILL from OOM or other causes | Check `State.OOMKilled`, Docker events, resources, and monitoring history |
| Cannot create more processes or threads | PIDs limit, memory limit, or OS constraint | `docker stats`, inspect `PidsLimit`, check cgroups and application |
| Child processes still fail to shut down cleanly | Parent fails to forward signals or wait for children | Add signal handling, process-group management, and `wait`; use suitable init/supervisor |

Gather overall diagnostics with:

```bash
docker ps -a
docker inspect --format '{{.State.Status}} {{.State.Pid}} {{.State.ExitCode}} {{.State.OOMKilled}}' my-container
docker top my-container
docker logs --tail 100 my-container
docker stats --no-stream my-container
```

If `my-container` has already stopped, commands like `docker top` or `docker stats` may no longer return live process data; rely on `docker inspect` and previously collected logs/metrics for analysis.

## 12. Security and Operational Reliability

Process organization directly impacts security and reliability:

- **Process privileges:** use `USER` in Dockerfiles or `--user` when appropriate, restrict Linux capabilities, and apply seccomp/AppArmor/SELinux per environment. Additional processes via `docker exec` can run under a specified user; never arbitrarily exec as root to modify production data.
- **PID namespace:** keep default PID isolation unless there is a clear requirement. Sharing PID namespaces expands process visibility and increases blast radius if compromised.
- **Resource limits:** set memory, CPU, and `--pids-limit` to fit the entire process tree. Do not size memory for the main process alone while ignoring workers.
- **Signals and shutdown:** ensure SIGTERM reaches the right program, provide enough stop time to finish requests, and prevent business-state loss.
- **Secrets and logs:** avoid printing environment variables containing credentials, sensitive arguments, or full `docker inspect` dumps in public channels. Debugging with `docker exec` should not mutate application state unintentionally.
- **Application supervision:** use healthchecks, metrics, logs, and alerts for critical workers. Restart policies react only to container lifecycle exits, not worker failures.
- **Reproducible deployments:** define CMD/ENTRYPOINT, user, signals, and shutdown in Dockerfiles/Compose; avoid manual edits inside running containers.

For applications that must preserve tasks, combine signal handling with transactions, idempotency, queue acknowledgements, and durable storage via appropriate databases or volumes. A clean restart does not prevent losing state stored solely in RAM.

## 13. Self-Check Questions

1. **Can a single container have multiple processes?** Yes. Docker typically tracks lifecycle via the initial process, while the application may spawn workers or additional processes may be run via `docker exec`.
2. **Is PID 1 inside a container guaranteed to be PID 1 on the host?** No. PID namespaces create separate views; the host may assign a different PID.
3. **What happens when the initial process exits inside an isolated Linux PID namespace?** The container terminates, and all remaining processes in that namespace are terminated as well.
4. **Does `docker exec -it container sh` change the container's CMD/ENTRYPOINT?** No; it is an additional process that exists only while the container is running.
5. **Why can a shell-form ENTRYPOINT cause slow shutdowns?** A shell typically receives signals instead of the application; if it fails to forward them, the program may never receive SIGTERM.
6. **What is the role of `exec "$@"` in an entrypoint script?** It replaces the shell with the main program so signals and exit status reflect that program directly.
7. **What problem does `--init` help with?** It forwards signals to the managed program and reaps orphans/zombies where appropriate; it does not fix business logic bugs.
8. **If a worker dies while PID 1 stays alive, will a restart policy automatically restart the container?** No, unless the main process also exits or a separate orchestrator/mechanism takes action.
9. **Can `SIGKILL` give an application time to flush transactions?** No. Graceful shutdown requires SIGTERM and an adequate wait window.
10. **Does exit code 137 prove OOM?** No. It is commonly tied to SIGKILL; inspect `OOMKilled` and related evidence.
11. **Why do many zombies not imply high CPU usage?** Zombies are terminated processes awaiting reaping by their parent; they primarily retain process-management metadata.
12. **When should a worker and API be split into separate containers?** When they have distinct operational boundaries, scaling needs, resource limits, or recovery requirements and can communicate over appropriate networks or queues.

**Key takeaway:** **A container is a unit of execution environment and lifecycle management**, not a "strictly one process" constraint. The initial process (usually PID 1 in an isolated PID namespace) determines whether the container stays running; supporting processes must be supervised by the application or a supervisor. Exec-form Dockerfiles, proper signal forwarding, reaping, `--init`, and graceful shutdown eliminate hard-to-diagnose failures during deployment and operations.
