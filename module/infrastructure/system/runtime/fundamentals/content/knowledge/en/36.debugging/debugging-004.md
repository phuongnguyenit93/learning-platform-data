# Reading Stack Traces and Distinguishing Running vs. Waiting States

## 1. What Does a Stack Trace Tell You?

When a program encounters an error or when an operator captures process state, the runtime can provide a **stack trace**: a list of frames describing the chain of calls leading to the recorded location. Each frame usually indicates a function/method, module or file, source position if symbol/debug information is available, and some execution context details.

A stack trace helps answer: **which calls did the control flow pass through, and where is it right now?** By itself, it does not fully answer: is the thread actively using CPU, waiting on a lock, waiting on I/O, or merely paused by the scheduler?

To diagnose runtime issues, combine stack traces with **execution state**:

- **Running:** the execution context is actively being executed by a CPU at the moment of observation.
- **Runnable/Ready:** ready to run, but waiting for the scheduler to allocate CPU time.
- **Blocked/Waiting:** waiting for a condition, resource, event, or another operation.
- **Timed waiting/Sleeping:** waiting until a timeout expires or a deadline is reached.
- **Terminated:** the execution context has ended.

State names and classifications vary across OSes, runtimes, and observability tools. A thread might be in OS state `Running` while an internal logical task processes a callback; a coroutine might be `Waiting` while its OS thread runs another coroutine. Therefore, you must clarify whether you are viewing the state of an OS thread, runtime task, fiber, coroutine, or process.

This lesson belongs to the **Debugging** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring the runtime of programs and software in general, independent of programming language. The focus is on reading stack traces systematically, understanding snapshot limitations, distinguishing CPU execution from waiting, and combining multiple forms of evidence to find root causes.

| Term | Meaning |
|---|---|
| **Stack trace / call stack** | A list of frames showing the call chain at a point in time or at a failure point |
| **Stack frame** | An activation/call context of a function or routine |
| **Program counter / instruction pointer** | The location of the instruction currently executing or to be resumed |
| **Thread dump** | A snapshot of the states and stacks of multiple threads in a process |
| **Running** | Actively executing on a CPU |
| **Runnable / Ready** | Able to run, but waiting on the scheduler |
| **Blocked** | Waiting on a condition such as a lock or resource |
| **Waiting** | Waiting on an event, completion, or signal |
| **Timed waiting** | Waiting with a time bound |
| **Parked** | Suspended until signaled/unparked by a runtime primitive |
| **In-flight task** | Work that has started but has not yet completed |
| **Sampling** | Capturing state periodically over time to observe trends |

## 2. Stacks, Frames, and Call Chains

When one function calls another, the runtime/ABI typically maintains information to resume the previous call after the new call finishes. This information is commonly represented via stack frames or an equivalent mechanism.

A frame may contain or be linked with:

- Return address: where to resume after the function finishes.
- Saved registers or information to restore execution context.
- Parameters and local variables, depending on ABI/compiler.
- Frame pointer or unwind metadata.
- Exception/unwind information or runtime metadata.

Not all local variables reside on the stack. Compilers may keep variables in registers, optimize them away, or move data elsewhere. Thus, a stack trace usually shows the call path rather than a complete dump of all program variables and state.

### 2.1. Example of a Call Stack

~~~text
main
  -> handle_request
      -> load_document
          -> read_file
              -> operating_system_read
~~~

If a snapshot is taken while `operating_system_read` is waiting on I/O, the frames above show which request triggered the operation. However, frame names alone cannot tell whether the I/O wait is normal or hung; you need state, wait duration, resources, and related threads.

### 2.2. Top Frame Is Usually the Most Recent Location

In many stack traces, the first frame is the current location or the frame closest to the error; subsequent frames are callers. However, formatting and display direction depend on the tool. Always check the output convention before reading top-down or bottom-up.

### 2.3. A Stack Trace Is Not Necessarily Full History

A stack trace is usually a snapshot of an active call chain or the call chain at exception time. It does not record every function that ran earlier. To know event history, you need logs, traces, profilers, or event recording.

## 3. How to Read a Stack Trace in Order

A practical reading workflow:

1. Identify the relevant thread/task or request.
2. Locate the frame closest to the current position/failure point per the tool's convention.
3. Identify the module, function, and source location.
4. Read callers to understand the business path.
5. Find the boundary where the program crosses into the OS, runtime engine, driver, or dependency.
6. Determine which frame is waiting and which frames are just callers holding context.
7. Cross-check state, timestamps, CPU usage, and other stacks.

