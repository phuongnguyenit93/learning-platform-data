# Synchronous Events with Operations vs. Notifications Arriving at Any Time

## 1. Two timings when a program can receive a notification

A runtime frequently needs to react to things happening while a program is executing work: an operation finishes, data becomes ready, a timer expires, a connection closes, a device raises a signal, or another component changes state. Some notifications are processed immediately within the current calling flow; others are delivered to the program at a time independent of the currently running operation.

A **synchronous event** is typically emitted and handled directly within the execution flow of the operation that triggered it. For example, an `emit` function invokes handlers directly before returning; updating an object invokes observer callbacks immediately on the current call stack.

An **asynchronous notification** is delivered to the program later, via an event queue, event loop, worker thread, signal delivery, or OS callback mechanism. It may arrive while the program is doing unrelated work, and handling time does not necessarily match occurrence time.

This lesson belongs to the **Signals and Events** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring runtimes for programs and software in general, independent of programming language. The focus is distinguishing synchronous handling from notifications arriving at any time, understanding execution context, reentrancy, event queues, delivery ordering, and safe handler design.

| Term | Meaning |
|---|---|
| **Event** | Representation of something that happened or a state needing attention |
| **Notification** | Mechanism informing another component of an event/state |
| **Synchronous dispatch** | Invoking handlers immediately on the event-emitting flow/call stack |
| **Asynchronous delivery** | Sending a notification to be handled at another time or execution context |
| **Signal** | Notification signal; exact meaning depends on runtime, OS, or framework |
| **Event loop** | Loop that pulls events from sources/queues and dispatches handlers |
| **Event queue** | Queue storing notifications awaiting processing |
| **Reentrancy** | A component being invoked again before a prior invocation finishes |
| **Execution context** | Thread, task, callback, or environment in which a handler actually runs |
| **Delivery semantics** | Rules governing loss, duplication, coalescing, ordering, and acknowledgment of notifications |

**Synchronous/asynchronous here refers to dispatch timing and relationship to the caller flow.** It does not equate to having or not having another thread. An asynchronous callback can run on the same thread on a later turn of the event loop; a synchronous event can be emitted from any thread with its handler running immediately on that same thread.

## 2. Synchronous events: handlers run during the emitting operation

### 2.1. Direct invocation model

In synchronous dispatch, the emitting component invokes each handler directly at the emission site:

~~~text
perform_operation():
    update_state()
    emit("state_changed")
    continue_operation()

emit(event):
    for handler in subscribers:
        handler(event)
~~~

General execution sequence:

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant O as Operation
    participant H as Handler
    C->>O: perform_operation()
    O->>O: update_state()
    O->>H: emit(event)
    H->>H: handle immediately on call stack
    H-->>O: handler returns
    O->>O: continue_operation()
    O-->>C: return
~~~

When `perform_operation()` returns, all synchronous handlers have finished executing per the dispatcher's contract. This creates a clear temporal relationship, is easy to follow, and is convenient when handlers participate in the operation's outcome.

### 2.2. Synchronous observer example

An object can emit an event after a value changes:

~~~text
set_temperature(value):
    old = temperature
    temperature = value
    emit_sync(TemperatureChanged(old, value))
    return
~~~

The observer is invoked directly inside `set_temperature`. If the observer updates UI state, writes an audit record, or checks an invariant, its effect completes before the setter returns.

### 2.3. Advantages

- Easy-to-follow order: operation emits, handler runs, then caller continues.
- No queue or event loop needed for dispatch.
- Can return handler results or propagate errors directly to the caller per contract.
- Easy to unit test because handler calls happen immediately.
- Fits hooks, validation, internal observers, and lifecycle callbacks that must run within the same operation.

### 2.4. Costs and risks

- Slow handlers lengthen the emitting operation.
- Handlers can call back into the object emitting the event.
- Handlers can modify the subscriber list while the dispatcher is iterating over it.
- Exceptions/errors from handlers can propagate back to the caller if the API allows.
- A handler blocking on I/O or a lock can stall the entire call stack.

