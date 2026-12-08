# Zombies, Orphan Processes, and Process Manager Responsibilities

## 1. Why Must Terminated Processes Be Managed?

A process can create a child process, wait for it to finish, and then continue its work. However, the parent process and child process do not necessarily terminate at the same time. The child process may terminate before the parent collects its result; conversely, the parent may exit while the child is still running.

Two common situations in Unix-like operating systems:

- **Zombie process**: a child process has terminated, but the parent process has not yet collected its termination status via a wait operation.
- **Orphan process**: the parent process terminates while the child process still exists. The kernel transfers management of the parent-child relationship to an appropriate adopting process.

The two concepts describe different states. A zombie has already terminated and only leaves behind status awaiting collection; an orphan can still be running normally. An orphaned process may also later terminate and become a zombie under its adopting process if that process fails to collect its termination status.

This topic belongs to the Processes chapter of Computer Science System Foundations. It connects process lifecycle, the process table, signals, system calls, PID 1, service supervisors, and container operations.

## 2. Process Lifecycle and Parent-Child Relationships

When a process calls `fork()` on Unix, the kernel creates a child process. The two processes have distinct PIDs and a parent-child relationship. The child process can execute a different program via `exec()`, and then terminate via `exit()` or due to a signal.

A generalized lifecycle:

~~~mermaid
flowchart TD
    A["Child is created"] --> B{"Which process terminates first?"}
    B -->|"Child terminates first"| C["Child has exited"]
    C --> D{"Has parent waited yet?"}
    D -->|"Already waited"| E["Reaped: record reclaimed"]
    D -->|"Not yet waited"| F["Zombie: keeps exit status and PID"]
    F --> G["Parent or adopter calls wait"]
    G --> E
    B -->|"Parent terminates first"| H["Kernel reparents child"]
    H --> I["Child continues running under new parent"]
    I --> C
~~~

The diagram shows two independent axes:

- Execution state indicates whether the process is running, ready, blocked, or terminated.
- Parent-child relationship indicates which process is responsible for collecting the child's termination status.

Orphan is not a CPU state like Ready or Blocked. It describes a process that no longer has its original parent. Zombie is a terminated state waiting to be reaped.

## 3. What Is a Zombie Process?

When a child process terminates, the kernel releases most of its execution resources, such as its address space, memory mappings, and active resources. However, the kernel keeps a small record containing the information needed for the parent process to collect:

- PID of the child process.
- Termination status or information about the signal that stopped the process.
- Exit status.
- Certain required statistics and accounting information.

In Linux, this record is typically shown as state `Z` or `defunct` in process inspection tools. A zombie process is no longer selected by the scheduler to run and executes no further instructions.

The kernel retains this information because the parent may need to know whether the child succeeded or failed. If every trace were erased immediately, the parent could not retrieve the exit code with `wait()` or `waitpid()`.

### 3.1. When Does a Process Become a Zombie?

Example:

~~~text
Parent                         Child
  |                              |
  |----------- fork ------------>|
  |                              |
  |                         executes work
  |                              |
  |                         exit(7)
  |                              |
  |                         terminated
  |                              |
  |<------- no wait yet ---------|
  |
  |  Kernel retains PID and exit status
  |  Child appears in zombie state
  |
  |----------- wait ------------>|
  |<------- status = 7 ----------|
  |
  |  Kernel reclaims zombie record
~~~

A zombie exists from the time the child terminates until a process authorized to collect its status invokes an appropriate wait operation. If the parent is already waiting via `wait()` when the child exits, the zombie may exist only very briefly or not be easily observed.

### 3.2. A Zombie Is Not a Background Running Process

A zombie:

- Executes no instructions.
- Consumes no CPU like a runnable process.
- Does not hold the full memory and file descriptors of a running process.
- Still occupies an identification entry in the process management table and a PID until reaped.

Therefore, a single zombie typically causes no noticeable CPU load. However, a large number of zombies can consume PIDs and process management entries, making it difficult for the system to create new processes.

## 4. Why Must Zombies Be Reaped?

