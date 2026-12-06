# PID 1 in Containers and Child Process Reaping Responsibilities

In Docker, a container is often viewed as a "pre-packaged application." From a Linux perspective, however, a container is primarily a **group of processes isolated by namespaces and resource-managed through cgroups**. When an application inside a container spawns child processes, receives a stop signal, or crashes, the behavior of **PID 1** determines whether the container can terminate cleanly and whether *zombie* processes are left behind.

This lesson belongs to the **Processes and Signals** chapter of the Docker module on deployment and operations. Understanding PID 1 helps you write Dockerfiles and entrypoints correctly, choose multi-process mechanisms only when truly necessary, use `docker stop`/`docker kill` intentionally, configure Compose, set PID limits, and troubleshoot failures when systems fail to stop, lose data, or accumulate zombies. These principles support reliable operations, resource control, and risk reduction when using images from the software supply chain.

## 1. What Is PID 1 in a Container, Really?

Linux assigns a **Process ID (PID)** to manage each process. With **PID namespaces**, the same process can have different PIDs depending on the namespace from which it is observed. By default, Docker runs a Linux container in its own PID namespace; the first process in that namespace usually has **PID 1** when viewed from inside the container.

For example, with an Nginx container:

~~~bash
docker run -d --name pid1-nginx nginx:alpine
docker exec pid1-nginx ps
docker inspect pid1-nginx --format 'host-pid={{.State.Pid}}'
~~~

In the `docker exec ... ps` output, the main Nginx process or an intermediate shell/entrypoint will appear at PID 1, depending on the actual image. In the `docker inspect` output, `.State.Pid` is the PID of the main process from the perspective of the **Docker Engine Linux host**. If you use Docker Desktop, the Engine's "host" may be a Linux VM; this PID number does not necessarily correspond to a Windows/macOS process with the same number.

Clean up the test container:

~~~bash
docker rm -f pid1-nginx
~~~

### 1.1. Why Is PID 1 Special?

PID 1 in each PID namespace is treated by the kernel as the **init** process of that namespace. It has notable characteristics:

- **Lifecycle:** When the init process of a PID namespace terminates, Linux terminates the remaining processes in that namespace. Therefore, child processes cannot be treated as independent of the container lifecycle after PID 1 exits.
- **Signals:** PID 1 has special rules for signals whose default action would normally terminate a process; if the PID 1 application has not installed an appropriate signal handler, it may not terminate on a `SIGTERM` the way a normal process would.
- **Reaping child processes:** When a parent process dies, surviving child processes can be reparented to the PID namespace's init or a registered **child subreaper**. The process that adopts them must handle reaping those exited children.
- **Orderly shutdown:** Inside a container, there is typically one main process responsible for coordinating shutdown, stopping acceptance of new requests, closing connections, and releasing resources.

"PID 1" here refers to a **role within the PID namespace**, not necessarily the `systemd` program or a full init system. An application process such as Node.js, Java, Python, or Nginx can serve directly as PID 1. A tiny init such as **Tini** can also serve as PID 1 and launch the application underneath it.

### 1.2. How Does a PID Namespace Differ Between Containers and VMs?

Docker Engine runs Linux containers using Linux kernel mechanisms. A container can have its own PID namespace, whereas a Linux virtual machine has a guest operating system kernel. If Docker runs inside WSL 2 or a VM on Windows/macOS, the container's PID 1 process still belongs to the **PID namespace inside the Docker Engine Linux kernel**, not PID 1 of the entire Windows/macOS host.

You can change PID namespace sharing with options such as `--pid=host` or `pid: "host"`, though doing so alters the default PID isolation level. **Do not enable host PID sharing merely to work around zombie bugs or inspect processes**; diagnose and fix the application's lifecycle management first.

## 2. Lifecycle of a Child Process: fork, exec, exit, and wait

When a program creates a child process, Linux maintains a **parent–child** relationship. On Linux, the workflow typically involves `fork()`/`clone()` to create a new process and `execve()` to load another program into a process. When a child process terminates via `exit` or a signal, the kernel must still retain part of its status information so the parent can retrieve the termination result.