Synchronous dispatch simplifies sequencing, but the caller absorbs the full latency and side effects of handlers.

## 3. Asynchronous notifications: events processed later

### 3.1. Queue then dispatch

In asynchronous delivery, the event source creates a notification and places it into a queue or submits it to a scheduler. The handler runs once the consumer/event loop retrieves the notification:

~~~text
perform_operation():
    update_state()
    post(event)
    continue_operation()
    return

event_loop:
    while running:
        event = queue.take()
        dispatch(event)
~~~

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Event queue
    participant L as Event loop
    participant H as Handler
    P->>P: update state
    P->>Q: post(event)
    P->>P: continue work
    P-->>P: return
    L->>Q: dequeue(event)
    Q-->>L: event
    L->>H: dispatch(event)
    H->>H: handle later
~~~

Calling `post` usually only confirms the notification was accepted into the queue or scheduler per the API. It does not mean the handler has finished running.

### 3.2. "At any time" is bounded by execution context

Notifications can arise at any time relative to business logic, yet handlers typically run only at points permitted by the runtime:

- Event loop pulls an event on its next iteration.
- Worker thread picks up an item when a slot is free.
- Runtime dispatches a callback after an I/O operation completes.
- OS delivers a signal to a chosen thread per system rules.
- Interrupt handler runs in interrupt context, while heavy work is deferred.

Therefore, "arriving at any time" does not mean any callback can cut in between arbitrary instructions. The runtime, scheduler, OS, and protocol dictate where notifications are received and where handlers execute.

### 3.3. Advantages

- Callers do not wait for handlers to finish.
- Producers and consumers can be decoupled.
- Events can be batched, prioritized, rate-limited, or distributed across multiple workers.
- Suits I/O completions, timers, UI events, message queues, and telemetry.
- Handlers can run on appropriate threads/tasks instead of holding the producer's call stack.

### 3.4. Costs and risks

- Latency exists between emission and processing.
- Events may be lost, duplicated, coalesced, or processed out of order depending on the queue/protocol.
- Shared state may change before the handler runs.
- Queue capacity, backpressure, and shutdown must be managed.
- Handler errors cannot automatically propagate back to the caller that emitted the event.

## 4. Comparing synchronous events and asynchronous notifications

| Criterion | Synchronous dispatch | Asynchronous delivery |
|---|---|---|
| When handler runs | Immediately on emitting call stack | Later via queue/scheduler/runtime |
| Caller return | Usually after handlers finish | Usually without waiting for handlers |
| Execution context | Usually the event-emitting thread | May be same thread on a later turn or another thread |
| Caller latency | Includes handler execution time | Primarily enqueue/post cost |
| Error propagation | Can return/propagate errors directly | Needs dedicated error channel, logging, or callback |
| Ordering | Order of handler calls in dispatcher | Depends on queue, source, and scheduling policy |
| Reentrancy | Easily occurs directly on call stack | Still possible if handlers post/dispatch nestedly |
| Backpressure | Caller slows down directly | Needs bounded queues or flow control |
| Best suited for | Hooks, validation, internal observers | Timers, I/O, UI, signals, messages, and background work |

One cannot conclude that synchronous is always faster or asynchronous always scales better. Synchronous avoids queue overhead while blocking the caller; asynchronous decouples time while adding queuing, scheduling, and lifetime management.

## 5. Events, signals, and state: a notification is not state

### 5.1. Events describe what happened

Examples:

- `FileReady`: file data is ready.
- `ConnectionClosed`: the connection closed.
- `TimerExpired`: the timer expired.
- `ConfigurationChanged`: the configuration just changed.

Events usually carry information about a single occurrence, such as a timestamp, source ID, version, or payload.

### 5.2. State describes what is currently true

Examples:

- `connection.is_open == false`.
- `queue.size == 0`.
- `service.is_shutting_down == true`.
- `cache.version == 42`.

A `ConnectionClosed` notification might be missed or delayed; the state `is_open == false` still describes the current reality when read with proper synchronization.

### 5.3. Edge-triggered and level-triggered

There are two common mental models:

- **Edge-triggered:** notifies of a state transition, e.g., "the queue just transitioned from empty to non-empty."
- **Level-triggered:** the notification or condition remains true while the state persists, e.g., "the queue is currently non-empty."

If a consumer processes only one item after an edge notification without re-checking the queue, remaining items may be left behind if no new edge occurs. With level-triggered, the consumer can keep getting notified as long as the condition holds. Exact semantics depend on the event/notification API.

### 5.4. Notifications should not be the sole source of truth

If missing a notification would lose critical state, persist state or durable events in an appropriate store. The handler receives the notification and re-reads state/version to verify what is currently true. This reduces bugs from delayed, duplicated, or coalesced notifications.

## 6. Synchronous callbacks can cause reentrancy

### 6.1. How reentrancy happens

A synchronous handler can call back into the object emitting the event:

~~~text
object.update():
    state = UPDATING
    emit_sync("changing")
    state = UPDATED

handler("changing"):
    object.update()   // nested call into an in-progress operation
~~~

The object may be re-entered while its state is only partially updated. If invariants are temporarily broken, the nested call may observe incomplete data or trigger infinite recursion.

### 6.2. Reentrancy does not require multiple threads

Even a single thread can re-enter through nested callbacks, event handlers, destructors/finalizers, hooks, or nested message dispatch. Thus, mutexes alone do not solve all reentrancy issues; the same thread can re-invoke logic before the prior operation finishes.

### 6.3. Design techniques to reduce risk

- Restore state to valid invariants before emitting events.
- Do not invoke external handlers while an object is in a half-updated state.
- Use state machines with explicit transitional states.
- Defer dispatch until after the operation completes if semantics permit.
- Prevent or detect reentrant calls in unsafe sections.
- Snapshot the subscriber list or define subscribe/unsubscribe rules during dispatch.

## 7. Asynchronous delivery does not eliminate reentrancy

Event queues usually isolate handlers from the current call stack, yet reentrancy can still occur:

- A handler emits another event and the event loop dispatches it nestedly right away.
- The framework allows nested event loops or modal loops.
- Synchronous callbacks are invoked from an asynchronous handler.
- A worker processes event A and calls code that causes event B to dispatch immediately in the same context.

A typical event loop can avoid nested dispatch by processing new events only after the current handler returns. However, not every framework guarantees this. Check the contract regarding nested dispatch, microtasks/macrotasks, or callback scheduling.

## 8. Execution context: where does the handler run?

A notification may be emitted from one context while the handler runs in another. Knowing this is critical for determining state access, thread affinity, and blocking constraints.

| Notification source | Common handling context | Considerations |
|---|---|---|
| Synchronous observer | Emitting thread | Handler holds call stack and can lengthen operation |
| Event loop callback | Thread owning the event loop | Long handlers can block other events |
| Worker queue | A worker in the pool | Completion order across workers may differ from enqueue order |
| I/O completion | Event loop or completion worker | Must understand buffer/handle lifetime |
| UI event | UI/main thread | Long handlers make the UI unresponsive |
| OS signal | Thread chosen by OS per signal mask/rules | Handler has strict limits on safe operations |
| Hardware interrupt | Interrupt context | Inappropriate context for heavy processing or blocking |

### 8.1. Thread affinity

Some objects may only be accessed from one specific thread, such as UI objects bound to the main thread. An event may arrive from a worker thread, requiring the handler to marshal/post back to the UI event loop before touching those objects.

### 8.2. Shared state

If a handler runs on a different thread, shared state needs proper synchronization: mutexes, atomics, message passing, or ownership transfer. Being "invoked by an event" does not automatically make data thread-safe.

### 8.3. Do not block the event loop

If a handler on an event-loop thread performs blocking I/O or heavy computation, the event loop cannot process subsequent events on that thread. Offload heavy work to a worker pool and post results back to the event loop.

## 9. Event queues and event loops

### 9.1. Role of the queue

An event queue holds emitted notifications awaiting processing. It decouples when a producer creates an event from when a consumer dispatches it:

~~~mermaid
flowchart LR
    A["Timer / I/O / Producer"] --> Q["Event queue"]
    B["External notification"] --> Q
    C["Application event"] --> Q
    Q --> L["Event loop"]
    L --> H1["Handler A"]
    L --> H2["Handler B"]
~~~

Queues can be FIFO, priority-based, partitioned, or separated into multiple queues for different event types. Do not assume events across all sources share a global order.

### 9.2. Event loop

An event loop typically repeats:

1. Wait for an event or completion.
2. Retrieve an eligible event.
3. Dispatch the handler.
4. Process timers, I/O completions, or task continuations.
5. Continue the loop.

An event loop can use one thread or multiple threads. With a single-threaded loop, long handlers block other events; with a multithreaded loop, concurrency and ordering must be handled.

### 9.3. Full queues

If producers outpace the event loop, the queue grows. The runtime needs a policy:

- Bound capacity and apply backpressure.
- Reject new events.
- Drop non-critical events.
- Coalesce multiple events of the same type.
- Prioritize critical events.
- Offload part of the work to a worker pool.

Unbounded queues can cause memory growth and make old events stale before they are processed.

## 10. Ordering, duplicates, coalescing, and lost notifications

### 10.1. Ordering

A FIFO queue can preserve enqueue order within the same queue. However, if multiple producers enqueue concurrently, the order between them depends on the synchronization point. If multiple workers process in parallel, completion order may differ from enqueue order.

If business logic requires per-entity/per-key ordering, partition queues by key or serialize events for the same entity.

### 10.2. Duplicate delivery

A notification may be delivered again due to retries, reconnects, or broker redelivery. Handlers should determine whether events can be processed idempotently or require event IDs/deduplication.

### 10.3. Coalescing

Some events can be coalesced—for example, consecutive `window_resized` notifications only need the latest dimensions processed. Conversely, events like `payment_received` or `increment_counter` cannot be arbitrarily coalesced if each occurrence carries distinct meaning.

### 10.4. Lost notifications

In-memory event queues can lose events if a process crashes. Stateless signals can occur before a listener registers. If events are critical, persist state/version, use durable queues, or support replay protocols.

### 10.5. Delivery semantics

| Semantics | Meaning |
|---|---|
| **At-most-once** | No redelivery; events may be lost |
| **At-least-once** | Retried to improve delivery; duplicates possible |
| **Coalesced/latest-state** | Multiple updates collapsed into the latest state |
| **Durable/replayable** | Events stored so consumers can re-read by retention/offset |

These are semantics of the dispatch/broker system, not default properties of every event API.

## 11. OS signals and ordinary callbacks

The word "signal" is used at multiple layers. Framework signals must be distinguished from OS-provided signals.

### 11.1. OS signals

On Unix-like systems, a signal is a notification mechanism sent to a process or thread for an event such as a stop request, a detected hardware fault, or a child process state change. Signals can be sent from another process, the kernel, or the process itself.

Signal delivery has specific rules regarding masks, dispositions, target threads, and when the kernel transfers control to a signal handler. It is unlike an ordinary event-loop callback.

### 11.2. Signal handlers have strict limits

Signal handlers can run at unexpected times relative to program flow. In POSIX, only a specified set of operations is async-signal-safe. Do not arbitrarily call:

- Memory allocation or heap operations.
- Complex logging or stdio using internal locks.
- Mutexes, condition variables, or non-async-signal-safe APIs.
- Code that could re-enter a library interrupted mid-operation.

Handlers should generally do very little: set a platform-safe flag, write to a self-pipe/`eventfd` if supported, or wake the event loop via a dedicated mechanism. Heavy work is deferred to a normal context.

### 11.3. Not every notification is an OS signal

Framework callbacks, GUI events, message broker events, I/O completions, and hardware interrupts have different semantics. Just because an API names something `signal` or `event` does not mean it obeys POSIX signal rules.

## 12. Hardware interrupts and deferred work

Devices can raise interrupts to inform the CPU that a hardware event occurred, such as incoming network data or I/O completion. Interrupt handlers run in a special context, usually needing to finish quickly and avoid blocking operations.

