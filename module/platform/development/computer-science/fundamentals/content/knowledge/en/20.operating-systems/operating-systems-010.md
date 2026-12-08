# Signals, Process Termination, and Resource Reclamation

> **Chapter:** Operating Systems  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building a computer science foundation through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts with how programs run on operating systems, networks, databases, and real-world problems.

A service is processing requests when an operator wants to stop it to deploy a new version. If terminated immediately, requests may be aborted mid-flight, buffers may not yet be written to disk, and database transactions may remain incomplete. If waited on indefinitely, the deployment may hang. The operating system must provide a way to **notify, control, and terminate processes**, while ensuring that resources belonging to dead processes are not held forever.

On POSIX-family systems (such as Linux and many Unix environments), the **signal** mechanism allows events to be delivered to a process or thread: a user presses Ctrl+C in a terminal, another process sends a stop request, a child process terminates, or an abnormal execution condition occurs. However, **a signal is not a synchronous function call**, is not a message carrying an arbitrary payload, and **sending a signal does not guarantee that the process terminates immediately**.

The most important thing is to distinguish three layers of responsibility:

1. **Kernel:** delivers signal events according to operating system semantics, maintains process state, closes kernel-owned resources when a process terminates, and allows the parent to collect the child's exit status.
2. **Application/runtime:** decides how to handle catchable signals, stops accepting new work, completes or cancels work according to contract, flushes data, and releases application-layer resources.
3. **External systems:** databases, queues, files on disk, network services, and other processes have their own consistency/timeout rules; the kernel **cannot automatically complete all business transactions**.

This lesson uses **POSIX/Linux** as the primary model and explicitly notes differences on **Windows**, containers, and distributed systems. The signal-sending commands below are **educational examples**, not executed commands; do not send signals to real PIDs or process groups without accurately verifying the target and permissions.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **process, thread, PID, process group, session**, and the lifecycle states related to termination.
2. Explain what a signal is, how signals are generated/delivered, **signal disposition**, **signal mask**, and the **pending** state.
3. Distinguish common signals such as **SIGINT, SIGTERM, SIGKILL, SIGHUP, SIGCHLD, SIGSTOP, SIGCONT, SIGPIPE**; know which signals cannot be caught or blocked.
4. Distinguish **normal exit**, **error exit**, **termination by signal**, **forced termination**, and **power loss/crash**.
5. Understand **exit status**, how a parent collects child status using **wait/waitpid**, **zombie**, and **orphan**, without confusing them with running processes.
6. Design a **graceful shutdown** flow with stop-accepting boundaries, drain/rollback, flush, close, deadline, and fallback path.
7. Write illustrative code using Python's `signal` module or POSIX `sigaction` following the principle of a **minimal handler**, without performing complex/blocking I/O in a low-level handler context.
8. Explain which resources the kernel automatically reclaims and **which resources/side effects are not automatically undone** when a process dies.
9. Identify risks of **lost update, race condition, EINTR, PID reuse, signal coalescing**, signal handling across multiple threads, and process groups.
10. Apply this knowledge to **servers, workers, containers, terminals, child processes, files, databases, and message queues**.

## 2. What Is a Process and What States Does It Have?

### 2.1. A Process Differs from a Program on Disk

A **Program** is a description of instructions/data that can be loaded and run. A **Process** is an entity managed by the operating system to execute a program: it has a virtual address space, scheduling state, table of file descriptors/handles, privilege information, and other attributes.

A single program on disk can be run as **multiple processes**. Each process can contain **multiple threads** sharing certain process resources, while each thread has its own execution context/stack and OS scheduling attributes.

A **PID (Process ID)** is a process identifier within a given PID scope. A PID is not a permanently persistent identifier: after a process dies and is fully reaped, a PID can **be reused**. Inside containers/PID namespaces, the same process can even have different PID views across namespaces.

### 2.2. Conceptual States of a Process

~~~mermaid
flowchart TD
    N["Created"] --> R["Ready to run"]
    R --> E["Executing on CPU"]
    E --> R
    E --> W["Waiting for I/O / synchronization / event"]
    W --> R
    E --> X["Execution terminated"]
    W --> X
    X --> Z["Exit status remains awaiting parent collection (zombie if applicable)"]
    Z --> F["Reaped / exit information reclaimed"]
~~~

This is a **conceptual** diagram. Operating systems have different detailed state sets, which may include **stopped**, **traced**, **uninterruptible sleep**, and many intermediate states. Not every dead process passes through a zombie state observable in the exact same way; parent/child rules and OS configuration affect how reclamation occurs.

### 2.3. "Stopped" Differs from "Terminated"

A **stopped/suspended** process generally still retains its resources and can resume when permitted. For example, on POSIX, `SIGSTOP` can cause a process to pause execution until a signal or condition permits continuation, typically via `SIGCONT`.

Conversely, **terminated/exited** means the process's execution path has ended. Whatever remains in the process table for the parent to retrieve status (if any) **is not a process still executing code**.

### 2.4. "Finished Executing" Differs from "Reaped by Parent"

When a child process terminates, the operating system typically retains **minimal information about the termination reason and exit status** for the parent process to collect via calls such as `waitpid`. During that period, the child process may appear in the **zombie** state: no longer running the program, yet still holding an entry/status to serve status collection.

This differs from a living process that is **hung, waiting for I/O, or sleeping**. Handling these two situations is completely different: a zombie needs to be **reaped** by its parent or an appropriate adopting mechanism, rather than trying to "kill the zombie again" so it finishes extra code.

### 2.5. Ways a Program Terminates

| Cause | What happens conceptually | Opportunity for application cleanup? |
| --- | --- | --- |
| Returning from `main` or calling normal exit API | Runtime executes normal termination rules | Usually yes, per language/runtime mechanism |
| Unhandled error/exception | Runtime exits unsuccessfully per its rules | May run some cleanup during unwinding; not guaranteed in all cases |
| Signal with a handler requesting stop | Application receives event and exits proactively | Yes, if handler and main loop coordinate well |
| Signal whose default action is termination | Kernel applies default action if signal is delivered appropriately | Application-level cleanup callbacks are not guaranteed |
| `SIGKILL` on POSIX | Kernel forces termination; cannot be caught or ignored | **No** opportunity for normal handlers/`finally` due to this signal |
| OOM killer or other force-kill mechanism | Process may be terminated outside application control flow | Cannot rely on application-level cleanup |
| Power loss, kernel panic, machine reset | Process can no longer continue | No opportunity for in-process cleanup |

Specific details regarding exceptions, shutdown hooks, destructors, and flushing depend on the language/runtime. Even when an application implements graceful shutdown, **it must be designed to tolerate abrupt termination**.

## 3. POSIX Signals: Asynchronous Notifications with Defined Behavior

### 3.1. What Is a Signal?

A **Signal** is an OS-level notification/control mechanism in the POSIX family. A signal is identified by a name such as `SIGTERM` and a platform-defined numeric value. A signal can be generated by:

- **Terminal/job control**: the user presses the corresponding key combination in the terminal.
- **Another process**: calling a signal-sending API, such as `kill(2)`.
- **Kernel**: when a child process changes state, a synchronous fault condition occurs, an interval timer expires, etc.
- **The process sending to itself**: via mechanisms such as `raise` or other APIs, often used in intentional testing or internal control.

A signal is **not** an arbitrary byte stream sent over a socket and is not like a direct function call into application code. The operating system applies **per-signal semantics and mask/disposition** during delivery.

### 3.2. Signal Disposition

**Disposition** is the action configured for a signal in a process, which can be:

- **Default action**: the signal's default action, such as terminate, stop, continue, or ignore depending on signal type.
- **Ignore**: the process ignores the signal if that signal type permits it.
- **Catch**: the process registers a handler to execute when the signal is delivered.

`SIGKILL` and `SIGSTOP` are two critical exceptions on POSIX: **they cannot be caught, ignored, or blocked via a signal mask**. Therefore, there is no valid `SIGKILL` handler to save data before being killed.

### 3.3. A Signal Handler Is Not a Normal Function Call

A signal handler can run at a very unpredictable point relative to the current control flow. If the program is modifying a data structure, holding a mutex, or using an allocator, having a handler arbitrarily call unsafe functions can create **inconsistent state, deadlock, or hard-to-reproduce bugs**.

In C/POSIX, an introductory safe approach is to have the handler **only set a flag of type `volatile sig_atomic_t`**, or use certain **async-signal-safe** APIs permitted by the standard/OS when necessary. I/O, flushing, closing connections, and stopping workers should be done **after returning to the main control flow**, not stuffed inside the handler.

In Python, the handler semantics of the `signal` module differ from raw C handlers: Python executes callbacks at an appropriate point in the **main thread of the main interpreter**, rather than executing a Python callback directly like a C handler on an interrupted thread. Even so, this does not make a Python handler an appropriate place to perform long, blocking shutdown work.

### 3.4. Pending and Blocked Signals

A signal that has been generated but **not yet delivered** can be in the **pending** state. A signal can be delayed by a **signal mask** applied to the receiving thread, except for non-blockable signals.

~~~text
An event source
       |
       v
Signal generated
       |
       v
Pending mechanism / selection of eligible thread
       |
       +--- If blocked by mask: waits in pending state
       |
       +--- If deliverable: default / ignore / handler
~~~

This is a simplified model: signals have **process or thread targets**, and thread-selection rules can vary; synchronous fault signals such as `SIGSEGV` are generally tied to the faulting thread, whereas process-directed signals may be delivered to one of the eligible threads not blocking them.

### 3.5. Signals Are Not a Guaranteed One-to-One Event Queue

For **standard (non-real-time) signals**, multiple occurrences of the same signal type while it is already pending **may be coalesced**, so an application must not assume "sending `SIGUSR1` 100 times => the handler is called exactly 100 times."

POSIX **real-time signals** have different queuing/priority rules and can carry limited data, but they are still constrained by resource limits and platform differences. If you need to **deliver 100 jobs without losing messages**, use a queue, pipe, socket, or IPC mechanism with an appropriate contract—do not use a standard signal as a reliable counter.

### 3.6. A Signal May Be Ignored or May Not Take Effect Immediately

Sending `SIGTERM` **does not guarantee the process exits immediately**. The process may:

- Have a handler and choose to continue running or delay termination.
- Be blocking the signal in its mask.
- Not be scheduled on a CPU immediately to execute user-mode handling.
- Be in a kernel wait state that is difficult to interrupt under current conditions.

Even `SIGKILL` is not magic that guarantees **the process vanishes from the process table within the same microsecond**: the kernel must have an opportunity to complete termination; a process in an uninterruptible kernel wait in certain situations may remain visible until the condition resolves. This is the difference between **issuing a termination request** and **observing the process completely reclaimed**.

## 4. Important Signals and How to Understand Them Correctly

### 4.1. Table of Common POSIX Signals

| Signal | Common meaning / generation | General default action | Notes |
| --- | --- | --- | --- |
| `SIGINT` | Interrupt request, commonly from Ctrl+C in a terminal | Terminate | Can be caught for controlled shutdown |
| `SIGTERM` | Standard termination request | Terminate | Can be caught/blocked/ignored; suitable as a graceful shutdown request |
| `SIGKILL` | Forced termination request | Forced terminate | **Cannot be caught/ignored/blocked** |
| `SIGHUP` | Historically tied to terminal hangup; many daemons use it as a reload request | Terminate in many POSIX environments | **Reload is an application convention**, not a universal default meaning |
| `SIGCHLD` | Child terminated or related state change | Typically handled specially / ignored by default per system rules | Parent usually uses `wait`/`waitpid` to collect status |
| `SIGSTOP` | Force process to stop | Stop | **Cannot be caught/ignored/blocked** |
| `SIGCONT` | Continue a stopped process | Continue | Can have a handler; continuation does not depend solely on handler running |
| `SIGTSTP` | Stop request from terminal, usually Ctrl+Z | Stop | Can be caught/ignored under appropriate conditions |
| `SIGPIPE` | Writing to a pipe/socket whose read end is closed | Usually terminate | Requires handling write errors and checking socket/pipe |
| `SIGALRM` | Process alarm-style timer expired | Usually terminate | Should not be arbitrarily used instead of timeout APIs |
| `SIGSEGV` | Invalid memory access, memory protection violation | Usually terminate and may produce core dump | Do not treat handler as a way to continue normal program execution |
| `SIGABRT` | An abort call or corresponding runtime condition | Usually terminate and may produce core dump | Commonly used to report severe errors |
| `SIGUSR1`, `SIGUSR2` | Signals reserved for application conventions on POSIX | Usually terminate if no handling is configured | **No default business semantics** |

Specific names and behaviors are defined by **POSIX and the platform**. You should not hardcode numbers like `SIGTERM=15` or `SIGKILL=9` as a universal rule across every OS: numeric values are implementation details, even though those values are very familiar on Linux. Use **signal names** and appropriate APIs when writing portable code.

### 4.2. Ctrl+C and SIGINT

In a POSIX terminal in common canonical/control mode, pressing **Ctrl+C** is translated by the terminal line discipline into `SIGINT` sent to the **foreground process group**, not necessarily to a single PID.

For example, a shell starts a pipeline:

~~~text
producer | transformer | consumer
~~~

When they belong to the foreground process group as managed by shell job control, the signal from the terminal can be sent to **the entire group**. Thus pressing Ctrl+C can cause multiple processes in the pipeline to receive the interrupt request together.

Do not generalize this identically to every terminal emulator, Windows console, or program that has altered terminal settings. Terminal handling and signals always depend on the environment.

### 4.3. SIGTERM as a Controlled Stop Request

A common operational convention on Unix-like systems is:

1. A manager sends `SIGTERM`.
2. The application's handler sets a **shutdown requested** flag.
3. The main processing loop stops accepting new work.
4. In-progress work completes, checkpoints, or cancels safely.
5. Resources are closed and the process exits with an appropriate status code.

