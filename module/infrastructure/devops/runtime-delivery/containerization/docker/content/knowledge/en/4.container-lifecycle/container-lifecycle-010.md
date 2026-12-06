# Why a Container Exits When Its Main Process Terminates

A very common situation when starting out with Docker: you run `docker run -d`, Docker returns a container ID, yet a few seconds later `docker ps` no longer shows the container. Beginners often assume Docker crashed, when in fact the container may simply have finished its task as designed.

**A container's lifecycle is tied to the main process launched when the container starts.** Once that main process terminates, Docker considers that container run finished and transitions its state to `exited`. A container does not have to run forever: a container for a one-off task can finish with exit code `0`, which is success. For long-lived APIs, workers, or databases, the main process must stay running and handle stop signals properly.

In the *Container Lifecycle* chapter of the Docker module, understanding this relationship is foundational for using `docker run`, writing Dockerfiles, defining Compose setups, diagnosing early exits, and building reliable deployment workflows.

## Learning Objectives

After this lesson, you will be able to:

- Explain how Docker launches the main process and why the container transitions to `exited` when that process ends.
- Distinguish containers that are **running**, **exited**, **removed**, and looping in **restarting**.
- Analyze the impact of `CMD`, `ENTRYPOINT`, exec/shell forms, application daemonization, and `docker run -d`.
- Understand the role of PID 1, `SIGTERM`, `SIGKILL`, exit codes, `--init`, and restart policies.
- Use `docker ps -a`, `docker logs`, `docker inspect`, and `docker wait` to identify why a container stopped.
- Choose suitable Dockerfile directives and shutdown workflows for long-running services versus one-off jobs.

## 1. A Container Is Bound to One Main Process

A Docker image holds a filesystem along with metadata such as the default startup command. When creating a container, Docker Engine coordinates with the container runtime to set up isolation (namespaces, cgroups, filesystem, networking) and then launches an initial process. **This process anchors the container's lifecycle.**

For a standard Linux container, the initial process is **PID 1 inside the container's PID namespace**. The PID visible inside the container can differ from the corresponding PID on the host machine. When PID 1 terminates, the container's PID namespace no longer has an init process to sustain it; any remaining processes inside that namespace are terminated. Docker records the container's state and exit code.

If you enable Docker's init mechanism with `--init`, a tiny init process holds PID 1, spawns the application as a child process, and handles signals/reaping child processes. When the main application exits, init also exits and the container stops. Thus it is more accurate to state:

> **A container lives by the lifecycle of its primary startup process (or the init process supervising the primary application), not by the number of files, images, ports, or child processes it may have spawned.**

```mermaid
flowchart TD
    I["Image + run configuration"] --> C["docker create: container in created state"]
    C --> S["docker start: runtime starts main process"]
    S --> R["Container: running"]
    R --> P{"Main process still running?"}
    P -->|"Yes"| R
    P -->|"No"| E["Container: exited + exit code"]
    E --> Q{"Restart policy triggered?"}
    Q -->|"Yes"| S
    Q -->|"No"| Z["Container still exists until removed"]
    Z --> X["docker rm / --rm: removed"]
```

Key point: a container can **exist without running**. `docker ps` lists only running containers by default, whereas `docker ps -a` lists stopped containers as well. If `--rm` is used, Docker deletes the container automatically after it stops; then it disappears from `docker ps -a` too.

### One main process can have multiple child processes

For example, a web server can spawn worker children, a script can invoke other programs, or a process manager can supervise multiple services. What determines container survival is not having strictly one process, but whether **the designated entry-point process remains alive**. If a wrapper shell finishes and exits while backgrounded children keep running, the container still terminates.

## 2. First Experiment: Exiting Successfully Is Not an Error

Run in a terminal with Docker Engine ready:

```bash
docker run --name job-once alpine:3.21 sh -c 'echo "Processing"; exit 0'
docker ps
docker ps -a --filter name=job-once
docker logs job-once
docker inspect --format '{{.State.Status}} | exit={{.State.ExitCode}}' job-once
```

You will observe:

