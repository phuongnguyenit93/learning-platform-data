# Coordinating External Notifications with Running or Stopping States

A program does not execute only work it creates itself. While running, it can receive signals from the operating system, stop requests from a service manager or container supervisor, user actions, notifications from other processes, device events, or control commands over the network. The runtime must ingest these notifications and decide how to react based on its current lifecycle state.

A stop request arriving while the program is running may initiate graceful shutdown. Yet if a second request arrives after the program has stopped accepting work and is draining remaining requests, the reaction may need to differ: continue waiting, shorten the deadline, or switch to forced termination. Similarly, a configuration reload event arriving during shutdown may need to be ignored, while a fatal error event may require early termination.

Therefore, **signals**, **events**, **cancellation requests**, and **lifecycle states** must be distinguished. A notification only indicates that a condition or request has appeared; the coordinating component must check state, apply policy, and perform valid state transitions. In the **RUNTIME_FUNDAMENTALS** module, this content explains program and software runtimes in general, independent of any specific programming language.

## 1. External signals and events

### 1.1. Signals are asynchronous notifications

A **signal** is a form of notification sent to a process or execution component to indicate an event requiring attention. A signal can arrive at a time when the program is not actively calling a matching receive operation. Thus, it can cut into an ongoing execution flow.

Examples:

- User presses a key combination requesting program termination.
- Operating system notifies the process it needs to exit.
- Service manager sends a stop or reload request.
- Runtime reports an abnormal condition.
- Another component asks the process to cancel an activity.

Signals typically carry brief control information. Never treat them as business messages with large payloads or as queues storing every event.

### 1.2. Events have broader scope than signals

An **event** is a notification representing something that happened or a condition that changed. Events can come from outside or be generated internally within the program:

- Socket becomes ready to read.
- Timer expires.
- Device connects or disconnects.
- New message arrives in a queue.
- Task completes or fails.
- User requests closing a window.
- Service manager changes the service's desired state.

An event can be stored in a queue and carry an ID, payload, timestamp, or sequence number. OS-level signals usually have simpler semantics and may not preserve every emission.

### 1.3. Cancellation requests are intentional requests

**Cancellation** asks an operation, task, or group of work to stop. This is typically a cooperative mechanism: active components inspect cancellation state at safe points, release resources, and exit according to rules.

A process-stop signal can cause the runtime to propagate cancellation requests to child tasks. Yet the concepts are not identical:

- A signal is a notification sent to the process or runtime.
- A cancellation token/event represents a request to stop a scope of work.
- Shutdown state represents which lifecycle stage the process is currently in.

### 1.4. Comparing concepts

| Concept | Role | Common characteristics |
|---|---|---|
| Signal | Control notification to a process/component | Asynchronous, limited payload, platform-dependent rules |
| Event | Representation of an occurrence or state change | Can be queued, has payload, ID, and ordering |
| Cancellation request | Request for work to stop | Usually requires cooperation and cleanup |
| Lifecycle state | Current state of the program | Used to decide which notifications are still accepted |

## 2. External notification sources

### 2.1. Operating system and process environment

The operating system can report conditions such as:

- Request to terminate the process.
- User interrupting the program from a terminal or console.
- Child process exiting.
- Resource or device changing state.
- Abnormal conditions needing handling per platform contract.

On some Unix-like systems, signals like `SIGINT`, `SIGTERM`, or `SIGHUP` are commonly used for interrupt, termination, or another control convention. Exact signal meanings depend on the platform and process setup; do not assume every environment shares the same signal set or default behaviors.

### 2.2. Service managers and container supervisors

A service can receive requests from a service manager or orchestration platform:

- Start.
- Stop.
- Restart.
- Reload configuration.
- Health/liveness probes.
- Readiness changes.
- Shutdown due to deployment or scale-in.

These requests usually come with a deadline for the service to finish graceful shutdown. If the deadline expires, the supervisor may send a stronger termination request or forcibly terminate the process.

### 2.3. Users and interfaces

Desktop applications or interactive tools can receive:

- User closing a window.
- User clicking Cancel.
- User choosing Exit.
- System notifying of session logoff or machine shutdown.

Closing a window may only be a request to close UI; the application must determine whether unsaved work, active uploads, or background tasks require confirmation.

### 2.4. Other processes, devices, and networks

Notifications can arrive from IPC, message brokers, control sockets, hardware devices, or other services. Examples:

- An admin process asks a worker to stop a job.
- A device reports loss of power or connectivity.
- An orchestration service asks an instance to stop accepting traffic.
- A control system sends pause, resume, or reload commands.

With these sources, notifications can typically carry business payloads and require verifying sender identity, authorization, format, sequence, and replay resistance.

### 2.5. Not all notifications are equally trustworthy

The runtime must determine:

- Who sent the notification?
- Is the notification authenticated and authorized?
- Can it be duplicated or delivered out of order?
- Can it be lost while the process is busy or stopped?
- Is an acknowledgment response required?
- Does the notification take effect once or persist until handled?

An OS signal and a network command have different reliability, payload, and security models. Never funnel everything into one handler while ignoring origin and contract.

## 3. Delivery semantics: how are notifications delivered?

### 3.1. One emission does not guarantee one execution

An event may be emitted yet go unhandled because the process exited, the queue was full, no handler was registered, or an error occurred. Conversely, an event may be redelivered if the sender did not receive an ACK.

Therefore, distinguish:

- **Produced:** the source emitted the notification.
- **Delivered:** the notification reached the receiving component.
- **Accepted:** the receiving component accepted it for processing.
- **Processed:** processing logic ran.
- **Committed:** side effects were persisted or confirmed per contract.

These milestones are not synonymous.

### 3.2. Signals can coalesce or lack full queuing

Some standard signal types can coalesce: multiple emissions of the same type while pending may be observed as only a single waiting signal. Other mechanisms offer better queuing or payload support. Behavior depends on the OS and signal type.

Hence, signals fit announcing a condition or request like "reload requested" or "begin stopping," yet do not fit accurately counting every business event when every occurrence must be processed.

If events cannot be lost, use message queues, durable logs, sequence numbers, or stateful storage with acknowledgments.

### 3.3. Edge-triggered and level-triggered

Some event notification mechanisms operate conceptually in two ways:

- **Edge-triggered:** reports when state changes, e.g., from not-ready to ready.
- **Level-triggered:** reports while the condition remains true, e.g., source still has readable data.

With edge-triggered, if the receiver fails to process all work or misses a state transition per contract, it may not receive another notification until state transitions again. With level-triggered, as long as the condition holds, it can keep being reported.

Not all signal/event APIs use these exact terms, yet the distinction clarifies whether a notification means "something changed" or "the condition is currently still true."

### 3.4. Event queues can fill up

Bounded queues can reject, delay, or drop events when capacity is exceeded depending on the API. Runtimes need backpressure rules:

- Cap pending events.
- Merge coalesceable events, such as collapsing multiple reload requests into one reload.
- Reject new commands while shutting down.
- Use durable queues if events must survive restarts.
- Record overflows and provide state-recovery mechanisms.

## 4. Process lifecycle and state machine

### 4.1. States should be represented explicitly

With only a single boolean like `running`, a program struggles to distinguish stopping new work, draining, cleaning up, and exiting. An explicit state machine defines which notifications are valid at each stage.

A conceptual model:

~~~text
             initialization succeeds
        STARTING ───────────────► RUNNING
                                      │
                           stop request / signal
                                      ▼
                                  QUIESCING
                                      │
                           stop accepting new work
                                      ▼
                                   DRAINING
                                      │
                         completed or deadline expired
                                      ▼
                                   STOPPING
                                      │
                           close resources, cleanup
                                      ▼
                                 TERMINATED
~~~

States like `FAILED`, `RESTARTING`, or `FORCING` can be added depending on the system. States must reflect what is currently allowed to happen, not merely serve as log labels.

### 4.2. STARTING

During `STARTING`, the program is:

- Initializing configuration.
- Opening resources.
- Registering handlers or event sources.
- Creating workers and queues.
- Checking dependencies.

The program should not report `READY` before mandatory components can serve requests. If a stop request arrives during this stage, startup must be able to abort safely and clean up partially initialized resources.

### 4.3. RUNNING

`RUNNING` is the state of normal work acceptance and processing. The runtime can:

- Accept new requests.
- Schedule tasks.
- Process events.
- Run background work.
- Report health/readiness matching actual state.

A valid signal or stop command typically requests transitioning out of `RUNNING`.

### 4.4. QUIESCING

`QUIESCING` is the stage of stopping new work intake or notifying orchestrators that the instance no longer accepts traffic. In-flight work can continue.