However, `SIGTERM` by itself **does not provide a deadline or drain protocol**. Deadlines, retries, acknowledgment semantics, and fallback actions if the process does not stop are **policies of the supervisor/application** and must be explicitly designed.

### 4.4. SIGKILL Is Not a "Stronger SIGTERM with Callbacks"

`SIGKILL` cannot be caught or delayed using a signal mask on POSIX. Once the kernel actually performs termination:

- The application's `SIGTERM` handler **does not run in place of SIGKILL**.
- `finally` blocks, shutdown hooks, and application-level flush routines do not get a chance to continue along the normal path merely because SIGKILL was received.
- The kernel still handles releasing **kernel-managed resources** according to process termination mechanics.

Therefore, `SIGKILL` is a **last resort** when forced termination is required, not the first signal to use for services that must preserve data consistency.

### 4.5. SIGSTOP/SIGCONT Differ from Termination

With `SIGSTOP`, the process pauses execution but **is not terminated**. It may still be holding file descriptors, sockets, memory regions, and certain locks/resources. Stopping a process holding a mutex or acting as a coordinator can cause other processes/threads to **block waiting**, rather than "freeing" resources.

`SIGCONT` generally allows a stopped process to resume execution. It does not "restart the process from the beginning" and does not automatically undo changes made before stopping.

### 4.6. SIGHUP: A Reload Convention Requires a Contract

Many daemons adopt `SIGHUP` as a signal to **reload configuration**; however, that is an **application-chosen convention**. Another application might terminate upon receiving `SIGHUP`, or not support reloading at all.

If reload is supported, the program should specify:

- When is the configuration file re-read?
- If the new configuration is invalid, keep the old one or exit?
- Does it affect in-flight connections?
- Must changes be consistent and rollback-capable?

Do not treat `SIGHUP` as a "guaranteed reload" API for a service that has not documented that behavior.

### 4.7. SIGPIPE and Closed Pipes

Unix example:

~~~text
writer ─── pipe ─── reader
~~~

When the reader closes its read end and the writer continues writing, the system can generate `SIGPIPE` for the writer according to the rules of that write interface. If the signal is ignored/blocked or handled differently by the runtime, the write operation can return an error such as `EPIPE`.

Do not assume every socket write error emits SIGPIPE in every language/OS. On some systems, applications or libraries can use options to suppress SIGPIPE and receive a returned error instead. **Checking I/O errors** remains mandatory.

### 4.8. SIGSEGV and Memory Faults

`SIGSEGV` typically relates to memory accesses violating permissions or valid mappings. Installing a `SIGSEGV` handler to **safely emit minimal diagnostic information** can be part of a crash-reporting mechanism, but **you should not arbitrarily return to faulting code** to "continue running normally."

Data structures may already be corrupted, the stack may be damaged, and library functions may not be in a reentrant state. In C/C++, many memory safety bugs can also trigger **undefined behavior** before any signal is observed; not every pointer bug is cleanly trapped as a handleable SIGSEGV.

## 5. Signal Generation, Delivery, and Synchronization

### 5.1. Distinct Concepts in POSIX

A model:

~~~mermaid
flowchart TD
    A["Signal generated"] --> B["Pending for appropriate process/thread"]
    B --> C{"Is signal blocked in an eligible thread?"}
    C -->|"Yes"| D["Wait to be unmasked or handled per special rules"]
    D --> C
    C -->|"No"| E["Signal delivery"]
    E --> F{"Disposition"}
    F --> G["Default action"]
    F --> H["Ignored"]
    F --> I["Handler"]
    I --> J["Return to appropriate execution point"]
~~~

Standard and real-time signals have different pending behavior; signals generated by synchronous faults have special rules. This diagram does not replace the POSIX standard specification for all cases.

### 5.2. Signal Mask Is Per-Thread; Disposition Is Process-Wide

In the POSIX multithreaded model:

- **Signal disposition** (default/ignore/handler) is generally a **process-wide** attribute.
- **Signal mask** is a **per-thread** attribute.
- A signal sent to a **process** can be delivered to **one eligible thread** rather than all threads.
- Signals sent to a specific thread or synchronous faults have corresponding targeting rules.

When writing multithreaded applications, do not assume "the main thread registered the handler, so only the main thread will receive every signal" at the kernel level. Conversely, the Python runtime has a policy of executing Python-level handlers in the **main thread of the main interpreter**; this is Python's rule, not POSIX forcing every C handler to run on the main thread.

### 5.3. Blocking a Signal Is Not the Same as Ignoring It

**Blocking** delays delivery of a blockable signal; the signal can remain pending for later handling. **Ignoring** is a disposition that discards the signal according to system rules. The two operations have different consequences.

If code blocks `SIGTERM` and never unblocks or intentionally handles it, the service may **fail to stop via normal shutdown procedures**, forcing the supervisor to escalate. Blocking signals should only be part of an explicit synchronization design.

### 5.4. Standard Signals Can Be Coalesced

Suppose a process is blocking `SIGUSR1`:

~~~text
sender sends SIGUSR1
sender sends SIGUSR1
sender sends SIGUSR1
             |
             v
Process may have only one pending standard SIGUSR1 state
~~~

Upon unblocking, the handler **must not assume** it will be invoked three times. If each event is a unit of work that cannot be lost, use a **queue with discrete records** and acknowledgment/retry mechanisms as needed.

### 5.5. Race Condition When Waiting for Signals

The following pseudocode looks plausible, yet contains a **race window**:

~~~c
/* DO NOT use as a correct signal-waiting pattern */
while (!stop_requested) {
    pause();
}
~~~

If the signal setting `stop_requested=1` arrives **after the `while` check but before calling `pause()`**, the program can enter `pause()` even though a stop was already requested, and then **wait forever for another signal**.

On POSIX, the right pattern is typically to **block the relevant signals first**, check state, and then use `sigsuspend` to **atomically swap the mask and wait**; or use `sigwait` in a multithreaded design. A complete example appears in the C practice section.

### 5.6. EINTR and Interrupted System Calls

A caught signal can cause certain blocking system calls to return early with **`EINTR`**, depending on the call, the `SA_RESTART` flag, and the operating system. The application must decide whether to:

- Retry the operation.
- Check the shutdown flag before retrying.
- Abort the operation and report an error.

Do not blindly retry **every operation** upon `EINTR` without considering deadlines, side effects, and application state. Some runtimes/libraries automatically retry certain calls, so high-level code may observe behavior different from direct C examples.

### 5.7. SA_RESTART and Its Limitations

`SA_RESTART` in `sigaction` asks the operating system to **automatically restart certain system calls interrupted by a signal** according to applicable rules. It **does not guarantee that every blocking call** is restarted, and it is not a shutdown-coordination mechanism.

For a server needing shutdown, repeatedly restarted system calls can prevent the main loop from **checking the stop flag promptly** if the design lacks timeouts or a wake-up mechanism. Using an event loop, self-pipe, signal-aware wait, or bounded timeouts preserves responsiveness.

### 5.8. Handling Signals Synchronously on a Dedicated Thread

A POSIX multithreaded design can:

1. Block selected control signals **before creating worker threads** so workers inherit the appropriate mask.
2. Spawn a dedicated thread calling `sigwait` to wait on that exact signal set.
3. When `sigwait` returns a signal, the coordinating thread submits a shutdown request through a synchronized queue/event.
4. Workers receive the event according to the application protocol.

Advantage: stop requests are handled in a **normal thread context**, not an async signal handler. However, you must strictly follow POSIX rules on masks and signal sets; do not carelessly mix `sigwait` with an async handler competing for the same signal.

### 5.9. signalfd Is Linux-Specific

On Linux, `signalfd` can expose managed signals through a **file descriptor**, fitting certain `epoll`-based event loops. This mechanism is **not a portable POSIX API**, and requires blocking those signals appropriately so they are not delivered via another path.

Do not teach `signalfd` as an approach that runs identically on macOS, FreeBSD, and Windows. When choosing APIs, documenting the **target platform** is part of the OS contract.

## 6. Sending Signals and Identifying the Right Target

### 6.1. Utility Name and System Call

On POSIX, `kill(2)` is the name of a system call that **sends a signal**, not necessarily killing the target. It can send signals such as `SIGTERM`, `SIGCONT`, or `SIGUSR1` depending on permissions and target rules.

The shell `kill` utility is typically a built-in or standalone executable accepting syntax such as:

~~~sh
# Illustrative syntax: replace <PID> with a verified PID.
kill -TERM <PID>
kill -INT <PID>
kill -KILL <PID>  # Consider only when no safe shutdown path remains.
~~~

These are **syntax examples to read**, not commands to execute in this session. In real operations, verify the target; a PID may have changed ownership because an old process died and the PID was reused.

### 6.2. Sending a Signal Does Not Equal Business-Level Success

A successful signal-sending call only means **the signal request was accepted by the API**; it does not mean the service:

- Has stopped accepting requests.
- Has committed/rolled back transactions.
- Has released all external locks.
- Has terminated all child containers.
- Has completed resource reclamation.

To confirm shutdown, you need an observation mechanism such as **process exit/wait**, supervisor status, port/health checks, and appropriate application verification.

### 6.3. Signal-Sending Permissions

Not every process is permitted to send a signal to arbitrary processes. POSIX/Linux enforces **permission/credential checks**, with platform-specific exceptions/extensions. Regular users are generally restricted to processes they have permission to control.

A tool reporting **permission denied** differs from **process does not exist**. An existence check with signal 0 can distinguish certain cases, yet **does not pin a PID's identity** and does not guarantee the process stays alive until the next action.

### 6.4. Process Groups and Terminal Job Control

A process group is a collection of processes tied to job control; a session can comprise multiple process groups. Terminal mechanics can send certain signals to the **foreground process group**.

When a pipeline has multiple processes, sending `SIGTERM` **only to the parent PID** does not always stop all child/grandchild processes. Those processes may have separate process groups or sessions, or handle signals differently.

Some APIs allow signaling a **group** by PGID. Extreme care is required because targeting the wrong group can affect **many unintended processes**. This lesson does not provide copy-paste group-kill commands; before real operations, verify the **process tree, PGID, session, and permissions**.

### 6.5. PID Reuse and Targeting the Wrong Process

A dangerous sequence:

~~~text
T1: Tool finds process with PID = 1234.
T2: That process exits; the PID becomes eligible for reuse.
T3: Another process is assigned PID = 1234.
T4: Tool sends a signal to "1234" based on stale info.
~~~

If you rely solely on a raw PID number unbound to a specific lifetime, you can signal the wrong process. On Linux, **pidfd** interfaces help reference a specific process instance more safely against PID reuse in supported operations. This is a Linux/version-specific API and should not be treated as a general POSIX concept.

A supervisor should prefer **process handle/wait APIs** it directly owns rather than scraping a PID from logs and signaling it much later.

### 6.6. Sending Signals to Threads

POSIX provides thread-directed signal APIs depending on implementation support; in POSIX threads you may encounter `pthread_kill`. This differs from process-directed signals, and is likewise **not a direct way to force a thread to run an arbitrary callback**.

In Python, `signal.pthread_kill`, where available on supporting platforms, relates to thread/kernel-level signals, but Python-level callbacks still follow interpreter rules; do not use it as a mechanism to make Python handlers run inside an arbitrary worker thread.

### 6.7. Before Stopping a Real Service

Check:

- Do you have the **right PID or service instance**?
- Is the service in production, staging, or development?
- Is there a **supervisor/system manager/orchestrator** whose API should receive the stop request instead of raw signals?
- Are there **child processes** or a process group requiring ordered shutdown?
- Can traffic be shifted to another instance first?
- What is the deadline/grace period and how will complete termination be verified?

This is a critical operational rule: signals are control tools affecting **real processes and real data**, not merely demo calls.

## 7. Process Termination and Exit Status Codes

### 7.1. Normal Exit, Abnormal Exit, and Signaled Termination

In the POSIX model, a process can:

- **Normal exit:** `return` from `main`, call `exit`, or use the corresponding runtime mechanism.
- **Fast exit via low-level API:** `_exit` or `_Exit` in appropriate contexts; skips high-level `exit` cleanup steps.
- **Terminated by signal:** default action or uncatchable signal, with the signal reason recorded for wait mechanisms.
- **Forcibly stopped by system event:** e.g., OOM killer; on Linux this often manifests as `SIGKILL` termination, though the trigger source must be determined from appropriate logs/counters.

An application cannot always print "cleaning up" before dying. If the kernel or hardware halts execution abruptly, application code **cannot resume to finish remaining work**.

### 7.2. What Does Exit Status Mean?

By convention across most POSIX tools:

- Exit status **0** generally means **success**.
- **Nonzero** status typically indicates an error or an application-defined outcome.
- Termination by signal must be distinguished from **an application deliberately returning a code**.

A program may assign specific meanings, such as 2 for misuse, yet **there is no universal error-number map across all applications**. With `exit(code)`, the low-order bits of the status are passed to wait mechanisms per POSIX rules; do not assume arbitrary large or negative integers are preserved unchanged in the shell.

### 7.3. Child Wait Status Is a Structured Value

In C/POSIX, a parent calling `wait`/`waitpid` receives a **wait status**. Macros inspect it:

| Macro | Meaning |
| --- | --- |
| `WIFEXITED(status)` | Did the child terminate normally? |
| `WEXITSTATUS(status)` | Exit code when `WIFEXITED` is true |
| `WIFSIGNALED(status)` | Was the child terminated by a signal? |
| `WTERMSIG(status)` | Signal name/number that terminated the child when `WIFSIGNALED` is true |
| `WIFSTOPPED(status)` | Is the child currently reported stopped per wait options? |
| `WSTOPSIG(status)` | Signal that stopped the child when stopped |
| `WIFCONTINUED(status)` | Was the child reported continued if environment/options support it? |

