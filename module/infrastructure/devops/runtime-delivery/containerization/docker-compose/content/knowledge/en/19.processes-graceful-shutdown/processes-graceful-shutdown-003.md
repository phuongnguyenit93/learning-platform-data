# Using `init` When Child Processes Need Proper Handling

## Lesson Objectives

After this lesson, you will be able to:

- Explain **PID 1** in a Linux container, how it receives signals when Docker stops the container, and its duty to **reap zombie processes**.
- Distinguish a **running child process**, an **orphan process**, and a **zombie**, knowing when the application itself must call `wait()`/`waitpid()` and when a minimal init is needed.
- Declare `init: true` for the appropriate services in Docker Compose, understand its equivalence to `docker run --init`, and inspect the actual process tree.
- Explain how `init`, exec-form `ENTRYPOINT`/`CMD`, shell wrappers, `stop_signal`, and `stop_grace_period` relate to one another.
- Understand the limitations: `init` **does not** gracefully stop an entire process tree according to business logic, complete jobs on its own, replace healthchecks/restart policies, or act as a full multi-service supervisor.
- Practice comparing containers **with** and **without** `init` using a Python script that spawns child/orphan processes, observing PIDs, zombie states, and stop behavior.
- Apply graceful shutdown practices to workers, web servers, databases, or forking processes suitable for development/CI environments without losing data.

This lesson belongs to the **Processes and Graceful Shutdown** chapter of the **DEVOPS_DOCKER_COMPOSE** module. The module covers declaring and operating multi-container applications with services, networks, volumes, environment variables, and healthchecks; building reproducible development/integration-testing stacks; and managing dependencies, secrets, persistent data, and runtime issues. **A running container** does not automatically **stop properly**: if signals never reach the application or child processes go unmanaged, `docker compose stop`/`up --force-recreate` can abruptly interrupt tasks, truncate logs, leave transactions unfinished, or accumulate zombies.

## 1. Why Does PID 1 Matter in a Container?

On Linux, each container typically has its own **PID namespace**. Within that namespace, the first process gets **PID 1**. Docker manages the container lifecycle primarily through this main process.

In a container without an injected init, the layout may look like:

```text
Container PID namespace
└── PID 1: application (python, node, nginx, ...)
    ├── PID 7: child worker
    └── PID 8: child shell/script
        └── PID 9: background task
```

If the main application handles signals and child processes properly, this layout **can be completely appropriate**. Many services run cleanly without enabling `init`.

Difficulties arise when:

- The PID 1 program **lacks a proper handler** for stop signals or handles signals differently than the author assumed.
- The application spawns many child processes but **never calls wait** to collect their exit statuses.
- A shell wrapper starts the app and keeps PID 1, yet **does not forward `SIGTERM`** to the app.
- A child process spawns a grandchild and exits, turning the grandchild into an **orphan** that must be adopted by an appropriate ancestor process.
- Workers must be drained, transactions completed, data flushed, and exit achieved within the grace period, yet the program has no shutdown design.

**Recommendation:** inspect the process tree and actual signal handling first, then enable `init: true` if you need a minimal PID 1 to handle init's special responsibilities. Do not assume that "enabling `init` makes every container shutdown problem disappear."

## 2. Distinguishing Child Processes, Orphans, and Zombies

These three concepts are related but distinct:

| State | Explanation | Primary Responsibility |
| --- | --- | --- |
| **Running child** | A process created by a parent process that is still executing. | Parent monitors it, signals/stops it if needed, and calls wait after it exits. |
| **Orphan** | A process that is still alive after its parent has exited. | The kernel reparents it to PID 1 or an eligible **subreaper** in the PID namespace. |
| **Zombie** | A process that **has terminated** but whose exit status has not yet been reaped by its parent via `wait()`/`waitpid()`. | The zombie's current parent must reap it; init can reap adopted processes. |

Zombies typically appear with state `Z` or `<defunct>` in `ps` tools. A zombie is **not** still executing and consuming CPU like a normal worker; it is a process table entry waiting for its exit status to be collected. Many zombies can exhaust process-table/PID resources.

### 2.1. Normal Lifecycle When the Parent Manages Children Properly

```text
Parent application (P)
   |
   +--- fork/exec ---> Child (C) executes work
                          |
                          +--- exit(code)
   |
   +--- wait(C) ------> Parent receives exit status
                       Kernel removes zombie entry
```

If `P` is the direct parent of `C` and is still alive, **P is responsible for waiting on C**. An init higher up in the process tree **cannot automatically call wait on behalf of a child still owned by P**.

### 2.2. When a Child Spawns a Grandchild and Exits

```text
With init:
PID 1: tiny init
└── PID 2: app
    └── PID 10: child
        └── PID 11: grandchild
          (child PID 10 exits)
          grandchild is adopted by PID 1 init
          grandchild exits -> init waits/reaps

Without init:
PID 1: app
└── PID 10: child
    └── PID 11: grandchild
      (child PID 10 exits)
      grandchild is adopted by PID 1 app
      grandchild exits -> app must wait/reap, otherwise it can become a zombie
```

In this scenario, **the app still must wait on PID 10**, because it is a direct child. Init helps reap **adopted** processes after another parent exits; it does not remove the app's duty to manage its direct children.