1. Docker creates a container from the Alpine image and runs the shell.
2. The shell prints one line and terminates with code `0`.
3. The container transitions to `Exited (0)` and does not appear in `docker ps`.
4. It still appears in `docker ps -a` because we did **not** pass `--rm`.

This shows that the `exited` state does not automatically indicate a failure. Backups, migrations, batch jobs, config checks, or tests are meant to exit when done. Conversely, an HTTP server expected to run continuously that exits after two seconds is a sign to investigate.

Clean up the example container once finished inspecting:

```bash
docker rm job-once
```

### Where do exit codes come from?

A process can return its own exit code:

```bash
docker run --name failed-once alpine:3.21 sh -c 'echo "Simulated error"; exit 7'
docker inspect --format '{{.State.Status}} | exit={{.State.ExitCode}}' failed-once
docker rm failed-once
```

Expected output: `exited | exit=7`. Code `0` conventionally signals success; non-zero codes signal failure or termination by signal, though **specific meanings are defined by the application**.

## 3. `-d` Does Not Keep a Container Alive for the Application

The `-d` flag stands for **detached mode**: Docker starts the container and returns terminal control to the user. It **does not turn a short-lived command into a long-running service** and does not keep the main process alive artificially.

Compare:

```bash
# Short task: exits on its own after ~2 seconds.
docker run -d --name short-job alpine:3.21 \
  sh -c 'echo start; sleep 2; echo done'

# Inspect after the command above has finished running.
docker ps -a --filter name=short-job
docker logs short-job
docker rm short-job
```

When `sleep` finishes, the shell also exits. Even though you ran it detached, the container transitions to `exited`.

By contrast, an application genuinely meant to serve continuously stays running:

```bash
docker run -d --name demo-web -p 127.0.0.1:8080:80 nginx:stable-alpine
docker ps --filter name=demo-web
curl http://127.0.0.1:8080/
docker stop demo-web
docker rm demo-web
```

The official Nginx image is configured so its server process runs in foreground mode. The container keeps running until the server stops or crashes. With `docker stop`, Docker asks the main process to exit cleanly before forcing termination if the timeout expires.

**Do not use placeholder commands** like `tail -f /dev/null` or `sleep infinity` to mask that the real application has exited. Doing so makes the container appear `running` while the actual service is dead. Such commands belong only in specific, intentional lab scenarios.

## 4. How `CMD` and `ENTRYPOINT` Select the Container Process

A Dockerfile defines startup execution via `CMD` and/or `ENTRYPOINT`:

- `CMD` provides the default command or default arguments; it can be overridden by arguments to `docker run`.
- `ENTRYPOINT` defines the primary entry executable; in exec form, arguments from `CMD` or `docker run` are passed to that executable.
- Using **exec form** (`["program", "arg1"]`) launches the program directly, enabling cleaner signal reception and exit code reporting.
- Using **shell form** (`CMD program arg1`) invokes a shell; depending on how the shell behaves, it can insert an intermediate process layer and alter how signals reach the application.

Recommended example for a Node.js HTTP API:

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
USER node
EXPOSE 3000
CMD ["node", "server.js"]
```

Here `node server.js` is the main process. If Node.js throws an unhandled exception and exits, the container stops; Docker does not assume the app should "stay alive" merely because it opened port 3000.

### Difference between exec form and shell form

```dockerfile
# Exec form: preferred for services.
CMD ["node", "server.js"]
```

```dockerfile
# Shell form: Docker invokes a shell to run the command.
CMD node server.js
```

Shell form can place a shell process between Docker and the application. Some shells optimize the final command by replacing themselves with the invoked program, yet **you should not rely on unguaranteed behavior across images/shells**. Exec form makes the executed command explicit and delivers shutdown signals more reliably to the application process.

If you need a preparation script before starting the app, use `exec` on the final line:

```sh
#!/bin/sh
set -eu

