# Voluntary Stop Conditions and Stop Requests from the Environment

A program does not only need to know how to start and perform work; it must also know when to stop, who has the authority to request a stop, and what must be completed before exiting. A worker may stop when its queue has been fully processed. A service may receive a shutdown request from a service manager. A container may be asked to terminate during a new version rollout. A process may have to stop due to an unrecoverable error, an expired deadline, or revoked system resources.

It is important to distinguish a **stop condition** from a **stop request**. A stop condition is a state or criterion that causes the program to decide not to continue an activity or its current lifecycle. A stop request is a message or signal asking the program to transition into a stopping state. A request may originate from the application logic itself or from the external environment; the program needs to check, propagate, and execute it according to the defined policy.

Stopping is also not synonymous with immediate process termination. A system may stop accepting new work, let in-flight work complete, save state, close resources, and only then exit. If the allotted time expires, the environment may force the process to terminate. This mechanism must be clearly designed to avoid data loss, hung shutdowns, or unreleased resources.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding runtimes independent of programming languages**. Here, runtime refers to the runtime of programs and software in general, not belonging to a specific language. The principles apply to processes, services, workers, event loops, desktop applications, containers, and distributed systems; specific mechanisms depend on the OS, runtime, supervisor, and workload type.

## 1. Voluntary stop, stop request, and process termination

Three concepts must be separated:

- **Stop condition:** a condition evaluated as satisfied, for example completing a batch, reaching a time limit, or having no more work to process.
- **Stop request:** a request to transition into the stopping process, for example an operator pressing Stop, a service manager sending a signal, or the application invoking cancellation.
- **Process termination:** the process actually ends and the OS reclaims resources belonging to the process.

A stop request may be accepted without executing immediately. The program may need to go through quiesce, drain, and cleanup phases. A stop condition may stop only a single operation, a single worker, or a subsystem without terminating the entire process.

For example, when a worker finishes processing a batch, the condition "no items left in batch" causes the worker to exit its loop. Meanwhile, a service receiving a signal from the environment may need to stop accepting new requests while continuing to process in-flight requests.

## 2. Different scopes of stopping

The word "stop" can refer to multiple scopes:

- **Operation cancellation:** canceling a single request, query, or task.
- **Worker stop:** stopping a worker or consumer.
- **Subsystem shutdown:** stopping a pool, scheduler, listener, or module.
- **Application shutdown:** stopping the entire application in an orderly manner.
- **Process termination:** ending the process at the OS level.
- **Machine/container shutdown:** the environment stopping a container, VM, or host.

A stop request at a small scope should not automatically propagate into a full-system stop without a policy. For instance, a request canceled by a client does not mean the service must shut down; a failing worker can be replaced by a supervisor without stopping other workers.

## 3. Stop conditions determined voluntarily by the program

A program can decide to stop on its own when a business or operational condition is satisfied:

- The batch has finished processing all data.
- The operation count or time limit has been reached.
- A workflow has completed.
- There are no remaining consumers or work sources.
- Closing time or a maintenance window has been reached.
- State is no longer valid to continue.
- A fatal error makes continuing results unreliable.
- A resource limit or internal policy has been reached.
- The user requests exit via a UI or administrative API.

Conditions should be checked at points where invariants can be guaranteed. For example, do not stop in the middle of a transaction if data must be committed or rolled back first. For batches, the stop condition may only be checked between two items or after a checkpoint completes.

## 4. Stop requests coming from the environment

The environment may request a process to stop for many reasons:

- The user closes the application or requests exit.
- The service manager performs a stop/restart.
- A container orchestrator replaces an instance during a rollout.
- The OS sends a termination signal or a session-ending notification.
- A scheduler terminates a job when time expires.
- A supervisor requests a child process to stop.
- An administrator stops the service for maintenance.
- A device or runtime host revokes a required resource.
- A serverless platform terminates the execution environment.
- The system detects that the instance is no longer permitted to serve.

The environment can only send requests via mechanisms supported by the platform. The application needs to translate that request into its internal shutdown policy rather than assuming every source has the same semantics.

## 5. A stop request is not always a mandatory immediate stop condition

A stop request can carry different levels of urgency:

- **Advisory:** notification that stopping should occur when safe.
- **Graceful termination request:** request to begin an orderly shutdown.
- **Cancellation:** request to cancel an operation or group of work.
- **Deadline:** indicates the point in time after which work is no longer allowed to continue.
- **Forced termination:** the environment ends the process without waiting for cleanup.
- **Resource revocation:** a resource is revoked, making work that depends on it unable to continue.

The program needs to know which requests can be deferred, which must be obeyed immediately, and which leave no opportunity to handle inside the process. An advisory notification should not be interpreted as an instant kill command.

## 6. State machine for the stopping process

An orderly shutdown typically transitions through several states:

~~~mermaid
stateDiagram-v2
    [*] --> Running
    Running --> StopRequested: Stop condition / request
    StopRequested --> Quiescing: Request accepted
    Quiescing --> Draining: Stop accepting new work
    Draining --> Cleaning: In-flight work finished
    Draining --> Forced: Deadline expired
    Cleaning --> Stopped: Cleanup completed
    Cleaning --> Forced: Deadline expired
    Forced --> [*]
    Stopped --> [*]
~~~

General meaning:

- **Running:** normal operation.
- **StopRequested:** stop request has been recorded.
- **Quiescing:** stop accepting or initiating new work.
- **Draining:** wait for in-flight work, queues, or transactions to complete according to policy.
- **Cleaning:** close resources, save state, and release subsystems.
- **Stopped:** exited in an orderly manner.
- **Forced:** could not complete graceful shutdown before the deadline or was forcibly terminated by the environment.

Not every program needs a full state machine, but naming states helps clarify responsibilities and ordering.

## 7. Cooperative stop and safe checkpoints

In cooperative shutdown, a component receives a stop request and checks it on its own at safe points (checkpoints). It is not arbitrarily interrupted in the middle of an irreversible operation.

Conceptual example:

~~~text
while work_available():
    if stop_requested():
        save_checkpoint_if_needed()
        break

    item = take_next_item()
    process(item)
    commit_or_record_progress()
~~~

A safe point can be:

- Between two items in a batch.
- After a transaction commits or rolls back.
- After completing a message.
- Before starting a new operation.
- When the event loop returns to its main loop.
- After a callback or critical section finishes.

If safe points are too sparse, stop latency can be long. If checks are too frequent, polling or synchronization overhead may increase. Choose points suited to consistency and desired response time.

## 8. Stop tokens, flags, and internal cancellation signals

A program can represent a stop request using:

- An atomic boolean or flag.
- An event, semaphore, or condition variable.
- A cancellation token passed to tasks.
- A message on a control queue.
- An event loop notification.
- A deadline or cancellation context.
- A handle managed by a supervisor.

A simple flag works for polling loops, but it does not automatically wake a thread blocked indefinitely on I/O or a condition. In that case, combine it with a cancellation-aware wait, a timeout, closing a channel/socket per contract, or sending a wake-up event.

A stop token should have clear semantics: once set, does it remain set permanently, can it be reset, can multiple callers request simultaneously, and do child tasks inherit the token?

## 9. Propagating stop requests across components

A service may have listeners, request handlers, worker pools, schedulers, connection pools, and background tasks. A stop request needs to propagate to relevant components in order.

~~~mermaid
flowchart TD
    E["External stop request"]
    C["Application shutdown coordinator"]
    L["Stop admission / listener"]
    W["Worker and task groups"]
    Q["Drain queues / in-flight work"]
    R["Release resources"]
    P["Process exits"]
    E --> C --> L
    C --> W
    L --> Q
    W --> Q
    Q --> R --> P
~~~

An internal coordinator or supervisor helps prevent each subsystem from reacting differently on its own. It can manage the shared deadline, stopping order, and cleanup error aggregation.

Do not simply set a global flag and expect every thread to figure out how to stop if components lack wake-up or propagation mechanisms.

## 10. Races between multiple stop request sources

A process may receive multiple requests nearly simultaneously:

- The user requests exit.
- The service manager sends termination.
- A worker reports a fatal error.
- A job's deadline expires.
- A health monitor marks the instance for replacement.
- A critical resource is revoked.

Rules for merging them must be defined:

- The first request transitions the state from Running to StopRequested.
- Subsequent requests may add a reason or escalate urgency.
- A new deadline may be earlier than the old deadline, but must not inadvertently extend the time already promised to the environment.
- A fatal condition may require skipping certain drain steps.
- Forced termination does not wait for the coordinator to finish.

