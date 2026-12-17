# Synchronous, Event-Driven, and Task-Oriented Execution Models

## 1. What Does an Execution Model Describe?

When software operates, operations must not only be computed correctly, they must also be **triggered, ordered, awaited, and completed** in a specific manner. Some programs perform steps sequentially before returning a result; some systems react upon receiving event notifications; some systems break work into tasks to schedule and track independently. These are common perspectives on **execution models**.

This lesson belongs to the **Execution Models** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Languages** module. Within this scope, *runtime* refers to the mechanisms enabling **programs and software in general** to execute: initialization, dispatching handlers, scheduling, waiting on I/O, state management, error propagation, or using resources as needed. These concepts are not tied to the runtime, syntax, or threading model of any single programming language.

The three organizational styles analyzed in this lesson are:

- **Synchronous:** the caller proceeds along a sequence depending on the current call completing and returning a result.
- **Event-driven:** an event signals that something has occurred, triggering the corresponding handler component.
- **Task-oriented:** work is represented as units that can be scheduled, dispatched, tracked, and completed.

These are **not three mutually exclusive system types**. An event handler can invoke synchronous functions; an event can spawn tasks; a task can wait on synchronous calls or emit events upon finishing. One must also distinguish the **work organization model** from whether the CPU physically executes in parallel.

After this lesson, learners will be able to describe execution flows, compare waiting and processing order, distinguish events from tasks, explain the effects of failures and high load, and choose ways to combine models to fit requirements.

## 2. Foundational Terms and Key Differences

Several questions help identify a model:

| Question | Synchronous | Event-Driven | Task-Oriented |
| --- | --- | --- | --- |
| **What initiates work?** | Caller actively invokes the next operation. | An event is detected or received. | A task is created and handed to an execution mechanism. |
| **Observed unit?** | Call / function / step within a processing flow. | Event and event handler. | Task with its own state and lifecycle. |
| **Must the requester wait?** | Usually waits for the call to finish before advancing past the call site. | Not necessarily; event emitter and handler can be decoupled. | Not necessarily; can wait, poll status, or receive result notifications. |
| **Who decides what runs next?** | Control flow and prior call outcome. | Event dispatcher or handler registration mechanism. | Task scheduler/coordinator, queue, or workers. |
| **Familiar example** | Read config completely before initializing service. | On new connection, run connection-accept handler. | Enqueue file for conversion so a worker processes it. |

An **event** is information that *a situation has occurred* or *a condition has changed*, such as "request received," "device signaled data," or "I/O completed." A **task** is *a unit of work to be performed*, such as "generate thumbnail" or "compile report." An event may lead to multiple tasks; a task may emit multiple events.

The term **task** is also used in operating systems, concurrency libraries, schedulers, and distributed processing systems with specific meanings. In this lesson, *task* is understood broadly as **a unit of work that a runtime/system mechanism can schedule**; do not equate it with an OS thread, a process, or a dedicated CPU.

## 3. Synchronous Execution: The Next Step Depends on the Previous Step's Result

### 3.1. Control Flow

In a synchronous call chain, the caller requests an operation and typically proceeds to the next dependent step only after the call returns. This produces a sequential dependency relationship that is easy to read and reason about.

~~~mermaid
sequenceDiagram
    participant A as Application Flow
    participant B as Operation B
    participant C as Operation C
    A->>B: Call B
    activate B
    B-->>A: Result B or error
    deactivate B
    A->>C: Call C based on Result B
    activate C
    C-->>A: Result C or error
    deactivate C
~~~

Language-independent logic example:

~~~text
raw_input = read_config_file()
config = validate(raw_input)
connection = initialize_connection(config)
return connection
~~~

Validation needs file reading finished; connection initialization needs a valid config. A synchronous chain expresses those dependencies directly.

**Note:** synchronous does not mean "everything on the machine must stand still." While one thread waits on I/O, the operating system can still run other threads/processes. A multithreaded system can have many synchronous call chains occurring concurrently. **Synchronous describes how a caller coordinates with an operation**, not thread count or CPU core count.

