# PID 1, Signal Forwarding, Child Process Reaping, and Container Shutdown

A container is typically launched as a group of processes running inside dedicated namespaces and cgroups. Within the container's PID namespace, the first process receives PID 1. This process plays a special role in the Linux kernel: it is the root of the process tree in that namespace, adopts orphaned processes when no suitable parent remains, and must reap the exit status of terminated child processes. When a container is asked to stop, the runtime usually sends a signal to this main process first.

If PID 1 does not handle signals properly or fails to reap child processes, the container can take a long time to stop, skip cleanup steps, or accumulate zombie processes. Understanding PID 1's lifecycle helps design images, entrypoints, and applications that start, monitor, and shut down reliably.

After this lesson, you will be able to:

- Explain how PID 1 inside a PID namespace differs from PID 1 on the host machine.
- Describe PID 1's role in receiving signals and reaping child processes.
- Distinguish orphaned processes from zombie processes.
- Explain how Docker and Kubernetes request container shutdown, and the meaning of `SIGTERM` and `SIGKILL`.
- Choose how to run an application, shell wrapper, or minimal init to forward signals and clean up processes properly.

## 1. PID 1 in a PID Namespace

A PID (process identifier) identifies a process within a PID namespace. A typical container has its own PID namespace, so its main process sees itself as PID 1. On the host machine, that same process carries a different PID. PID 1 in a container is not PID 1 of the entire Linux system.

For example, a server process might have PID 24870 on the host while seeing PID 1 inside the container. A child worker process might have PID 24891 on the host and PID 7 inside the container. Both numberings describe the exact same processes across two different namespaces.

~~~text
Host PID namespace
  PID 1       systemd
  PID 24870   container main process
  PID 24891     child worker

Container PID namespace
  PID 1       container main process
  PID 7         child worker
~~~

PID 1 is the root of the process tree inside the namespace. It typically handles three responsibilities:

1. Running the main program or a lightweight init as an intermediary process.
2. Receiving and handling stop signals sent by the runtime to the main process.
3. Reaping exit statuses of child processes when they terminate, including orphaned processes reparented to PID 1.

Containers are not limited to a single process. An application can spawn workers, subprocesses, or helper processes. However, a container is normally structured around one primary service, and remaining processes must have clear lifecycle management.

## 2. Why Does PID 1 Behave Specially?

On Linux, PID 1 in a PID namespace acts as the `init` of that namespace. Some default signal behaviors for PID 1 differ from ordinary processes. For instance, if PID 1 has not installed a handler for `SIGTERM`, the default action that normally terminates a process may not cause PID 1 to exit. `SIGKILL` and `SIGSTOP` are exceptions: they still take effect and cannot be caught or ignored.

This explains a common bug: an application is launched directly as PID 1 without registering a `SIGTERM` handler. When an operator stops the container, the runtime sends `SIGTERM`, and the application keeps running because it ignores that signal. Once the timeout expires, the runtime must send `SIGKILL` to force the container to exit.

PID 1 is also responsible for reaping child processes. When a child process exits, the kernel retains part of its information—including its exit code—until the parent reads that status using a call such as `wait()` or `waitpid()`. During this interval, the terminated process is called a zombie. Reading the status and freeing the remaining process table entry is called **reaping**.

### Orphaned Processes vs. Zombie Processes

These two concepts describe two distinct states:

| Concept | Meaning | What happens next |
|---|---|---|
| Orphaned process (orphan) | A process still running whose parent has exited | The kernel reparents it to an appropriate reaper, usually PID 1 in the namespace unless a closer child subreaper exists |
| Zombie process | A child process that has exited but whose parent has not read its exit status | The parent must call `wait()`/`waitpid()` to reap it |

An orphaned process continues executing normally. A zombie has stopped executing; it only holds a status entry in the process table so the parent can read its termination status. Zombies do not typically consume program memory like running processes, yet they hold PID slots and kernel management entries. If too many zombies accumulate, the system can exhaust PIDs.

