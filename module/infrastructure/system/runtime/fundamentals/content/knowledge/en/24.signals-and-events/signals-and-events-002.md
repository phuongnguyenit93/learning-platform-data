# How Operating Systems Turn Certain Conditions into Process Notifications

## 1. From a system condition to a program notification

While a program is running, many conditions can arise outside the current instruction stream: a child process exits, a timer expires, network data arrives, a device reports an error, a user requests termination, or the operating system detects a situation requiring attention. A program needs a way to observe these conditions without constantly polling every source.

Operating systems provide several mechanisms to turn a condition into a notification that a process can observe:

- **Signal:** a meaningful notification delivered by the operating system to a process or thread, typically indicating an event such as a termination request, error, or state change.
- **Event notification:** a mechanism indicating that an object or source has changed state, or an operation has produced a result. A notification may be represented as a waitable state, a queue entry, or a completion record.
- **Waitable object:** a system object with state that a thread can wait on until a condition becomes true, such as an event, semaphore, timer, or process termination on supported platforms.

These mechanisms help programs react to their environment, coordinate threads, and manage process lifecycles. However, a notification does not always carry the full data of the event; sometimes it merely indicates that the program should inspect the actual state.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the mechanisms and services supporting the execution of **programs and software in general**, independent of any specific programming language. This lesson explains how the operating system generates, retains, delivers, and consumes signals/events at the process and runtime levels; specific examples may vary across platforms.

### Learning objectives

After this lesson, learners can:

1. Distinguish condition, event, signal, and event notification.
2. Describe the lifecycle from when a condition arises to when the process handles the notification.
3. Explain signal pending state, signal mask, delivery, and signal handler constraints.
4. Distinguish state-based notifications from queue-record notifications.
5. Identify lost wakeups, event coalescing, queue overflow, and race conditions.
6. Integrate OS notifications with an event loop and process lifecycle.
7. Design safe handling for shutdown, timers, child processes, and I/O events.

## 2. What are condition, event, and notification?

These three terms are often used closely together, yet they describe three distinct aspects:

- **Condition:** a fact or state in the system, such as a socket having data, a timer having expired, or a child process having exited.
- **Event:** the occurrence of a condition or a state transition at a point in time, such as a packet arriving or a process exiting.
- **Notification:** the mechanism that informs another component that an event occurred or a condition needs inspection.

For example, when a child process exits:

1. The kernel records the child process's exit status.
2. The system makes the condition "there is a child process whose status needs to be collected" true.
3. A notification mechanism may wake the parent process or mark a signal as pending.
4. The parent process runs and calls the appropriate API to retrieve the exit status.

The signal in this example is the notification; the actual exit status is still retrieved via process-management APIs. Do not assume the signal itself contains all information about the child process.

### 2.1. A notification is not necessarily data

A notification may simply say "there is work to check." For instance, a readiness event reports that a socket is readable; the application must still invoke the read operation and inspect the actual byte count. A signal reports that a process needs to handle a stop request; the application needs to transition into the appropriate shutdown state.

### 2.2. State can outlive the notification

Some mechanisms retain state until reset or consumed. For example, an event object may remain in the signaled state until reset. A signal may remain pending if delivery is not yet permitted. Conversely, a pulse-style notification or a queue record may only exist transiently.

Understanding whether a notification is a persistent state over a period of time or a transient event is crucial to avoid missing work.

## 3. General lifecycle of a notification

A system condition can pass through these conceptual steps:

~~~text
Condition arises
        |
        v
Kernel / OS records it
        |
        v
Create or update notification state
        |
        v
Mark pending / signal object / queue record
        |
        v
Wake up or allow process to receive notification
        |
        v
Runtime dispatches to handler / event loop / waiter
        |
        v
Application inspects state and processes
        |
        v
Consume / acknowledge / reset / rearm
~~~