The parent process typically calls `wait()`/`waitpid()` or an equivalent API to collect the exit status and **reap** the exited child process. `SIGCHLD` is normally sent by the kernel to notify that a child process has changed state, but **receiving the signal alone does not mean the child has been reaped**: the program must still process the child's status properly, except under special intentionally configured mechanisms.

~~~mermaid
flowchart TD
    P["Parent process"] -->|"fork / spawn"| C["Running child process"]
    C -->|"exit / terminated by signal"| Z["Exited child<br/>in zombie state"]
    Z -->|"parent calls wait / waitpid"| R["Reaped<br/>PID/status released"]
    P -->|"parent dies before child finishes"| O["Child becomes orphan"]
    O -->|"reparented to subreaper<br/>or PID namespace init"| I["New parent"]
    I -->|"child exits, new parent waits"| R
~~~

Simplified diagram: in some cases Linux can avoid leaving zombies if `SIGCHLD` is explicitly set to `SIG_IGN` or if `SA_NOCLDWAIT` is used. However, for ordinary applications, **calling wait properly** remains the foundational behavior to understand and verify.

### 2.1. What Is a Zombie?

A **zombie** is a process that **has finished executing**, yet its parent has not collected its exit status. A zombie no longer consumes CPU execution time and is no longer a live application, but it still occupies a process/PID table entry until it is reaped.

If a parent repeatedly spawns child processes without reaping them, the zombie count can grow, exhausting PID limits or causing process creation errors (`fork`/`spawn` failures). This situation can occur when a script launches background jobs, an application runs external tasks via `subprocess`, worker processes die unexpectedly, or the parent program fails to handle `SIGCHLD`/`wait`.

### 2.2. How Does an Orphan Differ from a Zombie?

An **orphan** is a process that **may still be running** while its original parent process has already died. The kernel reassigns it to another parent: a suitable **subreaper** if one exists, or the init process in the PID namespace. When that orphan later terminates, the new parent is responsible for reaping it.

A zombie can exist even while its parent **is still alive**. This is a critical distinction:

| Case | Is child still running? | Is original parent still alive? | Who can reap it? |
|---|---|---|---|
| Normally running child | Yes | Yes | The parent will wait when the child finishes |
| **Zombie** because parent forgot to wait | No | Yes | **The living parent** must handle it; an external init cannot wait on behalf of that parent's child |
| **Orphan** because parent died | Running or exited | No | Adopting parent: init or subreaper |
| Exited orphan, reaped by init/subreaper | No | No | Init/subreaper calls wait to complete cleanup |

Therefore, when people say **"PID 1 must reap child processes,"** it must be understood accurately: PID 1 must reap **processes it directly parents** and **orphaned processes it adopts**. It **cannot arbitrarily wait** for a child still owned by another living parent process.

### 2.3. What Problem Does a Subreaper Solve?

Linux supports the **child subreaper** mechanism: a process can register via `prctl(PR_SET_CHILD_SUBREAPER, ...)` to adopt orphaned grandchild/descendant processes within its process tree. When this is used, reaping responsibility can sit at the nearest subreaper rather than passing all the way up to PID 1.

Process managers and tiny inits can use this mechanism when needed. However, in the common Docker model with **Tini as PID 1**, PID 1 itself already performs orphan adoption and reaping within the namespace; there is no need to implement a full init just to get this behavior.

## 3. PID 1, Linux Signals, and the Docker Stop Sequence

A **signal** is a notification sent by the kernel or another process to a process. Key signals when running containers include:

| Signal | Typical meaning | Desired behavior |
|---|---|---|
| `SIGTERM` | Request for orderly process termination | Application stops accepting new work, finishes/stops in-progress work, closes resources |
| `SIGINT` | Typically generated when a user presses Ctrl+C in an interactive terminal | Stop according to logic implemented by the application |
| `SIGQUIT` | Often used for quit requests or gathering debug info depending on the application | Program-dependent; may produce a core dump or custom handling |
| `SIGHUP` | Signal commonly used by many daemons to reload configuration, though not mandatory | Only reload if the application supports it |
| `SIGCHLD` | Notification that a child process's state changed | Parent must check/reap the appropriate child |
| `SIGKILL` | Instruct kernel to terminate the process immediately | Cannot be caught, blocked, or handled for cleanup inside the killed process |

