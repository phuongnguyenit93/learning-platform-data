# Coordinating Event Loops, Pollers, and Thread Pools

## 1. Why Coordinate Multiple Execution Mechanisms?

An asynchronous program often monitors many connections, timers, background tasks, and pending requests. If each request occupied its own dedicated thread for the entire wait period, thread counts could grow rapidly, consuming stack memory and forcing the scheduler to switch among too many execution contexts.

A common architecture combines three components:

- **Event loop:** receives and dispatches events, runs callbacks, or resumes ready tasks.
- **Poller (event poller):** waits for or receives notifications about I/O state, timers, or system events.
- **Thread pool:** performs work that must run on separate threads, especially blocking operations or computations that would monopolize the event loop for too long.

These three components have distinct responsibilities yet must coordinate under an explicit protocol. The poller detects or receives event results; the event loop coordinates state and callbacks; the thread pool executes assigned work and sends results back to whoever manages the tasks.

Within the **RUNTIME_FUNDAMENTALS** module, "runtime" refers to the mechanisms and services supporting the execution of **programs and software in general**, not belonging to any single programming language. This lesson describes coordination architecture at a conceptual level, applicable to servers, desktop applications, background tools, embedded systems supporting asynchrony, and software handling multiple I/O sources.

### Learning Objectives

After this lesson, learners can:

1. Explain the roles and responsibility boundaries of the event loop, poller, and thread pool.
2. Distinguish the readiness (reactor) model from the completion (proactor) model.
3. Describe the workflow from I/O registration until the result is processed.
4. Explain how a thread pool prevents blocking the event loop and how results are sent back.
5. Recognize issues regarding ownership, synchronization, cancellation, timeouts, and late events.
6. Design bounded queues, backpressure, fairness, and safe shutdown.
7. Choose between organizing one or multiple event loops based on workload and resources.

## 2. Three Components and Primary Responsibilities

### 2.1. Event Loop

The event loop is the central coordinator of an asynchronous execution cycle. It typically iterates through these steps:

1. Process work already sitting in internal queues.
2. Wait for new events from the poller or receive wakeup signals.
3. Turn events into callbacks, continuations, or runnable tasks.
4. Run a bounded amount of work.
5. Update timers, state, and queues, then proceed to the next iteration.

An event loop may run on a dedicated thread. While a callback is executing, that event loop generally cannot process other callbacks until the current callback returns control. Therefore, callbacks should be short and avoid prolonged blocking operations.

### 2.2. Poller

The poller is the component waiting for or receiving notifications about events from one or more sources. Event sources may include:

- Sockets or network connections.
- Files or devices supporting asynchronous mechanisms.
- Timers and deadlines.
- Event-loop wakeup signals.
- Completion queues from previously submitted operations.

The poller may rely on OS mechanisms, drivers, hardware, or a runtime abstraction layer. Depending on the platform, it may report that an I/O operation is ready to be performed, or report that the operation has finished along with its result.

### 2.3. Thread Pool

A thread pool is a set of threads created and reused to process work outside the event loop. Work items are typically placed into a queue, from which workers take tasks when available.

A thread pool is commonly used for:

- Library APIs that only provide blocking versions.
- Reading or writing files when the platform lacks a suitable async I/O path.
- CPU-bound computation large enough that it should not run on the event loop.
- Native code or operations that may block for long durations.
- Compatibility work requiring execution on a separate thread.

A thread pool carries costs: each worker consumes resources, tasks may wait in queues, and sharing data between workers and the event loop requires synchronization.

## 3. Overall Coordination Diagram

A typical processing flow:

~~~text
                  New request
                      |
                      v
                 Event loop
                manages state
                      |
            +---------+----------+
            |                    |
            v                    v
       Register I/O          Submit work
            |                (blocking/CPU)
            v                    |
          Poller                 v
      waits for events      Thread pool
            |                    |
            v                    v
      Readiness or          Worker executes
      completion event           work
            |                    |
            v                    v
       Event loop <-------- Completion queue
            |
            v
       Resume task,
       update state,
       send response
~~~

This is a conceptual diagram. Some runtimes integrate the poller into the event loop; some have dedicated completion queues; some use multiple loops or multiple pools. The key point is that results from different sources must return to a place capable of updating state under consistent rules.

## 4. Why Not Run Everything on the Event Loop?