### 2.3. Do Not Confuse Zombies with Hung Processes

A process in state `D`/`S`/`R` may still be waiting on I/O, sleeping, or running; a zombie `Z` has **already exited**. When diagnosing, distinguish:

- Many zombies: inspect wait/reap logic.
- Children still running after the app meant to stop: inspect signal forwarding, shutdown logic, and process groups.
- A slow request with no new children: inspect timeouts, thread pools, or network/database latency rather than assuming init is missing.

## 3. What Does `init: true` in Docker Compose Do?

Syntax:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["python", "-u", "/app/worker.py"]
```

This is a **structural example**; without `/app/worker.py` in the image or mounted, the service will not run. The `init: true` attribute is the key element.

According to the Compose Specification and Docker Docs, `init: true` runs a **small init process as PID 1** in the container, primarily responsible for:

1. **Forwarding signals** to the direct application process launched by init.
2. **Reaping** adopted child/orphaned processes to avoid zombie accumulation when the application cannot manage them.
3. Monitoring the main application process, returning an appropriate exit status, and exiting when the main application exits.

In standard Docker Engine setups, `--init` uses `docker-init` based on **Tini**; the daemon may also be configured to use another init binary. Therefore, rely only on **its documented role and behavior**, without hard-coding the `tini` executable name or binary path inside images.

### 3.1. Process Tree With and Without `init`

```text
init: false (default in many environments)
┌───────────────────────────┐
│ PID 1 = app               │
│  └── app's children       │
└───────────────────────────┘

init: true
┌───────────────────────────┐
│ PID 1 = docker-init/Tini  │
│  └── PID 2 = app          │
│      └── children         │
└───────────────────────────┘
```

**Note:** The application's PID may not literally be `2` if the runtime or entrypoint creates additional processes, so the diagram is illustrative. What to verify is that **PID 1 is init** and the application is a child of init, not a specific PID number.

### 3.2. Using `init: true` Instead of Modifying the Image

To use the default init provided by Docker Engine, you **do not** need to add `RUN apk add tini` to the Dockerfile, modify `ENTRYPOINT`, or add a Compose service named `init`:

```yaml
name: example-stack

services:
  api:
    image: example/api:1.2.3
    init: true
    stop_grace_period: 20s
```

If the application is well-packaged and the runtime supports `init: true`, this is a **low-intrusion** option. The image `example/api:1.2.3` is only a placeholder.

Conversely, if the image **already** uses an init/supervisor as its entrypoint, enabling `init: true` as well may create **two wrapper layers**. That is not always wrong, but you should identify the real reason, the signal-forwarding chain, and the process tree to avoid redundant init layers.

### 3.3. What Can `init` Not Do?

| Misconception | Reality |
| --- | --- |
| "Init will send SIGTERM to every child/grandchild in the right order." | Docker's init typically **forwards signals only to its direct child application**; if the app or shell does not manage its children, grandchildren may not stop gently. |
| "Init will wait for all HTTP requests/queue jobs to finish." | The application must stop accepting new work, wait for in-flight jobs, commit/rollback, flush, and exit. |
| "Init will fix deadlocks, lost DB connections, or unhealthy apps." | Requires application logic, healthchecks, and separate monitoring. |
| "Init automatically restarts the container after a crash." | Restart policies such as `restart: on-failure` or `unless-stopped` are a separate mechanism. |
| "Init replaces connection pools, thread management, and `waitpid`." | The app must still manage **direct children**, threads, pools, and service shutdown. |
| "Enabling init gives the container extra privileges." | `init: true` by itself is not `privileged: true`; it does not grant root privileges or mount the Docker socket. |

Some init tools such as Tini have options to signal a **process group**, but setting `init: true` in Compose **does not imply** those options are enabled. Do not rely on tree-wide signaling without verifying the runtime version and actual process model.

Sources: [Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/), [Docker container run --init](https://docs.docker.com/reference/cli/docker/container/run/), and [Tini project](https://github.com/krallin/tini).

## 4. Signal Flow When Stopping a Container

For a service with `init: true` and an app handling `SIGTERM`:

```text
Operator:
docker compose stop worker
          |
          v
Docker Engine sends stop signal to PID 1
          |
          v
PID 1 (init) forwards signal to the direct app
          |
          v
Application receives signal:
- stops accepting new requests or jobs
- tells child workers to stop
- waits for child processes to exit / wait()
- completes or rolls back in-flight work
- flushes necessary logs / data
- closes connections, releases resources
          |
          v
Application exits -> init reaps -> container stopped
```

If the application fails to exit within the allowed window, Docker **forcibly terminates** the process/container with `SIGKILL` after the grace period.

### 4.1. `stop_signal` and `stop_grace_period`

Example:

```yaml
services:
  worker:
    image: example/worker:1.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 30s
