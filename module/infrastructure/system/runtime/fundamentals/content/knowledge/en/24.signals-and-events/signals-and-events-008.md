# Enqueueing Notifications for Processing in the Appropriate Context

## Learning objectives

In the **Signals and Events** chapter of **RUNTIME_FUNDAMENTALS — Understanding language-independent runtimes**, this lesson helps you:

1. Distinguish signals, events, messages, and executable tasks.
2. Explain why a notification is typically placed into a queue instead of executing all processing right where it originated.
3. Understand how event loops, dispatchers, mailboxes, and workers receive notifications and process them in the appropriate execution context.
4. Recognize differences among immediate processing, deferred processing, and asynchronous processing.
5. Design bounded queues with rules for ordering, coalescing, overflow, and backpressure.
6. Avoid bugs such as lost wakeups, duplicate processing, accessing expired payloads, reentrancy, and shutting down while events remain.
7. Choose event distribution policies based on latency, throughput, fairness, and consistency requirements.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not belonging to any single programming language. Signals and events can come from hardware, the operating system, other threads, timers, the network, or application components. Specific mechanisms depend on the runtime, operating system, and software architecture.

## 1. Why put notifications into a queue?

An event can originate in a place unsuitable for performing the entire processing work:

- Device interrupts require a fast response.
- OS callbacks run inside a restricted execution context.
- A thread receives network data, yet parsing and business logic are heavy.
- A worker detects a state change, yet the data must be processed by the thread owning the resource.
- A timer reports expiration while the receiving component is busy.

If the origin handles everything immediately, it can:

- Hold a critical execution context for too long.
- Call functions unsafe in the current context.
- Cause reentrancy or deadlock.
- Lose responsiveness to other events.
- Mix event-detection responsibilities with business-processing responsibilities.

A common solution is to **capture the notification quickly, enqueue it, and wake a dispatcher or consumer to handle it in the appropriate context**.

~~~mermaid
flowchart LR
    S["Signal / event source"] --> P["Capture and enqueue"]
    P --> Q["Event queue"]
    Q --> W["Wakeup / notification"]
    W --> D["Dispatcher or event loop"]
    D --> H["Handler in appropriate context"]
    H --> C["Update state / finish work"]
~~~

Queues establish a boundary between when an event occurs and when work is processed. A queue does not automatically make handlers correct or safe; producers and consumers still need rules for ownership, ordering, concurrency, and errors.

## 2. Distinguishing signals, events, messages, and tasks

These terms can appear nearly synonymous in documentation, yet they emphasize different aspects:

| Concept | Common meaning | Examples |
| --- | --- | --- |
| **Signal** | Notification that a condition or event occurred; in some OSes also a specific primitive | Process termination signal, wakeup signal |
| **Event** | Event describing a change or something that happened | Socket readable, timer expired, file changed |
| **Message** | Data unit sent from producer to consumer | Message in a mailbox or message broker |
| **Task / work item** | Work that needs to be executed | Parse payload, update state, write log |
| **Notification** | Mechanism informing a party that something needs attention | Event flag, wakeup, callback |

An event may carry only minimal information and prompt the consumer to read current state. A message typically carries an explicit payload. A task is the action to perform after receiving the notification.

For example, a "socket readable" notification only signals that data can be read. It is not a full application message, nor does it guarantee a single read will retrieve an entire message.

### Events describe what happened; commands request what to do

- **Event:** "File changed," "connection closed," "transaction confirmed."
- **Command:** "Re-read file," "close connection," "submit transaction."

Events usually describe something that already occurred; commands express intent requesting an action. Distinguishing the two avoids assuming that receiving an event means subsequent actions have already been performed.

## 3. Notification origin sources

Notifications can come from many layers:

| Source | Examples | Originating context |
| --- | --- | --- |
| Hardware | Interrupts from network devices, timers, storage | Interrupt context or driver callback mechanism |
| Operating system | Process signals, I/O completions, file notifications | Kernel or OS-invoked thread |
| Runtime | Timer queues, task completions, GC notifications | Runtime scheduler or internal thread |
| Other threads | Producer sends message, worker finishes task | Producer thread |
| Network | Socket data arrives, connection closes | I/O completion or event loop |
| Application | User clicks button, business state changes | UI thread, event dispatcher, or service |
| External devices | Sensors, controllers, peripherals | Driver or data-ingestion gateway |

