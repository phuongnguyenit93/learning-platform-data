# Using a Tiny Init Process with `--init`

A container that runs fine normally can take a very long time to stop during new version deployments, fail to close connections upon receiving `SIGTERM`, or accumulate many `defunct` (zombie) processes. These symptoms stem from how the main process and child processes behave in a Linux container. Docker provides the **`docker run --init`** option to place a tiny init process in front of your application, helping to **forward signals** and **reap terminated orphaned child processes**.

This lesson belongs to the **Processes and Signals** chapter of the Docker module. The goal is to understand why PID 1 is special, when `--init` helps, how to use it with Docker Engine and Compose, and how to verify safe shutdown. Examples use **Linux containers**; certain behaviors around signals, `/proc`, and `fork()` do not apply directly to Windows containers.

## 1. Why Does PID 1 in a Container Matter?

In the standard Linux container model, processes inside share a PID identifier space (*PID namespace*). The first process in this space is normally seen as **PID 1**. Docker binds the container's lifecycle to the main process launched from `ENTRYPOINT` and/or `CMD`.

For example:

```bash
docker run --rm alpine:3.21 sh -c 'echo "PID=$$"; ps'
```

If no init is inserted and a shell process is launched directly as the main process, the shell usually sees itself as PID 1. In another setup, PID 1 could be Python, Java, Node.js, Nginx, or a wrapper shell. **Do not assume PID 1 is the real application** without inspecting the running processes.

PID 1 carries two operational responsibilities to understand:

1. **Signal behavior:** Linux applies special rules to the init process of a PID namespace. An application relying on the *default signal action* may not terminate as expected when it is PID 1 itself. Actual behavior depends on the application and installed signal handlers.
2. **Reaping terminated child processes:** when a child process exits, its parent normally must call the `wait()`/`waitpid()` family of functions to collect its exit status. Otherwise, the process entry can remain in a **zombie** state.

Containers are designed for process isolation; they **do not automatically provide full init-system behavior** simply by running an application in Docker.

### Distinguishing Child Processes, Orphans, and Zombies

| Concept | State | What happens | Role of init |
| --- | --- | --- | --- |
| **Child process** | Living or recently exited child | Parent spawns child and can manage/`wait` on it | Init does not manage all children still owned by their parent |
| **Orphan** | Running process whose parent has exited | OS reassigns parent to init or an appropriate subreaper | Init can adopt orphaned children |
| **Zombie** | Process that exited but hasn't been `wait`ed on by parent | PID/exit-status entry has not been reaped yet | Init reaps adopted children when they finish |

**A zombie is not a process consuming CPU to execute code.** However, zombies still occupy process-management table entries until reaped; prolonged accumulation of many zombies can contribute to exhausting PIDs or process limits.

A crucial point: **a tiny init cannot automatically `wait` on behalf of a living parent holding zombies of its own**. It is specifically effective for children that become orphans and are adopted by the init process.

## 2. How Does `--init` Change the Process Tree?

Docker Engine provides the `--init` option for `docker run`. When enabled, Docker injects a tiny init process into the container; in Docker Engine's default setup, this `docker-init` binary is based on **Tini**.

```mermaid
flowchart TB
    subgraph A["Without --init"]
      A1["PID 1: application"]
      A2["Worker/child process"]
      A1 --> A2
    end
    subgraph B["With --init"]
      B1["PID 1: docker-init (Tini-based)"]
      B2["PID 2: application"]
      B3["Worker/child process"]
      B1 --> B2
      B2 --> B3
    end
    S["Docker stop / signal"] -.-> A1
    S -.-> B1
```

Two primary duties of a tiny init:

- **Signal forwarding:** when init receives an eligible signal, it forwards it to the main child process it manages. The application must still handle the signal itself if it needs to close connections, finish jobs, and persist state safely.
- **Reaping:** when adopted children exit, init calls `wait` to reap their status, preventing unhandled orphans from accumulating as zombies.

A tiny init is **not** a full init system like systemd: it does not manage service dependencies, schedules, networking, logging, health checks, or automatic restarts of business processes. Managing restart policies, resources, networking, and volumes remains the job of Docker/Compose configuration or an orchestration platform.