Examples:

- Mark readiness as `false`.
- Stop accepting new connections.
- Stop pulling new messages from queues.
- Stop spawning new batches or periodic tasks.
- Reject new commands per contract.

Quiescing separates when intake stops from when all work finishes.

### 4.5. DRAINING

`DRAINING` is the stage of waiting for already-accepted work to finish or be canceled per policy:

- In-flight requests.
- Open transactions.
- Received but uncommitted messages.
- Child tasks and background jobs.
- Pending writes or flushing streams.

The runtime should track remaining work counts or group statuses. Waiting forever can prevent shutdown from ever finishing.

### 4.6. STOPPING and TERMINATED

`STOPPING` executes final cleanup:

- Close listeners and connections.
- Stop timers and schedulers.
- Shut down worker pools.
- Flush data needing preservation.
- Close files and handles.
- Release resources.

`TERMINATED` is the state where the process or component has exited per contract. Beyond this state, events are no longer processed by the old instance.

## 5. Receiving signals safely

### 5.1. Why avoid heavy work directly inside a signal handler?

A signal can arrive while a thread is mid-way through a library call or holding a lock. If the handler calls back into a library using the same lock, allocates memory, writes complex logs, or invokes arbitrary callbacks, it can cause deadlocks, reentrancy, or internal state corruption.

On systems supporting POSIX-style asynchronous signal handlers, only a defined set of operations is async-signal-safe. Many common functions like logging, allocation, locking, or complex library operations are unsafe to call directly inside handlers.

Other platforms have their own callback/control handler models; time limits, thread context, and permitted operations inside those callbacks must still be respected.

### 5.2. Handlers should do minimal work

A common strategy:

1. Record a simple flag or atomic state.
2. Emit a wake-up signal to the event loop or coordinator thread using a platform-safe mechanism.
3. Return from the handler promptly.
4. Let the coordinating component apply policies in normal context.

~~~text
External signal
      │
      ▼
Minimal signal handler
      │
      ├── set stop_requested
      └── notify coordinator
                │
                ▼
          Event loop / coordinator
                │
                ▼
          Check lifecycle state
                │
                ▼
          Begin appropriate shutdown
~~~

Wake-up methods include event objects, self-pipes, wakeup descriptors, `eventfd`, or runtime signal integration. These are platform-specific implementation examples, not requirements for a single API.

### 5.3. Never acquire locks or invoke arbitrary callbacks in handlers

Handlers should avoid:

- Acquiring mutexes that an interrupted thread might hold.
- Allocating or freeing memory unless the API guarantees safety.
- Logging through complex loggers.
- Performing arbitrary I/O.
- Invoking reentrant application callbacks.
- Running long cleanup or waiting on workers.

Move such work to the coordinator/event loop. The smaller the handler, the easier it is to verify safety.

### 5.4. Which thread receives signals?

Signal delivery rules vary by platform and process configuration. A signal may be handled by a handler on a thread chosen by OS rules, or converted by the runtime into an event on a dedicated thread.

Never assume handlers always run on the main thread. If an application needs a single coordinator, design a handoff mechanism to route notifications to the right thread rather than relying on which thread received the signal.

## 6. Converting signals into internal events

### 6.1. One coordinator owns state transitions

Rather than letting multiple handlers or workers mutate lifecycle state independently, designate one coordinating component responsible for applying state transitions. External sources merely submit requests to the coordinator.

~~~text
OS signal ──────────┐
Service stop ───────┤
User close ─────────┼──► Control event queue
Admin command ──────┤            │
Device event ───────┘            ▼
                             Coordinator
                                  │
                                  ▼
                            Lifecycle state
~~~

The coordinator can run on a main loop, control thread, or dedicated actor. Centralizing state transitions prevents two sources from starting cleanup concurrently or closing the same resource twice.

### 6.2. Coalescing equivalent notifications

Consecutive stop requests generally do not require multiple shutdowns. The coordinator can coalesce them into a single stop request while recording the sources and first/last timestamps.

For instance, three stop signals within a few milliseconds do not mean cleanup should run three times. They express the same intent: "stop the process."

### 6.3. Do not coalesce business events that must be counted

Conversely, if each event represents a transaction, device command, or business message, coalescing can drop work. Classify:

- **State notifications:** report a condition changed; can re-read latest state and coalesce.
- **Commands/events requiring processing:** each notification must be handled; must be queued, deduplicated, or durably stored per contract.

