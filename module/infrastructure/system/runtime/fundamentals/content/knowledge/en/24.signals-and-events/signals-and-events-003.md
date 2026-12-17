# Event Sources from Timers, I/O, Other Processes, and the Environment

A runtime does not merely execute work that has already been queued. It also needs to recognize when something happens: a deadline expires, a socket has data, a read operation completes, a child process exits, an IPC message is sent, a device is connected, or a user initiates a new action.

These occurrences are fed into a program as **events** or **signals**. The origin can be a timer, the I/O subsystem, another process, the operating system, a device, or the external environment. The runtime ingests, normalizes, and dispatches them to the components responsible for handling them.

This lesson belongs to the **Signals and Events** chapter of **RUNTIME_FUNDAMENTALS**: understanding program and software runtimes in general, independent of any specific programming language. It focuses on event sources, how events enter the runtime, semantic differences, and how to handle events that arrive late, duplicate, coalesce, or exceed consumption capacity.

## Learning objectives

After this lesson, learners can:

1. Conceptually distinguish event, signal, notification, interrupt, and completion.
2. Identify event sources from timers, I/O, processes/IPC, the operating system, devices, and users.
3. Explain the difference between I/O readiness and I/O completion.
4. Describe one-shot timers, periodic timers, deadlines, monotonic clocks, and wall clocks.
5. Explain how another process notifies state or exchanges data with a runtime.
6. Distinguish events reflecting a single occurrence from notifications indicating that current state has changed.
7. Design event loops, event queues, and adapters to normalize multiple event sources.
8. Handle ordering, timestamps, duplicates, coalescing, lost events, and event storms.
9. Apply backpressure, cancellation, and shutdown to event sources.
10. Test event sources under load, failure, and environmental changes.

## 1. Event, signal, and notification

An **event** represents an occurrence or a change that the program needs to react to. Examples: a timer expires, a socket becomes readable, a child process exits, a device is removed, or configuration needs to be reloaded.

A **signal** typically refers to a signaling mechanism or a request for attention. The term can be used for OS-level signals, inter-component signals, or waking a waiter. Exact semantics depend on the API.

A **notification** is an announcement that a condition or state may have changed. A notification does not necessarily carry all the data or guarantee that the condition still holds when the consumer processes it.

### 1.1. Closely related concepts

| Concept | General meaning | Example |
| --- | --- | --- |
| Event | An occurrence or change represented to the program. | User clicks a button, child process exits. |
| Signal | A signaling mechanism or request for a component to react. | Signal requesting process termination. |
| Notification | Notice that state needs to be re-checked. | Socket readiness, file watcher notification. |
| Interrupt | Hardware/CPU mechanism interrupting the current execution flow to handle a condition. | Device reports I/O completion. |
| Completion | Result of an asynchronous operation reported as finished. | 4 KB read succeeded or operation returned an error. |
| Poll result | Result of querying state at a point in time. | Checking whether any sockets are readable. |

These concepts can interact along a single path. For example, a device raises an interrupt, the kernel updates I/O state, the runtime receives a completion notification, and then creates an event for an application callback.

### 1.2. An event is not necessarily a data packet

An event can carry payload such as received bytes, an error code, or a process ID. However, some events only mean "state may have changed." Upon receiving this kind of notification, the consumer must query the source to learn the current state.

For example, a file watcher may report that a directory changed without guaranteeing a separate notification for each individual change. The application may need to rescan the directory to determine the actual contents.

### 1.3. Event source and event consumer

- **Event source:** component that generates or observes events.
- **Event adapter:** translates events from the source API into the runtime's common format.
- **Event queue/broker:** holds or distributes events to consumers.
- **Event dispatcher:** selects which consumer/handler should run.
- **Event handler:** executes logic reacting to the event.

```mermaid
flowchart LR
    S1["Timer"] --> A["Event adapters"]
    S2["I/O subsystem"] --> A
    S3["Other process / IPC"] --> A
    S4["OS / device / user"] --> A
    A --> Q["Event queue"]
    Q --> D["Dispatcher"]
    D --> H1["Handler A"]
    D --> H2["Handler B"]
    D --> H3["Handler C"]
```

The structure can be simpler: an event loop directly waits on multiple sources and invokes handlers. However, separating roles makes large systems easier to test, swap sources, and manage load.

## 2. Event sources from timers

Timers generate events based on time. Programs use timers for timeouts, retries, heartbeats, periodic schedules, buffer flushing, or triggering work after a delay.

### 2.1. One-shot timer

A one-shot timer is configured for a specific point in time or after a duration. Upon expiration, it fires once and then finishes or enters an expired state.