Do not assume every application supports reloading via `SIGHUP` or graceful shutdown within the same timeframe. You must check the documentation and actual behavior of the packaged process.

### 3.1. What Does `docker stop` Do?

When you run:

~~~bash
docker stop my-container
~~~

Docker asks the container's main process to stop using the configured **stop signal** (by default usually `SIGTERM`, which can be set by the image via `STOPSIGNAL` or container creation config). Docker waits for a **grace period**; if the process does not exit, Docker forces termination with `SIGKILL`.

In Linux container environments, the default wait time is usually **10 seconds** when no other configuration is specified; you can explicitly set the timeout for a single stop:

~~~bash
docker stop -t 20 my-container
~~~

This command requests waiting up to 20 seconds. The wait window should be long enough for the application to finish connections, flush buffers, or safely complete work. Docker Engine sends the stop signal to the **container's main process / PID 1**; there is no guarantee that this signal automatically propagates to all child/grandchild processes the way the application expects.

~~~mermaid
sequenceDiagram
    participant CLI as docker CLI
    participant E as Docker Engine
    participant P1 as PID 1 / init
    participant APP as Application
    CLI->>E: docker stop -t 20
    E->>P1: Stop signal (usually SIGTERM)
    P1->>APP: Forward if a suitable mechanism exists
    APP-->>P1: Close connections, flush, exit
    P1-->>E: PID 1 terminates
    Note over E,P1: If grace period expires without exit
    E->>P1: SIGKILL (force stop)
~~~

Be careful to distinguish:

- `docker stop`: **attempts a graceful stop**, then forces termination if the timeout expires.
- `docker kill <container>`: sends **SIGKILL** by default, giving the application no opportunity for in-process cleanup.
- `docker kill --signal=SIGTERM <container>`: sends the specified signal, but **does not automatically run `docker stop`'s full wait-then-SIGKILL sequence**.
- `docker restart`: runs the stop sequence and then starts **the same container** again without updating the image or creation-time configuration.

**Operational consequence:** using default `docker kill` "for speed" can leave the application with unflushed data, unclosed connections, or incomplete transactions. Unless an emergency forced stop is necessary, prefer a stop workflow with a measured and appropriately configured timeout.

### 3.2. Why Does an Application Running as PID 1 Sometimes Ignore SIGTERM?

On Linux, PID 1 has **special signal handling**: many signals whose default action is termination are ignored if PID 1 has not installed a corresponding handler. As a result, a process that behaves fine at another PID may stop differently when placed directly at PID 1.

In addition, if PID 1 is a **shell wrapper** while the real application runs behind it, signals sent to the shell **are not automatically forwarded** to the application. This can lead to:

1. Docker sends `SIGTERM` to the shell at PID 1.
2. The shell does not forward the signal to the running child process, or does not handle the signal as expected.
3. The application is never asked to shut down gracefully and keeps running, or is terminated when the container is forcibly stopped.
4. Docker's grace period expires and Docker sends `SIGKILL`.

Even if you add a tiny init, if the process immediately beneath the init is a shell wrapper that does not forward signals down to the application, graceful shutdown is **not necessarily** solved. You must inspect the **entire process tree**, not just check whether `--init` is enabled.

## 4. Dockerfile, ENTRYPOINT, CMD, and Choosing PID 1

Two common forms of `CMD`/`ENTRYPOINT` in a Dockerfile:

~~~dockerfile
# Exec form: passes argv directly without wrapping in a shell
CMD ["python", "-u", "/app/server.py"]

# Shell form: essentially runs through the default shell
CMD python -u /app/server.py
~~~

**Exec form** avoids an unnecessary `/bin/sh -c` layer. Without another init or wrapper, the application process can directly become PID 1 and receive signals sent by Docker to the container.

