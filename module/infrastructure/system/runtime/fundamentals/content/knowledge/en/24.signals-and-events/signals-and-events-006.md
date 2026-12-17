# Masking, Deferring, and Delivering Signals According to Platform Capabilities

## 1. Why do programs need to mask and defer signals?

A process can receive signals from the operating system or execution environment to indicate that an event needs handling: an operator requested termination, a child process exited, a terminal changed state, or an abnormal condition occurred. However, a signal may arrive right when the program is updating a data structure, holding a lock, or executing a section that is only safe when uninterrupted.

**Signal masking/blocking** temporarily prevents a thread from receiving certain signals. Blocked signals are typically held in a pending state instead of being immediately discarded. Once unblocked, the system can deliver them according to disposition and platform rules.

**Deferred delivery** is a design approach to handle signals at a safer moment, typically by recording the request inside the signal-handling context and letting an event loop or coordinator thread perform the actual work.

This lesson belongs to the **Signals and Events** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-independent runtimes** module. Runtime here refers to the runtime of programs and software in general, not belonging to any single programming language. OS-level signals, runtime events, and application messages may all serve to notify events, yet have different semantics. POSIX examples in this lesson must be understood per platform; Windows and other runtimes have equivalent mechanisms that are not completely identical.

After this lesson, learners can:

- Distinguish signal disposition, signal mask, pending signals, and signal delivery.
- Understand per-thread masks and process-wide dispositions in the POSIX model.
- Distinguish process-directed signals from thread-directed signals.
- Identify differences between standard signals and real-time signals.
- Mask signals during critical sections and restore masks properly.
- Defer heavy work out of signal handlers.
- Use signal-waiting models or integrate signals into an event loop.
- Avoid races between checking state and waiting operations.
- Understand limits of signal masking and differences across platforms.

## 2. Signals, events, and messages are not one concept

Notification mechanisms may look similar, yet differ in origin, queuing capability, recipients, and delivery guarantees.

| Mechanism | Common purpose | Characteristics |
| --- | --- | --- |
| **OS signal** | Notify a process/thread of an event per OS semantics. | Has disposition, mask, and pending state on supporting platforms. |
| **Runtime event** | Wake a callback, task, or event loop. | Typically queued and dispatched by the runtime per its own API. |
| **Application message** | Transmit data or commands between components. | Can carry payload, ID, ordering, and acknowledgment. |
| **Hardware interrupt** | Notify kernel/firmware of a hardware event. | Handled in privileged layers; not identical to application signals. |

OS signals usually fit small-scope control events such as stop requests or child process notifications. They are not general-purpose message queues. If an application must preserve every event along with payloads, use queues, pipes, sockets, or message brokers with explicit contracts.

## 3. Disposition, mask, and pending state

In the POSIX model, three key concepts exist:

- **Signal disposition:** specifies how a process reacts to a signal: default action, ignore, or invoke a handler.
- **Signal mask:** the set of signals currently blocked for a thread.
- **Pending signal:** a signal that has occurred but has not yet been delivered to a handler or action.

A mask is not disposition. Blocking a signal does not mean ignoring it permanently; upon unblocking, the pending signal may be delivered. Conversely, an ignore disposition instructs the system to discard the signal per platform semantics.

~~~mermaid
flowchart TD
    A["Signal occurs"]
    B{"Is signal blocked in receiving thread?"}
    C["Kept pending"]
    D["Check disposition"]
    E["Default action"]
    F["Ignore"]
    G["Run handler"]
    H["Unblock / eligible for delivery"]
    A --> B
    B -->|"Yes"| C --> H --> D
    B -->|"No"| D
    D --> E
    D --> F
    D --> G
~~~

This diagram illustrates the concept. Which signal is chosen, whether pending is per-thread or per-process, and when handlers run depend on the signal type and OS rules.

## 4. Blocking does not mean losing a signal

When a signal is blocked, the system generally does not invoke its handler while blocked. The signal can enter a pending state and be delivered after the mask permits.

This enables a way to defer handling:

1. Block the controlled signals.
2. Perform a brief protected update.
3. Restore the previous mask.
4. Handle pending signals according to disposition and program policy.