Examples:
- Timing out a connect operation.
- Expiring a lease.
- Closing a request if it exceeds its deadline.
- Retrying an operation after a backoff.
- Triggering cleanup after a period of inactivity.

One-shot timers usually fit deadlines for a specific task. One must determine whether the timer can be canceled, reset, or replaced before expiration.

### 2.2. Periodic timer

A periodic timer emits recurring events at an interval, such as performing a health check every 10 seconds or flushing metrics every minute.

There are two common scheduling styles:
- **Fixed-rate:** scheduled points are based on a fixed cadence, e.g., $T_0$, $T_0 + P$, $T_0 + 2P$.
- **Fixed-delay:** the interval $P$ begins after the previous execution completes.

The two behave differently when handlers run long. Fixed-rate can produce multiple overdue points; the runtime may coalesce, skip, or queue ticks depending on the API. Fixed-delay usually avoids tick accumulation, but the actual period stretches by the processing time.

```mermaid
flowchart LR
    A["Timestamp T0"] --> B["Timer tick 1"]
    B --> C["Processing"]
    C --> D["Timer tick 2"]
    D --> E["Processing"]
    E --> F["Timer tick 3"]
```

### 2.3. Monotonic clock and wall clock

These two clock types serve distinct roles:

- **Monotonic clock:** used to measure elapsed durations and deadlines; does not jump backward due to user clock adjustments or system time synchronization.
- **Wall clock:** represents calendar date/time visible to users; can change due to NTP synchronization, time zone changes, or configuration edits.

Using a wall clock to measure timeouts can produce wrong results if the clock is adjusted. Using a monotonic clock to schedule an event at a specific calendar time is also insufficient if daylight saving or civil calendar changes must be honored.

### 2.4. Deadline and timeout

A deadline is the latest point in time by which a task is allowed to continue or must finish according to policy. A timeout is typically the maximum duration to wait for an operation or condition.

An overall request may have a 5-second deadline, yet comprise multiple steps: connect, send request, wait for response, and process. Each step should use the remaining time from the overall deadline rather than adding independent timeouts that cause the total duration to exceed the limit.

### 2.5. Timers do not guarantee execution at an exact instant

A timer typically only makes work eligible or inserts a notification into a queue upon expiration. When the handler actually runs depends on:
- Timer resolution.
- Scheduler and CPU load.
- Whether the event loop is busy.
- Whether the queue has a backlog.
- Whether the OS delays wakeup.
- Whether the runtime coalesces ticks or adjusts precision.

Therefore, setting a 1-second timer does not mean the callback is guaranteed to run at exactly one second. Measure timer lateness when delay matters.

### 2.6. Missed ticks, drift, and coalescing

If a periodic handler runs longer than the period, the following can occur:
- Multiple ticks wait in the queue.
- Ticks are coalesced into a single notification.
- Overdue ticks are skipped.
- The schedule drifts progressively.
- The handler runs back-to-back to catch up with the schedule.

The policy should match the meaning of the work. For example:
- Metrics may only need one latest collection rather than catching up on every missed tick.
- Simulations need to process every time step, so skipping ticks can corrupt results.
- Heartbeats can skip stale beats and send the latest one.
- Billing or business deadlines may need to persist absolute timestamps and perform controlled catch-up.

### 2.7. Timer cancellation and stale events

When canceling a timer, an event already placed in the queue may still be awaiting processing. The handler should check a generation, task state, or current deadline to avoid performing an invalidated action.

One design approach is associating timers with a token/generation:
- Each timer reset increments the generation.
- The event carries the generation from when it was created.
- The handler processes the event only if its generation still matches the current state.

## 3. Event sources from I/O

I/O is a major event source because many operations wait on devices, filesystems, sockets, or remote services.

Two common notification models are **readiness notification** and **completion notification**.

### 3.1. Readiness notification

Readiness reports that a handle can perform an operation without blocking under the conditions at the time of notification.

Examples:
- A socket has readable data.
- A socket has capacity to accept more outgoing data.
- A listener has a connection waiting to be accepted.
- A handle can be read/written without long waits per API semantics.

Readiness does not say a complete message is ready or that an operation will transfer all requested bytes. The application must still handle partial reads/writes and would-block states.

### 3.2. Completion notification

Completion reports that a previously submitted I/O operation now has a result:
- Number of bytes read/written.
- EOF or termination state.
- Error code.
- Corresponding handle/request ID.

In the completion model, the application submits a request first and receives the result when the operation finishes. Buffers may need to remain valid until completion according to the API contract.

| Criterion | Readiness | Completion |
| --- | --- | --- |
| Meaning | An operation can be attempted. | The operation has finished and has a result. |
| Submission time | Usually the consumer calls I/O after receiving notification. | The I/O request is submitted prior to notification. |
| Byte outcome | Unknown until the operation is invoked. | Typically included in the completion result. |
| Buffer lifetime | For the duration of the actual I/O call. | May need to be kept alive until completion. |
| Usage example | Event polling on a socket. | Async read/write completion queue. |