State transitions should be atomic or serialized through an event loop or appropriate lock. If multiple threads start cleanup concurrently, resources may be closed twice or cleanup order may be inverted.

## 11. Idempotency of stop requests

Stop requests should be idempotent: sending them once or multiple times must not cause the system to repeat cleanup and corrupt state.

For example:

- The first request transitions Running → StopRequested.
- Subsequent requests only record an additional reason or return "already stopping".
- The cleanup task is started only once.
- Resource release checks ownership/state before closing.
- The shutdown coordinator has a single final result shared among callers.

Idempotency is especially important because signals, control messages, or API requests can be duplicated, retried, or arrive from multiple supervisors. Never assume a stop request is delivered exactly once.

## 12. Stopping new work admission (quiescing)

Quiescing is the step of stopping admission before draining. The goal is to prevent the system from taking on more new work while winding down remaining operations.

This may require:

- Removing the instance from the load balancer or service discovery.
- Setting readiness to false.
- Stopping acceptance of new connections.
- Rejecting new requests with an appropriate response.
- Stopping consumers from receiving new messages.
- Stopping schedulers from creating jobs.
- Stopping generation of new callbacks or timers.
- Blocking enqueues into worker pools.

If only workers are stopped while listeners keep accepting requests, queues can continue to grow and shutdown will never finish. Quiescing must cover all admission paths.

## 13. Draining in-flight work

After stopping new work admission, the system can wait for current operations to complete.

A drain policy needs to determine:

- Should all operations be waited on, or only critical ones?
- Which requests are allowed to finish?
- Which operations can be canceled?
- Should the current queue be processed to completion or the remainder dropped?
- How are messages that were received but not yet committed handled?
- Do responses or acknowledgments need to be flushed?
- What is the total deadline?

Draining does not necessarily mean "wait for everything forever". A hung request or unresponsive downstream dependency can hold shutdown indefinitely. Each operation should have its own deadline, and the shutdown coordinator needs an overall deadline.

## 14. Stopping queue consumers and handling unfinished messages

For message queues or stream consumers, safe stopping requires distinguishing:

- Messages not yet received.
- Messages received but not yet processed.
- Messages currently being processed.
- Messages processed but not yet committed/acked.
- Messages already committed/acked.

If the process stops after processing but before acking, the message may be redelivered. Handlers need to be idempotent or use appropriate transaction/ack semantics to avoid duplicate side effects.

A common strategy is to stop polling for new messages, finish or cancel in-flight messages according to the deadline, commit offsets/acks once results are durable, and then close the consumer. Details depend on the broker's delivery guarantees.

## 15. Deadlines and grace periods

A grace period is the window of time the environment grants a process to stop orderly before forcing termination. The deadline should be passed in from the outside and counted down across shutdown steps.

Example:

~~~text
shutdown_deadline = now + grace_period

stop_admission()
remaining = shutdown_deadline - now
drain_in_flight(remaining)

remaining = shutdown_deadline - now
cleanup_resources(remaining)

if now >= shutdown_deadline:
    report_incomplete_shutdown()
~~~

Each subsystem should not start a fresh full timeout of its own, as the total time could exceed the grace period. Use one shared deadline and compute remaining time.

Leave headroom for scheduler delay, log flushing, and process exit. If the application's grace period is longer than what the environment permits, the application may be killed before cleanup completes.

## 16. Signals and OS control notifications

Some OSes provide signals or control notification mechanisms to tell a process it needs to stop, reload, or handle another event.

On Unix-like systems, signals such as SIGTERM are commonly used to request an orderly exit; SIGINT is usually tied to a terminal interrupt request; SIGKILL is a forced termination that a process cannot catch or delay. On Windows, console control events and service control notifications have their own semantics.

Do not assume every OS has the same signals, handling capabilities, or ordering. Handlers in signal context are restricted in which operations are safe; typically they should only record a flag or send a notification to a control loop, then perform cleanup in normal context.

## 17. Service managers and supervisors

A service manager or process supervisor can manage starting, stopping, restarting, and health of a process. It may send a graceful stop request, wait for a period, and then force terminate if the process does not exit.

The application needs to know:

- The mechanism for receiving stop notifications.
- The grace period and deadline.
- Whether it will be restarted automatically.
- Whether the process runs as a daemon/service.
- Working directory, identity, and environment during shutdown.
- Whether there are pre-stop or post-stop hooks.
- How logs and exit status are collected.

A supervisor's restart policy does not replace shutdown correctness. If the process exits with an error, the supervisor may restart it; if shutdown hangs, it may force kill. Avoid restart loops caused by shutdown or cleanup always failing.

## 18. Container orchestrators and deployment termination

In container/orchestrator environments, an instance may be asked to terminate during rollouts, scale-downs, rescheduling, or node drains.

A typical cycle includes:

1. The instance is marked to receive no new traffic.
2. Lifecycle hooks or stop notifications are sent.
3. The process begins quiescing and draining.
4. When the termination grace period expires, the runtime may send a force kill.
5. The container is marked terminated and resources are reclaimed.

Readiness and endpoint removal may not happen instantaneously across all components. Propagation delays can exist between the control plane, load balancers, and service discovery. The application must handle late-arriving requests during the drain phase.

Do not rely solely on pre-stop hooks; the process still needs to react to termination signals and have a fallback deadline.

## 19. User requests and application interfaces

Desktop, CLI, or interactive tools can receive stop requests from users:

- Closing a window.
- Selecting Exit/Quit.
- Pressing Ctrl+C.
- Selecting Cancel for an operation.
- Sending a stop command through an admin interface.

Distinguish closing a single view from terminating the entire application. Closing one window might only stop a subsystem; a CLI receiving Ctrl+C might request stopping the whole process or only canceling the current command depending on the contract.

If confirmation is needed before exiting due to unsaved data, a UI can prompt the user. However, a non-interactive service usually cannot wait for a dialog; it needs an automatic policy such as flushing, checkpointing, or aborting by the deadline.

## 20. Internal stop conditions and prioritizing data safety

Stop conditions can arise from business state:

- Quota or operation limit reached.
- No more data remaining.
- Invariant violation detected.
- Consistency of results can no longer be guaranteed.
- Transaction needs to roll back.
- Credentials expired or permissions revoked.
- Critical dependency disconnected for too long.

Not every error requires terminating the process. Some errors should only fail a single request; others might disable a feature; severe errors might require failing fast across the entire process.

Policy should classify errors by blast radius and recoverability. Continuing to run after an error that breaks invariants can be more dangerous than a controlled shutdown.

## 21. Operation cancellation vs. process shutdown

Cancellation usually targets a specific operation. Shutdown targets the lifecycle of a component or the entire application.

A request canceled by a client can stop the corresponding query or computation, but should not close the shared connection pool. A job whose deadline expires can be canceled while the worker continues taking other jobs.

Cancellation propagation needs to define:

- Do child operations inherit the parent's token/deadline?
- Can cancellation happen after commit has started?
- Can the operation roll back?
- Is cancellation treated as an error?
- Are there cleanup/finally actions that must still run?
- Are resources released before reporting the operation as canceled?

Cancellation is typically cooperative; if an operation is in a blocking API that does not support cancellation, a timeout, interrupt, or contract-compliant resource close is needed.

## 22. Stopping threads, tasks, and event loops

A thread or task needs a way to receive a stop request and exit a wait. Setting a stop flag alone is insufficient if the thread is waiting indefinitely on a socket, queue, or condition variable.

Ways to wake up:

- Cancellation-aware wait.
- Finite timeout followed by checking the token.
- Enqueueing a sentinel/poison message.
- Signaling a condition/event.
- Closing a channel or socket if the contract allows.
- Sending a wake-up event to the event loop.
- Canceling timers and preventing new callbacks.

For event loops, shutdown needs to stop registering new events, decide whether to process or drop queued events, wait for in-flight callbacks, and close selectors/handles. Do not stop the event loop before cleanup tasks that depend on it finish.

## 23. Child processes and process trees

A parent process may spawn child processes, helpers, or subprocesses. When the parent shuts down, it must decide whether children will:

- Continue independently.
- Receive a stop request.
- Be waited on to finish.
- Be terminated when the deadline expires.
- Be handed off to another supervisor.

Not every child terminates automatically when the parent exits; behavior depends on the OS, process groups/job objects, handles, and supervisors. If a child keeps a pipe or file handle open, the parent may wait for an EOF that never arrives.