This is a conceptual model. Not every API has a separate acknowledge step; some mechanisms auto-consume upon a successful wait, some require an explicit reset, and some simply read a record and continue waiting.

### 3.1. Condition and notification can be decoupled in time

A condition can arise while a process is running unrelated code. The kernel may record the condition immediately, but the process only handles the notification after the scheduler grants CPU time and the notification delivery mechanism permits it.

Therefore, the time an event occurs and the time a callback or handler runs usually differ.

### 3.2. Notifications can coalesce multiple occurrences

Some mechanisms only store the state "there is pending work to process." If a condition occurs multiple times before the application consumes the notification, the system may coalesce those occurrences into a single pending state. When exact counts or individual payloads are needed, a mechanism with an appropriate queue or counter must be used.

## 4. What is a signal?

A signal is an operating system notification mechanism. A signal typically has a standardized identifier or meaning and can be sent by the kernel, another process, or the running process itself.

Common scenarios:

- The user requests the process to stop or pause.
- A child process changes state.
- An error or special condition is detected.
- A timer generates a signal.
- Another process sends a control request.

### 4.1. Signals are not ordinary function calls

A signal can be delivered at a time not chosen by the program. Consequently, signal handlers must obey special constraints. They are unlike ordinary callbacks invoked by an event loop at a point actively coordinated by the application.

### 4.2. Signals do not necessarily carry arbitrary payloads

A basic signal typically carries an identifier and a conventional meaning. Some platforms have extended or real-time signals with additional data and queuing capability, but one should not assume all signals carry payloads or are queued individually.

### 4.3. Signals do not replace application protocols

Signals are suited for short control notifications, errors, or system states. They are not high-volume data channels, do not guarantee business acknowledgment, and do not replace IPC/message queues when payloads, ordering, or durable storage are required.

## 5. Signals are sent to processes or threads

Depending on the operating system, a signal can be directed at a process or at a specific thread. In the POSIX model:

- Some signals are process-directed; the kernel chooses an eligible thread for delivery according to masks and system rules.
- Some signals can be sent directly to a specific thread.
- Signal masks are managed per thread; blocked signals may remain pending.
- Signal disposition/handlers are shared at the process level in the POSIX model.

POSIX rules should not be applied verbatim to every operating system. Other platforms have their own models for signals, exceptions, console control, or event objects.

### 5.1. Signal mask

A signal mask specifies which signals are currently disallowed from being delivered to a thread. Blocking a signal does not necessarily discard it; the signal may become pending until unblocked or handled according to platform rules.

### 5.2. Pending signals

Pending describes a signal that has been generated but not yet delivered/consumed. A signal may be pending because it is blocked or because the process/thread has not reached a delivery point.

### 5.3. Multiple threads and signal recipients

In multithreaded programs, there should be a clear policy regarding which threads are allowed to receive which signals. If every thread can receive the same signal type, behavior can be hard to reason about. A common design is to block certain signals on worker threads and dedicate a specific thread to wait for/receive them, if the platform supports that model.

### 5.4. Do not assume process-directed signals always go to the main thread

In the POSIX model, a process-directed signal is typically delivered to a thread that does not block that signal, according to kernel selection rules. There is no simple guarantee that it always runs on the main thread. If an application needs centralized handling, masks and receiving mechanisms must be designed accordingly.

## 6. Signal disposition and handling

A signal can have a default action defined by the operating system. An application can typically:

- Keep the default action.
- Ignore the signal if the signal type permits.
- Register a handler to receive and react to it.
- Block the signal temporarily or on certain threads.

In the POSIX model, disposition is a process-level property. Special signals do not allow changing disposition or ignoring them in the usual way.

### 6.1. Default action

Depending on the signal, the default action may be terminating the process, stopping, continuing, or ignoring. Applications need to understand this behavior before implementing handlers or shutdown policies.

### 6.2. Ignoring signals

Ignoring may be appropriate for a signal unimportant to the application, but it can also discard opportunities for cleanup or error reaction. Certain signals cannot be ignored or blocked.