echo "Initializing configuration..."
# Prepare required files/configuration here.
exec "$@"
```

Corresponding Dockerfile (with `entrypoint.sh` alongside the Dockerfile):

```dockerfile
FROM node:22-alpine
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY . .
COPY --chmod=755 entrypoint.sh /entrypoint.sh
USER node
ENTRYPOINT ["/entrypoint.sh"]
CMD ["node", "server.js"]
```

`exec "$@"` **replaces the shell process** with the application, keeping the current process's PID and transferring lifecycle responsibility directly to the application. On environments using a Dockerfile frontend supporting `COPY --chmod`, such as current BuildKit, this pattern preserves executable permissions on the script. The script needs a valid shebang and Unix line endings when running in Linux images.

### Why does a self-daemonizing app cause the container to exit?

Some traditional system programs fork a background daemon and then let the parent process exit. If that parent process is the container's initial main process, Docker sees it exit and stops the container, even though a background process was just forked.

Containerized applications generally must be configured to **run in the foreground**:

| Program | Common way to run inside a container |
| --- | --- |
| Nginx | `nginx -g 'daemon off;'` |
| Redis | `redis-server --daemonize no` or foreground default of official image |
| Node.js | `node server.js`, without self-forking as a daemon |
| Python API | Run server in foreground; use a process manager only when justified |
| One-off task | Run the command to completion and exit with an appropriate code |

In multi-service architectures, Compose typically assigns **one service per container** so lifecycles and restart policies can be managed independently.

## 5. The PID 1 Problem: Signals and Zombie Processes

On Linux, PID 1 carries special responsibilities inside a PID namespace. A process running as PID 1 can behave differently regarding signals than ordinary processes unless the application registers explicit signal handlers. It also needs to reap terminated child processes if it spawns any.

### How does Docker stop a container?

When calling:

```bash
docker stop demo-web
```

Docker typically sends **SIGTERM** to the main process, or whichever signal is configured via `STOPSIGNAL`/`--stop-signal`. It waits for a grace period (typically 10 seconds by default for Linux containers) and then sends **SIGKILL** if the container has not exited. This can be tuned via `docker stop --timeout` or `--stop-timeout` at container creation.

Actual workflow:

```mermaid
sequenceDiagram
    participant O as Operator
    participant D as Docker daemon
    participant P as Main process
    O->>D: docker stop <container>
    D->>P: SIGTERM (or STOPSIGNAL)
    alt App handles shutdown
        P->>P: Stop accepting new work, close connections, flush data
        P-->>D: Exit
        D-->>O: Container stopped
    else Timeout expires
        D->>P: SIGKILL
        D-->>O: Container stopped
    end
```

**SIGTERM** gives the application a chance to shut down cleanly. **SIGKILL** cannot be caught or delayed by handlers; unflushed data or in-flight requests may be interrupted. When deploying databases or stateful services, design shutdown handling and timeouts appropriately.

### Running directly does not automatically mean handling SIGTERM well

With `CMD ["node","server.js"]` or `CMD ["python","app.py"]`, the application is the main process, yet it must still manage its lifecycle properly. Without signal handlers or resource cleanup, shutdown may be abrupt or stall until Docker sends SIGKILL. PID 1 also has special signal semantics on Linux.

If a container spawns multiple child processes, avoid leaving **zombie processes** (terminated children not yet reaped by the parent). You can pass:

```bash
docker run --init --rm alpine:3.21 sh -c 'echo "With init process"; sleep 1'
```

`--init` runs a minimal init at PID 1 to forward signals and reap child processes. This helps workloads that spawn children, yet **does not fix crashing applications** and **does not keep a container alive after its main work completes**. Cases requiring a complex process manager call for careful architecture and explicit lifecycle control.

## 6. Observing State and Exit Codes

Docker provides several tools, each answering a different question:

| Tool | Question answered |
| --- | --- |
| `docker ps` | Which containers are **running**? |
| `docker ps -a` | Which containers exist, including `created` and `exited`? |
| `docker logs NAME` | What did the process write to stdout/stderr? |
| `docker inspect NAME` | What are the status, exit code, timestamps, OOMKilled flag, and restart count? |
| `docker wait NAME` | Block until container stops and return exit code (for appropriate containers) |
| `docker events` | When did create, start, die, restart, and stop events occur? |
| `docker top NAME` | Which processes are running inside a **running** container? |

Example creating an intentionally failing container:

```bash
docker run --name lifecycle-error alpine:3.21 \
  sh -c 'echo "Simulated error" >&2; exit 2'