### 6.4. Ordering and priority

The coordinator needs rules when multiple notifications arrive closely together:

- Stop typically takes priority over reload.
- Fatal conditions may require transitioning to `FAILED` or `FORCING`.
- Reload arriving after `QUIESCING` can be ignored.
- Events serving cleanup must still be accepted during `STOPPING` if part of the shutdown sequence.

Notification arrival order is not necessarily occurrence order across different sources. If business order matters, use sequence numbers or explicit coordination protocols.

## 7. Handling notifications by lifecycle state

### 7.1. The same notification can have different meanings

A stop request arriving in `RUNNING` initiates shutdown. The same request arriving in `DRAINING` may only update the deadline or do nothing further. A reload request arriving in `RUNNING` can be processed, yet arriving in `STOPPING` may be rejected.

| Current state | Stop request | Reload/config event | New work request |
|---|---|---|---|
| STARTING | Abort startup and clean up created resources | May record or discard per policy | Not yet accepting |
| RUNNING | Transition to QUIESCING | Can be handled | Accept |
| QUIESCING | Idempotent; may update deadline | Typically ignore or defer | Reject/stop accepting |
| DRAINING | Continue draining or shorten deadline | Typically ignore | Reject |
| STOPPING | May escalate to forced per policy | Ignore | Reject |
| TERMINATED | Not processed in exited instance | Not processed | Not accepted |

This is an illustrative policy. Applications must specify exactly which notifications are handled in each state.

### 7.2. State transitions must be idempotent

If multiple sources emit stop requests simultaneously, `begin_shutdown` should be safe under repeated calls. Only one `RUNNING` to `QUIESCING` transition occurs; subsequent calls observe the current state and apply appropriate update policies.

Similarly, cleanup needs ownership and state tracking so handles are not closed twice or resources freed while workers still use them.

### 7.3. Re-check state at execution time

An event enqueued while `RUNNING` might be processed only after the program has transitioned to `QUIESCING`. Therefore, checking state at enqueue time is insufficient; the coordinator must re-check state on dequeue/dispatch.

This is especially important with asynchronous event queues and multiple workers.

### 7.4. Closing queues and races with producers

During shutdown, producers may be trying to enqueue new events. If the coordinator closes the queue concurrently with producers without a protocol, events can be lost, enqueued into a closed queue, or hold resources indefinitely.

A safe protocol must define:

- When producers stop.
- When the queue stops accepting new events.
- Which events are allowed during the drain phase.
- How waiting consumers are woken.
- How failed enqueues are handled.

## 8. Startup and handler registration

### 8.1. Registering too late can miss notifications

If a program registers handlers only after finishing initialization, a signal or stop request may arrive prior to registration. Behavior then falls back to OS and runtime defaults.

For signals whose default action terminates the process, the program may exit before finishing initialization. Therefore, handlers or notification-reception mechanisms should be set up early per platform rules, before reporting `READY`.

### 8.2. Ordering handler and coordinator initialization

A conceptual order:

1. Set up control notification reception.
2. Create coordinator and wakeup mechanism.
3. Initialize required resources.
4. Register event sources.
5. Check whether any stop requests are pending.
6. Report `READY` only if state still permits running.

If a stop request arrives between steps 3 and 5, startup must re-check state before reporting `READY`.

### 8.3. STARTING can receive events

Not every event arriving during startup must be discarded. For instance, configuration updates may be recorded and applied once resources are ready. Stop requests, however, usually take priority so unneeded resources are not initialized further.

### 8.4. Readiness is not process existence

A process can be alive yet not `READY` because it is initializing, quiescing, or experiencing dependency failures. Health checks should distinguish liveness from readiness so orchestrators stop routing traffic to instances no longer accepting work.

## 9. Graceful shutdown

### 9.1. Goal

**Graceful shutdown** is a controlled termination: stop accepting new work, allow in-flight work a chance to finish or stop at a safe point, persist data needing retention, and release resources in order.

The goal is not waiting forever. Graceful shutdown must have a deadline and a plan when work cannot finish within the allotted time.

### 9.2. Phases

~~~text
Stop request
     │
     ▼
1. Quiesce: readiness=false, stop accepting new work
     │
     ▼
2. Drain: wait for active requests/tasks/messages
     │
     ▼