### 6.3. Handler

A handler is the code invoked by the system when a signal is delivered via the platform's mechanism. Handlers must be short, restrict their operations, and avoid calling APIs that are unsafe in an asynchronous context.

### 6.4. Synchronous handling instead of asynchronous handlers

Some environments allow threads to block signals and wait for them via synchronous APIs, or turn signals into an event source monitored by an event loop. This allows application logic to run at a more controlled dispatch point.

## 7. Why are signal handlers restricted?

A signal can interrupt a thread at an arbitrary time, including when the thread is mid-way through a library operation. If the handler calls a function using the same internal lock or modifying an incomplete structure, it can cause deadlock or state corruption.

In POSIX environments, only APIs designated as async-signal-safe may be safely called from a signal handler. Operations such as memory allocation, standard logging, complex string manipulation, or using mutexes are not implicitly safe.

### 7.1. What should a handler do?

A handler should typically only:

- Set a simple flag according to platform safety rules.
- Write a byte or small notification to a self-pipe/event channel if the API permits.
- Update minimal state using appropriate primitives guaranteed by documentation.
- Return quickly so the thread can resume operation.

### 7.2. Moving heavy work out of the handler

Common design pattern:

~~~text
Signal handler:
    set shutdownRequested
    notify event loop
    return

Event loop:
    observe shutdownRequested
    stop accepting new work
    drain active requests
    close resources
~~~

Cleanup, logging, and multi-component coordination are performed in the event loop or normal coordination thread, where application APIs can be called under standard contracts.

### 7.3. Do not perform complex shutdown inside a handler

Closing multiple sockets, flushing logs, freeing data structures, waiting for workers, and invoking callbacks inside a handler can cause deadlocks or inconsistent states. The handler should request shutdown; the actual shutdown procedure must run in a safe context.

## 8. Signals can be coalesced or queued

Not every signal is stored as an individual record for each occurrence.

### 8.1. Standard signals and coalescing

In the POSIX model, standard signals are typically not queued as separate entries of the same type when already pending. Multiple occurrences can coalesce into a single pending state. Therefore, a standard signal is not a reliable event counter.

For example, if a signal used to indicate "new data available" is sent multiple times before the handler runs, the handler may only learn that at least one notification is pending. The application must inspect the actual queue or data state to see how much work remains.

### 8.2. Real-time signals in POSIX

POSIX defines a group of real-time signals with different queuing rules from standard signals, capable of carrying accompanying data. However, queue capacity is bounded and their usage remains subject to configuration, permissions, and platform support. They should not be treated as an unbounded message queue.

### 8.3. When every event must be counted

If the business requirement is to never miss individual events, use a queue, counter, or IPC mechanism with the proper contract. A signal can be used to wake the process to indicate the queue has data, while payloads and event counts reside in the queue.

## 9. Event objects and waitable objects

Beyond signals, operating systems often provide waitable objects. A thread can wait until one or more objects transition to a signaled or completed state.

Conceptual examples:

- An event object set to the signaled state.
- A semaphore with an available resource count greater than 0.
- An expired timer.
- A process or thread exiting.
- An I/O completion queue containing results.

### 9.1. Manual-reset and auto-reset events

Some platforms provide event objects with two reset modes:

- **Manual-reset:** once signaled, the state persists until explicitly reset by a component. Multiple waiters may be woken up according to platform rules.
- **Auto-reset:** once a single waiter is released, the event automatically resets to the non-signaled state per API rules.

These two modes are not equivalent. Manual-reset suits states like "condition occurred, all waiters need to know"; auto-reset is typically used to wake one waiter for a single unit of signaling. However, event objects do not necessarily count consecutive sets.

### 9.2. Event objects vs. event queues

An event object typically represents a signaled/not-signaled state. If set multiple times before being reset, those sets may coalesce. An event queue stores distinct records, which may include event type, payload, sequence, or timestamp.