docker ps -a --filter name=lifecycle-error
docker logs lifecycle-error
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}' \
  lifecycle-error
docker rm lifecycle-error
```

Useful properties in `docker inspect`:

- `.State.Status` shows `running`, `exited`, `restarting`, and other states.
- `.State.ExitCode` is the code Docker recorded when the main process terminated.
- `.State.OOMKilled` checks whether the system recorded the container being OOM-killed.
- `.State.StartedAt` and `.State.FinishedAt` show timestamps; `.RestartCount` shows how many times it restarted.

### Understanding exit codes within their limits

| Value | Common interpretation |
| --- | --- |
| `0` | Process exited cleanly; normal for batch jobs |
| `1` or other app-chosen codes | Application reported an error or unsuccessful condition |
| `137` | Typically killed by `SIGKILL` (128 + 9); **could** be OOM or stop timeout expiration—investigate further |
| `143` | Typically related to `SIGTERM` (128 + 15); could be an intentional stop |
| `125`, `126`, `127` from `docker run` | Can be Docker CLI error codes when unable to run the container/command; distinguish from app exit codes and read exact messages |

**Never conclude "137 = definitely out of RAM."** Inspect `OOMKilled`, resource metrics, daemon/host logs, and any stop/kill commands issued earlier. Likewise, `exited (0)` does not prove a web service behaved as intended: the program might just have printed a message and exited.

If you run `docker run --rm`, Docker deletes the container right after it stops. When you need `docker logs` or `docker inspect` afterward, **omit `--rm` during diagnostics**.

## 7. Example of a Long-Running Service with Proper Shutdown

A service must keep its main process in the foreground, handle `SIGTERM`, and return an intentional exit code. The minimal Python API example below requires no external libraries.

File `app.py`:

```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import signal
import sys

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

def shutdown(signum, frame):
    print(f"Received signal {signum}; exiting", flush=True)
    sys.exit(0)

signal.signal(signal.SIGTERM, shutdown)
print("Listening on 0.0.0.0:8000", flush=True)
server = HTTPServer(("0.0.0.0", 8000), Handler)
server.serve_forever()
```

File `Dockerfile` alongside `app.py`:

```dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY app.py .
EXPOSE 8000
STOPSIGNAL SIGTERM
CMD ["python", "-u", "app.py"]
```

Build and run:

```bash
docker build -t lifecycle-api:1.0.0 .
docker run -d --name lifecycle-api -p 127.0.0.1:8080:8000 \
  lifecycle-api:1.0.0
curl http://127.0.0.1:8080/
docker stop --timeout 10 lifecycle-api
docker logs lifecycle-api
docker inspect --format '{{.State.Status}} | {{.State.ExitCode}}' lifecycle-api
docker rm lifecycle-api
```

Expected outcome: the API returns `ok` while running; after `docker stop`, logs show the received signal, the container moves to `exited`, and the exit code is expected to be `0` because the handler explicitly invokes `sys.exit(0)`. This is a learning example; production servers must handle in-flight requests, open connections, timeouts, and concurrency appropriate to the framework/server used.

If you edit the application to immediately `return`/`exit` after startup, the container will also stop; no `-d` flag alters that principle.

## 8. Do Restart Policies and Health Checks Keep Containers Alive Forever?

A container can be **automatically started again** via a restart policy, which is different from the main process never having exited.

| Policy | When does Docker consider restarting? | Notes |
| --- | --- | --- |
| `no` (default) | Does not auto-restart | Container stops and stays `exited` |
| `on-failure[:max-retries]` | When the process stops with a non-`0` exit code | For application crashes; does not treat clean completion as a failure |
| `always` | Auto-restarts after container stops, per Docker rules | If stopped manually by user, does not restart immediately; may restart when daemon restarts |
| `unless-stopped` | Similar to `always`, while respecting manual stops across daemon restarts | Often suitable for services meant to stay running |

Example:

```bash
docker run -d --name restart-demo --restart on-failure:3 \
  alpine:3.21 sh -c 'echo "failed"; exit 1'
docker ps -a --filter name=restart-demo
docker inspect --format 'restarts={{.RestartCount}} status={{.State.Status}}' \
  restart-demo