**Never** read `WEXITSTATUS` when `WIFEXITED` is false. A child killed by `SIGKILL` did not "return exit code 9"; in the wait model it was **terminated by signal**, and a shell/runtime may translate that into its own display code.

### 7.4. Shell Convention `128 + signal`

In many Unix-like shells, when a job is terminated by a signal, `$?` commonly displays a value like **128 + signal number** (for example, on Linux where `SIGTERM` is 15, this typically yields 143). However:

- This is a **shell-level display convention**, not direct `WEXITSTATUS` from a process calling `exit(143)`.
- Numeric signal values are **not portable** across all platforms.
- Under some shells/conditions, an application itself can return 143, creating ambiguity if looking solely at **a single exit number**.

When writing reliable supervisors, use **APIs that provide the exact process termination reason** rather than mechanically guessing from `$?`.

### 7.5. Python Example of Exit Codes

~~~python
def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("Usage: program.py <input>")
        return 2

    # Assume input validation succeeded in this example.
    print(f"Processing {argv[1]}")
    return 0


if __name__ == "__main__":
    import sys
    raise SystemExit(main(sys.argv))
~~~

This snippet illustrates `main` returning an **intentional exit code**; it does not illustrate sending signals or performing real file processing. When `SystemExit` propagates along the normal Python path, the program can execute some runtime cleanup; it is **not equivalent** to `SIGKILL`.

### 7.6. `exit` vs `_exit` on POSIX

In C on POSIX:

- `exit(status)`: terminates through C-library steps, running registered `atexit` handlers and handling streams per library contract.
- `_exit(status)` (or `_Exit` depending on environment): terminates the process **without running high-level cleanups such as `atexit` and stream flushing performed by `exit`**.

`_exit` is often important in the **child branch after `fork`** when `exec` fails, avoiding duplicate runs of parent cleanups or unsafe code after fork in multithreaded programs.

In Python, `os._exit` exits immediately via the low-level API, **bypassing normal Python cleanup**. Do not use it as a default way to stop a service; understand why cleanup layers must be skipped before using it.

### 7.7. Uncaught Exceptions and `finally`

In Python, when an exception passes through a `try` block with `finally`, the `finally` clause normally runs during unwinding:

~~~python
def process_record() -> None:
    resource_open = True
    try:
        raise ValueError("Invalid data")
    finally:
        if resource_open:
            print("Cleanup in finally")
~~~

However, `finally` is **not a guarantee that runs when a process dies from `SIGKILL`, power loss, or hardware failure**. An exception can also occur inside cleanup itself, and there are runtime terminations that do not follow normal unwinding.

### 7.8. Process Termination Does Not Mean Every Thread Finished Its Work

When a process terminates, remaining threads within it are stopped by OS mechanics; they are **not guaranteed** to have drained queues or flushed private buffers. If a service has multiple worker threads, **coordinated shutdown** is needed before the main thread decides to exit the process.

A Python daemon thread or background task can be cut off abruptly while the interpreter shuts down per runtime policy. Do not treat "the main function returned" as proof that all background work finished; **join/wait/ack** explicitly by design.

## 8. Child Processes, SIGCHLD, Zombie, and Orphan

### 8.1. Parent–Child Relationship

On POSIX, a process can create child processes; Unix-like systems traditionally use the **fork/exec** model, though modern APIs may use optimizations or higher-level abstractions.

~~~text
Parent process
    |
    +---- Child A (running)
    |
    +---- Child B (terminated)
    |
    +---- Child C (running)
~~~

The parent is responsible for handling managed children's status according to OS rules. If a child terminates and the parent does not collect its status in an environment requiring wait, a **zombie** entry can remain.

### 8.2. Zombies No Longer Execute Code

A **Zombie process** is a child process that has terminated whose **exit status has not yet been collected**. The kernel has freed most regular execution resources, retaining minimal information such as PID/status so the parent can call `wait`.

Difference from a hung process:

| Property | Zombie | Running process that is hung/waiting |
| --- | --- | --- |
| Executing application code? | No | May be waiting, may resume |
| Need `SIGKILL` to stop code? | No; code already finished | May be considered per procedure |
| Can status be collected via `wait`? | Yes if parent still has appropriate relationship/permissions | Only once terminated or per wait events |
| Core resolution | Parent/supervisor **reaps** | Analyze I/O/locks/CPU and apply stop policy |

**Do not send SIGKILL to a zombie hoping it will exit a second time.** If many zombies accumulate, investigate why the parent is not calling wait or why init/subreaper is not reaping adopted children.

### 8.3. SIGCHLD Is a Notification, Not a Replacement for Wait

`SIGCHLD` is normally generated when a child undergoes relevant state changes. However, it **does not carry the full history of every child** in a way that guarantees a single handler invocation per child.

A common pattern is:

1. Upon receiving `SIGCHLD`, set a **reap needed** flag or wake up the event loop.
2. In an appropriate normal context, call `waitpid(-1, ..., WNOHANG)` in a loop to reap **all children with waiting status**.
3. Stop looping when no more children are immediately reapable, handling `EINTR`/`ECHILD` appropriately.

Because standard signals can be **coalesced**, one delivery of `SIGCHLD` can correspond to **multiple terminated children**. Calling wait once and returning is an easy way to leak zombies.

### 8.4. An Orphan Is a Living Process Without Its Original Parent

An **orphan process** is a living process whose original parent has terminated. On Linux and many Unix-like systems, an orphan can be **reparented** to an init process or a process designated as a **subreaper** according to OS rules.

**Orphan does not mean zombie.** An orphan can keep running normally. When it eventually terminates, the appropriate adopting process can collect its status. Adoption mechanics depend on **PID namespaces/containers** and the specific OS.

### 8.5. A Process Tree Is Not Automatically Killed When the Parent Dies

On POSIX, **the parent's death does not guarantee every child/grandchild also dies**. Children may keep running, change parent, and retain their sockets/file handles.

In a service needing to stop an entire process tree, the supervisor must decide:

- Should children be started in a **process group/session/job object** for collective control?
- Do children have their own shutdown protocol?
- Who is responsible for waiting on children and collecting exit statuses?
- Are there shutdown deadlines and fallbacks for stuck children?

When left unspecified, a restart can leave **orphaned workers still processing data**, causing duplicate updates or holding ports/resources unexpectedly.

### 8.6. Python Example Waiting for a Child with `subprocess`

~~~python
import subprocess
import sys


def run_child() -> int:
    completed = subprocess.run(
        [
            sys.executable,
            "-c",
            "print('child completed')",
        ],
        check=False,
        capture_output=True,
        text=True,
        timeout=5,
    )
    assert completed.stdout.strip() == "child completed"
    return completed.returncode


assert run_child() == 0
~~~

This code can be **run by learners in a normal Python environment**, not a process launched during authoring of this lesson. `subprocess.run` waits for the child process to complete and collects status via the runtime API. If the child is terminated by a signal on POSIX, `subprocess`'s `returncode` attribute may be **negative equal to the signal number**; on Windows the rules differ.

### 8.7. `waitpid` and `WNOHANG`

`waitpid(pid, &status, 0)` usually blocks waiting for a specific child to exit or produce an appropriate event; `waitpid(-1, &status, WNOHANG)` is commonly used to **poll** child status without blocking if no child is ready yet.

Return values to handle:

- **Positive PID:** a child's status was collected.
- **0:** with `WNOHANG`, matching children exist but none have status waiting yet.
- **−1:** error, such as `ECHILD` if no matching children exist, or `EINTR` if interrupted under applicable conditions.

A system must distinguish **"no matching child to wait on"** from **"children exist but haven't exited yet"**, and must not call wait from multiple uncoordinated places racing to collect the same child status.

### 8.8. PID 1 in Containers and Reaping Responsibility

On Linux, PID 1 inside a **PID namespace** plays a special role: it is the init of that namespace, can become the adopter of orphans, and must collect child statuses. If an application runs as PID 1 in a container without handling/reaping children it owns or adopts, it can cause **accumulating zombies**.

Many container setups use an **init wrapper** to forward signals and reap children. However, exact behavior depends on the image, entrypoint, runtime, and orchestrator; do not assume every container has an init wrapper or that every `docker run` invocation solves signal forwarding automatically.

### 8.9. Example: Signaling Only the Parent May Not Stop the Tree

~~~text
Supervisor
  |
  +-- Parent service  <--- receives SIGTERM
         |
         +-- Worker A
         +-- Worker B
~~~

If the Parent service simply calls `exit(0)` immediately upon receiving `SIGTERM`, A and B may keep running and get reparented unless system policies/relationships stop them. A controlled shutdown typically requires the parent to:

1. Stop spawning new children.
2. Notify/coordinate stopping for workers A/B.
3. Wait for children within a deadline.
4. Reap and collect exit statuses.
5. Report children that failed to stop in time for supervisor handling.

## 9. Resource Reclamation: What Does the Kernel Do and What Must the Application Do?

### 9.1. Resources the Kernel Can Reclaim When a Process Dies

When a process actually terminates, the kernel typically handles process-bound resources per the OS model:

- Virtual address space and process-private mappings.
- File descriptors/handles in the process table.
- Socket descriptors and corresponding endpoint state when no other owners remain.
- Process threads and scheduling structures.
- Kernel references to file objects, memory objects, and certain other resources.

However, **closing a file descriptor does not equal deleting the file**, and **process death does not mean all system resources vanish** if still held by another process, kernel subsystem, or object with an independent lifetime.

### 9.2. Why Closing an FD Does Not Delete a File

A **file descriptor** is a per-process handle/pointer to a kernel resource. A file on a filesystem is an object with a name and metadata, having a different lifetime from an FD.

~~~text
Process A ─ FD 3 ─┐
                  ├── Open file description ── File data on filesystem
Process B ─ FD 8 ─┘
~~~

This diagram illustrates just one case with a **shared open file description**, such as after `fork` or duplication; two separate `open` calls can create two distinct open file descriptions. When A dies, A's FD is closed; B can continue using the resource it still holds.

There is no general rule that "a file name is automatically deleted when a process closes the last FD," unless the application unlinked it or used a temporary-object type with that lifetime.

### 9.3. File Buffers and Data Durability

An application can involve multiple buffering layers:

~~~text
Application generates data
    |
    v
Library/runtime buffers
    |
    v
Kernel page cache / buffers
    |
    v
Storage device / filesystem
~~~

Library **flush** operations push data from user-space buffers to the kernel per API, without necessarily guaranteeing durability on the physical device. Calls like `fsync` or filesystem transaction mechanisms serve specific durability roles depending on system and storage type.

If a process receives `SIGKILL` while data remains in user-space buffers not yet sent to the kernel, those bytes may **never be written**. Even when an application exits normally and flushes successfully, **power loss** imposes different durability constraints; you must understand the filesystem/storage contract.

### 9.4. The Kernel Does Not Automatically Roll Back Business Changes

An application processing a payment might:

1. Call an external service to create a charge.
2. Update the orders table.
3. Send a user notification.
4. Record completion status.

If the process dies midway through these steps, the kernel reclaiming RAM/FDs **cannot undo actions already taken in external services**. You need **transactions, idempotency keys, controlled retries, compensation mechanisms, or workflow state machines**.

This is a fundamental distinction between **resource reclamation** and **business consistency**.

### 9.5. Database Transactions When Connections Close

If a process dies and a DB connection drops, the database can detect the disconnect and handle uncommitted transactions per DB rules. Many DBMSs will roll back uncommitted transactions, yet:

- Detection of the disconnection can be delayed.
- A transaction that already **committed** is not automatically rolled back just because the client process died immediately afterward.
- The client may not know whether commit succeeded if disconnected right at the commit boundary.
- External side effects outside the DB (email, HTTP, queues) are usually **not part of the same transaction**.

Therefore, crash recovery must inspect **durable state/transaction outcomes**, rather than concluding "the process died, so the DB definitely hasn't changed."

### 9.6. Network Sockets and Peer Connections

The kernel closes process sockets when appropriate, yet a peer across the network **does not necessarily learn immediately**. TCP, proxies, load balancers, and application protocols have their own timeouts and keepalives. A connection may still appear active to the peer until network state is detected.

For graceful server shutdown, you generally need to:

- Stop accepting **new connections/requests** at the appropriate layer.
- Wait for in-flight requests within a deadline.
- Close connections per protocol while opportunity remains.
- Signal the load balancer/supervisor that the instance is **draining/not ready** if supported.

When a process is killed abruptly, there is no guarantee the peer received a **clean application-level close notification**.

### 9.7. Things Not Automatically Cleaned Because They Are Not Owned Solely by the Process

| Resource or side effect | Fully auto-cleaned by kernel on death? | Mechanism required? |
| --- | --- | --- |
| Private process memory | Normally yes, per OS mechanics | Do not rely on callbacks for business correctness |
| Open FDs owned solely by process | Normally closed on termination | Flush/commit beforehand if durability needed |
| Named temporary files on disk | **Not deleted by default** | Cleanup job, temp file policy, atomic rename |
| Committed DB records | **No** | New transaction or compensation if needed |
| Sent emails | **No** | Idempotency, delivery workflow/state |
| Published messages | **No** | Acknowledgment and retry semantics |
| Provisioned cloud resources | **No** | TTL/lease/reconciler/cleanup API |
| Living child processes | **Not guaranteed** | Process group/job/supervisor, wait/reap |
| Locks in process memory | Lost with process | Protect via transactions/distributed locks where needed |
| Locks/leases in external services | Depends on service/lease | TTL, fencing tokens, controlled release |

A resource may be **reclaimed at one layer** by the kernel while still leaving artifacts or obligations at another layer. For instance, a closed socket descriptor does not mean **the client's request completed**.

### 9.8. Limitations of RAII, Context Managers, and `finally`

