# Suspending and Resuming a Computation via Saved State

A computation does not always run continuously from start to finish. A program may need to wait for network data, yield the CPU to other work, pause for user confirmation, save progress before maintenance, or recover a long-running workflow after a process restart.

To resume at the exact right spot, the system must preserve **enough state to determine how far the work has progressed and what needs to be done next**. This state may exist solely in memory when a coroutine temporarily yields control, or be persisted as a durable checkpoint for recovery hours later or after a restart.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Exploring Runtime Independent of Programming Language**. Runtime here refers to the runtime of programs and software in general, not tied to a single language. Suspend and resume mechanisms can be implemented via continuations, coroutines, state machines, event loops, checkpoints, workflow engines, or operating system mechanisms. One must clearly distinguish **suspending a computation**, **saving state for recovery**, and **suspending an entire process**, as they preserve different kinds of state.

## 1. What Does Suspending a Computation Mean?

An executing computation can be described by two parts:

- **Current state:** data, local variables, intermediate results, execution position, call information, and required resources.
- **Remaining work:** the operations needed after the computation resumes.

When suspending, the program must retain or reconstruct both parts. When resuming, the executor restores appropriate state and runs the remainder.

~~~mermaid
flowchart TD
    A["Start computation"] --> B["Execute a portion"]
    B --> C{"Need to suspend?"}
    C -->|"No"| D["Continue execution"]
    D --> E{"Completed?"}
    E -->|"Not yet"| D
    E -->|"Yes"| F["Return result"]
    C -->|"Yes"| G["Record state"]
    G --> H["Wait for event / save checkpoint"]
    H --> I["Restore state"]
    I --> D
~~~

For example, an order-processing workflow includes these steps:

1. Receive request.
2. Validate data.
3. Wait for payment system confirmation.
4. Update inventory.
5. Send notification.
6. Return result.

After step 3, the program may need to wait for an event from the payment service. There is no need to keep a CPU busy spinning while waiting. The system only needs to preserve business state and information about the next step. Once confirmation arrives, it resumes from the appropriate step.

Key point: **suspending does not mean the program must save all of RAM**. It may only need to save a few values and a state code. How much state must be saved depends on the execution mechanism and recovery requirements.

## 2. What Types of State Define a Computation?

A computation can involve multiple layers of state:

| Component | Meaning | Example |
| --- | --- | --- |
| **Control position** | Points to the next operation or step. | Program counter, instruction pointer, state ID, workflow step. |
| **Local variables and temporaries** | Data created during execution. | Running total, parameters, query results. |
| **Call stack / frames** | Information about unfinished calls and where to return. | Function waiting for a child function to return a result. |
| **Heap / object graph** | Objects referenced by the computation. | Tree structures, task lists, request objects. |
| **Synchronization state** | Waiting status, locks, signals, or relationships among tasks. | Task waiting on I/O, cancellation token, dependencies. |
| **Environment state** | Conditions affecting outcomes. | Configuration version, tenant, permissions, locale, feature flags. |
| **External resources** | Resources currently used by the computation. | File handles, sockets, transactions, cursors, sessions. |
| **Completed results and side effects** | Changes that already occurred outside the computation. | Records written, requests sent, inventory deducted. |

Not everything needs to be saved the same way. Some items are serializable data; some are process-local references; some are external state that must be re-queried; and some must be undone or compensated.

### 2.1. Execution Position and Data Are Different

Knowing current variable values is insufficient to continue if the **next step** is unknown. Conversely, knowing the next step without intermediate data is also insufficient.

For example, summing a sequence of numbers after processing up to element 500 requires at least:

- The position of the next element.
- The accumulated sum so far.
- The data source or way to fetch the remaining elements.
- The corresponding computation rules and logic version.

Saving only the sum without the position could cause recomputing old data upon resumption. Saving only the position without the sum could force restarting from scratch.

## 3. Continuation: Saving the Remaining Work

A **continuation** is a representation of the remaining control of a computation: if resuming from here, which operations the program must execute and where to return after each step.

A continuation can be understood as a description of **"the rest of the program from a specific point."** Depending on the runtime, it can be represented by:

- An object holding a callback and required data.
- A resumable frame or stack.
- A state machine with corresponding state and data.
- A task/future object attached to a scheduler.
- A workflow record describing the next step.

Conceptual example:

~~~text
continuation = {
    next_step: "calculate_shipping",
    order_id: "ORD-2048",
    subtotal: 125000,
    address: saved_address,
    pricing_version: 3
}

when shipping_result_arrives:
    resume(continuation, shipping_result)
~~~

This is illustrative data. A real continuation does not necessarily look like this structure; it may hold references to frames, functions, or runtime data.

### 3.1. How Does a Continuation Differ from a Normal Callback?

A callback is usually just a function invoked when an event occurs. A continuation can encapsulate **the entire remaining control flow**, including data and return relationships. Callbacks can be used to implement continuations, yet the two concepts are not identical.

A multi-step nested computation may have many wait points. If each wait point had to be written manually with callbacks and manual data forwarding, control flow could become hard to read. Coroutines or async runtimes help express continuations in a more structured way.

## 4. Coroutines: Temporarily Yielding and Resuming

A **coroutine** is an execution unit that can pause at designated points and resume later. Unlike a regular function that always runs until returning or faulting, a coroutine can retain execution state across runs.

A coroutine can typically:

- Preserve local variables across suspension points.
- Voluntarily yield to a scheduler or wait for an event.
- Resume from where it paused once conditions are met.
- Return a final result or emit multiple values by design.

~~~mermaid
sequenceDiagram
    participant C as Coroutine
    participant S as Scheduler
    participant N as Event / I/O source

    C->>S: Run to wait point
    C->>C: Save state to resume
    C->>S: Suspend
    S->>N: Register event wait
    Note over C,S: Coroutine need not occupy CPU while waiting
    N-->>S: Event ready
    S->>C: Resume
    C->>C: Continue computation
    C-->>S: Complete or suspend again
~~~

Coroutines do not necessarily correspond to dedicated OS threads. Many coroutines can be scheduled over a single thread or a worker pool. When a coroutine waits for I/O, the runtime can save its state and run another coroutine.

### 4.1. Stackful vs. Stackless Coroutines

There are multiple ways to implement coroutines:

| Type | Characteristics | Trade-offs |
| --- | --- | --- |
| **Stackful** | Has its own execution stack or stack save/restore mechanism; can suspend from many points in the call stack depending on runtime. | Needs stack and context management; memory footprint can be higher. |
| **Stackless** | State is saved as structures/frames or state machines; suspends at transformed or declared points. | Easy to integrate with schedulers and manage many tasks, yet may impose constraints on suspend points and calling styles. |

This is a conceptual classification. A runtime may use a hybrid approach or custom optimizations. One cannot deduce stackful vs. stackless solely from user-written syntax.

### 4.2. Coroutines Differ from OS Threads

| Coroutine | OS thread |
| --- | --- |
| Scheduled by the runtime or a library. | Managed and scheduled by the operating system. |
| Can yield control at suspend points. | Can be context-switched by the OS per scheduling mechanisms. |
| Multiple coroutines can share one thread. | Each thread has its own OS execution state and stack. |
| Often well suited for many I/O-bound or lightweight tasks. | Can execute in parallel across multiple CPU cores if conditions allow. |
| Suspension is typically controlled by the runtime. | Context switches can happen outside cooperative points in application code. |

A coroutine may be resumed on a different thread if the runtime allows it. In that case, one should not assume thread-local state or thread affinity always remains intact. Thread-bound resources must be managed per the runtime's contract.

## 5. Async/Await and Suspension Points

Many runtimes provide an asynchronous notation so control flow reads closely to sequential code. Keywords or constructs similar to **async/await** typically mark a function capable of yielding control while waiting for a result.

Hypothetical example:

~~~text
async function process_order(order):
    validated = validate(order)
    payment = await request_payment(validated)
    stock = await reserve_stock(validated, payment)
    receipt = await create_receipt(validated, stock)
    return receipt
~~~

When encountering `await`:

1. If the result is already ready, computation may continue immediately.
2. If not ready, the runtime records the state required to continue.
3. The function temporarily returns control to the caller or scheduler.
4. When the async operation finishes, the continuation is scheduled.
5. Computation resumes at the step after `await`, consuming the result or propagating an error.

