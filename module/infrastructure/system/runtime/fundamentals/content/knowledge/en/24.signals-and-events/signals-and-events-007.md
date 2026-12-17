# Safety Limits of Operations Inside a Signal Handler

Signals are an asynchronous notification mechanism: the operating system or execution environment can transfer control to a signal handler while a program is running. A signal can announce a stop request, process state change, terminal event, or abnormal condition. Because signal arrival timing is not chosen by the running code, a handler can execute while the program is updating a data structure, holding a lock, or mid-way through a library operation.

Consequently, **a signal handler must perform minimal work and use only operations guaranteed safe by the platform in an asynchronous context**. If a handler calls an unsafe function, it can re-enter an interrupted library, deadlock, corrupt internal state, or cause hard-to-reproduce crashes. Complex work should be handed off to a normal execution context, where the runtime can safely use schedulers, mutexes, memory allocation, and standard APIs.

This lesson belongs to the **Signals and Events** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to program and software runtimes in general, not tied to any single programming language. Concrete signal-handler examples primarily illustrate the POSIX model; Windows and other runtimes have their own notification mechanisms, handler restrictions, and APIs, so platform contracts must be followed.

## 1. What is a signal and why are handlers special?

A signal is a notification delivered to a process or execution thread to indicate an event. Examples:

- User requests program termination from a terminal.
- A child process exits.
- A timer expires.
- An abnormal hardware or CPU condition is reported.
- Another process sends a control signal.
- The runtime needs to signal a process-management event.

A handler is the code registered to run when a matching signal is delivered. Unlike an ordinary callback invoked at a known point, a signal handler can be called unexpectedly at any point where the signal is permitted to be delivered.

For example, a program may be in the middle of an operation:

```text
lock(shared_state_mutex)
update(shared_state.part_a)
<signal delivered here>
update(shared_state.part_b)
unlock(shared_state_mutex)
```

If the handler tries to acquire the same mutex again, it can wait for the interrupted thread to release the lock. Yet that thread cannot resume until the handler finishes. This is a form of deadlock caused by reentrancy.

## 2. Execution context of a signal handler

In the traditional POSIX model, a handler typically runs on the thread receiving the signal, interrupting its current control flow. It is not a normal worker queued by a scheduler like an application task.

Key points to understand:

- A handler can interrupt code at any moment when signal delivery is allowed.
- The interrupted thread may be holding mutexes or internal library state.
- The handler may execute on the interrupted thread's stack; some platforms support an alternate signal stack.
- Other signals may be blocked while the handler runs or may nest depending on masks/flags.
- Handlers must never assume the runtime, allocator, logger, or scheduler is in a re-callable state.

On other platforms, control callbacks or notification handlers may follow different models. The general rule remains: handlers run in a restricted context and should not arbitrarily call standard APIs.

## 3. What is async-signal-safe?

**Async-signal-safe** is a property of an operation/function allowing it to be called safely from a signal handler under the platform contract. In POSIX, only functions specified by the standard or platform documentation as async-signal-safe are considered safe to invoke from a handler.

Never infer a function is safe merely because:

- The function is small or runs fast.
- The function did not allocate memory during testing.
- The function normally works in single-threaded programs.
- The function is thread-safe across multiple threads.
- Its name resembles a simple system operation.

**Thread-safe does not mean async-signal-safe.** A thread-safe function may use an internal mutex. If a signal interrupts right while that mutex is held, calling the function again from the handler can deadlock.

### 3.1. Why is an explicit guarantee list needed?

A handler can run while a library function has not finished updating internal state. If the handler calls into that same library, two executions may simultaneously manipulate a structure in an intermediate state.

Libraries are generally not designed to be re-entered from an arbitrary signal handler. Therefore, use only operations with explicit guarantees and keep handlers as small as possible.

## 4. Operations typically unsafe inside a handler

The table below lists categories to avoid inside ordinary POSIX signal handlers unless platform documentation explicitly permits a specific API:

| Operation category | Examples | Why it is dangerous |
| --- | --- | --- |
| Memory allocation/freeing | `malloc`, `free`, runtime allocators | Allocator may hold locks or be updating metadata |
| Buffered I/O | `printf`, `fprintf`, stream operations | I/O library may hold locks and buffers in intermediate state |
| General logging | Loggers, formatters, telemetry SDKs | May allocate, acquire locks, write queues, or invoke multiple libraries |
| Standard synchronization | Mutex locks, condition waits, unguaranteed semaphore APIs | Can block or deadlock with the interrupted thread |
| Runtime management | Creating tasks, scheduling callbacks, allocating objects | Scheduler/heap may be unsafe in handler context |
| Complex processing | Parsing large data, traversing shared structures | Unbounded runtime and structures may be mid-update |
| Exceptions/unwinding | Throwing exceptions, runtime-dependent stack unwinding | Runtime exceptions may allocate, lock, or mutate state |
| Resource closing/locking | Closing many handles, flushing, complex cleanup | Can block, invoke callbacks, or touch in-use state |

Do not call these operations just to log that a signal arrived or to run full application shutdown directly inside a handler.

## 5. Reentrancy and deadlock

**Reentrancy** is the ability for code to be called again before an earlier invocation completes while maintaining valid state. Many library APIs are not reentrant in all contexts.

Example:

1. Main thread calls logger.
2. Logger acquires internal lock and writes into buffer.
3. Signal interrupts main thread.
4. Handler calls logger again.
5. Logger tries to acquire the lock held by the interrupted thread.
6. Handler waits forever; main thread cannot resume to release the lock.

Similar hazards occur with allocators, locales, resolvers, runtime object managers, and I/O libraries.

### 5.1. Why normal mutexes cannot solve this

Mutexes are designed for normal threads that can wait on each other. A signal handler can interrupt the very thread holding a mutex. If the handler waits for that mutex, the scheduler cannot resolve the situation by running the interrupted thread, because that thread only resumes after the handler returns control.

Thus, never use standard mutexes or condition variables inside a handler unless the platform provides a dedicated primitive explicitly documented as safe in this context.

## 6. What should a handler do?

A well-behaved handler typically performs only one of these minimal actions:

- Set a flag indicating the signal arrived.
- Record the event type in a variable with appropriate guarantees.
- Send a wakeup byte/signal via a permitted primitive.
- Perform minimal action permitted by the platform and genuinely needed.
- Return control so normal thread execution continues.

Do not parse requests, write complex logs, free all resources, or run long shutdown sequences inside a handler.

### 6.1. Request flag

In POSIX/C environments, a common pattern is setting an appropriately typed variable such as `sig_atomic_t` and letting the main thread inspect the flag:

```text
shutdown_requested = false

signal_handler(signal):
    shutdown_requested = true

main_loop:
    while not shutdown_requested:
        process_normal_work()

    perform_graceful_shutdown()
```

This pseudocode illustrates the pattern. In C/POSIX, use types and access rules guaranteed for sharing between handlers and interrupted code; `volatile sig_atomic_t` is commonly used for simple flags. Do not generalize that every `volatile` variable or every atomic operation in every runtime is safe inside handlers. Atomics are suitable only if the platform guarantees the operation is lock-free and signal-safe.

### 6.2. Saving and restoring errno

In POSIX, if a handler calls a safe system function like `write`, the thread's `errno` value may be modified. If interrupted code relies on `errno` after the handler returns, the handler should save `errno` on entry and restore it before returning per platform guidelines.

This small detail avoids corrupting the error state of an interrupted operation.

## 7. Converting signals to normal work via self-pipe

A common POSIX technique is the **self-pipe**:

1. The program creates a non-blocking pipe.
2. The handler only writes a small byte to the write end using an operation guaranteed async-signal-safe.
3. The event loop monitors the pipe's read end.
4. When the pipe becomes readable, the event loop wakes up and handles the signal in normal context.

Model:

```mermaid
flowchart TD
    A["Signal delivered"] --> B["Handler sets flag / writes byte to self-pipe"]
    B --> C["Handler returns quickly"]
    C --> D["Event loop sees pipe readable"]
    D --> E["Drain pipe and read state"]
    E --> F["Execute cleanup / reload / shutdown"]
```

Pseudocode:

```text
signal_handler(signal):
    save_errno()
    pending_signal_flag = true
    write(nonblocking_pipe_write_end, one_byte)
    restore_errno()
    return

event_loop:
    wait_for_readable(pipe_read_end)
    drain_pipe()
    if pending_signal_flag:
        pending_signal_flag = false
        handle_signal_in_normal_context()
```

### 7.1. What if the pipe is full?

The write end should be configured non-blocking so the handler never blocks. If the pipe is full, `write` may fail with would-block. This does not necessarily lose the wakeup request if:

- The pending flag was set before writing.
- The pipe already contains data, so the event loop will still wake up.
- The event loop checks the flag after draining.

The self-pipe in this pattern is a **wake-up hint**, not an exact log recording one entry per signal. If exact event counting is needed, use a mechanism with proper queuing semantics; standard signals can coalesce.

## 8. Eventfd and other wakeup mechanisms

On Linux, **`eventfd`** provides a counter-backed file descriptor for signaling between execution contexts. A handler can use a platform-permitted operation to write a notification to `eventfd`; the event loop monitors the descriptor and handles it in normal context.

Other mechanisms may include:

- Pipes or socketpairs.
- OS event objects or completion queues.
- A dedicated event-receiving task/worker.
- A message queue whose send operation has appropriate guarantees.

Not every wakeup primitive is safe to call from a signal handler. Check the async-signal-safe list and OS contract; never assume a thread-safe API works inside a handler.

## 9. sigwait and receiving signals in a normal thread

Rather than running asynchronous handlers, POSIX provides a way to block a set of signals and wait for them in a normal thread using `sigwait`/`sigwaitinfo`.

Model:

1. Block the managed signal group across application threads.
2. Create a signal-waiting thread.
3. That thread calls `sigwait` or an equivalent API.
4. When a signal arrives, the call returns in the waiting thread's normal context.
5. The thread can use mutexes, loggers, schedulers, and normal cleanup per thread rules.

Advantages:

- Avoids running most logic inside asynchronous signal handlers.
- Allows using normal APIs inside the signal-waiting thread.
- Easy to turn signals into messages/tasks for a management component.

### 9.1. Configure masks before spawning workers

In POSIX, a new thread's signal mask is usually inherited from the creating thread. Consequently, programs typically block managed signals before spawning worker threads, leaving a dedicated thread to receive them. Otherwise, signals may be delivered to unintended threads.

Details of process-directed and thread-directed signals must be understood from platform documentation.

## 10. signalfd and event loop integration on Linux

Linux provides **`signalfd`**, allowing blocked signals to be received via a file descriptor monitorable with `poll`/`epoll`.

Model:

1. Block the managed signal group on appropriate threads.
2. Create a `signalfd` for that group.
3. Register the descriptor with the event loop.
4. When signals are pending, the descriptor becomes readable.
5. The event loop reads signal info and handles it in normal context.

`signalfd` is a Linux-specific mechanism, not a universal POSIX API. It is useful for integrating signals into the same event loop alongside sockets, timers, and other descriptors.

Do not install a handler and use `signalfd` simultaneously for the same signal without understanding how disposition/mask interact; designs should pick one consistent reception model.

## 11. Signal masks, delivery, and threads

In POSIX, each thread has a signal mask determining which signals are blocked on that thread. A signal sent to a process may be delivered to an eligible thread that has not blocked it; thread-directed signals follow different rules.

This affects:

- Which thread a handler can run on.
- Which locks that thread might be holding.
- Whether signals are delayed by masks.
- Whether a signal-waiting thread receives the signal.
- Whether threads handle signals consistently.

### 11.1. Blocking and unblocking signals

Masks can create sections where a signal is not delivered to a thread. However, blocking is not a general protection mechanism for all shared data; it only controls signal delivery per platform semantics.

Do not use signal masks as a substitute for mutexes across normal threads. Other threads can still access shared data.

### 11.2. Nested signals

While a handler is executing, the current signal is normally blocked by default inside the handler on POSIX, though mask/flag settings can change behavior. If nesting is permitted, the handler can be re-entered or interrupted by another handler.

Handlers should be designed not to depend on only one invocation being active at a time, unless the platform and configuration guarantee it.

## 12. Standard signals can coalesce

Do not treat signals like a message queue capable of storing every emission.

On POSIX:

- Standard signals are typically represented as pending state; multiple sends of the same type while pending can coalesce into a single delivery.
- Real-time signals have their own queuing and ordering rules, yet still have resource limits and semantics to obey.

Therefore, a handler receiving a signal once does not prove the event occurred only once.

### 12.1. Use signals to indicate state, not to count events unless semantics guarantee it

If the goal is "reload requested" or "shutdown needed," a pending flag may suffice; duplicate signals can coalesce into the same state.

If counting every event, storing payloads, or preventing event loss is needed, use queues/counters/event mechanisms with matching semantics rather than relying on handler invocation counts.

## 13. Asynchronous signals and synchronous CPU faults