Do not assume every signal is saved as a separate event while blocked. Standard signals can coalesce: multiple emissions of the same signal while already pending usually leave only one pending state. Real-time signals have their own queuing rules.

## 5. Per-thread signal mask and process-wide disposition

In multithreaded POSIX:

- Signal disposition is essentially shared process-wide state.
- Each thread has its own signal mask.
- Pending signals may belong to a specific thread or to the process.
- A process-directed signal can be delivered to an eligible thread that does not block that signal.

Because masks are per-thread state, one thread blocking a signal does not mean every thread in the process blocks it. If a signal is process-directed, the system may pick another eligible thread to receive it.

### 5.1. Why blocking on one thread may not be enough

Suppose thread A blocks `SIGTERM`, while thread B still leaves `SIGTERM` unblocked. A process-directed `SIGTERM` may be delivered to B. If the goal is centralizing signal handling in one place, the program must configure masks consistently across threads, typically before spawning workers.

Do not infer from the current thread's mask that the entire process is protected.

## 6. Process-directed and thread-directed signals

A signal can be sent to a process or targeted at a specific thread:

- **Process-directed:** sent to the process; the OS selects an eligible receiving thread per platform rules.
- **Thread-directed:** sent directly to a specific thread; the signal stays bound to that thread and does not migrate to another thread merely because the target thread is blocking it.

This matters when designing masks. For process-directed signals, an unblocking thread may receive them instead. For thread-directed signals, signals may stay pending on the target thread until permitted for delivery or the thread exits per system rules.

In POSIX, APIs like `kill` typically target a process or process group by PID; `pthread_kill` sends a signal to a specific thread within the process. These are platform API examples, not universal interfaces across all runtimes.

## 7. Standard signals and real-time signals

POSIX distinguishes standard signals from real-time signals:

| Characteristic | Standard signal | Real-time signal |
| --- | --- | --- |
| Repeated pending | Multiple instances of the same signal typically coalesce into one pending indication. | Can be queued as multiple instances up to system limits. |
| Payload | Usually does not carry arbitrary payload. | Can carry a value or small data item per API. |
| Ordering | Do not rely on order across different signals without explicit guarantees. | Has specific ordering rules; same type typically received in queue order. |
| Purpose | Control status/event notifications. | Certain protocols requiring multiple distinct notifications. |

Real-time signals are still not unbounded message queues. Queues can fill, resource limits apply, and applications still need to handle send or receive errors.

If every event must be retained, carries large payloads, or needs acknowledgment, a queue/message channel is generally better suited than signals.

## 8. Masking signals during critical sections

A critical section may need protection against a specific handler cutting in while a data structure is in a temporary state. In POSIX, a program can save the current mask, block the controlled signals, perform updates, and restore the original mask.

~~~text
old_mask = get_current_mask()
block(signals_to_defer)

try:
    update invariants in critical section
finally:
    restore_mask(old_mask)
~~~

This is pseudocode. On POSIX, `pthread_sigmask` is typically used to change the current thread's mask. Restoring the old mask is safer than unconditionally unblocking a fixed set of signals.

### 8.1. Restoring the old mask instead of guessing prior state

A function might be called when the caller already had certain signals blocked. If the function blindly unblocks everything on exit, it inadvertently alters the caller's policy.

The right pattern is saving the previous state and restoring that exact state. This also makes nested blocking regions behave predictably.

## 9. Nested masks and scope management

If multiple layers of code modify masks, clear ownership rules are needed:

1. Outer layer saves the initial mask.
2. Inner layer blocks additional required signals.
3. Inner layer restores the mask it inherited upon entry.
4. Outer layer continues work and ultimately restores its initial mask.

Do not use a single global variable to save masks for multiple threads. Masks are per-thread state in the POSIX model; each thread must manage its own.

An abstraction such as a scope guard or cleanup handler helps restore masks on every exit path, including early returns and errors. If thread cancellation exists, evaluate cleanup order and mask state after cancellation is processed.

## 10. Signal handlers are not ordinary callbacks