If you need to know exactly how many times each event occurred and with what data, a queue is usually better suited than a single event flag.

### 9.3. Waiting on multiple objects

Some APIs allow a thread to wait for any one of multiple objects or all objects. This helps coordinate timers, process handles, events, and I/O completions. One must understand limits on object counts, selection order when multiple objects are signaled simultaneously, and timeout handling.

## 10. State-based vs. pulse-based event notifications

An important distinction is whether a notification retains state or only signals a transition.

- **State-based/level notification:** as long as the condition remains true, the notification remains observable until the condition is handled or reset.
- **Edge/pulse notification:** the notification is tied to a single state transition; if the receiver does not observe it at the right moment, extra mechanisms are needed to avoid losing information.

For example, a "queue non-empty" flag can remain asserted until the queue is drained. A pulse indicating only the moment the queue transitioned from empty to non-empty may be insufficient if a receiver misses the pulse and fails to re-check the queue.

### 10.1. Level-triggered

As long as the condition remains true, the system continues reporting or the object remains signaled. This approach is often easier to use because the receiver can re-check the condition.

### 10.2. Edge-triggered

Only state transitions generate notifications according to API rules. The receiver needs to process sufficient data or maintain state itself to know whether unprocessed work remains.

### 10.3. Pulses do not replace state

A transient notification should not be the sole source of truth if the condition can persist longer. Typically, the notification wakes the waiter; the waiter then checks the real state under appropriate synchronization.

## 11. Lost wakeups and waiting correctly

A **lost wakeup** occurs when a thread misses a wakeup signal in the window between checking a condition and starting to wait. As a result, the condition is already true, yet the thread remains asleep.

Conceptually unsafe pattern:

~~~text
if queueIsEmpty():
    waitForNotification()
~~~

If the producer adds data and sends a notification right after the consumer sees the queue is empty but before the consumer actually begins waiting, the notification may no longer be recorded by the mechanism used.

### 11.1. Waiting with predicates and synchronization primitives

With a condition variable, the standard pattern is to hold a mutex, check the predicate in a loop, and use a wait operation that atomically releases the lock upon entering the wait per the API contract:

~~~text
lock(mutex)
while queueIsEmpty():
    condition.wait(mutex)
item = queue.pop()
unlock(mutex)
~~~

The producer updates the queue under the same synchronization protocol and then notifies the waiter. The consumer always re-checks the predicate after waking up because spurious wakeups can occur or another thread might have taken the item.

### 11.2. Notifications are reminders to check; predicates are the real condition

Do not assume a single wakeup always corresponds to a single item. The protected queue or state is the source of truth. The notification merely avoids continuous polling by the waiter.

### 11.3. Event flags and atomics

If using atomic flags or event objects, there must be a defined protocol ordering flag updates, queue insertions, wakeups, and resets. Setting a flag at the wrong time or resetting before draining can cause lost wakeups or leave data waiting with no waiter woken.

## 12. Common notification sources

Operating systems and runtimes can turn many kinds of conditions into notifications:

| Source | Reported condition | Typical application action |
| --- | --- | --- |
| **Control signal** | Request to stop, continue, or special state | Transition to shutdown handling or appropriate action |
| **Child process** | Child process exited or changed state | Collect exit status, release tracking state |
| **Timer** | Timer expired or periodic tick due | Check deadlines, execute due work |
| **Socket readiness** | Can attempt read/write or accept | Perform non-blocking I/O |
| **I/O completion** | Submitted operation has a result | Process byte count, status, or error |
| **Device event** | Device reports status or data | Read status, process buffer, or recover |
| **Process/thread handle** | Process or thread terminated | Collect results and clean up resources |
| **Application event** | A component published a change | Dispatch to subscribers or waiters |

Not every notification is a signal. Socket readiness and I/O completion typically have their own APIs; process handles can act as waitable objects; timers may emit events or complete a wait.

