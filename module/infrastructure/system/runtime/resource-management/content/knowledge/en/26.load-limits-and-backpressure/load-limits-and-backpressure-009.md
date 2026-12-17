# Avoiding blocking on event loops and signal-handling threads

## 1. Why is blocking on these two thread types dangerous?

Event loops and dedicated signal-handling threads act as dispatchers. They receive events, determine what work is needed, and hand execution off to appropriate components. If either thread is tied up too long by I/O, locks, sleeps, or heavy computation, other events wait even when CPU or other workers still have capacity to work.

On an event loop, a single thread can serve thousands of sockets, channels, timers, and callbacks. One lengthy blocking operation on the loop stalls numerous connections simultaneously. On a signal-handling thread, a blocked handler delays shutdown, config reloads, or subsequent signals; in some native environments, calling unsafe functions from a signal handler can deadlock the process or corrupt runtime state.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, dispatcher threads must be managed alongside CPU, heap, off-heap memory, sockets, file descriptors, connection pools, and queues. This lesson focuses on keeping event loops and signal paths short, offloading work to bounded executors, handling overload, and performing graceful shutdown within deadlines.

## 2. How does an event loop work?

An event loop typically executes a cycle:
1. Wait for I/O or timer events.
2. Receive ready events.
3. Invoke the corresponding callbacks.
4. Perform short, non-blocking processing.
5. Return to wait for the next events.

One event loop can manage many channels. Because callbacks usually execute sequentially on the same loop, callback A blocking for 500 ms prevents callbacks B, C, and D from running during that interval.

This model appears in Java NIO `Selector`, Netty `EventLoop`, Vert.x, Reactor Netty, Node.js, and many reactor/proactor runtimes. API details differ, yet the rule is universal: the dispatcher thread must return to the loop as quickly as possible.

### 2.1. Event loops are not worker pools

Event loops decide when to process events and dispatch callbacks. Worker pools perform time-consuming or blocking work. Never treat an event loop as a general-purpose background thread just because callbacks fire there.

A short callback can parse headers, validate state, update a state machine, and enqueue work. Database queries, synchronous HTTP calls, reading large files, or payload compression belong on an appropriate executor.

## 3. Event-loop latency and callback duration

Two key metrics:
- Callback execution time: duration a callback runs on the event loop.
- Event-loop lag: delay between when the loop expects to handle a timer/event and when it actually runs.

A 20 ms callback is already long if the system targets single-digit millisecond latency. No universal threshold fits every application; set budgets based on SLOs, throughput, and connections per loop.

For instance, if an event loop serves 10,000 connections, a 100 ms blocking callback does not just slow one request—every channel served by that loop can be delayed.

Monitor p50/p95/p99 callback durations and loop lag. A low average can mask rare callbacks stretching to seconds.

## 4. Operations that often accidentally block event loops

Inspect the following closely if invoked directly inside callbacks:

- Synchronous JDBC or ORM queries.
- Synchronous HTTP clients, DNS lookups, or blocking TLS handshakes.
- Synchronous file I/O, `fsync`, or reading large files.
- `Thread.sleep()`, `Future.get()`, `CompletableFuture.join()`.
- `CountDownLatch.await()`, `Semaphore.acquire()`, or `BlockingQueue.take()`/`put()`.
- Lock contention on `synchronized` or `ReentrantLock`.
- Synchronous logging appenders when disk/network slows down.
- Serializing, decompressing, encrypting, hashing, or running regex on large payloads.
- Iterating huge collections or running unbounded-cost algorithms.
- Waiting for user input, remote responses, or callbacks from another thread.

Not every method named `async` is strictly non-blocking. An API may execute DNS resolution, initialization, or serialization synchronously before returning a `Future`. Check contracts and profile actual execution paths.

### 4.1. Lock contention is also blocking

A callback performing zero I/O can still block waiting on a lock held by another thread. If the lock owner is querying a database or doing lengthy work, the event loop stalls behind it.

Prefer state confinement: each channel/session state is mutated only on its owning event loop. When sharing state is necessary, use message passing, immutable snapshots, or brief atomic operations instead of coarse locks.

### 4.2. CPU-intensive work also makes loops unresponsive