**Await does not necessarily create a new thread.** It typically marks a potential suspension point. How I/O, thread pools, or event loops execute depends on the runtime and the API invoked.

### 5.1. Why Does Async Not Mean Parallel?

Asynchronous means the program does not need to block the current control flow while waiting for a result. Parallel means multiple operations genuinely execute simultaneously on distinct processing units.

A single-threaded event loop can manage thousands of pending I/O operations while executing only one code segment at a time on that thread. Conversely, CPU-heavy computations may need worker threads/processes to run in parallel.

## 6. State Machines: Saving Business State Instead of Execution Stacks

Another approach is representing a computation as a **state machine**. Instead of saving a running call stack, the program saves an explicit state and transitions to the next state when an event arrives.

Order workflow example:

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Validating
    Validating --> AwaitingPayment: valid data
    Validating --> Rejected: invalid data
    AwaitingPayment --> ReservingStock: payment succeeded
    AwaitingPayment --> PaymentFailed: payment failed
    ReservingStock --> Completed: stock reserved
    ReservingStock --> Compensation: failed to reserve stock
    Compensation --> Failed
    Completed --> [*]
    Rejected --> [*]
    PaymentFailed --> [*]
    Failed --> [*]
~~~

Each state can be stored as a record:

~~~text
workflow_id: WF-9001
state: AwaitingPayment
order_id: ORD-2048
payment_reference: PAY-781
attempt: 1
version: 7
~~~

Upon receiving a payment event, a worker loads the record, checks `state`/`version`, and transitions state. This suits long-lived workflows needing recovery after restarts or continuation on another machine.

A state machine **does not save the raw call stack**. It saves business data and a state code so the program can determine the next action. Thus, state-transition logic must be designed explicitly.

### 6.1. When Are State Machines Useful?

- Multi-step processes waiting on humans or external services.
- Work spanning minutes to days.
- Requiring restarts without losing progress.
- Different steps processed by different workers.
- Needing audit trails of state history and transition reasons.
- Requiring retries, timeouts, and side-effect compensation.

The trade-off is that state counts and transition branches can grow quickly. Valid states, duplicate events, out-of-order events, and terminal states must all be modeled.

## 7. Checkpoints: Saving State for Later Recovery

A **checkpoint** is a state record at a point in time used to resume work after a pause or restart. Checkpoints can be stored in RAM, files, databases, object storage, or workflow management services.

A checkpoint may contain:

- Computation or workflow identifier.
- Next execution position/step.
- Input data and intermediate results.
- Logic or schema version.
- Dependencies that need reconnecting.
- Information about already-completed side effects.
- Metadata such as save timestamp, version number, and checksum.

~~~mermaid
flowchart TD
    A["Perform work"] --> B["Reach checkpoint boundary"]
    B --> C["Create state snapshot"]
    C --> D["Persist durably"]
    D --> E{"Process continues or stops?"}
    E -->|"Continues"| F["Use current state"]
    E -->|"Restart / failure"| G["Load checkpoint"]
    G --> H["Verify version and integrity"]
    H --> I["Restore dependencies and state"]
    I --> J["Resume work"]
~~~

A checkpoint is only useful if stored data is complete and can be read back reliably. Writing a partial snapshot before crashing can leave corrupt state; therefore, atomic writes, versioning, checksums, or proper commit protocols are usually required.

### 7.1. In-Memory Suspend vs. Durable Checkpoint

| In-memory suspend | Durable checkpoint |
| --- | --- |
| Keeps state in process/runtime memory. | Writes state to persistent storage. |
| Resumes quickly while process stays alive. | Recoverable after process or machine restarts. |
| Usually retains internal references and frames. | Requires representing state as storable and loadable data. |
| Lost if process dies without extra mechanisms. | Survives restarts, depending on storage durability. |
| Suitable for I/O waits and short-term scheduling. | Suitable for long jobs, workflows, and failure recovery. |

A coroutine suspended in RAM does not automatically become a restart-recoverable checkpoint. Either the runtime must provide dedicated serialization/restoration mechanisms, or the application must translate state into durable data.

## 8. Save the Entire Execution Context or Only Logical State?