### 3.3. Level-triggered and edge-triggered

Some readiness APIs offer two signaling modes:

- **Level-triggered:** as long as the condition remains true, the system can keep reporting it on subsequent polls.
- **Edge-triggered:** notifications occur primarily when state transitions from not-ready to ready or upon a corresponding change per the API.

With edge-triggered APIs, the application typically must read/write until the operation returns would-block; otherwise it risks missing further notifications even though data remains. With level-triggered APIs, if not fully drained, the condition remains true and continues to be reported.

Exact semantics depend on the API and operating system. Rules from one readiness API should not be assumed to apply identically across all systems.

```mermaid
flowchart TD
    A["Socket has data"] --> B{"Notification type"}
    B -->|Level-triggered| C["Continues reporting while readable"]
    B -->|Edge-triggered| D["Reports on state transition"]
    C --> E["Read data and re-check"]
    D --> F["Read until would-block per contract"]
```

### 3.4. I/O completions may arrive out of submission order

If multiple I/O requests are submitted concurrently, they may complete in an order different from their submission order. The application needs request IDs or sequence numbers to match completions to the right requests and reorder them if business ordering matters.

Do not assume the first completion corresponds to the first submitted request.

### 3.5. Partial completion and EOF

A completion may report that only part of the data was transferred. The consumer must track offsets and continue if the contract allows. With streams, read readiness does not guarantee a complete message; framing belongs to the application protocol.

EOF, reset, timeout, cancellation, and would-block are distinct states. Adapters should not collapse them into a single "no data" event if consumers need to distinguish them.

### 3.6. File system watchers

A file watcher or directory watcher can report:
- A file was created, deleted, or renamed.
- Contents may have changed.
- A directory has new events.
- A watch registration failed or the notification buffer overflowed.

One notification does not necessarily correspond to a single change. Multiple changes may be coalesced; events can be lost when internal buffers overflow. Upon receiving an overflow or uncertain state, the application should rescan the actual state rather than trying to reconstruct it from incomplete notifications.

## 4. Event sources from other processes

One process may need to notify another that data is ready, a job has completed, or state has changed. These events typically travel via IPC (inter-process communication).

### 4.1. Pipes and named pipes

Pipes provide a byte channel between endpoints. When a writer writes data, the reader can receive a notification that the pipe is readable. When the writer closes the write end, the reader can observe EOF after draining remaining data.

Pipes can be used to:
- Send control commands.
- Stream child process output.
- Connect process pipelines.
- Wake an event loop via a small byte/signal.

A pipe is a byte stream and does not automatically preserve message boundaries unless the application defines framing.

### 4.2. Message queues and brokers

Message queues transmit more structured messages than pipes. Events can carry:
- Event type.
- Payload.
- ID or correlation ID.
- Sequence number.
- Timestamp.
- Priority or routing key.

Queues can retain messages while consumers are down, though retention, delivery guarantees, ordering, and duplicate handling depend on the system. Do not assume every queue guarantees exactly-once delivery.

### 4.3. Shared memory and notifications

Two processes can share a memory region to exchange data. However, writing data into shared memory does not automatically wake the other process. A separate notification mechanism such as a semaphore, event, futex-like primitive, or appropriate IPC channel is required.

The protocol typically has two parts:
1. The producer writes data and publishes state according to a memory-order contract.
2. The producer sends a notification; the consumer wakes up, synchronizes, and checks the predicate/sequence.

Notification does not replace the synchronization protocol protecting shared data.

### 4.4. Process signals and process lifecycle events

Operating systems may provide signaling mechanisms between processes or notify a parent when a child process changes state.

Examples:
- A parent is notified that a child process has exited.
- A process receives a termination request.
- A process receives a reload or state-dump signal.
- A supervisor detects that a process crashed and needs restarting.

Specific mechanisms vary across operating systems. POSIX-style signals, console control events, process handle waits, and supervisor mechanisms do not share identical semantics.

### 4.5. Asynchronous signals require safe handlers

Some OS-level signals may be delivered in an asynchronous context with strict limits on permitted operations. Handlers should not arbitrarily perform complex I/O, allocate memory, acquire mutexes that could be held, or invoke large application logic.

A common architecture is for the handler to perform only minimal signal recording or wake a safe mechanism, letting the event loop handle the main logic in a normal context. The exact bridge depends on the platform, such as a self-pipe or event descriptor on certain systems.

### 4.6. Child process exit