The kernel cannot arbitrarily discard a child process's exit code as soon as it terminates because the parent may need that information. Collection responsibility normally belongs to the parent or the process assigned adoption authority by the kernel after the parent exits.

If the parent does not call `wait()` and does not enable automatic child status reclamation such as `SA_NOCLDWAIT`:

1. The child terminates and becomes a zombie.
2. The kernel retains the PID and termination status.
3. The zombie continues to exist while the parent remains alive and has not reaped it.
4. Many accumulated zombies can exhaust the PID space or process count limits.

This is a lifecycle management bug, not evidence that the kernel cannot terminate the process. The child has already terminated; the application simply has not completed the status collection protocol.

### 4.1. Zombies and Resource Leaks

Zombies typically retain fewer resources than running processes, yet a program that creates thousands of child processes without reaping them can still exhaust PIDs. This can cause `fork()` or new process creation calls to fail with errors such as `EAGAIN` when hitting system limits or resource limits.

Do not confuse zombies with:

- Processes stuck in uninterruptible sleep (`D` in Linux).
- Processes waiting for I/O.
- Background processes that lost their terminal.
- Still-active orphan processes.

These states have different causes and remedies.

## 5. Parent Process Responsibility: `wait` and `waitpid`

In Unix/POSIX, the parent process collects a child's termination status using system calls such as:

- `wait()`: waits for a child process to terminate and collects the status of a matching child.
- `waitpid()`: selects a specific child PID or process group, and can use non-blocking options.
- `waitid()`: provides process selection and more detailed status information on supported platforms.

When a wait call succeeds in reaping a terminated child process, the kernel can delete the zombie record and release the PID for reuse.

### 5.1. Collecting the Exit Code

Simple C example:

~~~c
#include <sys/types.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    pid_t pid = fork();

    if (pid < 0) {
        perror("fork");
        return 1;
    }

    if (pid == 0) {
        /* Child process */
        _exit(7);
    }

    /* Parent process */
    int status;
    if (waitpid(pid, &status, 0) < 0) {
        perror("waitpid");
        return 1;
    }

    if (WIFEXITED(status)) {
        printf("Child exit code: %d\n", WEXITSTATUS(status));
    } else if (WIFSIGNALED(status)) {
        printf("Child terminated by signal: %d\n", WTERMSIG(status));
    }

    return 0;
}
~~~

`waitpid(pid, &status, 0)` waits for the child process with the selected PID. Upon success, the parent reads the status using macros such as `WIFEXITED`, `WEXITSTATUS`, `WIFSIGNALED`, and `WTERMSIG`.

The example uses `_exit()` in the child process to exit directly without re-flushing C library buffers copied from the parent after `fork()`. In real programs, choose `exit()` or `_exit()` depending on whether the child needs to perform runtime cleanup.

### 5.2. `wait` Does Not Mean Killing the Child Process

`wait()` and `waitpid()` collect the status of a child process that has already terminated. They do not themselves send a signal to stop a running child process.

If the parent wants to request a child to terminate, it can use a separate control protocol, such as sending `SIGTERM`, waiting for a period, and then considering `SIGKILL` if the child does not stop. After the child actually terminates, the parent still needs to collect its status via wait.

## 6. Non-Blocking Reaping and Handling Multiple Child Processes

A server or worker may create multiple child processes. If it calls `waitpid(child_pid, ..., 0)` for each child sequentially, the parent may block waiting on a slow child while other children have already terminated and are becoming zombies.

With `WNOHANG`, `waitpid()` can return immediately if no matching child process has terminated yet:

~~~c
#include <errno.h>

int status;
pid_t pid;

for (;;) {
    pid = waitpid(-1, &status, WNOHANG);

    if (pid > 0) {
        /* Reaped a child process */
        handle_child_status(pid, status);
        continue;
    }

    if (pid == 0) {
        /* Children exist, but none are ready to be reaped */
        break;
    }

    if (errno == EINTR) {
        /* Interrupted by signal, retry */
        continue;
    }

    if (errno == ECHILD) {
        /* No matching child processes remain */
        break;
    }

    /* Other error */
    handle_wait_error(errno);
    break;
}
~~~