This is a critical architectural decision.

### 8.1. Saving Execution Context

Some systems can snapshot execution state including stack, registers, heap, or virtual machine state. This allows resuming nearly from the exact stop point without manually writing a state machine.

However, an execution context can contain:

- Pointers to memory addresses meaningful only in the old process.
- Kernel handles or sockets that cannot be serialized directly.
- Stack frames tied to specific binary versions and ABIs.
- Held locks or synchronization state that cannot be safely restored.
- Callbacks, function pointers, or JIT code valid only inside a specific runtime instance.
- References to devices or resources that have vanished.

Consequently, full process/VM snapshots usually demand **identical compatible environments**, specialized restore engines, and clear limits on portable resources.

### 8.2. Saving Logical State

An application can save business values, the next step, and data needed to continue. On recovery, it recreates objects, reopens connections, queries external state, and schedules new tasks.

This requires more explicit design, yet tends to be more resilient across changes in processes, host machines, runtime versions, and memory layouts.

| Criterion | Snapshot execution context | Save logical state |
| --- | --- | --- |
| Proximity to stop point | Can preserve frames and memory nearly verbatim. | Resumes from defined business steps. |
| Portability across machines/versions | Usually tightly coupled to runtime and environment. | More portable if schema and logic are compatible. |
| OS resources | Needs special handle snapshot/restore or re-establishment. | Usually reopens or recreates resources. |
| Complexity | Snapshot engine can be complex with limitations. | Requires modeling state transitions and side effects. |
| Best fit | VM/process checkpointing in controlled environments. | Workflows, long-running jobs, business processes. |

## 9. Suspending for I/O vs. Voluntarily Yielding

Not all suspension points share the same cause.

- **Waiting for I/O:** computation needs results from files, networks, databases, or devices. The runtime can register an event wait and resume when data is ready.
- **Cooperative yield:** a task voluntarily yields so the scheduler can run other tasks.
- **Waiting for synchronization:** a task waits on a lock, event, semaphore, or condition.
- **Controlled pause:** the application pauses a process per user or supervisor request.
- **Checkpoint boundary:** the application saves state so it can resume after process shutdown.
- **OS process suspension:** the operating system stops scheduling a process/thread per platform mechanisms; this is a different layer from coroutine suspension.

| Cause | Need CPU to keep running that task while waiting? | Resume condition |
| --- | --- | --- |
| I/O pending | Usually no. | I/O completes or times out/errors. |
| Yield | No while task has yielded. | Scheduler picks task to run again. |
| Waiting for event/lock | Usually no if wait is not a busy-loop. | Event is signaled or lock becomes acquirable. |
| Business pause | Not necessarily. | User or system issues resume command. |
| Durable checkpoint | Process may have already exited. | Another worker or new process loads checkpoint. |
| OS process suspension | No, while process/thread is suspended. | OS or authorized actor resumes it. |

## 10. Process Suspension Differs from Coroutine Suspension

The operating system can suspend a process or thread. When it does, the OS retains state required to resume execution upon resumption, such as CPU and memory state under the platform model. The application typically does not have to manually turn every variable into a state machine.

Coroutine suspension, by contrast, is behavior orchestrated by the runtime at suspend points. The runtime saves necessary frames or continuations and can run other tasks on the same thread.

Business checkpointing is yet another layer: the application stores logical data recoverable after the process no longer exists.

~~~mermaid
flowchart TD
    A["Running computation"]
    A --> B["Coroutine suspend"]
    A --> C["OS suspends process/thread"]
    A --> D["Application writes durable checkpoint"]
    B --> B1["Runtime keeps continuation/frame"]
    C --> C1["OS keeps context per platform mechanism"]
    D --> D1["Storage keeps logical state"]
    B1 --> B2["Resume in compatible runtime"]
    C1 --> C2["OS continues process/thread"]
    D1 --> D2["New process/worker restores and continues"]
~~~

These approaches can be combined. For example, an application uses coroutines to wait for I/O inside a process, while periodically writing logical checkpoints to recover if the process gets terminated.

## 11. Where to Suspend? Safe Points and Consistency

A computation cannot always stop at just any arbitrary instruction. Pausing while data is mid-update can leave inconsistent state.

