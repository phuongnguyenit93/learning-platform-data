# Coroutines and Saving State Across Suspensions

> **Chapter:** Asynchronous Execution
> **Scope:** Runtimes of programs and software in general, independent of programming language. This lesson explains coroutines as execution units that can suspend and resume, how runtimes preserve state across suspension points, and how schedulers, continuations, stacks/frames, and task lifecycles coordinate to carry out asynchronous work.

## 1. Why Do We Need Coroutines?

Programs often have to wait on many things: reading from the network, waiting on devices, waiting on timers, waiting on another task, or waiting for a resource to become available. If an execution flow is held in place while waiting, it may not be able to do other work. Yet if the program splits every workflow manually into small callbacks, control flow can become difficult to follow.

Coroutines provide a different way to organize this: a unit of work can **suspend at permitted points and resume from saved state when conditions become ready**. Code describing the workflow can still be written in logical sequence while the runtime shifts execution to other work during wait periods.

A coroutine can:

- Start running and perform part of its work.
- Suspend at a suspension point.
- Save the information needed to resume.
- Yield control to a scheduler or caller.
- Be resumed when an event, timer, or subtask finishes.
- Finish normally, raise an error, or be cancelled.

Coroutines are an execution-control model. They do not by themselves dictate which thread the work runs on, whether it runs in parallel, or how I/O is performed. Those depend on the runtime and scheduler.

After this lesson, you should be able to:

1. Distinguish coroutines from threads, tasks, callbacks, and continuations.
2. Explain suspension, resumption, and the state that must be preserved across suspension points.
3. Distinguish stackful and stackless coroutines at a conceptual level.
4. Describe state machines, continuations, and coroutine frames.
5. Understand the role of schedulers and execution carriers.
6. Analyze cancellation, exceptions, context propagation, and resource lifetimes.
7. Identify reentrancy, race conditions, and bugs when preserving state across suspensions.

## 2. What Is a Coroutine?

A **coroutine** is a unit of computation whose control flow can suspend and resume from saved state. Suspension points are defined by the execution mechanism, typically via a suspend, yield, await operation, or an equivalent protocol.

Conceptual model:

~~~text
coroutine:
    perform step A
    suspend to wait for condition
    resume from here
    perform step B
    return result
~~~

When a coroutine suspends, the runtime must know:

- Which step it is at.
- Which values are needed after resuming.
- Which tasks or events it is waiting on.
- Who is responsible for resuming it.
- Whether it is still active, completed, or cancelled.

State may be represented by a preserved stack, a continuation, a state machine, or a frame. Exact storage depends on the runtime.

### 2.1. Coroutines Are Not Synonymous with Threads

A thread is an execution unit scheduled by the OS or runtime. A coroutine is a control unit capable of suspension/resumption. Many coroutines can share one thread; a coroutine may also resume on a different thread if the runtime allows it.

### 2.2. Coroutines Do Not Automatically Create Parallelism

A scheduler can run multiple coroutines interleaved on a single thread. While coroutine A waits on I/O, coroutine B can run. This is concurrency, not necessarily parallelism.

Parallelism only occurs when multiple operations genuinely execute simultaneously across multiple execution carriers or processing units. Coroutines can be used in parallel systems, but suspension capability alone does not guarantee parallelism.

## 3. Distinguishing Coroutines from Threads, Tasks, and Callbacks

| Concept | Primary Role | Can Suspend? | Who Coordinates? |
|---|---|---|---|
| **Thread** | Execution carrier with its own stack and execution state | Can be blocked or preempted | OS scheduler or runtime |
| **Coroutine** | Control flow capable of suspension/resumption | Yes, at supported points | Caller, coroutine runtime, or scheduler |
| **Task** | Managed unit of work, typically with completion/error/cancel state | Can contain a coroutine or await other work | Task scheduler/runtime |
| **Callback** | Function called when an event occurs | Usually does not preserve caller's control flow | Event dispatcher or calling API |
| **Continuation** | Representation of remaining computation after a point | Mechanism that can be used to resume | Runtime or caller |
| **Generator/iterator** | Suspends to yield values one by one to a consumer | Yes, typically via yield | Consumer requesting the next step |