```

Docker enforces restart policies according to management rules and container stability checks (including whether the container started successfully and remained up long enough per Docker criteria). The example above may exit too quickly to be restarted as expected; **do not use it as a test proving exactly three restarts will occur**. After observing:

```bash
docker rm -f restart-demo
```

For real services with stable startup times, `on-failure`, `always`, or `unless-stopped` help recover after process exit, yet **do not fix the root cause of crashes**. An app crashing immediately at startup can enter a restart loop, wasting resources and flooding logs.

Docker **health checks** are also distinct from restart policies:

- `HEALTHCHECK` (in Dockerfile) or `healthcheck` (in Compose) tests application readiness/health and marks it `healthy`/`unhealthy`.
- An `unhealthy` container can **still be `running`** because the main process is alive.
- Standalone Docker Engine **does not automatically restart a container merely for being `unhealthy`**. Higher-level orchestrators can react to health status according to their own policies.

Compose example to run the built API in the foreground with a restart policy:

```yaml
services:
  api:
    build: .
    image: lifecycle-api:1.0.0
    ports:
      - "127.0.0.1:8080:8000"
    restart: unless-stopped
    stop_grace_period: 15s
```

`stop_grace_period` gives the app an opportunity for orderly shutdown before forced termination. Compose creates/manages containers through Docker Engine and **does not alter the main-process lifecycle principle**.

## 9. Distinguishing Background Tasks, Child Processes, and `docker exec`

Three commonly confused situations:

### 9.1. Shell exits despite starting a background command

```bash
docker run --name background-job alpine:3.21 \
  sh -c 'sleep 60 & echo "shell finished"'
docker inspect --format '{{.State.Status}} | {{.State.ExitCode}}' \
  background-job
docker rm background-job
```

The shell is the main process. After launching `sleep` in the background and printing the last line, the shell exits, so the container stops; the background `sleep` process does not keep the container alive. **Do not daemonize apps by appending `&` and letting the wrapper exit.**

Instead, if a process needs to keep working continuously, run it in the foreground or use `exec`:

```bash
docker run --rm alpine:3.21 sh -c 'exec sleep 3'
```

Here the shell is replaced by `sleep`, so the container stays alive until `sleep` finishes.

### 9.2. `docker exec` does not replace the main process

`docker exec` only runs **an additional process** inside an **already running** container. Example:

```bash
docker run -d --name exec-demo alpine:3.21 sleep 120
docker exec exec-demo sh -c 'echo "extra command"'
docker ps --filter name=exec-demo
docker stop exec-demo
docker rm exec-demo
```

`docker exec` completing does not stop the container because the main process `sleep 120` is still active. Conversely, if the main process stops, you cannot use `docker exec` to "keep" a container running.

### 9.3. Completed job vs. dead service are two different outcomes

| Workload type | What should the main process do? | Meaning when it exits |
| --- | --- | --- |
| Migration, backup, tests, batch | Finish work and return an outcome code | `exited (0)` can be the expected result |
| HTTP API, consumer, database | Stay in the foreground until told to stop or encountering a fatal error | Unexpected exit requires checking logs, exit code, and resources |
| One-shot init/setup in a multi-service flow | Perform preparation steps and exit | Orchestration must depend on **completion outcome**, not assume the init container stays running |
| Process supervisor | Monitor child processes, handle signals, and reap children | Supervisor must decide to exit the container when the primary workload stops |

If multiple processes genuinely must coexist in one container, the wrapper or supervisor must forward signals, reap children, and emit consistent exit codes. Still, in many cases a **one-service-per-container** architecture makes independent monitoring and restarting much easier.

## 10. Workflow to Find Why a Container Stopped After a Few Seconds

Follow this workflow when `docker run -d` returns a container ID yet `docker ps` is empty:

```mermaid
flowchart TD
    A["Container missing from docker ps"] --> B["docker ps -a"]
    B --> C{"Container still exists?"}
    C -->|"No"| D["Check --rm, Compose down, delete operations"]
    C -->|"Yes"| E["docker inspect: State/ExitCode/OOMKilled"]
    E --> F["docker logs"]
    F --> G{"Meant to run once?"}
    G -->|"Yes"| H["Exit 0 may be normal"]
    G -->|"No"| I["Check CMD / ENTRYPOINT, PID 1, config, ports, deps"]
    I --> J{"Signal/OOM/timeout error?"}
    J -->|"Yes"| K["Check resources, shutdown, host, and daemon"]
    J -->|"No"| L["Fix app root cause and rebuild/re-run"]