### 3.2. Waiting and Errors

In a wait-for-result network read, the calling thread may block while awaiting data or readiness. However, *synchronous* and *blocking* are not completely synonymous: an operation may return a result/error immediately, or employ different waiting mechanisms depending on implementation. The core point remains that **control flow does not cross the dependency point before obtaining the required result**.

When call B fails, the caller receives the error or failure value right at the call site. This simplifies sequential error handling and cleanup; on the flip side, a slow dependent step lengthens the **critical path** of the entire request.

In an example with three strictly dependent steps taking 20 ms, 80 ms, and 30 ms respectively, total sequential time is roughly **130 ms** excluding overhead. One cannot make the third step run earlier merely by renaming calls to asynchronous if its input genuinely depends on the second step.

### 3.3. When Does It Fit?

Synchronous flow works well for system initialization, strictly ordered data validation, short transactions, or steps with clear sequential dependencies. When used in multi-user request handling or interactive UIs, watch out for long waits, timeouts, and threads/memory held while waiting.

## 4. Event-Driven Execution: Reacting When Something Happens

### 4.1. Event Sources, Queues, and Handlers

An event-driven system centers on **detecting or receiving events** and then triggering one or more registered handler components. Event sources can be users, devices, timers, the operating system, the network, or another software component.

~~~mermaid
flowchart LR
    S["Event source<br/>UI, timer, I/O, sensor"]
    Q["Event queue / dispatcher<br/>if architecture uses one"]
    H1["Handler A"]
    H2["Handler B"]
    S -->|"Emit event"| Q
    Q -->|"Select handler"| H1
    Q -->|"Select handler"| H2
~~~

The diagram depicts one common implementation; **not every event requires a queue**. Some systems invoke handlers inline within the event-emitting flow, while others route events through a loop, broker, or communication stream. Depending on design, a single event can be delivered to one handler, multiple handlers, or dropped if no subscriber is registered.

Logic example:

~~~text
on_event("new_file", info):
    validate_file(info)
    update_list(info)

on_event("connection_closed", conn):
    record_status(conn)
~~~

This snippet illustrates **how reactions are declared** per event type; it does not imply the two handlers run in parallel or that a platform provides specific features.

### 4.2. Event Loop and Execution Timing

A common implementation is an **event loop**: pull ready events or work items from a source/queue, invoke the appropriate handler, and repeat. When a single thread processes handlers sequentially, a handler performing long CPU calculations or blocking I/O can delay other events.

~~~text
while system_is_running:
    event = wait_or_fetch_ready_event()
    if event exists:
        invoke_matching_handler(event)
~~~

**Event-driven does not automatically mean asynchronous, non-blocking, or single-threaded.** Some systems dispatch handlers across multiple workers; some handlers perform synchronous calls; some use non-blocking I/O completion notifications to avoid holding a waiting thread. Inspect the actual execution mechanism to know what happens.

### 4.3. State, Ordering, and Event Overload

Events often arrive at unpredictable times. Designers must therefore answer:

- Does the handler need to track **current state**, and can it receive duplicate events?
- Will closely arriving events be processed in emitter order? If the system has multiple queues/workers, what ordering is guaranteed?
- If events arrive faster than processing capacity, does the queue grow unbounded, get bounded, coalesce events, or apply **backpressure**?
- If a handler fails, is the event retried, routed to dead-letter storage, or lost?
- If the handler causes side effects like writing records or sending notifications, does it require deduplication?

For instance, an app receiving rapid "temperature changed" events might only keep the latest value instead of processing every stale event. Yet a "transaction created" event cannot be dropped arbitrarily. **The business meaning of the event** dictates retention, coalescing, ordering, or retry policies.

### 4.4. When Does It Fit?

Event-driven design fits user interfaces, sensor data streams, high-connection network servers, status notifications, or components wanting to react without directly calling every consumer. The trade-off is that control flow spreads across multiple handlers, making tracing order and state more complex than a linear call chain.