Not every source has the same ability to invoke handlers. For instance, interrupt handlers face strict limits on permitted operations; UI callbacks may be required to run on the UI thread; some runtimes restrict object operations to the thread owning the object.

## 4. Producer, queue, dispatcher, and consumer

Queue-based notification processing typically involves four components:

- **Producer:** detects events and creates notifications or work items.
- **Queue/mailbox:** stores items awaiting processing.
- **Dispatcher/scheduler:** selects items and forwards them to consumers or handlers.
- **Consumer/handler:** executes work in the appropriate execution context.

~~~mermaid
flowchart TD
    P1["Producer A"] --> Q["Queue"]
    P2["Producer B"] --> Q
    P3["Producer C"] --> Q
    Q --> D["Dispatcher"]
    D --> W1["Worker 1"]
    D --> W2["Worker 2"]
    D --> W3["Thread owning resource"]
~~~

A queue can have one or many producers, and one or many consumers. The topology affects locking, ordering, throughput, and fairness.

### Single producer vs. multiple producers

- **SPSC:** one producer and one consumer; can use a simpler ring buffer.
- **MPSC:** multiple producers enqueuing concurrently, one consumer processing.
- **SPMC:** one producer distributing across multiple consumers.
- **MPMC:** multiple producers and consumers accessing the queue concurrently.

More general queues usually require more complex synchronization and contention management. Do not choose MPMC if the application actually needs only SPSC; conversely, never use a simpler queue when multiple producers/consumers exist without thread-safety guarantees.

## 5. Why shouldn't handlers run right at the origin?

Enqueueing keeps the event source's work short and bounded. This is especially crucial for contexts with special constraints.

### Interrupt context

Interrupt handlers typically must respond quickly to acknowledge or record device status. Depending on the OS and interrupt type, a handler may not be allowed to:

- Block or sleep.
- Acquire certain sleepable locks.
- Perform long synchronous I/O.
- Call callbacks with unknown behavior.
- Allocate memory that might block.
- Execute heavy business logic.

A common pattern is **deferred work**: immediate handling records status, acknowledges the interrupt, or captures minimal data; remaining processing moves to a tasklet, work queue, bottom half, worker thread, or OS equivalent.

~~~mermaid
flowchart TD
    I["Interrupt from device"] --> T["Immediate handling"]
    T --> A["Record status / enqueue"]
    A --> W["Deferred work queue"]
    W --> H["Worker in process context"]
    H --> C["Full processing and system update"]
~~~

Specific names and limits vary across operating systems. The core point is never lengthening a latency-sensitive context with deferrable work.

### Callbacks and reentrancy

A callback invoked immediately while a component is updating state can call back into that same component. Running synchronously, it might observe incomplete state or deadlock on a held lock.

Putting notifications into a queue lets the callback merely record the work needed; the handler runs after the current state is finalized and required locks are released.

## 6. Event loop: one context handling many events

An event loop typically iterates through these steps:

1. Wait for events or check the queue.
2. Pull an event or batch of events.
3. Look up the corresponding handler.
4. Execute the handler in the event loop's context.
5. Loop back to wait for the next event.

~~~mermaid
flowchart TD
    A["Event loop"] --> B["Wait for event / wakeup"]
    B --> C["Take event from queue"]
    C --> D["Dispatch handler"]
    D --> E["Short handling or enqueue heavy work"]
    E --> F{"More events?"}
    F -->|Yes| C
    F -->|No| B
~~~

An event loop can manage many sockets, timers, and callbacks without dedicating a thread to each event. However, a single long-running handler can stall the entire event loop, delaying other events.

### Do not block the event loop

Activities generally best avoided directly inside a dispatching handler:

- Synchronous file reads that may wait long.
- Synchronous RPC or database calls.
- Heavy CPU computation.
- Waiting on contended locks.
- Sleeping or waiting for another task to finish.

Offload heavy work to a worker pool, use async I/O, or split work into small steps so the event loop keeps serving other events.

## 7. Mailboxes and the actor model

In the actor model, each actor typically owns a mailbox storing incoming messages. The actor processes messages in the context that owns its state, usually sequentially within a single actor.

~~~mermaid
flowchart LR
    A["Actor A"] --> MB["Actor B's mailbox"]
    C["Actor C"] --> MB
    MB --> B["Actor B"]
    B --> S["Actor B's private state"]