An event loop can serve very many connections using just a few dispatch threads, provided work on the loop does not take too long. If a callback calls a blocking operation, the loop can stall:

~~~text
Event loop:
    handle request A
    call blockingRead()   # waits a long time
    handle request B      # must wait for A to return
    handle request C
~~~

While waiting, the event loop cannot process other events belonging to the same loop. Consequences can include:

- Many connections suffer higher latency together.
- Timers and timeouts are processed late.
- Callback queues grow.
- One slow request impacts unrelated requests.
- Throughput drops even when resources remain available elsewhere in the system.

### 4.1. Offloading Blocking Operations to a Thread Pool

One coordination pattern submits blocking operations to a worker:

~~~text
Event loop:
    submit blockingRead to thread pool
    continue handling other events

Thread pool:
    worker performs blockingRead
    publish completion

Event loop:
    receive completion
    continue request
~~~

The event loop only submits the work and registers how to receive the result. The worker waits or computes on a separate thread. Once complete, the worker publishes the result so the event loop resumes the task.

### 4.2. Not All Work Needs a Thread Pool

I/O operations with suitable async APIs can generally be coordinated directly via the poller without occupying a worker throughout the wait. Pushing every socket operation into a thread pool can add unnecessary threads, queues, and context switches.

A thread pool suits isolating blocking or computational work; a poller suits waiting for I/O events via platform mechanisms. Both approaches can coexist within a single request.

## 5. Poller Reporting Readiness vs Completion

Not every poller carries the same semantics. Two model families are commonly used to explain how runtimes receive I/O events: readiness and completion.

### 5.1. Readiness: The Reactor Model

In the readiness model, the poller reports that a resource can perform an operation without waiting under current conditions—for example, a socket has readable data or capacity to accept more write data.

Processing flow:

1. The event loop registers interest in read or write readiness.
2. The poller waits until the corresponding state becomes ready.
3. The poller returns a readiness notification.
4. The event loop or callback performs a non-blocking I/O operation.
5. If the operation has not finished completely, the runtime continues waiting for appropriate readiness.

A readiness notification does not necessarily mean all data has been read or written. The operation may process only a portion and have to continue later.

### 5.2. Completion: The Proactor Model

In the completion model, the runtime submits an asynchronous I/O operation to the system. When the operation finishes, the system places the result into a completion queue or emits a completion event.

Processing flow:

1. The runtime submits an async read or write request.
2. The system or I/O engine performs the operation.
3. Upon completion, the result and associated metadata are published.
4. The event loop receives the completion.
5. The event loop handles the byte count, error, or completion status and resumes the task.

A completion generally carries the outcome of an operation already performed. Even so, specific APIs may still require handling partial transfers, transient errors, or submitting follow-up requests.

### 5.3. High-Level Comparison

| Aspect | Readiness / Reactor | Completion / Proactor |
| --- | --- | --- |
| Primary notification | Resource is ready for an operation | Operation has completed or has a result |
| Who performs the I/O? | Application/runtime executes after receiving readiness | System or I/O engine executes the submitted operation |
| What the event loop receives | Readiness status | Completion result |
| Subsequent responsibility | Execute non-blocking I/O, handle partial I/O | Handle result, errors, and continuations |
| Key cautions | Readiness can change; operation may be incomplete | Buffers and state must remain valid until completion is handled |

A runtime may use multiple poller types or abstract both beneath a unified interface. Never infer behavior solely from API names; read the platform contract carefully.

## 6. Registering and Handling Readiness Events

With a readiness poller, the event loop typically registers an interest type—such as read, write, or error—on a handle. The poller waits until an event occurs or a timer deadline arrives.

Conceptual example:

~~~text
registerInterest(socket, READABLE)

while running:
    events = poller.wait(timeout)

    for event in events:
        if event.readable:
            handleReadable(socket)
~~~

### 6.1. Non-Blocking I/O Can Still Process Partially

A single read may return fewer bytes than the application requested; a single write may send only part of a buffer. The runtime must save the offset and continue when the resource becomes ready again.

~~~text
onWritable(connection):
    bytesSent = tryWrite(connection.output, connection.offset)
    connection.offset += bytesSent

    if connection.offset == connection.output.length:
        disableWriteInterest(connection)
    else:
        keepWriteInterest(connection)
~~~

If write interest remains registered even when there is no data to send, the poller can continuously report writable and keep the event loop busy handling zero-progress events.