### 3.1. Start from Meaningful Frames

A stack trace may contain many frames from the runtime, scheduler, dispatcher, event loop, or native libraries. Do not ignore them, but locate the first frame belonging to application code to understand the business work.

### 3.2. Read Backward Across Boundaries

If the stack ends in a system call or native wait primitive, trace upward through callers to see where the application requested that operation. For example, `poll`, `epoll_wait`, `select`, `read`, `futex`, or a wait API may be legitimate waiting points, whose meaning depends on the caller and wait condition.

### 3.3. A Familiar Frame Does Not Automatically Prove a Bug

Frames like `sleep`, `park`, `wait`, `accept`, `read`, or `lock` can appear during normal operation. Determine what that thread's role is, whether the wait duration makes sense, and whether the system is making progress.

## 4. Symbols, Debug Information, and Source Locations

A stack trace is only as useful as the tool's ability to resolve addresses into meaningful names.

### 4.1. Symbols

Symbols map addresses or internal names to functions, modules, and sometimes source locations. Without symbols, output may contain only raw addresses, offsets, or stripped/truncated names.

### 4.2. Debug Information

Debug information can contain mappings between machine code and source lines, types, variable locations, or unwind metadata. Production binaries may split debug symbols into separate artifacts to reduce size and limit exposing unnecessary internals.

### 4.3. Source Lines Are Not Always Exact

One source line can map to multiple instructions; compilers can inline, reorder, or merge instructions. Under heavy optimization, debuggers may display approximate line numbers or mark local variables as unavailable/optimized out.

### 4.4. Build IDs and Matching Symbol Versions

Symbols must match the exact binary that ran. Using symbols from another build can yield wrong function names or line numbers. Store build IDs, debug artifacts, and source revisions alongside every release.

### 4.5. Native Stacks and Managed Stacks

A process may interleave managed frames and native frames. When crossing FFI or native extensions, stack traces may need symbols from both sides. Without native symbols, the most critical part of the call path may show only addresses or generic library names.

## 5. Inlining, Optimization, and Missing Frames

Compilers can inline functions, omit frames, or transform call paths for optimization. Thus, having 5 functions in source code does not guarantee the stack trace will always display 5 frames.

Common cases:

- A function is inlined into its caller.
- Tail-call optimization eliminates an intermediate frame.
- A function is eliminated or merged.
- Frame pointers are omitted, though unwind metadata may still reconstruct the stack.
- A local variable no longer exists at the current instruction.
- The runtime/JIT switches code versions while the program runs.

When reading a stack trace, do not conclude a function never ran just because its frame is missing. Check compiler/runtime metadata and build mode.

## 6. Exception Stack Traces, Thread Dumps, and Sampled Stacks

These three outputs serve different purposes:

| Type | Timing/Source | Primary Question |
|---|---|---|
| **Exception stack trace** | When an exception/error is created or recorded | Which call path produced the error? |
| **Thread dump** | Process snapshot at capture time | Where are threads and what state are they in? |
| **Sampled stack/profile** | Repeatedly sampled over time | Where are CPU time or execution concentrated? |

### 6.1. Exception Stack Trace

An exception trace usually reflects the call path at the point the exception was created or thrown. It may be stored and logged later, so the log timestamp is not necessarily when the error happened.

### 6.2. Thread Dump

A thread dump typically captures many threads at nearly the same moment. It helps uncover deadlocks, blocked threads, pool starvation, or many workers waiting on a single dependency.

### 6.3. Sampled Stack

Profilers sample stacks at multiple points in time. If a function appears frequently in CPU samples, it may consume substantial CPU. However, if a profiler samples only on-CPU execution, sleeping or I/O-waiting threads may rarely appear. Distinguish CPU profiling from wall-clock profiling.

## 7. Distinguishing Running, Runnable, and Waiting

States are generally understood as follows:

| State | Meaning | CPU Usage at That Moment |
|---|---|---|
| **Running** | Actively executed by CPU | May be consuming CPU |
| **Runnable/Ready** | Ready to run, waiting on scheduler | Not executing while waiting |
| **Blocked** | Waiting on a condition/resource, e.g., a lock | Usually consumes no CPU while blocked |
| **Waiting** | Waiting on an event, completion, or signal | Usually consumes no CPU while waiting |
| **Timed waiting** | Waiting with a timeout/deadline | Usually consumes no CPU while waiting |
| **Terminated** | Finished executing | No longer scheduled |