## 5. Task-Oriented Execution: Turning Work Into Schedulable Units

### 5.1. Tasks Have Their Own Lifecycle

In the task-oriented model, software represents work as a **task/job/work item**, potentially accompanied by input data, priority, deadline, retry policy, and result retrieval. A coordinator selects eligible tasks to run; workers or execution engines perform the work.

~~~mermaid
flowchart LR
    A["Task creator"] --> Q["Queue / scheduler"]
    Q --> W1["Worker 1"]
    Q --> W2["Worker 2"]
    W1 --> R["Result / status"]
    W2 --> R
~~~

Tasks may live inside one process, a thread pool, or across different machines. A **worker** is also not necessarily a separate process or machine; it is simply the entity assigned to execute work in the architecture under consideration.

An illustrative lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Pending: create task
    Pending --> Running: granted execution turn
    Running --> Succeeded: completed
    Running --> Failed: failed
    Running --> Pending: retry if allowed
    Pending --> Cancelled: cancelled before running
    Running --> Cancelled: cancellation accepted
    Succeeded --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

This is a general model; not every system supports cancelling a running task or undoing side effects that already occurred. Some runtimes discard state once a process exits; others persist task state in durable storage.

### 5.2. Scheduling Patterns

- **Sequential:** run task A then B when B needs A's result.
- **Independent:** tasks without mutual dependencies can become ready concurrently.
- **Priority-based:** latency-sensitive tasks get prioritized if the scheduler supports it, though starvation of low-priority tasks must be watched.
- **Time-based:** tasks trigger periodically or on a schedule if the platform has timers/schedulers.
- **Dependency graph:** multiple tasks have before/after constraints, e.g., B and C start only once A finishes.

Example:

~~~text
task_A = create_task("read_data")
task_B = create_task("compute_stats", depends_on=[task_A])
task_C = create_task("build_chart", depends_on=[task_A])
run_eligible_tasks()
wait_for_B_and_C_if_results_needed()
~~~

This is pseudocode about work relationships, not prescribing an API or syntax. If B and C are independent after A, the system **can potentially** overlap them; whether they run in parallel across multiple cores still depends on worker count, scheduling policy, and hardware.

### 5.3. Tasks Do Not Automatically Create Reliability

Putting work into a queue does not automatically guarantee once-only processing, zero loss, zero duplication, or timely completion. If a process dies mid-execution, the mechanism must define whether the task is reassigned, marked failed, or dropped. In acknowledged queues, a task may be redelivered after a crash, creating the possibility of **duplicate processing**.

A reliable task system usually must be actively engineered per requirements: durable persistence (if needed), completion acknowledgments, retry caps, stuck-task detection, worker concurrency limits, result storage, and **idempotency** for repeatable operations. These properties depend on product/architecture, not defaults of every task runtime.

### 5.4. When Does It Fit?

Task-oriented execution suits long-running work, background processing, splittable jobs, independent parallelizable computations, or multi-step workflows needing individual status visibility. For deadline-sensitive or memory-heavy tasks, the coordinator must avoid spawning more concurrent tasks than resources allow.

## 6. One Scenario, Three Ways to Organize It

Consider a service accepting an **image file** and generating a *thumbnail*. Steps include: receiving the file, validating it, converting the image, saving the output, and reporting status. The three approaches below describe organization, without prescribing implementation in any language.

### 6.1. Synchronous Chain

~~~text
on_request(file):
    validate_file(file)
    thumbnail = convert(file)
    save_image(thumbnail)
    return_result("completed")
~~~

The requester receives completion only after the entire chain finishes. This flow is easy to grasp, but response time includes both conversion and storage. If processing takes long, consider timeouts, resources held while waiting, and user experience.

### 6.2. Event-Driven Reaction

~~~text
on_event("file_received", info):
    if is_valid_file(info):
        emit_event("thumbnail_needed", info)

on_event("thumbnail_needed", info):
    create_and_save_thumbnail(info)
    emit_event("thumbnail_ready", info)
~~~