```

- `stop_signal` specifies the stop signal, usually `SIGTERM` unless overridden; an image may declare its own `STOPSIGNAL`.
- `stop_grace_period` specifies how long Compose/Docker waits for the app to stop before forcing termination. The Compose Specification notes a typical default of **10 seconds**.
- `SIGKILL` **cannot be caught by the application for cleanup**, so timing out risks losing in-flight work or skipping flushes.
- Increasing the grace period will not help if the app **does not handle `SIGTERM`** or is deadlocked.
- Grace duration must match the workload: web servers with long requests, workers with running jobs, and databases needing checkpoint/flush time have different requirements.

**Never set `stop_signal: SIGKILL` just to "stop quickly"** on critical data-writing services unless executing an emergency recovery step whose consequences are understood.

### 4.2. Distinguishing `stop`, `down`, `restart`, and `kill`

| Command | Purpose | Significance for `init`/Graceful Shutdown |
| --- | --- | --- |
| `docker compose stop worker` | Requests stopping the container while preserving it for restart. | Sends stop signal, waits for grace period, may force kill on timeout. |
| `docker compose down` | Stops then removes project containers/networks. | Still relies on safe app shutdown; preserves named volumes by default. |
| `docker compose restart worker` | Stops then starts the existing container. | Application still undergoes the stop phase; does not apply all Compose YAML edits. |
| `docker compose up -d --force-recreate worker` | Recreates the container from configuration. | Must stop the old container cleanly before creating the new one. |
| `docker compose kill worker` | Sends `SIGKILL` by default (signal is configurable). | **Does not** let the process run cleanup on `SIGKILL`; avoid using it to test graceful shutdown. |

When testing graceful shutdown, use **`stop`** or **`down`**, not default `kill` followed by concluding the application ignores `SIGTERM`.

### 4.3. With `init`, You Still Must Write a `SIGTERM` Handler

The application should handle:

- Rejecting new jobs once shutdown begins.
- Waiting for running child workers or async tasks within a **bounded deadline**.
- Committing or rolling back business transactions and saving checkpoints if needed.
- Closing server sockets, message consumers, DB pools, and file handles.
- Logging status **without exposing secrets**.
- Returning an appropriate exit code so systems can distinguish clean exit from failure.

Init does not know whether a message was acknowledged, a transaction was committed, or a file on a named volume finished flushing. That remains the responsibility of the application, broker, and database.

## 5. `ENTRYPOINT`, `CMD`, and Shell Wrappers: Avoid Blocking Signals

### 5.1. Prefer Exec Form in Dockerfiles

Clear declaration of the main process:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py /app/app.py
ENTRYPOINT ["python", "-u", "/app/app.py"]
```

With **exec form**, Docker runs the Python program directly without automatically placing a shell as PID 1 in front of it. If `init: true` is enabled, init sits in front of Python; if disabled, Python can serve as PID 1.

Contrast with shell form:

```dockerfile
# Easily inserts a shell layer in front of the app:
ENTRYPOINT python -u /app/app.py
```

Shell form typically runs via `/bin/sh -c`. That shell may **fail to forward signals** or handle child processes differently than the author expects.

### 5.2. If a Shell Is Needed, Use `exec` When Appropriate

Example shell entrypoint:

```sh
#!/bin/sh
set -eu

# Prepare non-sensitive data/variables.
echo "starting worker"

# Replace the shell itself with the app; do not keep shell as an unnecessary parent.
exec python -u /app/app.py
```

`exec` makes the shell **disappear and be replaced by the application under the same PID**, removing an intermediate layer that does not manage signals.

If the script genuinely needs to remain a parent managing **multiple workers**, you cannot simply `exec` one child and expect the shell to manage the others. In that case you need a script or supervisor handling `trap`, `wait`, and orderly shutdown of all children.

### 5.3. Compose `command` Differs from Dockerfile Shell Form

Compose syntax favors list form:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["python", "-u", "/app/app.py"]
```

If you need pipes, shell variables, or conditional commands, invoke the shell **explicitly** and consider `exec`:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["/bin/sh", "-c", "exec python -u /app/app.py"]
```

A string Compose `command` **does not automatically inherit the shell semantics of Dockerfile `CMD`** as some assume. If the command string needs shell syntax (such as `&&`, pipes, or `$VARIABLE`), specify `/bin/sh -c` explicitly and decide whether the shell should `exec` the app or act as a real supervisor.

