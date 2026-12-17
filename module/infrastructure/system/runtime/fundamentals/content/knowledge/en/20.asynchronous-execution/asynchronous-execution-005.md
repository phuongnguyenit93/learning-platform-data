# Event Loops, Queues, and Work Processing Order

A program can monitor many network connections, timers, background tasks, and messages simultaneously. Instead of dedicating a separate OS thread to wait on each event, a runtime can use an **event loop** to detect which events are ready, place corresponding work into queues, and dispatch them sequentially. This organization enables managing many asynchronous activities, while also raising key questions: which work runs first, what ordering is guaranteed, and what happens when queues grow faster than processing capacity?

This lesson belongs to the **Asynchronous Execution** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtimes Independent of Programming Language** module. In this module, "runtime" refers to the mechanisms supporting programs and software in general during execution, not belonging to any single programming language. Accordingly, this lesson covers general principles of event loops, event sources, queues, callbacks, continuations, and schedulers; specific phase names, queue types, and priority rules depend on the runtime, I/O library, and operating system.

After this lesson, you will be able to:

- Explain how an event loop receives events, enqueues work, and dispatches execution.
- Distinguish event sources, event notifications, task queues, callback queues, and worker queues.
- Understand FIFO, priority, per-source ordering, and the limits of ordering guarantees.
- Distinguish readiness-based I/O from completion-based I/O.
- Explain run-to-completion, yielding, and why long callbacks make loops sluggish.
- Identify starvation, queue overload, timer drift, and blocking in event loops.
- Design backpressure, queue limits, fairness, and shutdown policies.
- Measure queue delay, event-loop lag, callback duration, and throughput for diagnostics.

## 1. What Is an Event Loop?

An **event loop** is a repeating dispatch mechanism: wait for or receive events, determine the work to be performed, place the work into appropriate queues, and execute work when its turn arrives.

A conceptual loop:

~~~text
while runtime_is_active:
    collect_ready_events()
    enqueue_corresponding_work()
    run_next_available_work()
    process_runtime_maintenance()
~~~

This is an explanatory model, not a mandatory API or algorithm. A runtime may have more phases, multiple queues, multiple event loops, or combine event loops with worker pools.

### 1.1. What Does an Event Loop Do?

An event loop typically handles tasks such as:

- Receiving notifications from the OS or I/O components.
- Receiving expired timers.
- Receiving internal messages, signals, or completion notifications.
- Enqueueing callbacks, tasks, or continuations into queues.
- Selecting the next unit of work according to policy.
- Invoking the work and recording results/errors.
- Waiting for new events when no runnable work remains.

The event loop is a dispatch mechanism. It does not necessarily perform physical I/O itself or contain all CPU logic; those operations may be handled by the kernel, devices, worker threads, or external services.

### 1.2. Event Loop Does Not Mean One Thread

Many event loops run on a single OS thread, but not every architecture works that way. A system can have:

- One single-threaded loop for an event domain.
- Multiple loops, each bound to a worker.
- A loop dispatching tasks onto a thread pool.
- Multiple loops coordinating via message queues.

Therefore, identify where a specific event loop runs and which queues belong to that loop.

## 2. Event Sources and Event Notifications

An **event source** is where events or state transitions requiring handling originate. An **event notification** is the information indicating an event occurred or an operation reached a state of interest.

Common event sources:

- Sockets having data to read or capacity to write.
- Asynchronous read/write operations completing.
- Timers reaching expiration.
- Messages arriving from queues or other processes.
- Background tasks completing.
- System signals or device state changes.
- Cancellation or shutdown requests.

An event notification does not necessarily carry full data. In some cases it merely indicates the application should try reading a socket; in others it carries completed I/O results.

### 2.1. Events and Processing Work Are Different Things

A socket receiving data may generate a notification. The runtime then creates or wakes a task to handle that data. That task is the actual unit of work executed.

~~~mermaid
flowchart LR
    A["Event source: socket"] --> B["Event notification"]
    B --> C["Event loop / dispatcher"]
    C --> D["Callback or task queue"]
    D --> E["Worker executes work"]
~~~

One notification can lead to multiple processing steps; multiple notifications may also be coalesced or wake the same task. Details depend on the API and how the runtime manages state.

### 2.2. Notifications Can Be Coalesced or Repeated

