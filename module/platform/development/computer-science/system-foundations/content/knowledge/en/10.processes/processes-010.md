# Signals, Graceful Shutdown, Forced Termination, and Resource Cleanup

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, learners build foundational knowledge of computer systems from binary representation, digital logic, CPU, memory, and compilation to processes, threads, and operating systems. Learners connect storage mechanisms, networking, virtualization, containers, and distributed systems to explain performance, synchronization, and reliability. In the **Processes** chapter, this lesson explains how a process receives a stop request, terminates in a controlled manner, is forcibly terminated, and releases resources.

A process typically manages multiple kinds of resources simultaneously: memory, files, network sockets, database connections, worker threads, and child processes. When a process terminates, the operating system can reclaim many system-level resources, yet only the application knows how to finish in-flight work and keep data in a consistent state. Therefore, how a process is stopped directly affects program reliability.

## 1. Signals Are Process Control Notifications

A **signal** is a notification sent by the operating system or another process to a target process to report that an event requires handling. Signals are commonly used to request that a process stop, notify it that the user pressed Ctrl+C, report execution faults, or report child process status changes.

On Unix-style operating systems, signals can originate from several sources:

- A user pressing key combinations such as Ctrl+C in a terminal.
- Another process sending a signal via a system call or command such as **kill**.
- The operating system detecting a special condition, such as a process accessing an invalid memory region.
- A service manager or supervisor requesting a process to stop.

A signal is a notification and control mechanism, not an arbitrary data-transfer channel. Programs should not use standard signals to send large amounts of information. On POSIX, pending standard signals can coalesce: if the same signal occurs multiple times before the process handles it, the program may observe it only once. Real-time signals have separate queuing rules.

### How a Process Responds to a Signal

When a signal arrives, a process can respond in one of the following ways:

1. **Default action:** the operating system applies the action defined for that signal, such as terminating the process, pausing it, or ignoring the signal.
2. **Ignore:** the process asks the operating system to take no action for that signal, if the signal type allows it.
3. **Catch and handle:** the program registers a signal handler function to recognize and react to the event.

Some special signals cannot be caught, ignored, or blocked. On POSIX, **SIGKILL** and **SIGSTOP** belong to this group. `SIGKILL` requests terminating the process; `SIGSTOP` requests pausing the process. `SIGSTOP` does not terminate the process, and `SIGCONT` can request the process to resume running.

Common POSIX signals:

| Signal | Common meaning | Default action or notes |
|---|---|---|
| SIGINT | User requests interrupt, typically via Ctrl+C | Terminates process if unhandled |
| SIGTERM | Requests process termination | Terminates process if program does not handle the signal |
| SIGKILL | Forces immediate process termination | Cannot be caught, ignored, or blocked |
| SIGSTOP | Pauses process | Cannot be caught, ignored, or blocked |
| SIGCONT | Resumes a paused process | Allows process to continue running |
| SIGHUP | Terminal or controlling session disconnected | Default action is typically termination; some services use this signal for their own purposes |
| SIGCHLD | Child process changed state | Commonly used to notify the parent to check or reap child status |

Signal names and certain details depend on the operating system. The table above describes common POSIX conventions; cross-platform programs must use process-control mechanisms appropriate to each operating system.

### The `kill` Command Does Not Mean Forced Termination

On Unix/Linux, the **kill** command sends a signal to a process. If no signal is specified, the command typically sends `SIGTERM`. Therefore, the command's name does not mean the process is guaranteed to be terminated immediately.

For example, requesting a process with PID 4242 to stop normally:

~~~sh
kill -TERM 4242
~~~

This command sends `SIGTERM`. The process can catch the signal to execute a safe shutdown procedure. If the program has not registered a handler for `SIGTERM`, the default action is typically to terminate the process.

## 2. Graceful Shutdown: Giving the Process Time to Finish Work

**Graceful shutdown** is a stopping procedure in which an application receives a termination request and proactively completes necessary steps before exiting. The goal is to minimize data loss, avoid leaving work in a half-finished state, and close connections according to protocol.