When a child process terminates, the parent must collect its exit status and release the corresponding management information per the API. If the parent does not collect the status or close handles, the system may retain process metadata or handle resources.

Process exit events may need to be paired with both process ID and a generation/creation identity, because a PID can be reused after the previous process exits.

```mermaid
sequenceDiagram
    participant P as Parent runtime
    participant C as Child process
    participant O as OS
    P->>O: Create child process
    O-->>P: Process handle / identity
    P->>C: Send work
    C-->>O: Process exits
    O-->>P: Exit notification
    P->>O: Collect exit status
    P->>P: Clean up process handle and state
```

## 5. Event sources from the OS and devices

Beyond timers, I/O, and process IPC, a runtime can receive events reflecting changes in the execution environment.

### 5.1. User input and UI

Interactive applications can receive:
- Keyboard, mouse, touch, or gesture input.
- Focus changes.
- Window resize, minimize, or close events.
- Commands from a command channel.
- Accessibility events or peripheral device input.

These events typically flow through a windowing system, input subsystem, or framework. They can be batched, transformed, or dropped by policy—for instance, mouse movements may be coalesced.

### 5.2. Device and hardware events

Devices can generate events:
- Device attached/detached.
- DMA or I/O completed.
- GPU command completed.
- Sensor has new data.
- Device reports an error or disconnection.
- Power state changed.

Hardware interrupts are usually handled first by the kernel/driver. The runtime typically receives a higher-level notification rather than handling hardware interrupts directly.

### 5.3. Network and system state changes

A runtime may receive notifications when:
- A network interface goes up/down.
- IP addresses or routes change.
- DNS/configuration is updated.
- Proxy or credentials change.
- System resources approach limits.
- Power mode or sleep/wake state changes.

Notifications are often a signal to refresh state. For example, after a network-change event, the application may need to re-inspect current interfaces and routes instead of assuming the notification payload contains the complete state.

### 5.4. Configuration and filesystem changes

A service may watch configuration files, certificates, or plugin directories. Upon notification, the service should:
1. Debounce or coalesce closely spaced changes if appropriate.
2. Re-read the current contents.
3. Parse and validate the new configuration.
4. Prepare new resources.
5. Switch to the new configuration consistently.
6. Clean up old resources once no borrowers remain.

Avoid applying half of a configuration if multiple related files must be updated together.

### 5.5. Environment events are not necessarily business events

An event such as "network interface changed" only states that the environment changed. It does not by itself declare that current requests failed, which new endpoint to use, or that old connections must close immediately. Application logic must interpret the event against its own state and policies.

## 6. Normalizing multiple sources into runtime events

Different sources have different formats, reliability levels, and semantics. A runtime can normalize them into an internal event structure.

### 6.1. Useful fields

An event envelope may contain:
- **source:** timer, socket, process, filesystem, device, or user.
- **type:** specific event type.
- **source_id:** identifier of the source.
- **event_id:** event identifier if provided by the source.
- **sequence/generation:** sequence number or generation.
- **occurred_at:** timestamp reported by the source for when the event occurred.
- **received_at:** timestamp when the runtime received the event.
- **correlation_id:** link to a request/job/session.
- **payload:** accompanying data.
- **status/error:** outcome or error from the source.

Not every source provides every field. The runtime should not create a false sense of precision by fabricating unsubstantiated timestamps or sequence numbers.

### 6.2. Occurrence time and receive time

These two timestamps can differ:
- Occurrence time is when the event happened at the source, if measurable by the source.
- Receive time is when the runtime received or enqueued the event.

The lag between the two can reflect:
- Queue backlog.
- Scheduling delay.
- Network delay.
- Buffering in the kernel/driver.
- Clock skew between machines.

Timestamps from two different machines may not be accurately comparable if clocks are unsynchronized. For distributed events, sequence numbers, causal tokens, or trace relationships can be more reliable than sorting solely by wall clock.

### 6.3. Event envelopes and adapters

```mermaid
flowchart TB
    A["Timer API"] --> X["Timer adapter"]
    B["I/O API"] --> Y["I/O adapter"]
    C["Process / IPC"] --> Z["IPC adapter"]
    D["OS / device"] --> W["Platform adapter"]
    X --> E["Normalized event"]
    Y --> E
    Z --> E
    W --> E
    E --> Q["Queue / dispatcher"]
    Q --> H["Application handler"]
```

Adapters should preserve important source semantics, such as readiness vs. completion, whether signals can coalesce, and whether events can be lost. Normalization does not mean erasing all differences.

## 7. Event ordering and causality

When multiple sources emit events simultaneously, the runtime must decide dispatch order. However, a global order that accurately mirrors external occurrence order does not always exist.

### 7.1. Ordering within a single source

