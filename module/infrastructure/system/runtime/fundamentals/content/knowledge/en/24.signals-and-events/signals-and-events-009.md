# Lost Events, Event Coalescing, and Notification Ordering

A program frequently reacts to changes occurring outside it: a socket receives data, a file changes, a timer expires, a process receives a signal, a device raises an interrupt, a user clicks a button, or a service emits an event. Notification mechanisms help the runtime wake waiting components to process work.

However, **one notification does not necessarily correspond to exactly one event occurrence**. Multiple notifications of the same type can coalesce into one; queues can fill and drop notifications; multiple workers can process in a different order than received; a notification may arrive even after source state has changed before the consumer checks it.

To design properly, distinguish:

- **Event occurrence:** the happening or state transition that occurred.
- **Event record:** a record describing the occurrence, which can be stored durably.
- **Signal/notification:** an indication telling the consumer to check or process something.
- **Current state:** the current state of a resource or system.
- **Delivery/processing order:** the order in which notifications are delivered and processed.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding language-independent runtimes**. Runtime here refers to program and software runtimes in general, not belonging to any single language. Concepts apply to OS signals, interrupts, event loops, queues, timers, file watchers, message brokers, and distributed systems; exact semantics depend on the notification source and API.

## 1. How do events, signals, and notifications differ?

The terms event, signal, and notification are sometimes used interchangeably in documentation, yet should be distinguished by role:

- **Event:** describes something that happened or a change needing processing. An event can be business data like `OrderPaid` or a technical change like `SocketReadable`.
- **Signal:** a signaling mechanism or request for attention. In OSes, a signal can be an asynchronous notification sent to a process/thread.
- **Notification:** an announcement letting a consumer know a condition may have changed. It may simply be a reminder to re-read source state.
- **Interrupt:** a hardware or architectural mechanism notifying the CPU/OS of a condition needing attention. Drivers typically handle interrupts and place follow-up work into queues or deferred work.

One notification can represent multiple event occurrences. Conversely, one event can generate multiple notifications across different layers.

For example, a network card receives multiple packets. Hardware may coalesce interrupts over a brief interval; the driver wakes and reads multiple packets from a receive ring. The application does not receive one notification per packet at the interrupt layer, yet packets remain buffered by the device/driver mechanism.

## 2. Notifications are not always event records

A design must establish whether a notification carries complete information or merely indicates work is waiting.

| Kind | Contents | What must the consumer do? |
| --- | --- | --- |
| **Event record** | Describes a specific occurrence, potentially with ID, payload, timestamp, and version. | Process that record; can store or replay. |
| **Wake-up notification** | Reports that a condition may have changed. | Re-read source state or queue. |
| **State snapshot** | Describes state at a point in time. | Replace or reconcile local state. |
| **Counter/aggregate** | Count or aggregated result of multiple occurrences. | Process aggregate; individual occurrences cannot be reconstructed. |

For instance, a "socket readable" notice usually does not contain all arrived bytes. It indicates reading can make progress. The consumer must read the socket until no data remains or the API reports waiting is needed.

Treating a wake-up notification as an independent event record can lead a program to assume falsely that each notification maps to one data unit.

## 3. Why can notifications be lost?

Notifications can be lost at many layers:

- The source does not store events, only emitting transient signals.
- A bounded queue overflows and its overflow policy drops messages.
- The consumer has not registered yet or is stopped when the event happens.
- The consumer crashes after receiving but before finishing processing.
- Middleware retention expires or deletes messages after acknowledgment.
- The OS coalesces duplicate-type signals or notifications.
- Hardware/driver buffers overflow.
- Network partitions drop notifications or acknowledgments.
- The application ignores errors, timeouts, or overflow statuses.

~~~mermaid
flowchart LR
    S["Event source"] --> N["Notification / queue"]
    N --> C["Consumer"]
    N --> X["Overflow / coalescing"]
    C --> F["Crash / timeout"]
    X --> L["Occurrences not seen individually by consumer"]
    F --> R["Requires retry, replay, or reconcile"]