In POSIX environments, `SIGTERM` is commonly used to request graceful shutdown. However, `SIGTERM` itself is only a request signal. Orderly shutdown depends on how the application handles the signal and designs its closing sequence.

A service process might perform these steps:

1. **Record the stop request:** mark that shutdown has been requested.
2. **Stop accepting new work:** close listening ports, stop pulling work from queues, or notify load balancers that the process is going out of service.
3. **Drain in-flight work:** finish remaining requests or cancel them according to defined policy. This step needs a time limit so the process does not wait forever.
4. **Persist required state:** write checkpoints, flush data, and commit or roll back transactions per business rules.
5. **Close resources:** close files and sockets, release locks, terminate threads, and notify child processes if needed.
6. **Exit:** return an appropriate exit code so the parent process or supervisor knows the outcome.

For example, when a web service receives `SIGTERM`, it can stop accepting new HTTP requests, finish processing in-flight requests within a timeout, write final session logs, close database connections, and then exit. As a result, users experience fewer mid-request failures and the service has an opportunity to save consistent state.

### Safe Signal Handling in Programs

A signal handler can be invoked at an unpredictable moment in program execution. Therefore, the handler should do very little work. In C programs on POSIX, a common pattern is to only set a flag so the main loop recognizes the stop request; the actual cleanup runs in the normal execution thread.

~~~c
#include <signal.h>
#include <stdlib.h>

static volatile sig_atomic_t stop_requested = 0;

static void handle_sigterm(int signal_number) {
    (void)signal_number;
    stop_requested = 1;
}

int main(void) {
    struct sigaction action = {0};
    sigset_t term_set;
    sigset_t original_mask;
    sigset_t wait_mask;

    action.sa_handler = handle_sigterm;
    sigemptyset(&action.sa_mask);

    if (sigaction(SIGTERM, &action, NULL) == -1) {
        return EXIT_FAILURE;
    }

    sigemptyset(&term_set);
    sigaddset(&term_set, SIGTERM);
    if (sigprocmask(SIG_BLOCK, &term_set, &original_mask) == -1) {
        return EXIT_FAILURE;
    }

    wait_mask = original_mask;
    sigdelset(&wait_mask, SIGTERM);

    while (!stop_requested) {
        sigsuspend(&wait_mask);
    }

    if (sigprocmask(SIG_SETMASK, &original_mask, NULL) == -1) {
        return EXIT_FAILURE;
    }

    /*
     * Execute in the main thread:
     * 1. Stop accepting new work.
     * 2. Finish or cancel in-flight work.
     * 3. Save state and close resources.
     */
    return EXIT_SUCCESS;
}
~~~

In the example, **`volatile sig_atomic_t`** is an appropriate flag type for sharing a simple value between a signal handler and the main execution thread per POSIX/C rules. The example assumes a single-threaded program: it blocks `SIGTERM` before checking the flag and uses **`sigsuspend`** to temporarily swap the signal mask while waiting. Waiting and unblocking the signal occur atomically, avoiding missed signals in the window between checking the flag and going to sleep. In multithreaded programs, choosing which thread receives signals and managing signal masks must be designed separately; POSIX provides **`pthread_sigmask`** to adjust masks per thread. The handler only updates the flag. Do not call functions that may be unsafe in signal-handling context—such as memory allocation, logging via standard I/O libraries, or locking mutexes—inside a signal handler. Those operations can cause deadlocks or corrupt internal library state.

Multithreaded programs must design the receipt and distribution of stop requests consistently. For instance, a coordinator thread can receive the request and notify worker threads via queues or the program's synchronization mechanisms.

Graceful shutdown also requires a **deadline**. If the application waits on a network request that never completes or hangs while closing resources, the process might never exit. Supervisors typically give the process a bounded time to stop; once the deadline expires, they can escalate to forced termination.

## 3. Forced Termination: The Operating System Terminates the Process

**Forced termination** occurs when a process is terminated without the application getting a chance to run its normal cleanup routine. This approach is used when a process is hung, unresponsive, exceeds its shutdown deadline, or must be removed immediately to protect the system.