### 5.4. Bad Example: Shell Holds a Child Without Forwarding

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["/bin/sh", "-c", "python -u /app/app.py & wait"]
```

This is **not** a shutdown pattern to use. Init forwards the signal only to **its direct child, the shell**; if the shell does not trap/forward to Python or stop the child properly, Python may miss cleanup. Enabling `init: true` **does not automatically fix** this process tree issue.

To run a single program, use `exec python ...`. To run multiple processes with complex lifecycles, use an **appropriate supervisor** or split them into **separate Compose services**.

## 6. When Should You Enable `init`, and When Is It Unnecessary?

| Scenario | Consider `init: true`? | Reason |
| --- | --- | --- |
| App spawns children/grandchildren or uses libraries that fork subprocesses | **Yes** | Minimal PID 1 reaps adopted orphans and forwards signals to the main process. |
| Node.js `child_process`/Python multiprocessing or worker pools with complex child lifecycles | **Yes**, alongside app handling | Reduces orphan zombie risk, though the app must still join/wait on direct children. |
| Hard-to-remove shell entrypoint that already forwards signals properly | **Maybe** | Init helps at the PID 1 layer; still inspect the shell script. |
| Single simple process with a proper `SIGTERM` handler and no children | **Not required** | No need for another wrapper when no signal/reap issues exist. |
| Image already uses properly configured Tini/dumb-init/supervisor | **Review first** | May duplicate roles and make process trees and exit statuses harder to trace. |
| Need to manage multiple daemons in one container | **Tiny init is not enough** | Need a supervisor with restart/ordering policies, or split into multiple services. |
| Want auto-restart when app crashes | **Not solved by init** | Use a restart policy/orchestrator and application error handling. |
| Want DB/cache always available | **Not solved by init** | Use healthchecks, retry/reconnect logic, and proper dependency design. |

**Typical Compose design:** each service runs one primary application, which may spawn its own children/workers. "One single process per container" is not mandatory; what matters is **one clear operational responsibility and a managed lifecycle**.

Docker Docs also recommends splitting independent functions into separate containers/services while allowing a main process to fork workers when that fits the application's natural architecture.

## 7. Practice Lab: Comparing PID 1 and Zombie Reaping

This lab runs the same Python script across two Compose services. The script creates several **very short-lived grandchild processes**, intentionally turning them into orphans, then stays alive for observation. It **already waits on its direct children**, so the remaining difference is who reaps the **orphaned grandchildren**.

> **Lab scope:** the example uses Linux `os.fork()` and `/proc`, so it requires Docker Engine/Desktop running Linux containers. It does not apply verbatim to Windows containers. Children are spawned only inside the test container in a bounded count, creating no background tasks on the host.

### 7.1. Why Doesn't the Lab Use a Forever-Running Worker?

To observe a zombie, a process must **have terminated without being waited on**. If a worker is still running, it is not a zombie; seeing active children proves neither the absence nor necessity of init.

The lab spawns **6 grandchildren**, each sleeping briefly before exiting. The intermediate child exits early, and the parent app calls `waitpid` on the intermediate child. The grandchildren are adopted by PID 1 (or a subreaper). In the container **without init**, PID 1 Python intentionally **does not wait on adopted grandchildren**, allowing zombies to appear. In the container with `init: true`, PID 1 init reaps them.

**Purely educational.** Never deploy code that intentionally leaks orphans/zombies into production images.

### 7.2. Setup Structure

```text
compose-init-lab/
├── compose.yaml
└── demo.py
```

Prerequisites:

- Working Docker Compose plugin and Linux Docker Engine/Desktop.
- Ability to pull `python:3.13-alpine`.
- Lab running on a Docker context permitted for testing.
- No database, secrets, or persistent named volumes needed; mounts the Python file read-only from the host.

### 7.3. `compose.yaml`

```yaml
name: compose-init-lab

services:
  no_init:
    image: python:3.13-alpine
    init: false
    command: ["python", "-u", "/app/demo.py"]
    stop_signal: SIGTERM
    stop_grace_period: 8s
    volumes:
      - type: bind
        source: ./demo.py
        target: /app/demo.py
        read_only: true
        bind:
          create_host_path: false

  with_init:
    image: python:3.13-alpine
    init: true
    command: ["python", "-u", "/app/demo.py"]
    stop_signal: SIGTERM
    stop_grace_period: 8s
    volumes:
      - type: bind
        source: ./demo.py
        target: /app/demo.py
        read_only: true
        bind:
          create_host_path: false
```

Both services share the same image, script, and stop policy; they differ **only in `init` behavior**. `read_only: true` ensures containers cannot modify the Python file; `create_host_path: false` catches missing source files before `up`.

No `ports` are needed since there is no HTTP server or network dependency. Both run in the same Compose project without **communicating with each other**.

### 7.4. `demo.py`

```python
import os
import signal
import time

stopping = False


def on_stop(signum, frame):
    global stopping
    stopping = True
    print(f"STOP_SIGNAL received={signum}, app_pid={os.getpid()}", flush=True)


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)


def spawn_orphaned_grandchild():
    # 1. App creates a direct child.
    child_pid = os.fork()

    if child_pid == 0:
        # 2. Child creates a grandchild, then exits itself.
        grandchild_pid = os.fork()

        if grandchild_pid == 0:
            # 3. Grandchild lives briefly, then exits.
            time.sleep(0.15)
            os._exit(0)

        os._exit(0)

    # 4. Parent app reaps the direct child properly.
    os.waitpid(child_pid, 0)
    # 5. Orphaned grandchild is adopted by PID 1/subreaper.
    #    App intentionally omits wait(-1) for this grandchild.


print(f"APP_STARTED pid={os.getpid()} ppid={os.getppid()}", flush=True)

for index in range(6):
    if stopping:
        break
    spawn_orphaned_grandchild()
    print(f"SPAWNED orphaned grandchild batch={index + 1}", flush=True)
    time.sleep(0.5)

print("SPAWN_PHASE_DONE; waiting for stop signal", flush=True)

while not stopping:
    time.sleep(0.2)