Tools like **RAII (C++)**, **`with`/context managers (Python)**, **`defer` (Go)**, and **`finally`** assist cleanup along **normal control paths or language-level unwinding**.

~~~python
from pathlib import Path


def write_report(path: Path, content: str) -> None:
    with path.open("w", encoding="utf-8") as stream:
        stream.write(content)
    # File is closed upon normal exit from with.
~~~

A context manager ensures `close` is called when leaving the block under its rules, but **does not guarantee `fsync`**, does not create an atomic update of the report, and does not run if the process dies from `SIGKILL` or power loss. If the report needs **atomic** updating, use a **temp file on the same filesystem + flush/fsync per policy + atomic rename where OS/filesystem support it**, noting separate requirements for directory metadata durability.

### 9.9. Temporary Files and Conditional Cleanup

If a program writes a temp file and crashes before deleting it, the temp file may remain. Design for this:

1. Place temp files in a dedicated directory with appropriate policies/permissions.
2. Use non-colliding names and avoid security races on file creation.
3. Have a mechanism to clean abandoned files by **age or job state**.
4. Never delete another process's file based purely on similar naming.
5. Record metadata necessary to recover or cancel transactions.

Never assume `finally: unlink(path)` always runs if the machine loses power.

## 10. Graceful Shutdown: Turning a Signal into a Shutdown Protocol

### 10.1. Why Is an Explicit Shutdown State Needed?

A service may be doing many things: receiving requests, reading from message queues, executing transactions, writing logs, recording metrics, and managing child workers. If it simply receives `SIGTERM` and immediately calls `exit`, it can abort work mid-flight even when ample time existed to stop safely.

Instead of treating a signal as **"stop immediately,"** treat it as an **event requesting a state transition**:

~~~mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> RUNNING: Initialization complete
    RUNNING --> DRAINING: Shutdown requested
    DRAINING --> STOPPING: No in-flight work or deadline expired
    STOPPING --> EXITED: Cleanup and child reaping complete
    DRAINING --> FAILED: Cannot preserve invariants
    STOPPING --> FAILED: Cleanup failed
    FAILED --> EXITED: Exit with error status
    EXITED --> [*]
~~~

Here **RUNNING/DRAINING/STOPPING** are **application** states, not standard kernel process states. Other names can be chosen, as long as permissions and behaviors in each state are clearly defined.

### 10.2. Typical HTTP Server Shutdown Steps

1. **Receive stop notification** from signal handler/supervisor.
2. **Transition readiness to not ready** or notify load balancers to stop sending new traffic per system protocol.
3. **Stop accepting new requests** and decide how to handle keep-alive connections.
4. **Drain**: finish in-flight requests within the time budget.
5. **Stop background jobs**, checkpointing or returning unfinished work to the queue if protocol allows.
6. **Commit/roll back** transactions according to actual outcome; do not leave half-finished state.
7. **Flush/close** logs, buffers, sockets, file handles, and service connections.
8. **Stop and wait/reap child processes** owned by the service.
9. **Exit** with an appropriate status so the supervisor observes the outcome.

The order may vary by application. For instance, you should stop consuming queue messages **before** waiting on in-progress jobs; conversely, an administrative status connection might remain open until late in shutdown to report progress.

### 10.3. Safe Stopping Points and Business Invariants

Not every line of code is a safe stopping point. Consider a transaction:

~~~text
Read order
  → check inventory
  → deduct inventory
  → record payment status
  → commit
~~~

If asked to stop between deducting inventory and committing, the program must ensure the **transaction is either fully committed or rolled back** per DB rules. It cannot simply decide "SIGTERM received, skip the remaining steps" and assume the system is consistent.

By contrast, a loop processing independent files can define **checkpoint boundaries after each file**; on shutdown, stop picking up new files and let the current file complete, or record retryable state.

### 10.4. Deadlines Make Graceful Shutdown Bounded

A controlled shutdown cannot always wait forever. A supervisor may apply:

- **Grace period** \(G\): total time allowed for the application to stop on its own.
- **Per-request/worker deadline**: maximum time to wait for each activity.
- **Escalation policy**: upon expiration, the supervisor may forcibly terminate the process per platform capabilities.

Example **hypothetical** timeline:

~~~text
t = 0s:   SIGTERM / stop request
t = 1s:   stop accepting new requests, switch not-ready
t = 2-15s: drain remaining requests
t = 16s:  write checkpoints, close connections and logs
t = 20s:  supervisor checks if exited
t > 20s:  if still running, escalation policy may apply
~~~

This is an **illustrative schedule**, not default timings for Kubernetes, Docker, or systemd. Actual grace periods depend on configuration and supervision tools.

### 10.5. Repeated Signals During Shutdown

An application should define what happens if a second `SIGTERM` arrives:

- **Idempotent:** if already in DRAINING, do not initiate a second overlapping shutdown sequence.
- Optionally record the second request to **shorten the deadline** if designed into system policy.
- Never start two concurrent cleanup flows over the same resources.
- Do not treat consecutive signals as independent tasks to process one by one.

This is a **state machine**, not "every time a signal arrives, call close on everything from scratch."

### 10.6. Stop Notification and Cleanup Execution Must Be Decoupled

Preferred pattern:

~~~text
Signal handler
      |
      v
Set flag / send minimal shutdown event
      |
      v
Main loop or supervisor thread detects
      |
      v
Transition RUNNING → DRAINING → STOPPING
      |
      v
Cleanup in normal context, with clear timeouts and errors
~~~

If a low-level handler immediately calls **`malloc`, `printf`, logging, mutex locks, HTTP calls, or DB close**, it can interrupt that very library mid-operation and deadlock itself. That is why understanding **async-signal-safety** is essential.

### 10.7. Close Work Intake Before Draining

For a worker consuming from a queue:

~~~text
RUNNING:
  receive messages A, B, C...

SIGTERM:
  stop consuming new messages
  process or checkpoint in-flight message
  only ACK once result is durable per contract
  close consumer
  exit
~~~

If a message is ACKed **before** its outcome is durably recorded and the process is killed, the message's effect can be **lost**. If the outcome is recorded yet the process dies **before ACK**, the message can be redelivered, causing **duplicate processing**. Therefore you need **idempotency, transactions, or deduplication**; signals only notify shutdown—they do not provide exactly-once guarantees.

### 10.8. Graceful Shutdown Cannot Replace a Crash Recovery Strategy

A process can die from `SIGKILL`, OOM, or power loss with **no graceful signal handled**. Thus a reliable system requires:

1. **Durable data** at clear checkpoints/transactions.
2. **Idempotent operations** or a way to detect work already completed.
3. **Bounded retries** and error classification.
4. **Leases/timeouts** so external resources are not held indefinitely.
5. **Reconciliation** to repair inconsistent state after a crash.

Graceful shutdown reduces risk and improves operations, but **post-crash correctness must be designed independently**.

## 11. Python Example: Stop Request via SIGTERM/SIGINT

### 11.1. Purpose and Environmental Scope

This example illustrates a **simple, single-threaded worker** running in a Python environment supporting `SIGTERM` and `SIGINT` in standard POSIX style. It **does not send signals to any PID**; learners can run their own program in an isolated test environment and stop it using platform-appropriate mechanisms.

Design:

- Handler only **records the shutdown request**.
- Main loop **reads the flag** and decides when to stop working.
- `finally` cleans up resources along the normal exit path.
- Do not use `SIGKILL` to test graceful cleanup.
- Includes an iteration bound so the example finishes on its own if no signal is sent, avoiding an unnecessary infinite loop.

### 11.2. Complete Illustrative Code

~~~python
import signal
import time
from dataclasses import dataclass


@dataclass
class State:
    shutdown_requested: bool = False
    processed: int = 0


def run_worker(max_items: int = 10) -> State:
    """Simulates work processing; creates no real child or network I/O."""
    state = State()

    def request_shutdown(signum, frame) -> None:
        # Keep handler minimal; do not perform cleanup or I/O here.
        state.shutdown_requested = True

    previous_term = signal.signal(signal.SIGTERM, request_shutdown)
    previous_int = signal.signal(signal.SIGINT, request_shutdown)

    try:
        while state.processed < max_items:
            if state.shutdown_requested:
                break

            # One simulated unit of work, time-bounded.
            time.sleep(0.1)
            state.processed += 1

        return state
    finally:
        # Normal Python context, not a C signal handler.
        # Place real file/queue/transaction closing logic here if any.
        signal.signal(signal.SIGINT, previous_int)
        signal.signal(signal.SIGTERM, previous_term)


if __name__ == "__main__":
    final_state = run_worker()
    print(
        "Processed:", final_state.processed,
        "Shutdown requested:", final_state.shutdown_requested
    )
~~~

**Implementation warning:** `signal.signal(...)` in Python must be called in the **main thread of the main interpreter** under current Python rules. Calling `run_worker` from another thread can raise an error. This example assumes invocation from the main thread.

### 11.3. Why Only Set a Flag?

When `request_shutdown` runs, it merely flips state on a simple object. **Do not open files, make HTTP calls, write to DBs, or join threads** inside this callback. The main loop takes responsibility for stopping at a **safe boundary between work units**.

Real-world patterns can use `threading.Event` or event-loop wake-up mechanisms while respecting runtime contracts. The fact that a Python-level callback executes on the main thread does not make it suitable for **blocking for tens of seconds**.

### 11.4. Limitations of This Example

The example above does not solve every scenario:

- If code is blocked inside a long C extension call without returning to Python signal check points, callback execution can be **delayed**.
- If `time.sleep` or other system calls are interrupted by a signal, the runtime may handle/retry them per its rules.
- If shutdown needs to **wake up immediately** from an unbounded socket wait, a bare flag may be insufficient; you need a self-pipe, socket wakeup, event-loop signal handlers, or appropriate timeouts.
- If a worker handles multi-step transactions, it needs **checkpoints** for safe stopping.
- On `SIGKILL`, Python's `finally` **does not run because of that signal**.

What to learn is the **architecture separating the handler from processing flow**, not using this simulated worker verbatim as a production daemon.

### 11.5. Handling Default Python `KeyboardInterrupt` vs Custom Handler

When a regular Python program runs **without overriding** the SIGINT handler, Ctrl+C normally causes Python to raise `KeyboardInterrupt` in the main thread. You can write:

~~~python
def work() -> None:
    try:
        while True:
            perform_one_unit_of_work()
    except KeyboardInterrupt:
        request_shutdown_in_application()
    finally:
        cleanup_resources()
~~~

Names `perform_one_unit_of_work`, `request_shutdown_in_application`, and `cleanup_resources` are undefined **pseudocode**. They illustrate where application code participates in shutdown. Once a custom SIGINT handler is installed solely to set a flag, **do not also expect the default `KeyboardInterrupt`**.

### 11.6. Python `atexit` and Limits Under Signals

The `atexit` module lets you register callbacks run when Python **exits normally under interpreter conditions**. However, `atexit` does not run reliably when the process exits via:

- `SIGKILL`.
- A terminating signal not handled through Python's normal shutdown path.
- `os._exit`.
- Fatal crash or power loss.

Using `atexit` for **convenience cleanup** can be reasonable, yet it is not a sufficient sole mechanism to guarantee **financial transactions, queue acknowledgments, or durable data**.

### 11.7. Context Manager Example for Closing Files

~~~python
from pathlib import Path
from typing import Iterable


def write_all_lines(path: Path, lines: Iterable[str]) -> None:
    with path.open("w", encoding="utf-8") as stream:
        for line in lines:
            stream.write(line)
    # Exiting with normally: stream is closed.
~~~

This code is safer than forgetting `close` along normal exception paths. Still, if the process is killed abruptly mid-loop, the file can be **partially written**. To ensure readers see only a complete version, design **atomic replace, transactions, or versioned output**, not relying solely on `with`.

## 12. POSIX C Example: `sigaction` and Race-Free Signal Waiting

### 12.1. Why Use `sigaction` Instead of `signal`?

On POSIX environments, `sigaction` provides a clearer interface to register a handler, specify a mask while the handler runs, and choose flags such as `SA_RESTART`. The classic C `signal()` API has historical cross-system differences and is not a good choice for explaining modern POSIX behavior in detail.

The following example uses:

- `sigaction` to register a handler for `SIGTERM` and `SIGINT`.
- `volatile sig_atomic_t` to pass a **minimal** state flag from the handler.
- `sigprocmask` to temporarily block both signals while testing the flag.
- `sigsuspend` to **temporarily unmask and atomically wait**, avoiding a check-then-sleep race.

It is an **illustrative POSIX single-threaded program**; it has no real network/DB/thread pool and is not a complete production daemon.

### 12.2. Self-Contained C Code

~~~c
/* File: graceful_posix.c — POSIX, single-thread example. */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

static volatile sig_atomic_t stop_requested = 0;

static void on_stop_signal(int signum) {
    (void)signum;
    /* Do not call printf(), malloc(), lock mutexes, or call DB here. */
    stop_requested = 1;
}

int main(void) {
    sigset_t blocked, previous_mask, wait_mask;
    struct sigaction sa;

    if (sigemptyset(&blocked) == -1 ||
        sigaddset(&blocked, SIGTERM) == -1 ||
        sigaddset(&blocked, SIGINT) == -1) {
        perror("prepare signal set");
        return 1;
    }

    /* Block before configuring and checking state. */
    if (sigprocmask(SIG_BLOCK, &blocked, &previous_mask) == -1) {
        perror("sigprocmask");
        return 1;
    }

    memset(&sa, 0, sizeof sa);
    sa.sa_handler = on_stop_signal;
    if (sigemptyset(&sa.sa_mask) == -1) {
        perror("sigemptyset");
        return 1;
    }
    sa.sa_flags = 0;
    if (sigaction(SIGTERM, &sa, NULL) == -1 ||
        sigaction(SIGINT, &sa, NULL) == -1) {
        perror("sigaction");
        return 1;
    }

    /* Temporarily unblock TERM/INT while sigsuspend waits. */
    wait_mask = previous_mask;
    if (sigdelset(&wait_mask, SIGTERM) == -1 ||
        sigdelset(&wait_mask, SIGINT) == -1) {
        perror("sigdelset");
        return 1;
    }

    while (!stop_requested) {
        if (sigsuspend(&wait_mask) == -1 && errno != EINTR) {
            perror("sigsuspend");
            return 1;
        }
    }

    /* Cleanup step runs outside the signal handler. */
    puts("Stop requested; normal cleanup goes here.");
    if (sigprocmask(SIG_SETMASK, &previous_mask, NULL) == -1) {
        perror("restore signal mask");
        return 1;
    }
    return 0;
}
~~~