This is a conceptual model. OSes may name states differently, merge states, or report states at a different granularity. A runtime may maintain its own task states atop an OS thread.

### 7.1. Running Does Not Mean the Whole Process Is Running

A multi-threaded process can have one running thread, several runnable threads, and many waiting threads simultaneously. An aggregate process state does not adequately describe individual execution contexts.

### 7.2. Runnable Is Not the Same as Running

A runnable thread may not yet have been granted CPU time. If many threads are runnable while CPU quotas are low or scheduler contention is high, threads can stall for a long time without being blocked on any lock.

### 7.3. Waiting Is Not Necessarily a Bug

Idle workers waiting on queues, event loops waiting on I/O, timers waiting for deadlines, and threads waiting on conditions can all be normal states. Check whether the awaited condition can actually occur and whether the wait duration is reasonable.

## 8. Blocked, Waiting, Sleeping, and Parked

Terminology differs across runtimes:

- **Blocked:** typically indicates a thread cannot proceed until a condition is met, such as acquiring a mutex.
- **Waiting:** waiting for an event, condition, future, or completion.
- **Sleeping:** voluntarily pausing until a specific time or duration elapses.
- **Parked:** the runtime scheduler suspends an execution context until unparked/resumed.
- **I/O wait:** waiting for an I/O operation or readiness/completion from the OS/device.

Do not treat these labels as a universal enum across all runtimes. One tool might show `WAITING` for both condition waits and other primitives; an OS tool might display only kernel-level states.

### 8.1. Sleep Differs from Waiting on a Lock

Sleeping usually does not require another thread to release a resource; it waits on a timer/deadline. Lock waits depend on the lock's owner or state. If a stack shows `sleep`, check whether it is intentional backoff or a workaround masking a bug.

### 8.2. I/O Wait Differs from CPU-Bound Execution

A thread waiting on socket/file completion typically uses negligible CPU. If a thread runs continuously in a parser/loop with high CPU, the issue is likely computation or spinning rather than I/O wait.

### 8.3. Parked Tasks May Not Own an OS Thread

In async runtimes, coroutines/tasks can be parked while their OS thread returns to the scheduler to run other tasks. An OS thread dump may show only the event loop waiting; a runtime-specific dump reveals which tasks are parked.

## 9. OS Thread State Differs from Task/Coroutine State

A runtime can multiplex many tasks onto a pool of OS threads:

~~~mermaid
flowchart TD
    A["OS thread pool"] --> B["Scheduler / event loop"]
    B --> C["Task A: running"]
    B --> D["Task B: waiting for I/O"]
    B --> E["Task C: runnable"]
    D --> F["I/O completion event"]
    F --> B
~~~

Task B waiting on I/O does not necessarily hold a dedicated OS thread. The OS thread can keep executing other tasks. Therefore:

- Low OS thread count does not mean low task count.
- One OS thread can sequentially execute many coroutines.
- A waiting task does not necessarily put the thread in a waiting state.
- A blocking call on an event loop can stall many other tasks from progressing.

### 9.1. Blocking Calls in Async Runtimes

If a callback/event-loop thread invokes a long blocking operation, the scheduler cannot run other tasks on that thread during the block. The stack may show a call like synchronous file read or lock wait; individual task states might not appear in an OS thread dump.

### 9.2. Thread Pool Starvation

If every worker thread is blocked waiting on other work that must run on the same pool, new tasks cannot be scheduled. Worker stacks may all sit in wait/join/acquire. This is starvation even without a traditional lock deadlock.

## 10. Reading Stacks to Distinguish CPU-Bound vs. Waiting

A single stack snapshot reveals location, but distinguishing CPU-bound work from waiting requires combining:

- Thread/task state.
- CPU time and wall-clock time.
- Multiple stack samples over time.
- Wait reasons or blocking primitives.
- Queue depth and in-flight counts.
- Lock owners or dependency latency if available.

### 10.1. Signs of CPU-Bound Work

- Thread is frequently running/runnable.
- CPU time increases rapidly.
- Multiple CPU samples repeat the same function/loop.
- No obvious wait primitive at the top frame.
- Throughput may scale with CPU capacity until another bottleneck appears.

### 10.2. Signs of Waiting

- Thread is frequently blocked/waiting/sleeping.
- CPU time is low while wall-clock time increases.
- Stack terminates at a lock, condition, I/O, future wait, or queue acquire.
- Many threads wait on the same resource or owner.
- Queue age, pool waiters, or dependency latency increase.