Processing flows are triggered by state changes. Even though the event emitter can finish early, one must define how events are delivered and persisted, how long handlers may run, ordering rules, and where errors are reported.

### 6.3. Task-Based Delegation

~~~text
on_request(file):
    validate_file(file)
    task_id = enqueue("create_thumbnail", file)
    return_result("accepted", task_id)

worker_receives_task(task):
    thumbnail = convert(task.file)
    save_image(thumbnail)
    record_status(task, "completed")
~~~

The requester gets an **acceptance confirmation**, not confirmation that the task has finished. There must be a way to query status or receive result notifications, and handling for worker crashes, task timeouts, or full queues.

All three styles can **combine**: an incoming request is an event; the handler runs synchronous validation; if valid, the handler creates a task; a worker executes a synchronous chain and emits a "completed" event. Combining them creates no contradiction because each mechanism addresses a different facet.

## 7. Synchronous, Asynchronous, Concurrent, and Parallel

These terms are often conflated:

| Term | Meaning Considered Here | What Not to Automatically Infer |
| --- | --- | --- |
| **Synchronous** | Caller needs the operation's result before crossing the dependency point. | That the whole system has only one thread or does nothing else. |
| **Asynchronous** | Caller can continue without waiting for the final result; result arrives via completion callback, notification, or status polling. | That the task definitely runs on another CPU or runs faster. |
| **Concurrent** | Multiple tasks make progress over a time period; execution turns may interleave. | That they always execute instructions at the exact same instant. |
| **Parallel** | Multiple tasks genuinely execute simultaneously on distinct processing resources. | That they do not contend on memory, data, I/O, or need synchronization. |
| **Blocking** | Calling entity must wait on a condition/result before continuing work at the wait site. | That the entire program or OS halts execution. |

For example, on **a single event-loop thread**, task A can issue non-blocking I/O, after which the event loop handles task B while A waits for results. A and B make interleaved progress (**concurrent**), yet two instruction streams of theirs do not necessarily run **in parallel**. If A performs heavy CPU computation without yielding to the event loop, B must wait. With multiple workers across multiple cores, parts of the work can genuinely execute in parallel.

Jobs can also contain **synchronous calls inside a broader asynchronous flow**. For instance, a background task pulls input from a queue, then sequentially validates, computes, and saves data. "Dispatched asynchronously" and "processed synchronously internally" are both true.

### Who Actually Schedules?

Runtime mechanisms can decide which event runs first, which logical task runs, or which worker picks up work. The operating system schedules **OS threads and processes** onto CPUs; hardware executes instructions. A logical task may run on an existing thread, migrate across execution turns, or execute in another process depending on the runtime.

Thus, creating more tasks does not create more cores; adding queues does not shrink total computation; and using an event loop does not bypass CPU, memory, or I/O device limits.

## 8. Ordering, State, Failures, and Reliability

### 8.1. Processing Order Must Match Requirements

A synchronous call chain directly expresses an ordering relationship within the calling flow: B starts only after call A returns, if written that way. However, if A and B are two independent requests on separate threads, there is no automatic global ordering.

With events and tasks, order also depends on **emitters, queues, worker counts, replay mechanisms, locks, and dependencies**. Never assume "submitted earlier always finishes earlier" when multiple workers process work or when a task retries.

For instance, given two events "update shipping address" and "confirm order," the program must enforce which order is business-valid. Simply having a queue does not guarantee correct ordering across all producers.

### 8.2. When a Step Fails

| Model Considered | Where Can Errors Occur? | What Must Be Designed? |
| --- | --- | --- |
| **Synchronous** | Returned immediately at call site, or thrown up the call stack depending on environment. | Stop dependent steps, cleanup, timeouts, controlled retries. |
| **Event-driven** | Inside handler, event ingestion channel, or event delivery/dispatch. | Record errors, retry or dead-letter events, trace event chains. |
| **Task-oriented** | Inside worker, scheduler, queue, state store, or result retrieval. | Detect failed/stuck tasks, cap retries, update state, prevent duplicate side effects. |