A **safe point** is a point where the runtime or application can pause, inspect, or transition state while preserving required invariants. Depending on the system, a safe point may be:

- After finishing a unit of work.
- After committing a transaction.
- When holding no critical locks.
- After finishing updates to a data structure.
- At an `await`/`yield` point supported by the runtime.
- After saving a checkpoint and confirming durable persistence.

For example, a money-transfer task should not checkpoint right after debiting account A but before crediting account B, unless transactions or recovery protocols guarantee consistency. Checkpoints should sit after commit, or workflows must save intermediate states along with compensating steps.

### 11.1. Checkpoints Consistent Across Multiple Components

If a computation spans multiple components, saving state of only one component may be insufficient. For instance, an app checkpoints "payment request sent" without saving the payment reference; after restart, it might re-send the request and create a duplicate charge.

Several techniques:

- **Atomic commit:** store state and related changes in the same transaction when supported.
- **Write-ahead log:** record intent or events before applying mutations.
- **Outbox pattern:** write events to emit inside the data transaction, then have a worker dispatch them later.
- **Idempotency key:** use an identifier so repeated operations do not produce duplicate side effects.
- **Saga/compensation:** store each step and compensating actions when a workflow cannot complete.

No checkpoint automatically guarantees exactly-once side effects on external systems. A coordination protocol between state persistence and external actions is required.

## 12. Resume: Restoring State and Continuing Properly

Upon resuming, the runtime or application must verify:

1. Is the checkpoint complete and intact?
2. Is the schema/state version supported?
3. Is continuation logic compatible with the current program version?
4. Do out-of-process resources still exist, or must they be reopened?
5. Do current permissions still permit continuing?
6. Did any new events arrive while the task was paused?
7. Is another worker already processing the same checkpoint?

A typical recovery procedure:

~~~text
checkpoint = load_checkpoint(work_id)

if not verify_integrity(checkpoint):
    stop_and_report_corrupt_state()

if not is_supported_version(checkpoint.schema_version):
    migrate_or_reject(checkpoint)

context = rebuild_runtime_context(checkpoint)
resources = reopen_required_resources(context)
reconcile_external_effects(checkpoint, resources)

claim = acquire_exclusive_work_lease(work_id)
if claim succeeds:
    continue_from(checkpoint.next_step, context)
else:
    avoid_duplicate_execution()
~~~

This is architectural pseudocode. In practice, one must handle races between loading the checkpoint and acquiring ownership; time-bounded leases and fencing tokens may be necessary if a stalled old worker keeps running.

### 12.1. Rebuilding Resources Rather Than Serializing Handles

File handles, sockets, mutexes, thread IDs, or database connections usually cannot be saved as numbers and reused after a restart. They belong to a specific process, OS, or connection session.

Typically, checkpoints store **resource descriptors** like file paths, record IDs, endpoints, or logical cursors. On resume, the program reopens or recreates resources, checks state, and continues.

A database cursor may expire; a socket may disconnect; a file may have changed. Recovery must include strategies to verify and handle these cases.

## 13. Versioning and Checkpoint Compatibility

State saved today may be read by tomorrow's version of the program. If data structures, logic, or state names change, old checkpoints may become incompatible.

Consider:

- **Schema version:** version of the checkpoint data structure.
- **Workflow version:** version of the step graph and state transition rules.
- **Program/runtime version:** execution version that may alter semantics.
- **Migration:** converting old checkpoints to new schemas.
- **Compatibility policy:** supporting resumption, migration, or rejecting old checkpoints.
- **Rollback policy:** if a new deployment must roll back, can checkpoints created by the new version be read by the old version?

Avoid directly serializing internal object graphs or stack frames and assuming they can be read after a runtime upgrade. If internal snapshots are needed, versions and restore environments typically must be tightly locked; if durability across versions is needed, prefer controlled data schemas.

## 14. Multiple Workers Trying to Resume One Computation

In distributed systems, a checkpoint can be visible to multiple workers. If two workers resume it together, both may execute duplicate side effects.

Coordination mechanisms include:

- **Exclusive lease:** one worker holds processing rights for a time window.
- **Optimistic concurrency/version check:** only update if the checkpoint remains at the version the worker read.
- **Fencing token:** monotonically increasing number enabling downstream systems to reject operations from stale workers.
- **Atomic state transition:** update state and claim work in a single atomic operation.
- **Idempotent operation:** operations repeatable without corrupting outcomes.

~~~mermaid
sequenceDiagram
    participant W1 as Worker A
    participant S as Checkpoint store
    participant W2 as Worker B

    W1->>S: Claim work version 12
    S-->>W1: Lease granted
    W2->>S: Claim work version 12
    S-->>W2: Lease denied
    W1->>S: Save next state version 13
    S-->>W1: Commit accepted
    Note over W1,W2: Worker B must read the new state before processing
~~~

A plain lease is insufficient if an old worker continues running after its lease expires. Fencing tokens or version checks at side-effect targets help block stale workers from overwriting newer state.

## 15. Errors, Timeouts, and Cancellation While Suspended

A suspended computation may encounter:

- I/O failure or timeout.
- User request cancellation.
- Process shutdown before checkpoint completion.
- Corrupt or missing checkpoint.
- Expired out-of-process resources.
- Worker crash mid-processing.
- Resume logic detecting modified data.
- Duplicate or out-of-order events.

Distinguish three outcomes:

1. **Successful resume:** continues at the right step and completes.
2. **Resume with handleable error:** continues along retry, fallback, or compensation branches.
3. **Unsafe to resume:** transitions to failed/needs-review state, records diagnostic info, and avoids blind side-effect loops.

Cancellation must also be persisted if work can resume after a restart. If a workflow was cancelled, an old checkpoint must not be allowed to resume normally when another worker loads it.

## 16. Example: Processing a Large File with Checkpoints

Suppose a program reads a large file, processes chunks, and writes results. If the process stops halfway, it should not reprocess everything from scratch.

A logical checkpoint might store:

~~~text
job_id: JOB-500
input_identity: file-hash-abc
input_version: 4
next_chunk: 120
records_processed: 119000
running_total: 8275000
output_partition: part-03
checkpoint_version: 18
status: RUNNING
~~~

Procedure:

1. Read a batch of chunks.
2. Process data and compute running total.
3. Write output per partition or transaction.
4. Once output is confirmed, write checkpoint for the next chunk.
5. If process stops, a new worker loads the checkpoint.
6. Verify the input file still has the same version/hash.
7. Check how far output was committed.
8. Resume from the next unfinished chunk.

**The ordering of writing output and checkpointing is critical.** If the checkpoint is written before output is durable, a restart might skip unwritten data. If output completes yet the checkpoint is not updated, a restart might reprocess the chunk and create duplicate results. Transactions, idempotent output keys, or logs can solve this.

## 17. Example: A Workflow Waiting for an External Event

An approval workflow requires user confirmation:

1. Create request.
2. Save state `WAITING_FOR_APPROVAL`.
3. Send notification.
4. Release the current worker; do not hold a thread waiting for hours.
5. When an approve/reject event arrives, receive event and claim workflow.
6. Verify event matches workflow/version.
7. Transition state and run next step.
8. Save results and history.

~~~mermaid
flowchart TD
    A["Create request"] --> B["Save WAITING_FOR_APPROVAL"]
    B --> C["Send notification"]
    C --> D["Do not hold worker waiting"]
    D --> E["Receive approval event"]
    E --> F{"Event valid and matching version?"}
    F -->|"No"| G["Ignore / route to error handling"]
    F -->|"Yes"| H["Claim workflow"]
    H --> I["Save new state"]
    I --> J["Continue work"]
~~~

This is an example of a **durable workflow**. It saves business state rather than necessarily saving a call stack. This saves workers and lets workflows survive restarts or scaling.