~~~

"Losing a notification" and "losing an event occurrence" are not always identical. If a notification merely wakes the consumer to read state, a lost notification may not lose data. If a queue holds the sole copy of an event record without durable storage, overflow can lose the event itself.

## 4. Coalescing: merging multiple notifications into one

**Coalescing** merges multiple notifications or events of the same kind into a single pending notification, usually to reduce wake-ups, ease queue pressure, or retain the latest state.

Examples:

- Multiple window resize changes merged into one resize notification.
- Multiple cursor position updates merged so the consumer receives only the latest coordinates.
- Multiple closely spaced timer wake-ups merged into one execution.
- Multiple socket-readable notices merged into one readiness notification.
- Multiple pending standard signals of the same type represented by one pending state.

Coalescing can be an intentional API feature rather than a bug. Yet if each occurrence carries distinct business meaning, merging without preserving details loses data.

~~~mermaid
flowchart TD
    A["Event A1"]
    B["Event A2"]
    C["Event A3"]
    A --> G["Coalescer"]
    B --> G
    C --> G
    G --> O["One notification / aggregate"]
~~~

## 5. Types of coalescing

Not all coalescing strategies retain the same information.

| Coalescing type | Handling | Information preserved | Example |
| --- | --- | --- | --- |
| **Latest wins** | Keep newest value. | Final state. | Mouse coordinates, window dimensions. |
| **Count aggregation** | Sum occurrence counts. | Total count. | Packet count or retry count. |
| **Set union** | Merge affected items. | Set of items needing refresh. | Modified files. |
| **Range merge** | Merge adjacent/overlapping ranges. | Affected span. | Dirty memory ranges. |
| **Debounce** | Wait for quiet window then emit once. | Result after update burst. | Search when user pauses typing. |
| **Throttle/sample** | Limit emission frequency. | Time-sampled subset. | Telemetry or progress updates. |
| **Logical aggregate** | Merge per business rule. | Aggregated result. | Net change per entity. |

Choose the coalescing type based on what the consumer needs to know. If only the latest state matters, latest-wins fits. If counts are needed, use a counter or event log. If every occurrence must be processed in order, never keep only the last value.

## 6. Coalescing events vs. coalescing state can yield different results

Suppose a file changes size three times:

~~~text
size: 100 -> 120
size: 120 -> 80
size: 80  -> 140
~~~

If the consumer only needs the current size, the final notification `size = 140` suffices. However, if the consumer must compute total bytes written, analyze history, or audit, the three separate occurrences carry meaning.

Similarly, three counter-increment events can coalesce into `count += 3` if addition is valid and per-step order is unnecessary. Yet if each event has its own ID, actor, or side effect, a single sum cannot replace individual event records.

**State coalescing** typically preserves the final result or a recomputable aggregate. **Event coalescing** can discard information about individual occurrences. Define explicitly what information may be dropped.

## 7. OS signals: standard signals can coalesce

On POSIX systems, **standard signals** maintain pending state per signal type. If the same standard signal is emitted multiple times while already pending, emissions may coalesce; the process is not guaranteed one handler invocation per send.

Conceptual example:

~~~text
signal X arrives
signal X arrives again while X is pending
signal X arrives again while X is pending

pending state may still represent only: X is pending
~~~

Thus, standard signals work well for reporting conditions like "reload requested" or "check state," but not for accurately counting every occurrence solely via handler invocation counts.

Some signals have special semantics, and exact rules depend on POSIX and the OS. Do not assume all signals across all platforms share identical coalescing behavior.

## 8. Real-time signals and queued signals

POSIX provides **real-time signals** with different queuing semantics from standard signals. Multiple instances of real-time signals can remain pending individually; they can carry small payloads per API and have standard-defined delivery ordering rules.

However, this does not mean signal queues are unbounded:

- Systems limit the number of pending signals or related resources.
- Sending can fail once limits are exceeded.
- Ordering across different signal numbers follows specific rules.
- Signal handlers must still obey safe-operation limits in asynchronous context.
- Processes still must handle rapid signal bursts or slow consumers.