The kernel can defer remaining work to a bottom half, tasklet, work queue, or thread depending on the OS. Conceptual model:

~~~mermaid
flowchart TD
    A["Device raises interrupt"] --> B["Interrupt handler"]
    B --> C["Acknowledge / capture minimal state"]
    C --> D["Schedule deferred work"]
    D --> E["Worker / kernel thread"]
    E --> F["Complete heavier processing"]
    F --> G["Notify application if needed"]
~~~

This mirrors the asynchronous notification idea: perform minimal work in sensitive contexts, then move heavy work to an appropriate context. However, interrupts are hardware/kernel mechanisms, not ordinary application event callbacks.

## 13. Synchronous events with operations and delayed notifications

An operation may emit a synchronous event to report that state changed while also posting an asynchronous notification for other components:

~~~text
update_configuration(new_value):
    validate(new_value)
    lock(config_mutex)
    config = new_value
    version += 1
    unlock(config_mutex)

    emit_sync("configuration_committed", version)
    post_async("configuration_changed", version)
~~~

The two notifications serve different purposes:

- Synchronous event for internal observers that must run before the operation returns.
- Asynchronous notification for cache refresh, telemetry, or external components that need not hold the caller's call stack.

If both represent a single state transition, define ordering and semantics. Avoid having two handlers mutate the same state via two unsynchronized paths without versioning or idempotency rules.

### 13.1. Version numbers help detect stale events

If asynchronous events can arrive late or out of order, attach version/sequence numbers to state transitions. Consumers only apply events newer than their already-processed version, or detect gaps to re-read state.

### 13.2. Do not rely on notifications instead of state queries

Notifications may simply be reminders to "re-check." By the time the handler runs, state may have changed further. If current state is needed, read state with synchronization; if every transition is needed, use an event log/queue with matching delivery semantics.

## 14. Registration, unregistration, and handler lifetime

### 14.1. Subscription lifecycle

A listener typically has this lifecycle:

1. Register handler.
2. Receive events.
3. Optionally pause or modify subscription.
4. Unsubscribe.
5. Free objects/closures referenced by the handler.

If the publisher retains a reference to a handler after the object is destroyed, subsequent events may access invalid memory or keep objects alive longer than intended.

### 14.2. Unsubscribing during dispatch

A handler may unsubscribe itself or cancel another listener while the dispatcher is iterating over the subscriber list. The API must define:

- Is the subscriber list snapshotted before dispatch or iterated live?
- Does unsubscription take effect immediately or on the next event?
- Does a selected handler still run if unsubscribed mid-dispatch?
- Can a newly registered listener receive the current event?

Without a clear contract, iterator invalidation, skipped listeners, or calls to expired handlers can occur.

### 14.3. Weak references and subscription tokens

Some frameworks use weak references so publishers do not keep listeners alive indefinitely; others return subscription tokens so callers explicitly dispose/unsubscribe. Choose a clear ownership model and ensure unsubscription occurs before releasing state accessed by the handler.

### 14.4. Pending asynchronous events

Canceling a subscription does not necessarily purge events already sitting in a queue. If the handler is no longer valid, the dispatcher must check tokens/generations or lifetime on dequeue. For critical events, determine whether unsubscribing cancels pending deliveries or only blocks new events.

## 15. Cancellation and shutdown

An event system must shut down cleanly:

- Prevent producers from creating new events.
- Mark state as shutting down.
- Wake waiting event loops/workers.
- Choose between draining pending events or dropping them per policy.
- Cancel subscriptions or prevent new handlers from starting.
- Wait for running handlers to finish if needed.
- Free queues, timers, handles, and callback state once no consumers remain.

### 15.1. Drain or discard?

**Drain** processes all waiting events before stopping. It fits critical work that must finish, though shutdown can take longer if queues are large or handlers stall.

**Discard** drops unprocessed events and stops quickly. It is only appropriate when events can be reconstructed from other state or are non-critical.

### 15.2. Race between shutdown and posting

Producers may post events at the same time consumers start shutting down. Synchronize state and queue access to determine whether an event is accepted before shutdown or rejected after shutdown. Checking a shutdown flag and enqueuing as two separate steps can let events slip into the queue after consumers have exited.