print("APP_SHUTDOWN_COMPLETE", flush=True)
```

**Key points in the code:**

1. `os.fork()` is a Linux/POSIX mechanism and does not apply to Windows containers.
2. The parent app calls `os.waitpid(child_pid, 0)` to reap the **direct child**, avoiding the misconception that init should do all of a parent's work.
3. The grandchild is spawned inside the child, which exits quickly; the grandchild lives briefly before exiting and can be adopted by PID 1.
4. In **`no_init`**, Python is PID 1; the script has no logic to reap adopted grandchildren, so zombies can remain.
5. In **`with_init`**, tiny init is PID 1 and reaps exited orphans; Python is a child process of init.
6. `signal.signal(SIGTERM, ...)` lets the app handle stop signals itself, so **both** services are expected to shut down cleanly on `SIGTERM`. The lab shows `init` is not the sole prerequisite for catching `SIGTERM`.
7. The orphan-spawning loop stops after a small count and waits; this is not a high-load program or a PID exhaustion stress test.

### 7.5. Step 1 — Validate Configuration

From inside `compose-init-lab`:

```bash
docker compose version
docker context show
docker compose config --quiet
docker compose config --services
docker compose config
```

Expected:

- The model includes `no_init` and `with_init`.
- `no_init` has `init: false`; `with_init` has `init: true`.
- Both have `stop_grace_period: 8s` and bind-mount `demo.py`.

**Note:** `docker compose config` validates static config; it does not check that the Python script runs cleanly or zombies are reaped. If `demo.py` does not exist yet, `config --quiet` may still pass, while container creation will fail on mount.

### 7.6. Step 2 — Start Both Services

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=30 no_init
docker compose logs --tail=30 with_init
```

Both services should be running. Logs should show:

```text
APP_STARTED pid=...
SPAWNED orphaned grandchild batch=1
...
SPAWNED orphaned grandchild batch=6
SPAWN_PHASE_DONE; waiting for stop signal
```

Both create the same number of grandchildren. Wait until `SPAWN_PHASE_DONE` appears before inspecting the process tree; no need to guess a fixed sleep time.

### 7.7. Step 3 — Inspect PID 1

From the host terminal:

```bash
docker compose exec no_init cat /proc/1/comm
docker compose exec with_init cat /proc/1/comm
```

Normally:

- `no_init`: the Python process name.
- `with_init`: the small init name used by Docker Engine, often containing `docker-init` or `tini` depending on the backend.

You can also inspect with process tools:

```bash
docker compose exec no_init ps -o pid,ppid,stat,args
docker compose exec with_init ps -o pid,ppid,stat,args
```

BusyBox `ps` on Alpine may support different flags than `procps`. If `ps -o ...` on a given image lacks `stat`/`args` columns, use `docker top <container-id>` on the host or an appropriate debug image; do not assume a process is missing just because `ps` rejects a flag.

**Criterion:** one service has Python as PID 1, while the other has init as PID 1 with Python as its child. This provides **process-architecture proof**, not just a YAML line.

### 7.8. Step 4 — Look for Zombies After Grandchildren Exit

The previous command may show several `Z` or `<defunct>` rows in `no_init`, and few or none in `with_init`.

To observe **independently of BusyBox `ps` output formatting**, use Python to read `/proc` and **print only PIDs/states** without touching application data:

```bash
docker compose exec no_init python -c 'from pathlib import Path; xs=[]; [(xs.append((p.parent.name, p.read_text().split(") ",1)[1].split()[0]))) for p in Path("/proc").glob("[0-9]*/stat") if p.is_file()]; print("zombie-pids:", [pid for pid,state in xs if state=="Z"])'

docker compose exec with_init python -c 'from pathlib import Path; xs=[]; [(xs.append((p.parent.name, p.read_text().split(") ",1)[1].split()[0]))) for p in Path("/proc").glob("[0-9]*/stat") if p.is_file()]; print("zombie-pids:", [pid for pid,state in xs if state=="Z"])'
```

This is a one-line Python illustration for **Linux `/proc/<pid>/stat`**, not a production monitoring tool; a process can disappear while `/proc` is being read, triggering a race-condition error. If that happens, rerun `ps` or use a short script rather than concluding init is broken.

**Expectation for verification, not a rigid fixed number:**

- `no_init`: several zombie PIDs adopted by app PID 1 appear.
- `with_init`: init reaps exited orphans, so few or no lab-created zombies remain.

If you see no difference, verify that all 6 batches ran, inspect the actual process tree and runtime backend, and check whether children were truly orphaned in that environment. Do not assert from a single `ps` snapshot that every real app will or will not leak zombies.

### 7.9. Step 5 — Test Graceful Shutdown

Before stopping, confirm `SPAWN_PHASE_DONE` is in the logs. Run:

```bash
docker compose stop with_init
docker compose logs --tail=20 with_init

docker compose stop no_init
docker compose logs --tail=20 no_init

docker compose ps -a
```

Both logs should contain:

```text
STOP_SIGNAL received=15, app_pid=...
APP_SHUTDOWN_COMPLETE
```

Both stop cleanly because Python **registered a `SIGTERM` handler**. With `with_init`, init forwards the signal; with `no_init`, PID 1 app receives and handles it directly. This illustrates the exact boundary: init helps with PID 1 duties and orphan reaping, while **graceful shutdown logic belongs to the application**.