3. Commit/flush: finalize data to retain
     │
     ▼
4. Close: close listeners, workers, streams, and dependencies
     │
     ▼
5. Terminate: exit process
~~~

An application can combine or split steps depending on architecture. The key is clearly defining resource dependency order.

### 9.3. Stop accepting new work before draining

If requests keep arriving during drain, remaining work may never shrink. Stop accepting new connections, stop pulling messages, or mark the instance unready before waiting on current work.

Some systems must return rejection responses or redirect new requests; others must let load balancers stop sending traffic before closing listeners.

### 9.4. Time-bounded drain

Let $D$ be the shutdown deadline. The runtime can wait for work until $D$, and then:

- Send cancellation to remaining tasks.
- Close connections or cancel cancelable I/O.
- Roll back uncommitted transactions if contracts permit.
- Record incomplete jobs for another instance to resume.
- Escalate to forced termination if necessary.

Do not assume closing a socket or canceling a task rolls back side effects already committed in external systems.

### 9.5. Dependency-ordered cleanup

Typically needed:

- Stop producers before consumers.
- Stop accepting requests before closing request-processing workers.
- Wait for database-using tasks before closing the connection pool.
- Flush outputs before closing streams.
- Stop schedulers before freeing resources used by scheduled tasks.

Cleanup generally proceeds in reverse creation order of dependencies, though actual dependency relationships should guide it rather than rigid rules.

## 10. Multiple stop requests and escalation

### 10.1. Repeated stop requests

A first signal may start graceful shutdown. If a second signal arrives, the application may:

- Keep the existing deadline.
- Shorten the drain duration.
- Request earlier cancellation.
- Switch to forced mode per policy.

Behavior must be explicitly designed. Never let each signal launch an independent shutdown routine.

### 10.2. Graceful then forced shutdown

~~~text
RUNNING
   │ 1st signal/stop
   ▼
QUIESCING ──► DRAINING
                 │
          deadline expires or
          force request received
                 │
                 ▼
              FORCING
                 │
                 ▼
             TERMINATED
~~~

Forced shutdown can skip certain cleanup steps and lose uncommitted data. This is a trade-off to document, not merely a faster graceful shutdown.

### 10.3. Signals that cannot be caught or ignored

Certain forced OS termination mechanisms prevent the process from running handlers or cleanup. On POSIX systems, `SIGKILL` is an example of a signal that cannot be caught or ignored. Other platforms have equivalent termination mechanisms.

Consequently, data correctness and safety must be guaranteed via transactions, atomic updates, journals, checkpoints, or post-restart recovery; never rely solely on shutdown handlers.

### 10.4. Do not claim completion after deadline overrun

If a supervisor demands stopping within a deadline, the application should budget remaining time and prioritize critical cleanup. Never report shutdown complete while workers are still running or required data remains unsaved per contract.

## 11. Reload, pause, and other control events

### 11.1. Reload is not stop

A signal or command may request a configuration reload. The runtime typically needs to:

1. Receive the notification.
2. Read and validate the new configuration.
3. Build the new configuration state.
4. Switch to the new configuration at a safe point.
5. Reclaim the old configuration once no tasks use it.

Do not mutate shared fields one by one as they are parsed, or workers may observe a half-old, half-new configuration.

### 11.2. Pause and resume

Pause can suspend accepting or executing a group of work while keeping the process alive. Resume returns that group to active operation. Pause/resume must define clearly:

- Are in-flight tasks stopped?
- Do queues continue accepting messages?
- Do timers keep running?
- Do deadlines continue elapsing?
- Must ordering be preserved upon resume?

Pause is not necessarily identical to `QUIESCING`; it may be a temporary operational state rather than initiating process termination.

### 11.3. Notifications invalid in current state

A syntactically valid command that is invalid for the current state needs explicit handling:

- Reject with a state conflict reason.
- Record and defer until an appropriate state.
- Coalesce if only the latest state matters.
- Ignore if the command is obsolete.

Never silently execute a command that violates lifecycle state.

## 12. Multiple threads and state synchronization

### 12.1. Multiple threads can receive stop requests simultaneously

A service may have multiple event sources or threads detecting shutdown conditions at once. If each thread closes resources on its own, cleanup may run repeatedly or race with workers using those resources.

Use a single coordinator or atomic state-transition mechanism so only one party wins the right to initiate shutdown.

### 12.2. Atomic state transitions