Systems can combine these concepts. For instance, a task can manage a coroutine; a coroutine can await a task; a task can be run by a scheduler on a thread pool.

## 4. Suspension and Resumption

**Suspension** is the moment a coroutine pauses and yields control to the caller or scheduler. **Resumption** is continuing execution of the coroutine from its saved state.

A simplified lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Running
    Running --> Suspended: Reaches suspension point
    Suspended --> Ready: Wait condition completes
    Ready --> Running: Scheduler resumes
    Running --> Completed: Returns result
    Running --> Failed: Error
    Suspended --> Cancelled: Cancel
    Ready --> Cancelled: Cancel
    Completed --> [*]
    Failed --> [*]
    Cancelled --> [*]
~~~

Runtimes typically distinguish waiting states from ready states:

- **Suspended/Waiting:** cannot continue yet because the event or condition has not occurred.
- **Ready:** the condition has completed; the coroutine can be scheduled.
- **Running:** the coroutine currently occupies execution on a carrier.
- **Completed/Failed/Cancelled:** the coroutine has reached a terminal state.

Specific state names and counts differ across runtimes.

### 4.1. Suspension Points

A suspension point is a location where control flow may yield. It typically appears when waiting on an asynchronous result, yielding a value, or calling a suspension primitive.

Not every function call is a suspension point. A function may run synchronously until it returns. Only points supported by the compiler/runtime can preserve and resume control flow under the coroutine mechanism.

### 4.2. Suspending Does Not Mean Blocking a Thread

With true coroutine suspension, the thread running it is usually freed to perform other work. This is a key difference from blocking operations, where the thread remains held at the waiting call.

An API named await does not guarantee it is always non-blocking. If the underlying implementation blocks the thread, the coroutine can still lose the benefits of the asynchronous model.

## 5. What State Must Be Kept Across Suspension?

Consider this workflow:

~~~text
function handle_request(request):
    user = read_info(request)
    profile = await load_profile(user.id)
    result = build_result(user, profile)
    return result
~~~

While loading the profile, the coroutine suspends. When resuming, it still needs:

- To know it must perform the build_result step.
- To retain the `user` value because later steps use it.
- To retain `request` info if subsequent logic needs it.
- To know whether loading the profile succeeded or threw an error.

The runtime does not necessarily save every variable in the function. It only needs to preserve values and control info still live after the suspension point, according to the environment's semantics.

### 5.1. State Commonly Saved

| Component | Why Must It Be Saved? |
|---|---|
| Resumption point / logical program counter | Know which step to resume from |
| Live local variables | Used in sections after suspension |
| Arguments and intermediate results | Needed for subsequent steps |
| Exception/unwind information | Propagate errors accurately across continuations |
| Context/task metadata | Deadlines, cancellation, tracing, or task identity |
| Link to awaited operation | Know which event will wake the coroutine |
| Cleanup state | Know which resources need closing on completion/cancellation |

### 5.2. Dead Values May Not Need Saving

If a variable is used only before suspension and never referenced afterward, the compiler may omit it from the frame that survives suspension. Determining which variables stay live is similar to compiler liveness analysis.

This can shrink frame size and the amount of data preserved. However, during debugging, actual layout may differ from what the source author might assume.

## 6. Stackful and Stackless Coroutines

There are several ways to implement coroutines. One common distinction is stackful versus stackless.

### 6.1. Stackful Coroutines

A stackful coroutine has its own execution stack or a preserved stack region when suspended. Upon resuming, the runtime restores the stack and continues the call chain at the prior location.

Common characteristics:

- Can suspend deep inside a call chain if the runtime supports it.
- Call state and locals can live on the stack.
- Saving/switching stacks incurs memory and context-switching costs.
- The runtime must manage stacks, guard pages, sizing, and lifetimes.