### 15.3. In-flight handlers

Shutdown may wait for current handlers, request cooperative cancellation, or let handlers finish after other resources close. The last option is dangerous if handlers still access freed resources. Define shutdown order and dependency ownership clearly.

## 16. Errors and exceptions in handlers

### 16.1. Synchronous handlers

In synchronous dispatch, an API may:

- Let exceptions propagate back to the caller.
- Catch errors, log them, and continue to the next handler.
- Stop dispatch immediately at the failing handler.
- Return a list of results/errors to the caller.

Semantics must be clear because a failing handler can fail the emitting operation even after state was already updated.

### 16.2. Asynchronous handlers

In asynchronous delivery, the caller has usually already returned before the handler runs. Errors must go through error callbacks, failed tasks, dead-letter queues, logging, or telemetry. Without an error channel, exceptions may be swallowed or surface in hard-to-observe places.

### 16.3. Retrying handlers

Retrying is only safe if handlers are idempotent or deduplication exists. If a handler sends emails, charges money, or creates external resources and fails before ACK, retrying can repeat side effects. Use transactions/outbox/idempotency keys depending on business needs.

## 17. Timers and time-based notifications

Timers are a common event source:

- One-shot timers fire once after a deadline.
- Periodic timers fire at intervals.
- Timeouts report an operation waited too long.
- Watchdogs report a process is not progressing as expected.

When a timer is handled can lag behind the deadline due to scheduling, busy event loops, or system overload. Timer events generally mean "the deadline has arrived or passed," rather than guaranteeing the handler starts at that exact instant.

### 17.1. Fixed-rate and fixed-delay

- **Fixed-rate:** scheduled times are based on periodic timestamps; if handlers are slow, events may pile up or be skipped depending on the API.
- **Fixed-delay:** the next occurrence is scheduled after the previous execution completes plus the delay.

The two produce different behavior when handlers take longer than the period. Choose according to workload semantics.

### 17.2. Coalescing timer events

If the event loop is busy, multiple ticks can be coalesced into a single "timer overdue" notification instead of firing every tick. This works for UI refreshes or checking current state, but not if each tick represents a business unit that must be counted accurately.

## 18. Example: I/O completion and event loop

An asynchronous runtime can submit a file or socket read request and continue other work. When I/O finishes, the OS/runtime posts a completion event:

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime
    participant OS as OS I/O subsystem
    participant L as Event loop
    A->>R: start_async_read()
    R->>OS: submit I/O request
    R-->>A: return pending task
    A->>A: do other work
    OS-->>R: I/O completion
    R->>L: enqueue completion event
    L->>A: resume continuation/handler
    A->>A: process data
~~~

The completion event signals that I/O reached an API-defined milestone. The caller must still check actual byte count, EOF, errors, and buffer lifetime. One completion does not necessarily mean a complete protocol message was received if reading a byte stream.

## 19. Measuring and diagnosing event systems

| Metric | Meaning |
|---|---|
| **Events produced** | Number of events emitted |
| **Events enqueued/delivered** | Number of events accepted by queue and dispatched |
| **Queue depth** | Number of waiting events |
| **Queue age** | How long the oldest event has been waiting |
| **Dispatch latency** | Time from emission to handler start |
| **Handler duration** | Execution duration of handlers |
| **Dropped/coalesced count** | Number of events dropped or merged |
| **Duplicate count** | Number of events delivered repeatedly |
| **Handler failures** | Errors inside callbacks/handlers |
| **Reentrant invocation count** | Number of times a handler/object was invoked nestedly |
| **Shutdown drain time** | Time taken to finish remaining events during shutdown |

### 19.1. Diagnostic signs

- Event queue grows continuously: producers outpace consumers or handlers are too slow.
- Events emit on time yet handlers run late: busy event loop or worker pool lacks capacity.
- UI unresponsive: synchronous handlers or handlers on the UI thread run too long.
- Handler runs twice: retries/redelivery or duplicate subscription registration.
- Event processed on wrong thread: missing marshaling back to thread with affinity.
- Random crash after unsubscribing: pending event invokes an expired handler.
- Newer state overwritten by stale event: missing version/sequence checks.