Not every event API delivers a separate notification for each small change. Some APIs report current state, potentially merging multiple state changes into one notification. Completion APIs typically provide one outcome per submitted operation.

Applications must adhere to the event source contract:

- Must all available data be drained before waiting again?
- Can one notification represent multiple events?
- Can duplicate notifications arrive?
- Is acknowledgement required after processing?

Do not assume notification count always equals operation count or data unit count.

## 3. Queues in an Event Loop

**Queues** store work units waiting to be processed. A runtime may use a single shared queue or separate queues by work type.

Common queue types:

- **I/O event queue:** notifications regarding I/O state or results.
- **Task/callback queue:** work already ready to run.
- **Timer queue:** timers waiting to expire.
- **Completion queue:** results from completed asynchronous operations.
- **Microtask/deferred queue:** short work processed at a prioritized point or specific phase in some runtimes.
- **Worker queue:** tasks waiting for a thread pool or executor.

These are conceptual roles; a runtime may use different data structures or merge multiple categories into one queue.

### 3.1. Queues and Schedulers

Queues hold waiting work; the scheduler/dispatcher decides which work to dequeue and run next. A FIFO queue can still be subject to priority policies at another layer. Conversely, a scheduler can select from multiple queues by weights or priority levels.

### 3.2. One Queue or Multiple Queues?

A single shared queue is easy to understand and can maintain global FIFO order, but multiple producers may contend when inserting/removing items. Multiple queues by event type or by worker can reduce contention and support priorities, though global ordering becomes harder to reason about.

| Organization | Benefits | Trade-offs |
|---|---|---|
| Single shared queue | Simple dequeue rule; can preserve overall FIFO | Can become a contention point; hard to differentiate work types |
| Multiple queues by type | Can prioritize I/O, timers, or specific tasks | Requires policy to choose between queues |
| Per-worker local queues | Reduces contention and improves locality | Global ordering is no longer straightforward |
| Priority queue | Processes important work early | Risk of starvation for lower priorities |

## 4. One Cycle of an Event Loop

An event loop can be described using conceptual phases:

1. **Collect:** gather ready notifications or arrived completions.
2. **Enqueue:** turn notifications into tasks/callbacks or wake continuations.
3. **Dispatch:** pick work per queue and scheduler policy.
4. **Execute:** run callbacks/tasks within permitted limits.
5. **Maintenance:** update timers, timeouts, state, and internal housekeeping.
6. **Wait:** if no runnable work remains, wait for the next event.

~~~mermaid
flowchart TD
    A["Start loop iteration"] --> B["Collect events"]
    B --> C["Enqueue work into queues"]
    C --> D{"Runnable work available?"}
    D -- "Yes" --> E["Select per scheduler policy"]
    E --> F["Run callback / task"]
    F --> G["Update state and results"]
    G --> B
    D -- "No" --> H["Wait for I/O, timer, or notification"]
    H --> B
~~~

There is no single universal phase order across all runtimes. For instance, some runtimes process timers before I/O, some have a dedicated phase for deferred callbacks, and some use multiple priority queues. When ordering guarantees matter, consult the contract of the specific runtime.

### 4.1. Not Every Event Runs Immediately Upon Arrival

A notification may already be ready while the event loop is executing another callback. The new work must wait until the current callback finishes or reaches a yield point. Therefore, "event occurred" does not mean "callback has started running."

## 5. FIFO and Ordering Rules

**FIFO (First In, First Out)** means items inserted earlier are removed earlier within that same FIFO queue, according to how the queue defines enqueue order.

However, FIFO only guarantees ordering within the scope of that queue and according to enqueue order. It does not automatically create a global order across multiple event sources.

### 5.1. FIFO Within One Queue

~~~text
Enqueue: A → B → C
Dequeue: A → B → C
~~~

With a single producer and a single consumer, order is straightforward to observe. With multiple concurrent producers, enqueue order is determined at the queue's synchronization point; it does not necessarily match the moment each producer started sending.

### 5.2. Multiple Queues Have No Default Global Order

Suppose there is a timer queue, an I/O queue, and a callback queue. A timer and an I/O notification may become ready at the same time. Which one the runtime picks first depends on loop policy; separate FIFO ordering in each queue does not define ordering between them.

