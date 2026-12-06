# Handling PID 1, Child Processes, and Zombie Processes

In the **Running Containers and Process Lifecycle Management** chapter, the `DEVOPS_CONTAINERIZATION_FUNDAMENTALS` module helps learners understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups, and practice building, distributing, and running images while managing networking, storage, resources, security, and deployment lifecycles. A container is normally tied to a single main process. How that process handles signals, spawns child processes, and reaps terminated processes directly affects container shutdown behavior, stability, and resource usage.

Inside a PID namespace, the first created process receives PID 1 and serves as the namespace's init process. This process carries important responsibilities when child processes terminate or become orphaned. If PID 1 fails to reap exited child processes, zombies can accumulate. If PID 1 fails to handle stop signals properly, the container may not shut down cleanly when the engine requests termination.

## 1. PID Namespaces and PID 1 Inside a Container

Linux uses PIDs (process identifiers) to identify processes within a process namespace. When a container runtime creates a new PID namespace, processes inside see an isolated process tree. The first process launched in that namespace gets PID 1, even though the exact same process holds a different PID when viewed from the host's PID namespace.

For example, a web server process may be PID 1 inside the container while holding PID 24871 on the host:

```text
Host PID namespace                     Container PID namespace
-----------------------                ---------------------------
systemd (PID 1)                        init namespace
  `- containerd-shim                   nginx (PID 1 in container)
       `- nginx (PID 24871)            worker (PID 7)
```

PID 1 in the container is not PID 1 on the host. It is the init process of its corresponding PID namespace. The runtime and kernel maintain PID mappings across namespaces, so the same process appears with different PIDs depending on perspective.

PID 1 has two often-overlooked responsibilities:

- **Child process lifecycle management:** reaping the exit status of terminated child processes via `wait()`, `waitpid()`, or equivalent APIs.
- **Stop signal handling:** receiving signals sent by the runtime, performing an orderly shutdown, and exiting the main process.

A simple application can run directly as PID 1 if it handles signals properly and spawns no child processes requiring reaping. Applications that spawn workers, subprocesses, or startup scripts launching multiple programs need explicit signal forwarding and child process reaping.

## 2. Parent and Child Process Lifecycle

A process can spawn a child process using `fork()` or an equivalent mechanism. The child executes the current program or replaces it with `execve()`, and can terminate by calling `exit()` or returning from `main()`.

When a child process terminates, the kernel retains its exit status and certain metadata so the parent process can read the result. The parent must call `wait()`, `waitpid()`, or `waitid()` to retrieve that status. Once complete, the kernel frees the remaining process table entry.

```mermaid
sequenceDiagram
    participant P as Parent process
    participant K as Linux kernel
    participant C as Child process
    P->>K: fork()
    K-->>P: Child PID
    K-->>C: Create child process
    C->>K: exit(status)
    K-->>K: Store exit status, transition child to zombie
    P->>K: waitpid(child_pid, ...)
    K-->>P: Return exit status
    K-->>K: Reap zombie entry
```

If the parent calls `wait()` before the child finishes, the parent can block until a child terminates. If the parent uses `waitpid()` with `WNOHANG`, the call returns immediately if no child is ready to be reaped. A parent managing multiple children must continue checking and reaping every terminated child process.

### Simple Example with `fork()` and `waitpid()`

The following C snippet illustrates a parent process spawning a child, waiting for it to finish, and reading its exit status:

```c
#include <stdio.h>
#include <stdlib.h>
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>

int main(void) {
    pid_t child = fork();

    if (child < 0) {
        perror("fork");
        return EXIT_FAILURE;
    }

    if (child == 0) {
        puts("child: doing work");
        _exit(7);
    }

    int status = 0;
    if (waitpid(child, &status, 0) < 0) {
        perror("waitpid");
        return EXIT_FAILURE;
    }

    if (WIFEXITED(status)) {
        printf("child exit code: %d\n", WEXITSTATUS(status));
    }

    return EXIT_SUCCESS;
}
```

Because the parent calls `waitpid()`, the child's status is reaped. In production programs, also handle cases where a child is terminated by a signal using `WIFSIGNALED()` and `WTERMSIG()`.

## 3. What Is a Zombie?

A **zombie** is a process that has terminated yet still occupies an entry in the process table because its parent has not reaped its exit status. On Linux, this state is typically shown as `Z` or marked `<defunct>` in process listing tools.

A zombie no longer executes code, is not scheduled on the CPU, and does not retain full working memory like a running process. However, the kernel still keeps a small entry containing its PID and exit metadata so the parent can call `wait()`. If too many zombies accumulate, they consume PIDs and process table entries, impairing the ability to spawn new processes.

Example:

```text
PID   PPID  STAT  COMMAND
1     0     S     app-init
24    1     Z     [worker] <defunct>
25    1     Z     [worker] <defunct>
26    1     Z     [worker] <defunct>
```

In this example, the workers have exited, yet PID 1 has not called `wait()` to reap their statuses. A zombie cannot be revived and cannot be killed further with `kill -9` because it has already exited. You must address the parent process responsible for reaping.

### Zombies vs. Hung Running Processes

A running process stuck on I/O or waiting for a resource has its own state, such as `D` (uninterruptible sleep) or `S` (interruptible sleep). A zombie has state `Z`: the process code has already finished, leaving only metadata awaiting reaping by its parent.

| State | General Meaning | How to Investigate |
| --- | --- | --- |
| `R` | Running or runnable | Inspect CPU usage and application behavior |
| `S` | Sleeping, interruptible | Check awaited events, sockets, or timers |
| `D` | Uninterruptible sleep in kernel operations | Investigate involved I/O or devices |
| `T` | Stopped or traced | Check signals and debuggers |
| `Z` | Terminated, awaiting reaping | Check PPID and the parent's `wait()` logic |

## 4. Orphan Processes and PID 1's Adoption Role

An **orphan process** is a process that continues running after its parent process has terminated. The kernel must reassign parent-child relationships so the orphan still has a parent capable of reaping its status when it eventually terminates.

In Linux, orphan processes are typically reparented to the init process of the governing PID namespace. If a process earlier in the process tree has registered as a child subreaper, that subreaper adopts orphaned descendants before they reach the namespace init. This mechanism is provided via `prctl(PR_SET_CHILD_SUBREAPER, ...)`.

```mermaid
flowchart TD
    A[PID 1 / namespace init] --> B[Parent process]
    B --> C[Child process]
    B --> D[Another child process]
    B -->|Parent exits| E[Orphan process]
    E -->|Reparented to| A
    E -->|After exiting| F[Zombie awaiting PID 1 wait]
    A -->|wait / waitpid| G[Reap status]
```

PID 1 of a PID namespace must be able to reap orphaned child processes reparented to it. If PID 1 simply launches an application and ignores child processes spawned by that application, zombies can accumulate as workers finish over time.

### Orphan Does Not Mean Zombie

An orphan is a process still running whose original parent has exited. A zombie is a process that has terminated and has not yet been reaped by its parent. A process can become an orphan first, then finish and become a zombie under its new parent until that new parent calls `wait()`.

| Concept | Process Still Running? | Current Parent | Action Needed |
| --- | --- | --- | --- |
| Orphan | Yes | Reassigned by the kernel to an appropriate subreaper or init | New parent tracks and reaps when the child exits |
| Zombie | No | Still has a parent needing to collect exit status | Parent calls `wait()` or equivalent API |

## 5. Why Does PID 1 in a Container Need Special Signal Handling?

Linux applies special rules to PID 1 of a PID namespace. PID 1 is the namespace's init and is responsible for keeping the namespace alive. For signals whose default action is process termination, the kernel does not treat PID 1 like an ordinary process in all cases; PID 1 generally must register explicit handlers for those signals. Signals such as `SIGKILL` and `SIGSTOP` still follow special rules, including being deliverable from a parent PID namespace with appropriate privileges.

This causes a common bug: an application runs directly as PID 1 without registering a handler for `SIGTERM`. When the container engine requests a stop, the process may fail to exit as operators expect. After the timeout expires, the engine sends `SIGKILL`, depriving the application of any chance to flush writes or close connections.

A well-behaved PID 1 should:

- Install handlers for stop signals the application should respond to—typically `SIGTERM` and possibly `SIGINT`.
- Notify or forward signals to child processes that need to shut down.
- Stop accepting new work, and finish or cancel in-flight work per application policy.
- Call `wait()`/`waitpid()` to reap exited child processes.
- Exit with an appropriate exit code after shutdown finishes.

## 6. How Does Docker Stop a Container?

In Docker, a container's main process is the process launched from the image configuration and run command. `docker stop` asks the engine to stop the container by sending a stop signal to the main process. By default, the signal is usually `SIGTERM`; a different signal can be set via `STOPSIGNAL` in the Dockerfile or a corresponding runtime flag. If the process does not terminate within the timeout period, the engine sends `SIGKILL`.

```mermaid
sequenceDiagram
    participant U as Operator
    participant D as Docker Engine
    participant P as PID 1 in container
    participant C as Child process
    U->>D: docker stop app
    D->>P: SIGTERM (stop signal)
    P->>C: Request worker shutdown
    C-->>P: Terminate
    P->>P: wait()/waitpid() reaps worker
    P-->>D: PID 1 exits
    D-->>U: Container stopped
    Note over D,P: If timeout expires, Docker sends SIGKILL
```