This snippet illustrates the **waiting mechanism**; cleanup is a simulated `puts`. Waiting on a signal does not by itself build a server capable of handling concurrent requests. In a real application, the main loop must coordinate an **event loop, worker threads, timers, and safe stopping points**.

### 12.3. Why Does This Avoid the `pause` Race?

Between checking `stop_requested` and calling `sigsuspend(&wait_mask)`, both signals are **blocked** in this single thread, so an arriving signal remains pending without **running the handler yet**. When `sigsuspend` **swaps the mask and enters wait atomically**, the eligible pending signal is delivered, the handler sets the flag, and `sigsuspend` returns. The loop sees the flag.

If using `pause()` while the signals are unblocked, a window can open between **reading the flag** and **entering wait** where the signal is already handled before `pause` executes.

### 12.4. What Can `sig_atomic_t` and `volatile` Do?

In the C handler model, a `volatile sig_atomic_t` variable is an appropriate way to communicate **one small flag** between a handler context and the interrupted execution stream. However:

- It is not a full substitute for **mutexes or C atomics in multithreaded designs**.
- It does not provide atomicity across a **multi-field transaction**.
- `volatile` does not act as a general memory barrier and does not solve shared-memory races in general.
- Setting a flag does not automatically wake all blocking I/O calls.

For multithreaded programs, adopt a consistent model such as **blocking signals across threads + a dedicated signal-waiter thread**, paired with the runtime/language's synchronization primitives.

### 12.5. Async-Signal-Safety: Which Operations Must Be Avoided?

In a C/POSIX signal handler, operations not guaranteed async-signal-safe can cause deadlocks or corrupted state if they interrupt a library operation already in progress. Examples **not** to run in a handler:

~~~c
/* UNSAFE PSEUDOCODE inside an async signal handler: */
/* printf("Stopping..."); */
/* malloc(4096); */
/* pthread_mutex_lock(&global_lock); */
/* update_database(); */
/* flush_application_logs(); */
~~~

Certain system calls such as `write(2)` are defined by POSIX as async-signal-safe within specific limits and conditions, so a low-level handler can write **one byte to a pre-prepared self-pipe** to wake an event loop. Even with `write`, you must consider full pipes, `EAGAIN`, preserving `errno`, and pipe closure. For introductory code, **only setting a flag** is much easier to reason about.

### 12.6. Restoring the Signal Mask and Handling Errors

The example restores the old mask on the success path. In a complete application, if any setup step fails **after blocking signals**, appropriate cleanup branches must restore altered state when continuing to run or returning errors inside a long-lived process.

The example intentionally exits the process with an error code on setup failure, so it does not fully restore handler/mask state along every error branch. That is a **documented limitation**, not a library-function pattern suitable for repeated calls within a process.

### 12.7. Implementing the Same Idea with `sigwait`

In multithreaded programs, an alternative is blocking SIGTERM/SIGINT in workers and dedicating one thread calling `sigwait` to receive them synchronously:

~~~text
Main thread:
  block TERM, INT
  create worker threads (masks inherited per POSIX rules)
  create signal-waiter thread

Signal-waiter:
  wait using sigwait
  send STOP request to coordinator via thread-safe queue

Coordinator:
  transition state RUNNING → DRAINING
  stop/join workers within deadline
  cleanup and exit
~~~

This is an **algorithmic diagram**, not complete C code. Selecting the specific signals and setting the mask before spawning threads are critical preconditions; if a worker accidentally unmasks a signal, it may receive the signal outside the intended design.

## 13. Parent Controlling Children: Terminate → Wait → Kill on Timeout

### 13.1. Three Phases of Stopping a Child

A parent process can manage a child using a policy:

1. **Request graceful stop** using the appropriate API.
2. **Wait** with a deadline long enough for child cleanup.
3. If expired, **force termination** per platform, then **wait/reap** so no zombie remains.

Crucially: **sending a signal does not replace waiting**. The parent still must verify the child exited and collect its status. A child can also exit on its own while the parent prepares to signal it; that is a **race that must be handled**.

### 13.2. Python `subprocess` Example

~~~python
import subprocess


def stop_child(
    child: subprocess.Popen,
    graceful_seconds: float = 3.0,
    forced_wait_seconds: float = 2.0,
) -> int:
    """Stop a child created and owned by the caller.

    POSIX: terminate typically sends SIGTERM, kill typically sends SIGKILL.
    Windows: both APIs have platform semantics different from POSIX.
    """
    if graceful_seconds < 0 or forced_wait_seconds < 0:
        raise ValueError("Timeout cannot be negative")

    if child.poll() is not None:
        return child.returncode

    try:
        child.terminate()
    except ProcessLookupError:
        # Child may have just terminated in a race window.
        pass

    try:
        return child.wait(timeout=graceful_seconds)
    except subprocess.TimeoutExpired:
        child.kill()
        # If timeout still occurs here, caller/supervisor must
        # handle it and must not pretend the child was reaped cleanly.
        return child.wait(timeout=forced_wait_seconds)
~~~

This example **creates no child and stops no real process**. It illustrates a function operating on a `subprocess.Popen` object already owned by the caller. Never attach this function to an arbitrary PID scraped from the system.

### 13.3. Limitations of the Code Above

- `child.terminate()` on POSIX typically sends `SIGTERM`; on Windows `terminate()` uses **`TerminateProcess`** per Python's API, which does not share POSIX SIGTERM handler semantics.
- `child.kill()` on POSIX typically sends `SIGKILL`; on Windows `kill()` likewise relies on termination per API.
- If the child **cannot exit** under current kernel conditions within the forced-stop deadline, `wait` can still time out; do not claim cleanup succeeded.
- The function controls only **one direct child**; it does not automatically handle an entire process tree.
- A production program must ensure **reading/closing stdout/stderr pipes** so it does not deadlock if the child writes beyond buffer capacity.

If a parent spawns a subprocess with `stdout=PIPE`/`stderr=PIPE` and never reads while the child writes significant data, the child can **block on a full pipe**, preventing it from ever reaching its shutdown check. Use `communicate`, async stream reading, or file redirection as appropriate.

### 13.4. Read the Exit Reason Instead of Guessing

In Python/POSIX, negative `Popen.returncode` normally indicates termination by the corresponding signal, while non-negative values are exit codes per the interface. Yet to identify **who sent the signal** or why the kernel killed the process, `returncode` **is insufficient**. Combine kernel logs, supervisor logs, audit events, OOM metrics, and application state.

For example, a `SIGKILL` exit may come from an **operator, supervisor, OOM killer, or another source** depending on system state. Never log "OOM" purely from seeing `SIGKILL`.

### 13.5. Waiting for Children and Collecting Status in C

~~~c
/* POSIX snippet: reaper running outside async signal handler. */
#include <errno.h>
#include <stdio.h>
#include <sys/types.h>
#include <sys/wait.h>

static void reap_available_children(void) {
    for (;;) {
        int status = 0;
        pid_t pid = waitpid(-1, &status, WNOHANG);

        if (pid > 0) {
            if (WIFEXITED(status)) {
                printf("child %ld exit code %d\n",
                       (long)pid, WEXITSTATUS(status));
            } else if (WIFSIGNALED(status)) {
                printf("child %ld signal %d\n",
                       (long)pid, WTERMSIG(status));
            }
            continue;  /* More children may have exited. */
        }
        if (pid == 0) {
            break;     /* Children exist, none with status ready. */
        }
        if (errno == EINTR) {
            continue;
        }
        if (errno != ECHILD) {
            perror("waitpid");
        }
        break;         /* No remaining matching children or error. */
    }
}
~~~

This is an **illustrative helper**, not a full C program with `main`. It can be called from an event loop or another place **outside an async-signal handler** when child status changes are indicated. In a multithreaded system, coordinate where `wait` is called so two components do not **race to collect the same child's status**.

### 13.6. Why `while waitpid` Instead of `if`?

If three children exit close together while `SIGCHLD` is blocked, the kernel may leave only **a single pending standard SIGCHLD**. Upon receiving the signal, calling `waitpid` only once reaps one child and leaves two as zombies.

Looping `waitpid(-1, ..., WNOHANG)` continues collecting **all ready statuses**, then returns to the event loop. When no children are ready, it does not block because `WNOHANG` is passed.

### 13.7. A Supervisor May Need Multi-Phase Coordination

~~~mermaid
flowchart TD
    A["Supervisor decides to shut down"] --> B["Request child to stop"]
    B --> C{"Did child exit within grace period?"}
    C -->|"Yes"| D["wait/reap and record exit status"]
    C -->|"No"| E["Force-kill per policy"]
    E --> F{"Terminated by kernel and reapable?"}
    F -->|"Yes"| D
    F -->|"Not yet"| G["Report error/continue monitoring; do not claim completion"]
~~~

This is a conceptual control flow. A real supervisor must handle **PID reuse, child trees, stdout/stderr, possibly ignored signals, and errors when sending signals**, while avoiding killing unrelated processes.

## 14. Multiple Threads, Event Loops, and Race Conditions During Shutdown

### 14.1. How Do Multiple Threads in a Process Observe a Shutdown Request?

A service may contain:

~~~text
Process
  ├─ Main/coordinator thread
  ├─ Network I/O thread
  ├─ Worker 1
  ├─ Worker 2
  └─ Metrics/logging thread
~~~

Simply setting `shutdown_requested=True` in a handler does not by itself guarantee **every thread observes the new value promptly** in all languages. Visibility and synchronization rules are governed by the **memory model**. A common approach is for the coordinator to use an **atomic flag or event primitive**, then notify workers through synchronization mechanisms.

POSIX signal-delivery semantics and cross-thread synchronization are **two separate concerns**. Having one thread receive the signal properly is not enough for other workers to stop using shared resources safely.

### 14.2. Coordinator Model with a Worker Queue

~~~mermaid
flowchart TD
    A["SIGTERM arrives at process"] --> B["Signal-waiter / lightweight handler"]
    B --> C["Coordinator receives shutdown request"]
    C --> D["Stop accepting external jobs"]
    D --> E["Send stop tokens / close queue per contract"]
    E --> F["Workers complete or checkpoint jobs"]
    F --> G["Join workers within deadline"]
    G --> H["Flush logs/metrics, close connections"]
    H --> I["Exit process"]
~~~

Key contracts:

- Do not enqueue new jobs **after transitioning to DRAINING**, or define paths where intake may temporarily race and how to handle it.
- Workers must check stop tokens at **stoppable points**.
- Queues need rules for **ack, cancel, retry, and job persistence** before process exit.
- The coordinator must not `join` a thread blocked waiting on a mutex held by the coordinator itself.
- Deadlines are measured using a clock appropriate for **elapsed time**.

### 14.3. Deadlock Caused by Cleanup Inside a Handler

Suppose thread A holds mutex `L` while logging:

~~~text
Thread A:
  lock(L)
  update_shared_state()
  log()
  unlock(L)
~~~

If an **async signal handler** interrupts thread A while mutex `L` is held, and the handler itself calls `lock(L)` to write a shutdown log entry, thread A cannot proceed to `unlock(L)` until the handler returns. Meanwhile the handler waits for `L`: **self-deadlock**.

This explains why "the handler just prints one harmless message" is not always harmless in C. `printf` and logging libraries can acquire **internal locks** invisible to callers.

### 14.4. Async-Signal-Safe and Thread-Safe Are Different Properties

**Thread-safe:** a function can be called concurrently from multiple threads per its contract without data races or corrupted state.

**Async-signal-safe:** a function can be called from an async signal handler interrupting a thread at an arbitrary point per POSIX rules.

A library can be **thread-safe via mutexes** yet **not async-signal-safe**, because a handler can interrupt a thread already holding that mutex. Never infer thread-safe ⇒ safe inside a signal handler.

### 14.5. Closing Resources While Workers Still Use Them

A multithreaded shutdown hazard:

~~~text
Coordinator receives SIGTERM
  → close(database_connection)

Running worker
  → continues querying database_connection
  → errors or undefined driver state
~~~

The proper order is usually **stop accepting new work, wait/cancel workers, then close shared resources**. If early close is used to wake a blocked worker, the API must document **how close cancels blocking operations**, and workers must handle that error as a valid shutdown event.

No single resource-closing order fits every library. For example, closing a socket from another thread can have differing wakeup semantics across OSes and APIs, so verify the **library's contract** rather than relying on incidental side effects.

### 14.6. Shutting Down an Asynchronous Event Loop

In asynchronous programs, a stop request can be injected into the event loop via a runtime-supported **callback or wake-up mechanism**. The event loop:

1. Stops creating new tasks.
2. Stops accepting/consuming per protocol.
3. Sends cancellation to pending tasks if needed.
4. Waits for tasks to finish/cancel within a deadline.
5. Closes transports, connections, thread pools, and the loop.

A **cancel request** does not mean the task cancelled cleanly right away: the task may need to run `finally`, release leases, unlock mutexes, or roll back. If a task ignores cancellation because it is running blocking CPU-bound code without yielding control, the deadline may expire.

### 14.7. Python `asyncio`: Scheduling a Stop Event onto the Loop