### 6.2. Readiness Is Not an Indefinite Promise

Readiness state can change before the application performs the operation, especially if multiple components share a resource. Thus, the operation following readiness must still handle outcomes like would-block, partial read/write, connection closure, or errors.

### 6.3. Level-Triggered and Edge-Triggered

Some pollers provide notification modes:

- **Level-triggered:** continues reporting as long as the readiness condition remains true.
- **Edge-triggered:** reports on state transitions per API rules; the application usually must drain available data before waiting for the next edge.

With edge-triggered mode, if the application reads only partially and stops before reaching an unready state, it may not receive a new notification as expected. With level-triggered mode, repeated events can occur if the application neither handles the data nor adjusts its interest registration.

Not all platforms offer both modes or define them identically. Adhere to the specific poller API.

## 7. Submitting Work to a Thread Pool

When an event loop encounters a blocking operation or long computation, it can create a work item containing input data, context, and how to publish the result.

~~~text
workItem = {
    operation: PROCESS_FILE,
    input: fileReference,
    requestId: requestId,
    completionTarget: eventLoopQueue
}

threadPool.submit(workItem)
~~~

A worker picks up the work item, runs the task, and publishes the result. The event loop keeps handling other events while the worker runs.

### 7.1. Input Data Must Have Sufficient Lifetime

If a worker uses buffers or objects owned by the event loop, that data must stay valid throughout the worker's access. Never reuse or free the buffer right after submit if the worker has not finished.

Lifetimes can be guaranteed by:

- Transferring ownership of data to the work item.
- Using tracked-lifetime references.
- Copying small required data.
- Using pools with explicit borrow/return states.
- Waiting for completion before reusing the memory region.

The choice depends on copy cost, data size, and the runtime's ownership model.

### 7.2. Workers Should Not Mutate Event-Loop-Only State Directly

An easy-to-reason-about design has the event loop own connection or request state; workers receive input data and return immutable results via the completion queue. The event loop applies results and updates state.

If a worker directly modifies structures used by the event loop, appropriate locks or atomic protocols are required. Arbitrary sharing increases risks of data races, corrupted state, and hard-to-reproduce bugs.

### 7.3. CPU-Bound Work and Blocking Work Differ

CPU-bound work uses heavy computation time; blocking work may occupy a worker while waiting for a resource. Both can be moved off the event loop, yet pool policies may differ:

- CPU pools often start near the available core count as a baseline for measurement.
- Blocking pools may need more workers than cores because some workers sit waiting, though still bounded.
- Separating pools by workload type prevents slow blocking tasks from exhausting workers needed by other work.

## 8. Completion Queues and Waking Up the Event Loop

A worker finishing work must deliver the result to the event loop. A common approach writes the completion into a thread-safe queue and wakes the loop if it is sleeping inside the poller.

~~~text
Worker:
    result = performWork()
    completionQueue.push(result)
    wakeup(eventLoop)

Event loop:
    wait for poller event or wakeup
    drain completionQueue
    apply result to request state
~~~

### 8.1. Why Is a Wakeup Needed?

The event loop may be waiting in the poller with a long or infinite timeout. If the worker merely pushes a result into the queue without waking the loop, the result may sit there until some other event happens to wake the loop.

A wakeup mechanism lets the worker signal that internal work needs processing. The mechanism can be an event descriptor, pipe, semaphore, condition variable, or equivalent platform API.

### 8.2. Avoiding Excessive Wakeups

If every completion triggers a separate wakeup, the system may generate many redundant notifications when the queue already has pending work. Some designs use a state flag to wake only when the queue transitions from empty to non-empty, or batch multiple completions into a single drain pass.

Coalescing mechanisms must avoid lost wakeups: the event loop checks the queue and sees it empty, while the worker concurrently adds a completion and the loop goes to sleep without an active wakeup signal. Flag and queue updates must follow a sound synchronization protocol.

### 8.3. Bounded Queue Draining

The event loop can pop multiple completions on a single wakeup. If it drains infinitely while workers continually add items, the loop may fail to return to the poller to service other I/O or timers.

Cap the number of completions or processing time per iteration, deferring the rest to the next turn. This balances throughput and responsiveness.

## 9. Timers, Timeouts, and Deadlines

Event loops typically manage timers alongside I/O. The poller can take a timeout so it wakes near the next timer deadline, or the runtime can maintain a dedicated timer structure.