### Basic Syntax

```bash
docker run --init --name my-app IMAGE
```

Note that `--init` is a **`docker run` option placed before the IMAGE name**. If placed after IMAGE, it may be passed as an argument to the container command or cause an error.

Running a simple program:

```bash
docker run --rm --init alpine:3.21 sh -c 'echo "shell PID=$$"; ps'
```

In a typical PID namespace, `docker-init` appears at PID 1 while your program is a child process. Some shells optimize by `exec`-ing the final command, so the tree may vary slightly in simple examples; **the principle remains that init sits in front of the application**.

Verify using Docker metadata:

```bash
# Run detached so there is time to observe:
docker run -d --name init-inspect --init alpine:3.21 sleep 300

docker inspect --format '{{.HostConfig.Init}}' init-inspect
docker exec init-inspect ps -o pid,ppid,stat,args

docker stop init-inspect
docker rm init-inspect
```

`HostConfig.Init` is expected to be `true`, and `ps` inside the container shows init at PID 1. Running `docker exec` also spawns a temporary process for inspection. In setups using non-default PID namespaces or custom Docker daemon settings, interpret output according to the actual configuration.

## 3. Signal Path When Stopping a Container

When an operator runs `docker stop`, Docker attempts to stop the container in a controlled manner:

1. Docker sends the **stop signal** to the container's main process; on Linux the default is usually `SIGTERM`, unless image or runtime settings specify another signal.
2. Docker waits for the **grace period**. Default for typical Linux containers is 10 seconds; adjustable via command flags or configuration.
3. If the main process has not exited after the timeout, Docker forces termination with `SIGKILL`. This signal cannot be caught by the application for cleanup.

With `--init` enabled, **init receives the stop signal first** and forwards it to the main child program:

```mermaid
sequenceDiagram
    participant O as Operator
    participant D as Docker Engine
    participant I as docker-init (PID 1)
    participant A as Application (child)
    O->>D: docker stop --time 15 app
    D->>I: SIGTERM (or configured stop signal)
    I->>A: Forward signal
    A->>A: Stop accepting work, finish in-progress tasks
    A-->>I: Exit with exit status
    I-->>D: Reap child, exit
    D-->>O: Container stopped
```

If the application does not exit, this flow branches to timeout and forced termination. **`--init` does not create an infinite grace period** and does not add graceful shutdown logic to an application that lacks it.

### Commonly Confused Commands

| Command | Behavior | When to use |
| --- | --- | --- |
| `docker stop app` | Sends stop signal, waits grace period, then forces stop if needed | Stopping services normally |
| `docker stop --time 15 app` | Grants up to the specified wait time before forced stop | App needs more time to close connections/jobs |
| `docker kill --signal=SIGTERM app` | Sends `SIGTERM`, without `docker stop`'s wait-and-escalate sequence | Testing signal handlers or sending a specific signal |
| `docker kill app` | Sends `SIGKILL` by default to force stop | Only when immediate termination is genuinely needed |
| `docker restart app` | Stops and then starts the container again | When a restart is needed; still consider in-flight requests |

**Do not use default `docker kill` to test graceful shutdown.** Test with `docker stop` and observe logs as the application receives the signal, finishes work, and exits.

### `STOPSIGNAL` and Compose Settings

A Dockerfile can declare the stop signal:

```dockerfile
STOPSIGNAL SIGTERM
```

Compose can specify:

```yaml
services:
  app:
    image: example/app:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
```

`STOPSIGNAL`/`stop_signal` defines the **signal requesting stop**. `stop_grace_period` defines the **wait window** before force kill. `init: true` requests the **tiny init process**. These are three distinct settings and often must be combined for the desired behavior.

## 4. Lab 1 — Observing PID 1 Before and After `--init`

Ensure Docker Engine can run Linux images and pull the Alpine image. Commands assume a shell like Bash; in PowerShell, place each command on one line or adjust line-continuation syntax.

### Step 1: Run a Container Without `--init`