This snippet is a handling pattern; a complete program must include `errno.h`, define the handler functions, and integrate with an event loop or signal mechanism.

With `WNOHANG`, a positive result is the PID of the child just reaped; `0` means matching children exist but none have status ready to collect immediately; `-1` reports an error such as `EINTR` or `ECHILD`. When using other options such as `WUNTRACED` or `WCONTINUED`, wait can also report stopped or continued statuses, not only termination.

`waitpid(-1, ...)` selects any child process of the calling process. The loop continues reaping until no terminated children remain immediately reapable. This approach avoids leaving multiple zombies behind when several children exit close together.

### 6.1. `SIGCHLD`

On Unix, the kernel normally sends the `SIGCHLD` signal to the parent when a child process changes state, including termination. The parent can use this signal to know it should call `waitpid()` and collect status.

A minimal handler can set a flag or wake an event loop. Reaping is typically performed by repeatedly calling `waitpid(-1, ..., WNOHANG)` until no terminated children remain.

Do not assume each terminated child process corresponds to exactly one invocation of the handler. Standard signals can coalesce, so a single notification may represent multiple state changes. Therefore, upon receiving `SIGCHLD`, the parent should reap all waiting children, not just one.

### 6.2. Safety Inside Signal Handlers

Signal handlers execute in an asynchronous context. You should not call arbitrary library functions, allocate memory, perform complex logging, or operate on ordinary mutexes inside a handler because doing so can cause deadlocks or unsafe behavior.

A common pattern:

1. The handler only sets a `volatile sig_atomic_t` flag or writes one byte into a self-pipe using an async-signal-safe operation.
2. The event loop detects that child status changed.
3. The event loop calls `waitpid()` and processes results in normal execution context.

On Linux, programs can use `signalfd` or integrate signals with `epoll` according to an appropriate design. Whichever approach is chosen, you must still handle the possibility of multiple children exiting before the event loop reaps them.

### 6.3. `SA_NOCLDWAIT` and `SIG_IGN`

Some Unix systems provide options for the kernel to automatically reclaim child status when a child terminates, such as `SA_NOCLDWAIT`. Some platforms also define automatic reaping behavior when setting the disposition of `SIGCHLD` to `SIG_IGN`.

Details vary across operating systems and standards. If an application needs exit codes or termination reasons, do not enable automatic reaping modes that discard the ability to collect that information. Read the platform documentation before using them.

## 7. What Is an Orphan Process?

An orphan process arises when the parent process exits while the child process still exists. A child is not automatically terminated simply because its parent exited.

The kernel must maintain a valid parent relationship to:

- Deliver child termination notifications to a process capable of reaping.
- Allow a supervising process to recognize and reclaim terminated child processes.
- Maintain consistent process information when the parent disappears.

Therefore, the kernel **reparents** the child process: changing its parent relationship to a suitable adopting process. On many Unix systems, the default adopter is the init process at PID 1 in the corresponding PID namespace; on Linux, a process registered as a child subreaper can also be chosen ahead of PID 1.

### 7.1. An Orphan Can Continue Running

Example:

~~~text
Parent
  |
  | fork()
  v
Child --------------------> continues running
  ^
  |
Parent exit()
  |
  v
Kernel reparents Child
  |
  v
Init or subreaper adopts
~~~

The child process can continue doing work, reading/writing files, communicating over the network, or waiting for events. It merely loses its relationship with its original parent and is attached to a new parent.

Orphan does not mean zombie:

| Characteristic | Orphan | Zombie |
|---|---|---|
| Is the process still executing? | May still be running or waiting | No |
| Has it called exit? | Not necessarily | Already terminated |
| Must it be reaped via wait? | When it terminates | Currently waiting to be reaped |
| Parent relationship | Transferred to an adopting parent | Parent is responsible for collecting status |

### 7.2. An Orphan Can Later Become a Zombie