Manage process groups/trees, reclaim handles, read any needed stdout/stderr to completion, and avoid leaving zombie/orphan processes according to platform semantics.

## 24. Cleanup and resource release ordering

Cleanup must occur in dependency order. Components that create or depend on a resource usually must stop before the underlying resource is closed.

A conceptual sequence:

1. Stop admission and new work generators.
2. Stop schedulers, timers, and producers.
3. Drain in-flight requests/tasks/messages.
4. Stop workers and callback sources.
5. Flush logs, telemetry, and buffered output.
6. Commit/roll back transactions or save checkpoints.
7. Close pools, connections, files, and device handles.
8. Release runtime resources and modules.
9. Record the shutdown result and exit the process.

The real order depends on the dependency graph. For instance, a logger needs to stay alive until after other subsystems finish logging; an event loop may need to stay alive to run cleanup callbacks; database connections must be kept until the last transaction completes.

## 25. Cleanup must be bounded and handle errors

Cleanup can also fail or hang:

- Network close waiting on a peer.
- Log flush blocking due to disk or network.
- Cleanup callback throwing an exception.
- Resource already closed earlier.
- A subsystem depending on a subsystem that already stopped.
- A lock held by a thread that is no longer making progress.

Define which cleanup steps are best-effort, which are mandatory, and which errors change the exit status. Each step needs an appropriate timeout; an error in one step should not inadvertently skip all remaining cleanup if it is still safe to proceed.

Cleanup should be idempotent and record its outcomes. Do not hide all errors with an empty catch-all; also do not let a minor error block releasing other critical resources.

## 26. Force termination and the limits of cleanup

Force termination ends a process without waiting for cooperative cleanup. This can happen when:

- The grace period expires.
- The OS or supervisor forces termination.
- The process is killed by an operator.
- The runtime hits an unrecoverable fatal condition.
- The host or machine powers off abruptly.
- The process is terminated by the OOM killer or a resource enforcement mechanism.

In such cases, finally handlers, destructors, atexit hooks, or shutdown callbacks may not run. Do not rely on exit-time cleanup to guarantee critical data is durably written.

Designs must use transactions, write-ahead logs, atomic file replacement, checkpoints, idempotent message handling, and startup recovery to withstand sudden process death.

## 27. Repeated stop requests and escalation

A supervisor may send stop requests multiple times or escalate enforcement when a process fails to exit.

A policy might be:

- The first request begins graceful shutdown.
- Subsequent requests remind of the deadline or raise urgency.
- Near the end of the grace period, the coordinator drops non-essential work.
- When the deadline expires, the environment force-terminates.
- After restart, the system recovers from checkpoints or durable state.

Applications should avoid resetting the shutdown deadline every time a duplicate request arrives. If every request extends the timeout, the process might never exit. If a new request is more severe, the policy should allow controlled escalation.

## 28. Exit status and shutdown reason

When a process finishes, the OS or supervisor typically receives an exit status or termination reason. This value helps distinguish:

- Normal completion.
- User-requested stop.
- Service manager-requested shutdown.
- Deadline expiration.
- Configuration or dependency error.
- Fatal error.
- Cleanup failure.
- Force-kill or crash.

Exit codes have limited range and platform-specific semantics. Do not try to encode every detail into a single integer; record the shutdown reason, correlation ID, and cleanup summary in logs/telemetry before exiting.

Do not return exit success if work was not durably saved or shutdown failed at a mandatory step. Conversely, a normal stop request from a supervisor is not necessarily an application error.

## 29. Observability for stops and shutdowns

To investigate slow or incomplete shutdowns, record:

- Source of the stop request.
- Reason and timestamp when the request arrived.
- State transitions.
- Remaining deadline/grace period.
- Timestamp when admission stopped.
- Number of in-flight operations and remaining queue depth.
- Which tasks/workers have not finished.
- Cleanup steps currently running or failed.
- Resources released and resources still outstanding.
- Exit status or force-termination reason.

Useful metrics include shutdown duration, drain duration, in-flight count at stop start, pending queue count, cleanup failure count, and forced termination count. Do not write secrets or sensitive payloads into shutdown logs.

## 30. Testing stop conditions and stop requests