If PID 1 does not receive or forward signals, child processes can keep running until the engine forcefully terminates the container, losing the opportunity for an orderly shutdown. Applications should handle signals cleanly and stop workers before the main process exits.

## 7. Common Mistake: A Shell Becomes PID 1 Instead of the Application

A Dockerfile can use shell form or exec form for `CMD` and `ENTRYPOINT`. These two forms produce different process trees.

### Shell Form

```dockerfile
CMD my-server --port 8080
```

Shell form is typically executed via `/bin/sh -c`. The shell can become PID 1 and run `my-server` as a child process. If the shell fails to forward signals or wait properly on child processes, `docker stop` may not shut down the application as expected.

### Exec Form

```dockerfile
CMD ["my-server", "--port", "8080"]
```

Exec form instructs the runtime to execute the specified program directly without inserting an intermediate shell. The application then becomes PID 1 and receives stop signals directly. The application must still install signal handlers and reap child processes if it spawns workers or subprocesses.

### Entrypoint Scripts Must Use `exec`

If a script is needed to prepare configuration before running the application, replace the shell with the application process using `exec`:

```sh
#!/bin/sh
set -eu

echo "Preparing application configuration..."

# Perform required preparation steps here.

exec "$@"
```

Dockerfile:

```dockerfile
COPY docker-entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/docker-entrypoint.sh

ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
CMD ["my-server", "--port", "8080"]
```

`exec "$@"` replaces the shell with the application, so the application receives signals directly as PID 1. If a script launches multiple background processes, it must explicitly track PIDs, forward signals, and wait on each process; calling `exec` only on the last process does not automatically solve all multi-process cases.

## 8. Using a Minimal Init with Docker `--init`

If an application spawns multiple child processes or is not designed to act as PID 1, a minimal init process can be used. This init acts as PID 1, runs the application as a child process, forwards signals, and reaps terminated child processes.

Docker supports the `--init` flag:

```bash
docker run -d \
  --name worker-app \
  --init \
  my-worker-image:1.0
```

With Docker Compose:

```yaml
services:
  worker:
    image: my-worker-image:1.0
    init: true
```

Docker uses a minimal init (typically `docker-init`, based on Tini) as PID 1. The application runs beneath the init. The init forwards appropriate signals and reaps orphaned child processes to prevent zombie accumulation.

### When Should You Use `--init`?

- The application or runtime spawns child processes and does not reap all exited children itself.
- The container runs scripts or programs needing worker subprocess management.
- A minimal init layer is needed to forward signals and handle orphan processes.

If an application is a single process that handles signals itself and spawns no child processes, an extra init may be unnecessary. Avoid adding a management layer without understanding its impact; verify whether the application spawns child processes and test actual shutdown behavior.

### A Minimal Init Does Not Replace a Full Process Supervisor

An init like Tini focuses on PID 1 responsibilities, signal forwarding, and child reaping. It does not supervise, auto-restart, or manage complex multi-service configurations like a full process supervisor. If a container genuinely must run multiple independent daemons, choose an appropriate supervisor or consider splitting services into separate containers.

## 9. Reaping Child Processes Directly in the Application

An application serving as PID 1 can manage child processes itself. Upon receiving `SIGCHLD`, the parent should check for exited children and call `waitpid()` until no children remain waiting to be reaped.

Condensed C example of non-blocking reaping logic:

```c
#include <errno.h>
#include <sys/types.h>
#include <sys/wait.h>

static void reap_children(void) {
    int saved_errno = errno;
    while (waitpid(-1, 0, WNOHANG) > 0) {
        /* Reap all exited children. */
    }
    errno = saved_errno;
}
```

In a complete program, register `SIGCHLD` handling with `sigaction()` or integrate into an appropriate event loop. If calling `waitpid()` inside a signal handler, keep the handler minimal, use async-signal-safe functions only, and save/restore `errno`. Another option is handling signals via `signalfd` or a process management loop suited to the application's architecture.

`waitpid(-1, ..., WNOHANG)` checks all child processes with pending status. The loop must drain until no child remains ready to be reaped, because multiple children can exit almost simultaneously and `SIGCHLD` signals can coalesce.

## 10. How to Observe PID 1, Orphans, and Zombies

### Viewing the Process Tree on the Host

```bash
ps -eo pid,ppid,stat,comm,args --forest
```

Columns to watch:

- `PID`: PID from the perspective of the system running the command.
- `PPID`: PID of the parent process.
- `STAT`: process state; `Z` indicates a zombie.
- `COMMAND` or `ARGS`: process name and arguments.

### Viewing Processes Inside a Container

```bash
docker top worker-app
docker exec worker-app ps -o pid,ppid,stat,comm
```

`docker top` shows container processes from the daemon host's perspective. Running `ps` inside the container shows PIDs within the container's PID namespace; minimal images may lack `ps`, in which case use appropriate diagnostic tools or inspect `/proc`.