Conceptual model:

~~~text
if compare_and_set(state, RUNNING, QUIESCING):
    begin_shutdown_once()
else:
    handle_repeated_or_late_stop(state)
~~~

This is pseudocode. Updating state and publishing cancellation/wakeups require proper memory visibility rules so workers observe the stop request.

### 12.3. A stop flag does not replace a cleanup protocol

A `stop_requested` flag only signals intent. It does not prove:

- Every worker observed the flag.
- Workers have stopped.
- Queues stopped accepting work.
- Resources have been closed.
- Transactions committed or rolled back.

After setting the stop flag, the coordinator still must wait/join, drain, or verify state per contract.

### 12.4. Avoiding deadlocks during shutdown

Common mistakes:

- Main thread holds a lock and joins a worker needing that lock.
- Shutdown callback waits on an event loop that is already blocked.
- Closing an executor before cleanup continuations are enqueued.
- Closing a connection pool before active requests finish.
- Signal handler trying to acquire a mutex held by the interrupted thread.

Shutdown paths must also be treated as concurrent code with clear lock/resource ordering.

## 13. Signals in asynchronous runtimes

### 13.1. Waking the event loop

If the runtime has an event loop, signal handlers or control sources must wake the loop so it handles the event. Waking only signals that something needs checking; the event loop must still read state or queues to see what happened.

### 13.2. Dedicated control queue

A design can separate control events from application work queues:

~~~text
Control sources ──► Control queue ──► Lifecycle coordinator

Business sources ─► Work queue ─────► Worker pool
~~~

When shutdown starts, the coordinator can close the work queue while keeping the control path alive to receive force requests, status queries, or cleanup events.

### 13.3. Do not let shutdown events get stuck behind a backlog

If a stop request goes to the back of a huge work queue, the runtime may process millions of tasks before starting shutdown. Critical control events should have a priority path or dedicated channel, without breaking ordering of business operations that must be drained.

### 13.4. Cancellation propagation

When the coordinator starts shutdown, it can propagate cancellation down to:

- Request handlers.
- Background tasks.
- Timer loops.
- Worker pools.
- Dependency client connections.
- Application-managed subprocesses.

Each component needs its own rules for responding to cancellation and cleaning up. A shared cancellation token conveys intent, yet does not replace per-component completion state.

## 14. Post-stop events and post-restart recovery

### 14.1. No handlers after TERMINATED

Once a process exits, that instance cannot process new events. If events must survive downtime, senders need durable queues, retries, or state storage outside the process.

### 14.2. Pending events on restart

Upon restarting, the runtime may need to:

- Read unacknowledged messages.
- Restore cursors or sequence numbers.
- Recreate periodic timers/jobs.
- Inspect leftover leases or locks.
- Reconcile prior operations with uncertain outcomes.

Do not assume in-memory events from the old process automatically reappear in the new process.

### 14.3. Deduplication after restart

If messages are redelivered after restart, consumers must recognize messages already committed before the crash. Use message IDs, inbox records, idempotency keys, or durable checkpoints.

Deduplication state must reside in storage that survives restarts if protection against post-exit redelivery is required.

### 14.4. Distinguishing stop from restart

A restart is typically a lifecycle sequence of stopping the current instance and starting a new instance. The service manager's desired state may still be `RUNNING` while a specific instance is `TERMINATING`.

Never let an old instance keep accepting traffic merely because the overall service is still requested to run.

## 15. Lifecycle observability and diagnostics

### 15.1. Recording notification origin and timing

Logs or telemetry should capture:

- Signal/event/command type.
- Sending source and authenticated identity if present.
- Receive timestamp and event ID/sequence.
- Lifecycle state before and after handling.
- Decision: accept, defer, coalesce, reject, or ignore.
- Shutdown deadline and remaining time.
- Count of tasks/requests still draining.
- Reason for escalating to forced termination.

Never log sensitive payloads or authentication tokens.

### 15.2. Useful metrics

| Metric | Meaning |
|---|---|
| Signal/event count | Count of notifications by type and source |
| Event queue depth | Number of waiting events |
| Event processing latency | Time from receipt to handling |
| Coalesced/dropped event count | Number of merged or lost events |
| Time in lifecycle state | Time spent in `STARTING`, `RUNNING`, `DRAINING`, etc. |
| Shutdown duration | Time from stop request to termination |
| In-flight work at shutdown | Requests/tasks still running when stopping began |
| Drain timeout count | Number of times draining missed its deadline |
| Forced shutdown count | Number of forced terminations required |
| Cleanup failure count | Errors closing/deleting/flushing resources |