## 13. Signals and events in the process lifecycle

Processes must observe control requests and system states to terminate or continue properly.

### 13.1. Stop requests

A stop request may be delivered to a process via a signal, console control event, service control request, or platform equivalent. Applications should usually treat this as a request to initiate shutdown:

1. Stop accepting new work.
2. Mark state as stopping.
3. Allow in-flight work to finish within a bounded time.
4. Close connections and resources.
5. Record termination status.

### 13.2. Graceful shutdown and forced termination

Graceful shutdown gives the application a chance to clean up. Forced termination can stop the process without running full application cleanup. The operating system still reclaims many process-level resources upon exit, but unflushed application data, uncommitted transactions, or protocol close messages may be left incomplete.

### 13.3. Child processes

When a child process exits, the parent may receive a notification or wait on a process handle. The parent must then collect the exit status via the API. A notification does not necessarily reclaim all child process state automatically; if the parent fails to collect it per OS rules, process metadata or handles may be retained.

### 13.4. One signal does not necessarily mean one stop request

An application may receive multiple or repeated stop requests. Handlers and event loops should transition state idempotently: the first initiates shutdown, and subsequent ones do not start overlapping cleanup routines.

## 14. Integrating signals with an event loop

An event loop often wants to receive I/O, timers, completions, and control requests at a single dispatch point. Signals can be converted into an event source monitored by the loop, depending on the platform.

Common patterns:

- A dedicated thread blocks and waits for signals, then sends a message to the event loop.
- Using a self-pipe: the handler writes a small notification to a pipe, and the poller monitors the read end.
- Using a system API that turns signals into a waitable handle or event source.
- Translating control requests into internal events via a thread-safe queue.

### 14.1. Self-pipe pattern

General idea:

~~~text
Signal handler:
    write small notification to pipe
    return

Event loop:
    poll pipe read end
    receive notification
    process shutdown request
~~~

In POSIX environments, operations in the handler must be async-signal-safe; the pipe must be configured properly and full-pipe cases handled. Writes may fail if the buffer is full; thus, the pipe usually serves as a wakeup channel while a safe state flag remains the source of truth confirming the request exists.

### 14.2. Signal-waiting thread

A thread can block the relevant signals on all other threads and wait for signals synchronously. Upon receipt, it posts a normal event into the event loop's queue. This avoids executing complex logic inside an asynchronous handler.

### 14.3. Avoiding handling the same request twice

If a signal is both handled by a handler and read by another thread via a wait mechanism, mask and delivery settings can inadvertently create two competing handling paths. Only one clear receiving model should be chosen per signal group.

## 15. Event queues and message queues

When individual events must be preserved, an event queue is usually better suited than a single signal or event flag.

An event record may include:

- Event type.
- Origin/source.
- Object identifier.
- Payload or reference to payload.
- Sequence number.
- Timestamp or deadline.
- Processing status.

### 15.1. Queues preserve event counts

If a producer adds three records to a queue, the consumer can retrieve three distinct records in queue-defined order. This differs from a signaled flag that may only indicate "there is at least one item of work."

### 15.2. Queues also have bounds

A queue can become full. If the producer continues sending events, the system needs a policy:

- Block the producer within limits.
- Reject new events.
- Coalesce events of the same type if semantics allow.
- Drop events that can be reconstructed from current state.
- Persist events to durable storage if loss is unacceptable.

### 15.3. Backpressure

Backpressure informs the producer that the consumer cannot keep up and reduces generation rate. Do not use a signal as a substitute for an unbounded queue or assume the OS can hold every notification indefinitely.

### 15.4. Exactly-once does not happen automatically

An internal event queue may support delivery under a specific contract, but when events cross processes, machines, or durable systems, retries and crashes can create duplicates or ambiguous outcomes. Exactly-once at the business layer requires identifiers, deduplication, transactions, or acknowledgment protocols; it cannot rely solely on OS notifications.