If an orphaned process continues running and then exits, the kernel retains its exit status for the adopting process. If `init` or the subreaper fails to call `wait` properly, this process can also become a zombie.

This shows that reparenting does not solve everything automatically. It transfers collection responsibility to another supervising process; that process must also execute the wait protocol properly.

## 8. Reparenting: How the Kernel Transfers Responsibility

When a parent exits, the kernel finds a suitable adopting process within the PID namespace and operating system rules. On Linux, the nearest ancestor process with the child subreaper attribute in the process tree can be chosen; if none exists, the init process of the PID namespace adopts it.

When the child later exits:

1. The kernel records the child's termination status.
2. The kernel notifies the new parent according to OS mechanisms.
3. The new parent can call `wait()` or `waitpid()` to reap it.
4. Upon successful reaping, the zombie record and PID are released.

Reparenting is performed by the kernel. Applications cannot arbitrarily alter a process's PPID by assigning a variable; parent-child is a kernel-managed relationship.

### 8.1. PID 1 and `init`

In traditional Unix systems, the `init` process is the first user-space process and has PID 1. It initializes system services and adopts orphaned processes per OS mechanisms.

On popular Linux distributions, `systemd` commonly serves as the system init. Other systems may use different init implementations. The key role here is having a process that lives long enough to accept and reap orphaned child processes.

PID 1 has special meaning in the kernel. It is not merely a user-space program named "init"; it is the root of the process tree in the PID namespace and is responsible for managing processes handed over to it.

### 8.2. Child Subreaper on Linux

A process can register itself as a **child subreaper** via `prctl(PR_SET_CHILD_SUBREAPER, 1)`. When a descendant process is orphaned because its direct parent exits, the kernel can transfer it to the nearest subreaper rather than routing it straight to PID 1.

Subreapers are useful for:

- Supervisors running multiple child or grandchild processes.
- Runtimes managing multi-level workloads.
- Container inits that must reap indirectly created child processes.

A subreaper does not automatically reap every running process. It becomes the parent of reparented processes; when those processes terminate, it must call `wait` to collect their status.

## 9. Who Is Responsible? Distinguishing Kernel, Parent, and Service Manager

The term "process manager" can refer to several components. Roles must be distinguished to avoid thinking the scheduler automatically cleans up every zombie.

### 9.1. Kernel: Managing Process State and Relationships

The kernel is responsible for:

- Assigning PIDs and maintaining process management structures.
- Executing `fork`, `exec`, `exit`, and state transitions.
- Releasing most resources when a process terminates.
- Retaining termination info until reaped.
- Delivering status signals such as `SIGCHLD` per platform rules.
- Reparenting child processes when a parent exits.
- Executing wait system calls and reclaiming zombie records.

The kernel provides the mechanisms and guarantees consistency of process relationships. It does not know how the application wants to handle a child's exit code in business logic.

### 9.2. Parent Process: Reaping Direct Child Processes

A program that creates child processes is responsible for designing their lifecycle:

- Call `wait` when children terminate.
- Handle exit codes or terminating signals.
- Reap all children if multiple terminate simultaneously.
- Avoid letting `SIGCHLD` handlers miss events.
- Decide retry, restart, or error-reporting policies based on child status.

If the parent exits first, responsibility for reaping orphaned descendants transfers to a subreaper or `init` under OS rules.

### 9.3. Init and Service Supervisor: Monitoring Long-Lived Processes

A **service manager** or **process supervisor** such as systemd, runit, s6, or supervisord can start, monitor, restart, and stop services. It can also reap child processes assigned to it.

Typical responsibilities include:

- Launching services per configuration and dependency order.
- Tracking PIDs, exit statuses, and signals.
- Reaping terminated child processes.
- Restarting services according to policy.
- Stopping process groups when a service is stopped.
- Recording logs and operational status.

A service manager does not replace the kernel scheduler. The scheduler decides which process or thread is assigned the CPU; the service manager manages service lifecycles and policies.