If a task sends a notification successfully but crashes before recording completion status, the coordinator may redeliver the task. Retrying **can send duplicates**. The system must design idempotency, deduplication keys, or suitable business safeguards. A "failed" status label also does not prove zero side effects occurred.

### 8.3. Timeouts and Cancellation

A caller timing out may **only stop waiting for the result**, while the underlying operation keeps running. Likewise, a task cancellation request may arrive after the task has already started or written side effects. Define where cancellation authority lives, when cancellation can take effect, how resources are released, and how half-finished states are avoided.

For workflows with multiple dependent steps, set time bounds on both the overall chain and individual operations as needed, rather than allowing any step to wait indefinitely. Also distinguish **cancelling unstarted work**, **halting in-flight processing**, and **reverting side effects already committed**: these three are not equivalent.

## 9. Load Capacity and Performance Impact

A core principle is that **when work arrives faster than it can be processed, a throttling/regulation policy is mandatory**. Switching to event-driven or task-oriented models only changes how work is arranged and awaited; it does not give CPU, RAM, network, or disk infinite capacity.

### 9.1. Example of Arrival Rate vs. Processing Rate

Suppose average arrival is **100 requests/second**, while the current system can only process **80 requests/second**. If inflow continues at that pace, the backlog grows by roughly **20 requests every second** under simplified conditions; after 60 seconds, around **1,200 unresolved requests** accumulate. Queues absorb short bursts, yet **cannot solve sustained overload exceeding capacity**.

Measures commonly considered:

- **Admission control:** cap pending requests or queued tasks; reject cleanly with feedback under overload.
- **Backpressure:** signal producers to slow down or pause.
- **Concurrency limits:** avoid launching more active jobs than resources permit.
- **Prioritization or coalescing:** apply only when business semantics accept dropping/merging stale work.
- **Increasing capacity:** add workers/resources or reduce per-unit work cost; measure first to see whether the bottleneck is CPU, I/O, or downstream dependencies.

### 9.2. Latency and Throughput

**Latency** is the duration a single request/job takes from the chosen start point to its result. **Throughput** is the number of jobs completed per unit of time. The two metrics are related but distinct.

An API accepting jobs via a queue may respond "accepted" very quickly, yet **business completion time** still includes queue wait time, execution, and saving/delivering results. Therefore, when measuring, separate at least:

1. Time to return acceptance acknowledgment.
2. Time spent waiting to execute.
3. Execution and dependency time.
4. Time from initial request until the true result is ready.

Never conclude a task-oriented model is "faster" simply by comparing its acknowledgment time against the final result time of a synchronous model.

## 10. Choosing and Combining Models in Practical Design

| Need | Organizational Style to Consider | What Must Be Checked |
| --- | --- | --- |
| Short sequence of steps with clear data dependencies | Synchronous calls with error handling at call site. | Does blocking wait stretch the response path? |
| Reacting to UI actions, device interrupts, connections, or status notices | Event-driven. | Are handlers too long; are ordering and queues bounded? |
| Long or deferrable jobs, such as image processing or report generation | Background stateful tasks. | Who consumes results; what if queue is full; can worker failures retry safely? |
| Processing many independent data slices | Multiple coordinated tasks with concurrency bounds. | Is the bottleneck CPU, memory, or I/O? How are results aggregated? |
| System with multiple components needing independent reactions | Events for notifications, tasks for performing substantive work. | Duplicate events, state tracking, data boundaries, per-component failures. |
| Hard-deadline control | Control flow / task schedule engineered for target system timing bounds. | Must verify worst-case execution time, interrupts, priorities, resources, and fault behavior. |

### A Hybrid Architecture

Suppose a program handles requests to send notification emails after an order is confirmed:

~~~mermaid
flowchart TD
    A["Order confirmation request"]
    B["Synchronous validation<br/>and persist transaction state"]
    C["Event: order confirmed"]
    D["Task: send notification"]
    E["Worker sends notification"]
    F["Record result / emit completion event"]
    A --> B --> C --> D --> E --> F