A compute loop making zero blocking calls still monopolizes CPU and fails to yield control back to the event loop. Compression, cryptography, image processing, huge payload parsing, and sorting must be offloaded to a CPU executor or split into bounded chunks.

Never equate "no I/O" with "non-blocking."

## 5. Separating blocking I/O and CPU work

Dedicated executors per workload type keep one task group from starving workers of another:

- Event loop: I/O dispatch and short callbacks.
- Blocking I/O executor: JDBC, filesystem, or synchronous client APIs.
- CPU executor: encode/decode, compression, cryptography, and heavy computation.
- Scheduler: timers and delayed tasks; timer callbacks only enqueue work.
- Signal/shutdown coordinator: lifecycle coordination and cleanup.

Never share a single pool for everything when workloads have different profiles. A burst of database requests waiting on connections can occupy all workers and stall CPU tasks or shutdown controls.

### 5.1. Bounded blocking executor example

    ThreadPoolExecutor blockingIoExecutor =
        new ThreadPoolExecutor(
            16,
            16,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );

This pool has 16 workers and a max queue of 256 tasks. When both workers and queue are full, submissions are rejected so the app can apply backpressure.

Numbers are illustrative. Size worker counts to database limits, file descriptors, remote APIs, per-task memory, and actual concurrency. Never raise thread counts simply because the event loop looks slow.

### 5.2. CPU executors need separate budgets

CPU-bound pools are typically bounded near the cores allocated to the service, leaving headroom for GC, runtime threads, and system tasks. Too many workers increases context switching and worsens latency.

Container CPU quota matters more than host core count. Measure throttling and CPU saturation within the exact container limits.

## 6. Offloading work without waiting for results on the event loop

Basic pattern:
1. Event loop performs fast validation and extracts needed data.
2. Submits blocking/CPU work to an executor.
3. Worker executes the work.
4. Worker sends the result back to the event loop.
5. Event loop updates state and writes the response via non-blocking APIs.

Conceptual example:

    void onRequest(Request request) {
        try {
            blockingIoExecutor.execute(() -> {
                try {
                    Result result = repository.load(request.id());
                    eventLoop.execute(() -> sendResponse(result));
                } catch (Exception failure) {
                    eventLoop.execute(() -> sendFailure(failure));
                }
            });
        } catch (RejectedExecutionException rejected) {
            sendOverloadedResponse(); // Must use non-blocking write API and bounded outbound buffer.
        }
    }

`onRequest` never calls `get()` or `join()` to wait for the worker. Upon worker completion, results return to the event loop to interact with the channel on the right thread owner.

In production code, handle the case where the event loop has shut down before the worker posts the result back; clean up results/resources instead of leaking references or buffers.

### 6.1. Do not pass mutable state carelessly

When offloading, request objects may hold `ByteBuffer`s, pooled objects, channel state, or mutable collections. Define ownership:
- Copy small required data into immutable commands.
- Or transfer leases/resources to the worker and return only after completion.
- Never let the event loop and worker mutate the same `ByteBuffer`.
- Never close channels/resources from a worker if the framework requires event-loop thread execution.

Crossing threads transfers lifecycle management responsibility whenever resources are handed off.

## 7. Queues and rejections must be bounded

Offloading blocking work does not solve overload if the executor has an unbounded queue. The queue can accumulate millions of `Runnable`s, each retaining request contexts, payloads, and object graphs until GC can no longer recover.

Use:
- Bounded queues.
- Maximum worker concurrency.
- Admission control prior to submission.
- Queue wait deadlines.
- Clear rejection policies.
- Per-dependency semaphores or bulkheads.
- Payload/retained-byte limits.

Never use `CallerRunsPolicy` for tasks submitted from an event loop if tasks can block. That policy runs the task on the thread calling `execute()`, dragging the event loop into blocking work right when the executor is overloaded.

### 7.1. When the queue is full

When the executor rejects:
- Return 429/503 or an overload error per API contract.
- Pause further reads if the protocol/framework supports pause/resume.
- Lower producer rates or cap outstanding requests.
- Drop best-effort tasks if business rules permit.
- Persist durable work if zero loss is required.

Never block the event loop waiting for queue space. Rejections must be handled fast.