If logs are missing, inspect the process tree and check whether Docker had to send `SIGKILL` after the grace period. Never assume `init: true` completes child cleanup by itself.

### 7.10. Clean Up the Lab

```bash
docker compose down
```

The lab creates no named volumes or secrets, so `down` cleans up containers and networks without touching persistent data. Avoid `down -v` out of habit when working with stacks that run real PostgreSQL/Redis instances.

## 8. Advanced Limitations: Init Is Not a Process Supervisor

A tiny init typically provides **signal forwarding + child reaping**; a full process supervisor may add:

- Starting and monitoring multiple distinct background services.
- Restarting individual workers and managing start/stop order.
- Building dependency graphs or policies when a child dies.
- Collecting exit statuses across all children and returning a status per app rules.
- Integrated logging or health management for multiple daemons.

In Compose, however, the simpler and clearer approach is usually to **split independent functions into separate services**:

```yaml
services:
  api:
    image: example/api:1.0
    init: true

  worker:
    image: example/worker:1.0
    init: true

  db:
    image: postgres:16-alpine
```

These three images are conceptual placeholders and incomplete to run as-is. Each service gets its own lifecycle, allowing Compose to manage restarts, logs, health, and volumes per component. Internal worker processes spawned by an app can still stay within one service as long as the app **knows how to stop/join/wait on its workers**.

### 8.1. When You Need Supervisor, s6, `dumb-init`, or Tini Inside an Image

If you must run multiple processes in one container, consider:

1. A supervisor capable of managing **each process** as required.
2. An entrypoint script properly implementing `trap`, `kill`, and `wait` for its children.
3. A lightweight init as PID 1 to reap orphans and forward signals.

Do not treat **this trio of responsibilities** as identical. Using Tini alone does not provide independent restart policies per worker. If you customize Tini with process-group signaling flags, read the docs for your exact version; Docker Engine's `init: true` does not let you assume such flags are enabled.

### 8.2. Init Only Forwards Signals to Its Immediate Child

By default, Tini forwards signals to its **immediate child**, rather than broadcasting to all descendants. Example process tree:

```text
PID 1: init
└── PID 2: /bin/sh
    └── PID 7: app
        └── PID 12: background worker
```

When Docker sends `SIGTERM` to init:

- Init forwards it to `/bin/sh`.
- The shell must be written to forward it to `app`, or use `exec` to eliminate the shell layer.
- `app` must handle `SIGTERM`, signal `background worker` to stop, and wait for it.
- If app/worker fails to exit before the grace period, Docker may force termination.

This is why **inspecting the process tree** matters more than merely checking whether YAML contains `init: true`.