Timers can serve:

- Connection or request timeouts.
- Retries after backoff intervals.
- Task deadlines.
- Heartbeats and periodic schedules.
- Cancelling work that waited too long.

### 9.1. Timers Do Not Guarantee Exact Execution Timing

Timers typically only make the event loop eligible to process the callback after the specified time. If the loop is running a long callback or many completions, timer callbacks can be delayed.

Thus, distinguish logical expiration time from actual callback execution time. For strict deadlines, measure timer lag and keep callbacks short.

### 9.2. Timeouts and Completions Can Compete

A request may complete right as a timeout triggers. Both events can land in queues nearly simultaneously. The runtime or application must enforce a state-transition rule allowing only one outcome to win:

~~~text
PENDING -> COMPLETED
PENDING -> TIMED_OUT
PENDING -> CANCELLED
~~~

Only one valid transition out of PENDING is accepted. Events arriving afterward must be recognized as stale or duplicate and never complete the request a second time.

## 10. Task Cancellation and Late Events

Cancelling an asynchronous task does not necessarily mean background work stops immediately. Possible situations:

- The I/O operation was already submitted and cannot be fully cancelled.
- A worker is executing a blocking function that does not support interruption.
- A completion was already generated but not yet processed by the event loop.
- A timer or callback is already sitting in a queue.
- Child tasks are still running after the parent request was cancelled.

### 10.1. Cancellation Is a State Transition

A request may have states:

~~~text
CREATED -> QUEUED -> RUNNING -> COMPLETED
                    |       |
                    v       v
                 CANCELLED  FAILED
~~~

This diagram is illustrative. Real systems may include CANCELLING, TIMED_OUT, or CLEANING_UP states to represent work winding down gradually.

### 10.2. Generations or Tokens to Identify Stale Completions

If a connection object or request slot is reused, a stale completion can arrive after the slot belongs to a new request. Using only a reused ID or memory address may cause the event loop to apply stale results to new state.

Attach a generation number or unique token per use. When receiving a completion, the event loop compares the token against the current generation; on mismatch, ignore it or handle per reclamation rules.

### 10.3. Cancellation Does Not Replace Cleanup

When a request is cancelled, it must still be clear who frees buffers, closes resources, and receives the final completion. If the event loop deletes all state immediately while a worker still accesses the data, use-after-free can occur.

## 11. Backpressure and Queue Limits

Event loops, pollers, and thread pools can all accumulate queues. If work creation rate exceeds processing rate, queues grow and retain more data, driving memory up alongside.

Points needing bounds:

- Active requests.
- Work items waiting in the thread pool.
- Completion queue capacity.
- Pending I/O operations.
- Retained buffers or data bytes.
- Callbacks awaiting event loop processing.

### 11.1. Backpressure

Backpressure adapts intake or creation rate to consumption capacity:

- Pause reading further data from the source.
- Limit concurrent requests.
- Reject new requests when queues are full.
- Return a busy status or retry-after.
- Shrink batch sizes.
- Switch to streaming instead of buffering entire payloads.

### 11.2. Thread Pool Queue Full

If an event loop submits work to a pool whose queue is full, it needs an explicit policy:

- Reject submission and return an error to the request.
- Wait with a bound only if waiting does not block the loop.
- Apply admission control before accepting the request.
- Coalesce or drop optional work if the contract permits.

Never let the event loop wait synchronously until a worker frees up, because the loop itself may be needed to process completions before workers can release resources or make progress.

### 11.3. Byte Limits Matter More Than Item Counts Alone

One work item might carry a few bytes of metadata or a multi-megabyte buffer. Limiting item counts alone does not always bound memory. Consider both item counts and total retained data bytes.

## 12. Fairness and Preventing One Event Type from Monopolizing the Loop

An event loop handles multiple work categories: readiness, completions, timers, internal callbacks, and cancel signals. Draining one category completely without limit can starve others.

For example, the completion queue continually gets new items. If the loop drains unboundedly, expired timers or ready sockets may wait a long time.

### 12.1. Per-Iteration Budgets

Set budgets by event count or time:

~~~text
while running:
    process up to N internal callbacks
    process up to M completions
    process due timers
    poll for I/O using suitable timeout
    dispatch up to K I/O events
~~~

This is just one example. Exact ordering depends on runtime requirements; the goal is preventing one work source from starving others.