## 16. Ordering, duplication, and reliability

Notifications may not guarantee global ordering across multiple sources. For example, a timer and an I/O completion may become ready simultaneously; dispatch order depends on the poller, scheduler, and event loop policy.

### 16.1. Ordering within a single source

Some APIs guarantee certain ordering within the same queue or event type; others do not. Read the specific contract. Do not infer ordering from occurrence order or timestamps without guarantees.

### 16.2. Duplicate notifications

An event may be reported again, or the application may receive a notification after the state has already changed. Handlers should inspect current state and behave idempotently whenever possible.

### 16.3. Missed notifications

A pulse-style notification can be missed if there is no state or queue retaining the condition. To avoid losing information, use state-based events, queues, sequences, or proper synchronization protocols.

### 16.4. Coalescing

Some signals or event objects only retain a "currently signaled" state. Multiple sets can coalesce. If counting is required, use a counter or queue instead of inferring counts from wakeup counts.

## 17. Timers and notifications

Timers turn a time condition into a notification. Upon expiration, the system can wake a waiter, set a timer object to signaled, or insert a timer event into a queue.

### 17.1. One-shot and periodic timers

- One-shot timers produce a single expiration.
- Periodic timers produce recurring expirations at an interval.

If the program processes slower than the period, how the system represents expirations varies: it may coalesce them, count missed ticks, or enqueue multiple events depending on the API.

### 17.2. Timer callbacks can run late

The time a timer expires and the time its callback executes do not necessarily match. A busy event loop, unavailable CPU from the scheduler, or queue backlog can delay callback execution.

### 17.3. Wall clock and monotonic clock

The wall clock represents calendar date and time and can be adjusted. The monotonic clock is suitable for measuring durations and deadlines because it does not jump backward in typical usage. When building timeouts, choose the clock matching the API's timing contract.

### 17.4. Canceling timers

Canceling a timer requires checking whether the callback has already been queued. An expired timer may have already produced a notification before the cancel command was processed. Late callbacks must check generation or state to avoid affecting already-finished requests.

## 18. I/O and device notifications

I/O readiness and completion are major sources of event notifications:

- Readiness reports that a socket or handle can attempt an operation.
- Completion reports that a submitted I/O operation has a result.
- Device notifications report that a device has data, changed state, or encountered an error.

### 18.1. Readiness is not completion

Readiness only indicates that current conditions allow attempting I/O; the application must execute the operation and check byte counts, EOF, or errors. Completion is tied to a submitted operation and carries the outcome per the API contract.

### 18.2. Device events may require acknowledgment

Some devices or drivers require reading status, clearing flags, or acknowledging interrupts/events before generating further notifications. If the application fails to follow the protocol, the device may either keep reporting continuously or stop reporting new events.

### 18.3. Do not treat notifications as proof that data is still intact

After receiving a notification, source state can change. Buffers or data might already be consumed by another component. Use proper synchronization APIs and ownership when reading actual state.

## 19. Signal permissions and security boundaries

Signals or control events can make a process stop, continue, or perform privileged actions. Therefore, operating systems generally check sender permissions and target scope.

Principles:

- Do not treat signals from other processes as trusted data.
- Verify access permissions when sending control requests.
- Do not allow signal handlers to perform unintended privileged actions.
- Distinguish control signals from IPC payloads.
- Record event origin and context when auditing is required.
- Do not allow event queues to be filled unboundedly from untrusted sources.

### 19.1. Signals are not an authentication boundary

Receiving a signal does not prove a user or service has been authenticated at the application layer. A signal is merely an OS notification governed by platform permissions and mechanisms. When request authentication is needed, use a dedicated authentication protocol.

### 19.2. Denial of service via event floods

A source can emit excessive notifications, forcing a process to spend most of its CPU handling events. Rate-limit incoming notifications, coalesce where possible, bound queues, and reserve budget for other critical work.