~~~

Here, **business rules requiring upfront confirmation** run in a synchronous chain; **notice that state changed** is published as an event; **sending the notification**, which can take time or need retries, becomes a task. If correctness demands persisting state and emitting the event never diverge upon crashes, choose an appropriate persist/publish mechanism; a simple diagram does not automatically guarantee consistency.

On local machines, embedded devices, or remote servers, the combination principles remain similar, though implementations differ. An event loop might be a firmware loop; a task might be an RTOS work unit; or events/tasks may travel between services over a network. Do not equate these organizational patterns with one programming language or one specific runtime product.

## 11. Diagnosing Incidents by Execution Model

When results are delayed, lost, or duplicated, first trace the **path of work** and where it is waiting.

| Symptom | Hypothesis to Verify | Useful Observations |
| --- | --- | --- |
| Synchronous request responds slowly | Slow dependent call, lock contention, I/O, or prolonged computation. | Per-step timing, error logs, thread states, I/O. |
| Event-driven UI stutters | Handler holds event loop thread too long or queue is backing up. | Handler duration, queue depth, time from emit to execution. |
| Task accepted yet waits very long to run | Insufficient workers, concurrency cap, low priority, or queue backlog. | Queue wait time, pending/running task counts, worker capacity. |
| Task executed twice | Redelivery after timeout/crash, retry, or two producers creating work. | Task ID, attempt count, acknowledgments, side-effect traces. |
| Handlers and tasks yield inconsistent results across runs | Shared state, ordering, timing, and race conditions. | Timelines with timestamps, correlation IDs, locks, and version state. |

Measurements should separate **creation, start, wait, and completion timestamps**, while carrying a correlation ID linking calls, events, and tasks of the same business operation. Looking only at an error at the end of the chain without tracing the trigger point can misdiagnose which layer caused the incident.

## 12. Self-Check Scenarios

**Scenario A.** A program sequentially reads a file, checks its content, and writes output; many other processes still run on the machine. Does this cease to be synchronous processing because the CPU switches among processes? **No.** The program's dependency chain remains synchronous; the operating system can interleave other processes.

**Scenario B.** An event loop uses a single thread to handle events. Handler A performs continuous CPU computation for 5 seconds without yielding; event B arrived after 1 second. Must B definitely be handled immediately? **No.** If the dispatch mechanism requires A to finish before pulling the next event, B must wait even though its data arrived.

**Scenario C.** A service accepts an invoice-sending task, returns a task ID, and a worker sends it later. Does the "accepted" response prove the invoice was sent? **No.** Distinguish queued, running, succeeded, and failed states.

**Scenario D.** There are two independent tasks and two workers, yet the device has only one CPU core. Can the two tasks progress concurrently? **Yes**, via interleaved scheduling. They cannot simultaneously execute two CPU instruction streams on that single core at the exact same instant under the simplified model considered.

**Scenario E.** A system emits an "order paid" event, creates a send-receipt task, and the worker emits a "receipt sent" event. Which model is this? **A combination of event-driven and task-oriented.** If handlers make synchronous calls internally, the synchronous model is also present at the operation level.

**Scenario F.** A queue receives 100 jobs per second while workers finish only 80, sustained for several minutes. Will increasing queue capacity provide a sustainable fix? **No.** Larger queues only stretch time until failure; incoming load must be shed/throttled, processing capacity increased, or controlled regulation applied.

## 13. Key Takeaways

**Synchronous** emphasizes *when the caller can proceed based on results*. **Event-driven** emphasizes *what happened and who needs to react*. **Task-oriented** emphasizes *what work needs doing, how it is scheduled, and how it is tracked*. All three models can coexist inside one program.

To analyze a runtime or software architecture, trace **trigger source → unit of work → queuing/waiting point → dispatch mechanism → execution site → result/error**. Then examine ordering, state, deadlines, resources, retry safety, and side effects. This lens applies equally to desktop programs, embedded devices, and remote distributed systems, **independent of programming language**.