Sources: [Tini README — process group signaling](https://github.com/krallin/tini/blob/master/README.md) and [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/).

## 9. Real-World Applications: Queue Workers, Web Servers, and Persistent Data

### 9.1. Message Queue Workers

A worker consuming messages from a broker usually follows these stop steps:

1. Receive `SIGTERM`.
2. Mark status as "stopping" and stop fetching new messages.
3. Give running handlers an opportunity to finish or checkpoint.
4. Ack the message **only when** durable processing reaches the commit point; if unfinished, rely on broker retry/redelivery.
5. Close consumer channels/connections and wait for child workers to exit.
6. Exit before the grace period or record controlled incomplete state.

`init: true` does not know which messages are acked and cannot prevent duplicate execution. Idempotency/deduplication is required when brokers provide at-least-once redelivery.

### 9.2. Multi-Worker Web Servers

An HTTP server with a master process and multiple workers may **already handle signals and `waitpid` properly**. Before adding init, check the server's process-model documentation (e.g., gunicorn/nginx) and image entrypoint. Enabling init can still be useful, though seeing multiple processes does not automatically mean another init is needed.

Web server shutdown should:

- Stop accepting new connections/requests at the proper time.
- Wait for in-flight requests up to a bound.
- Close HTTP listeners and database connections.
- Flush essential logs and metrics.
- Exit with a clear code before `stop_grace_period`.

### 9.3. Databases and Named Volumes

PostgreSQL/Redis use named volumes to preserve data across `up`/recreate. However:

- Docker retaining a named volume **does not replace** database commit/checkpoint/fsync mechanisms.
- If the process receives `SIGKILL`, the engine may need WAL/AOF recovery on restart.
- An appropriate grace period helps the database shut down cleanly, based on documentation and real load.
- Do not use `docker compose down -v` to test graceful shutdown, as it can **delete named volumes** and data.
- Supply database secrets via `/run/secrets/...` and ensure shutdown logging never prints credentials.

The goal of `init` and graceful stop is to **reduce abrupt termination risk**, not to promise "zero data loss ever" from a single line of YAML.

## 10. Diagnosing Slow Shutdowns or Zombies

| Symptom | Likely Cause | How to Check/Fix |
| --- | --- | --- |
| `docker compose stop` takes the full grace period then force kills | App does not handle stop signal, shell wrapper fails to forward, or task hangs. | Inspect `docker compose logs`, process tree, `stop_signal`, handler, and timeouts. |
| `python`/`node` is PID 1 even though init was expected | Service lacks `init: true` or Compose used the wrong file/project. | `docker compose config` and `docker compose exec <service> cat /proc/1/comm`. |
| PID 1 is init yet app never receives `SIGTERM` | Immediate child is a non-forwarding shell; app is hung; signal differs from handler. | Check `ps`, fix shell with `exec`/traps, test app handler. |
| Many `<defunct>` rows in `ps` | Parent does not wait on children, or PID 1 does not reap orphans. | Identify zombie PPID, fix direct-child reaping; consider init for orphans. |
| `init: true` enabled yet app's child zombies remain | Running app is the **direct parent** of the zombie, so init cannot reap on its behalf. | App must call `wait()`/`waitpid()` or join children; add `SIGCHLD` handling if appropriate. |
| All children are `S`/`R` processes, no `Z` | They are still alive, not zombies. | Inspect app stop/forwarding and child shutdown instead of merely adding init. |
| Container restarts after crash despite init | `restart` policy or orchestrator intervened. | Check `docker inspect`, restart policy/exit code, and app errors. |
| Init runs yet container stays unhealthy | Healthcheck, app, or dependency issue. | `docker compose ps`, logs, and DB/Redis/API connectivity; init does not fix health. |
| `SIGTERM` logged yet unacked messages lost | Grace too short, handler failed to drain jobs, or broker redelivery. | Fix shutdown handler, timeouts, and ack/idempotency policy. |
| Container stops immediately without cleanup | Process has no handler, exits immediately on signal, or image sets another stop signal. | Check Dockerfile `STOPSIGNAL` and handlers; update `stop_signal` if needed. |
| Shell script launches app with `& wait` | Shell may stay parent without forwarding signals. | Switch to `exec` for a single app; for multiple children, use proper trap/wait supervision. |
| No zombies observed in lab | Children already reaped, tool lacks state column, or fork loop did not finish. | Check PPID/PID, logs, `/proc`, and Linux runtime. |
| Permission error reading `/proc` | Image/security profile/host differs from standard Linux Engine. | Use `docker top` or approved tools; do not enable `privileged` blindly. |
| Database empty after `down`/`up` | Wrong volume mount, project name, or context, or `down -v` was used. | Check named volumes and app data path; init does not control data paths. |

### 10.1. Ordered Diagnostic Steps

1. Select the **exact Docker context, Compose project, and `-f` files** to avoid inspecting the wrong container.
2. Verify `docker compose config` shows `init: true` and the intended stop policy.
3. Inspect **PID 1** and the child tree (`/proc/1/comm`, `ps`, `docker top`).
4. Check **signal delivery**: does the app handler log receiving `SIGTERM`?
5. Check **child cleanup**: does the app signal and wait on direct children before exiting?
6. Check **zombies**: identify PID/PPID and the parent responsible for reaping; do not confuse with sleeping processes.
7. Check **timeout/grace**: does shutdown finish before Engine force kills?
8. Check **business logic/data**: in-flight tasks, transactions, message acks, and volumes remain intact after recreate.
9. After fixing, repeat fault injection in lab/CI and record outcomes rather than testing directly in production.

## 11. Structuring CI and Deployment Workflows

### 11.1. Both Static and Runtime Checks Are Necessary

In CI, simply running:

```bash
docker compose config --quiet
```

is insufficient to confirm signals reach the app or processes are reaped. Real tests are needed:

- Services become healthy/running as configured.
- PID 1 matches expectation under `init: true`.
- App logs receiving `SIGTERM` on `stop`.
- App completes cleanup within the **defined grace period**.
- No stray child workers keep running illegally after service exit.
- Data/queue state obeys application semantics.
- If testing zombies, use a bounded fork count like the lab without causing PID exhaustion.

### 11.2. Thought-Through Worker Configuration Template

```yaml
services:
  worker:
    image: example/worker:2.0
    init: true
    command: ["/app/worker", "--config", "/etc/worker/config.yaml"]
    stop_signal: SIGTERM
    stop_grace_period: 45s
    restart: unless-stopped
    healthcheck:
      test: ["CMD", "/app/worker", "health"]
      interval: 10s
      timeout: 3s
      retries: 3
```

**This is a conceptual template**: the image, `--config` flag, and `health` subcommand must actually be supported by the application. Meaning:

- `init: true` provides a minimal PID 1.
- Main command runs in exec form without an unnecessary shell layer.
- `stop_grace_period` must reflect designed job/commit duration rather than assuming 45s fits every system.
- `restart: unless-stopped` manages process/container restarts; it does not fix shutdown bugs.
- Healthcheck reflects app-provided checks; unhealthy status does not cause Docker Compose to restart the container automatically.

### 11.3. Do Not Confuse Lifecycle Hooks with `init`

Some newer Compose versions offer **lifecycle hooks** or pre/post-service steps. Even when named with "init," they are not the **PID 1 init** configured by `init: true`. This lesson covers PID 1 init for signal forwarding and reaping, not migration jobs, init SQL scripts, or one-shot setup services running before app startup.

Avoid creating a service named `init` thinking it turns on a process reaper for another container. Each service/container has its own PID namespace and process tree.

## 12. Self-Assessment Exercises

### Scenario 1 — Zombie of a Direct Child

A Python app (PID 2) has init (PID 1) as its parent. Python spawns a child, the child exits, and Python never calls `waitpid(child)`. Zombies appear with Python's PPID.

**Question:** Is `init: true` broken?

**Answer:** No. When Python **remains the direct parent** of the zombie child, reaping is Python's responsibility. Init can only reap children that are adopted or direct children of init. Fix the app with `waitpid`/`subprocess.wait`/`join` rather than expecting init to reap on its behalf.

### Scenario 2 — Init Present, Shell Blocks Signal

A service defines:

```yaml
services:
  worker:
    image: python:3.13-alpine
    init: true
    command: ["/bin/sh", "-c", "python /app/worker.py & wait"]
```

On `stop`, the app logs no `SIGTERM` received.

**Answer:** Init forwards the signal to its immediate child, the shell, which has not been written to forward it to Python. If running a single app, use `command: ["python", "/app/worker.py"]` or `sh -c "exec python ..."`. For multiple children, the script/supervisor must handle signals and wait on each child.

### Scenario 3 — Force Killed After 10 Seconds

A worker can take up to 25 seconds to finish a job. Compose does not configure `stop_grace_period`, and the worker is still processing when Docker force kills it.

**Answer:** Design the worker to catch `SIGTERM`, stop taking new work, and use a drain deadline; set an appropriate `stop_grace_period` (e.g., over 25 seconds plus margin), while also handling incomplete jobs safely. Increasing grace without a handler will not help.

### Scenario 4 — Who Is PID 1?

Without `init`, the app is typically PID 1. With `init: true`, PID 1 is typically a small init process and the app is its child. **Question:** how do you verify in practice?

**Answer:** Check `docker compose config`, run `docker compose exec <service> cat /proc/1/comm`, and inspect the process tree with `ps`/`docker top`. Do not claim every image uses the exact same init executable name.

### Scenario 5 — Is PostgreSQL Data Safe Because `init` Is Enabled?

A PostgreSQL service has `init: true` without a named volume mounted at its data path, and is then recreated.

**Answer:** Init does not provide persistence. Persistent data requires a named volume/bind mount matching the image along with backups; init only handles signals/reaping. Never use `down -v` when preserving data.

### Scenario 6 — App Forks Workers Properly Already

A server already has a master process, handles `SIGTERM`, reaps children cleanly, leaves no zombies, and shuts down within the deadline.

**Answer:** Enabling `init: true` is not mandatory merely because multiple processes exist. You may still enable it as a minimal safeguard, but verify the process tree and concrete benefit; avoid adding wrappers unnecessarily.

### Scenario 7 — Zombies vs. Connection Errors

An API is alive with zero zombies yet returns 503 because Redis is unreachable.

**Answer:** This is a dependency/runtime networking or application error, not an init issue. Use retry/reconnect, timeouts, healthchecks, and graceful degradation. Enabling init will not restore Redis.

### Completion Checklist

- I can distinguish a **running child**, an **orphan**, and a **zombie**, and know who is responsible for `wait()`.
- I understand `init: true` inserts a minimal PID 1 to **forward signals and reap orphans**, not a full-featured process supervisor.
- I use exec-form `ENTRYPOINT`/`CMD` and `exec` inside shell wrappers when appropriate.
- I know init usually forwards signals only to its **immediate child**, so the app/script must still signal and stop its own workers.
- I configure `stop_signal` and `stop_grace_period` according to verifiable shutdown durations.
- I know `restart`/`healthcheck`/`depends_on` solve different problems and do not replace graceful shutdown.
- I can run the lab comparing `no_init` and `with_init`, inspect `/proc`/`ps`, observe zombies, and test `SIGTERM`.
- I verify safe shutdown alongside database volumes, message acknowledgments, and secrets rather than only checking container stopped status.
- I do not run force-kill or volume-pruning commands on real data merely to test init.

## References

- [Docker Docs — Compose container specification: init, stop_signal, stop_grace_period](https://docs.docker.com/reference/compose-file/container-spec/) — declaring `init: true`, stop signals, and stop grace periods.
- [Docker Docs — docker container run: Specify an init process](https://docs.docker.com/reference/cli/docker/container/run/) — `--init` mechanism and `docker-init` based on Tini.
- [Docker Docs — Run multiple processes in a container](https://docs.docker.com/engine/containers/multi-service_container/) — main process, workers, and recommendation to use init when child reaping is needed.
- [Docker Docs — Compose FAQ: Why does stop take 10 seconds?](https://docs.docker.com/compose/support-and-feedback/faq/) — exec form, `SIGTERM`, and causes of slow stops.
- [Docker Docs — Dockerfile reference](https://docs.docker.com/reference/dockerfile/) — exec and shell forms of `ENTRYPOINT`/`CMD`, `STOPSIGNAL`.
- [Docker Docs — Docker Compose stop](https://docs.docker.com/reference/cli/docker/compose/stop/) and [down](https://docs.docker.com/reference/cli/docker/compose/down/) — stopping and cleaning up containers.
- [Docker Docs — Container restart policies](https://docs.docker.com/engine/containers/start-containers-automatically/) — difference between container restarts and child reaping.
- [Tini — README](https://github.com/krallin/tini) — orphan/zombie reaping, signal forwarding, process groups, and limitations of minimal init.