Signal handlers can run asynchronously at unpredictable moments, cutting into whatever code a thread is currently executing. A handler must never assume the program is in a steady state or that internal locks can be safely used.

In POSIX, handlers should only invoke operations defined as **async-signal-safe**. Many everyday utility functions are unsafe inside handlers, such as memory allocators, many standard library functions, buffered logging, or mutex locks.

### 10.1. Why calling ordinary functions in handlers is dangerous

Suppose a thread is calling `printf` and gets interrupted by a signal. If the handler also calls `printf`, both executions may access the I/O library's internal state simultaneously. Similarly, if a thread is interrupted while holding a mutex and the handler tries to acquire that same mutex, the handler can deadlock against the interrupted thread.

Handlers should do minimal work:

- Record an appropriate status flag.
- Send a safe notification to an event loop if the API allows.
- Return so the thread resumes in normal context.

Do not parse files, allocate memory, make network calls, perform complex logging, or run full application shutdown directly inside a handler.

## 11. Flags and volatile sig_atomic_t

In C/POSIX programs, a common pattern is for the handler only to assign a flag of type `volatile sig_atomic_t`; the main loop checks the flag and performs normal work.

~~~text
signal_handler:
    shutdown_requested = 1
    return

main_loop:
    while running:
        process normal work
        if shutdown_requested:
            begin graceful shutdown
~~~

This is a C-model example. `volatile sig_atomic_t` is designed for certain simple interactions between a handler and interrupted code within the same program; it is not a general multithreaded synchronization primitive, does not replace atomic/thread synchronization, and does not protect complex data structures.

If multiple threads read/write state, use synchronization mechanisms matching the platform's memory model and signal rules. Do not assume all library atomic operations are async-signal-safe; when using atomics in handlers, verify lock-free requirements and language/API contracts.

## 12. Atomic signal waiting to avoid lost wakeups

A common race condition:

1. Program checks the pending flag and sees no request yet.
2. Signal arrives and handler updates the flag.
3. Program goes to sleep waiting for a new signal.
4. No new signal arrives to wake it; the program sleeps even though the condition is already true.

In POSIX, APIs such as `sigsuspend`, `pselect`, or `ppoll` provide a way to change the mask and wait in a coordinated atomic operation per API semantics, eliminating the gap between unblocking and sleeping.

~~~mermaid
sequenceDiagram
    participant T as Waiting thread
    participant K as Kernel
    T->>K: Set wait mask and sleep atomically
    K->>T: Signal arrives
    K->>T: Wake / deliver per mask
    T->>T: Re-check condition
~~~

Key point: after waking up, the program must still re-check the condition in a loop. Waking up does not guarantee the business condition still holds; spurious wakeups may happen or another thread may have already handled the state.

## 13. Synchronous signal waiting with sigwait

Instead of running asynchronous handlers, a POSIX program can block a set of managed signals and use `sigwait` or equivalent APIs to receive signals synchronously on a dedicated thread.

Model:

1. Initialization thread blocks the managed signal set.
2. Spawn workers; new threads generally inherit the creator's mask in POSIX.
3. A signal-management thread calls `sigwait` on the blocked signal set.
4. Upon receiving a signal, the management thread converts it into an internal event, updates state, or requests shutdown.

~~~mermaid
flowchart TD
    A["Initialization thread"]
    B["Block managed signal set"]
    C["Spawn worker threads"]
    D["Signal manager: sigwait"]
    E["Signal received synchronously"]
    F["Emit application event"]
    G["Workers / event loop handle"]
    A --> B --> C
    B --> D --> E --> F --> G
~~~

The benefit is handling signals in a normal thread context, able to use standard APIs per thread rules, rather than being restricted to async-signal-safe handlers. Ensure all other threads keep that signal set blocked so signals are not delivered unexpectedly elsewhere.

## 14. Configure masks before spawning workers

In multithreaded programs, if the goal is centralizing a group of signals onto a signal-management thread, block them in the initialization thread before spawning workers. Under POSIX, new threads inherit the signal mask of the thread that created them.

If workers are spawned first and blocked later on the main thread, workers may leave the signals unblocked. Process-directed signals could then be delivered to workers instead of the management thread.