Code **illustrating Unix with an event loop supporting `add_signal_handler`**:

~~~python
import asyncio
import signal


async def main() -> None:
    loop = asyncio.get_running_loop()
    stopping = asyncio.Event()

    def request_stop() -> None:
        stopping.set()

    loop.add_signal_handler(signal.SIGTERM, request_stop)
    loop.add_signal_handler(signal.SIGINT, request_stop)

    try:
        # In a real app, server/workers run concurrently here.
        await stopping.wait()
        # Transition state to DRAINING, stop/join jobs...
    finally:
        loop.remove_signal_handler(signal.SIGTERM)
        loop.remove_signal_handler(signal.SIGINT)


# On a supporting Unix environment:
# asyncio.run(main())
~~~

This **example is specific to platforms/event loops supporting this API**. `loop.add_signal_handler` is not available on every event loop and does not work identically on Windows. A real application must handle **inability to register handlers**, remaining task cleanup, and deadlines; this snippet only illustrates marshaling signals into a **normal loop context**.

### 14.8. Signals Arriving During Cleanup

Example:

~~~text
First SIGTERM → transition to DRAINING.
3 seconds later → flushing logs.
Second SIGTERM → handler is invoked again.
~~~

If every signal spawns a new cleanup task, two tasks can concurrently close the same socket, roll back the same transaction, or join each other. Use a **controlled one-way state transition** such as:

~~~text
RUNNING → DRAINING → STOPPING → EXITED
~~~

and inspect state before starting cleanup. If escalated shutdown on a second signal is desired, use **explicit rules** and remember standard signals can coalesce rather than serving as reliable counters.

### 14.9. Race Between Checking Liveness and Sending a Signal

In process-management code:

~~~text
if process_is_alive(pid):
    send_SIGTERM(pid)
~~~

There is a **time-of-check-to-time-of-use (TOCTOU) race**: the process can die right after the check, or its PID can be reused before the signal is sent. Rather than assuming "check first is safe," use a **process handle** owned by the parent and anti-PID-reuse APIs where supported by the platform.

This illustrates how signals connect to **concurrency and correctness reasoning**: a check's result can become stale the instant another actor modifies state.

## 15. Containers, System Managers, and Windows: Same Goal, Different APIs

### 15.1. Linux Containers Do Not Create a "New Signal System"

Linux containers use kernel mechanisms such as namespaces and cgroups; processes inside a container remain subject to Linux signal rules within their privilege/namespace scope. However, the **path of a stop request** depends on:

- Which process is PID 1 inside the container.
- Whether there is an init wrapper or shell entrypoint.
- Whether the shell **forwards signals** to the child running the service.
- Which signal the runtime/orchestrator sends and with what grace period.
- How cgroups and namespaces handle child processes when the container stops.

A container using an unsuitable shell entrypoint can cause the shell to receive the signal while **the child never gets SIGTERM as intended**. Choosing an **exec-form entrypoint** or an appropriate init wrapper is an important operational decision.

### 15.2. PID 1 Has Special Significance