A source may guarantee event order via a queue or protocol. Still, check the contract:
- Is FIFO preserved?
- Are multiple producers sending simultaneously?
- Can events be coalesced?
- Are sequence numbers present?
- On overflow, which events are dropped?

### 7.2. Ordering across sources

Timer events, socket completions, and child process exits can arrive at the runtime nearly simultaneously. The runtime may dispatch by queue order, priority, or poll order. Dispatch order is not necessarily actual occurrence order.

If logic depends on causality, express dependencies explicitly:
- Request ID or correlation ID.
- Sequence/version numbers.
- State machines with valid transitions.
- Explicit dependencies between tasks.
- Timestamps used only within trusted clock bounds.

### 7.3. Stale events

An event can arrive after the entity it relates to has finished or been replaced. Examples:
- An old timer expires after the request has already completed.
- A completion arrives after the caller canceled the operation.
- A process exit event arrives after the supervisor spawned a new process reusing the old PID.
- A filesystem notification arrives after the file was renamed again.

Use generations, request IDs, or lifecycle state to verify whether an event is still valid. Do not rely solely on names or handle numbers that can be reused.

## 8. Duplicates, coalescing, and lost events

Not every source delivers exactly one unique event per change.

### 8.1. Duplicate events

Events can be delivered multiple times due to retries, delivery semantics, reconnects, or adapter reprocessing. Consumers must determine:
- Is the event idempotent?
- Is there an event ID or sequence number?
- Over what window can deduplication occur?
- If processed twice, will side effects repeat?

For events producing side effects, idempotency keys or processed-state tracking may be necessary.

### 8.2. Coalesced events

Multiple changes can be merged into one notification. For example, consecutive file edits produce a single "directory changed" event; multiple timer ticks merge into one wakeup; mouse movements collapse into the latest position.

Coalescing works when the consumer only needs the latest state. It does not work when every occurrence carries meaning that must be processed, such as every transaction or every simulation step.

### 8.3. Lost events and overflow

Events can be lost due to:
- Bounded queue overflow.
- OS notification buffer overflow.
- Consumer stopping or disconnecting.
- Source process crashing before sending.
- Events being stateless notifications.
- Lack of delivery guarantees in the system.

When event loss is possible, a reconciliation mechanism is needed:
- Rescan source state.
- Inspect sequence numbers and detect gaps.
- Resubscribe and fetch a snapshot.
- Use a durable log/queue if every occurrence must be retained.
- Maintain checkpoints to resume after restarts.

### 8.4. Is the event a notification or the source of truth?

In many systems, an event is merely a reminder to "re-check." The source of truth remains the socket, filesystem, database, process handle, or device state.

If events are coalesced or lost while current state remains queryable, the consumer can recover by rescanning. If each event is an independent transaction, a queue/log with appropriate retention and delivery guarantees is required.

## 9. Event loops and dispatch

An event loop is a runtime model that waits for events from multiple sources and dispatches the corresponding handlers.

### 9.1. Conceptual loop

```text
while runtime_is_active:
    ready_sources = wait_for_events()
    for event in ready_sources:
        enqueue_or_dispatch(event)
    process_runnable_tasks()
```

An event loop may combine readiness polling, completion queues, timer heaps, message queues, or multiple mechanisms. Large runtimes may have multiple loops or multiple workers processing events in parallel.

### 9.2. Do not run handlers for too long

If an event loop has a single primary dispatch thread, a long-running handler will cause:
- Delayed timer events.
- Unprocessed socket readiness.
- Growing completion queues.
- Unresponsive UI or services.
- Delayed cancellation and shutdown.

Long CPU-bound work may need chunking or offloading to a worker pool. Handlers should process the event quickly, update state, and hand heavy work off to the appropriate component.

### 9.3. Event dispatch does not imply system-wide sequential execution

A single-threaded event loop dispatches callbacks sequentially on that thread. However, workers, other processes, devices, and external services still operate concurrently. An event handler may receive outdated results or need to synchronize with state updated elsewhere.

### 9.4. Event priority

Some runtimes classify events by priority:
- Shutdown/cancellation.
- I/O completion.
- Critical deadlines.
- User input.
- Background maintenance.

Priorities help react to critical events but can starve lower-priority groups. Apply quotas, fairness, or aging when multiple groups share a dispatcher.

## 10. Event storms and backpressure

An **event storm** occurs when events arrive faster than the consumer can process them. Queues grow, latency rises, and the system can exhaust memory.

Causes:
- A device emits too many notifications.
- A timer fires faster than its handler finishes.
- Many clients reconnect simultaneously.
- The filesystem changes continuously.
- An error triggers a retry and repeated-event loop.
- The event loop is blocked while sources continue enqueuing.

### 10.1. Control measures