This is a critical initialization rule. Perform it early, before libraries or other components spawn background threads outside direct program control.

### 14.1. Fork and exec

In POSIX, a child process generally inherits the parent's signal mask across `fork`; `exec` preserves the signal mask. Signal dispositions have specific rules on `exec`: installed handlers are usually reset to default, while ignore dispositions follow distinct preservation rules.

Thus, a child process may start with signals unexpectedly blocked if the parent fails to prepare masks before spawning. When launching children, determine the masks/dispositions the child needs and restore/adjust them per the process-creation contract.

## 15. Deferring signals with an event loop

An event-driven program typically wants all work done inside its event loop rather than inside a signal handler. Several platform-dependent integration options exist:

- Handler sets a flag and wakes the event loop via a safe primitive.
- Using a self-pipe: handler writes a notification byte into a non-blocking pipe; the event loop monitors the read end.
- Using an API that exposes signals as a file descriptor or event source, such as `signalfd` on Linux or equivalent mechanisms on other platforms.
- Using a signal-waiting thread that pushes events into the event loop's queue.

~~~mermaid
flowchart LR
    A["OS signal"]
    B["Safe notification mechanism"]
    C["Event loop"]
    D["Application event"]
    E["Graceful shutdown / reload"]
    A --> B --> C --> D --> E
~~~

The objective is for the handler or ingestion layer to translate the signal into a tiny notification only; application logic runs in normal context, where locking, allocating, logging, and standard APIs are permitted.

### 15.1. Self-pipes must handle full pipes

A self-pipe is typically configured as non-blocking. If the pipe is full, writing a notification may fail with a would-block error. This does not necessarily lose the request if the program maintains a separate pending flag and the event loop checks that flag after waking up.

Do not use individual bytes in the pipe as an exact event counter if signals can coalesce or the pipe can fill. The self-pipe is a wakeup mechanism; application state should be stored somewhere with appropriate semantics.

## 16. Signal masking is not a message queue

Masking delays delivery, yet does not provide an unbounded queue. Standard signals of the same type can coalesce while pending; hence, multiple emissions may be observed as only a single pending signal.

If the program must count every single occurrence accurately or needs payloads, use:

- Pipes or sockets.
- Synchronized in-process queues.
- OS message queues.
- Event counters or notification primitives with counting semantics.
- Inter-process messaging protocols.

Choose the mechanism based on requirements: merely needing to know "shutdown was requested" differs from needing every sensor sample or every transaction.

## 17. Signals can interrupt system calls

A signal may be delivered while a thread is inside a system call. Depending on the API, signal disposition, restart flags, and OS, the system call may restart automatically or fail with an interrupted error (e.g., `EINTR` on POSIX).

Applications must know which APIs can be interrupted:

- File or socket reads/writes.
- Waiting for readiness.
- Sleeps/timers.
- Waiting for child processes.
- Waiting on locks or synchronization primitives.

Do not unconditionally retry every error. With `EINTR`, retrying may be needed if no progress occurred and conditions still apply; with partial progress, update offsets before retrying. With timeouts, recompute remaining time from the overall deadline to avoid extending waits indefinitely.

## 18. Masking does not replace synchronization

Blocking signals on one thread only controls signal delivery to that thread per platform semantics. It does not lock shared data against other threads.

For example, thread A blocks `SIGUSR1` and updates a shared variable. Thread B can still access that variable concurrently. Signal masks do not prevent data races between A and B.

To protect data across threads, use mutexes, atomics, message passing, or proper synchronization primitives. Signal masking only addresses a subset of reentrancy/handler interruption problems within signal scope.

## 19. Signal handlers and mutexes can self-deadlock

Suppose thread A holds mutex M and is interrupted by a signal handler. The handler attempts to acquire M. Thread A cannot continue to release M until the handler returns; the handler waits on M. This causes a deadlock on the very same thread.

Even if the handler does not acquire the same mutex, it might call a logger or allocator using another lock. If the signal interrupts right when that internal lock is held, the handler can still hang.

That is why handlers must follow the async-signal-safe list and keep logic minimal. Do not use signal handlers like ordinary application callbacks.