### 5.3. Send Order vs Completion Order

If two I/O operations are sent in order A then B, that does not mean B always finishes after A. Processing time depends on network, device, server, and scheduler. If the application needs ordered results, it must synchronize or assign version/sequence numbers itself.

### 5.4. Ordering Guarantees Must Be Stated Precisely

A system may guarantee:

- FIFO order within the same queue.
- Processing order per producer or per partition.
- Message delivery order on a single connection.
- Completion order according to application-controlled sequence numbers.
- A happens-before relationship between two synchronized operations.

Do not infer that:

- All callbacks run in chronological order of event generation.
- Events from multiple sources share a global total order.
- Earlier-submitted tasks complete first.
- Two callbacks on two workers cannot execute in parallel.

## 6. Happens-Before and Observable Order

In concurrent systems, **happens-before** describes a guaranteed ordering relationship between operations. If operation B depends on result A, the application needs a mechanism establishing synchronization or message passing so B observes the published result.

Example:

~~~text
Producer:
    write data
    send message M

Consumer:
    receive message M
    read published data
~~~

If the queue and messaging API have appropriate synchronization contracts, send/receive operations establish data publication ordering. However, if two tasks simply access a shared variable without synchronization, callback order alone does not guarantee consistent visibility.

### 6.1. Event Ordering Does Not Replace Data Synchronization

A single-threaded event loop runs callbacks sequentially, yet data may still be modified by worker threads or other processes. When multiple threads access shared data, locks, atomics, message passing, or appropriate synchronization primitives are required.

### 6.2. Sequence Numbers and Reorder Buffers

If results must be emitted in original request order while processing can finish out of order, the application can:

1. Assign a sequence number upon receiving work.
2. Allow concurrent processing.
3. Buffer results by sequence number upon completion.
4. Emit only the next contiguous ready results.

This preserves output order, though later results may wait behind a slow earlier task. This is a trade-off between ordering and latency.

## 7. Run-to-Completion and Short Callbacks

In many event loops, a callback runs until it finishes or explicitly yields. The loop does not interleave another callback into the middle of an ordinary synchronous callback segment.

This property is commonly called **run-to-completion**.

### 7.1. Benefits

- A callback can execute a contiguous logic block without interference from other callbacks on the same loop.
- Reduces certain kinds of races on state accessed exclusively by that loop.
- Makes state machines and sequential message handling easier to organize.

### 7.2. Limitations

Run-to-completion does not mean a callback cannot be OS-preempted at the thread level. It only describes the event loop's dispatch rule: the loop does not switch to another callback until the current one yields or finishes.

If a callback runs too long:

- Other events are not dispatched.
- Timers can be delayed.
- I/O notifications wait in queues.
- Latency rises for all work sharing the loop.

### 7.3. Chunking Long Work

A long CPU calculation can be split into small units, re-enqueueing the continuation after each unit. Alternatively, offload computation to a worker pool and send the result back to the loop.

~~~text
process_large_input(input):
    while has_more_chunks(input):
        process_one_chunk(input)
        if should_yield():
            enqueue_continuation()
            return
    publish_result()
~~~

Chunking improves responsiveness at the cost of scheduling overhead and more complex continuation state. Chunk sizes should be measured against the workload.

## 8. Microtasks, Deferred Work, and Priority Queues

Some runtimes distinguish ordinary task queues from queues meant for short work processed at a specific point right after the current callback. These may be called microtasks, deferred callbacks, or similar names.

What matters is not the name, but **the rule governing when that queue is processed relative to other queues**.

### 8.1. Why Have Priority Queues?

A runtime may need to run certain work before taking the next general callback, such as:

- Advancing a promise/future chain.
- Finalizing internal state updates.
- Running a continuation after an async operation completes.
- Handling callbacks tightly coupled to the just-finished work.

### 8.2. High Priority Can Cause Starvation

If the runtime always drains a high-priority queue completely before touching normal queues, a workload that continually generates high-priority work can delay normal callbacks indefinitely.

A runtime may cap the number of priority items per turn, interleave queues, or enforce a time budget. However, there is no universal policy across all systems.

### 8.3. Do Not Assume Semantics Match Across Runtimes

Terms like microtask, deferred task, or immediate callback can carry different semantics across platforms. Check:

- At which phase is the queue processed?
- Is the entire queue drained before returning to I/O?
- Are newly added tasks run within the same turn?
- Are there count or time limits?
- Can that queue starve timers or I/O?

## 9. Readiness-Based and Completion-Based I/O

Event loops typically coordinate I/O using two common models. They differ in what notifications convey.

### 9.1. Readiness-Based

Notifications signal that an I/O resource is currently in a state where an operation can proceed without waiting under current conditions—for example, a socket has readable data or capacity to accept writes.

The application must still perform the read/write call and inspect the outcome. A single read may retrieve only partial data; the socket may immediately return to a would-wait state.

### 9.2. Completion-Based

Notifications signal that an I/O operation has finished and provide the result or completion status. The application handles that result directly rather than receiving a "you can try now" signal.

### 9.3. Comparison

| Aspect | Readiness-Based | Completion-Based |
|---|---|---|
| Notification meaning | I/O can be performed | I/O has finished |
| Next step | Application calls read/write | Application handles completion result |
| Data state | May only be partially ready | Contains outcome of the submitted operation |
| Things to watch | Partial read/write, retries, edge/level semantics | Buffer ownership, request lifetime, exactly-once completion |

Do not apply the same handling logic to both models. The runtime and OS APIs determine whether notifications indicate readiness or completion.

## 10. Timers and Timing Accuracy

Event loops usually manage timers using deadline-ordered structures such as heaps, timing wheels, or queues. When a deadline arrives, the timer callback is placed onto a runnable queue.

**A timer reaching its deadline does not mean the callback starts running at that exact instant.** If the loop is running a long callback or queues are backed up, timers can be delayed.

### 10.1. Timer Delay vs Timer Deadline

- **Delay:** request to run after at least a minimum duration from registration.
- **Deadline:** absolute point in time by which work should be handled or expires.

If a callback is delayed, the runtime may run it as soon as possible or apply skip/coalesce policies depending on timer type.

### 10.2. Repeating Timers

Repeating timers can be scheduled relative to:

- When the previous callback started.
- When the previous callback finished.
- Fixed grid ticks independent of processing duration.

These three approaches produce different behaviors. If a callback takes longer than the timer period, drift, skipped ticks, or bursts of catch-up callbacks can happen depending on policy.

### 10.3. Monotonic Clocks

Measuring elapsed intervals and deadlines generally requires a monotonic clock, which does not jump backward or forward due to system clock synchronization. Wall-clock time suits calendar timestamps but can shift with clock adjustments.

The specific runtime/API determines which clock is used. When computing timeouts, stay within the time domain defined by the platform contract.

## 11. Fairness, Starvation, and Event-Loop Lag

An event loop can have multiple queues and multiple work sources. If one queue or callback continually claims turns, other work can wait a long time.

### 11.1. Fairness

**Fairness** is the degree to which tasks get opportunities to execute according to policy. Fairness does not necessarily mean equal turns for every queue; systems may prioritize critical I/O or tight deadlines.

### 11.2. Starvation

**Starvation** occurs when work repeatedly fails to get selected or make progress because other queues, long callbacks, or higher priorities monopolize resources.

Examples:

- High-priority queue always has new items, starving normal queues.
- A long synchronous callback holds the loop for seconds.
- A worker pool shared by the loop is saturated by blocking tasks.
- A producer continuously enqueues work faster than consumers can drain it.

### 11.3. Event-Loop Lag

Event-loop lag is the delay between when the loop could have handled work and when it actually gets handled, as measured by instrumentation. It can be measured via periodic timers or timestamps at enqueue/dispatch points.

Rising lag can stem from:

- Long CPU callbacks.
- Blocking I/O on the loop.
- Queue backlogs.
- Garbage collection or runtime pauses.
- CPU quotas/throttling or host contention.
- Unbalanced queue priorities.

Do not blame every event-loop lag spike on GC or CPU; correlate traces and worker states.

## 12. Blocking Inside an Event Loop

A blocking operation holds the loop's OS thread until the operation completes. During that period, the loop cannot dispatch other callbacks on the same thread.

Operations likely to cause issues:

- Synchronous file reads or blocking network queries.
- Waiting on locks or semaphores.
- Running long CPU computations.
- Waiting on another task with synchronous join.
- Calling native libraries with unbounded waits.