- Bound event queue sizes.
- Apply backpressure or flow control toward producers where possible.
- Coalesce events only when semantics allow.
- Debounce rapidly changing events.
- Batch multiple events of the same type.
- Set processing quotas per source.
- Discard stale events by generation.
- Separate critical events from droppable telemetry events.
- Record overflows and trigger rescan/recovery.

### 10.2. Debounce and throttle

- **Debounce:** wait for a quiet period after the last event before processing, suited for bursts of closely spaced changes like rapid file saves.
- **Throttle:** limit processing frequency, e.g., at most once per time interval.

Both techniques reduce load but can delay or skip intermediate states. Use them only when the consumer needs the latest state or semantics permit coalescing.

### 10.3. Bounded queues and full-queue policies

When a queue is full, the runtime needs an explicit policy:
- Block the producer.
- Reject new events.
- Drop the oldest or newest event.
- Coalesce by key.
- Persist to storage.
- Pause the subscription.
- Switch to rescanning when recovery from state is possible.

No single policy fits every event. Never silently drop critical events without metrics or a recovery path.

## 11. Timeouts, cancellation, and event source lifecycles

Event sources are also resources with lifecycles. Timer registrations, socket subscriptions, process watchers, and filesystem watchers must be created, canceled, and released at the right times.

### 11.1. Registration and unregistration

When registering a source:
- Create the subscription/handle.
- Record the owner and registration token.
- Specify the receiving callback/queue.
- Set queue or concurrency bounds if needed.

When unregistering:
- Stop accepting new events.
- Cancel timers or unregister watchers.
- Handle already-enqueued events.
- Wait for in-flight callbacks if they use context about to be freed.
- Release handles and metadata.

Unregistering generally does not guarantee that already-enqueued or running callbacks vanish instantly. Read the API semantics.

### 11.2. Cancellation tokens and generations

An event can arrive after an operation has been canceled. Handlers should check cancellation state or generation before executing side effects. If the generation is no longer current, the event is treated as stale.

### 11.3. Shutting down multiple sources

A runtime may need to shut down timers, I/O, process watchers, and the event loop in dependency order:
1. Stop accepting new work.
2. Cancel timers that create new work.
3. Unregister sources or close subscriptions.
4. Drain already-received critical events.
5. Cancel or wait for running handlers.
6. Close source handles and queues.
7. Reclaim context once no borrowers remain.

The exact order depends on which sources are still needed to finish cleaning up other sources.

## 12. Reliability and safety of external events

Events from other processes, the network, devices, or users must be treated as untrusted input. Never trust a payload simply because it entered an event queue.

### 12.1. Validate payloads

Check:
- Payload size and structure.
- Whether the event type is permitted.
- Whether the source identity is valid.
- Whether sequence/generation is valid.
- Whether the request/session still exists.
- Source permissions for the requested action.
- Rate limits and resource bounds.

### 12.2. Do not let events self-grant privileges

An event like "user authenticated" or "permission changed" must be verified against an authoritative source. Do not trust a client-sent payload to grant access rights by itself.

### 12.3. Event replay

If events can be logged or resent, attackers or system faults can replay old events. Use event IDs, nonces, sequences, timestamps within trusted bounds, and idempotency to prevent duplicate processing where appropriate.

### 12.4. Event payloads and lifetime

If an event only holds a reference to a source-managed buffer, the consumer must know how long that reference remains valid. Many adapters should copy retained payloads or transfer ownership per contract before the source reuses the buffer.

## 13. Observing and diagnosing event sources

To verify whether a runtime reacts properly, observe the entire event journey rather than only emission at the source.

### 13.1. Useful metrics

- Event rate by source and type.
- Enqueued, dispatched, completed, and failed event counts.
- Queue depth and age of the oldest event.
- Event receive-to-dispatch latency.
- Handler execution time.
- Timer lateness and missed/coalesced tick counts.
- I/O readiness counts and completion latency.
- Process exit, restart, and IPC failure counts.
- Queue overflow, dropped event, and rescan counts.
- Number of active subscriptions/timers.
- Number of stale or duplicate events discarded.

### 13.2. Traces and correlation

An event envelope with source ID, event ID, correlation ID, and sequence connects the steps:
1. Source emits or detects event.
2. Adapter receives it.
3. Event is enqueued.
4. Dispatcher selects it.
5. Handler starts.
6. Side effect or state transition completes.

For distributed events, timestamps do not always reflect causal order due to clock skew. Trace relationships and per-source sequences can reveal ordering more reliably.

### 13.3. Distinguishing source delay from consumer delay

If an event reaches a handler late, identify why:
- Did the source emit the event late?
- Did the adapter poll slowly?
- Was there a queue backlog?
- Did the dispatcher prioritize other sources?
- Was a worker blocked?
- Did the previous handler run too long?
- Was there network/IPC delay?