When a parent process exits, the kernel reassigns surviving child processes to an adoptive reaper. Within a PID namespace, the target is usually PID 1. A process configured as a child subreaper can adopt orphans before PID 1. Whichever process adopts them must reap exited children.

~~~mermaid
flowchart TD
    A[PID 1 in container] --> B[Parent process]
    B --> C[Running child process]
    B --> D[Exited child process]
    C -->|Parent exits first| E[Orphaned process]
    E -->|Adopted| A
    D -->|Not yet waited| F[Zombie]
    A -->|wait or waitpid| G[Reaped]
    F -->|Parent or reaper reaps| G
~~~

### Reaping with `wait` and `waitpid`

A parent process normally calls `wait()` or `waitpid()` to retrieve a child's exit status. If an application spawns and manages child processes directly, it must wait for them to exit and reap their statuses. If an application can receive other orphaned processes, it needs a mechanism to reap all reparented children rather than waiting only on a known PID.

At the C level on Linux, `waitpid(-1, &status, WNOHANG)` can be called in a loop to reap all exited child processes without blocking execution. When no child is ready to be reaped, it returns 0; when no children remain, it returns -1 with `errno` set to `ECHILD`. Real-world code must also handle `EINTR` and coordinate this loop with application logic.

Do not assume simply receiving `SIGCHLD` makes the kernel automatically remove zombies. `SIGCHLD` notifies the parent that a child's status changed; the parent still needs to perform the appropriate wait operation, or explicitly configure `SIGCHLD`/`SA_NOCLDWAIT` semantics per program requirements.

## 3. Signals and Signal Propagation in Containers

A signal is a Linux mechanism used to notify a process of an event or request an action. Container runtimes normally send signals to the container's main process. That signal is not automatically forwarded to every child or descendant process.

| Signal | Common meaning | Notes when running containers |
|---|---|---|
| `SIGTERM` | Requests orderly process termination | Application should register a handler to stop accepting new work and clean up |
| `SIGINT` | Interrupt request, often from interactive input | Can share shutdown logic with `SIGTERM` |
| `SIGCHLD` | Notifies that a child process state changed | Parent uses `wait()`/`waitpid()` to reap |
| `SIGKILL` | Forces immediate termination | Cannot be caught, blocked, or ignored; no chance to run cleanup handlers |
| `SIGSTOP` | Pauses a process | Cannot be caught, blocked, or ignored; this is not a termination signal |

When PID 1 receives `SIGTERM`, it must handle the signal and decide how to stop child processes. If PID 1 is the application, the application owns this responsibility. If PID 1 is a minimal init, the init can forward signals to the main application process and reap orphaned children.

### Running the Application Directly with Exec Form

A Dockerfile supports two ways to write `ENTRYPOINT` and `CMD`. Shell form runs the command via a shell, typically `/bin/sh -c`. In that case, the shell may become PID 1 and the application becomes a child process. A shell wrapper does not necessarily forward signals to the application the way the application expects.

Shell form example:

~~~dockerfile
ENTRYPOINT python -m myapp
~~~

Exec form example:

~~~dockerfile
ENTRYPOINT ["python", "-m", "myapp"]
~~~

With exec form, Docker runs the application directly as the main process in the container. The application receives signals from the runtime and can handle its own shutdown.

If an initialization script is needed, the script can prepare configuration and then replace itself with the application using `exec`:

~~~sh
#!/bin/sh
set -eu

# Prepare required configuration or permissions here.
exec "$@"
~~~

~~~dockerfile
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
CMD ["python", "-m", "myapp"]
~~~

`exec` replaces the current shell process with the application. Thus, the application becomes PID 1 and receives signals directly. This works well when a script only needs to initialize the environment and launch a single main program.

### When an Application Spawns Child Processes