Not every signal is a control notification that can be handled and resumed from.

Some signals originate from synchronous conditions such as invalid memory accesses, illegal CPU instructions, or arithmetic errors. They are generally tied to the faulting instruction.

Differences:

| Category | Origin | Perspective |
| --- | --- | --- |
| Asynchronous notification | Timers, terminals, other processes, or external events | May be a control request or notification |
| Synchronous fault/exception signal | Faulting instruction or execution condition | May indicate the program is in an unsafe state to continue |

Do not catch every fault signal and ignore it to keep running. If the faulting instruction executes again, the program may repeat the fault or continue in an undefined state. Recovery is valid only when the platform and application follow an explicit protocol.

## 14. Signal handlers are not the place for graceful shutdown

Graceful shutdown typically involves many steps:

- Stop accepting new requests.
- Mark shutdown state.
- Wake waiting workers.
- Drain queues or reject new work.
- Wait for in-flight operations or request cancellation.
- Flush data and close resources.
- Write logs and emit telemetry.

Most of these steps can block, allocate, acquire locks, or call multiple libraries. Thus, the handler should only record the shutdown request and wake the management thread; normal context executes the full procedure.

### 14.1. Two-phase shutdown

1. **Signal context:** minimal request recording, safe wake-up emission, return control.
2. **Normal context:** check state, stop accepting work, drain/cancel tasks, clean up, log, and exit.

If a handler arbitrarily invokes complex `exit`/cleanup routines, the program can skip necessary cleanup or deadlock inside libraries.

## 15. Managed runtimes and automatic memory management

In runtimes with garbage collectors, object heaps, task schedulers, or exception systems, a signal handler can interrupt the program right while the runtime is:

- Moving or scanning objects.
- Updating allocator metadata.
- Holding a garbage collector lock.
- Changing thread/task state.
- Performing stack unwinding or exception handling.
- Managing handles or callback registries.

Calling APIs that allocate objects, spawn tasks, throw exceptions, or interact with the runtime from a handler can corrupt internal invariants.

If the runtime provides a dedicated API to receive signals or forward signals to an event loop, use that API. Do not assume an ordinary function is safe inside a handler merely because it is written in the same language.

## 16. Example: turning a stop request into an event loop event

A server needs to stop upon receiving a control request:

1. Handler receives the stop signal.
2. Handler sets the pending flag and writes a wake-up to the self-pipe via safe APIs.
3. Event loop observes the pipe is readable.
4. Event loop reads state and invokes the shutdown initiation function.
5. Server stops accepting new connections.
6. Workers finish or cancel requests within the grace period.
7. Completions are drained, and sockets and buffers are cleaned up.
8. Logger writes final report in normal context.

```mermaid
sequenceDiagram
    participant OS as OS
    participant H as Signal handler
    participant P as Self-pipe
    participant E as Event loop
    participant W as Workers
    OS->>H: Deliver shutdown signal
    H->>H: Set pending flag
    H->>P: Write wake-up byte
    H-->>OS: Return
    E->>P: Observe readable
    E->>E: Begin graceful shutdown
    E->>W: Stop new work / drain or cancel
    W-->>E: Complete and cleanup
    E->>E: Close resources and report
```

The handler is not the place to close every connection socket or join workers. It merely wakes the component responsible for coordinating shutdown.

## 17. Testing and diagnosing signal handlers

Bugs inside handlers can be rare because they depend on the exact instant a signal interrupts the program. Combine:

- Code reviews of all APIs called directly or indirectly from handlers.
- Checking whether libraries allocate, lock, or use buffering.
- Stress testing by sending signals while reading/writing, allocating, and shutting down.
- Verifying signal masks on every thread.
- Testing behavior when multiple signals arrive together.
- Testing full pipe/event queue cases and coalesced wake-ups.
- Testing process crashes or handlers running on alternate stacks if used.
- Logging signals in normal context rather than complex logging inside handlers.

### 17.1. Symptoms and likely causes