```

Recommended sequence:

1. Run `docker ps -a` to see if the container is in the `exited` state.
2. Run `docker logs <name>` to see errors printed by the app before exiting.
3. Run `docker inspect <name>` to read `State.Status`, `ExitCode`, `OOMKilled`, timestamps, and `Entrypoint`/`Cmd` configuration.
4. Check the Dockerfile, environment variables, secrets, file paths, volumes, ports, DNS, and dependent services. An app that dies when it cannot reach a database brings the container down with it.
5. If there was a stop signal or code `137`, inspect `stop`/`kill` calls, resource limits, OOM, and host logs.
6. After fixing the root cause, run the target image/config again, watch logs, and verify the application actually serves requests or processes jobs as expected.

Quick command to extract key info for an existing container:

```bash
docker inspect --format \
  'status={{.State.Status}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}' \
  <container-name>
```

`<container-name>` is an illustrative placeholder: substitute a real name or ID without passing literal angle brackets to the shell.

**Distinguish quick workarounds from root-cause fixes:** setting `restart: always` can make a container reappear, yet if the main process keeps exiting due to misconfiguration, the system is still unhealthy. Fix the reason the application exits and treat restart policies as an extra recovery layer.

## 11. Self-Check

Try predicting the outcome **before** running these commands in a test environment:

| Command or configuration | Expected container behavior? | Why? |
| --- | --- | --- |
| `docker run --rm alpine:3.21 echo ok` | Runs, then auto-removes | `echo` is short-lived; `--rm` cleans up the container |
| `docker run -d alpine:3.21 sh -c 'exit 0'` | Transitions to `exited (0)` | `-d` only detaches the terminal |
| `docker run alpine:3.21 sleep 10` | `running` for ~10s, then `exited` | `sleep` is the main process |
| `CMD ["node","server.js"]` when app crashes immediately | `exited`, exit code per error | When Node.js exits, the container stops |
| API container alive yet healthcheck fails | Can be `running (unhealthy)` | Health status does not replace the PID 1 lifecycle |
| `docker exec` an `echo` command in a running container | Main container keeps running | `docker exec` adds a process without replacing the main process |

**Review questions:**

1. Why can a container be `Exited (0)` even when nothing went wrong?
2. How do `-d` and `--restart unless-stopped` solve two different problems?
3. Why does an app that forks a daemon and exits its parent clash with how containers determine lifecycle?
4. When do you need `exec "$@"` in an entrypoint script?
5. Why is exit code `137` insufficient to conclude OOM?
6. What does `--init` help with, and does it fix crashing apps?
7. When seeing `unhealthy` yet `running`, what should you check first?

**Suggested answers:** (1) Main process completed its work cleanly; (2) `-d` only detaches from the terminal, while restart policies govern whether Docker restarts an exited container; (3) the parent/PID 1 exiting causes the container to stop; (4) so the shell is replaced by the application for cleaner signal delivery and exit codes; (5) `SIGKILL` has multiple causes; (6) forwards signals and reaps child processes, does not prevent apps from crashing; (7) check health check definition, endpoints, dependencies, logs, and resources even though PID 1 is still alive.

## Takeaway

**A container is a way to package and manage the lifecycle of a process.** The image provides the program and environment; Docker Engine launches the main process per `ENTRYPOINT`/`CMD` and records the container as stopped when that process finishes. `-d` only changes terminal interaction; `restart` can only **start again** after a container has stopped; `HEALTHCHECK` reports service health rather than keeping processes alive on its own.

When building services with Dockerfiles, BuildKit, or Compose, choose an appropriate foreground process, use exec form where suitable, handle shutdown signals, monitor logs and exit codes, and manage data with volumes or proper storage systems. This is the foundation for running containers predictably, debugging easily, and deploying safely across environments.