Measuring receive time, enqueue time, dispatch time, and handler completion time separates these intervals.

## 14. Testing event sources

### 14.1. Timers

- One-shot timer expires exactly once per contract.
- Periodic timer handler runs longer than the period.
- Timer reset or canceled close to expiration.
- Wall clock changes.
- Overall deadline spanning multiple sub-operations.
- Missed ticks coalesced or skipped per policy.

### 14.2. I/O

- Readiness arrives, yet the operation returns would-block.
- Edge-triggered source still has data after one read.
- Partial I/O completion arrives.
- Completions arrive out of submission order.
- Buffer canceled or closed before completion.
- File watcher queue overflow and rescan.
- Socket reset while operations are pending.

### 14.3. Processes and IPC

- Child process exits normally or crashes.
- Parent receives exit event late.
- Pipe writer closes and reader observes EOF.
- Messages arrive duplicated or out of order.
- Shared memory is updated, yet notification is lost.
- Process restart reuses an old ID.

### 14.4. Environment and devices

- Device attached and immediately detached.
- Network interface flaps up/down repeatedly.
- Configuration changes multiple times in a short window.
- User input is coalesced.
- Power suspend/resume.
- Notification payload invalid or oversized.

### 14.5. Event storms and shutdown

- Producer emits events faster than consumer handles them.
- Queue fills and each overflow policy is exercised.
- Stale event arrives after cancellation.
- Unregister while callback is running.
- Shutdown while critical events are already enqueued.
- Handler hangs or throws an error.
- A source cannot be canceled immediately.

Do not rely solely on fixed sleeps for timing tests. Use fake clocks, controlled schedulers, barriers, test hooks, or simulated event sources when the runtime allows.

## 15. End-to-end example: service receiving multiple event types

Suppose a service handles network connections while monitoring timers and child processes. The runtime must react to:
- Socket readable/writable.
- Request deadlines.
- Child process exits.
- Configuration file changes.
- Shutdown signals.

### 15.1. Normalization and dispatch

```mermaid
flowchart TD
    A["Socket readiness/completion"] --> N["Network adapter"]
    B["Deadline timer"] --> T["Timer adapter"]
    C["Child process exit"] --> P["Process adapter"]
    D["Config file change"] --> F["Filesystem adapter"]
    E["Shutdown request"] --> O["OS/control adapter"]
    N --> Q["Normalized event queue"]
    T --> Q
    P --> Q
    F --> Q
    O --> Q
    Q --> D1["Dispatcher"]
    D1 --> H1["Network handler"]
    D1 --> H2["Deadline handler"]
    D1 --> H3["Process supervisor"]
    D1 --> H4["Config reload handler"]
    D1 --> H5["Shutdown coordinator"]
```

### 15.2. Handling principles

- The network readiness handler reads/writes only within current capacity and handles partial results.
- The deadline handler verifies request ID/generation to ignore stale timers.
- The process handler pairs exit events with the exact process identity before restarting.
- The config handler debounces notifications and then reads and validates current file state.
- The shutdown handler stops accepting new work, cancels timers, drains I/O, and waits for workers.

### 15.3. Why is event identity needed?

If a request completes yet an old timer arrives afterward, the handler must not time out a new request reusing that slot. If a child process is restarted and the old PID is reused, an old exit event must not be applied to the new process. Generations and correlation IDs separate distinct lifecycles.

## 16. Common misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Every change always creates exactly one event." | Sources can coalesce, duplicate, or drop events; semantics depend on the API. |
| "Timer callbacks run at the exact configured timestamp." | Timers usually only make handlers eligible; scheduler and queues can delay callbacks. |
| "Wall clocks are suitable for measuring all timeouts." | Wall clocks can be adjusted; monotonic clocks are better suited for elapsed durations. |
| "Readiness means a complete message is available." | Readiness only signals an operation can proceed; streams still have partial data. |
| "Completions always arrive in submission order." | Multiple I/O requests can complete out of order; use request IDs/sequences if order matters. |
| "File watchers report every single change." | Notifications can coalesce or overflow; rescanning is sometimes necessary. |
| "Shared memory automatically wakes the other process." | Separate notification primitives and memory-order protocols are required. |
| "Process ID is a unique lifecycle identifier." | PIDs can be reused; use process handles or appropriate generations/identities. |
| "Unregister means no callbacks will run anymore." | Already-enqueued events or in-flight callbacks may still exist. |
| "The bigger the event queue, the better." | Large queues can mask bottlenecks and increase latency/memory; apply backpressure and full-queue policies. |
| "Timestamps suffice to order events across machines." | Clock skew prevents wall-clock order from reliably reflecting causality. |
| "Signal handlers can run arbitrary application logic." | OS-level asynchronous handlers can be restricted; hand off processing to a safe context. |
| "Canceling a timer deletes all already-emitted events." | Old events may already be enqueued; handlers must check generation/lifecycle. |
| "Events are the source of truth." | Many events are merely notifications; re-read current source state. |