## 20. Observation and diagnostics

When a process misses, delays, or duplicates a notification, both the origin and the consumer must be observed.

| Metric/information | Question to answer |
| --- | --- |
| **Signal count** | How many signals were received or handled? |
| **Pending duration** | How long did the signal/event wait before handling? |
| **Signal mask** | Which thread is blocking which signal type? |
| **Handler duration** | Is the handler taking too long? |
| **Event queue depth** | Is the consumer keeping up with the producer? |
| **Queue overflow/drop count** | Were any notifications rejected or lost? |
| **Wakeup count** | How many times was the thread/event loop woken up? |
| **Spurious/duplicate handling** | Were there wakeups with no work or duplicate events? |
| **Timer lateness** | How late did the callback run compared to its deadline? |
| **Dispatch latency** | How long from kernel recording to application processing? |
| **Source and correlation ID** | Which process, handle, or request did the event come from? |
| **Shutdown state** | Did the notification arrive while running, draining, or closed? |

### 20.1. Structured event recording

A useful record can include event type, source ID, process/thread ID, sequence number, before/after state, and receive timestamp. Timestamps help measure latency but do not by themselves prove causality.

### 20.2. Distinguishing non-occurrence from non-delivery

If an application does not see a signal, check:

- Did the source condition actually occur?
- Did the kernel create a pending state or event?
- Is the signal masked?
- Is a waiter or poller monitoring the right object?
- Is the queue full or overflowing?
- Is the event loop blocked or starved?
- Did the handler run without publishing state properly?

### 20.3. Thread dumps and wait states

Thread dumps or OS tools can show whether a thread is waiting on an event, mutex, process handle, or I/O. Combining this with queue depth and event traces helps distinguish a process that did not receive notifications from one that received them but could not keep up.

## 21. End-to-end example: handling a stop request

A service receives a stop request from the operating system. The goal is to clean up in a safe context:

~~~text
Signal handler or control callback:
    set shutdownRequested
    wake event loop
    return

Event loop:
    if shutdownRequested and state == RUNNING:
        state = DRAINING
        stopAcceptingNewRequests()
        cancelOptionalTimers()
        waitForActiveRequests(deadline)
        closeConnections()
        stopWorkerPool()
        state = STOPPED
~~~

### 21.1. Why is a state flag needed?

Signals or control requests may arrive multiple times. Flags and a state machine ensure the event loop initiates shutdown only once. Subsequent duplicate notifications do not spawn competing cleanup flows.

### 21.2. Why doesn't the handler close all sockets?

The handler can run at any moment, and many cleanup APIs are unsafe in that context. The event loop can coordinate each socket's owner, cancel pending I/O, and wait for completions before freeing buffers.

### 21.3. What if the deadline expires?

The application needs a force-stop policy: cancel remaining requests, close connections, and record interrupted work. It should not wait indefinitely if the service has a shutdown timeout requirement.

## 22. Common misconceptions

**Misconception 1 — "Signal, event, and notification are the same thing."**  
A signal is a specific notification mechanism; an event describes an occurrence/state transition; a notification is the way information is conveyed to a receiver.

**Misconception 2 — "Every signal emission is stored as a separate record."**  
Standard signals in the POSIX model can coalesce while pending. Use a queue or counter if each occurrence must be counted.

**Misconception 3 — "A signal handler is like a normal callback."**  
Handlers can run asynchronously and are strictly limited regarding which APIs may be called.

**Misconception 4 — "A process-directed signal always runs on the main thread."**  
In the POSIX model, the kernel selects an eligible thread based on signal masks and delivery rules.

**Misconception 5 — "One wakeup means there is exactly one item."**  
Notifications can coalesce multiple occurrences or merely indicate state. Consumers must inspect the actual queue/predicate.

**Misconception 6 — "Event objects and event queues are equivalent."**  
Event objects usually hold a signaled state; queues hold distinct records.