~~~mermaid
flowchart TD
    C[Coroutine] --> S[Dedicated stack]
    S --> F1[Function A frame]
    F1 --> F2[Function B frame]
    F2 --> F3[Function C frame]
    F3 --> P[Suspension point]
    P -. Save or switch stack .-> R[Scheduler runs other work]
~~~

Stackful does not necessarily mean one dedicated OS thread per coroutine. Stacks may move across threads if the runtime and data rules allow it.

### 6.2. Stackless Coroutines

A stackless coroutine does not preserve an entire call stack in the stackful sense. The compiler or runtime usually transforms the coroutine into a state machine and stores necessary values in a frame/continuation.

Common characteristics:

- Suspension occurs at points recognized by the compiler.
- Locals live across suspension are moved into the frame.
- Resumption state is represented by a state/index.
- Can reduce per-coroutine stack overhead when scaling to huge numbers of coroutines.
- Deep calls must participate in the suspension protocol or be transformed accordingly.

~~~mermaid
flowchart TD
    A[Coroutine frame] --> B[State = 0]
    B --> C[Perform step A]
    C --> D[Save needed locals]
    D --> E[State = 1 / Suspended]
    E --> F[Scheduler resumes]
    F --> G[Read frame and state]
    G --> H[Perform step B]
~~~

### 6.3. High-Level Comparison

| Criterion | Stackful | Stackless |
|---|---|---|
| State storage | Preserved stack/frame | State machine/frame/continuation |
| Suspension points | Can sit deep in a call chain if supported | Usually requires compiler/runtime-recognized points |
| Memory | May need a dedicated stack per coroutine | Frame may hold only state and live locals |
| Switching | May require stack/context switching | Usually switches state and continuation |
| Debugging | Can retain a call stack shape close to normal flow | Stack traces may require reconstruction across frames |
| Suitable for | Fibers, coroutines with stacks, or environments needing deep suspension | Huge counts of tasks, async state machines |

This is an implementation classification, not a mandatory standard. A runtime can use a hybrid model or vary implementations by task type.

## 7. Continuation: The Remaining Work

A **continuation** is a representation of the remaining computation after a point in control flow. When a coroutine suspends, the runtime can save a continuation to know what remains to execute once the result is ready.

Example:

~~~text
value = await operation()
use(value)
finish()
~~~

The continuation after await can be understood as:

~~~text
continuation(value):
    use(value)
    finish()
~~~

This is a conceptual interpretation. Actual implementations may use callbacks, state machines, frames, or other internal structures.

### 7.1. What Can a Continuation Contain?

- Address or identifier of the next step.
- Live locals.
- Link to parent continuation or enclosing task.
- Context and cancellation information.
- Destination for results or exceptions.
- Whether it has already been resumed.

### 7.2. Continuations May Be One-Shot

Many coroutine continuations are designed as one-shot: once resumed and completed, they must not be resumed again. If two events try to wake the same continuation, the runtime must guard state to avoid double resumption.

Some abstractions allow multi-shot continuations or replay, but those are special semantics. Never assume every continuation can be invoked repeatedly.

## 8. Coroutine Frames and State Machines

In stackless implementations, the compiler can transform a coroutine function into a state structure and a control function.

Source example:

~~~text
async function load_and_process(id):
    item = await load(id)
    validate(item)
    result = await transform(item)
    return result
~~~

Conceptual state machine model:

~~~text
Frame:
    state
    id
    item
    result

resume(frame):
    switch frame.state:
        case 0:
            start load(id)
            frame.state = 1
            return SUSPENDED
        case 1:
            frame.item = get_load_result()
            validate(frame.item)
            start transform(frame.item)
            frame.state = 2
            return SUSPENDED
        case 2:
            frame.result = get_transform_result()
            return COMPLETED(frame.result)
~~~

This is illustrative pseudocode, not a universal layout across compilers.

### 8.1. Why Do We Need Frames?

Once a function returns control to the scheduler, locals that previously lived on a regular call stack frame can no longer be assumed to remain available in place. The coroutine frame holds values that must outlive suspension along with resumption state.