### 12.2. Long Callbacks Should Be Chunked or Offloaded

A callback can be non-blocking yet consume too much CPU. Where possible, split it into small steps and re-enqueue the continuation at the back of the queue, or move heavy computation to a CPU pool.

### 12.3. Timers and I/O Have Different Priorities

Some systems need to prioritize timeouts, cancellation signals, or control I/O. Priority policies must avoid starving normal events. Separate queues, budgets, and aging can balance priorities.

## 13. Ownership and Synchronization Between Event Loop and Workers

One of the most important design rules is defining who may modify which state.

An easy-to-reason-about model:

- The event loop owns request state, connections, and poller registrations.
- Workers receive input data or ownership of a specific buffer.
- Workers do not directly invoke operations restricted to the event loop.
- Workers send immutable results through the completion queue.
- The event loop validates tokens and state, then applies the results.

### 13.1. Why Ownership Reduces Bugs

If multiple threads mutate a structure, every access requires exact locking or atomic rules. If only the event loop owns that structure, workers can send update messages instead of writing directly. This turns shared-memory coordination into ordered message passing.

### 13.2. When Locks Are Still Necessary

Thread pools may share caches, global metrics, or shared resources. If multiple workers update them concurrently, atomics or locks are still required. The completion queue also needs thread-safe mechanics since producers and consumers run on different threads.

### 13.3. Do Not Hold Locks While Invoking Arbitrary Callbacks

Neither the event loop nor workers should hold internal locks when invoking callbacks supplied by external components if those callbacks might call back into the runtime. That can cause deadlocks, unsafe reentrancy, or prolonged lock holds.

## 14. One Event Loop or Multiple Event Loops?

A single event loop centralizes state management and minimizes cross-loop synchronization. Yet when connections, events, or callbacks grow large, one loop can become a bottleneck.

A runtime can run multiple event loops, each on a separate thread or core group. Connections or jobs are assigned to one loop to limit state sharing.

~~~text
                  Dispatcher
                       |
          +------------+------------+
          |            |            |
          v            v            v
       Event loop 0 Event loop 1 Event loop 2
          |            |            |
        Poller 0     Poller 1     Poller 2
          |            |            |
       Connections  Connections  Connections

               Shared thread pool
               or dedicated pools
~~~

### 14.1. Sharding by Loop

Connections or resources can be partitioned across loops. Each loop manages state within its shard, reducing lock contention on connection state and improving multi-core utilization.

### 14.2. Costs of Multiple Loops

- Requires distributing connections and work across loops.
- May require passing messages between loops.
- Globally shared state still requires synchronization.
- One loop can become hotter than others if partitioning is skewed.
- Shutdown and timers require coordination across multiple loops.

### 14.3. Affinity and Locality

Keeping a connection or data group on the same loop improves cache locality and simplifies ownership. However, overly rigid affinity can cause imbalance if one shard takes heavy load. Balance locality against redistribution flexibility.

## 15. Shutdown and Component Lifecycles

Shutdown is a coordinated process, not just stopping the event loop. If the loop stops before workers finish, completions go unhandled; if the pool stops before draining accepted work, requests hang.

A conceptual sequence:

1. Stop accepting new requests.
2. Stop registering new work or enter draining mode.
3. Cancel or wait for active tasks within a deadline.
4. Collect remaining completions and process terminal states.
5. Close or deregister I/O and timers.
6. Stop the thread pool after required work has completed or been cancelled.
7. Free pollers, queues, and runtime resources.

Exact ordering depends on architecture. Some systems must keep the event loop running until all workers have emitted their final completions.

### 15.1. Graceful Shutdown and Deadlines

Waiting indefinitely for blocked workers can prevent shutdown from ever completing. Deadlines, timeouts, or force-stop policies are required. For non-cancellable operations, define whether the process waits, discards results, or terminates altogether.

### 15.2. Completions After Shutdown

A worker may finish after the request or loop has entered shutdown. Completion handlers must check state and handle late results without accessing freed objects.

## 16. Comprehensive Example: Request-Handling Server

Suppose a server receives a network request, reads data, performs a blocking file operation, computes, and sends a response.

### 16.1. Processing Flow