**Shell form** is executed via a shell (typically `/bin/sh -c` on Linux). Depending on the shell and command syntax, the shell may optimize the final command using `exec`, but **you should not rely on implicit optimizations** to guarantee signal behavior. Scripts containing pipelines, subcommands, or backgrounded jobs commonly keep the shell in the process tree.

If you genuinely need an entrypoint script to prepare the environment, you can use:

~~~sh
#!/bin/sh
set -eu

# Required preparation work, e.g., creating a temporary directory
mkdir -p /tmp/app-runtime

# Replace the shell process with the application; keep the current PID
exec "$@"
~~~

With the Dockerfile:

~~~dockerfile
ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "-u", "/app/server.py"]
~~~

The line `exec "$@"` replaces the shell process itself with the application command received from `CMD` or container runtime arguments. Because no extra shell wrapper remains, signals sent to PID 1 reach the application directly (if no init sits in front). **The application must still be capable of handling signals properly**; using `exec` does not write a signal handler for you.

Do not use `&` to background the main server and let the shell exit immediately. If the PID 1 process terminates, the container terminates, regardless of whether the script author thinks the child server is "running in the background."

## 5. Lab A — Demonstrating How a Shell Wrapper Affects SIGTERM

This experiment uses standard Python, two entrypoint scripts, and a small Dockerfile. You will compare a PID 1 shell **that does not forward SIGTERM** against an entrypoint that uses **exec** so the application receives SIGTERM.

Prerequisites: Docker Engine running in Linux container mode. Create a lab directory, e.g. `pid1-lab`, with the following files. On Windows, save `.sh` scripts with **LF** line endings to avoid `/bin/sh^M` errors.

### 5.1. Create `signal_demo.py`

~~~python
import os
import signal
import time

stopping = False

def on_term(signum, frame):
    global stopping
    print(f"got={signal.Signals(signum).name} pid={os.getpid()}", flush=True)
    stopping = True

signal.signal(signal.SIGTERM, on_term)
print(f"service-start pid={os.getpid()} ppid={os.getppid()}", flush=True)

while not stopping:
    time.sleep(0.2)

print("graceful-cleanup-complete", flush=True)
~~~

The application logs its PID and PPID, installs a SIGTERM handler, and exits cleanly when it receives the signal.

### 5.2. Create `bad-entrypoint.sh`

~~~sh
#!/bin/sh
python -u /app/signal_demo.py &
child=$!
wait "$child"
~~~

The script intentionally runs Python in the background and waits with `wait`. The shell is the outer wrapper process; this example **does not install a handler or forward SIGTERM** to Python. Treat it as a design flaw for learning purposes, not for production use.

### 5.3. Create `good-entrypoint.sh`

~~~sh
#!/bin/sh
set -eu
exec python -u /app/signal_demo.py
~~~

Here `exec` replaces the shell with Python. If the container does not use a separate init, the Python application becomes PID 1 and receives the stop signal directly.

### 5.4. Create `Dockerfile`

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY signal_demo.py bad-entrypoint.sh good-entrypoint.sh ./
RUN chmod 755 /app/bad-entrypoint.sh /app/good-entrypoint.sh
ENTRYPOINT ["/app/bad-entrypoint.sh"]
~~~

Build an image from the four files:

~~~bash
docker build -t pid1-lab:dev .
~~~

This small image is for demonstration only. For real releases, control base image versions/digests, inspect dependencies, and consider running as a non-root user; this lab keeps components minimal so process behavior is easy to observe.

### 5.5. Run the Improper Entrypoint

~~~bash
docker run -d --name pid1-bad pid1-lab:dev
docker exec pid1-bad ps
docker logs pid1-bad
docker stop -t 3 pid1-bad
docker logs pid1-bad
docker inspect pid1-bad --format 'exit={{.State.ExitCode}}'
~~~

In `docker exec pid1-bad ps`, you will typically see the shell at PID 1 and Python as a child process. On stop, Docker sends SIGTERM to the **shell**. Python may **not log `got=SIGTERM` or `graceful-cleanup-complete`** because the shell does not forward the signal. After the 3-second grace period, the container may be forcibly terminated with SIGKILL; the exact status/exit code depends on the actual shell and kernel response.