```bash
docker run -d --name pidlab-plain alpine:3.21 sleep 300
docker inspect --format '{{.HostConfig.Init}}' pidlab-plain
docker exec pidlab-plain ps -o pid,ppid,stat,args
```

On a Docker Engine where daemon-level default init is off, `sleep` is usually PID 1 and `HostConfig.Init` is not `true`. If `ps` displays a different process tree, check daemon settings, image, and runtime rather than guessing from the container name.

### Step 2: Run with `--init`

```bash
docker run -d --name pidlab-init --init alpine:3.21 sleep 300
docker inspect --format '{{.HostConfig.Init}}' pidlab-init
docker exec pidlab-init ps -o pid,ppid,stat,args
```

This time PID 1 is typically `docker-init` (Tini); `sleep` becomes a child of init. In both containers, the business command remains `sleep 300`. **`--init` changes process management, not the workload performed by the image.**

### Step 3: Stop and Clean Up the Lab

```bash
docker stop --time 5 pidlab-plain pidlab-init
docker ps -a --filter 'name=pidlab-'
docker rm pidlab-plain pidlab-init
```

`--rm` is omitted in both runs so we can inspect containers after they stop. Cleanup should remove only the containers created for this lab.

## 5. Lab 2 — The Application Must Still Handle SIGTERM Itself

The previous lab showed PID 1 placement; this lab shows that init **forwards** the signal, yet the application still needs shutdown logic. Create an empty directory containing `Dockerfile` and `app.py`.

File `app.py`:

```python
import os
import signal
import time

stopping = False


def handle_sigterm(signum, frame):
    global stopping
    print(f"received SIGTERM, pid={os.getpid()}", flush=True)
    stopping = True


signal.signal(signal.SIGTERM, handle_sigterm)
print(f"application started, pid={os.getpid()}", flush=True)

while not stopping:
    time.sleep(0.2)

print("graceful shutdown completed", flush=True)
```

File `Dockerfile`:

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY app.py .
CMD ["python", "-u", "/app/app.py"]
```

Build the image:

```bash
docker build -t tiny-init-lab:1.0 .
```

### Step 1: Run Without Init

```bash
docker run -d --name tiny-lab-plain tiny-init-lab:1.0
docker logs tiny-lab-plain
docker stop --time 5 tiny-lab-plain
docker logs tiny-lab-plain
```

Here the Python app is normally PID 1. Because it registered a `SIGTERM` handler, it **can still shut down cleanly** even without `--init`. Expected logs:

```text
application started, pid=1
received SIGTERM, pid=1
graceful shutdown completed
```

### Step 2: Run with Init Enabled

```bash
docker run -d --name tiny-lab-init --init tiny-init-lab:1.0
docker logs tiny-lab-init
docker stop --time 5 tiny-lab-init
docker logs tiny-lab-init
```

This time the app usually has a PID **other than 1**, because init occupies PID 1. Logs still include `received SIGTERM` and `graceful shutdown completed`: init receives the signal, forwards it to Python, and Python cleanly exits its loop.

### Step 3: Check Exit Codes and Clean Up

```bash
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' tiny-lab-plain
docker inspect --format '{{.State.Status}} {{.State.ExitCode}} {{.State.OOMKilled}}' tiny-lab-init
docker rm tiny-lab-plain tiny-lab-init
```

When the example runs as expected, Python finishes normally and the exit code is usually `0`. Do not build diagnostics around a single fixed exit code: `137` can stem from `SIGKILL`, timeout expiration, or other kill events; cross-check `OOMKilled`, logs, and events.

**Key takeaway:** having init does not mean the application needs no handler. Conversely, a well-written application can run stably as PID 1 directly; `--init` adds a helpful layer for child management and signal forwarding when needed.

## 6. Lab 3 — Reaping When Child Processes Become Orphans

To see orphan reaping in action, we can write a Linux program that intentionally produces a child process whose parent dies. This is a **simulation lab**, not a worker-spawning pattern for production applications.

In the same directory as Lab 2, add `orphan.py`:

```python
import os
import time