Inside a Linux PID namespace, init (the namespace's PID 1) is responsible for adopting orphans and reaping children. Beyond reaping, Linux also enforces **special rules on default handling of certain signals sent to PID 1** under applicable conditions.

Therefore, do not assume an application written for a regular PID will share **all default signal behaviors** when run directly as PID 1 without explicit handlers or an init wrapper. The fix is designing explicit shutdown, testing actual signal delivery, and using an init when appropriate—never relying blindly on "sending TERM definitely kills it."

### 15.3. Orchestrators and Readiness/Draining

A rolling update flow may look like:

~~~text
Orchestrator decides to replace instance
     ↓
Remove/drain instance from new-request pool
     ↓
Send appropriate stop request or signal
     ↓
Application drains requests and cleans up
     ↓
Process exits / supervisor observes exit
     ↓
If expired: force termination per policy
~~~

**Actual order and timing are not strictly sequential**: endpoint/load-balancer updates have propagation latency, so signals and readiness shifts can overlap closely. Thus the service itself must **gate new incoming work once shutdown starts**, rather than expecting the load balancer to stop traffic instantaneously.

### 15.4. Grace Periods Must Leave Margin

Suppose a supervisor allows 30 seconds from issuing a stop request until force-kill. If the application starts draining after 5 seconds because it was busy initializing or processing queued events, **less than 30 seconds remain**. If stopping new requests takes another 10 seconds, only 15 seconds remain for the rest in that model.

Never set an **internal timeout equal to the supervisor's force-kill timeout** and plan cleanup after it; budget room for closing connections, logging, syncing, and system latency.

### 15.5. systemd and Supervisors Dispatch Requests by Policy

On Linux, a service manager such as **systemd** can manage the main PID, related cgroup/processes, how signals are dispatched during stop/restart, wait timeouts, and escalation per configuration. Configurations vary across services; do not assume only a single fixed signal is ever sent in all modes.

When a service fails to stop as expected, check the **unit/service configuration, `MainPID`, timeouts, `KillMode`, and journal/exit status** per version/platform. Field names mentioned here are directional examples, not universally recommended defaults for every application.

### 15.6. Windows Does Not Have an Exact Clone of POSIX Signals

Windows has its own process, thread, handle, and control models. Some events or APIs that learners frequently compare:

| POSIX / Unix-like | Windows concept/API to distinguish |
| --- | --- |
| `SIGTERM` sent to a PID | No general direct equivalent user-mode process SIGTERM mechanism |
| Ctrl+C in POSIX console generating SIGINT | Console control events like `CTRL_C_EVENT` via console control mechanisms |
| Default terminal job control | Console process groups/sessions have distinct rules |
| `SIGKILL` | `TerminateProcess` forces termination, not identical in every detail |
| `waitpid` and POSIX zombies | Process handles/wait APIs; kernel object model differs, no identical zombie type |
| Unix process groups | **Job Objects** can manage a set of processes and limits/termination actions |
| POSIX signal handler | Console control handler, Windows service control handler, or event/IPC mechanisms |

Identical method names in cross-platform libraries do not guarantee identical underlying behavior. For example, Python's `Popen.terminate()` on Windows typically uses **`TerminateProcess`**, not a POSIX graceful SIGTERM request.

### 15.7. Windows Console Control Events

In a Windows console, events like `CTRL_C_EVENT` and `CTRL_BREAK_EVENT` can be delivered through console control mechanics; APIs like `SetConsoleCtrlHandler` let a program register callbacks under applicable rules.

However:

- Not every process is attached to a console.
- A background service should not be designed solely around terminal Ctrl+C.
- Console/process-group rules, handler threads, and default behaviors **differ from POSIX**.
- Invoking a control callback does not by itself guarantee high-level operations/writes completed.

Cross-platform applications should have a **shared shutdown coordination layer** with OS-specific adapters receiving stop requests.

### 15.8. Windows Services Use Dedicated Control Protocols

The Windows Service Control Manager can send **service control requests** such as stop to services configured to support them. A service must execute the proper status-reporting protocol, transition to stopping, and release resources per system contract.

Do not substitute "catching SIGTERM" for registering a service control handler and claim Windows service shutdown support. Each environment has its own **lifecycle API**, and supervisors use different timing and checks to judge termination.

### 15.9. Windows Job Objects and Process Trees

**Job Objects** allow managing a group of processes and applying limits/lifetime policies under supported conditions. They can be helpful when needing to bound or terminate a set of parent-owned children.

However, Job Objects have rules regarding permissions, inheritance, nesting, and flags; do not describe them as an API to "kill any process tree" without permission requirements. Similarly, Unix process groups are not a one-to-one equivalent of Windows jobs.

### 15.10. A Shutdown Abstraction Layer for Cross-Platform Applications

Application design:

~~~mermaid
flowchart TD
    A["POSIX SIGTERM / SIGINT"] --> D["Shared shutdown coordinator"]
    B["Windows service stop / console event"] --> D
    C["Admin API / orchestration request"] --> D
    D --> E["RUNNING → DRAINING"]
    E --> F["Stop intake / quiesce"]
    F --> G["Complete or roll back / checkpoint"]
    G --> H["Close, join, report exit status"]
~~~

What stays common at the business layer is **stop requests, deadlines, consistency, and state observation**. What depends on the platform is **how requests arrive, cancellation/permissions, wait APIs, and process-group management**. Separating the two layers prevents Unix assumptions from silently becoming cross-platform expectations.

## 16. Practical Scenarios: Signals as Part of a Larger System

### 16.1. Case A — API Server During Rolling Deploy

**Context:** a new API release must replace an old instance while requests run for 5–20 seconds. A load balancer may still route a few new requests to the old instance briefly after shutdown starts.

**Design:**

1. Supervisor/orchestrator marks the instance for traffic removal.
2. Instance receives stop request and transitions **RUNNING → DRAINING**.
3. From that point, the instance itself rejects/stops accepting **new work** per protocol (or replies so clients can retry).
4. Already accepted requests complete, cancel safely, or time out.
5. DB transactions commit/roll back according to real outcome; never abort mid-way and report success.
6. Server closes listeners, flushes logs, and exits once requests finish or grace period expires.
7. Supervisor waits for exit before concluding the instance stopped.

**Failure mode:** server catches SIGTERM and calls `exit(0)` immediately. The kernel closes sockets, cutting a request between DB commit and sending the HTTP response. The client **retries** due to missing response while the first DB commit succeeded, causing double execution if the API is not idempotent.

**Takeaway:** stopping a service is a **business state transition**, not just a system call.

### 16.2. Case B — Queue Worker and Message Redelivery

**Context:** a worker pops message `order-123` from a queue and writes results to the DB. The queue uses **at-least-once delivery** and redelivers if unACKed.

Possible timeline:

~~~text
T0: Worker receives order-123.
T1: Worker writes result to DB; COMMIT succeeds.
T2: Worker receives SIGTERM.
T3: Process is force-killed before ACKing queue.
T4: Queue redelivers order-123 to a new worker.
~~~

Signals alone cannot tell whether the message was already processed. The new worker needs an **idempotency key** or durable state to recognize `order-123` as handled and avoid duplicating side effects.

Reasonable protocol:

~~~text
receive(message_id)
  → check state/idempotency
  → transaction updating business state + processed state
  → commit
  → ACK message per contract
~~~

If commit succeeds yet ACK fails, redelivery causes no duplicate effect when idempotency is designed properly. **You cannot guarantee exactly-once side effects solely via an ACK call**, especially with systems outside the transaction.

### 16.3. Case C — Exporting a Large Report to a File

**Context:** a program takes 20 seconds to generate `report.csv`. Readers may open `report.csv` while the worker writes, and a supervisor may send SIGTERM at any time.

Writing straight to the target file:

~~~text
open("report.csv", truncate)
write header
write 10000 rows
... process is killed ...
~~~

The file may exist yet be **incomplete**, and readers have no way to tell it is unfinished.

One design approach:

1. Write to a **dedicated temp file** on the same filesystem with appropriate permissions.
2. Write and verify contents.
3. Flush and apply required durability steps.
4. **Atomically replace/rename** to the target name where OS/filesystem support it.
5. Clean abandoned temp files per a separate policy.

This does not make reports automatically durable against all failures; **atomic rename and power-loss durability are distinct guarantees**. Writing multiple interrelated files requires an appropriate protocol/manifest or transaction.

### 16.4. Case D — Supervisor Spawning Children Leaks Zombies

**Context:** a daemon spawns a short-lived child every second. Children exit quickly, yet the daemon **never calls `waitpid`**.

Over time, the process table fills with zombie entries. Each zombie **runs no code**, yet a large count can exhaust PIDs/process table slots and prevent creating new children.

Fix:

- Call wait/reap properly on parent-owned children.
- Use `SIGCHLD` to wake coordination, while **looping `waitpid`** because signals can coalesce.
- If running as container PID 1, ensure an appropriate init/subreaper.
- When a child exits, record its actual status and remove it from the application's tracking table.

**Never** try to "kill zombies" in a SIGKILL loop; fix **whoever is responsible for reaping**.

### 16.5. Case E — Shell Pipeline and Ctrl+C

**Context:** user runs:

~~~sh
producer | filter | aggregate
~~~

In a normal POSIX terminal with job control, processes may belong to the same foreground process group and all receive SIGINT when Ctrl+C is pressed.

If `filter` does not catch SIGINT while `aggregate` handles it to flush output, the processes can **exit at different times**. Meanwhile, `producer` may encounter a closed pipe and receive `SIGPIPE` or a write error.

**Takeaway:** a multi-process pipeline **is not a single process**; shell state, pipes, process groups, and each program's signal handling determine the outcome. Do not conclude a process "crashed erroneously" merely because it ended via `SIGPIPE` in an intentionally interrupted pipeline.

### 16.6. Case F — Connection Pool Closed Before Workers Stop

**Context:** a server has 20 worker threads and a DB connection pool. Upon SIGTERM, the main thread closes the pool immediately while workers are still querying.

Consequences can include query errors, HTTP 500 responses, retries, or ambiguous transactions.

A reasonable sequence:

1. Stop accepting/dispatching new requests.
2. Signal stop to workers.
3. Wait for workers to finish/timeout per contract.
4. Close the pool once no active work remains, or use **driver-supported cancellation** with clear outcomes.
5. Report exit status.

**Takeaway:** ordered resource teardown cannot be delegated to "the kernel will close all FDs eventually anyway."

### 16.7. Case G — Process Killed by OOM Killer

**Context:** a service grows its heap uncontrollably and abruptly disappears. Supervisor reports child terminated by SIGKILL on Linux.

Investigation needed:

- Inspect **OOM-killer/memory cgroup limit** evidence in logs/counters.
- Review memory footprint, leaks, caches, child/thread counts, and workload.
- Do not assume "an operator ran kill -9" purely from signal status.
- Check committed/ACKed data as with **any abrupt crash**.

Adding a `SIGTERM` handler **does not prevent** the OOM killer from terminating the process without giving cleanup code a chance to run.

### 16.8. Case H — Process Died Yet Port Remains Bound

**Context:** a parent server dies, yet restarting cannot bind the TCP port.

Possible explanations include:

- A **living child process** still holds a copy of the socket FD.
- Another service is bound to the same port.
- Socket/TCP state rules and bind options vary by OS.
- Supervisor uses socket activation or manages the listener.

Do not jump to "the kernel forgot to close the dead process's FD." Verify **which process currently owns the socket** and the listener mechanism. If the parent forked children without closing extra FDs inside them, the resource stays validly open because **an owner still exists**.

### 16.9. Case I — SIGTERM Hits Shell Wrapper, App Does Not Stop

**Context:** container entrypoint is actually a shell:

~~~text
PID 1: shell wrapper
          |
          +-- PID 7: application
~~~

The supervisor stops the container; the shell receives the signal yet **fails to forward it properly** to the application. The application keeps running; the grace period expires and the supervisor force-kills it.

Possible fixes:

- Use an **exec-form** entrypoint so the application process receives lifecycle signals directly as designed.
- Use an init wrapper responsible for **forwarding signals and reaping children**.
- Test actual shutdown with SIGTERM, multiple children, and grace periods.

Do not blindly write `trap 'kill -9 ...'` for all signals: account for **the right children, permissions, waiting, and cleanup opportunity**.

### 16.10. Case J — DB Commit Succeeded Yet Client Received No Response

**Context:** a client submits an order-creation request; the server commits to DB, then gets force-killed before sending HTTP 200.

To the client, the timeout looks like "the order wasn't created." Retrying without an idempotency key causes a new server instance to create a **duplicate order**.

The system must distinguish:

- **DB transaction outcome**.
- **Response delivery outcome**.
- **Client's perception** of success.

These can diverge when a process dies mid-flight. An **idempotent endpoint** and request-ID status lookup often matter more than relying on servers always executing graceful shutdown, since abrupt crashes can never be ruled out.

### 16.11. Case K — Shared Memory and Inter-Process Locks

**Context:** two processes share a memory region and a synchronization mechanism. If one dies mid-way through a multi-field update, shared memory may contain **partially written state**.

The kernel reclaims the dead process's private address space, yet shared memory or sync objects can persist while another process remains attached. Mechanisms like **robust mutexes** on some systems can report owner death, but the application must still **recover or mark data inconsistent** per contract.

There is no general rule that "process death cleanly unlocks every library lock and rolls back shared state." Design transactions, logs/journaling, or recovery protocols for cross-process state.

### 16.12. Case L — Worker Killed After Acquiring a Lease

**Context:** a job scheduler grants a 60-second lease to a worker. The worker receives SIGKILL and never calls `release_lease`.

If the lease has a **TTL** and the new worker uses a **fencing token/version**, the system can detect that the old lease expired and prevent a delayed worker from mutating data as if it still held ownership.

Conversely, an external lock **that never expires** can leave resources permanently locked after a crash. **Graceful cleanup optimizes the normal path; leases/TTLs and fencing make the system crash-resilient**.

## 17. Diagnostics and Common Misconceptions

### 17.1. Checklist for Investigating a Process That Won't Stop

When a service receives a stop request yet stays alive:

1. **Verify the exact target:** PID, process tree, container namespace, main PID.
2. **Verify the request was sent:** supervisor logs, signaling permissions, API return values.
3. **Inspect disposition/mask:** does the app handle, block, or ignore the signal?
4. **Check thread states:** running, sleeping, waiting on I/O, holding locks, deadlocked, or waiting on children?
5. **Check deadline progress:** has it stopped accepting new work, how many jobs remain draining?
6. **Check child processes:** is the parent waiting and reaping, are child workers still alive?
7. **Check external resources:** are DB, queue, file, network, or lease waits blocking exit?
8. **Verify actual exit:** use wait/process handle, not just "signal sent."
9. **Record timestamps and reasons:** timeout, OOM, force kill, exception, or operator action?
10. **Fix the protocol:** lightweight handler, state machine, timeouts, idempotent cleanup, and crash recovery.

Not every check requires admin privileges; when lacking permissions or tools, clearly document missing observations rather than **guessing** root causes.

### 17.2. Signals Worth Logging

A helpful shutdown log/trace might record:

~~~text
2026-...: shutdown requested, source=supervisor
2026-...: state RUNNING -> DRAINING
2026-...: new work disabled
2026-...: in_flight_requests=12, pending_jobs=4
2026-...: workers joined=5/6
2026-...: database connections closed
2026-...: child PID ... exit status observed
2026-...: shutdown complete, elapsed=..., exit_code=0
~~~

This is a **log-structure example**, not real operational data. Never log secrets, tokens, sensitive data, or unnecessary user payloads. When a process receives `SIGKILL`, post-kill log lines **will not appear**; you need **supervisor-side telemetry** to confirm termination source and time.

### 17.3. Seeing State `Z` in Process Listings

In many Linux tools, **Z** indicates a zombie. Actions to take:

- Verify the child terminated and identify its current parent.
- Check whether the parent calls `waitpid`/reaping as designed.
- If the parent is init/subreaper, check how adopted children are handled.
- Do not assume a zombie is consuming 100% CPU or still executing code.

A zombie still occupies a minimal entry/PID; large numbers can cause process-management resource issues. Even so, **it is not a live daemon** waiting for signals.

### 17.4. Process in Uninterruptible Wait State

On Linux, certain kernel waits appear as **D** (*uninterruptible sleep*), typically involving kernel/I/O waits. If a process does not respond to signals:

- Inspect storage, filesystems, network filesystems, or related drivers.
- Do not send `SIGKILL` in an infinite loop and claim "the kernel permanently ignored it" before checking state.
- The kernel must be able to reach termination handling under current wait rules.

Not every long-sleeping process is in state D, and not every D state is a permanent kernel bug. Diagnose using system data.

### 17.5. Nonzero Exit Codes

A **nonzero exit code** does not automatically prove termination by signal. It can be:

- An application-defined error convention.
- Configuration or input errors.
- An uncaught exception causing the runtime to return an error code.
- A shell wrapper mapping a signal into a numeric code.
- A supervisor applying its own exit-code policy.

To know whether a process was **terminated by signal** on POSIX, use proper status APIs such as `waitpid` and its macros, or runtime objects storing that status. Never guess from a single integer without knowing its source.

### 17.6. Misconception Comparison Table

| Misconception | More accurate understanding |
| --- | --- |
| "Sending SIGTERM guarantees the process stopped." | SIGTERM is a request; the process may catch, block, ignore, or not yet handle it. |
| "SIGKILL calls a final cleanup handler." | SIGKILL cannot be caught/ignored/blocked; no graceful callback runs. |
| "SIGSTOP is the same as terminating." | STOP pauses execution; the process still exists and can continue. |
| "Ctrl+C sends a signal only to the last command's PID." | Terminals commonly send SIGINT to the foreground process group. |
| "SIGHUP always reloads configuration." | Reloading is an application-chosen convention, not a universal default. |
| "Generating a standard signal N times runs the handler N times." | Pending standard signals can be coalesced. |
| "Running the SIGCHLD handler once reaps all children." | You must usually loop `waitpid` to reap every ready child. |
| "A zombie is still running and must be killed harder." | A zombie has already terminated; the parent/subreaper must reap its status. |
| "Orphan means zombie." | An orphan can still be alive and get reparented. |
| "Parent death kills all children." | On POSIX, children can keep running and be reparented. |
| "Process death auto-deletes temporary files." | FDs close, yet named files are not automatically unlinked. |
| "Kernel closing a socket means the HTTP request succeeded." | Client/proxy may not have received the response; business logic may or may not have committed. |
| "A committed DB transaction rolls back when the client dies." | Durable commits are not undone just because the client process died. |
| "`finally`/`atexit` run on SIGKILL." | Not guaranteed; they belong to runtime exit paths. |
| "Having a signal handler eliminates the need for crash recovery." | OOM, KILL, resets, and kernel faults bypass cleanup. |
| "A C handler can call any thread-safe function." | Async-signal-safe differs from thread-safe; mutexes in handlers can deadlock. |
| "Blocking a signal and ignoring it are identical." | Blocking can leave signals pending; ignoring applies the discard disposition. |
| "`SA_RESTART` ensures all I/O resumes normally." | Only certain syscalls under specific rules; handle `EINTR` and deadlines. |
| "A PID permanently belongs to one process." | PIDs can be reused; use process handles/pidfd when appropriate. |
| "Parent knows a child exited once it vanishes from `ps`." | Use proper wait/exit status; visibility can differ across PID namespaces. |
| "PID 1 in a container behaves identically to a normal process." | PID 1 has reaping duties and special signal rules on Linux. |
| "Every container forwards SIGTERM to the app automatically." | Depends on entrypoint/init, forwarding, and runtime config. |
| "Windows has SIGTERM just like Linux." | Windows termination/console/service APIs have different semantics. |
| "A process killed by SIGKILL must have hit OOM." | Many force-kill sources exist; inspect supervisor/kernel logs to differentiate. |
| "`kill -9` always makes a process vanish instantaneously." | Certain kernel wait states can delay final termination. |
| "Closing an FD releases all related resources." | Shared handles/other processes, file names, and external resources keep separate lifetimes. |
| "ACKing a message before finishing work is fine because cleanup handles it." | Crashing between ACK and durable outcome loses work. |
| "Retrying any timed-out request is always safe." | The commit may have succeeded; use idempotency and status checks. |

### 17.7. Questions to Ask Before Fixing a Shutdown Incident

**Was it actually a signal?** A service can stop due to an exception, OOM, watchdog, runtime bug, power failure, or operator action. Do not blame SIGTERM for everything.

**Did the process die or merely become unresponsive?** Zombie, stopped, uninterruptible wait, and running processes require different handling.

**What did the kernel reclaim?** Process RAM/FDs may be cleaned up, whereas temp files, DB commits, leases, and living children require per-system handling.

**Was there a valid signal source and correct target?** PID reuse, namespaces, and permissions make mistargeting dangerous.

**Does the application handle shutdown via a state machine?** Simply catching a signal and calling sleep guarantees neither timely exit nor data consistency.

### 17.8. Incident Notes Should Separate Cause and Effect

Example:

~~~text
Observation: service instance stopped responding after t = 14:25.
Observation: supervisor requested graceful stop at t = 14:25:10.
Observation: child stayed alive past deadline and was force-terminated.
Observation: DB transaction X committed; client never received HTTP 200.
Hypothesis: worker blocked on network I/O during drain phase.
Unverified: whether network timeout was the primary root cause.
Mitigation: add deadline/cancellation, idempotent request ID, tracing.
~~~

Writing incidents this way separates **measured events** from **causal hypotheses**, avoiding mistaking an exit code, signal, or process state for complete proof of the entire failure.

## 18. Practice Exercises, Self-Check, and Summary

### Exercise 1 — Naming the Correct Lifecycle State

**Problem:** A parent spawns a program that runs briefly, exits with code 0, and leaves a small entry in the process table because the parent has not called `waitpid`. What state is it in? Is it still executing instructions?

**Answer:** in the standard POSIX/Linux model, it is a **zombie**: already terminated and awaiting status collection, **no longer running application code**. The parent must call `wait`/`waitpid` to reap it. Sending SIGKILL to a zombie runs no extra code and does not satisfy the wait requirement.

### Exercise 2 — Distinguishing Exit Codes from Signal Termination

**Problem:** A calls `exit(9)` and B is terminated by a signal numbered 9 on a hypothetical platform. Do both have the same "exit code" in the sense of `WEXITSTATUS`?

**Answer:** **no**. A **exited normally with status 9**, so `WIFEXITED` is true and `WEXITSTATUS` reports 9. B was **terminated by signal**, so `WIFSIGNALED` is true and you read `WTERMSIG`; you must not read `WEXITSTATUS` when `WIFEXITED` is false. Shells displaying a nonzero number belong to a **separate convention layer**.

### Exercise 3 — Predicting SIGTERM Impact

**Problem:** A service registers a SIGTERM handler that only sets `shutdown_requested=True`, yet the main loop is blocked indefinitely in an I/O call with no wakeup and no timeout. Does sending SIGTERM guarantee the service stops promptly?

**Answer:** **no**. The handler or signal delivery may occur per runtime rules, yet the main loop may not return to check the flag. You need an appropriate **wake-up, cancellation, timeout, or signal-aware event loop**. A bare flag cannot interrupt an uninterruptible blocking wait on its own.

### Exercise 4 — Why Not Use SIGKILL for Cleanup?

**Problem:** A student plans to register a handler for `SIGKILL` to flush the database before exiting. Point out the flaw.

**Answer:** on POSIX, **SIGKILL cannot be caught, ignored, or blocked**. Thus there is no application handler for SIGKILL; flush, `finally`, and `atexit` have no chance to run due to that signal. For graceful shutdown, use a catchable request like SIGTERM, and **design crash recovery** for cases where force-kill still occurs.

### Exercise 5 — Who Does Ctrl+C Affect?

**Problem:** In a normal POSIX terminal with job control, a user runs pipeline `A | B | C` and presses Ctrl+C. Is it certain that only process C receives SIGINT?

**Answer:** no. The terminal usually sends SIGINT to the **foreground process group**, which may include A, B, and C. Exact behavior depends on job control and terminal settings; this is not identical across all operating systems.

### Exercise 6 — Does One Handler Invocation Equal One Business Event?

**Problem:** An application blocks `SIGUSR1`, and three separate sources generate the signal while it is pending. After unblocking, can you guarantee the handler runs three times?

**Answer:** no. **Standard signals can be coalesced while pending**. If business logic requires preserving three distinct requests, use a queue/pipe/socket with discrete records and an appropriate delivery contract.

### Exercise 7 — Do Blocking and Ignoring Differ?

**Problem:** A process adds `SIGTERM` to its signal mask without setting its disposition to ignore. Will it behave identically to a process ignoring SIGTERM?

**Answer:** not entirely. **Blocking** can keep the signal pending for handling after unmasking; **ignoring** applies the discard disposition per system rules. Exception: neither SIGKILL nor SIGSTOP can be blocked or ignored on POSIX.

### Exercise 8 — Finding the Race in Signal-Waiting Code

**Problem:** Why can the following C snippet wait forever even after the flag is set?

~~~c
while (!stop_requested) {
    pause();
}
~~~

**Answer:** the signal can arrive **after `while` evaluates the flag yet before `pause` starts**. The handler sets the flag and returns; `pause` then waits for a **new** signal, and none may ever arrive. Fix by **blocking the signal first and using `sigsuspend` to atomically swap the mask and wait**, or an appropriate `sigwait` design.

### Exercise 9 — Can a C Handler Call `printf`?

**Problem:** Why shouldn't `printf("stopping")` be called inside a C/POSIX async signal handler?

**Answer:** `printf` is not guaranteed **async-signal-safe** under POSIX; it may use internal state, buffers, or locks. If the handler interrupts a thread while the library holds that state, it risks **deadlock or corrupted data**. Handlers should stay minimal, e.g., setting a `sig_atomic_t` flag; logging belongs outside the handler.

### Exercise 10 — Why Loop `waitpid`?

**Problem:** A parent has three children exit simultaneously while `SIGCHLD` is blocked. After unblocking, the parent receives one `SIGCHLD` and calls `waitpid(-1, ..., WNOHANG)` once. Is it guaranteed to reap all three?

**Answer:** **no**. Standard signals can be coalesced, and a single `waitpid` normally collects **one child's status**. The parent must loop until no child has ready status (`pid == 0` with WNOHANG) or no matching children remain (`ECHILD`), handling `EINTR` as needed.

### Exercise 11 — Zombie vs Orphan

**Problem:** A child keeps processing data after its parent dies. Is it a zombie or an orphan? Can it continue writing files?

**Answer:** a living child that lost its original parent is an **orphan** and may be reparented by OS mechanics. It **can continue executing**, including writing files if it holds appropriate permissions/resources. A zombie is a child that **already died** awaiting status collection. Never treat the two terms as synonyms.

### Exercise 12 — Does Parent Death Kill Children?

**Problem:** A daemon spawns two worker processes. On receiving SIGTERM, the daemon immediately exits with code 0. Is that sufficient evidence that both workers stopped?

**Answer:** no. On POSIX, children can **survive**, get reparented, and retain sockets/leases. Supervisors must **track, stop, wait/reap children** or use appropriate process-group management.

### Exercise 13 — Does Process Exit Delete Temp Files?

**Problem:** A process creates `tmp-export.csv` via normal file APIs, writes 500 lines, and receives SIGKILL before deleting it. Does the kernel automatically remove that file?

**Answer:** no. The kernel closes file descriptors and reclaims process resources, yet **named files on the filesystem are not automatically unlinked**. The temp file can remain containing partial data. You need a strategy for **temp-file cleanup, atomic replace, or job state**.

### Exercise 14 — Does Flush Mean Durable?

**Problem:** A program calls `stream.flush()` and exits normally. Is data guaranteed to survive power loss at that moment on every filesystem?

**Answer:** no. Runtime flushing pushes user-space buffers down a layer without necessarily guaranteeing **device-level durability**. Where needed, examine `fsync`, atomic rename, filesystem/storage semantics, and application contracts. Even `fsync` must sit inside a consistent update protocol rather than turning arbitrary multi-file edits into transactions.

### Exercise 15 — Shutdown Deadline

**Problem:** A supervisor force-kills 25 seconds after requesting stop. The server takes 3 seconds to stop accepting requests and needs the final 5 seconds to close logs/connections. What is the maximum budget remaining for draining in this sequential model?

**Solution:**

\[
25 - 3 - 5 = 17\text{ seconds}.
\]

This is a **theoretical ceiling** assuming zero other overhead; in practice leave a safety margin. Never set drain timeout = 25 seconds and expect time left to close connections before supervisor force-kill.

### Exercise 16 — Committed Transaction Without Sent Response

**Problem:** A server commits order creation and is killed before sending HTTP 200. Seeing a timeout, should the client retry the same create command without a request ID or idempotency key?

**Answer:** be very cautious; **the commit may have succeeded** unbeknownst to the client. Blindly retrying can create **duplicate orders**. Designing with **idempotency keys**, durable status, a status-lookup API, and suitable transactions tolerates "commit outcome unknown to the client."

### Exercise 17 — Queue ACK Before or After?

**Problem:** A worker receives a message, immediately ACKs the queue, then writes to the DB. It is killed between ACK and DB write. Can the message's work be lost?

**Answer:** yes, depending on queue delivery semantics: if ACK marks the message done, the queue may not redeliver it. A standard protocol is **process and durably commit first, ACK afterward**, paired with **idempotency/deduplication** to handle crashes after commit yet before ACK.

### Exercise 18 — Why SIGKILL Does Not Prove OOM

**Problem:** A supervisor records a child terminated by SIGKILL. Can you definitively report "out of RAM"?

**Answer:** no. SIGKILL could originate from an **operator, supervisor deadline, OOM killer, or another source**. Check kernel logs, cgroup memory events, supervisor audits, and timestamps. Observing only the signal is insufficient to deduce the **trigger source**.

### Exercise 19 — Python Handler and Worker Threads

**Problem:** A Python worker thread attempts to call `signal.signal(signal.SIGTERM, handler)` to manage SIGTERM itself. Is this portable and reliable?

**Answer:** no. Python specifies that installing Python-level signal handlers must happen in the **main thread of the main interpreter**; calling it from a worker thread can raise an error. A clean design has the main thread or coordinator receive the stop request and propagate it via **`threading.Event`/queues** to workers.

### Exercise 20 — Windows and POSIX

**Problem:** A Python application calls `Popen.terminate()` to stop a child. Is it accurate to say that call always sends SIGTERM on both Windows and Linux?

**Answer:** no. On POSIX, `terminate()` usually sends **SIGTERM**. On Windows, Python typically invokes **`TerminateProcess`**, which lacks POSIX signal-catching/graceful-cleanup semantics. For Windows services use the **service control protocol**, and for consoles account for **console control events**.

### Exercise 21 — Process Died Yet Socket Still Has an Owner

**Problem:** A parent server spawns a child that inherits the socket FD. The parent dies. Can you conclude the kernel socket is completely closed?

**Answer:** no. The child may still hold a **valid FD copy** keeping the kernel socket open; identify all owners and close appropriately. The kernel closes the **dead process's FDs**, not resources still held by other processes.

### Exercise 22 — Choosing a Shutdown Protocol for a Multi-Child Worker

**Problem:** Outline a design to stop a process managing four child workers and a queue. Requirements: accept no new jobs after shutdown starts, lose no ACKed-but-unprocessed jobs, reap all children, and respect a 20-second deadline.

**Suggested solution:**

1. On stop request, transition once to **DRAINING**.
2. Stop consuming new messages; avoid ACKing before durable completion.
3. For in-flight jobs, complete, checkpoint, or requeue per contract within the time budget.
4. Send stop requests to each child via the appropriate mechanism, not just the parent PID.
5. Wait/reap all children, recording exit reasons.
6. Close queue connections and flush resources within a **budget smaller than the deadline**.
7. On timeout, the supervisor escalates; data must still recover cleanly if cleanup runs out of time.

No shutdown policy guarantees "zero lost/duplicate work" via signals alone; you need **ACK protocols, durable state, and idempotency**.

### Exercise 23 — Signal to Foreground Process Group

**Problem:** A shell runs three processes in the same foreground process group. The user presses Ctrl+C; one process catches SIGINT to set a flag, while two use the default action. Are all three guaranteed to exit **at the exact same instant**?

**Answer:** no. The signal may be delivered to the group per terminal job control, yet **each process handles it independently**, runs on the scheduler at different moments, and has a different disposition. The catching process may drain and exit later, while the other two terminate via default action.

### Exercise 24 — `kill -9` Does Not Clean Business Transactions

**Problem:** A program sends a notification email, then gets SIGKILL before setting `email_sent` in the DB. Upon restart, the flag is unset. Why won't adding a `finally` block fully solve this bug?

**Answer:** `finally` does not run on SIGKILL, and the sent email cannot be "rolled back" by the kernel. You need **sender idempotency, an outbox pattern, durable state, deduplication, or pre-send checks**. Graceful cleanup helps when it gets a chance to run; crash consistency must cover forced termination as well.

### 18.1. Quick Self-Check

**1. How does a signal differ from a normal function callback?**  
Signals can be delivered asynchronously by the OS; application code does not control the exact timing and cannot safely call non-async-signal-safe functions inside a C handler.

**2. Which two signals cannot be caught, ignored, or blocked under POSIX?**  
`SIGKILL` and `SIGSTOP`.

**3. Why is `SIGTERM` suitable for graceful shutdown?**  
Applications can catch it and convert it into a controlled stop request; however, the application must implement draining, cleanup, and deadlines itself.

**4. Is a zombie consuming CPU processing jobs?**  
No. It has already terminated and is awaiting proper status collection.

**5. Is an orphan necessarily dead?**  
No. It can keep running and be reparented.

**6. When is `waitpid` needed?**  
When a parent needs to collect the status of terminated children or observe state changes per options; never use signals as a complete substitute.

**7. Does the kernel delete named temporary files when a process dies?**  
Not by default. FDs may close while files remain.

**8. Is `atexit` guaranteed to run on `SIGKILL`?**  
No.

**9. Why shouldn't messages be ACKed before results are durable?**  
A crash after ACK may prevent redelivery even though business work never finished.

**10. Does sending `SIGTERM` once prove a child has stopped?**  
No. Wait for it or confirm status via the supervisor.

**11. Why are standard signals unsuitable as a primary job queue?**  
Multiple pending occurrences of the same signal can coalesce, failing to preserve one record per message.

**12. Can we assume a Python callback runs inside whichever thread received the kernel signal?**  
No. Python-level handlers are typically executed in the main thread of the main interpreter per runtime mechanics.

**13. Why should a shutdown handler only set a flag?**  
To minimize async-signal-unsafe/deadlock hazards and shift cleanup to a normal execution context where timeouts and errors can be managed.

**14. Does `SIGKILL` guarantee a process disappears instantaneously?**  
There is no instantaneous timing guarantee across all kernel wait states.

**15. Can POSIX `SIGTERM` logic be reused unchanged for Windows services?**  
No. Windows services have separate control protocols and lifecycle APIs.

**16. If a service committed to the DB yet the client timed out, did the request definitely fail?**  
No. The client simply may not know the commit outcome; idempotency and status lookup are needed.

### 18.2. Reliable Shutdown Design Checklist

Before deploying a service or process-managing worker, verify:

1. **Stop request sources:** POSIX signals, Windows service control, admin API, or orchestrator?
2. **Exact process/thread:** main PID, process group, child tree, PID namespace, and permissions?
3. **Safe handler:** sets a flag/wake-up only, no dangerous blocking cleanup in low-level handlers?
4. **Clear state machine:** RUNNING, DRAINING, STOPPING, EXITED/FAILED, with idempotent transitions?
5. **Intake stopped:** listeners/consumers/readiness updated per protocol?
6. **Safe stopping points:** where can active work finish, checkpoint, cancel, or retry?
7. **Deadlines:** budgets allocated for drain, join, flush, and fallback inside supervisor grace period?
8. **Resources:** file buffers, sockets, DB connections, locks, child workers, and metrics closed in proper order?
9. **Exit status:** distinguishes normal exit, error exit, signaled termination, and forced shutdown?
10. **Reaping:** waits/collects all children, even when multiple die together?
11. **Crash recovery:** idempotency, transactions, lease timeouts, durable checkpoints, and reconciliation work under SIGKILL/OOM?
12. **Observability:** logs shutdown states, in-flight jobs, timeouts, child exits, and supervisor-side events?
13. **Testing:** tested graceful, forced, concurrent, startup failure, child crash, and recovery in controlled environments?
14. **Portability:** POSIX/Linux/Windows/container adapters behave properly without conflicting assumptions?

### 18.3. Summary

**Signals** are a core notification and control mechanism on POSIX, yet **not a job-completion protocol**. `SIGTERM` can be caught to request shutdown, whereas `SIGKILL` forces termination without application-level cleanup handlers. `SIGSTOP` merely pauses a process; `SIGCHLD` notifies child state changes without replacing `waitpid`; and standard signals can **coalesce**, making them unsuitable as a reliable per-job queue.

**Process termination** and **resource reclamation** are also separate layers. The kernel typically reclaims address space and closes FDs/handles of a dead process, yet may keep **exit status awaiting parent reaping** (zombie), while **living child processes** can become orphans. Moreover, the kernel does not automatically **unlink named temporary files, undo DB commits, recall sent emails, or roll back side effects in external services**.

Reliable systems therefore need both paths: **graceful shutdown** when coordination is possible (set flag, stop intake, drain, commit/roll back, flush, close, join/reap, exit with status) and **crash recovery** when no cleanup opportunity exists (`SIGKILL`, OOM, hardware failure, power loss). Correctness lies not in "receiving the signal," but in **data invariants, durable state, IPC/queue contracts, deadlines, and outcome verification**.

This mindset directly links **Operating Systems** to **modular and functional programming, invariant logic, memory lifetimes, concurrency, data structures, networking, and databases**. By knowing clearly whether a process has stopped, who holds authority to stop it, which resources still have owners, and which side effects have committed, we can design programs that **stop cleanly, recover accurately, and operate safely even when failures strike at any instant**.