Frames may be allocated on the heap, in a custom arena, on a preserved stack, or elsewhere depending on implementation. Do not assume every coroutine frame is a heap object.

### 8.2. When Can a Frame Be Freed?

A frame usually needs to exist until the coroutine completes, is cancelled, or no continuation still needs it. If tasks/callbacks retain references to the frame after completion, memory may be held longer than necessary. The runtime must clear links or free the frame according to lifecycle.

## 9. Await and Waiting on an Asynchronous Operation

Await expresses that a coroutine needs the result of an operation before continuing. If the operation has already completed, the runtime can continue right away. If not, the coroutine suspends and registers to resume on completion.

~~~mermaid
flowchart TD
    A[Coroutine calls await] --> B{Result ready?}
    B -->|Yes| C[Get result and continue]
    B -->|No| D[Save state / continuation]
    D --> E[Register completion]
    E --> F[Coroutine suspended]
    F --> G[I/O or task completes]
    G --> H[Enqueue continuation into ready queue]
    H --> I[Scheduler resumes]
    I --> C
~~~

### 9.1. Await Does Not Necessarily Spawn Threads

Await usually just registers a wait relationship and yields control to the scheduler. An I/O operation may be notified by the OS; a timer may be woken by a timer service; a CPU-bound task may run on another worker.

### 9.2. Await Can Continue Synchronously

If the result is already available, await might not suspend. This affects reentrancy: code after await sometimes runs immediately on the same call path, and sometimes runs later after the scheduler resumes the coroutine. Designs must not rely on assuming await always yields the thread.

### 9.3. Awaiting a Blocking Operation

If the awaited function internally blocks the thread until completion, the coroutine gains no benefit of yielding the carrier during that wait. Non-blocking behavior requires APIs integrated with completions, event loops, or the runtime's async I/O mechanisms.

## 10. Schedulers and Execution Carriers

A coroutine needs a component deciding when and where it resumes. That component can be the runtime scheduler, an event loop, a task executor, or the direct caller.

A scheduler typically manages:

- A ready queue holding runnable coroutines.
- Mechanisms receiving completions from I/O, timers, or subtasks.
- Policies for selecting the next coroutine.
- Execution carriers such as threads, workers, or event loops.
- Limits on running tasks and backpressure policies.

~~~mermaid
flowchart TD
    A[Completion event] --> B[Completion handler]
    B --> C[Ready queue]
    C --> D[Scheduler]
    D --> E[Pick coroutine]
    E --> F[Execution carrier]
    F --> G[Resume coroutine]
    G --> H{Complete or suspend again?}
    H -->|Suspend| I[Register new wait]
    H -->|Complete| J[Publish result]
~~~

### 10.1. Can a Coroutine Switch Threads?

That depends on the scheduler. Some runtimes guarantee a coroutine resumes on the same thread; others allow migrating to another worker. If thread migration is possible, thread-local data, thread affinity, thread-bound locks, and thread-confined APIs must be considered.

### 10.2. Event Loops and Worker Pools

Event loops typically process events and resume coroutines on one or a few dispatch threads. Worker pools use threads to run ready work, especially CPU-bound tasks or isolated blocking work.

A runtime can combine an event loop for I/O with a worker pool for CPU work. Coroutines are not restricted to a single scheduler model.

### 10.3. Fairness and Starvation

If a coroutine runs too long without suspending or yielding, it can monopolize a carrier and make other coroutines wait. Schedulers may use quotas, cooperative yields, or preemption to improve fairness. However, if a coroutine executes a long CPU loop with no yield point, a cooperative scheduler cannot reclaim the carrier on its own.

## 11. Coroutines and Asynchronous I/O

Asynchronous I/O typically separates operation initiation from completion time. The runtime submits a request to the OS or device, retains the continuation, and receives a completion notification to wake the coroutine.