~~~

Mailboxes help:

- Decouple senders from when receivers process messages.
- Keep an actor's state in a context with clear ownership.
- Reduce the need for direct locks over state if only that actor mutates it.
- Enable queuing work and pacing processing.

However, a mailbox can grow unboundedly if senders outpace the receiver. Actors still need queue limits, backpressure, monitoring, and policies for unprocessable messages.

## 8. Wakeup: telling the consumer the queue has work

After a producer enqueues an item, a sleeping consumer needs to be woken up. Queue and wakeup mechanisms must coordinate so notifications are not missed.

A conceptual sequence:

~~~text
Producer:
    enqueue(item)
    if consumer is sleeping or queue just transitioned from empty to non-empty:
        signal_wakeup()

Consumer:
    while queue is empty:
        wait_for_wakeup()
    item = dequeue()
    process(item)
~~~

This is pseudocode. Checking the queue, marking sleeping state, and registering the wait must be properly synchronized.

### Lost wakeup

A common bug:

1. Consumer checks the queue and sees it is empty.
2. Producer enqueues an item and sends a wakeup before the consumer registers its sleep.
3. Consumer then parks.
4. No new wakeup arrives, even though the queue now contains an item.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant Q as Queue / wait state
    participant P as Producer
    C->>Q: Check queue empty
    P->>Q: Enqueue item
    P->>C: Wakeup before C parks
    C->>Q: Register wait and park
    Note over C: Item sits in queue while consumer sleeps
~~~

Common solutions:

- Use primitives that combine checking and waiting atomically.
- Protect the queue-empty predicate and waiter state under the same synchronization mechanism.
- Always re-check the queue in a loop after waking up.
- Maintain a sequence counter or event generation if the API fits.

Do not assume a signal is automatically retained for a consumer arriving later. Condition variables are generally not event counters; stateful semaphores or queues may be better suited when notification counts must be retained.

## 9. Ordering: how far is event order preserved?

When multiple events exist, order can matter:

- Events modifying state must execute before events using the new state.
- Messages from the same producer may need to preserve send order.
- Multiple producers enqueuing concurrently can leave global order undefined.
- Multiple workers may dequeue in order yet complete out of order.

Common policies:

| Policy | Guarantee | Limitation |
| --- | --- | --- |
| FIFO queue | Pulls items in queue-determined enqueue order | Concurrent producers may not yield expected business order |
| Per-producer ordering | Preserves message order per individual producer | Does not establish total order across multiple producers |
| Partitioned queue | Preserves order within a partition/key | Different partitions run independently |
| Priority queue | Prioritizes events by priority level | Low-priority events can starve |
| Concurrent handlers | Multiple events processed in parallel | Completion order may differ from dequeue order |

If events update the same state, serialize per key, use sequence/version numbers, or check state before committing.

## 10. Can events be coalesced or skipped?

Not every notification needs a dedicated queue item. Some events merely report that state changed and the consumer only needs to read the latest state.

### Coalescing

**Coalescing** merges multiple similar notifications into a single pending notification:

- Multiple "window needs redraw" notices can collapse into one redraw.
- Multiple config changes can coalesce into one reload of the latest state.
- Multiple "queue has data" notices can collapse into one wakeup, since the consumer drains the queue.

Example:

~~~text
100x state_changed
    -> one pending notification
    -> handler reads latest state once
~~~

Coalescing reduces queue pressure, yet is valid only when event semantics allow skipping intermediate states.

### When must you NOT coalesce?

- Every transaction must be recorded individually.
- Each message carries a distinct payload needing processing.
- Events represent an increment/decrement not derivable from current state.
- Audit logs require preserving the complete event sequence.
- Device control events require executing every command individually.

Distinguish **state notifications** from **event logs**. A notification may just say "something changed"; an event log typically must retain each individual event.

## 11. Full queues and overflow policies

Bounded queues will eventually fill up. Producers then need to know what to do:

| Policy | Behavior | Suitable cases |
| --- | --- | --- |
| Block producer | Wait until a slot opens | Producer can wait and backpressure is acceptable |
| Reject | Return error or refuse item | Data cannot be lost and caller can handle failure |
| Drop newest | Discard incoming event | Newer data is less critical or telemetry-only |
| Drop oldest | Discard oldest event | Only latest state or recent data matters |
| Coalesce | Merge events of same type/key | Notifications derivable from latest state |
| Spill to durable storage | Write temporarily to secondary storage | Data must be kept despite limited RAM |
| Apply backpressure | Slow down or pause producer | Producer can throttle its rate |