### 7.2. Queue capacity is a memory budget

Estimate:

    retained queue memory ≈ queued task count × average retained bytes per task

A task can hold request bodies, trace contexts, buffers, and session references. A 10,000-task queue is not small if each task holds 100 KiB.

Measure heap histograms/retained sizes, enforce byte budgets if task sizes vary, and avoid capturing entire request objects in lambdas.

## 8. Backpressure on event loops

Backpressure slows producers when downstream runs out of capacity. Common techniques:
- Pause socket reads or disable `autoRead` in the framework.
- Request more items from upstream only when consumers are ready.
- Use bounded queues and fast rejection.
- Cap outstanding requests per connection.
- Use high/low water marks on outbound buffers.
- Return `Retry-After` or overload responses.
- Enforce token buckets or per-tenant rate limits.

Never wait on semaphores with `acquire()` on an event loop. Check permits non-blockingly with `tryAcquire()`; if none are available, reject, pause, or reschedule per policy.

### 8.1. High/low water marks

When outbound buffers cross the high water mark, stop accepting new data or throttle producers. When buffers drop below the low water mark, resume reading. The hysteresis band avoids rapid toggling around a single threshold.

Water marks must align with memory budgets, connection counts, and message sizes. An unbounded outbound queue can cause heap/off-heap exhaustion even when the event loop never blocks.

### 8.2. Never push backpressure onto critical threads

When an event loop's queue fills, do not push the problem onto signal threads or shutdown threads by forcing them to wait. Control paths need reserved capacity to pause, cancel, or shut down while data paths are overloaded.

## 9. Timer callbacks must also be short

Timers typically run on scheduler threads or event loops. If a timer callback performs synchronous HTTP calls, database scans, or heavy CPU work, other timers fire late.

Timer callbacks should:
- Perform fast deadline/state checks.
- Enqueue work into a bounded executor.
- Update next due time.
- Return immediately.

Never schedule unbounded new timers per tick when previous ticks are still unfinished. Use periodic scheduling with clear semantics or coalesce missed ticks.

## 10. What are signal-handling threads?

Signal-handling threads can refer to any of these models:

1. **Asynchronous OS signal handlers:** OS-invoked functions when signals arrive, capable of interrupting running threads.
2. **Dedicated signal-wait threads:** threads waiting synchronously on signals, e.g., via `sigwait` or `signalfd`, then forwarding commands to the application.
3. **Framework lifecycle callbacks:** JVM or framework receiving shutdown signals and invoking shutdown hooks/listeners.
4. **Application control threads:** threads receiving pause, reload, drain, or terminate commands from a control plane.

These models carry distinct constraints. In particular, native asynchronous signal handlers obey strict async-signal-safety rules; they cannot be treated like ordinary Java callbacks.

## 11. Async signal handlers must do the absolute minimum

In POSIX, signal handlers can run asynchronously while the process is mid-operation elsewhere. Many library functions are not async-signal-safe because they acquire locks or touch internal state. Calling them inside handlers risks deadlocks or state corruption.

Never do inside native signal handlers:
- `printf`/`fprintf` or logging frameworks.
- `malloc`/`free` or object allocation.
- Mutex lock/unlock or condition waits.
- JDBC, HTTP, or complex file operations.
- Java APIs, framework callbacks, or `Future`s.
- Waiting on other threads, `join`, or `sleep`.
- Multi-resource cleanup or complex destructors.

Handlers should only record the signal via minimal platform-guaranteed safe operations, such as setting a `volatile sig_atomic_t` flag or writing a single byte into a self-pipe/`eventfd` using async-signal-safe `write`. Then return so normal threads handle the rest.

Illustrative C example:

    static volatile sig_atomic_t stop_requested = 0;
    static int wakeup_fd;

    void on_sigterm(int signo) {
        int saved_errno = errno;
        stop_requested = 1;
        (void) write(wakeup_fd, "S", 1);
        errno = saved_errno;
    }

This is a POSIX illustration, not Java code. File descriptors must be set up beforehand; the write end of the self-pipe should be configured non-blocking. If the pipe is full, `write` can return `EAGAIN`; the handler can drop the wakeup byte because the `stop_requested` flag still preserves the shutdown request for the control loop. Never use blocking pipes in handlers because the notification itself could hang the handler.