### 10.3. Signs of Runnable Without CPU Allocation

- Thread remains in runnable/ready state for a long period.
- CPU quota or host contention is high.
- Thread CPU time rises little compared to wall time.
- Many runnable threads compete for a small set of cores.

This case differs from waiting on a lock. Raising timeouts or swapping lock types will not fix scheduler delays.

## 11. Wall-Clock Time and CPU Time

These two metrics answer different questions:

- **Wall-clock time:** actual elapsed time from start to finish.
- **CPU time:** time the CPU spent actively executing the execution context's code.

For example, a request takes 5 seconds of wall time yet uses only 20 ms of CPU. Most of the remaining time may be spent in queues, networks, I/O, locks, schedulers, or dependencies.

A function consuming 2 seconds of CPU time may be a computation hotspot even if request wall time is longer. Conversely, a function with 2 seconds of wall time and minimal CPU is likely waiting.

### 11.1. Process-Wide CPU Utilization Can Hide Hot Threads

A process has 16 threads, yet only one thread spins on a single core. Overall CPU might show a small fraction of total machine capacity while that one thread saturates a core. Inspect per-thread CPU or sampled stacks.

### 11.2. Clocks Used to Measure Duration

Durations should be measured with an appropriate monotonic clock/timer. Wall clocks can jump due to manual edits or NTP adjustments; calendar timestamps and elapsed time are not the same concept.

## 12. Lock Contention and Reading Waiting Thread Stacks

When a thread waits on a mutex/monitor/semaphore, the stack shows the call path leading to the acquire operation. However, understanding contention requires knowing:

- Which lock or synchronization primitive?
- Which thread owns the lock if there is an owner?
- Is the owner running or also waiting?
- How long does the critical section hold the lock?
- Is there inconsistent lock ordering?
- Is I/O or a callback performed while holding the lock?

### 12.1. A Waiting Thread Does Not Prove Deadlock

A thread might wait briefly on a lock while the owner is making progress. Deadlock requires an unbreakable dependency cycle, or evidence that participants cannot satisfy the wait condition.

### 12.2. Waiter and Owner Stacks Must Be Read Together

If T1 waits on lock L, find L's owner. Then inspect where the owner is. If the owner is doing finite work, it may simply be contention. If the owner waits on a lock held by T1, a deadlock cycle may exist.

### 12.3. Lock Convoy

Many threads may queue up for the same lock. When the lock is released, threads repeatedly take turns acquiring and yielding it. Throughput can drop and context switches spike even without a deadlock.

## 13. Deadlock, Livelock, and Starvation

These three conditions are distinct:

- **Deadlock:** execution contexts wait on each other in a cycle or unbreakable dependency; no participant can make progress.
- **Livelock:** participants remain active/changing state without completing useful work, such as endlessly retrying or yielding to one another.
- **Starvation:** a participant is continually denied resources or execution turns while the rest of the system continues progressing.

### 13.1. Deadlock Cycle

~~~mermaid
flowchart LR
    T1["Thread 1 owns Lock A"] -->|"waits for"| Lb["Lock B"]
    Lb --> T2["Thread 2 owns Lock B"]
    T2 -->|"waits for"| La["Lock A"]
    La --> T1
~~~

Stack traces can show both T1 and T2 waiting on locks, but confirming a cycle requires owner/wait-for information or a thread dump containing lock metadata.

### 13.2. Livelock Often Looks Like Running

Threads may burn CPU while stacks continually appear in retry/backoff/compare-and-swap loops. Useful throughput is low despite high activity. Measure completed work, retry counts, and state changes, not just CPU.

### 13.3. Starvation Can Happen Without Deadlock

A low-priority worker might never get scheduled CPU time, or a request might never acquire a connection because the pool is always grabbed by other requests. The rest of the system still finishes other work.

## 14. Event Loops, Queues, and Waiting States

An event loop normally waits for events when no callbacks are ready. The stack may pause inside a poller such as `epoll_wait`, `kqueue`, `IOCP`, or an equivalent API. This is usually a normal idle state.

Things to verify:

- Are events registered?
- Do event sources actually emit completions?
- Is the callback queue growing?
- Is a callback blocking the event loop?
- Are tasks stuck pending indefinitely?
- Does cancellation release registrations/handles?

### 14.1. Idle Event Loop Waiting vs. Blocked Event Loop

An event loop waiting in a poller when idle is healthy. An event loop blocked inside a slow synchronous handler is a different problem: it cannot return to the poller to dispatch new events.