No single policy fits every event. If events are transactional commands or audit data, dropping violates correctness. If events just signal UI redraw, coalescing is usually sensible.

### Bounded queues and memory safety

Unbounded queues can cause unbounded RAM growth when producers outpace consumers. Bounded queues cap memory footprint, yet require explicit full-queue behavior and must avoid blocking producers in non-blockable contexts like interrupt handlers.

## 12. Backpressure and pacing producers

Backpressure propagates a signal backward from consumer to producer when the system cannot keep up.

~~~mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    C -. "queue pressure / capacity" .-> P
~~~

Pacing techniques:

- Producer waits for an open slot.
- Reduce event emission rate.
- Limit in-flight outstanding messages.
- Share quotas across producers.
- Pause subscriptions or socket reads when the queue nears capacity.
- Lower telemetry granularity under high load.

Apply backpressure at controllable boundaries. If the producer is an unstoppable hardware interrupt, the driver may need a sufficiently sized ring buffer, policy-driven drops, or overflow reporting.

## 13. Payloads: copy, reference, or ownership transfer?

When enqueuing an event, the queue can store:

- **Payload copy:** queue owns an independent copy.
- **Reference/pointer:** queue stores a reference to an externally owned object.
- **Handle:** queue holds an identifier to a managed resource.
- **Ownership transfer:** producer transfers payload ownership to consumer.
- **Shared immutable data:** multiple parties read immutable data.

Each approach has trade-offs:

| Passing mode | Benefit | Risk / management needed |
| --- | --- | --- |
| Copy | Independent lifetime, easy to reason about | Costs CPU and memory bandwidth |
| Reference | Avoids copying large payloads | Must keep object alive and synchronize mutations |
| Handle | Decouples identifier from memory address | Handle can become invalid or be reused |
| Ownership transfer | Clear responsibility for freeing | Producer must not use after transfer |
| Shared immutable | Safer concurrent reading by multiple consumers | Needs safe publication and lifetime management |

Never enqueue a pointer to a stack variable or temporary buffer for a handler to read after the producer function returns. By the time the consumer runs, that memory may be expired or reused.

With DMA or async I/O, payloads must also stay valid until the device/kernel reports completion per API contract.

## 14. Should event handlers be short or can they run long?

Appropriate handler length depends on execution context:

- Interrupt/deferred callbacks may have strict limits.
- UI event loops need short handlers to keep the UI responsive.
- Network event loops must avoid blocking on I/O or long CPU work.
- Worker queues can handle heavier work, yet still need concurrency and resource-hold limits.

A common pattern:

~~~text
on_event(event):
    validate_minimal_metadata(event)
    enqueue(work_item)
    return

worker(work_item):
    load_or_validate_payload()
    perform_business_logic()
    update_state()
    publish_result()
~~~

Not every event needs to be re-enqueued a second time. If the dispatcher already runs in an appropriate worker context, the handler can process directly. The goal is avoiding unsuitable work in the originating context, not adding queues mechanically.

## 15. Errors and retries during event processing

After dequeuing, a handler may:

- Succeed.
- Fail transiently.
- Fail permanently.
- Hit timeout or cancellation.
- Crash before recording the outcome.

The queue contract must specify:

- Are events retried?
- How many retries and under what backoff?
- Are failed events moved to a dead-letter queue?
- When is an event marked processed?
- If a handler executes side effects and crashes before acknowledgment, what happens?

### At-most-once, at-least-once, and exactly-once

- **At-most-once:** events are delivered at most once; can be lost if the consumer fails at an awkward time.
- **At-least-once:** events are redelivered until acknowledged; consumers may receive duplicates.
- **Exactly-once effect:** goal of ensuring business effects occur once, usually requiring idempotency, deduplication, or coordinated transactions; never infer this solely from a broker claiming "exactly-once delivery."

With at-least-once, handlers usually need idempotency or tracking of processed event IDs. With at-most-once, accept or handle potential event loss.

### Poison events

An event that consistently fails can be retried endlessly and clog the queue. Use retry limits, dead-letter queues, quarantine, or logged discarding. Never silently drop critical events without policy and metrics.