### 15.3. Timeline diagnostics

A timeline helps pinpoint:

1. When was the signal raised or command sent?
2. When did the process receive it?
3. When did state transition to `QUIESCING`?
4. When did readiness turn off and intake stop?
5. Which tasks remained pending?
6. Was the deadline exceeded?
7. Which cleanup failed or was skipped?

Logging only "process exited" makes it hard to tell whether slow shutdown stemmed from unreceived events, queue backlog, blocked workers, or unclosable dependencies.

## 16. End-to-end example: service receiving a stop request from a supervisor

Suppose a service has a network listener, worker pool, message queue, and database connection pool. The supervisor sends a stop request with a finite timeout.

~~~text
Supervisor
    │ stop request
    ▼
Control notification
    │
    ▼
Lifecycle coordinator
    │
    ▼
RUNNING -> QUIESCING
    │
    ├─ readiness = false
    ├─ stop accepting new connections
    ├─ stop receiving new messages
    └─ stop creating scheduled work
    │
    ▼
DRAINING
    │
    ├─ wait for active requests
    ├─ wait for active transactions
    ├─ commit/ack processed messages
    └─ cancel tasks exceeding deadline
    │
    ▼
STOPPING
    │
    ├─ close listener
    ├─ stop worker pool
    ├─ close database pool
    └─ flush retained logs
    │
    ▼
TERMINATED
~~~

### 16.1. Second stop request

If the supervisor sends a force request or shortens the deadline, the coordinator updates the shutdown policy. It does not start a second parallel cleanup routine. Remaining workers receive cancellation and must exit or be handled within supervisor limits.

### 16.2. Reload arriving during DRAINING

Reload is no longer needed because the instance is terminating. The coordinator can ignore it or return a state conflict. Do not spin up a new reload while closing resources.

### 16.3. Messages arriving after queue intake stopped

The message broker can retain unacknowledged messages and redeliver them to another instance after the consumer closes. If a message committed yet its ACK was lost, the new consumer must deduplicate via message ID or transaction/inbox record.

### 16.4. Process killed before cleanup finishes

Cleanup hooks may not run to completion. Systems need transactions, durable queues, leases, and startup recovery to detect incomplete work, leftover resources, or messages needing reprocessing.

This example shows safe shutdown requires coordinating lifecycle state, event delivery, workers, queues, transactions, and supervisors.

## 17. Common design mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Complex cleanup inside signal handler | Deadlock, reentrancy, or runtime state corruption | Minimal handler, hand off to coordinator |
| Assuming signals always arrive on main thread | Races or wrong-thread operations | Use explicit handoff mechanisms |
| Treating every signal as a countable event | Lost counts from coalescing or different semantics | Use durable queues for business events |
| Single `running` boolean for all phases | Cannot distinguish quiesce, drain, and cleanup | Explicit lifecycle state machine |
| Multiple handlers running shutdown concurrently | Double close, double cleanup, races | Single coordinator and idempotent transitions |
| Continuing to accept new work while draining | Shutdown never completes | Quiesce before draining |
| Waiting indefinitely on workers | Process misses shutdown deadline | Deadlines and cancellation/escalation |
| Closing dependencies before workers finish using them | I/O errors and failed tasks | Dependency-ordered cleanup |
| Stop request buried behind event queue backlog | Shutdown starts too late | Dedicated control queue or priority path |
| Registering handlers too late | Missed or mishandled stop requests at startup | Set up control path early |
| Ignoring state changes after enqueue while `RUNNING` | Events processed after state changed | Re-check state at dispatch |
| Confusing reload with stop | Performing pointless work during shutdown | State-aware event policies |
| Assuming forced termination runs cleanup | Files/transactions left incomplete | Recovery and durable state |
| Closing queues without coordinating producers | Lost events or enqueues into closed queues | Protocol to stop producers and close queues |
| Missing lifecycle timeline logs | Difficult to diagnose slow shutdown | Log state transitions and deadlines |

## 18. Design workflow for signal and event handling