| Component | Primary responsibility | Automatically reaps all zombies in the system? |
|---|---|---|
| Kernel | Manages processes, PIDs, `exit`, `wait`, and reparenting | Only when a parent/subreaper/init calls `wait` or auto-reap is enabled |
| Parent process | Collects status of direct children | Responsible for children it created |
| Init/subreaper | Adopts orphan processes and reaps them when they exit | Within the scope of processes reparented to it |
| Service supervisor | Monitors services and workload processes | According to configuration and management scope |
| CPU scheduler | Schedules runnable processes/threads onto CPUs | No; zombies are no longer runnable |

## 10. Why Do Containers Need an Init Process?

Linux containers typically run inside their own PID namespace. The first process started in that namespace sees PID 1 inside the container, even though its PID on the host may differ.

PID 1 in a container has special roles:

- Receiving orphaned child processes inside the PID namespace.
- Collecting status of terminated child processes.
- Forwarding stop signals to the workload.
- Helping the container shut down cleanly once child processes have been handled.

If the main application in a container creates child processes without waiting, zombies can accumulate in the namespace. If the main application exits, remaining processes can be handed over to PID 1 of the namespace; if PID 1 does not handle them, the container may retain zombie processes or fail to stop as expected.

### 10.1. Tiny Init Such as `tini` or `dumb-init`

Small utilities such as `tini` or `dumb-init` are commonly used as the init process in containers. They run the main application as a child process, forward signals appropriately, and reap terminated child processes.

~~~text
Container PID namespace

PID 1: tini / dumb-init
  |
  +---- PID 2: main application
  |        |
  |        +---- worker process
  |        +---- helper process
  |
  +---- adopts orphaned processes
  +---- waits to reap terminated processes
~~~

A tiny init is especially helpful when an application is not designed to act as PID 1 or does not itself reap all indirect child processes. Using a tiny init does not fix every lifecycle bug inside the application; the parent should still wait for its own direct children.

### 10.2. PID Namespaces and Host PIDs

PIDs are local to a namespace. A process can have PID 1 inside a container while having a different PID when viewed from the host. When diagnosing, determine which namespace's process list you are viewing.

A process may appear as a zombie inside a container and can also be observed from the host with its corresponding PID in the outer namespace. Never assume container PIDs always match host PIDs.

## 11. Daemons and the Double-Fork Technique

In traditional Unix, a daemon is a background process, typically detached from a controlling terminal. A classic technique to daemonize is:

1. Fork a first time.
2. Have the original parent exit so the child is reparented.
3. Have the child call `setsid()` to create a new session and detach from the controlling terminal.
4. Fork a second time so the daemon cannot be a session leader and accidentally acquire a controlling terminal.
5. Close or redirect unnecessary file descriptors.

Double-fork relies on reparenting and Unix terminal management history. It is not the only way or always necessary in modern systems.

Today, service managers like systemd normally launch and monitor services directly. A service can run in the foreground under supervisor management rather than daemonizing itself. This lets the manager track PIDs, reap status, send signals, and manage logs more accurately.

If a program self-daemonizes while the service manager expects to monitor a foreground process, the manager can lose track of the actual process or apply restart policies incorrectly. Follow the launch style configured by the service manager.

## 12. Diagnosing Zombies and Orphans on Linux

Command-line tools help inspect process states:

~~~bash
ps -eo pid,ppid,stat,etime,cmd
~~~

Commonly used fields:

- `PID`: process identifier in the observed PID namespace.
- `PPID`: PID of the current parent.
- `STAT`: state; `Z` denotes zombie.
- `ETIME`: elapsed time since the process was created.
- `CMD`: command name or command line.

Filtering zombies:

~~~bash
ps -eo pid,ppid,stat,cmd | awk '$3 ~ /^Z/ { print }'
~~~

Inspecting one PID:

~~~bash
ps -o pid,ppid,stat,cmd -p 1234
~~~

### 12.1. Investigation Procedure