## 16. Event ordering and state consistency

When an entity receives sequential events, processing order can determine final state:

~~~text
E1: account_created
E2: balance_deposited
E3: account_suspended
~~~

If E3 is processed before E2 because multiple workers run in parallel, the outcome may violate business rules. Options:

- Process sequentially per account ID.
- Partition queues by key.
- Use sequence/version numbers and reject stale events.
- Check invariants before updating.
- Use transactions to update state and event offsets atomically.

There is no need to serialize the entire system if only events sharing a key depend on each other. Partitioning preserves necessary ordering while allowing parallelism across keys.

## 17. Shutdown and queue lifecycle

When a runtime or service stops, queues may still contain unprocessed events. Shutdown must define:

1. Stop accepting new events or transition producers to closed.
2. Identify outstanding and already-enqueued events.
3. Wait for consumers to finish within a deadline for graceful shutdown.
4. Persist or hand off unprocessed events if durability is required.
5. Cancel remaining work per policy.
6. Release payloads, handles, and resources once no consumers are using them.

### Drain or discard?

- **Drain:** continue processing events enqueued prior to shutdown.
- **Discard:** drop remaining pending events per policy.
- **Persist:** save events to resume on the next run.
- **Handoff:** transfer queues or partitions to another consumer.

The choice depends on whether events can be lost, maximum shutdown duration, and recovery capabilities. Never free queues or payloads while workers are still reading them.

## 18. OS signals and signal handler limits

In some operating systems, "signal" denotes a specific primitive notifying a process or thread of a condition. Signal handlers can execute in unexpected contexts and face limits on safe operations.

For example, in POSIX environments, an asynchronous signal handler may only invoke functions from the async-signal-safe group. It cannot arbitrarily acquire normal mutexes, allocate memory, log via complex libraries, or invoke callbacks of unknown reentrancy.

A common pattern is:

- Handler sets an atomic flag or sends a notification via an allowed primitive.
- Main loop or worker context reads the flag and enqueues/dispatches real work.
- Complex work runs outside the signal handler.

Details depend on signal type and API. Synchronous fault signals have different semantics from normal asynchronous notification signals; do not apply the same handling pattern to every kind.

## 19. Observing and measuring event pipelines

To see whether queues help the system or become bottlenecks, track:

| Metric | Meaning |
| --- | --- |
| **Queue depth** | Number of waiting events |
| **Queue age** | Age of oldest event or wait-time distribution |
| **Enqueue/dequeue rate** | Producer and consumer throughput |
| **Handler duration** | Processing duration per event |
| **End-to-end event latency** | From event emission to completed processing |
| **Dropped/coalesced count** | Number of events dropped or merged per policy |
| **Retry/dead-letter count** | Number of failed events routed to special handling |
| **Wakeup count** | Number of times consumers were woken |
| **Queue full / backpressure count** | Frequency of producers being throttled or rejected |
| **Consumer utilization** | Worker/dispatcher utilization |
| **Ordering violation / duplicate count** | Signs of out-of-order or repeatedly processed events |

### Investigation steps

1. Attach event IDs, correlation IDs, and occurrence timestamps.
2. Measure time from occurrence to enqueue, enqueue to dequeue, and dequeue to completion.
3. Compare enqueue rate against dequeue rate.
4. Identify which events are coalesced, dropped, retried, or dead-lettered.
5. Check whether handlers block the event loop or hold locks too long.
6. Verify payload lifetime and ownership.
7. Check whether the queue guarantees ordering matching business keys.
8. Check wakeup protocols and shutdown states.

Low queue depth does not always mean a healthy system: consumers may be very slow while producers are merely emitting slowly. High queue depth can also be an intentional burst buffer. Inspect queue age, throughput, and end-to-end latency together.

## 20. Practical examples

### Example A — Network device receiving packets

A device raises an interrupt when packets arrive. Immediate handling records descriptors and schedules deferred work. A worker pulls packets, processes protocols, updates socket buffers, and wakes threads or event loops waiting for data.

If the entire protocol were handled in interrupt context, interrupt duration could stretch and starve other devices. If queues fill, drivers need policies such as dropping packets, flow control, or receive throttling.

### Example B — UI needing redraw

A burst of state changes emits multiple redraw notifications. The UI thread is busy. The runtime can coalesce notifications into one pending redraw; when the UI thread runs, it reads the latest state and paints once.