# Parent creates a child.
child = os.fork()
if child == 0:
    # Child creates grandchild, then exits early.
    grandchild = os.fork()
    if grandchild == 0:
        time.sleep(4)
        os._exit(0)
    os._exit(0)

# Parent only waits on the direct child, not the grandchild.
os.waitpid(child, 0)
print(f"original parent pid={os.getpid()}, grandchild is orphaned", flush=True)
while True:
    time.sleep(1)
```

Update Lab 2's Dockerfile to copy the extra file:

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY app.py orphan.py ./
CMD ["python", "-u", "/app/app.py"]
```

Rebuild the image:

```bash
docker build -t tiny-init-lab:1.0 .
```

Run both versions to compare:

```bash
docker run -d --name orphan-plain tiny-init-lab:1.0 \
  python -u /app/orphan.py

docker run -d --name orphan-init --init tiny-init-lab:1.0 \
  python -u /app/orphan.py

docker logs orphan-plain
docker logs orphan-init
```

After the grandchild finishes (a few seconds after startup), inspect:

```bash
docker exec orphan-plain ps -o pid,ppid,stat,args
docker exec orphan-init ps -o pid,ppid,stat,args
```

In the **no-init** case, Python sits at PID 1 without `wait`ing on the orphaned grandchild, so you **may** see a process in `Z`/`defunct` state. In the **with-init** case, the orphaned grandchild is adopted by init and reaped after exiting, leaving no lingering zombie. Observations depend on command timing and how `ps` in the image formats states; examine PID, PPID, and STAT rather than searching for a single string.

**Scope limitation:** if a living application keeps zombies that are **its own direct children** without calling `wait`, a tiny init cannot steal parenthood of those children to reap them immediately. You must fix the application or its internal process manager.

Clean up the simulated containers:

```bash
docker rm -f orphan-plain orphan-init
```

`docker rm -f` here is only for these two simulated containers running infinite loops. For real services, use `docker stop` first so the application gets a chance to shut down cleanly.

## 7. Shell Form, Exec Form, and the Signal Path

An important question is **who directly receives signals from init**. Compare:

| Dockerfile configuration | Typical process tree | Risk |
| --- | --- | --- |
| `CMD ["python", "-u", "app.py"]` | init → Python (with `--init`) | Python receives forwarded signals directly |
| `CMD python -u app.py` | init → `/bin/sh -c ...` → Python | Shell may not forward signals to Python |
| `ENTRYPOINT ["./start.sh"]`; script calls `python app.py` without `exec` | init → shell script → Python | Shell may block or fail to forward signals properly |
| `ENTRYPOINT ["./start.sh"]`; script calls `exec python app.py` | init → Python after `exec` | Python replaces shell and becomes direct child of init |

When using shell form:

```dockerfile
CMD python -u /app/app.py
```

Docker typically runs the command via `/bin/sh -c`. When init forwards `SIGTERM` to the shell, the shell is **not guaranteed** to forward it to Python. Therefore, enabling `--init` alone does not necessarily fix slow-stopping applications.

### Prefer Exec Form Whenever Possible

```dockerfile
CMD ["python", "-u", "/app/app.py"]
```

Exec form launches the main process directly without adding an intermediate shell for the command. When `--init` is enabled, init forwards signals straight to the application.

### If a Startup Script Is Needed, Use `exec` in the Right Place

Example `start.sh`:

```sh
#!/bin/sh
set -eu

echo "preparing application"
# Perform brief preparation tasks that have an explicit end.
exec python -u /app/app.py
```

Dockerfile:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py start.sh ./
CMD ["sh", "/app/start.sh"]
```

The shell's `exec` builtin **replaces the shell with the Python process**, avoiding an extra child that needs the shell to relay signals. This is useful when a script only prepares the environment before handing control to the application.

If a wrapper genuinely must **manage multiple parallel children**, `exec`-ing a single child is insufficient. The wrapper must handle signals and `wait` on the processes it creates, or use a process manager built for that purpose. A tiny init does not replace a wrapper's business-level supervision.

## 8. Configuring `init: true` in Docker Compose

For services managed by Docker Compose, the equivalent setting is **`init: true`**:

```yaml
services:
  app:
    build: .
    image: tiny-init-lab:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 15s