## 18. Diagnosing When Computations Fail to Resume Correctly

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| Resumes but restarts from scratch | Position not saved or state transition uncommitted. | Next step, version, and checkpoint commit. |
| Skips part of data | Checkpoint written before output or wrong offset. | Compare input position against committed output. |
| Creates duplicate side effects | Retry/resume non-idempotent, event processed repeatedly. | Idempotency keys, event IDs, transaction/outbox logs. |
| Resume reports missing object/handle | Serialized process-local references. | Checkpoint schema and resource-rebuilding steps. |
| Old and new workers both process | Lease expired while old worker kept running; missing fencing. | Lease history, tokens, versions, and side-effect logs. |
| Checkpoint unreadable after deploy | Schema or workflow logic changed. | Versioning, migrations, and compatibility policies. |
| Coroutine never resumes | Event not dispatched, task cancelled, or scheduler bug. | Queues, cancellation state, continuation registry. |
| Process dies while suspended | State only in RAM, no durable checkpoint. | Durable persistence points and recovery paths. |
| Resumes with stale config/permissions | Current environment not re-validated. | Config version, identity, and policy at recovery time. |

Helpful logs should record work ID, state/version, suspend reason, checkpoint ID, save/restore timestamps, worker ID, cancellation status, and side-effect outcomes. Avoid logging secrets or unnecessary sensitive payloads.

## 19. Performance and Overhead of Saving State

Suspending and resuming saves resources during waits, yet has costs:

- **Serialization/deserialization:** converting objects/state to storable forms and restoring them.
- **Storage I/O:** frequent checkpointing increases latency and cost.
- **Memory retention:** in-memory continuations can hold onto objects no longer needed.
- **Scheduler overhead:** registering, waking, and dispatching many small tasks.
- **Versioning/migration:** added complexity as logic evolves.
- **Reconciliation:** checking resources and side effects after resuming.
- **Coordination:** acquiring leases, locks, or version checks across workers.

Checkpoint frequency is a trade-off. Checkpointing too often burns I/O and CPU; checkpointing too rarely loses more work on crash. For long jobs, checkpoint by record count, time interval, after major business steps, or before entering side-effect regions.

Metrics to measure:

| Metric | Meaning |
| --- | --- |
| Suspend/resume count | How often computations yield and resume. |
| Checkpoint duration/size | Cost of creating and persisting state. |
| Recovery time | Time from restart until work continues. |
| Replay work | Amount of work re-executed after failure. |
| Duplicate/compensation rate | Frequency of duplicate side effects or compensations needed. |
| Active continuation count | Number of computations currently waiting in runtime. |
| Resume failure rate | Failure rate of recovery by cause. |

## 20. Pitfalls to Avoid

**"Suspend means ending the computation."** No. Suspend holds or saves state so it can continue; ending is a completed or cancelled state per contract.

**"A coroutine always maps to a thread."** No. Coroutines are typically runtime-scheduled units that can share threads with many other coroutines.

**"Async/await automatically creates parallelism."** No. It expresses wait and continuation points; parallelism requires suitable execution mechanisms.

**"A checkpoint is a copy of all RAM."** No. Many checkpoints save only logical state; full process/VM snapshots are a separate mechanism with strict constraints.

**"Being able to serialize an object means you can resume."** No. You also need control position, dependencies, resources, versions, and side-effect status.

**"Retry means it is safe to rerun."** No. If operations have side effects, idempotency, transactions, or compensation are needed.

**"Process suspend and coroutine suspend are the same."** No. One is an OS mechanism at the process/thread level; the other is a runtime mechanism at the computation unit level.

**"Holding a waiting thread long-term equals saving a checkpoint."** No. Waiting threads still occupy process resources and do not provide crash recovery.

## 21. Key Takeaways

Suspending and resuming a computation requires the system to preserve **control state and necessary data**. Continuations represent remaining work; coroutines allow runtime suspend/resume; state machines persist business steps; checkpoints store state for recovery; OS process suspension preserves context at the OS layer.

When designing, determine:

1. **At what layer to suspend?** Task, coroutine, process/thread, or business workflow?
2. **Which state must be kept?** Control position, intermediate data, dependencies, and side effects.
3. **How long does state live?** Only in RAM, across restarts, or across program versions?
4. **How are resources restored?** Reopen handles/connections or use specialized snapshot engines?
5. **How to avoid duplicate execution or lost work?** Transactions, idempotency, versioning, leases, and reconciliation.
6. **What if resuming is impossible?** Controlled retries, compensation, error reporting, or manual intervention.

These principles apply to programs and software runtimes in general, independent of programming language. The crux is saving the right state at the right layer, preserving consistency, and clearly defining conditions for safe continuation.