~~~text
1. Poller reports socket readable
2. Event loop performs non-blocking read
3. Event loop creates request state
4. Blocking file operation is submitted to thread pool
5. Event loop continues serving other connections
6. Worker reads file and produces result
7. Worker pushes completion and wakes event loop
8. Event loop checks request token and state
9. Event loop resumes processing or builds response
10. Poller reports socket writable when ready to send
11. Event loop writes data, handling partial writes if needed
12. Request completes and releases state
~~~

### 16.2. Pseudocode

~~~text
onSocketReadable(connection):
    requestData = readNonBlocking(connection)

    if requestData is incomplete:
        keepReadInterest(connection)
        return

    request = createRequestState(requestData)
    token = request.generation

    if not threadPool.submitWithCompletion(
        readBlockingFile,
        request.file,
        result => completionQueue.push(token, result)
    ):
        rejectOrQueueWithinLimit(request)

onCompletion(token, result):
    request = findRequest(token)

    if request is missing or request.isCancelled:
        discardOrRelease(result)
        return

    request.fileResult = result
    continueRequestOnEventLoop(request)
~~~

This pseudocode illustrates responsibility boundaries. In actual implementations, avoid submitting the same work twice, handle pool exhaustion, and keep input data alive until the worker completes.

### 16.3. Failure Scenarios to Consider

- Client closes the connection before the worker completes.
- Request times out while the worker is still reading the file.
- Worker returns an error after the request was cancelled.
- Completion queue is full or the event loop is shutting down.
- A CPU-bound callback occupies the loop too long.
- Thread pool runs out of workers due to many blocking operations.
- Many requests retain large buffers, raising memory pressure.

Designs need explicit states, ownership, limits, and handling rules for every case.

## 17. Observability and Diagnostics

To identify which component is slowing the system down, measure each stage rather than looking only at total CPU.

| Metric | What to Observe |
| --- | --- |
| **Event loop lag** | Delay between when the loop should process and when callbacks actually run |
| **Callback duration** | Which callbacks occupy the loop longest |
| **Poller wait time** | How long the loop waits for events and why it wakes up |
| **Ready/completion count** | Number of I/O events or completions received |
| **Thread pool queue depth** | Number of tasks waiting for workers |
| **Worker utilization** | Workers running, waiting, or idle |
| **Task duration** | Time spent executing tasks inside the pool |
| **Completion delay** | Time from worker completion until the loop processes the result |
| **Queue memory** | Payload volume retained inside queues |
| **Cancellation/timeout count** | Number of tasks cancelled or expired |
| **Rejected submissions** | Number of tasks rejected because pool or queue was full |
| **Context switches/contention** | Scheduling overhead and contention across threads |

### 17.1. Distinguishing a Slow Poller from a Busy Event Loop

If the poller delivers events promptly yet the event loop processes callbacks late, the bottleneck likely lies in long callbacks or a large internal queue. If the loop sleeps too long without waking when completions arrive, inspect the wakeup protocol. If workers complete slowly, inspect pool wait time, blocking I/O, or CPU saturation.

### 17.2. Per-Request Tracing

Attach a request ID or trace ID end-to-end:

- Time event was received.
- Time event loop dispatched.
- Time submitted to pool.
- Time worker started and finished.
- Time completion was published.
- Time event loop applied result.
- Time response was sent.

These timestamps separate queue wait time, execution time, and dispatch latency.

## 18. Common Design Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Running blocking operations on the event loop | Entire loop slows down | Use async I/O or offload to a pool |
| Unbounded thread pool | Too many workers and memory usage | Bound workers, queues, and admission |
| Unbounded queues | Memory grows with waiting load | Bounded queues and backpressure |
| Workers directly mutating loop state | Data races and inconsistent state | Ownership and completion messages |
| Freeing buffers before completion | Use-after-free or corrupted data | Define lifetimes and transfer ownership |
| Not waking the loop after completion | Results sit idle in queue | Use a safe wakeup protocol |
| Unbounded queue draining | Timers and other I/O starve | Set per-iteration budgets |
| Not handling partial I/O | Lost or truncated data | Track offsets and continue properly |
| Applying stale completions to new requests | Corrupted state from ID/slot reuse | Generation tokens and state checks |
| Stopping the loop too early on shutdown | Completions go unhandled | Draining and explicit stop sequence |
| Using one CPU pool for all work types | Blocking tasks starve compute workers | Separate pools by workload type |
| Too many event loops or skewed shards | Complex coordination, one hot loop | Measure load and shard appropriately |