When transferring large volumes of payloaded events, dedicated queues or IPC channels are generally easier to manage than signals. Signals fit small notifications or process control better.

## 9. Event loops and readiness notifications

Event loops typically wait on multiple I/O sources or timers and dispatch matching callbacks/tasks. A readiness notification can report a socket is readable, writable, or in error.

Readiness notifications generally do not count bytes or requests. They only signal that an operation can make progress at check time.

Example:

1. Socket receives multiple bytes.
2. Runtime receives one readable notification.
3. Callback reads part of the data.
4. If data remains, the socket is still readable.
5. The event loop may notify again or the callback must continue reading depending on the API model.

If a consumer assumes one notification equals one message, data may be missed or left partially unprocessed.

## 10. Level-triggered and edge-triggered notifications

Two common readiness models are **level-triggered** and **edge-triggered**.

- **Level-triggered:** notification continues reporting while the condition remains true, e.g., socket still has unread data.
- **Edge-triggered:** notification primarily reports when state transitions from not-ready to ready. Consumers usually must drain all available data before waiting for the next edge.

~~~mermaid
flowchart TD
    A["Socket has data"]
    A --> L["Level-triggered"]
    A --> E["Edge-triggered"]
    L --> L1["Data remains: keep reporting readiness"]
    E --> E1["Reports on state transition"]
    E1 --> E2["Consumer must drain to EAGAIN"]
~~~

With edge-triggered APIs, if a consumer reads only part of the data and returns to wait without draining to would-block, remaining data might not trigger a new edge. The consumer could sleep while data sits in the socket.

With level-triggered APIs, repeated notifications can occur until the consumer clears the condition. This is simpler in some cases, though it can cause repeated wake-ups if the consumer makes no progress.

## 11. Lost wake-ups: notifications arriving at the wrong time

A **lost wake-up** happens when a consumer checks a condition, the source changes, a notification is emitted at a moment not properly observed, and the consumer goes to sleep even though the condition needs handling.

Conceptually buggy pattern:

~~~text
consumer:
    if queue_is_empty():
        sleep()

producer:
    enqueue(item)
    notify()
~~~

If checking the queue and entering sleep are not atomically coordinated with enqueue/notify, the producer can send the notification right between the two steps. The consumer misses the wake-up and sleeps while the queue holds an item.

Solutions depend on the primitive:

- Use condition variables with mutexes and always check predicates in a loop.
- Use semaphores/event primitives with semantics that retain signals appropriately.
- Use queues providing atomic wait-and-pop operations per contract.
- Use sequences/counters to detect changes even when wake-ups coalesce.
- Treat notifications as reminders to re-read state rather than sole data.

### 11.1. Condition variables must pair with predicates

A condition variable does not store an event record per `notify`. A `notify` can occur before a waiter waits and is not retained like a token.

Conceptual usage pattern:

~~~text
lock(mutex)
while not predicate():
    condition.wait(mutex)

consume_or_update_state()
unlock(mutex)
~~~

The producer updates the predicate under the same mutex and then notifies. Waiting must atomically coordinate releasing the mutex and transitioning to wait per the primitive's contract. The `while` loop is necessary because wake-ups can be spurious or the condition may have changed before the waiter re-acquires the lock.

Do not use condition variables as event counters when exact emission counts are needed.

## 12. Queue overflow and full-queue policies

Bounded queues cap memory usage but introduce full-queue scenarios. When producers outpace consumers long enough, the system must decide how to respond.

Common policies:

- **Block producer:** wait until space opens.
- **Reject:** refuse new events and return an error.
- **Drop newest:** discard the newest incoming event.
- **Drop oldest:** discard the oldest event to favor fresh data.
- **Overwrite/coalesce:** replace older events with newer state or aggregates.
- **Spill to disk:** write to durable storage or logs.
- **Load shedding:** drop lower-priority work.
- **Fail closed/open:** stop accepting or continue operating per system policy.