~~~mermaid
sequenceDiagram
    participant C as Coroutine
    participant R as Runtime
    participant OS as I/O subsystem
    C->>R: await read(buffer)
    R->>OS: submit read
    R-->>C: suspension
    Note over C: State is preserved while waiting
    OS-->>R: completion
    R->>R: Enqueue continuation into ready queue
    R-->>C: resume with result
~~~

### 11.1. Completion-Based vs Readiness-Based

Some systems notify when an operation has completed (completion-based). Others notify when a resource is ready to read/write, after which the runtime performs the operation (readiness-based). Both can back coroutines, though state management and retry/completion handling differ.

### 11.2. Coroutines Do Not Make I/O Inherently Faster

Coroutines help use carriers more efficiently during waits and structure control flow. Network, device, or remote server latencies still depend on external resources. Increasing coroutine counts does not increase throughput infinitely; it can raise queue sizes, memory usage, and pressure on dependent services.

### 11.3. Blocking Work Must Be Isolated

If a library only offers blocking APIs, the runtime can execute it on a separate worker pool so it does not block the event loop. Pool size and queued tasks must be bounded; if all workers are blocked, coroutines waiting on that work can still stall.

## 12. Results, Exceptions, and Errors Across Suspensions

An awaited operation may finish with a result or an error. The coroutine must resume on the matching branch.

~~~text
try:
    response = await send_request()
    process(response)
catch error:
    record_error(error)
finally:
    cleanup()
~~~

The runtime can store exception info inside the continuation/frame and rethrow or deliver the error at the corresponding resumption point. `try/catch/finally` or equivalent cleanup constructs must preserve semantics across suspensions.

### 12.1. Coroutine Errors and Parent Task Errors

A task may own or await multiple child coroutines. When a child coroutine fails, the runtime must define whether errors are:

- Returned to the awaiting caller.
- Escalated to the parent task.
- Stored in task state for later observation.
- Routed to an error handler or supervisor.

If errors are ignored, tasks can fail silently or retained resources can leak. Always establish who is responsible for observing results and errors.

### 12.2. Finally and Cleanup Are Not Guaranteed Immediate Execution

Cleanup blocks run when the coroutine traverses an exit path or handles cancellation. However, process termination, crashes, forced termination, or the runtime no longer getting a chance to run can prevent cleanup from executing. Critical resources must be managed with clear contracts and appropriate system mechanisms.

## 13. Cancellation and Cooperative Suspension

Cancellation is a request to stop a running or waiting coroutine/task. Many runtimes use cooperative cancellation: the coroutine checks state or passes through cancellable points and terminates per rules.

A cancelled coroutine may need to:

- Stop waiting on operations that are no longer needed.
- Cancel or discard late completions.
- Return borrowed buffers, handles, or resources.
- Complete cleanup.
- Propagate cancelled state to the caller or parent task.

### 13.1. Cancellation Does Not Necessarily Stop Immediately

If a coroutine is running a long CPU segment with no cancellation check points, the cancel request may only be processed at the next cooperative point. Never assume cancellation can safely force-stop arbitrary instructions mid-flight.

### 13.2. Cancellation and In-Progress I/O

Cancelling a coroutine does not guarantee underlying I/O has stopped. The runtime must define whether cancellation aborts the request, closes handles, marks results ignored, or waits for completion. Buffers used by I/O must not be reused until the system confirms no further access occurs.

### 13.3. Cancellation Propagation

If a parent task is cancelled, child tasks can receive cancellation per structured policy. Tasks marked detached or under a supervisor have separate lifecycles. Understand parent-child relationships so orphan tasks do not continue running and holding resources after a request ends.

## 14. Context Propagation and Task-Bound Data

Coroutines can resume on different threads. Therefore, thread-bound data does not automatically follow a coroutine. Runtimes typically provide context/task-local mechanisms to carry needed data alongside the work unit.

Context may include:

- Request identifier or trace span.
- Deadlines and cancellation tokens.
- Security principal or tenant context.
- Locale or processing configuration.
- Metadata for logging and metrics.

### 14.1. Thread-Local Differs from Task-Local