### 14.2. Queue Depth and Stack Traces Complement Each Other

Growing queues while worker stacks sit in dependency waits point to consumers slowed down by dependencies. Growing queues while workers are CPU-bound suggest insufficient compute capacity. Steady queue depth with rising oldest item age can indicate a stuck item or hot partition.

## 15. Async Stack Traces and Logical Call Chains

In async execution, a function can finish its synchronous portion and store a continuation to resume when an event fires. Thus, the native call stack at one moment does not hold the full logical call chain from when the request began.

Runtimes can provide async stack traces that stitch across continuation/coroutine boundaries to show the logical path:

~~~text
handle_request
  -> await load_profile
      -> await read_remote_store
          [suspended: waiting for response]
~~~

This is a logical stack, not necessarily stack frames physically sitting on an OS thread. It helps trace requests across suspension points.

### 15.1. Async Stacks Can Be Truncated or Lose Context

If a task is scheduled without propagating context/correlation, async stacks may fail to connect back to callers. Some runtimes retain only partial continuation chains to reduce overhead.

### 15.2. Callback and Message Boundaries

When work crosses a queue, broker, or another process, synchronous call stacks cannot connect naturally across the boundary. Distributed traces, correlation IDs, and message metadata link those processing segments.

## 16. Multiple Snapshots Over Time Are More Reliable Than One

A single stack dump is a snapshot of one instant. A thread might happen to wait briefly on a lock or just get preempted by the scheduler. Taking multiple snapshots spaced appropriately helps separate transient states from persistent stalls.

### 16.1. Identical Stacks Do Not Automatically Mean a Hang

If the same thread shows the same stack across three snapshots, it could be:

- Waiting normally for an event that has not arrived yet.
- Blocked for a long time.
- Spinning inside a loop.
- Not receiving CPU from the scheduler.
- Snapshots taken too close together to observe progress.

Correlate state, CPU time, wait reasons, and data changes.

### 16.2. Changing Stacks Do Not Automatically Mean Useful Progress

Livelock or retry loops can change stacks constantly without finishing work. Track completion counters and business outcomes to verify real progress.

### 16.3. Sampling Interval

Intervals that are too short produce redundant correlated data and overhead; intervals that are too long can miss brief events. Choose intervals based on incident duration and tool cost, keeping accurate timestamps on every snapshot.

## 17. From Stack Trace to Root Cause: A Diagnostic Workflow

1. Identify the process, thread/task, request, and timing of the issue.
2. Capture stack traces/thread dumps using an appropriate tool.
3. Verify symbols/debug information match the running build.
4. Determine the state of the exact execution context.
5. Read the top frame and callers down to OS/runtime/dependency boundaries.
6. Compare CPU time, wall time, and multiple snapshots.
7. If waiting, find the wait reason, owner, queue, or dependency.
8. If running/runnable, inspect CPU hotspots, scheduling, and contention.
9. Check related threads/tasks for cycles or starvation.
10. Confirm via metrics, logs, traces, or reproduction before fixing.

### 17.1. Initial Triage

| Observation | First Investigation Direction |
|---|---|
| Running + high CPU | Hot loop, computation, spin, lock-free retry |
| Runnable + low CPU growth | Scheduler contention, CPU quota, priority |
| Blocked + identified lock owner | Critical section, lock ordering, owner progress |
| Waiting + future/event | Producer, completion path, cancellation |
| Timed waiting/sleep | Timers, backoff, polling interval, timeouts |
| I/O wait | Device/network/storage, completions, and timeouts |
| Thread pool workers all waiting | Pool starvation or dependency bottleneck |
| Event loop in a blocking call | Blocking operation on event-loop thread |
| Many threads waiting on one dependency | Dependency saturation or pool exhaustion |

These are investigative triage hints, not automatic conclusions. A single stack/state is never enough to prove root cause.

## 18. Example: Slow Request Waiting on a Connection Pool

Suppose a request has the stack:

~~~text
handle_request
  -> load_customer
      -> connection_pool.acquire
          -> condition_wait
~~~

Thread state is `WAITING`, and CPU time barely increases. Pool metrics show all connections are currently checked out and the waiter count is rising.

Interpretation:

- The request has not run any query yet; it is waiting for a connection.
- CPU optimization inside `load_customer` will not resolve the wait point.
- Inspect which borrower holds connections for too long, whether transactions/cursors are closed, and whether pool capacity is adequate.
- Adding workers without expanding pool capacity will only increase waiters.