```

Save `compose.yaml` alongside `Dockerfile` and `app.py` in Lab 2 or Lab 3. Then run:

```bash
docker compose up -d --build
docker compose ps
docker compose logs app
docker compose stop
docker compose logs app
docker compose down
```

Configuration meanings:

- `init: true`: requests a tiny init at PID 1 inside the service container.
- `stop_signal: SIGTERM`: signal Compose sends to request stop.
- `stop_grace_period: 15s`: wait duration before forced termination.

You can retrieve the specific container ID with `docker compose ps -q app` and run `docker inspect` against it to verify `HostConfig.Init`, `StopSignal`, and related fields. Do not assume that merely having `init: true` in the Compose file means the **currently running container** was recreated with that setting; inspect the actual container.

### Compose and Dockerfiles Operate at Different Layers

| Layer | Settings | Purpose |
| --- | --- | --- |
| Dockerfile | Exec-form `CMD`/`ENTRYPOINT`, `STOPSIGNAL` | Defines default main process and stop signal for the image |
| Docker CLI | `docker run --init`, `docker stop --time` | Selects init and manages a single container at runtime |
| Compose | `init: true`, `stop_signal`, `stop_grace_period` | Declares service behavior at container creation time |
| Application | SIGTERM handler, shutdown hooks, `wait` on children, timeouts | Performs actual graceful shutdown |

If the image is configured properly yet the deployment omits `init: true`, the container will have a different process tree. Conversely, enabling init properly while the app ignores SIGTERM still risks forced termination when the grace period expires.

## 9. When to Use `--init` vs. When to Fix the Application

| Scenario | Role of `--init` | What still needs to be done |
| --- | --- | --- |
| App spawns children/workers that may become orphaned | Init adopts and reaps exited orphans | App must manage direct children and shut down workers properly |
| Third-party image not optimized for PID 1 | Moves PID 1 role to tiny init, forwards signals | Test actual signal delivery and exit behavior |
| Single-process app handles SIGTERM well | May be optional, though still helpful | Maintain signal handler and graceful shutdown |
| Dockerfile uses shell form that drops signals | Init only sends signal to its direct child shell | Switch Dockerfile to exec form or fix wrapper with `exec`/proper traps |
| Multiple independent services in one container | Not a full orchestrator or service manager | Consider splitting into separate containers/Compose; if needed, use a proper supervisor |
| Needs restart after failures | Does not auto-restart the app | Configure `--restart`, Compose `restart`, or an orchestrator |
| App hits OOM or CPU overload | Does not alter resource limits | Use `--memory`, `--cpus`, metrics, and fix performance issues |
| Needs host isolation | Not a sandbox/privilege-reduction mechanism | Choose appropriate user, capabilities, filesystem, seccomp, and policies |

Docker's `--init` is appropriate when you need a minimal PID 1 and basic reaping behavior. If a system requires ordered startup of multiple processes, independent restarts of sub-services, dependency monitoring, and per-process policies, use a different architecture or process manager.

### `--init` Differs from `docker init`

Despite similar wording, the two have completely different functions:

- `docker run --init ...`: enables a **tiny init process when running a container**.
- `docker init`: a command that helps **scaffold project configuration files** (Dockerfile, Compose, etc.) when supported by your Docker CLI version.

This lesson focuses exclusively on the container runtime's `--init` flag.

## 10. Security, Lifecycle, and Operational Impact

### 10.1. Choosing the Right Stop Timeout

Suppose an HTTP API needs to stop accepting new requests, finish active requests, and flush logs before exiting. `--init` helps if the process tree needs management, yet **the timeout value must still reflect the real application**.

If the application needs up to 20 seconds to complete requests, using `docker stop --time 5` risks premature forced termination. Conversely, choosing an excessively long timeout can delay rollouts. Optimize by measuring shutdown duration under realistic load, setting finite bounds, and tracking forced-kill occurrences.

### 10.2. Using Signal Handlers to Protect Data

A good handler typically:

1. Marks shutting-down state or removes the container from new traffic routing per application/platform mechanics.
2. Stops accepting new jobs or connections when business logic allows.
3. Completes or hands off in-flight operations within a time limit.
4. Closes sockets, connection pools, and flushes essential data.
5. Exits with an appropriate exit code for Docker/Compose/orchestrator evaluation.

Never run unbounded work directly inside a signal handler. In some runtimes, the handler should only set a flag or event, letting the main loop or shutdown hook execute teardown.

### 10.3. Do Not Conflate Init with Root Privileges

Adding a tiny init **does not require the application to run privileged**. Docker still needs proper non-root user configuration, file permissions, resource limits, and network policies. Having a process manage PID 1 grants no security boundary for the application and does not replace image and dependency governance.

### 10.4. Health Checks and Restart Policies Remain Separate

`HEALTHCHECK` / Compose `healthcheck` monitors application health; `restart` tells the Docker daemon whether to restart a container after it exits. `--init` only helps the process tree behave properly. A container with init can still become **unhealthy**, get OOM-killed, or exit with an error code like any other container.

### 10.5. Moving to an Orchestration System

In Kubernetes, Docker CLI's `--init` flag **does not automatically translate** into a Pod attribute. Kubernetes uses its own CRI/runtime and has separate lifecycle and termination grace period mechanics. If an application requires a tiny init inside the image, choose a solution compatible with that platform—such as baking Tini into the image/entrypoint when needed—while complying with the platform's security policies and signal handling. Never assume Kubernetes nodes run Docker Engine or expose `docker run --init` to Pods.

## 11. Troubleshooting Common Failures

### Layered Inspection Workflow

When a container fails to stop smoothly or accumulates zombies, inspect in order:

1. **Are you inspecting the right container and daemon?** Run `docker context show` and `docker ps -a` to confirm the target container.
2. **Was init actually enabled at container creation?** `docker inspect --format '{{.HostConfig.Init}}' CONTAINER`.
3. **Who is PID 1, and who are its direct children?** `docker exec CONTAINER ps -o pid,ppid,stat,args` if the image includes inspection tools.
4. **Does the startup command use an intermediate shell?** Check `docker inspect`, Dockerfile, and entrypoint script; verify `exec` and forwarding.
5. **How does the app react to the stop signal?** Check logs, stop duration, handler, exit code, and `OOMKilled`.
6. **Which parent owns the zombies?** Inspect PPID; if a living application parent fails to `wait` on children, fix process management inside the application.

Quick inspection commands:

```bash
docker context show
docker ps -a
docker inspect --format \
  'init={{.HostConfig.Init}} pid={{.State.Pid}} status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  CONTAINER