What must be verified is **whether Python receives SIGTERM and can clean up**, not merely seeing that the container transitioned to Exited.

Clean up this container:

~~~bash
docker rm pid1-bad
~~~

### 5.6. Run the Proper Entrypoint Using `exec`

Override only the entrypoint when creating a new container:

~~~bash
docker run -d --name pid1-good --entrypoint /app/good-entrypoint.sh pid1-lab:dev
docker exec pid1-good ps
docker logs pid1-good
docker stop -t 3 pid1-good
docker logs pid1-good
docker inspect pid1-good --format 'exit={{.State.ExitCode}}'
~~~

In this container, `ps` normally shows Python running as PID 1. Logs after stopping are expected to contain:

~~~text
got=SIGTERM pid=1
graceful-cleanup-complete
~~~

The handler sets `stopping=True` and the loop exits; the application gets the chance to terminate before the grace period expires. If your environment or image version causes different log output, rely on `ps`, logs, and exit code to explain why.

Clean up the container:

~~~bash
docker rm pid1-good
~~~

**Explain it to yourself:** both containers use **the same image**. Why does the stop sequence behave differently when only the entrypoint changes? The cause lies in the process tree, **who holds PID 1**, and **who actually receives SIGTERM**—not in BuildKit, volumes, or networking.

## 6. Lab B — Zombies, Orphans, and Init Reaping Behavior

The next experiment proves that **a tiny init can reap orphaned processes when they exit**. To avoid creating many zombies, the script spawns only **one** short-lived grandchild process.

### 6.1. Write `orphan_demo.py`

Place the following file in the **same lab directory**:

~~~python
import os
import time

child = os.fork()
if child == 0:
    # Intermediate child process: spawns one grandchild and exits early
    grandchild = os.fork()
    if grandchild == 0:
        time.sleep(2)
        os._exit(0)
    os._exit(0)

# Parent waits for the direct child to avoid leaving a zombie from that child
os.waitpid(child, 0)
print(f"service pid={os.getpid()}; orphan grandchild created", flush=True)

# Does not call wait for the grandchild adopted by init/subreaper
while True:
    time.sleep(1)
~~~

Process tree diagram at startup and after the intermediate parent exits:

~~~mermaid
flowchart LR
    A["Python application"] -->|"fork"| B["Intermediate child"]
    B -->|"fork"| C["Grandchild runs 2 seconds"]
    B --> D["Intermediate child exits"]
    C --> E["Orphan is adopted"]
    E --> F["Exits"]
    F --> G{"Does new parent reap?"}
    G -->|Yes| H["No zombie left"]
    G -->|No| I["Zombie persists until new parent reaps/exits"]
~~~

When Python **is PID 1**, the orphaned grandchild is reparented to Python, but in this example Python intentionally does not call `wait` for the grandchild. After the grandchild exits, a zombie may remain. With `--init`, PID 1 is the tiny init and Python is a child process; the orphaned grandchild is adopted and then reaped by the tiny init.

### 6.2. Rebuild the Image to Include the New Script

Update the `COPY` instruction in the Dockerfile from Section 5 to:

~~~dockerfile
COPY signal_demo.py orphan_demo.py bad-entrypoint.sh good-entrypoint.sh ./
~~~

Then rebuild:

~~~bash
docker build -t pid1-lab:dev .
~~~

### 6.3. Compare the Two Containers

Run one container **without init** and one container **with init**:

~~~bash
docker run -d --name orphan-no-init --entrypoint python pid1-lab:dev -u /app/orphan_demo.py
docker run -d --name orphan-with-init --init --entrypoint python pid1-lab:dev -u /app/orphan_demo.py
~~~

Wait past the grandchild's 2-second sleep, then observe:

~~~bash
docker exec orphan-no-init ps -o pid,ppid,stat,args
docker exec orphan-with-init ps -o pid,ppid,stat,args
docker logs orphan-no-init
docker logs orphan-with-init
~~~

Expected output when the environment supports BusyBox/Alpine `ps` columns:

- **orphan-no-init:** Python is PID 1, and an exited process in `Z`/`<defunct>` state may appear with PPID changed to 1. Python did not call wait for the adopted grandchild.
- **orphan-with-init:** a tiny init (typically Tini provided by Docker when `--init` is enabled) is PID 1; Python is a child process of init. When the orphaned grandchild finishes, init reaps it so that zombie does not remain.

If `ps -o ...` lacks the expected columns on another image, you can run `docker exec <name> ps` and check `/proc/<pid>/status` for the suspect PID. Observed state depends on sampling timing and init processing; verify logs before concluding the lab ran correctly.

Clean up both containers:

~~~bash
docker rm -f orphan-no-init orphan-with-init
~~~

**Scope of `--init`:** init can only reap processes **within its subtree that it is entitled to wait on**, including adopted orphans. If a parent process beneath init **is still alive but fails to wait on its own child**, that child's zombie **still belongs to that parent**. Not every zombie problem can be solved by enabling `--init`. You must fix the application's child spawning/reaping behavior when the cause lies inside the application itself.

## 7. Three Approaches to Managing PID 1 and Child Processes

### 7.1. Run a Single Application as PID 1 and Manage Children Directly

Choose this approach when the application can:

- Catch and handle `SIGTERM` properly in the PID 1 role.
- Reap children it spawns itself (e.g., `waitpid`, `subprocess.wait`, or a worker supervisor).
- Exit with the right exit code, close connections, and release resources.
- Avoid leaving auxiliary processes running outside the application lifecycle.

The Dockerfile typically looks like:

~~~dockerfile
FROM python:3.12-alpine
WORKDIR /app
COPY server.py .
CMD ["python", "-u", "/app/server.py"]
~~~

This is only a skeleton; `server.py` must implement signal/reaping logic itself when needed. If the application spawns no children or orphans, running directly as PID 1 may suffice. However, **do not deduce from "a Dockerfile has one CMD" that there are definitely no child processes**: a web server may spawn workers, subprocesses, threads, or helper processes.

### 7.2. Use a Tiny Init: `--init`, Tini, or dumb-init

Docker provides the option:

~~~bash
docker run --init --rm alpine:3.21 sh -c 'echo pid-of-shell=$$; ps'
~~~

With `--init`, Docker inserts a tiny init as PID 1 and then runs the application command as a child process. Typical duties of a tiny init are:

- Forwarding appropriate signals directly to the application process.
- Waiting on and reaping adopted orphans/zombies to prevent accumulation of dead entries.
- Propagating an appropriate exit status so Docker Engine knows how the application terminated.

**Limitations:** a tiny init does not fix leaked `subprocess` logic, does not automatically forward signals through a poorly designed shell wrapper, does not replicate data, and does not replace healthchecks or restart policies. Inits like Tini and dumb-init may differ in how they handle process groups depending on flags/configuration, so you must test the actual behavior of your image and startup command.

With Docker Compose:

~~~yaml
services:
  app:
    image: your-registry/your-app:1.0.0
    init: true
    stop_signal: SIGTERM
    stop_grace_period: 20s
    restart: unless-stopped
~~~

This illustrative file uses a placeholder image name; replace it with an actual image in your environment. `init: true` asks the runtime to use a tiny init. `stop_signal` specifies the stop signal; `stop_grace_period` gives the application time to shut down before forced termination. `restart: unless-stopped` manages restarting the container when appropriate; **it does not fix zombies or update images on its own**.

### 7.3. Use a Supervisor When Multiple Processes Are Truly Needed

Most applications can be split into **multiple containers**—for instance, running a web app and Redis in separate Compose services, each with its own lifecycle. If a single container truly must run multiple tightly coupled daemons, you need a proper process supervisor to:

- Start and monitor the processes.
- Forward signals and stop processes in the right order.
- Reap children and orphans.
- Report appropriate exit codes and health status.
- Control logging and shutdown timeouts.

A hand-written shell script with `&` and `wait` is sometimes enough for a lab, but when operating multiple processes, bugs in signal forwarding, exit handling, and zombies happen very easily. Do not bring a heavy init system into a container merely out of VM administration habit without a clear requirement.