1. Identify the zombie PID and its current PPID.
2. Check whether the parent still exists.
3. Identify which program spawned the child and whether it calls `wait`.
4. Check how the program handles `SIGCHLD` and multiple children terminating concurrently.
5. If the process was reparented, identify the `init` or subreaper that adopted it.
6. Check logs and service manager policies if the workload is managed as a service.
7. Fix the parent or supervisor to reap children properly; then verify zombie counts stop growing.

### 12.2. Should You Kill a Zombie?

You cannot terminate a zombie by sending `SIGKILL` as with a running process, because the zombie has already terminated. Sending a signal to a zombie PID does not address why the record still exists.

The remedy is to have the parent collect status via `wait`. If the parent is buggy or cannot be fixed directly, you may need to restart the parent/service per operational procedures; when the parent exits, the kernel reparents the zombie and the adopting process can reap it.

Do not indiscriminately kill a parent process on a running system. The parent may manage multiple workloads; stopping it can orphan other child processes or disrupt services. Verify the right service and restart policy before intervening.

## 13. Windows Manages Terminated Processes Differently from Unix

The concepts of zombies and `wait()` are tied to the Unix/POSIX process model. Windows uses a kernel object and handle model, so it has no equivalent zombie state in the same sense.

When a Windows process terminates:

- The kernel sets the process object to the signaled state.
- Threads and most execution resources are freed.
- Another process holding a valid handle can wait via `WaitForSingleObject()` or equivalent APIs.
- The process object is freed once associated references/handles are closed and no required references remain.

A parent process can hold the process handle returned by `CreateProcess()`, wait for the child to exit, and then call `CloseHandle()` to release the handle. Failing to close handles leaks handles and keeps the process object alive longer than necessary.

Windows does not use a rule that reparents orphans to PID 1 like Unix. Parent-child relationships and lifecycle management are expressed via process handles, process IDs, and mechanisms like Job Objects. To ensure processes belonging to a workload terminate together, an application can use a Job Object with an appropriate policy.

| Aspect | Unix/POSIX | Windows |
|---|---|---|
| Collecting termination | `wait`, `waitpid`, `waitid` | Wait on process handle, read exit code |
| Zombie state | Yes, when child terminated but not yet reaped | No equivalent zombie state |
| Orphan relationship | Kernel reparents to subreaper/init per platform | Does not apply Unix PID 1 reparenting model |
| Record reclamation | `wait` or supported auto-reap mechanism | Close relevant handles/references |
| Process group management | Process group, session, supervisor | Job Object and process management mechanisms |

Do not mechanically apply Linux `waitpid()` advice to Windows. Use the proper APIs and lifecycle model of the target operating system.

## 14. Programming Mistakes That Commonly Create Zombies

### 14.1. Spawning Children and Never Waiting

The parent calls `fork()` repeatedly without calling `wait()` or `waitpid()`. When children exit, zombies accumulate.

**Fix:** define where each child is owned and guarantee a status collection path, including during parent error handling or shutdown.

### 14.2. Reaping Only One Child After `SIGCHLD`

Multiple children can exit close together while `SIGCHLD` coalesces. If the handler calls `wait` only once, the remaining children can stay zombies.

**Fix:** after receiving the signal, loop `waitpid(-1, ..., WNOHANG)` until no terminated children remain to reap.

### 14.3. Waiting on the Wrong PID and Missing Other Children

The parent waits on one specific child for a long time while other children have exited. If an application manages multiple children, its wait strategy must fit its concurrency model.

**Fix:** use an event loop, `WNOHANG`, or a child-management worker to reap all completion statuses the application owns.

### 14.4. Calling `wait` in an Unsafe Signal Handler

The handler invokes non-async-signal-safe library functions, uses mutexes, or allocates memory, causing deadlocks or hard-to-reproduce bugs.

**Fix:** have the handler only mark an event or wake the event loop; run complex logic in normal execution context.

### 14.5. Assuming Orphans Will Exit on Their Own

The parent exits and the program assumes children also stop. On Unix, children normally keep running and are reparented.