**Misconception 7 — "Once a notification is sent, it cannot be lost."**  
Pulses, full queues, coalescing, or shutdown can prevent information from being consumed as expected.

**Misconception 8 — "Sleep can be used to wait for an event."**  
Sleep only waits for time, not guaranteeing that the condition has occurred. Use appropriate wait/event/condition primitives.

**Misconception 9 — "Timer expiration means the callback runs at that exact instant."**  
The scheduler and event loop can delay callback execution.

**Misconception 10 — "Receiving a signal means cleanup is already done."**  
A signal usually only starts the handling process; shutdown requires coordinating workers, I/O, and resources.

**Misconception 11 — "An I/O notification always contains complete data."**  
Readiness and completion have different semantics; operations can be partial or report errors.

**Misconception 12 — "A notification can replace a durable queue."**  
If individual events cannot be lost, appropriate queues, persistence, and acknowledgment protocols are needed.

## 23. Knowledge self-check

### Scenario A: coalesced signals

A standard signal is emitted multiple times while still pending. Is the application guaranteed to receive the exact count of emissions?

**Hint:** No. In the POSIX model, standard signals can coalesce. Use a queue or counter if counting is needed.

### Scenario B: handler writing logs

A signal handler calls a logger and occasionally deadlocks. What could be the cause?

**Hint:** The logger may use a mutex or allocator that is not async-signal-safe. The handler should do minimal work and wake the event loop to log in normal context.

### Scenario C: lost wakeup

A consumer checks that the queue is empty, a producer adds an item and notifies, and then the consumer begins waiting without being woken up. How should this be redesigned?

**Hint:** Synchronize the predicate and wait operation with a mutex/condition variable or a primitive with an atomic wakeup protocol; always re-check the predicate in a loop.

### Scenario D: event object

An event object is set three times before the consumer resets it. Is the consumer guaranteed to receive three notifications?

**Hint:** No. A state-based event object may only stay signaled without counting sets. Use a semaphore or queue if counting is needed.

### Scenario E: child process

The parent receives a notification that a child has exited. Does it still need to call an API to retrieve the exit status?

**Hint:** Yes. The notification reports a state change; the parent must still collect the status per the OS contract.

### Scenario F: repeated shutdown

A service receives two stop requests close together. How do you avoid running cleanup twice?

**Hint:** Use a state machine and transition from `RUNNING` to `DRAINING` atomically or under a lock; only the first valid transition initiates shutdown.

### Scenario G: full event queue

A producer emits events faster than the consumer can handle them. Should the queue continue growing unboundedly?

**Hint:** No. Set bounds, apply backpressure, coalesce where allowed, or use persistence if loss is unacceptable.

## 24. Core takeaways

**Operating systems turn conditions into notifications so processes can react without continuously polling every source.** Signals are one such mechanism; event objects, waitable objects, event queues, and I/O notifications have their own contracts.

- A condition is a state; an event is an occurrence/state transition; a notification is the way another component is informed.
- Signals can be pending, masked, and delivered to processes or threads according to platform rules.
- Signal handlers are restricted; complex work should be moved to an event loop or normal processing thread.
- Standard signals or event flags can coalesce multiple occurrences; use queues/counters when preserving each event is required.
- State-based event objects differ from record-based event queues; reset, consumption, and ordering must be understood.
- Waiting must be tied to a predicate and synchronization protocol to avoid lost wakeups.
- Timers, child processes, I/O, and devices can emit notifications with different semantics.
- Shutdown requires a state machine, controlled cleanup, and handling of duplicate or late notifications.
- Bounded queues, backpressure, and observing dispatch latency help prevent event floods and delayed processing.

Understanding conditions, pending state, delivery mechanisms, and consumption rules helps processes react properly to the operating system, avoid missed events, and manage lifecycles safely. This is foundational knowledge of **program and software runtimes in general**, independent of programming language.