## 8. PID 1 and Related Docker / Compose Settings

| Setting / Command | Effect on stopping and reaping | What can it NOT do? |
|---|---|---|
| `docker run --init ...` | Places tiny init at PID 1 to forward signals and reap orphans | Cannot wait on behalf of a buggy living parent |
| `init: true` in Compose | Requests the same behavior for the service container | Cannot fix a shell wrapper that does not forward signals |
| Exec-form `ENTRYPOINT`/`CMD` | Avoids unnecessary shell layer, helps identify main process | Does not guarantee the app has a signal handler |
| `exec "$@"` in entrypoint script | Replaces shell with application in the same PID | Does not reap children spawned by the application |
| `STOPSIGNAL SIGTERM` in Dockerfile | Sets default stop signal in image metadata | Does not implement graceful shutdown |
| `docker stop -t 20` | Gives process time for graceful stop before forced stop | Does not send signals to each child if PID 1 does not manage them |
| `stop_grace_period: 20s` in Compose | Sets wait window when Compose stops the service | Does not replace signal-handling logic in the app |
| `--pids-limit 100` | Caps task/PID count within cgroup scope as configured | Does not reap zombies; too low a limit can block workers |
| `docker stats` and `docker top` | Observe resources/processes | Does not fix broken processes |
| Healthchecks and restart policies | Detect service state / control certain restart behaviors | Does not cure PID leaks while PID 1 remains alive |

If you need to configure a PID limit in Compose, you can use `pids_limit` (availability depends on the runtime environment):

~~~yaml
services:
  app:
    image: your-registry/your-app:1.0.0
    init: true
    pids_limit: 100
    stop_grace_period: 20s
~~~

A PID limit is a **blast-radius containment measure**, not a fix for a design bug. Docker `stats` typically reports task/PID counts (which may include threads), so this number does not always match the exact number of process rows shown by a simple `ps` command.

## 9. Observing and Troubleshooting PID 1 Issues

### 9.1. Basic Diagnostic Commands

Given a container named `my-app`:

~~~bash
docker ps -a
docker top my-app
docker exec my-app ps
docker exec my-app sh -c 'cat /proc/1/status'
docker logs --tail 100 my-app
docker inspect my-app --format 'pid={{.State.Pid}} exit={{.State.ExitCode}} oom={{.State.OOMKilled}}'
docker stats --no-stream
~~~

Some minimal images do not include `ps` or a shell. In that case, use logs, `docker top`, `docker inspect`, or diagnostic tools permitted in the environment; do not modify production images directly just to install debug packages.

In `/proc/<pid>/status`, the `State` field uses codes such as `S` (sleeping), `R` (running), and `Z` (zombie). The `PPid` field shows the parent from the perspective of the observed PID namespace. You can inspect the identity of PID 1:

~~~bash
docker exec my-app sh -c 'cat /proc/1/comm; cat /proc/1/task/1/children'
~~~

The `children` file shows direct child PIDs of PID 1 at the moment of reading; it does not mean every process in the container is a direct child. Do not conclude there are zombies just because you see many children; you must check **each child's state** and know which parent process is responsible for calling wait.

### 9.2. Root-Cause Identification Table

| Symptom | Common possibilities | How to verify / resolve |
|---|---|---|
| `docker stop` times out and container is forcibly stopped | PID 1 ignores/fails to handle SIGTERM; shell wrapper fails to forward; shutdown hangs | Check PID 1, process tree, logs; use exec form or fix handler/supervisor |
| App does not log graceful shutdown | Signal reaches shell/init but not app, or app lacks handler | Compare logs and process tree; test with good/bad entrypoint lab |
| Container continuously accumulates `Z` zombies | Parent spawns children without waiting; orphans go unreaped | Identify zombie PPID; fix corresponding parent, consider init for orphans |
| Zombies remain even with `--init` enabled | Direct parent of zombies is still alive and hasn't called wait | Diagnose app's spawn/wait logic; init cannot reap children it doesn't own |
| Cannot create new processes/workers | Exceeded PID/cgroup limit, accumulated zombies, or resource exhaustion | `docker stats`, `ps`, cgroup limits; fix leaks and adjust limits with evidence |
| `docker exec` fails in an overloaded container | No room for new tasks, daemon/runtime error, or container already stopped | Check `docker ps -a`, logs, and resources from outside container; avoid destructive actions |
| `docker kill` loses unflushed data | SIGKILL gives processes no chance to clean up | Use `docker stop` with proper grace period; design persistence/backups well |
| Container exits even though a worker is still running | PID 1 exited, terminating the namespace/container | Keep coordinator alive, supervise workers, manage lifecycle and exit codes |
| Long `stop_grace_period` still ends in forced stop | App doesn't shut down, hung command, or broken signal forwarding | Measure exit time, verify signal path, fix logic before raising timeout |