### 11.1. Why not call logging inside handlers?

Logging can acquire mutexes, allocate buffers, format strings, or write to files/network. If a signal interrupts a thread currently holding the logging lock, the handler calling logging will wait on that exact lock and deadlock.

Set a flag or write a wakeup byte; normal threads log the details.

## 12. Dedicated signal-wait threads

A common native pattern blocks target signals on regular threads and uses one dedicated thread calling `sigwait`. Signals are received synchronously within that thread's context instead of interrupting arbitrary critical sections.

Pattern:

    main thread:
        block SIGTERM and SIGINT
        create workers and signal thread

    signal thread:
        wait for signal with sigwait
        publish shutdown command
        return to wait or exit

Signals must be blocked on the spawning thread before creating workers so signal masks inherit properly. Details depend on POSIX platform and runtime.

A dedicated signal thread is meant to block waiting for signals when idle. Upon receiving a signal, it should not run long cleanup, call remote APIs, or wait on all workers itself. It should hand the command off to a shutdown coordinator and return to waiting/exiting per lifecycle.

### 12.1. Never use signal threads as general workers

If a signal thread receives a signal and proceeds to hit databases, send emails, drain queues, or close hundreds of sockets sequentially, subsequent signals and shutdown controls are delayed.

Keep this thread strictly for control handoff. Cleanup runs in dedicated coordinators/workers with deadlines and concurrency limits.

## 13. Java and JVM shutdown signals

In Java apps, the JVM handles several OS signals internally. `SIGTERM` typically initiates JVM shutdown and runs registered shutdown hooks. Shutdown hooks are Java threads executing during the shutdown phase; they are not native asynchronous signal handlers.

Registering a hook:

    Runtime.getRuntime().addShutdownHook(
        new Thread(() -> {
            shutdownCoordinator.requestStop();
            shutdownCoordinator.awaitTermination(shutdownDeadline);
        })
    );

In production apps, prefer your framework's lifecycle APIs to coordinate servers, executors, schedulers, and resource pools. Avoid relying on unsupported internal APIs like private JVM signal mechanisms. `awaitTermination` in the example is a deadlined wait on the shutdown hook thread, never on an event loop or native signal handler; it must complete before the termination grace period and include fallbacks when cleanup fails to finish.

`SIGKILL` cannot be caught or handled by shutdown hooks. Container orchestrators typically send `SIGTERM` first and force-kill after a termination grace period; applications must finish cleanup within the allotted window.

### 13.1. Shutdown hooks must not deadlock

Shutdown hooks run concurrently with no guaranteed execution order between hooks. If hook A holds a lock and waits for hook B while hook B needs A's lock, shutdown hangs.

Use a single idempotent coordinator to orchestrate lifecycle order. Avoid multiple independent hooks closing the same resource or waiting on the same executor with unclear ownership.

### 13.2. Hooks need deadlines

The JVM waits for hooks to finish during shutdown. A hook waiting indefinitely on a database, HTTP call, or deadlocked thread prevents the process from exiting within the grace period.

Enforce an overall deadline, per-step timeouts, and fallbacks when dependencies do not respond. Never assume shutdown hooks can protect processes from `SIGKILL` or host crashes.

## 14. Signal handoff without losing control commands

Control signals like shutdown, pause, or reload can arrive when data queues are already full. Enqueuing them into the same bounded queue holding millions of requests risks rejecting or indefinitely delaying critical commands.

Use a separate control path:
- Atomic state/flags for shutdown requests.
- Dedicated control queues with reserved capacity.
- `eventfd`/self-pipes for native loops.
- Framework lifecycle dispatchers.
- Coalescing equivalent signals into one state transition.

Shutdown is a state, not necessarily an item that must be queued per `SIGTERM`. Multiple `SIGTERM`s can coalesce into one stop request; a second signal can escalate urgency if explicitly defined by the application.

Never let a signal thread block indefinitely waiting for queue space to publish a control event. If a queue is full, the atomic shutdown flag must still be observed by the coordinator.

## 15. Graceful shutdown state machine