On POSIX, `SIGKILL` is the forced-termination signal. A program cannot catch, ignore, or block `SIGKILL`, so it cannot use a signal handler to flush data or close connections before being terminated.

~~~sh
kill -KILL 4242
~~~

This command asks the operating system to terminate the process with PID 4242. Use it only after the process fails to stop under graceful shutdown policy or when operational needs require immediate termination.

On Windows, mechanisms equivalent in purpose include terminating a process from administrative tools or APIs such as **TerminateProcess**. Windows also has service-control mechanisms and console control events so applications can receive orderly stop requests. POSIX signal names do not apply directly to Windows.

### The Operating System Still Reclaims Process Resources

When a process is terminated, the operating system still reclaims resources it manages directly, such as virtual address space, scheduling state, and file descriptors or handles belonging to the process. This prevents a dead process from continuing to hold its system resources.

However, OS-level resource reclamation does not mean all application work was completed cleanly. The operating system cannot infer that a business transaction should be rolled back, a temporary file should be deleted, or a remote server should receive a session-end message.

### Comparing the Two Termination Approaches

| Aspect | Graceful shutdown | Forced termination |
|---|---|---|
| How it starts | Sends a stop request, typically `SIGTERM` on POSIX | Forces OS termination, typically `SIGKILL` on POSIX |
| Application control | Can handle the request and run shutdown procedure | Has no chance to run normal cleanup routine |
| In-flight work | Can finish or cancel according to policy | May be interrupted mid-way |
| Data in application buffers | Has a chance to be written to storage | May be lost if not yet written |
| OS-managed resources | Reclaimed when the process exits | Reclaimed when the process is terminated |
| State outside the process | Can be closed or updated in an orderly manner | May remain inconsistent and require recovery mechanisms |

## 4. Resource Cleanup Across Different Layers

To understand the impact of process termination accurately, distinguish OS-managed resources from state managed by the application or external systems.

| Resource or state | Upon graceful shutdown | Upon forced termination |
|---|---|---|
| Heap, stack, and process address space | Application can free early; OS reclaims the rest on exit | OS reclaims address space upon termination |
| File descriptors, handles, and sockets | Application can close cleanly, send protocol close messages, and check errors | OS closes process references; application cannot send protocol-level close messages |
| Library I/O buffers | Can be flushed during normal program exit | Buffers existing only in process memory may be lost |
| Data written to files | Application can sync data to storage device when durability is needed | Data already passed to OS may still sit in cache; durability depends on write and sync mechanisms |
| Temporary files and app-generated data | Can delete or finalize renames/updates | May remain on disk and require recovery or cleanup tasks |
| Database transactions | Can explicitly commit or roll back before closing connections | Database may roll back uncommitted transactions upon detecting connection loss, though committed or external side effects may persist |
| Child processes | Application can ask children to stop and wait for results | Cannot assume all child processes automatically exit with parent; management depends on OS and supervisor |
| Locks, leases, and remote resources | Can release or notify owning service | May only be released when connection closes, lease expires, or monitor detects process loss |

Several points to note:

- **Closing a file does not always mean data is durable on the device.** Libraries may buffer data in process memory; the OS may also use caches. Applications must use appropriate synchronization mechanisms, such as **fsync** on POSIX when data durability is required.
- **Closing a socket does not replace a session-termination protocol.** An application may need to send a close message, acknowledgement, or release resources on a peer server. If forcibly terminated, the peer may detect the failure only via connection error or timeout.
- **Child processes have independent lifecycles.** On Unix, when a parent exits, child processes can be adopted by another supervising process. If an application must stop an entire work group, it must coordinate with an appropriate process-management mechanism or supervisor.
- **Locks and transactions have their own rules.** Certain OS-level locks are released when a process closes resources or exits; application-level synchronization state may still require recovery. Databases can normally roll back uncommitted transactions, yet cannot undo every side effect that has already occurred in external systems.