If an application spawns subprocesses, it is responsible for managing them. Upon receiving `SIGTERM`, the application should stop accepting new requests, send appropriate signals to child processes, wait for them to exit, and reap their statuses. If a child spawns further descendants and exits, orphaned processes may be reparented to PID 1; the application must be able to reap them or rely on a dedicated init.

A Python example illustrating turning `SIGTERM` into a stop flag so the main thread performs cleanup:

~~~python
import signal
import threading

stopping = threading.Event()

def request_shutdown(signum, frame):
    stopping.set()

signal.signal(signal.SIGTERM, request_shutdown)
signal.signal(signal.SIGINT, request_shutdown)

def main():
    start_server()
    try:
        while not stopping.wait(timeout=0.5):
            process_background_work()
    finally:
        stop_accepting_requests()
        finish_inflight_requests()
        close_connections()

if __name__ == "__main__":
    main()
~~~

`start_server()`, `process_background_work()`, and cleanup represent application logic. The handler merely records the shutdown request; cleanup runs in the main thread to coordinate cleanly with service state. If the application spawns subprocesses, cleanup must also terminate/kill them as needed and call `wait()` on every child managed by the application.

## 4. Container Shutdown Lifecycle

Stopping a container has two main phases: requesting an orderly shutdown and forcing termination if a timeout expires.

With Docker, `docker stop` sends `SIGTERM` by default to the container's main process. An image can declare another stop signal using `STOPSIGNAL`. The runtime waits for a grace period; if the process has not exited, the runtime sends `SIGKILL`. You can set the wait timeout with `-t`:

~~~sh
docker stop -t 30 my-container
~~~

This gives the main process up to 30 seconds to complete shutdown. The initial signal reaches only the main process; propagating it to workers and reaping children depends on the application or init running in the container.

`docker kill` behaves differently: without a specified signal, it defaults to `SIGKILL`. Another signal can be specified, yet for orderly shutdown, `docker stop` usually expresses the intent better.

In Kubernetes, when a container is terminated, `kubelet` may run a `preStop` lifecycle hook first, after which the runtime sends the termination signal (typically `SIGTERM`) to the main process. The container is granted `terminationGracePeriodSeconds` to exit. Once that period expires, remaining processes are forcibly terminated with `SIGKILL`. `preStop` execution time counts toward that grace period.

An orderly shutdown flow typically involves:

1. Receiving `SIGTERM` or the configured stop signal.
2. Stopping acceptance of new connections or tasks.
3. Completing or gracefully canceling in-flight requests.
4. Instructing child processes to stop and waiting for them to exit.
5. Closing network connections, flushing buffered writes, and releasing resources.
6. Exiting before the runtime timeout expires.

`SIGKILL` gives a process no opportunity to run handlers or finish those steps. Therefore, important data must be persisted safely during normal operation rather than relying on cleanup during forced termination.

## 5. Choosing an Appropriate PID 1

There are three common deployment patterns:

| Pattern | When suitable | Key responsibilities |
|---|---|---|
| Application runs directly as PID 1 | Container runs a single app that handles signals and children properly | App handles `SIGTERM`, cleanup, and `wait()` |
| Shell entrypoint then `exec` app | Short preparation step needed before running app | Script must end with `exec` so app replaces the shell |
| Minimal init like `tini` or `dumb-init` | App is not designed to act as init, or orphaned children need reaping | Init forwards signals and reaps orphaned children |

Docker provides `--init` to insert a minimal init as PID 1:

~~~sh
docker run --init --name my-app my-image
~~~

A minimal init such as `tini` forwards signals to the main application process and reaps adopted child processes. The application must still handle its own shutdown and manage subprocesses it creates. An init does not replace application logic for closing transactions, flushing buffers, or finishing in-flight requests.

If using Docker Compose, `init: true` enables an init for a service:

~~~yaml
services:
  app:
    image: my-image
    init: true
~~~

If a single container must run multiple long-lived services, use a process supervisor capable of monitoring, restarting, and stopping services in order. In container architectures, also consider separating independent services into separate containers so each has a straightforward lifecycle.