Thread-local binds data to the current thread. If a coroutine switches threads after suspension, resumption may read a different thread-local. Task-local/coroutine context binds data to the task and is restored by the runtime on resume, if supported.

Never store request-scoped business state in thread-local storage if the scheduler can migrate coroutines without an appropriate context-propagation mechanism.

### 14.2. Context May Be Inherited or Copied

When spawning child coroutines, context may be inherited, shared, or partially copied. Shared mutable data can create races across child coroutines. Distinguish immutable context from mutable objects referenced by context.

## 15. Reentrancy and State That Can Change While Suspended

While a coroutine is suspended, other components can run and modify shared state. When the coroutine resumes, assumptions valid before suspension may no longer hold.

Example:

~~~text
async function update_account(account):
    old_balance = account.balance
    payment = await request_payment()
    account.balance = old_balance - payment.amount
~~~

While waiting on `request_payment`, another coroutine may update `account.balance`. If code uses `old_balance` read before suspension to write back, it can overwrite the newer update.

### 15.1. Reentrancy

Reentrancy occurs when a logical flow is re-entered or another operation enters the same object/state before the previous processing completes. Suspension creates opportunities for reentrancy because control is yielded to other work.

### 15.2. Protecting Invariants

- Re-read state after suspension if the latest value is needed.
- Use locks or synchronization primitives appropriate for short update sections.
- Use version numbers to detect state changes.
- Use compare-and-swap or atomic operations when the contract allows.
- Design immutable data and publish new snapshots.
- Check cancellation or object state before committing results.

Avoid holding locks across long wait operations if doing so blocks other work or risks deadlock. If a runtime allows suspending while holding a lock, know whether the lock is thread-bound or task-bound and understand reentrancy rules.

## 16. Resources and Lifetimes Across Suspensions

A coroutine can hold references to resources while waiting: buffers, files, sockets, transactions, locks, handles, or temporary arenas. Suspensions can last longer than expected, so resource lifetimes must be explicit.

Principles:

- Do not return a buffer to a pool while I/O or a consumer still uses it.
- Do not reset an arena if frames/continuations still reference data inside it.
- Avoid holding locks across awaits whenever possible.
- Close files/sockets/transactions in cleanup upon completion or cancellation.
- Prevent late completion callbacks from accessing closed resources.
- Define resource ownership if a coroutine can migrate to another thread.

### 16.1. Scoped Cleanup

A runtime may offer scope guards, defer, finally, RAII, or resource managers to ensure cleanup when a coroutine exits. That mechanism must support suspension properly: cleanup state must be preserved in the frame/stack and run in order when the coroutine finishes or is cancelled.

### 16.2. Thread-Affine Resources

Some resources can only be accessed on the thread that created them or a designated thread. If a coroutine can migrate, the runtime must preserve affinity or code must marshal operations back to the right thread. You cannot assume a coroutine always resumes on its original thread.

## 17. Structured Concurrency and Child Task Lifecycles

Structured concurrency organizes child tasks by the lifetime scope of a parent task. A scope creating child tasks only completes once its child tasks have finished or been cancelled per policy.

~~~mermaid
flowchart TD
    P[Parent task / scope] --> A[Child coroutine A]
    P --> B[Child coroutine B]
    P --> C[Child coroutine C]
    A --> D[Result or error]
    B --> E[Result or error]
    C --> F[Result or error]
    D --> G[Scope aggregates results]
    E --> G
    F --> G
~~~

Common benefits:

- Clear ownership of who observes child task errors.
- Cancellation propagates along parent-child structure.
- Prevents orphan tasks from holding contexts and resources.
- Request or operation lifecycles have clearer boundaries.

### 17.1. Detached Tasks

Some runtimes allow spawning tasks detached from the current scope. Callers no longer automatically await or cancel these tasks with the scope. Detached tasks need their own owner, error handling, cancellation policy, and resource limits.

Do not detach tasks merely to avoid awaiting them. Without a component responsible for tracking them, errors and resources can easily leak.

## 18. Backpressure and Bounding Coroutines