A lifecycle can consist of:

    RUNNING
       |
       | shutdown requested
       v
    QUIESCING
       |
       | stop new admission
       v
    DRAINING
       |
       | deadline reached or work complete
       v
    CLOSING_RESOURCES
       |
       v
    TERMINATED

Meanings:
- `RUNNING`: accepts requests and schedules tasks.
- `QUIESCING`: marks instance unready for new traffic, stops producers/schedulers.
- `DRAINING`: waits for running tasks to complete within bounds.
- `CLOSING_RESOURCES`: closes pools, sockets, files, and executors by ownership.
- `TERMINATED`: exits process.

Every transition must be idempotent. If two sources request shutdown simultaneously, only one coordinator owns the cleanup progression; other callers merely observe current state.

## 16. Graceful shutdown sequence

Reference sequence:

1. Receive shutdown signal and atomically transition state to `STOPPING`.
2. Mark readiness false so load balancers stop sending new requests.
3. Stop accepting new connections/requests or pause listeners.
4. Stop schedulers from spawning new tasks and cancel unnecessary delayed tasks.
5. Stop producers/consumers per policy; never ack incomplete work.
6. Drain in-flight requests/tasks within the deadline.
7. Send cancellation to remaining operations as the deadline nears.
8. Wait for operations to genuinely stop before returning buffers/sockets/leases.
9. Close HTTP/JDBC pools, files/channels, and executors in dependency order.
10. Flush telemetry/logs within bounds and exit.

Exact ordering depends on the framework. For instance, database pools must stay open while draining running requests; closing pools prematurely fails those requests. Map the dependency graph so resources close only after their consumers stop.

### 16.1. Partitioning the shutdown deadline

If the orchestrator grants 30 seconds, do not give 30 seconds sequentially to each step. Share one overall deadline, e.g.:
- 3 seconds to stop admission and update readiness.
- 20 seconds to drain.
- 5 seconds to close resources and flush telemetry.
- 2 seconds reserve.

Numbers are illustrative. Each step uses remaining time from the overall deadline; never start a new cleanup step if budget is exhausted.

## 17. Cancellation and resource cleanup

When a task is cancelled:
- Stop spawning further child tasks/attempts.
- Send cancellation tokens or interrupts if supported by APIs.
- Never assume `Future.cancel(true)` halts I/O immediately.
- Await completion/termination acknowledgments within deadlines.
- Return connections, buffer leases, file descriptors, and semaphore permits once operations stop using them.
- Close or invalidate resources if state is no longer safe.

An event loop must never wait for cancellation completion using `join`/`get`. The coordinator can track completion asynchronously and proceed when workers report stopped.

### 17.1. Never clean up resources from signal handlers

Signal handlers cannot know which resources other threads are currently using and lack context to close safely. Hand off shutdown requests to resource owners or the lifecycle coordinator. Ownership rules still apply during cleanup.

## 18. Avoiding blocking on signal-handling and control-plane threads

Signal threads should never:
- Wait on database or HTTP responses.
- Perform DNS lookups or TLS handshakes.
- Run migrations or flush millions of records.
- Wait on an executor that may depend on the signal thread itself.
- Wait on locks held by stopping workers.
- Call `System.exit` nested inside a shutdown hook.
- Wait indefinitely for queue space to deliver control commands.

They should record the signal, emit a control event, and let the coordinator execute the lifecycle. With a `sigwait` thread, blocking while idle waiting for a signal is normal; what must be avoided is turning post-signal handling into lengthy blocking work.

## 19. Observing event loops and signal paths

Recommended metrics:
- Event-loop lag p50/p95/p99.
- Callback execution duration and callbacks exceeding budget.
- Pending callback count.
- Blocking detector/warning counts if framework supports them.
- Worker executor active threads, queue depth, and rejections.
- Offloaded task wait time and processing time.
- Event loops hitting CPU saturation.
- Control/signal events received and handoff latency.
- Duration of each shutdown phase.
- Remaining in-flight tasks as shutdown deadline nears.
- Resource close timeouts and cleanup failures.
- Thread counts, CPU throttling, heap/RSS, and direct memory.

Do not log every callback or signal at `INFO` level under high load; synchronous logging can itself become a blocking source. Use histograms/counters and sampled traces.

### 19.1. Thread dumps and profiling