### Checking a Specific PID's Status

```bash
cat /proc/<pid>/status
```

The `State` field shows the current state. For a zombie, you may see `Z (zombie)`. `PPid` identifies the parent process to investigate. Correlate PIDs within the matching namespace; host PIDs and container PIDs differ.

### Identifying Zombies with `ps`

```bash
ps -eo pid,ppid,stat,etime,cmd | awk '$3 ~ /^Z/ { print }'
```

If this prints nothing, no zombies exist at that moment within the visible PID namespace. Empty output does not prove the application never leaks zombies; observe under load or as workers finish.

## 11. Diagnosing and Resolving Zombie Accumulation

When you spot zombies, do not attempt to send `SIGKILL` directly to them. Those processes have already exited, so signals cannot terminate them again. Locate the parent process and determine why it fails to reap its children.

Investigation workflow:

1. List zombies and record their PID, PPID, and command.
2. Identify the parent process for each zombie.
3. Inspect logs and subprocess creation logic of the parent process.
4. Verify whether the parent calls `wait()`, `waitpid()`, or an equivalent subprocess management library.
5. Check whether PID 1 is a shell wrapper or a custom init script.
6. Fix the application to reap children, or add an appropriate minimal init.
7. Redeploy the container via the release workflow and verify zombie counts stop growing.

If zombies are direct children of PID 1 and PID 1 does not reap them, fix PID 1 or replace it with a minimal init. If zombies have another living parent, fix that parent. Once that parent exits, zombies are reparented per namespace rules; the new init or subreaper must reap their status.

Long-lived zombies do not necessarily spike CPU, yet large numbers consume PIDs and can cause new process creation to fail. A `pids.max` limit in cgroups can make process exhaustion surface sooner, although cgroups does not reap zombies automatically.

## 12. Practical Example: Comparing Containers With and Without Init

Suppose `my-worker-image:1.0` runs a parent process capable of spawning subprocesses. You can test both configurations in a lab environment:

**Without extra init:**

```bash
docker run -d --name worker-no-init my-worker-image:1.0
docker top worker-no-init
docker stop worker-no-init
```

**With extra init enabled:**

```bash
docker run -d --name worker-with-init --init my-worker-image:1.0
docker top worker-with-init
docker stop worker-with-init
```

Observe the process tree and application logs when the worker terminates. With `--init`, the minimal init process appears as PID 1 inside the container while the application becomes its child process. Verify whether the application receives stop signals, whether workers exit, and whether zombies are reaped.

To evaluate shutdown, let the application process a task with a known duration, then run `docker stop`. Record stop duration, connection-closing logs, and exit code. Do not rely solely on container status `Exited`; confirm the application completed all required shutdown steps.

After the lab, clean up containers:

```bash
docker rm -f worker-no-init worker-with-init
```

## 13. Common Misconceptions

**"PID 1 inside a container is the host's PID 1."** Container PID 1 is the init inside its isolated PID namespace. The same process holds a different PID when viewed from the host.

**"Orphan and zombie are the same state."** An orphan is still running after its original parent exited. A zombie has exited and is waiting for its parent to reap its status.

**"You can remove zombies with `kill -9`."** Zombies have already exited and cannot be killed again. You must fix the parent process to call `wait()` or allow zombies to be reparented to a reaping init/subreaper.

**"The kernel immediately cleans up all zombies automatically."** The kernel retains exit status until the parent calls `wait`. The namespace init is responsible for reaping orphaned processes reparented to it.

**"An application running as PID 1 always receives and handles SIGTERM like a normal process."** PID 1 has special signal semantics. Applications need explicit signal handlers and orderly shutdown logic.

**"Using exec form solves all PID 1 problems."** Exec form removes the intermediate shell so the application receives signals directly. The application still must handle signals and reap any child processes it spawns.

**"Enabling `--init` gives you a full supervisor."** A minimal init focuses on signal forwarding and child reaping. It does not replace multi-service monitoring or application supervision logic.

## Conclusion

PID 1 in a PID namespace serves as the container's init and plays a critical role in handling signals, adopting orphans, and reaping exited child processes. Zombies appear when a child process exits yet its parent has not collected its status via `wait()` or an equivalent API. Orphans are processes still running after their original parent exits and are reparented to an appropriate subreaper or init.

For reliable container shutdowns, run applications using exec form or an entrypoint script with `exec`, register stop-signal handlers, forward signals to workers, and reap all child processes. When an application cannot fulfill PID 1 duties itself, Docker `--init` or Compose `init: true` provides a minimal init to handle signals and zombies. Inspecting PIDs, PPIDs, and `Z` states helps pinpoint the parent process that needs fixing and prevents zombie accumulation in long-running environments.