Therefore, reliable systems commonly combine graceful shutdown procedures with crash-recovery mechanisms when a process stops unexpectedly. For example, databases use transaction logs to recover after crashes; task-processing applications use task IDs and idempotent operations so retries do not create duplicate side effects.

## 5. Role of the Parent Process and Reaping Exit Status

When a child process terminates, the parent process typically needs to know the outcome to record success, handle errors, or restart work. On POSIX, the parent uses **wait** or **waitpid** to collect the child's termination status.

If the child has terminated yet the parent has not collected its status, Unix systems retain a minimal process record called a **zombie**. A zombie no longer executes and no longer holds a process address space like a running process; it exists so the parent can read the exit code or termination info. When the parent calls `wait`/`waitpid`, this record is freed.

A child process that loses its parent is called an **orphan process**. The operating system transfers it to a suitable supervising process to continue lifecycle management. This does not mean the orphan process is automatically terminated.

Distinguish three events:

1. **The process stopped running:** the CPU no longer schedules that process.
2. **The operating system reclaimed process resources:** memory and resources attached to the process are freed per OS rules.
3. **The parent process collected the termination status:** termination information is retrieved and the pending record is freed.

These three events are related but do not necessarily occur at the same instant.

## 6. Termination Flow in a Real System

A service manager typically coordinates graceful shutdown and forced termination using a deadline. The diagram below shows a POSIX process receiving a stop request:

~~~mermaid
flowchart TD
    A["Supervisor sends SIGTERM"] --> B["Process records stop request"]
    B --> C["Stop accepting new work"]
    C --> D["Finish or cancel in-flight work"]
    D --> E["Save state and close resources"]
    E --> F["Process exits"]
    F --> G["OS reclaims resources"]
    G --> H["Parent process collects status"]
    B --> I{"Shutdown deadline expired?"}
    C --> I
    D --> I
    E --> I
    I -->|Yes| J["Supervisor sends SIGKILL"]
    J --> K["OS terminates process"]
    K --> G
    I -->|No| D
~~~

For example, when deploying a new version of a service:

1. The orchestrator stops routing new requests to the old service instance.
2. The supervisor sends `SIGTERM` to ask the process to stop.
3. The service stops accepting new connections, processes remaining requests within the allowed deadline, saves necessary state, and closes connections.
4. If the process exits on time, the supervisor records the outcome and proceeds with deployment.
5. If the process hangs or exceeds the deadline, the supervisor sends a forced signal. Afterward, the system may need to inspect incomplete transactions, unfinished tasks, or temporary files upon restart.

In containers, the runtime's stop command typically sends a configured stop signal (commonly `SIGTERM` on Linux), waits for a period, and then sends `SIGKILL` if the process is still running. Thus, applications running in containers still need signal handling and an appropriate service shutdown deadline. If a container runs multiple processes, a suitable supervising or init process is needed to forward signals and reap child process statuses.

## 7. Design Principles for Reliable Shutdown Procedures

An application can reduce termination risks with the following principles:

- **Stop accepting work before closing resources:** avoid creating new work while cleaning up.
- **Bound wait times:** every step waiting on work, connections, or child processes needs an appropriate timeout.
- **Make cleanup operations repeatable:** if part of the shutdown sequence ran before a failure occurred, subsequent recovery should not corrupt state.
- **Persist state in a recoverable way:** use checkpoints, transaction logs, or durable queues rather than relying solely on process memory.
- **Do not rely solely on signal handlers:** handlers should stay short; main shutdown logic should run in normal execution context.
- **Manage child processes explicitly:** send stop requests, wait for status, and handle unresponsive children.
- **Prepare for sudden termination:** on startup, inspect and recover transactions, temporary files, or tasks that might have been left incomplete.
- **Log causes and outcomes:** log stop requests, wait durations, cleanup steps, and exit codes to aid diagnostics.

Graceful shutdown helps an application protect data and resource consistency on its own. Forced termination helps the system deal with unresponsive processes. An operating system can reclaim resources under its management in both cases, yet overall system reliability also depends on how the application persists state, closes communications, and recovers work after a process terminates.