### 12.1. Offloading Blocking Work to a Worker Pool

A common pattern:

~~~mermaid
flowchart TD
    A["Event loop receives request"] --> B["Send blocking work to worker pool"]
    B --> C["Worker performs operation"]
    C --> D["Worker publishes completion"]
    D --> E["Event loop receives result"]
    E --> F["Resume callback/task"]
~~~

This keeps the loop more responsive, though the worker pool is finite. If every worker blocks, new tasks still wait long. Concurrency limits and worker queue monitoring are necessary.

### 12.2. Async Does Not Always Mean Threadless

Asynchronous APIs may be implemented via kernel notifications, completion ports, thread pools, or a hybrid. Applications must care about the contract: does the operation block the caller, how does cancellation work, where are results published, and how long are buffers retained?

## 13. Backpressure and Bounded Queues

If producers generate work faster than consumers process it, queues grow. An unbounded queue turns temporary overload into memory pressure and prolonged latency.

### 13.1. Bounded Queues

A bounded queue sets a cap on item count or total capacity. When full, the system needs a policy:

- Producer waits until space frees up.
- Reject new work.
- Drop oldest or newest work per defined policy.
- Coalesce multiple jobs into one.
- Spill to durable storage if the workload requires it.

### 13.2. Backpressure

Backpressure propagates a signal from consumer back to producer to slow down or pause sending more work. It aligns intake rate with processing capacity.

### 13.3. Load Shedding

When overloaded, load shedding rejects low-priority or already-expired work to protect work that can still finish on time.

Do not drop messages arbitrarily if they represent committed transactions. Acknowledgements, retries, dead-letter queues, or recovery mechanisms suited to data semantics are required.

### 13.4. Queue Depth and Queue Age

Queue depth shows how many items are waiting; queue age shows how long items have waited. The two complement each other: a queue might be shallow yet contain a task stuck for a long time, or deep while consumers drain it very rapidly.

## 14. Ordering Under Concurrent Processing

A single-threaded event loop runs callbacks sequentially, but multiple event loops or worker pools can execute tasks concurrently. In that case, start and completion orders can diverge.

### 14.1. Arrival, Start, and Completion Order

Distinguish three milestones:

1. **Arrival/enqueue order:** order in which work enters the queue.
2. **Start order:** order in which workers begin processing.
3. **Completion order:** order in which work finishes.

With one FIFO queue and one sequential consumer, all three orders may coincide within that queue. With multiple consumers, completion order commonly differs from start order.

### 14.2. Preserving Order by Key or Partition

A system can route tasks sharing the same key to the same partition/consumer to preserve relative order within a group while processing different groups in parallel.

For example, updates for the same account execute sequentially, while different accounts run in parallel. This requires ensuring all work for the same key truly passes through the same sequential domain.

### 14.3. Ordered Output Has Costs

If results must be emitted in input order, the system can buffer early completions until earlier results are ready. One slow task can stall subsequent results, creating head-of-line blocking and raising memory usage.

Enforce global ordering only when business logic requires it. If results are independent, allowing out-of-order completion improves latency and throughput.

## 15. Cancellation, Errors, and Event Loop Shutdown

An event loop must also manage queued tasks, running tasks, and registered event sources when the application stops.

### 15.1. Cancelling Queued Tasks

Tasks not yet started can be marked cancelled or removed from the queue if the structure allows. If direct removal is not possible, the dispatcher can check task state when dequeuing and skip cancelled work.

### 15.2. Errors in Callbacks

The runtime must define how callback errors are handled:

- Routed to the loop's error handler.
- Attached to the task/future for callers to observe on await/join.
- Logged and the loop continues.
- Transitions the scope or process to an error state.

An error in one callback should not silently crash the loop unless that is the intentional policy.

### 15.3. Orderly Shutdown

A conceptual shutdown sequence:

1. Stop accepting new work.
2. Deregister or close appropriate event sources.
3. Decide whether to drain queues or cancel pending work.
4. Send cancel signals to running tasks if needed.
5. Wait for workers and cleanup callbacks within a grace period.
6. Collect remaining errors/results.
7. Close runtime resources and terminate the loop.

If the loop stops before handling needed completions, tasks may be left unfinished or resources leaked. Shutdown must coordinate with task ownership and cancellation.