Test multiple sources and points in time:

- Stopping when the process is idle.
- Stopping while processing requests.
- Stopping mid-batch but after a checkpoint.
- Stopping while a transaction is committing/rolling back.
- Multiple nearly simultaneous stop requests.
- Requests arriving after shutdown has already begun.
- Deadline expiring during drain.
- Cleanup step hanging or failing.
- Workers blocked on queues/sockets.
- Child processes not yet exited.
- Queues with unacknowledged messages.
- Force termination before cleanup completes.
- Restart and recovery after the process is killed.
- Rolling deployment of multiple instances simultaneously.

Verify data correctness, exit time, resource leaks, and ability to accept traffic after rollout. Simply testing graceful shutdown when a process is idle does not prove shutdown is safe under load.

## 31. Process for designing a stop policy

1. Identify the scope to stop: operation, worker, subsystem, application, or process.
2. List internal stop conditions and stop requests from each environmental source.
3. Classify advisory, graceful, cancellation, deadline, and forced termination.
4. Define the state machine and valid transitions.
5. Choose stop tokens/events and mechanisms to wake blocked components.
6. Identify safe points for each type of work.
7. Stop admission before draining.
8. Specify how queues, messages, and transactions are completed, canceled, or checkpointed.
9. Propagate one shared deadline across shutdown steps.
10. Define cleanup ordering according to the dependency graph.
11. Make stop requests and cleanup idempotent.
12. Define policy when cleanup errors occur or deadlines expire.
13. Manage child processes, threads, tasks, and callbacks.
14. Log shutdown reason, duration, and outstanding work.
15. Test graceful shutdown, repeated requests, timeouts, force kills, and recovery.

## 32. Misconceptions to avoid

**"A stop request means the process must exit immediately."** No. It may initiate quiescing, draining, and cleanup before process termination.

**"A stop condition and a stop request are the same thing."** No. A condition is a criterion; a request is a signal/demand that causes a component to consider transitioning state.

**"Setting a stop flag is enough."** No. Blocked threads need to be woken up; child tasks and subsystems need propagation.

**"Stopping workers means the service has stopped taking work."** No. Listeners, schedulers, or consumers may keep generating work.

**"Draining can wait indefinitely."** No. Deadlines and policies for hung operations are required.

**"All signals can be handled the same way."** No. OSes and signal/control mechanisms have different semantics, handler capabilities, and constraints.

**"Cleanup always runs when a process ends."** No. Force termination, crashes, or power loss can bypass cleanup handlers.

**"A stop request only arrives once."** No. Requests may repeat or arrive concurrently from multiple sources; idempotency and escalation policies are needed.

**"Closing the connection pool before draining is safe."** No. In-flight operations may still need connections to complete or roll back.

**"An exit code of success proves all data was saved."** No. Durability/recovery semantics and shutdown evidence are required.

**"Container termination is only the orchestrator's concern."** No. The application must respond to requests, readiness, deadlines, and force termination.

## 33. Key takeaways

Voluntary stopping and stop requests from the environment are two parts of the same lifecycle policy. A program needs to know which conditions cause it to stop work, which sources can request a stop, and how to finish safely within the allotted time.

Remember:

1. **Distinguish conditions from requests:** one is a criterion, the other is a signal/request.
2. **Define the scope:** cancel an operation, stop a worker, shut down a subsystem, or terminate a process.
3. **Use cooperative stopping:** record the request and check at safe points.
4. **Propagate requests thoroughly:** wake blocked threads/tasks and stop admission on all entry paths.
5. **Design a state machine:** quiesce, drain, cleanup, stopped, or forced.
6. **Make it idempotent and handle races:** multiple sources may send duplicate or concurrent requests.
7. **Use a shared deadline:** the grace period must cover both draining and cleanup.
8. **Withstand force termination:** critical data needs transactions, checkpoints, and recovery, not reliance on cleanup hooks.
9. **Observe and test:** record reasons, transitions, outstanding work, cleanup results, and exit status.

A runtime capable of reliable stopping must transition from normal operation to a controlled exit state while knowing its limits when the environment stops waiting. When conditions, request sources, deadlines, and cleanup responsibilities are clearly defined, programs can exit much more safely whether running standalone, under a supervisor, in a container, or across a distributed system, independent of programming language.