## 20. Signals that cannot or should not be masked

In POSIX:

- `SIGKILL` and `SIGSTOP` cannot be caught, blocked, or ignored.
- Certain synchronous signals generated by current execution faults, such as `SIGSEGV` or `SIGFPE`, should not be blocked to defer handling.
- In some cases where hardware-generated synchronous signals are blocked, behavior can be undefined per the standard.

Synchronous signals differ from external asynchronous signals. For example, a memory access fault can be caused by the very instruction the thread is executing; deferring it does not make execution state safe.

Do not use signal masks as a general recovery mechanism for memory faults or CPU errors. Such conditions require dedicated error handling and typically process termination or platform-supported recovery.

## 21. Safe shutdown and reload

A common pattern is having the signal handler merely record the request:

- `SIGTERM`: request for orderly process termination on many POSIX systems.
- `SIGHUP`: commonly used by Unix applications as a configuration reload signal, though application semantics are program-defined.
- `SIGINT`: typically raised when a user requests interruption from a terminal.

The application converts the signal into an internal event and then:

1. Stops accepting new work.
2. Notifies workers to stop at safe points.
3. Completes or cancels in-flight work within a deadline.
4. Flushes required data.
5. Closes handles and releases resources.
6. Records termination status.

Do not run the entire shutdown sequence inside the handler. Handlers can run at arbitrary times and face strict limits on safe operations.

## 22. Differences across POSIX, Windows, and other runtimes

Not all platforms have POSIX-style signal masks:

| Platform/model | Related mechanisms | Notes |
| --- | --- | --- |
| POSIX | Signal disposition, per-thread mask, pending signal, `sigwait`. | Standardized semantics, yet OS/API differences remain. |
| Linux | POSIX signals and APIs such as `signalfd`. | `signalfd` is a Linux extension, not portable POSIX. |
| BSD/macOS | POSIX signals plus event mechanisms like `kqueue`. | Details of event and signal integration depend on system APIs. |
| Windows | Console control handlers, process/thread events, exceptions/APCs, and waitable objects. | No equivalent POSIX signal mask for all scenarios. |
| Managed runtimes | Runtime may map some OS signals into callbacks or internal events. | Do not assume all signals are exposed directly or share identical thread semantics. |

A portable runtime layer should define abstractions like shutdown requests, reload events, or child-exit notifications, mapping them onto platform mechanisms. Do not let business logic depend directly on a specific signal number or OS-specific API if cross-platform execution is required.

## 23. Diagnosing signal and event issues

When a signal is unhandled, delayed, or delivered to the wrong thread, check:

| Question | What to verify |
| --- | --- |
| What is the disposition? | Default, ignore, or handler. |
| Which threads block the signal? | Masks of every thread, not just the main thread. |
| Where is the signal directed? | Process-directed or thread-directed. |
| Is the signal pending? | Distinguish blocked from ignored/discarded. |
| Which signal type is it? | Standard coalescing or real-time queued. |
| Is the handler safe? | Does it invoke locks, allocators, loggers, or unsafe APIs? |
| Is the management thread initialized? | Were masks configured before spawning workers? |
| Is the event loop woken up? | Is the self-pipe/notification full or missed? |
| Did a system call hit `EINTR`? | Do retries preserve offsets/deadlines? |
| Which platform? | POSIX, Windows, container, or custom runtime. |

### 23.1. Symptoms and investigation paths

- **Handler runs on an unexpected worker:** check process-directed signals and masks on every thread.
- **Signal handled only once despite multiple sends:** check standard signal coalescing.
- **Program hangs inside handler:** look for mutexes, logging, allocators, or non-async-signal-safe callbacks.
- **Signal manager does not receive signals:** check whether workers were spawned before setting the blocked mask.
- **Event loop sleeps despite flag being set:** check races between check and wait; use atomic wait or notification mechanisms.
- **System call returns interrupted error:** check `EINTR`, partial progress, and remaining deadlines.
- **Shutdown is delayed:** identify cancellation points and which workers hold resources.
- **Signal cannot be safely deferred:** verify whether it is a synchronous fault or non-blockable signal.