Coroutines are lighter than threads in many implementations, yet each coroutine still has state, a frame, a continuation, queue entries, and pending resources. Spawning unlimited coroutines does not create unlimited processing capacity.

When work creation exceeds completion rate, ready queues and waiting queues grow. Systems need backpressure:

- Bound the number of active tasks.
- Bound the number of pending I/O requests.
- Use bounded queues or semaphores.
- Reject, delay, or throttle producers.
- Set timeouts and deadlines.
- Cancel work that is no longer valuable.

### 18.1. Waiting Coroutines Still Use Memory

A waiting coroutine does not consume CPU continuously, but its frame and the data referenced by that frame can stay alive. If each request holds a large payload across multiple awaits, large numbers of waiting coroutines can drive memory up sharply.

### 18.2. Reducing State Retained Across Suspensions

- Retain only locals truly needed after an await.
- Avoid keeping whole request objects if only a few small fields are needed.
- Move large data to storage with a separate lifecycle when appropriate.
- Release references early once no longer needed.
- Bound queues and wait durations.

## 19. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| A coroutine is a lightweight thread. | A coroutine is a control flow capable of suspension/resumption; a thread is an execution carrier. |
| Every coroutine always has its own stack. | Stackful may keep a stack; stackless typically uses frames/state machines. |
| Await always yields the thread. | If the result is ready, await can continue immediately; implementations can also block if the underlying API is blocking. |
| Coroutines automatically create parallelism. | Schedulers may run them interleaved on one carrier; parallelism requires true simultaneous execution. |
| Every local is saved across suspension. | Only live state needed after the suspension point must be preserved. |
| Coroutines always resume on the same thread. | Schedulers may migrate coroutines depending on the runtime. |
| Cancellation stops a coroutine immediately. | Many runtimes use cooperative cancellation and must reach an appropriate handling point. |
| Cancelling a coroutine means I/O has stopped. | I/O operations may still be running; completion/cancel contracts are required. |
| Coroutines cannot have data races because they often run on one thread. | Reentrancy and shared state can still cause logical races; multiple carriers can also run in parallel. |
| Frames are freed as soon as await yields. | Frames must live until the coroutine completes or no continuation needs them. |
| Thread-locals always follow coroutines. | Thread-locals bind to threads; task-locals/context can follow tasks. |
| Increasing coroutine count always increases throughput. | Queues, memory, and dependent services are bounded; backpressure is needed. |

## 20. Practical Scenario: Handling a Request with Two Suspensions

A service receives a request, loads a user profile, queries permissions, and builds a response.

~~~text
async function handle(request):
    user_id = request.user_id
    profile = await load_profile(user_id)
    permissions = await load_permissions(user_id)
    return build_response(profile, permissions)
~~~

The coroutine may suspend twice. Preserved state can include `user_id`, the resumption position, request context, and tracking info for the two pending operations. After each completion, the scheduler places the coroutine onto the ready queue to resume.

### 20.1. Risks to Handle

- The request may be cancelled during `load_profile` or `load_permissions`.
- The profile may change before `permissions` completes.
- Deadline or tracing context must propagate across both suspensions.
- If the two operations can run concurrently, define how results are combined and how the remaining one is cancelled if the other fails.
- If the response references a temporary buffer, the buffer must live until serialization and I/O finish.

### 20.2. Organizing Child Tasks

If profile and permissions are independent, the runtime may allow starting two child tasks inside one scope and awaiting both. The scope must define what happens if one task fails or the request is cancelled.

~~~text
async function handle(request):
    user_id = request.user_id
    scope = task_scope()
    profile_task = scope.start(load_profile(user_id))
    permission_task = scope.start(load_permissions(user_id))
    profile = await profile_task
    permissions = await permission_task
    return build_response(profile, permissions)
~~~

This pseudocode illustrates structured concurrency. Actual APIs may use different names and waiting orders; what must be ensured is that the scope takes responsibility for finishing child tasks and observing their errors.

## 21. Practice Exercises

### Exercise 1 — Identifying State to Save