docker inspect --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}' CONTAINER
docker logs --tail 100 CONTAINER
```

`.State.Pid` in `docker inspect` output is the PID viewed from the host/daemon context, **not necessarily matching** PID 1 seen inside the container's PID namespace.

| Symptom | Causes to check | Action |
| --- | --- | --- |
| `--init` rejected as invalid app argument | Placed `--init` **after** image name or syntax error | Place before IMAGE: `docker run --init IMAGE ...` |
| `docker stop` waits for full timeout | App ignores/lacks signal handler, wrapper fails to forward, or shutdown takes too long | Inspect process tree and logs; fix exec form/trap; tune grace period |
| Init enabled yet zombies still appear | Zombie's parent is alive and fails to `wait`; or transient snapshot | Identify PPID; fix parent process, assess whether zombies persist |
| App logs show no SIGTERM | Signal went to shell wrapper instead of app; handler doesn't log; or quick kill | Use exec form, `exec` in scripts, verify stop signal and handler |
| Container stops with code `137` | Could be SIGKILL after timeout, forced kill, or OOM | Check `.State.OOMKilled`, events, timeout, dmesg/metrics as permitted |
| `ps` missing or flags unsupported | Minimal/distroless image or different `ps` version | Use `docker top`, `/proc`, suitable debug tooling, or runtime observation |
| Compose has `init: true` yet inspect shows false | Container created from old config, wrong Compose project/context | `docker compose config`, verify project name, recreate container with updated config |
| App exits cleanly yet jobs are lost | Missing drain, checkpointing, or timeout too short | Design business shutdown; init only forwards signals and reaps |
| Trying to enable init on Kubernetes Pod via `docker run --init` | Pods are not created via Docker CLI | Use Kubernetes-compatible lifecycle/runtime settings and image configuration |

### Why Is Adding Init Not Enough When Running a Shell Script?

Consider this Dockerfile:

```dockerfile
FROM python:3.13-alpine
COPY app.py /app/app.py
CMD ["sh", "-c", "python -u /app/app.py & wait"]
```

The process tree may be `docker-init → sh → python`. When Docker sends `SIGTERM`, init forwards it to the shell, which does not automatically guarantee forwarding to Python. Replace the configuration with:

```dockerfile
CMD ["python", "-u", "/app/app.py"]
```

or use a script ending in `exec python ...`. If you genuinely must manage multiple children, implement proper traps, signal propagation, and `wait` inside the wrapper. Never try to work around this by setting `--time` to infinity.

## 12. Reinforcement Exercises

**Question 1.** A container runs a Python program directly as PID 1. Why might a tiny init still be needed even without running full systemd?

**Question 2.** When `docker run --init` is enabled, which process is normally PID 1 and what is the application process? Which two commands verify this?

**Question 3.** A container uses `--init`, yet its startup instruction is shell-form `CMD python app.py`. Why might Python still miss `SIGTERM`?

**Question 4.** Docker sent `SIGTERM`, yet after the wait period the container still hasn't exited. Can `--init` guarantee clean shutdown by itself? What might Docker do next?

**Question 5.** A child exited while its parent is still running without calling `wait`. Can init at PID 1 immediately reap that zombie?

**Question 6.** Why is default `docker kill app` unsuitable for testing a `SIGTERM` handler? Which command should you use?

**Question 7.** In Compose, which three keys correspond to enabling init, selecting the stop signal, and setting the grace period?

**Question 8.** An image runs fine with Docker CLI `--init`, yet behaves differently on Kubernetes. What should you inspect?

### Suggested Answers

1. PID 1 has special signal rules and is responsible for reaping children/orphans. A tiny init forwards signals and reaps exited adopted child processes.
2. Typically `docker-init` is PID 1 and the app is a child. Verify with `docker inspect --format '{{.HostConfig.Init}}' CONTAINER` and `docker exec CONTAINER ps -o pid,ppid,stat,args`.
3. Init forwards the signal to its direct child, the shell; the shell may not forward it to Python. Prefer exec form or `exec`.
4. No. Once the grace period expires, Docker may force-stop with `SIGKILL`; the application must implement shutdown logic and an appropriate timeout.
5. No. A living parent must `wait` on its own children. Init helps reap adopted children after their original parent terminates.
6. `docker kill` sends `SIGKILL` by default. Use `docker stop` to test the graceful lifecycle, or `docker kill --signal=SIGTERM` to test signal receipt alone.
7. `init: true`, `stop_signal: SIGTERM`, and `stop_grace_period: 15s` (duration depends on workload).
8. Check the runtime/entrypoint/app handler, Kubernetes termination mechanics, and grace period; consider baking a tiny init into the image if genuinely necessary.

## Official References

- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/): main process responsibilities, child management, and `--init`.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--init` option and Tini-based `docker-init`.
- [Docker Docs — docker container stop](https://docs.docker.com/reference/cli/docker/container/stop/): stop signal, grace period, and forced termination on timeout.
- [Docker Docs — Compose services](https://docs.docker.com/reference/compose-file/services/): `init`, `stop_signal`, and `stop_grace_period`.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/): `ENTRYPOINT`, `CMD`, and `STOPSIGNAL`, exec form vs. shell form.
- [Tini — A tiny but valid init for containers](https://github.com/krallin/tini): Tini project documentation on signal forwarding and zombie reaping.

**Key takeaway:** `--init` places a minimal PID 1 process to **forward signals** and **reap exited orphans**. Safe container stops still require proper launch commands (`exec`/exec form), an application that handles `SIGTERM` and manages its own children, and enough timeout for business work to finish.