~~~mermaid
flowchart TD
    P["Producer emits event"]
    Q["Bounded event queue"]
    C["Consumer processes"]
    F{"Queue full?"}
    P --> Q
    Q --> C
    Q --> F
    F -->|"No"| Q
    F -->|"Yes"| B["Block / reject / drop / coalesce / persist"]
~~~

Policies must match data semantics. Dropping a progress update may be acceptable; dropping an audit record or payment command can violate business correctness.

## 13. Backpressure and flow control

Backpressure lets consumers signal that they cannot accept more work at the current rate. Producers can wait, slow down, coalesce notifications, or decline to generate additional events.

An event system must define queue capacity and total memory limits, whether producers can block or must return immediately, whether multiple producers have differing priorities, which events may be dropped/coalesced, whether durable buffering exists while consumers are offline, when the system recovers from overflow, and limits on concurrent in-flight events.

Backpressure is not just raising queue size. Larger queues delay overflow while inflating message age and memory. If sustained input rate exceeds processing rate, shed load, scale consumers, or change how data is collected.

## 14. Ordering: in what order are events created, sent, received, and processed?

Systems have multiple ordering concepts:

1. **Occurrence order:** order events actually happened at the source.
2. **Creation order:** order event records were created.
3. **Enqueue order:** order items entered the queue.
4. **Delivery order:** order consumers received them.
5. **Start order:** order handlers began executing.
6. **Completion order:** order handlers finished.
7. **Commit order:** order results were durably persisted.

These orders can differ. Two workers receiving FIFO events yet running in parallel can finish in reverse order. An earlier-created event can enqueue later due to scheduling or network delay.

~~~mermaid
sequenceDiagram
    participant Q as Queue
    participant A as Worker A
    participant B as Worker B
    Q->>A: Event 1
    Q->>B: Event 2
    B->>B: Fast processing
    B-->>Q: Commit Event 2
    A->>A: Slow processing
    A-->>Q: Commit Event 1
    Note over A,B: Completion/commit order differs from delivery order
~~~

When stating FIFO, specify at which layer and scope: one producer, one queue, one partition, one key, or system-wide.

## 15. Ordering across multiple producers

A queue may preserve order of received messages, yet if multiple producers send concurrently, a clear global occurrence order may not exist.

For example, two processes emit events for one entity. Clocks on the two machines may skew; network delays can reorder arrivals; a producer might retry an older event after a newer one.

Solutions:

- A sequencer assigning sequence numbers per entity or partition.
- Single-writer ownership per key.
- Version numbers managed by the state source.
- Compare-and-swap or optimistic concurrency on commit.
- Causal metadata when dependency relationships matter.
- A transaction log serving as the authoritative ordering source.

Timestamps can help observability, yet do not reliably prove causal order. Two machines with unsynchronized clocks can stamp a later event as looking earlier.

## 16. Causal order and total order

**Causal order** preserves cause-and-effect: if event B was generated while processing event A, the system must preserve A preceding B within the required scope.

**Total order** places all events into a single order agreed upon by all relevant consumers.

Not every system needs total order. For instance, independent updates for two different customers can run in parallel; only events for the same customer need ordering.

~~~mermaid
flowchart LR
    A["Event A"] -->|"causes"| B["Event B"]
    A --> C["Event C"]
    B --> D["Event D"]
    C --> D
    D --> E["Event E"]
~~~

When only causal order is needed, partition by entity or use versions/dependencies. Total order typically requires a sequencer or consensus mechanism and can reduce throughput/availability. Do not impose global ordering when invariants require only local ordering.

## 17. Sequence numbers and versions to detect loss or reordering

An event record can carry a monotonically increasing sequence number within a defined scope.

~~~text
entity = account-42

Event(seq=101, type=Debited)
Event(seq=102, type=Credited)
Event(seq=103, type=Debited)
~~~

The consumer tracks the last processed sequence:

- Next expected sequence received: process.
- Sequence higher than expected: events may be missing; wait, retry, or request replay.
- Sequence less than or equal to committed sequence: potential duplicate or stale event.
- Same sequence with different payload: report integrity/protocol error.

Sequence numbers are meaningful only when scope and assignment rules are clear. Independent per-producer counters do not create total order across multiple producers. When sequences wrap or reset, use epochs/generations to distinguish them.

## 18. Event IDs, deduplication, and duplicate handling

Notifications or events can be redelivered due to retries, reconnects, broker redelivery, or consumer crashes. Consumers must know whether an event was already applied.

A stable **event ID** can be stored alongside processing outcomes. Upon seeing the same ID again, the consumer detects a duplicate and avoids re-applying side effects.

Clarify:

- Scope of ID uniqueness: system-wide, tenant, topic, or producer.
- How long deduplication records are retained.
- Whether saving the ID and updating state share the same transaction.
- How duplicates arriving after dedup-record expiration are handled.
- Whether two consumers receiving the same event can commit simultaneously.

Deduplication is reliable only when coordinated atomically with the side effect or state update it protects. Recording the ID only after executing side effects leaves a crash window where an event can be applied twice.

## 19. At-most-once, at-least-once, and exactly-once in event delivery

Delivery semantics describe how many times an event can be delivered or processed within a protocol scope.

- **At-most-once:** events are not redelivered per contract, though they can be lost.
- **At-least-once:** system retries until acknowledgment or retry limit; consumers can receive duplicates.
- **Effectively-once:** application combines idempotency, deduplication, and transactions so business outcomes equate to once within a defined boundary.
- **Exactly-once:** guarantee scoped strictly within a system or transaction boundary; does not automatically cover all external side effects.

A consumer can commit to a database and crash before acking. The broker redelivers the event. If the database update and storing the processed-event ID share the same transaction, the consumer detects the duplicate and avoids applying it twice.

Do not promise "exactly once" across an entire system unless the database, email provider, payment gateway, and broker all participate in a single transaction protocol.

## 20. Durable event logs and replay

If losing occurrences is unacceptable, events must be persisted in a durable store prior to or during notification. Consumers can read from the log/queue by offset or cursor and resume after restarts.

A durable event log typically provides:

- Event ID and sequence/offset.
- Ordering within a partition or log.
- Retention policies.
- Consumer offsets/checkpoints.
- Replay from saved positions.
- Configured replication and durability mechanisms.

Notifications can simply announce "log has new data." Consumers read records from their committed offset up to the current head. Even if notifications coalesce or get lost, consumers can still detect backlog by checking the log/offset.

This decouples **event-record durability** from **wake-up notification reliability**. Notifications can be lost while events remain in the log for replay.

## 21. Snapshots and event subscriptions without gaps

A common race occurs when an application reads a current snapshot before registering for events:

1. Read snapshot version 10.
2. State updates to version 11.
3. Application registers subscriber.
4. Event version 11 was emitted before subscription completed.
5. Consumer holds snapshot version 10 and misses the change.

Designs need a synchronized boundary between snapshot and subscription, such as:

- Registering subscription with offset/version and then reading the matching snapshot.
- Taking a snapshot at a watermark and replaying events after the watermark.
- Using transactions or atomic snapshot-plus-watch APIs.
- Re-reading version after subscribing and reconciling if a gap is detected.

Never assume "read snapshot then subscribe" is enough to avoid missing updates.

## 22. File watchers and event overflow

File watchers typically report file or directory changes. Rapid edits can coalesce; notification queues can overflow; some APIs simply report that a directory needs rescanning.

For example, on Linux, `inotify` can emit an overflow notice (`IN_Q_OVERFLOW`) when its queue cannot retain all events. Upon overflow, the application cannot reconstruct full history from remaining notifications alone; it must rescan the filesystem or reconcile state from an authoritative source.

~~~mermaid
flowchart TD
    F["Multiple file changes"]
    F --> Q["Watcher event queue"]
    Q --> O{"Queue overflow?"}
    O -->|"No"| E["Process events"]
    O -->|"Yes"| R["Mark state uncertain"]
    R --> S["Rescan directory / reconcile"]
    S --> V["Update new snapshot"]