## 24. Common misconceptions

**"Blocking a signal means ignoring it."** No. Blocking usually defers delivery and leaves the signal pending; ignore is a disposition that discards the signal.

**"The main thread's mask applies to all threads."** No. In POSIX, each thread has its own mask.

**"Process-directed signals always run on the main thread."** No. The OS can select any eligible thread per delivery rules.

**"Sending the same standard signal multiple times makes the handler run that many times."** No. Emissions can coalesce while the signal is pending.

**"Handlers can call any library function."** No. Handlers are restricted to async-signal-safe operations.

**"Signal masking protects shared data across all threads."** No. It does not replace mutexes/atomics or synchronization.

**"`sigwait` can receive signals regardless of whether other threads block them."** No. Masks must be configured consistently so signals are reserved for the waiting thread as designed.

**"Unblocking and then sleeping is always safe."** No. Signals can arrive between the two steps; use APIs that coordinate masks and waiting atomically.

**"Every signal can be blocked and handled later."** No. `SIGKILL`/`SIGSTOP` cannot be blocked; synchronous faults are unsuitable for deferral like control signals.

**"Signals are message queues."** No. Signals do not guarantee retaining every emission or general payloads; use queues when message semantics are needed.

## 25. Self-check scenarios

**Scenario A — Block and pending.** A thread blocks a standard signal and then the signal occurs. Does the handler run immediately? **No.** The signal usually stays pending until permitted for delivery per disposition.

**Scenario B — Two threads.** Thread A blocks `SIGTERM`, thread B does not. Where can a process-directed `SIGTERM` be delivered? **Potentially to thread B**, if that thread is eligible per platform rules.

**Scenario C — Repeated standard signals.** The same standard signal occurs multiple times while pending. Will every occurrence be received? **No.** Emissions can coalesce into a single pending indication.

**Scenario D — Lock in handler.** A thread holds a mutex and is interrupted by a signal; the handler acquires the same mutex. What is the risk? **Deadlock within the same thread**, because the interrupted thread cannot release the lock.

**Scenario E — Signal manager.** Why block signals before spawning worker threads? **New threads inherit the creator's mask in POSIX; blocking early prevents workers from receiving signals unexpectedly.**

**Scenario F — Wait race.** A program checks a flag, unblocks signals, and then sleeps. Can a wakeup be lost? **Yes.** Use `sigsuspend`/`pselect`/`ppoll` or equivalent coordinated primitives to eliminate the check-to-sleep gap.

**Scenario G — Event loop.** A handler writes a notification to a self-pipe, yet the pipe is full. What must be ensured? **A separate pending state or coalescing mechanism so the event loop still knows to process; do not treat bytes as exact event counts.**

**Scenario H — Signals and data races.** Thread A blocks signals and updates a shared variable; thread B accesses the same variable. Does the mask protect data between the two threads? **No.** Proper multithreaded synchronization is needed.

**Scenario I — `SIGSEGV`.** Should `SIGSEGV` be blocked to handle after a critical section? **No.** This is typically a synchronous fault from the current instruction; deferring it does not make execution state safe.

**Scenario J — Counting every event.** An application needs to receive every notification with its payload accurately. Should standard signals be used? **No.** Use a message queue, pipe, socket, or mechanism with proper queue semantics.

## 26. Takeaways

In the POSIX model, **disposition** determines how a signal is handled, **mask** determines which signals are blocked on each thread, and **pending** indicates a signal occurred but has not yet been delivered. Blocking usually defers rather than ignoring; standard signals can coalesce, while real-time signals have bounded queues. Process-directed signals can be delivered to any eligible thread, so one thread's mask does not represent the whole process.

Keep signal handlers short and use only async-signal-safe operations; move real work to an event loop or signal-waiting thread. Configure masks before spawning workers, save and restore previous masks, prevent check-to-wait races with atomic coordinated APIs, and use separate mutexes/atomics to protect data across threads. Never treat signal masking as a message queue or a recovery mechanism for synchronous faults. These principles apply to program and software runtimes in general, with exact semantics depending on the platform.