## 6. Configuration and Inspection Examples

An image running a Python application directly in exec form can be written as:

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
STOPSIGNAL SIGTERM
ENTRYPOINT ["python", "-m", "myapp"]
~~~

The application is PID 1 in the PID namespace. Upon receiving `SIGTERM`, it must execute an orderly shutdown. If it spawns child processes, it must manage and wait for them.

You can inspect the process tree inside a container using:

~~~sh
docker exec my-container ps -o pid,ppid,stat,comm -e
docker top my-container
~~~

The `PID` and `PPID` columns show each process's PID and parent PID in the observed namespace. The `STAT` column contains `Z` if a process is in the zombie state. When seeing many zombies with `PPID` equal to 1, check whether PID 1 is reaping child processes.

Test stopping a container with a generous timeout and check logs:

~~~sh
docker stop -t 30 my-container
docker logs my-container
docker inspect --format "{{.State.ExitCode}} {{.State.OOMKilled}}" my-container
~~~

Exit code 143 conventionally corresponds to a process exiting from `SIGTERM` (`128 + 15`); exit code 137 conventionally corresponds to `SIGKILL` (`128 + 9`). These are common conventions, not sole proof of cause. Exit code 137 can also occur when a process is killed by the system due to out-of-memory conditions. Check `OOMKilled`, logs, and runtime events before concluding.

## 7. Common Issues and Fixes

| Symptom | Possible cause | Resolution |
|---|---|---|
| Container stops only after timeout | PID 1 ignores default `SIGTERM` or lacks a signal handler | Register a stop-signal handler and verify shutdown logic |
| Application does not receive `SIGTERM` | A shell is PID 1 and does not forward signals | Use exec form or end entrypoint scripts with `exec` |
| Workers keep running during app shutdown | PID 1 catches signal but does not propagate to children | Track subprocesses, signal them, and wait for exit |
| Zombie count keeps rising | Parent does not call `wait()`/`waitpid()` | Fix reaping logic or use a minimal init to adopt and reap orphans |
| Data not flushed on container exit | App gets `SIGKILL` before cleanup finishes | Shorten shutdown, set appropriate timeouts, and persist safely during normal operation |

When investigating, check in order: identify which process is PID 1; confirm which signal the runtime sends; verify whether the application registers a handler; check whether shell wrappers use `exec`; then inspect child processes and zombie states. This narrows the issue down to signal reception, signal forwarding, or process reaping.

## 8. Key Takeaways

- PID 1 inside a container belongs to the container's PID namespace; its PID on the host may differ.
- PID 1 acts as the namespace's init and must handle stop signals as well as reap child processes.
- An orphaned process is still running and needs adoption; a zombie has exited but has not yet been reaped by its parent via `wait()`/`waitpid()`.
- Runtimes normally send stop signals to the main process. Signals do not automatically propagate to all descendants.
- Exec form makes the application the main process so it receives signals directly.
- `SIGTERM` allows orderly shutdown; `SIGKILL` forces termination without running cleanup handlers.
- A minimal init helps forward signals and reap orphans, yet applications must still clean up their own resources.

## 9. Self-Check

Try explaining these scenarios:

1. An application running as PID 1 does not register a `SIGTERM` handler. Why might `docker stop` wait until the timeout expires before terminating the container?
2. A parent process exits while its worker is still running. What kind of process does that worker become, and who can adopt it?
3. A child process has exited yet still appears in state `Z`. Which system calls reap it?
4. Why does `ENTRYPOINT ["python", "-m", "myapp"]` usually handle signals more cleanly than `ENTRYPOINT python -m myapp`?
5. If a container repeatedly exits with code 137, what additional information should you check before concluding the app timed out during shutdown?

A reliable container system requires a clear path from the runtime's stop signal to the application's handler, from that handler to child processes, and finally to `wait()` reaping exit statuses. When each step has clear ownership, containers stop quickly, free resources, and avoid leaving zombie processes behind.