The stack trace pinpoints where the wait occurs; pool metrics and borrower stacks pinpoint the contended resource.

## 19. Example: High CPU from a Retry Loop

A thread repeatedly shows the stack:

~~~text
process_job
  -> update_shared_state
      -> compare_exchange_loop
          -> retry
~~~

Thread state is frequently `RUNNING`, CPU time grows fast, yet completion throughput does not scale proportionally. Multiple threads contend on the same shared state.

This may indicate contention or livelock-like retry behavior. Inspect retry counts, contention rates, atomic operation success rates, and ways to reduce contention via sharding, batching, or appropriate backoff.

## 20. Example: Event Loop Not Processing New Events

Thread dumps show the event-loop thread inside a synchronous call to a remote service. Callback queues grow and latency spikes across many requests, yet total CPU remains low.

Interpretation:

- The event loop is not sitting idle waiting in the poller.
- It is blocked inside a handler.
- Other events cannot be dispatched on that thread.
- Move the operation to an async/non-blocking API or a dedicated worker pool, along with timeouts and cancellation.

## 21. Limitations and Risks of Capturing Stack Dumps

Stack dumps are useful, but they incur overhead and can expose data:

- May pause or slow down threads during capture depending on the tool.
- Produce large outputs in processes with many threads.
- Can contain paths, queries, arguments, or sensitive data.
- May fail to unwind native frames if symbols are missing.
- Snapshots can miss short-lived states.
- Stacks can be truncated due to depth/output limits.
- Some runtimes provide only logical stacks or partial stacks.

Choose tools with appropriate intrusiveness, protect outputs, redact sensitive data, and record timestamps/build IDs. In production, follow operational policies and restrict access to dumps.

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "A stack trace proves the thread is using CPU." | It shows the call path; you need state and CPU-time evidence. |
| "A thread in WAITING means the process is hung." | Waiting can be normal idle behavior or awaiting an event. |
| "Runnable means currently running." | Runnable means ready; the scheduler may not have granted CPU yet. |
| "Low CPU means all threads are idle." | One thread might saturate a single core while others wait. |
| "One stack snapshot proves deadlock." | You need a wait-for cycle/owner or evidence progress is impossible. |
| "Missing function frame means the function didn't run." | Inlining, optimization, and tail calls can eliminate frames. |
| "Source lines in stacks always mark exact instructions." | Source-to-machine mappings can be approximate under optimization. |
| "Exception stack traces and thread dumps are the same." | One captures an error's call path; the other snapshots many contexts. |
| "OS thread state equals coroutine state." | Runtime tasks can be multiplexed atop OS threads. |
| "Event loop sitting in a poller means it's hung." | Waiting in a poller when idle is usually normal. |
| "Same stack across multiple snapshots proves deadlock." | It may be a valid wait; check state, owner, and progress. |
| "Changing stacks prove work is progressing." | Retries/livelocks can change stacks without finishing work. |
| "Process CPU percentage is enough to find hot threads." | Per-thread CPU or sampled stacks are needed with multiple threads. |
| "Caller timeout proves the operation stopped." | Background operations may still be in flight depending on API semantics. |

## 23. Mental Model for Reading Stack Traces and Execution States

~~~text
          IDENTIFY PROCESS / THREAD / TASK
                       |
                CAPTURE STACK
                       |
             RESOLVE SYMBOLS / BUILD
                       |
              READ CALL CHAIN
                       |
              CHECK EXECUTION STATE
                /            \
           RUNNING          WAITING
              |                |
        CPU / SAMPLES      WAIT REASON / OWNER
        HOT LOOP / SPIN    I/O / LOCK / EVENT / POOL
              \                /
               CORRELATE METRICS / TRACES
                       |
             VERIFY PROGRESS OR STALL
                       |
                 ROOT CAUSE
~~~

A stack trace tells you where an execution context is in its call path; execution state tells you whether it is running, ready to run, or waiting on a condition. Distinguish OS thread states from task/coroutine states, read build-matched symbols, examine multiple snapshots, and correlate CPU time, wall time, wait reasons, queues, and dependencies.

When debugging runtimes, identify **which thread or task the stack belongs to, what the top frame means, which boundaries the call path crosses, whether state matches the same execution context, whether CPU time grows, if waiting then waiting on whom/what, and whether the system completes useful work across snapshots**. Combining stack traces with state, metrics, logs, and tracing distinguishes CPU-bound work, lock contention, I/O waits, scheduler delays, deadlocks, and starvation across software runtimes in general, independent of any specific programming language.