When diagnosing, trace **PID 1 → process tree → signal received → wait/reap behavior → exit code → resource limits**. Avoid using `docker rm -f` to mask recurring production issues; force-removing a container only eliminates the current instance and does not fix zombie-spawning logic in the next deployment.

## 10. Capstone Exercise and Completion Criteria

**Scenario:** A containerized web service spawns workers to process tasks. During every update, `docker stop` waits a long time and then the service is forcibly stopped. After running for many hours, zombie processes increase until new workers can no longer be created. The ops team plans to "just add `--init` and call it done." Propose a plan to explain, measure, and fix the true root cause.

Perform the following steps:

1. **Identify PID 1:** inspect `docker exec ... ps` and `/proc/1/comm`; distinguish the PID inside the container from the PID seen from the Engine host.
2. **Test signals:** use the Section 5 lab to compare `bad-entrypoint.sh` and `good-entrypoint.sh`; capture logs before and after `docker stop -t 3`.
3. **Observe zombies:** use the Section 6 lab to create a single orphan; compare states with and without `--init`. Determine why zombies are reaped differently.
4. **Distinguish root causes:** if zombies have a PPID belonging to a **living** application process, add `wait`/`waitpid` in the application or worker manager; if they are orphans adopted by init, init must reap them.
5. **Design deployment:** write a Dockerfile using exec form or a wrapper with `exec`; decide whether `init: true` is needed in Compose; set stop grace period and PID limit based on actual measurements.
6. **Verify lifecycle:** send a stop request, verify cleanup logs, exit code, no new zombies, flushed data, and normal reconnection by related services.
7. **State operational plan:** monitor PID counts, logs, and service status; govern base images/dependencies, process privileges, and resources; prepare rollback if an update breaks shutdown or worker management.

| Evidence | Question to answer |
|---|---|
| Output of `docker exec ... ps` and `/proc/1/status` | Who is PID 1? What PPID and state do child processes have? |
| Logs from bad/good lab after SIGTERM | Which process did the signal reach? Did cleanup run? |
| Results from orphan lab with/without `--init` | How did init reap orphans? Did it solve zombies owned by a living parent? |
| Updated Dockerfile/Compose configuration | Why are exec form, `init: true`, stop grace period, and pids_limit appropriate? |
| Observations across multiple start/stop cycles | Do zombies keep increasing? Does the container stop within timeout and exit code expectations? |
| Backup and image governance plan | How to minimize data loss/disruption during forced updates or rollbacks? |

Three core self-assessment questions:

- **Does a zombie process still execute code?** No. It has already exited; only status metadata remains so its parent can wait on it.
- **Does enabling `--init` fix every zombie case?** No. Init can reap adopted orphans, but cannot wait on behalf of a living parent that fails to reap its own children.
- **Does using `exec` completely replace init?** No. `exec` removes redundant shell wrappers and sends signals to the right process; if the application creates orphans or fails to reap children, proper process management is still needed.

Once you can explain **who PID 1 is, where Docker's signals go, which process must call wait, and when a tiny init is necessary**, you have mastered the fundamentals of Linux container lifecycle handling. This knowledge guides safe choices for Dockerfiles, Compose, healthchecks, resource limits, and update strategies—especially when applications use worker processes or complex shutdown flows.