1. **List notification sources.** OS, supervisor, user, IPC, network, or device?
2. **Define contracts.** What payloads exist, can events drop/duplicate/coalesce, who may send?
3. **Separate control from business events.** Stop/reload must not wait behind normal work backlogs.
4. **Register early.** Set up control paths before reporting `READY`.
5. **Use minimal handlers.** Only record and wake the coordinator safely.
6. **Centralize state transitions.** One coordinator decides transitions and handles duplicate events.
7. **Define the state machine.** `STARTING`, `RUNNING`, `QUIESCING`, `DRAINING`, `STOPPING`, `TERMINATED`, plus error/force states if needed.
8. **Set per-state event policies.** Accept, reject, defer, coalesce, or ignore with clear rationale.
9. **Quiesce before draining.** Stop new intake before waiting on in-flight work.
10. **Set deadlines and escalation.** Define rules when tasks fail to finish.
11. **Clean up by dependency.** Never close resources still used by workers.
12. **Design for recovery.** Tolerate crashes, forced termination, and post-restart event replay.
13. **Observe timelines.** Record origins, state transitions, queues, deadlines, and cleanup results.

## 19. Self-check questions

**Question 1.** How do signals differ from events?

**Answer:** Signals are typically asynchronous control notifications with limited payloads and platform-dependent semantics; events are a broader concept that can carry payloads, IDs, and be queued.

**Question 2.** Why shouldn't complex cleanup happen inside a signal handler?

**Answer:** Handlers can run in arbitrary contexts while threads hold locks or libraries are mid-operation. Calling locks, allocations, logging, or complex callbacks can cause deadlocks or reentrancy.

**Question 3.** Why are signals unsuitable for counting every business event?

**Answer:** Some signals can coalesce or are not individually queued. Events requiring complete handling should use queues or durable storage.

**Question 4.** How does `QUIESCING` differ from `DRAINING`?

**Answer:** `QUIESCING` stops accepting new work; `DRAINING` waits for or cancels previously accepted work.

**Question 5.** Why must stop requests be handled idempotently?

**Answer:** Multiple sources or duplicate deliveries may request shutdown concurrently; shutdown should start once and cleanup must avoid running twice.

**Question 6.** Why re-check lifecycle state on event dispatch rather than only at enqueue?

**Answer:** An event can sit in a queue for some time and be processed after state transitioned from `RUNNING` to `QUIESCING` or `STOPPING`.

**Question 7.** Does graceful shutdown need a deadline?

**Answer:** Yes. Without a bound, a hung worker or dependency could prevent the process from ever exiting.

**Question 8.** How can a second signal during shutdown be handled?

**Answer:** Per policy, it may keep the deadline, shorten it, trigger earlier cancellation, or switch to forced shutdown; it should not start parallel cleanup.

**Question 9.** Why can't forced termination rely on exit hooks?

**Answer:** Forced termination mechanisms may prevent handlers or cleanup from running. Correctness requires transactions, journals, checkpoints, and post-restart recovery.

**Question 10.** Why might a control queue need separation from a business work queue?

**Answer:** So stop or force requests are not stuck behind normal work backlogs, while still honoring drain rules for business events.

**Question 11.** How do liveness and readiness differ?

**Answer:** Liveness indicates the process is alive; readiness indicates the instance is ready to accept work. A process can be alive yet in `STARTING` or `QUIESCING`.

**Question 12.** After a restart, do unacknowledged events automatically reappear?

**Answer:** Only if the source has a durable queue/replay or equivalent recovery mechanism. Events held only in the old process's memory are lost when the process exits.

## 20. Summary thoughts

Signals, events, and cancellation requests are distinct ways of reporting that a condition or request has emerged. The runtime must translate notifications into actions based on the current lifecycle state. Not every notification is delivered exactly once; signals can coalesce, event queues can fill, and network commands can arrive duplicated or out of order.

A clean design uses minimal handlers to forward notifications to a coordinator, centralizes state transitions in one place, and defines which events are accepted in `STARTING`, `RUNNING`, `QUIESCING`, `DRAINING`, `STOPPING`, or `TERMINATED`. Graceful shutdown stops new intake, drains in-flight work within a deadline, and cleans up in dependency order. Repeated stop requests must be idempotent with explicit escalation policies.

Cleanup hooks are not guaranteed to run when a process is killed or a machine fails. Data and work that must survive restarts must be protected by transactions, durable queues, checkpoints, and recovery. This forms the foundation for coordinating external notifications with running or stopping states in program and software runtimes in general.