A coroutine reads a request, computes a checksum, awaits loading configuration, and then builds a response from the request and configuration. Identify which locals must survive suspension, which can be discarded once computed, and what control info the frame needs.

**Guidance:** the request or the portion of request data still needed must be kept; the checksum must be kept if used after await; temporary variables used only before await can be discarded; the frame needs the resumption location, waiting state, and necessary context.

### Exercise 2 — Stackful or Stackless

A runtime wants to run hundreds of thousands of I/O-waiting tasks. Compare stackful and stackless across memory, switching cost, suspension points, and debuggability. Explain why neither model can be declared universally superior.

### Exercise 3 — Await and Blocking

A coroutine awaits a library function that performs a blocking file read. Explain what happens to the execution carrier and propose how to isolate or replace that operation.

### Exercise 4 — Cancellation While I/O Uses a Buffer

A coroutine submits a data read into a buffer and is then cancelled. Determine when the buffer can be returned to the pool and what information the runtime needs to know I/O has stopped accessing the buffer.

### Exercise 5 — Reentrancy

A coroutine reads an account balance, awaits calling a payment service, and writes the new balance based on the old value. While waiting, another coroutine also updates the account. Explain the bug that can occur and propose ways to protect the invariant.

### Exercise 6 — Context Propagation

A coroutine starts on thread A and resumes on thread B. Distinguish information that belongs in thread-local storage versus information that must follow task context. Describe the risk if request identity is stored only in thread-local.

### Exercise 7 — Structured Concurrency

A request launches three child tasks but returns a response as soon as the first task finishes. Define the policy needed for the two remaining tasks: wait, cancel, detach, or continue in a separate scope. Who observes errors and frees resources?

### Exercise 8 — Backpressure

A service spawns coroutines faster than I/O completion rate. Identify signs of growing queues and memory, then propose concurrency limits, bounded queues, timeouts, and an appropriate reject/wait policy.

## 22. Coroutine and Suspension-State Design Checklist

When designing or investigating a coroutine, ask:

1. **Which suspension points does the coroutine have?** Which awaits, yields, I/O completions, or primitives can yield control?
2. **What state must be preserved?** Which locals stay live, and what program state is needed to resume?
3. **What is the implementation model?** Stackful, stackless, state machine, continuation, or hybrid?
4. **When are frames allocated and freed?** Do any tasks/callbacks retain frames after completion?
5. **Who resumes the coroutine?** Caller, event loop, scheduler, or worker pool?
6. **Can the coroutine migrate threads?** Are there thread-locals, thread affinities, or thread-bound locks?
7. **Is await truly non-blocking?** Does the underlying API hold the carrier while waiting?
8. **How are completions handled?** Can double resumption, late completions, or post-cancellation callbacks happen?
9. **Where do exceptions propagate?** Which caller, parent task, supervisor, or error handler observes errors?
10. **Is cancellation cooperative?** How are I/O and child tasks cancelled or awaited for completion?
11. **Which context must follow the task?** How are request identity, deadlines, tracing, security, and tenant context propagated?
12. **Can shared state change during suspension?** Are there reentrancy or logical race issues?
13. **Which resources are held across awaits?** Do buffers, arenas, files, sockets, transactions, and locks have valid lifetimes?
14. **Do child tasks have an owner?** Does the scope wait for, cancel, and observe their errors?
15. **Is backpressure present?** Are ready/waiting queues, coroutine counts, and borrowed resources bounded?
16. **Is it observable?** How are waiting coroutine counts, suspension durations, resume latency, queue depth, cancellation, and frame memory tracked?

Coroutines allow describing workflows that can suspend and resume without forcing threads to wait in every situation. To do this, the runtime must accurately preserve **resumption point, live locals, context, and links to pending operations**. Stackful, stackless, continuations, and state machines are different implementations of this requirement. When designing coroutines, evaluate schedulers, cancellation, exceptions, reentrancy, resource lifetimes, and backpressure together so state is kept long enough without being retained indefinitely.