**Fix:** design clear shutdown signals, timeouts, and workload stop policies. To manage multiple processes as a unit, use an appropriate process group, session, cgroup, or service manager.

### 14.6. Running a Container PID 1 That Cannot Reap Children

An application runs directly as PID 1 without handling terminated children. Zombies accumulate in the PID namespace and can cause container process creation failures.

**Fix:** have the application handle `wait` properly itself, or run under a tiny init capable of reaping and signal forwarding.

## 15. Designing Child Process Shutdown and Supervision

A program managing multiple children should follow an orderly shutdown procedure:

1. Stop accepting new work.
2. Send a signal requesting children to stop gracefully, typically `SIGTERM` on Unix.
3. Wait for children for a defined timeout period.
4. Reap children that exit while waiting.
5. For children that do not stop after the deadline, apply a forced policy such as `SIGKILL` if appropriate.
6. Continue waiting until terminated children are reaped.
7. Close remaining pipes, sockets, and monitoring resources.

Generalized diagram:

~~~mermaid
flowchart TD
    A["Begin shutdown"] --> B["Stop accepting new work"]
    B --> C["Send graceful stop request"]
    C --> D["Wait and reap children"]
    D --> E{"Any children still running?"}
    E -->|No| G["Close resources and exit"]
    E -->|Yes, before deadline| D
    E -->|Yes, deadline expired| F["Apply force-stop policy"]
    F --> D
~~~

This procedure prevents the parent from leaving zombies behind and gives children a chance to finish cleanup. If an application simply calls `SIGKILL` and exits immediately, children can become orphans and stopping them depends on external management policies.

### 15.1. Do Not Confuse Restarting with Reaping

A service manager can restart a service when the main process exits. Yet service restart policies and reaping child status are two related but distinct concerns:

- Reaping frees the terminated process record.
- Restarting creates a new process according to monitoring policy.

A supervisor may do both, but restart configuration does not replace proper child process management inside the application or init.

## 16. Self-Check

1. How does a zombie process differ from an orphan process?
2. Why does the kernel retain the PID and exit status after a child terminates?
3. Does a zombie consume CPU? What information does it still retain?
4. What problem do `wait()` and `waitpid()` solve?
5. Why is `waitpid(-1, ..., WNOHANG)` commonly called in a loop after `SIGCHLD`?
6. Does `SIGCHLD` guarantee that each terminated child produces exactly one handler invocation?
7. Why should you not call arbitrary library functions inside a signal handler?
8. When a parent exits before its child, how does the kernel handle the parent-child relationship?
9. What roles do PID 1 and a child subreaper play?
10. Why do containers often need a tiny init process?
11. How does a service manager differ from the CPU scheduler?
12. Can you kill a zombie to remove it? Why or why not?
13. How does Windows free a process object differently from Unix?
14. Why does shutdown need both sending stop signals and reaping child status?

**Answer hints:** A zombie has terminated without being waited on; an orphan survives after parent exit and is reparented; the kernel keeps PID/status so the parent can reap it; a zombie uses no CPU but retains a process record; `wait` collects status; `SIGCHLD` can coalesce so all exited children must be drained; signal handlers must stay async-signal-safe; the kernel reparents to a subreaper or init; PID 1 in a namespace adopts orphans; a container init reaps children and forwards signals; the scheduler allocates CPU while a service manager manages service lifecycles; a zombie has already exited so the parent/init must wait on it rather than killing it like a live process; Windows uses process handles and process objects; shutdown must stop workloads and reap terminated processes.

## 17. Conclusion

Zombies and orphans describe two distinct issues in the process lifecycle. A zombie is a child process that has terminated yet its status has not been reaped by its parent or adopting process; an orphan is a process still alive after its parent exited and reparented by the kernel to an appropriate subreaper or init. The kernel manages PIDs, states, and reparenting, while the parent is responsible for calling `wait` to reap direct children. Init, child subreapers, and service supervisors assume responsibility for handed-over processes, especially in container PID namespaces. Understanding these roles prevents zombie accumulation, enables clean shutdowns, and keeps services reliable.