| Symptom | Possible cause | Investigation path |
| --- | --- | --- |
| Program hangs as soon as signal arrives | Handler acquired a mutex held by the interrupted thread | Inspect locks and APIs called inside handler |
| Heap corruption after signal | Handler called allocator or runtime heap APIs | Audit `malloc`/`free` and object allocations |
| Corrupted logs or deadlock | Handler called logger/stdio while buffer lock was held | Move logging to normal context |
| Shutdown does not begin | Flag unobserved or wake-up lost | Inspect signal masks, pending flag, and self-pipe |
| Missing event counts | Standard signals coalesced or pipe is only a wake-up hint | Do not use signals as event counters |
| Handler runs on unexpected thread | Process-directed signal delivered to unblocking thread | Check masks and configure before spawning workers |
| Callback/task does not run | Handler called unsafe scheduler/runtime API | Forward work through event loop/worker |
| Fault loops infinitely | Ignored synchronous fault without fixing cause | Identify faulting instruction and condition |

### 17.2. Review checklist

1. List every operation called directly or indirectly by the handler.
2. Verify each operation against the platform's async-signal-safe list.
3. Confirm the handler never blocks, never acquires mutexes, and never allocates.
4. Check how flags/state are shared with normal code.
5. Check `errno` or thread state that must be preserved.
6. Identify which threads can receive signals and each thread's signal mask.
7. Check duplicate signals, nested delivery, and coalescing.
8. Check the wake-up channel when queues/pipes are full.
9. Verify cleanup and shutdown run only in normal context.

## 18. Common misconceptions

**"Thread-safe means callable from a signal handler."** False. Thread-safe functions can use locks and still deadlock when re-entered from a handler.

**"Handlers can call a logger to record the signal."** Usually unsafe. Loggers may allocate, lock, or use stdio; move logging to normal context.

**"Making the handler really fast is enough."** Insufficient. Handlers must use operations guaranteed async-signal-safe; fast calls to unsafe APIs can still corrupt the program.

**"All resources can be cleaned up directly inside the handler."** Do not. Cleanup can block, lock, invoke callbacks, or free memory.

**"Every sent signal produces one handler invocation."** Not always true. Standard signals can coalesce while pending.

**"Self-pipes store every signal accurately."** Not necessarily. Pipes can fill and signals can coalesce; typically treat it as a wake-up hint while real state lives in an appropriate flag/queue.

**"A non-blocking pipe makes all operations in the handler safe."** False. Only platform-permitted operations are safe; non-blocking only prevents one form of blocking.

**"Synchronous faults can be ignored and execution continued."** Unsafe if the fault's cause persists or program state is corrupted.

**"Signal masks replace mutexes."** False. Masks control signal delivery, not shared data protection across threads.

## 19. Self-check

**Question 1.** Why should signal handlers avoid calling loggers or `printf`?

**Answer:** These functions may use locks, buffers, or allocators. If a signal interrupts right while the library holds internal state, calling them again can deadlock or corrupt state.

**Question 2.** How does async-signal-safe differ from thread-safe?

**Answer:** Thread-safe guarantees behavior when multiple threads call according to the function contract; async-signal-safe must also be safe when invoked asynchronously mid-execution of other code, even while a library is in an intermediate state.

**Question 3.** What should a handler usually do when receiving a shutdown request?

**Answer:** Set a pending flag and emit a safe wake-up; the event loop or management thread executes graceful shutdown in normal context.

**Question 4.** Why should a self-pipe be used as a wake-up hint rather than an exact event counter?

**Answer:** Non-blocking pipes can fill and standard signals can coalesce. Use queues/counters with proper semantics if every individual event must be preserved.

**Question 5.** Why block signals before spawning worker threads in the `sigwait` model?

**Answer:** New threads usually inherit the signal mask from the creating thread. Configuring masks beforehand ensures signals are routed to the signal-waiting thread as designed.

**Question 6.** Can a signal handler acquire a mutex to protect a shared variable?

**Answer:** Standard mutexes should not be used. The handler can interrupt the thread holding the mutex and deadlock. Use flags or appropriately guaranteed primitives.

**Question 7.** Why can't every signal be treated as a request that can be handled and resumed?

**Answer:** Some signals reflect synchronous faults tied to a faulting instruction. Ignoring them without fixing the cause can repeat the fault or leave the program running in an unsafe state.

**Takeaway:** Signal handlers execute in an asynchronous context where the program may be holding locks or updating internal state. Call only operations guaranteed async-signal-safe by the platform; handlers usually just set a flag or emit a wake-up and return. Hand off cleanup, logging, scheduler work, and graceful shutdown to an event loop or normal thread using self-pipes, `eventfd`, `sigwait`, or equivalent mechanisms. Understand signal masks, thread delivery, coalescing, and the difference between notification signals and synchronous faults. These are safety principles for program and software runtimes in general, independent of programming language.