This fits because the goal is showing current state. If each event represented a frame requiring exact playback, coalescing would lose data.

### Example C — Worker finishing a task

Worker B finishes a task and enqueues a completion event into Thread A's mailbox. Thread A owns the main state, receives the event, updates state, and notifies the caller. Worker B does not mutate A's state directly, reducing shared locking needs.

### Example D — Service queue filling up

Producers emit 5,000 events/second while consumers process only 3,000 events/second. The queue grows continuously. Increasing queue capacity only delays when it fills; controlled consumer scaling, producer throttling, key partitioning, or priority-based load shedding is needed.

### Example E — Coalesceable notifications

A component sends `configuration_changed` multiple times during consecutive reloads. The queue can retain a single pending notification for the configuration key; the handler reads the latest version. Yet if every change must be audited, store individual events rather than coalescing.

## 21. Practical principles

1. **Keep originating contexts short:** capture minimal state and enqueue when needed.
2. **Choose the right consumer:** UI state on UI thread, actor state in actor, CPU-heavy work on appropriate workers.
3. **Pick queues by topology:** SPSC/MPSC/MPMC based on actual producer and consumer counts.
4. **Specify ordering:** FIFO, per-key ordering, or versioning per business requirements.
5. **Bound queues:** define clear overflow policies, backpressure, and metrics.
6. **Coalesce conditionally:** merge notifications only when intermediate states need no separate handling.
7. **Manage payload lifetimes:** never retain pointers to expired memory; clarify copy, reference, or ownership transfer.
8. **Avoid lost wakeups:** coordinate queue check, wait registration, and parking with proper primitives.
9. **Keep handlers bounded:** move blocking or CPU-heavy tasks to suitable execution contexts.
10. **Handle errors deliberately:** retry, deduplicate, dead-letter, or drop by policy.
11. **Follow shutdown procedures:** drain, persist, hand off, or discard before freeing queues.
12. **Measure the whole pipeline:** queue depth, queue age, handler duration, drop rate, and end-to-end latency.

## 22. Self-check exercises

**Question 1.** Why does an interrupt handler typically record work and hand off to deferred work?

**Suggested answer:** Interrupt context is restricted and needs fast responses. Heavy or potentially blocking work should run in an appropriate worker/process context.

**Question 2.** How does an event differ from a task?

**Suggested answer:** An event describes something that happened; a task is the work to execute in response to the event.

**Question 3.** Why shouldn't an event loop run a long CPU-bound handler?

**Suggested answer:** The handler monopolizes the event loop, delaying other events and I/O completions.

**Question 4.** When is coalescing notifications reasonable?

**Suggested answer:** When multiple notifications merely report state changed and the consumer only needs to read the latest state, such as UI redraw or config reload.

**Question 5.** Why are unbounded queues dangerous?

**Suggested answer:** If producers persistently outpace consumers, pending events and payloads grow without bound, exhausting memory and increasing latency.

**Question 6.** How can a lost wakeup happen?

**Suggested answer:** Producer enqueues and signals between the consumer checking an empty queue and the consumer registering its park; the consumer can sleep even though the queue has items.

**Question 7.** Does a FIFO queue guarantee handlers finish in enqueue order?

**Suggested answer:** No, if multiple workers run in parallel. FIFO may guarantee only dequeue order; completion order can differ.

**Question 8.** Why shouldn't you enqueue a pointer to a producer's local variable?

**Suggested answer:** The variable's lifetime may end before the handler runs later; the consumer would read invalid or reused memory.

**Question 9.** What does at-least-once delivery require consumers to watch out for?

**Suggested answer:** Events may be delivered more than once, so handlers need idempotency or deduplication to prevent repeated side effects.

## 23. Takeaways

Enqueueing notifications decouples **where events originate** from **processing contexts**. Producers record events quickly; queues hold work items; dispatchers or consumers process them on the appropriate thread, event loop, actor, or worker. This model is especially useful when originating contexts are restricted, when avoiding callback reentrancy, or when pacing processing rates.

Queues do not automatically guarantee system correctness: choose topology, ordering, payload ownership, wakeup protocols, overflow policies, and shutdown semantics carefully. Coalescing only fits notifications derivable from latest state; business events requiring individual preservation must be stored and handled under contract. **An event is considered finished only when its handler completes and state/acknowledgment has been recorded per system policy.**