~~~

File watcher events can also reflect low-level filesystem operations rather than a single business action. One file save can generate create, write, rename, or metadata change events depending on the editor and filesystem.

Consequently, consumers should often debounce/coalesce events per path and re-read current file state when the goal is syncing the latest contents.

## 23. Timers, schedulers, and tick coalescing

Timers can emit periodic notifications, yet if the consumer stays busy across multiple periods, the runtime may coalesce ticks or only indicate the deadline passed. Not every timer API guarantees running the callback once per missed period.

Distinguish:

- **Fixed-rate:** schedule anchored to periodic timestamps.
- **Fixed-delay:** waits a fixed interval after previous processing finishes before scheduling next run.
- **One-shot timer:** fires once at or after a deadline.
- **Coalesced timer:** lets the system merge nearby wake-ups to reduce overhead.
- **Missed tick policy:** skip ticks, catch up, report missed count, or reschedule.

If a timer refreshes UI, latest-wins or coalescing can fit. If a timer represents recurring billing or business deadlines, do not rely on callback execution counts; persist deadlines/periods and compute due periods from durable state.

## 24. Interrupt moderation and device-layer event batching

Some devices and drivers batch notifications to reduce how often the CPU handles interrupts. A NIC may raise an interrupt after receiving a group of packets or after a time interval instead of interrupting on every packet.

This reduces interrupt overhead, though it can raise latency for the first packet in a batch. Drivers typically read multiple descriptors from a ring buffer following a single notification.

Similar patterns appear in:

- Disk I/O completion batching.
- GPU command completions.
- Timer coalescing.
- Batch dequeuing from message queues.
- Polling combined with notifications.

Notifications signal that work exists in the ring/queue; actual item counts must be read from the underlying data structure. Never equate interrupt counts with packet counts.

## 25. Choosing coalescing policies per business requirement

Before coalescing, ask:

1. Does the consumer need every occurrence or only final state?
2. Can aggregates be recomputed from data sources?
3. Do events trigger distinct side effects such as billing, emails, or audit records?
4. Must actors, timestamps, ordering, or causality be preserved?
5. Can events be dropped under overload?
6. If a notification is lost, does a state/log source allow reconciliation?
7. Does coalescing alter invariants or business outcomes?

Examples:

| Data type | Potentially suitable policy | Reason |
| --- | --- | --- |
| Mouse movement | Latest wins | Consumer usually needs latest position. |
| Window resize | Coalesce/debounce | Only final layout dimensions after burst matter. |
| File change notification | Set union + rescan | Need affected paths; contents read from filesystem. |
| Telemetry samples | Sampling/aggregation | Partial loss of granularity is acceptable. |
| Payment event | Durable record + deduplication | Every occurrence carries business meaning. |
| Audit/security event | Durable queue/log, overflow alert | Records must never be silently dropped. |
| Socket readiness | Coalesce + drain I/O | Notification reports condition; data lives in socket buffer. |
| Timer for business deadline | Persist deadline + reconcile | Callbacks can run late or coalesce. |

## 26. Diagnosing lost, coalesced, or reordered events

| Symptom | Possible cause | What to inspect |
| --- | --- | --- |
| Only one signal received despite multiple sends | Standard signal coalescing or pending state | Signal type, pending state, sending API |
| Event queue reports overflow | Producer outpaces consumer or capacity too small | Queue depth, drop counter, consumer rate |
| Only final state observed | Latest-wins/debounce/coalescing | Coalescer policy and event source |
| Socket readable without one event per packet | Readiness notification is not a packet record | Byte count, socket buffer, drain logic |
| Handlers complete out of order | Multiple workers running concurrently | Start/commit order, partitioning/key |
| Consumer missed changes after snapshot | Gap between snapshot and subscribe | Version, offset, subscribe handshake |
| Fewer timer callbacks than periods | Missed-tick/coalescing policy | Timer API, scheduler delay, deadlines |
| File watcher omits operations | Event coalescing or queue overflow | Overflow flag, rescan/reconcile |
| Event processed twice | Redelivery/retry or lost ACK | Event ID, attempt, dedup transaction |
| Consumer sleeps despite data in queue | Lost wake-up or broken wait protocol | Predicate, mutex, wait/notify sequence |