## 17. Self-check exercises

### Exercise 1. Timers and clocks

A request has a 3-second deadline. The system adjusts the wall clock while the request is running.

- Why can a timeout based on the wall clock go wrong?
- Which clock should be used to measure relative deadlines?
- If the request consists of three sub-steps, how should each step compute its timeout?

**Hint:** Use a monotonic clock for durations; propagate an absolute deadline on that same clock and compute remaining time per step rather than adding a fresh timeout per step.

### Exercise 2. Readiness and completion

A socket reports readable, yet the read call returns would-block.

- Is this necessarily a runtime bug?
- How do readiness and completion differ?
- With edge-triggered APIs, what must the consumer do?

**Hint:** State may have changed before reading or another consumer took the data; readiness is not completion. With edge-triggered APIs, draining until would-block is typically required per contract.

### Exercise 3. File watcher overflow

A service receives directory changed notifications, but the watcher buffer overflows.

- Why can't every change be reliably reconstructed from remaining events?
- How should recovery be performed?
- When is debouncing appropriate?

**Hint:** Notifications may have been lost; rescan the directory and reconcile current state. Debouncing fits when only the latest configuration is needed after a burst of writes.

### Exercise 4. Child processes and PID reuse

A supervisor receives a delayed process-exit event. A new process has already been spawned and may have reused the old PID.

- Why can comparing only the PID be wrong?
- What other identity is needed?
- When does process handle cleanup happen?

**Hint:** Use a process handle or generation/creation identity. Match events to the right lifecycle, collect exit status, and then close the handle per API.

### Exercise 5. Shared memory notification

A producer writes a payload into shared memory and then sends a notification to a consumer.

- Why does the notification not automatically guarantee payload visibility?
- What memory-order contract is needed?
- What should the consumer do after waking up?

**Hint:** Use release/acquire mechanisms or synchronization primitives guaranteed by the API; the consumer checks sequence/predicate under the synchronization protocol before reading the payload.

### Exercise 6. Event storm

A device emits 50,000 notifications per second while the handler can process only 10,000 events per second.

- How will the queue behave if unbounded?
- When is coalescing safe?
- What metrics and policies are needed?

**Hint:** Backlog grows by an average of 40,000 events/second. Coalesce if only the latest state is needed; configure bounded queues, backpressure, quotas, overflow metrics, and rescan/recovery.

### Exercise 7. Stale timer after cancellation

Request A is canceled and its slot is reused for Request B. A's timer still gets dispatched.

- What bug can the stale event cause?
- How do generations or request IDs help?
- Why isn't canceling the timer always enough?

**Hint:** The stale timer can erroneously time out Request B. The handler compares generation/request ID and lifecycle; the event may have been enqueued before cancellation.

### Exercise 8. Shutting down event sources

A service shuts down while socket completions, child exits, and timer events are pending.

- Which sources should stop first?
- How are already-enqueued events handled?
- When may the event context be freed?

**Hint:** Stop creating new work, cancel timers/subscriptions, drain critical events and completions, wait for handlers/borrowers to finish, and then release context and handles.

## Takeaways

- An event represents an occurrence or change; signals and notifications are signaling mechanisms with distinct semantics.
- Timers, I/O, other processes, IPC, the operating system, devices, and users can all be event sources.
- Monotonic clocks suit measuring relative deadlines; wall clocks suit representing calendar time.
- Timer expiration does not guarantee handlers run on time; handle drift, missed ticks, coalescing, and stale events.
- I/O readiness reports that progress may be attempted; I/O completion reports that an operation has finished with a result.
- Process/IPC events require proper identity, framing, ordering, and recovery; shared memory requires notifications paired with synchronization protocols.
- Notifications from the OS or filesystem may only be hints; when missing or overflowing, reconcile against source state.
- Event adapters should normalize envelopes while preserving vital semantics such as readiness/completion, sequences, and delivery guarantees.
- Multiple sources do not naturally create a global order; use correlation, sequences, and state machines to protect causality.
- Duplicates, coalescing, lost events, and event storms require idempotency, backpressure, bounded queues, or rescanning depending on semantics.
- Unregister/cancel does not necessarily remove already-enqueued callbacks or events; drain and confirm zero borrowers remain before cleanup.
- These principles apply to **program and software runtimes in general**, independent of any single programming language.