### 19.2. Tracing event lifecycles

For critical events, attach an event ID and record milestones:

1. Event created.
2. Event enqueued.
3. Event dequeued.
4. Handler started.
5. Handler completed or failed.
6. ACK/retry/discard.

Do not log sensitive payloads. Log source ID, event type, version, timestamp, and correlation ID to trace the flow.

## 20. Choosing synchronous vs. asynchronous dispatch

| Need | Consideration |
|---|---|
| Caller needs handler result immediately | Synchronous dispatch or explicit result-returning API |
| Very short, internal handler | Synchronous may be simpler |
| Handler does I/O or long work | Asynchronous queue/worker |
| Must preserve thread affinity | Post to the event loop/thread owning the object |
| Events can arrive in bursts | Bounded queue, coalescing, or backpressure |
| Every event must be persisted and replayed | Durable event log/broker |
| Notification can come from OS/interrupt | Defer to a safe execution context |
| Need loose coupling between producer/consumer | Asynchronous message/event channel |

Do not mechanically turn every callback into async. Changing dispatch timing alters semantics: callers may no longer observe handler errors, state may change before handlers run, and completion order may differ.

## 21. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Synchronous means running on the main thread." | It means the handler runs immediately on the current call stack; the thread can be whichever thread emitted the event. |
| "Asynchronous always implies another thread." | An event loop can dispatch callbacks asynchronously on the same thread on a later iteration. |
| "Posting an event successfully means the handler ran." | Usually it only means the event was accepted into a queue/scheduler. |
| "A notification is the state." | A notification signals a change; state is the data describing what is currently true. |
| "Every event is delivered exactly once." | Events can be lost, duplicated, retried, or coalesced depending on delivery semantics. |
| "A FIFO queue guarantees completion order." | Multiple workers can finish in an order different from enqueue order. |
| "Async eliminates reentrancy." | Nested dispatch or nested callbacks can still create reentrancy. |
| "Synchronous callbacks are always safe because only one thread runs." | Reentrancy and temporary intermediate state can still cause bugs. |
| "OS signals are like framework event callbacks." | Signals have their own execution rules and async-signal-safe limits. |
| "Interrupt handlers can do everything normal threads do." | Interrupt context requires minimal work; heavy work is typically deferred. |
| "Unsubscribe means no callbacks remain pending." | Pending events may still hold references or dispatch per API contract. |
| "Timers run at the exact deadline." | Scheduler/event loop can delay execution. |
| "Notifications can replace state or durable logs." | Critical events need proper state/versioning or storage/replay. |

## 22. Mental model for synchronous events and anytime notifications

~~~text
                 EVENT OCCURS
                      |
              CHOOSE DISPATCH SEMANTICS
                  /         \
             SYNCHRONOUS   ASYNCHRONOUS
                 |             |
          CALL HANDLER      ENQUEUE / SIGNAL
                 |             |
          SAME CALL STACK   EVENT LOOP / WORKER
                 |             |
          HANDLER RETURNS   HANDLER RUNS LATER
                 |             |
          CALLER CONTINUES  CHECK STATE / VERSION
                  \           /
              ERROR / ORDER / LIFETIME
                      |
            SHUTDOWN / CANCEL / OBSERVE
~~~

Synchronous events dispatch immediately within the emitting operation, placing the handler on the call stack and directly affecting the caller's latency and outcome. Asynchronous notifications pass through queues, event loops, workers, or OS mechanisms; they may be handled after state has changed further and require rules for ordering, duplicates, cancellation, and lifetime.

When designing an event system, determine **who emits the notification, in what execution context the handler runs, whether the caller waits for the handler, whether the notification holds state or is merely a reminder, whether events can be lost/duplicated/coalesced, how state is protected, and how shutdown handles pending events**. Clearly separating when an event happens from when its handler runs prevents reentrancy, race conditions, out-of-order processing, and event loop stalls in software runtimes in general, independent of any specific programming language.