Useful metrics include produced count, enqueued count, dropped/coalesced count, queue depth, oldest event age, delivered count, processed count, duplicate count, sequence gaps, handler duration, and commit offset.

## 27. Event delivery design workflow

1. Identify event sources and which occurrences carry business meaning.
2. Separate event records from wake-up notifications.
3. Choose an authoritative state/log source for reconciliation.
4. Determine which events may coalesce, drop, or sample.
5. Pick queue capacity and overflow policies.
6. Specify backpressure and limits on in-flight work.
7. Define required ordering: per producer, per key, per partition, or total.
8. Use event IDs, sequences/versions, and correlation IDs where needed.
9. Choose delivery semantics and acknowledgment points.
10. Design deduplication/idempotency aligned with transaction boundaries.
11. Handle snapshot-plus-subscribe without gaps.
12. Define retry, replay, retention, and post-overflow recovery.
13. Test bursts, slow consumers, crashes, duplicates, and reordering.
14. Monitor queues, drops, gaps, age, and processing latency in production.

## 28. Common misconceptions to avoid

**"Each notification corresponds to one event."** No. A notification may only be a wake-up or may have coalesced multiple occurrences.

**"Receiving no notification means nothing changed."** No. Queues can overflow, signals can stay pending/coalesced, or consumers can miss wake-ups.

**"Coalescing always loses data."** Not necessarily. If consumers need only final state and an authoritative state source exists, coalescing retains all needed information.

**"A FIFO queue guarantees FIFO handler completion."** No. Parallel workers can finish or commit out of order.

**"Timestamps definitively establish causal order."** No. Clocks can skew; timestamps are time data, not proof of causality.

**"Condition variables save notifications for future waiters."** No. `notify` is generally not a stored token; protect predicates and wait protocols.

**"Standard signals can serve as event counters."** No. Multiple pending signals of the same type can coalesce.

**"Real-time signal queues are unbounded."** No. Queues and system resources remain bounded.

**"Edge-triggered notifications will notify again if unread data remains."** Never assume this. Consumers generally must drain until would-block per the API contract.

**"Exactly-once delivery solves all duplicate side effects."** No. Guarantees have scope; external side effects still need idempotency or coordinated protocols.

**"Increasing queue capacity solves sustained overload."** No. If producers persistently outpace consumers, larger queues merely delay overflow while inflating latency/memory.

## 29. Takeaways

**Lost events**, **coalescing**, and **reordering** can happen at any layer from hardware, OS, runtime, and queues to distributed systems. Determine whether a notification is an event record or merely a reminder to check state.

Remember:

1. **Notifications are not always records:** readiness, signals, and wake-ups may only report a changed condition.
2. **Coalescing takes many forms:** latest-wins, count, union, debounce, and sampling preserve different information.
3. **Queues can overflow:** establish backpressure, drop/reject policies, durable logs, or reconciliation paths.
4. **Ordering is scoped:** occurrence, enqueue, delivery, start, completion, and commit orders differ.
5. **Use IDs and sequences:** detect duplicates, gaps, and stale events; do not rely solely on timestamps.
6. **Protect wait protocols:** avoid lost wake-ups with proper predicates and synchronization primitives.
7. **Provide recovery paths:** replay, rescan, snapshot reconciliation, and idempotency restore correctness when notifications are incomplete.

A reliable system does not rely on assuming every notification arrives exactly once and in exact order. It explicitly specifies what may coalesce or drop, persists critical events in durable sources, detects gaps, and recovers state under a verifiable protocol. These principles apply to program and software runtimes in general, independent of programming language.