## 19. Common Misconceptions

**Misconception 1 — "Event loop and poller are the same component."**  
The event loop dispatches callbacks and state; the poller waits for or receives event notifications. A runtime may integrate them, though conceptual responsibilities differ.

**Misconception 2 — "Poller reporting readable means all data is ready."**  
Readiness only indicates an operation can proceed under current conditions; the operation can still process only partially.

**Misconception 3 — "Every async I/O needs a thread pool."**  
Readiness or completion APIs let runtimes wait on I/O without occupying a worker throughout the wait.

**Misconception 4 — "Just having a thread pool means callbacks cannot slow the event loop."**  
Callbacks running directly on the loop can still burn CPU or call blocking APIs; the right portions of work must be offloaded.

**Misconception 5 — "Worker finishing means the request is finished."**  
Completion still must be dispatched, state-checked, and applied to the request. The request may have timed out or been cancelled.

**Misconception 6 — "Cancelling a task stops the worker immediately."**  
A blocking or already-submitted I/O operation may not cancel immediately. Late completions and data lifetimes still need handling.

**Misconception 7 — "Large queues absorb any load spike."**  
Large queues may merely defer overload while retaining high memory. Limits and backpressure are needed.

**Misconception 8 — "One event loop is always enough, or multiple event loops are always better."**  
One loop is simple yet can become a bottleneck; multiple loops boost parallelism yet require partitioning and coordination.

**Misconception 9 — "Timers run at the exact scheduled timestamp."**  
Timer callbacks can be delayed if the event loop is busy or the system is under load.

**Misconception 10 — "Shutdown just means breaking the loop."**  
Active requests, workers, completions, timers, I/O, and retained resources all require handling.

## 20. Knowledge Self-Check

### Scenario A: Slow Event Loop

A callback reads a file using a blocking API and takes several seconds. Other connections on the same event loop see latency spike. Why?

**Hint:** the callback holds the event-loop thread throughout the wait. Offload the blocking operation to a thread pool or use proper async I/O.

### Scenario B: Readiness

The poller reports a socket readable, yet the read returns only part of the data. Is this an error?

**Hint:** no. Readiness does not guarantee all data is present. Track bytes read and continue when conditions allow.

### Scenario C: Unhandled Completions

Workers pushed results into the completion queue, yet the event loop stays asleep. What should be checked?

**Hint:** the wakeup mechanism and flag/queue synchronization protocol. Ensure the loop is woken when new completions arrive.

### Scenario D: Timed-Out Request

A worker returns a result after the request was cancelled. What should the event loop do?

**Hint:** verify the token and request state; do not apply the result to a finished request. Release or handle resources per ownership rules.

### Scenario E: Full Pool

The event loop submits work, but the pool queue is full. Should the event loop wait synchronously until space opens?

**Hint:** do not block the loop. Use admission control, controlled rejection, bounded waits at appropriate layers, or backpressure.

### Scenario F: Shutdown

Workers are still running in the thread pool when the event loop starts stopping. Why is a draining phase needed?

**Hint:** workers may emit completions afterward. The loop must keep receiving and handling completions, or have an explicit cancel/discard policy before stopping completely.

### Scenario G: Busy Completion Queue

The event loop drains the completion queue until empty, yet workers continuously push new completions. What can happen?

**Hint:** the loop may never return to the poller, starving timers and I/O. Enforce a per-iteration processing budget.

## 21. Core Takeaways

**The event loop, poller, and thread pool coordinate to await events, dispatch tasks, and execute work that should not run on the dispatch thread.**

- The event loop manages state and dispatches callbacks or continuations.
- The poller waits for readiness or receives completions depending on the platform's I/O model.
- The thread pool handles blocking work and offloaded CPU-bound tasks.
- The completion queue and wakeup mechanism deliver results from workers back to the event loop.
- Readiness does not mean I/O is complete; completions must be checked against current request state.
- Buffer ownership and lifetimes must be explicit when data crosses thread boundaries.
- Bounded queues, backpressure, and per-iteration budgets control memory and fairness.
- Cancellation, timeouts, late completions, and shutdown must be modeled as explicit state transitions.
- Multiple event loops improve scalability but require partitioning, affinity, and load measurement.

Good design keeps the event loop responsive, bounds pending work, and ensures every result returns to the rightful state owner. These are principles of **program and software runtimes in general**, independent of programming language.