When event-loop lag spikes:
- Capture thread dumps to see which method loop threads sit in.
- Check whether threads are `BLOCKED`, `WAITING`, or stuck `RUNNABLE`.
- Profile CPU to find compute-heavy callbacks.
- Inspect lock owners and dependency waits.
- Correlate with executor queues, DB pool pending counts, and outbound buffers.

When shutdown hangs, record the coordinator's current state, unfinished hooks/threads, and unclosed resources. Never merely extend termination grace periods without finding root causes.

## 20. Testing non-blocking behavior and shutdown

Tests should verify:
- Invoking callbacks with a fake blocking repository confirms the event loop continues serving other events.
- Running long CPU tasks confirms execution happens on the CPU executor.
- Filling executor queues confirms the event loop rejects/pauses fast without `CallerRuns`.
- Holding locks in workers confirms callbacks do not wait on those locks.
- Pushing outbound buffers past high water marks verifies pause/resume.
- Sending multiple shutdown signals confirms the coordinator executes one lifecycle.
- Sending signals while control/data queues are full still registers shutdown.
- Cancelling before start and mid-execution cleans up resources only after workers stop.
- Shutting down with slow DB/HTTP dependencies obeys deadlines at every step.
- Running tasks drain while future tasks cancel per policy.
- Process restarts/`SIGTERM` in containers measure time to `TERMINATED`.
- Stress tests validate event-loop lag, memory, and rejections under overload.

Use latches, fake clocks, and controllable executors to reproduce races deterministically. Never use long sleeps to guess thread ordering.

## 21. Common pitfalls

1. Running synchronous JDBC/HTTP/file I/O on event loops.
2. Calling `Future.get()`, `join()`, `sleep`, or blocking queues inside callbacks.
3. Running compression/crypto/large payload parsing on loops.
4. Waiting on locks held by workers during dependency calls.
5. Offloading to unbounded executor queues.
6. Using `CallerRunsPolicy` from event loops.
7. Passing pooled buffers across threads without transferring ownership.
8. Letting workers mutate channel state off the owning event loop.
9. Running blocking work inside timer callbacks.
10. Calling logging, allocation, or mutexes inside native async signal handlers.
11. Using signal threads as general cleanup workers.
12. Having signal threads join themselves or wait on dependent executors.
13. Sharing full data queues for shutdown control events.
14. Treating `SIGTERM` and `SIGKILL` as equally catchable.
15. Closing connection pools before draining requests using them.
16. Letting shutdown hooks wait indefinitely on dependencies.
17. Running concurrent cleanups without an owner/state machine.
18. Returning buffers/sockets before operations truly stop.

## 22. Design and operations checklist

Before deploying event loops and signal paths to production, confirm:

- Event-loop callbacks do short work within execution budgets.
- Blocking I/O is offloaded to appropriate executors.
- CPU-intensive work has dedicated pools and concurrency budgets.
- Executor queues are bounded with rejection policies that never run blocking work on event loops.
- Backpressure enforces pause/resume, admission limits, or overload responses.
- No lock waits, `Future` waits, semaphores, or blocking queues run on event loops.
- Timer callbacks only dispatch, never run long work.
- Mutable buffers/resources have explicit ownership across thread handoffs.
- Native async signal handlers use only minimal async-signal-safe operations.
- Dedicated signal-wait threads only hand off control commands.
- JVM shutdown uses supported lifecycle APIs/hooks.
- Shutdown control paths stay functional even when data queues are full.
- Graceful shutdown has a state machine and overall deadline.
- Cancellation cleans up only after operations genuinely stop.
- Resources close in dependency order by their rightful owners.
- Metrics cover event-loop lag, callback durations, executor queues/rejections, and shutdown phases.
- Tests cover blocking injection, queue saturation, signal storms, cancellation races, and shutdown deadlines.

Event loops and signal-handling threads are low-capacity control paths with system-wide impact. Keep callbacks short, offload I/O and CPU work to bounded executors, handle overload with backpressure/rejection, and keep signal handlers free of complex cleanup. On shutdown, acknowledge fast and let the coordinator stop admission, drain tasks, and close resources under an overall deadline. This protects latency, threads, heap, sockets, connection pools, and orderly process termination.