## 16. Comprehensive Example: Connection-Handling Server

A server accepts connections from many clients. The event loop monitors sockets; when data arrives, it creates a task to handle the request. Some steps require reading files or calling external services.

~~~mermaid
flowchart TD
    A["Socket has data / completion"] --> B["Event loop receives notification"]
    B --> C["Enqueue request task"]
    C --> D["Dispatcher picks task"]
    D --> E["Parse and validate"]
    E --> F{"Blocking work?"}
    F -- "Yes" --> G["Submit to worker pool"]
    G --> H["Worker runs I/O or CPU work"]
    H --> I["Completion returned to loop"]
    F -- "No" --> I
    I --> J["Build response"]
    J --> K["Queue write / send data"]
~~~

### 16.1. Under Rising Load

If requests arrive faster than processing capacity:

- Request queues grow.
- The worker pool may fill up.
- The event loop may spend long intervals dispatching callbacks.
- Socket buffers and application buffers may grow.
- Clients time out and retry, pushing load higher.

### 16.2. Control Measures

- Limit concurrent in-flight requests.
- Enforce queue limits and backpressure.
- Offload CPU-bound and blocking I/O to appropriate executors.
- Carry deadlines end-to-end across requests.
- Keep callbacks short on the event loop.
- Monitor queue age, loop lag, worker saturation, and dependency latency.
- Reject requests early if deadlines have already passed or completion is impossible.

### 16.3. Per-Connection Ordering

If the protocol requires ordered message handling within a connection, the server can use a per-connection queue or a sequential state machine per connection. Different connections can still proceed concurrently.

Do not assume a global FIFO queue suffices if multiple workers handle messages from the same connection.

## 17. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "An event loop is a thread." | Many loops run on one thread, though architectures may also use multiple loops/workers. |
| "When an event occurs, its callback runs immediately." | The callback may have to wait for the loop to finish current work and dispatch the queue. |
| "FIFO guarantees global ordering." | FIFO generally applies only within the same queue and according to its enqueue order. |
| "Sending I/O first means completing first." | Completion timing depends on resources and external systems. |
| "Timer expiration means the callback runs right on time." | The timer only becomes eligible; queues and other callbacks can delay it. |
| "Run-to-completion means the thread cannot be preempted." | That is a loop dispatch rule; the kernel can still preempt OS threads. |
| "One event notification equals exactly one message." | Notifications can coalesce, repeat, or only signal readiness. |
| "Async never uses threads." | Runtimes may use worker threads to implement some async operations. |
| "Larger queues handle load better." | Large queues may simply defer overload while raising latency and memory usage. |
| "Low CPU means the event loop is healthy." | The loop or workers could be blocked waiting on locks or external dependencies. |
| "Multiple workers preserve callback order." | Concurrent execution can alter start/completion order. |
| "Stopping the event loop automatically finishes all tasks." | Tasks and event sources must be cancelled, drained, or cleaned up per policy. |

## 18. Key Takeaways and Application

When analyzing an asynchronous system, ask six questions:

1. **Where do events come from?** Sockets, timers, completions, messages, signals, or other tasks?
2. **How do notifications turn into work?** Which queue receives callbacks/tasks and who dispatches them?
3. **Within what scope is ordering guaranteed?** Single-queue FIFO, per-key ordering, happens-before, or no global order?
4. **Do callbacks yield on time?** Are there blocking calls, long CPU work, or priority queues causing starvation?
5. **Are queues bounded?** Are backpressure, admission control, timeouts, and load shedding in place?
6. **During shutdown, who handles remaining work?** In what order do drain, cancel, completion collection, and cleanup occur?

An **event loop** receives and dispatches events; **queues** hold waiting work; the **scheduler** selects what runs next. FIFO guarantees order only within its respective queue, while multiple event sources and multiple workers can produce differing start/completion orders. Run-to-completion gives callbacks on the same loop sequential execution segments, yet long or blocking callbacks still stall all other work.

In **RUNTIME_FUNDAMENTALS**, understanding event loops and queues explains how runtimes serve many asynchronous activities without dedicating a thread per event. Keeping systems responsive requires controlling callback duration, processing order, fairness, queue growth, backpressure, and shutdown. These principles apply to programs and software in general, independent of programming language.
