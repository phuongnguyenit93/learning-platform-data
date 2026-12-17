# Indirect Calls, Callbacks, and Runtime Call Dispatch

> **Chapter:** Control Flow  
> **Scope:** Runtime of programs and software in general, independent of any programming language. This lesson explains how a program selects the operation to execute at runtime via indirect calls, dispatch tables, callbacks, event queues, and work distribution mechanisms.

## 1. Why Are Not All Calls Determined Directly?

In a simple program, code can call a known operation directly at the call site. However, real-world software frequently must select behavior based on data or state that only appears at runtime:

- A network request must be routed to the handler matching its request type.
- A UI button must invoke a registered action when the user interacts with it.
- A device must notify the program when data is ready.
- A processor must choose an algorithm based on object type or data format.
- A task must resume after an I/O operation completes.

In these cases, executing code does not necessarily call a fixed function directly. It may **look up a call target**, **fetch a handler from a table**, **invoke a previously registered callback**, or **dispatch an event to the responsible component**.

These are common control-flow patterns in runtimes, libraries, operating systems, frameworks, servers, browsers, and embedded software.

After this lesson, you should be able to:

1. Distinguish direct calls from indirect calls and dispatch mechanisms.
2. Describe how callbacks are registered, retained, invoked, and released.
3. Explain the relationship among callbacks, event loops, event queues, and schedulers.
4. Identify issues involving call ordering, repeated calls, reentrancy, concurrency, cancellation, and lifetimes.
5. Design call dispatch mechanisms that are observable, testable, and permission-bounded.

## 2. Direct Calls and Indirect Calls

### 2.1. Direct Calls

In a direct call, the call target is explicitly specified at the call site or resolved through a fixed rule of the environment.

~~~text
main:
    prepare_data()
    compute_total()
    write_result()
~~~

Control flow goes from the call site to the specified operation, then resumes at the position after the call when the operation returns.

### 2.2. Indirect Calls

In an indirect call, the program obtains the call target from a value or decision determined at runtime:

~~~text
handler = lookup_handler(request_type)
call(handler, request)
~~~

The actual target depends on the lookup result. The exact same call site can lead to different handlers across different runs.

~~~mermaid
flowchart TD
    A["Receive request"] --> B["Read request type"]
    B --> C["Look up handler target"]
    C --> D{"Target valid?"}
    D -->|Yes| E["Invoke selected handler"]
    D -->|No| F["Report error / use default handler"]
    E --> G["Continue control flow"]
    F --> G
~~~

An indirect call does not mean the program knows nothing about the target. It simply means **the target is chosen through an intermediate step** rather than being completely fixed at the call site.

### 2.3. Comparison

| Aspect | Direct call | Indirect call |
|---|---|---|
| Target resolution | Usually fixed at the call site or via known linkage | Via variable, table, object, interface, registry, or runtime data |
| Ability to change behavior | Requires changing call path or implementation content | Can swap target by changing registration/configuration data |
| Cost | Can be simple and easy to optimize | Adds lookup, validation, or dispatch step |
| Extensibility | May require modifying call sites when adding behaviors | Can add handlers/implementations adhering to a contract |
| Risks | Tight coupling between caller and callee | Wrong registration, invalid target, lifetime or authorization issues |

This is not an absolute performance classification. A compiler or runtime can optimize an indirect call if it proves the concrete target; conversely, a direct call may still traverse multiple underlying layers.

## 3. How Are Call Targets Stored and Selected?

To make an indirect call, the system needs a way to represent the call target. Specific forms vary:

| Representation | Meaning | Example use |
|---|---|---|
| **Function pointer / callable reference** | Value referencing a callable operation | Selecting processing logic via configuration |
| **Handler table / dispatch table** | Maps keys or event types to handlers | Message router |
| **Interface / method dispatch** | Selects implementation matching the actual object or runtime type | Calling behavior through a shared interface |
| **Virtual method table** | Method lookup structure by runtime type in certain object models | Dispatching overridden methods |
| **Command object** | Object encapsulating request and execution operation | Work queue |
| **Callback registration** | Stores handler function to invoke when a condition occurs | Events, I/O completion |
| **Message routing key** | Data identifying receiving group or handler | Routing events by topic/type |

Not every system uses function pointers or method tables. A runtime may use identifiers, message objects, instruction indices, handles, or registries to select targets.

### 3.1. Handler Table

Suppose a service receives three message types:

~~~text
handlers:
    "CREATE" -> handle_create
    "UPDATE" -> handle_update
    "DELETE" -> handle_delete

on_receive(message):
    handler = handlers[message.type]
    if handler exists:
        call(handler, message)
    else:
        report unsupported message type
~~~

The generic call site needs no knowledge of each operation's details. It only needs a contract: what inputs the handler takes, how results are returned, and how errors are propagated.

### 3.2. Dispatch via Interface or Runtime Type

A component may request an abstract capability, such as persisting data. The actual object provided at runtime decides which implementation gets called.

~~~text
storage.save(record)
~~~

The target could be an in-memory store, a file system, or a remote service, depending on the attached `storage` object. This is dispatch based on runtime object/type; the caller depends on the shared contract, not necessarily on a concrete implementation.

### 3.3. Registration and Dispatch Are Two Phases

A registry typically separates two distinct operations:

1. **Registration:** associating a key, event type, or condition with a handler.
2. **Dispatch:** when matching input arrives, locating the handler and transferring control to it.

Successful registration does not mean the handler has been called yet. Likewise, an event occurring does not guarantee a matching handler exists or that the handler will succeed.

## 4. What Is a Callback?

A **callback** is an operation supplied to another component so that component can call back into it when a defined condition or moment occurs.

Instead of the caller actively invoking the next function in a fixed sequence, it hands another component information about what to call later.

Example:

~~~text
register_completion(operation, on_complete)

on_complete(result):
    if succeeded:
        process_result(result)
    if failed:
        process_error(result.error)
~~~

A callback may be invoked:

- Immediately inside the registration call (synchronous callback).
- After an operation completes.
- When an event arrives from a device, network, or UI.
- When a timer expires.
- When a task or subprocess finishes.
- When another component emits a message or changes state.

Callbacks are not inherently asynchronous. **A callback describes an operation passed to another component to invoke back; timing and thread of execution depend on the contract.**

### 4.1. Control Inversion

Callbacks often create **inversion of control**:

- With direct calls, A actively calls B and decides when B runs.
- When registering a callback, A supplies an operation to B; B decides when to call A back per agreed conditions.

~~~mermaid
sequenceDiagram
    participant A as Component A
    participant B as Component B
    A->>B: Register callback
    B-->>A: Confirm registration
    Note over A,B: B continues performing other work
    B->>A: Invoke callback when condition occurs
    A-->>B: Process and return result
~~~

This separates where work is requested from where continuation timing is decided. However, it also means code readers must trace **where callbacks are registered, where they are stored, and where they are actually invoked** to understand control flow fully.

### 4.2. Synchronous vs. Asynchronous Callbacks

| Type | When callback is invoked | Considerations |
|---|---|---|
| **Synchronous** | Right during the registration call or before it returns | Can re-enter the registering component |
| **Asynchronous** | After the registration call returns, when the event completes or scheduler selects it | Must handle ordering, cancellation, lifetime, and late errors |
| **Queued** | Callback is placed into a queue and executed later | Has queueing latency and ordering dependent on queue policy |
| **Invoked on another worker** | Runtime moves callback onto an appropriate thread/worker | Requires synchronizing shared data and propagating context |

The label "async callback" alone is not enough to conclude the callback runs on another thread. A single-threaded event loop can also invoke callbacks asynchronously in the sense that they run after the operation completes and after the registration call has returned.

## 5. Callback Lifecycle

A callback has a longer lifecycle than a typical function call. Treat it as a registered resource:

~~~mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Registered
    Registered --> Queued: Condition occurs
    Queued --> Invoking: Picked by dispatcher
    Invoking --> Completed: Call finished
    Registered --> Cancelled: Unregister
    Queued --> Cancelled: Cancel before invocation
    Invoking --> Failed: Callback raises error
    Completed --> [*]
    Cancelled --> [*]
    Failed --> [*]
~~~

This is an illustrative model. Recurring callbacks may return to `Registered` after completion; one-shot callbacks may be removed from the registry after invocation.

### 5.1. Questions to Clarify Upon Registration

- Who owns the callback and its accompanying context data?
- Is the callback invoked once or multiple times?
- Can multiple callbacks be registered for the same event?
- How is callback ordering guaranteed?
- Can a registration be cancelled after it has already been queued?
- If the callback is currently running, does cancellation wait for it to finish?
- If a callback fails, does the dispatcher continue invoking remaining callbacks or stop?
- Can the callback be invoked concurrently from multiple workers?

If the contract does not answer these questions, callback users may inadvertently rely on false assumptions.

### 5.2. One-Shot vs. Recurring Callbacks

A **one-shot callback** is called only once for a completion condition—for example, an async read finishing once.

A **recurring callback** can be called many times, such as on every timer tick or every state-change event. For this type, one must know whether the callback can be invoked again before the previous invocation completes.

If a recurring callback cannot keep pace with the event emission rate, queues can grow unbounded. Policies such as backpressure, dropping events, coalescing events, or queue bounds are required.

## 6. Event Loops and Event Queues

An **event loop** is an iterative mechanism that receives events, selects corresponding callbacks/handlers, and executes them. It commonly appears in UIs, servers, I/O environments, and task-coordinating runtimes.

~~~mermaid
flowchart TD
    A["Wait for event"] --> B["Receive event"]
    B --> C["Enqueue / dequeue from event queue"]
    C --> D["Look up handler/callback"]
    D --> E["Invoke handler"]
    E --> F{"More events?"}
    F -->|Yes| B
    F -->|No| A
~~~

An event loop can perform these steps:

1. Wait for events from devices, timers, networks, or other components.
2. Enqueue or dequeue events.
3. Look up registered callbacks/handlers.
4. Invoke the handler in a defined execution context.
5. Update state, schedule follow-up work, or wait for new events.

### 6.1. Callbacks Can Run Directly in the Event Loop

In a single-threaded event loop, a running callback can occupy control until it returns or yields per supported mechanisms. If the callback performs lengthy CPU work, other events may be delayed.

Thus, handlers should finish quickly or offload long work to another worker/task. However, when offloading to a worker, one must specify which data is shared, how results return to the event loop, and what ordering must be preserved.

### 6.2. Event Queues and Event Ordering

A FIFO queue generally preserves insertion order within the scope of that queue. However, one cannot infer global ordering if:

- There are multiple event sources or multiple queues.
- Callbacks run across multiple workers.
- Events are coalesced, prioritized, or delayed.
- A callback emits new events.
- Completion times of asynchronous operations differ.

If ordering is part of correctness, clearly specify which ordering is guaranteed and where synchronization is needed.

## 7. Dispatch: From Event to Handler

**Dispatch** is the process of deciding and transferring execution control to the handler matching an event or request.

A dispatcher may:

1. Receive a message/event.
2. Inspect type, routing key, or metadata.
3. Look up the corresponding handler.
4. Validate the handler and call permissions.
5. Create an execution context or enqueue the call.
6. Invoke the handler and handle results/errors.

~~~mermaid
sequenceDiagram
    participant S as Event source
    participant Q as Queue
    participant D as Dispatcher
    participant H as Handler
    S->>Q: Enqueue event
    Q->>D: Dequeue event
    D->>D: Check type and look up
    D->>H: Invoke matching handler
    H-->>D: Result or error
    D-->>Q: Complete / continue / retry per policy
~~~

### 7.1. One Event Can Have Multiple Handlers

An event may be delivered to:

- A single selected handler.
- Multiple subscribers in a publish-subscribe model.
- A middleware/filter chain before the primary handler.
- A pool of workers jointly consuming from a queue.

These models carry different semantics. For example, publish-subscribe may require every subscriber to receive a copy of the event; competing consumers may distribute a single message to one worker in the pool. One should not call everything a "callback" and assume identical delivery semantics.

### 7.2. Synchronous Dispatch vs. Queued Dispatch

| Model | Behavior | Advantages | Trade-offs |
|---|---|---|---|
| **Direct handler call** | Dispatcher invokes handler immediately in the same control flow | Simple, low queue overhead | Slow handlers stall dispatcher; prone to reentrancy |
| **Queued** | Handler runs later via consumer/worker | Decouples event source from processing, absorbs load | Adds latency, queue can fill, ordering complexity |
| **Worker pool dispatch** | Chosen worker executes handler | Enables parallel execution | Needs synchronization and order control |
| **Actor/mailbox dispatch** | Message enters mailbox of state-owning entity | Can serialize processing within an actor | Requires mailbox management, backpressure, and actor error handling |

## 8. Reentrancy and Nested Calls

**Reentrancy** occurs when a component is mid-operation, and before finishing, control flow re-enters the same component again.

This can happen when:

- A registration function invokes a callback synchronously right away.
- A handler emits an event and the dispatcher handles it immediately on the same call stack.
- A callback calls another service, which calls back into the original component.
- A UI framework processes nested events while UI state is mid-update.

Example:

~~~text
component_A:
    set state = UPDATING
    call component_B()

component_B:
    emit_event()

dispatcher:
    call callback_A()

callback_A:
    call component_A() again
~~~

If the second call observes incomplete state, it can violate component invariants.

### Controlling Reentrancy

- Avoid invoking arbitrary callbacks while holding internal state in an inconsistent condition.
- If the contract requires later invocation, enqueue callbacks instead of invoking inline.
- Use explicit states such as INITIALIZING, UPDATING, READY to detect invalid calls.
- Limit nesting depth when recursion risk exists.
- Define whether callbacks are allowed to call back into the event-emitting component's API.

Enqueuing callbacks can reduce direct reentrancy, yet does not eliminate all concurrency or ordering issues. A deferred callback can still run after state has changed.

## 9. Concurrency and Data Safety During Dispatch

If a dispatcher has multiple workers, two callbacks can be invoked concurrently. Distinguish:

- **One callback invoked concurrently multiple times:** the same handler receives multiple requests at once.
- **Different callbacks running concurrently:** different handlers can mutate shared resources.
- **Callback migrating workers:** the same logical operation continues on a different thread.
- **Per-key serialized callbacks:** the same object/key is processed sequentially, while different keys run in parallel.

### 9.1. Risks

- Race conditions when multiple handlers read/write shared data.
- Deadlocks when callbacks acquire locks in conflicting orders.
- Mixed-up context data if using TLS in tasks that can switch workers.
- Callbacks running after the data-owning object has been destroyed.
- Completion order differing from event arrival order.

### 9.2. Strategies

| Strategy | How it works | When suitable |
|---|---|---|
| **Single-threaded event loop** | One thread invokes handlers sequentially | Small state, simple coordination needs |
| **Locking** | Protects shared data regions | Multiple workers need to mutate shared resources |
| **Immutable data** | Handlers only read unchanging snapshots | Many readers, versioned updates |
| **Message passing** | Passes data via queues instead of direct shared mutation | Components with isolated ownership |
| **Per-key serialization** | Operations sharing a key execute sequentially | Need to preserve per-object ordering |
| **Task-local context** | Context bound to task rather than worker thread | Tasks can suspend/resume across workers |

No strategy fits every workload automatically. Choose based on ordering, throughput, latency, scalability, and state-ownership requirements.

## 10. Callback Lifetime and Ownership

Callbacks often retain or reference context data. If a callback is stored longer than the object holding that data, lifetime bugs can occur.

Example:

~~~text
object_A:
    register callback using object_A's state

object_A is destroyed

event occurs:
    dispatcher invokes callback
    callback accesses object_A's state which is no longer valid
~~~

This is a form of use-after-free or accessing an expired object, depending on the memory management model.

### 10.1. Who Owns the Registration?

A callback contract should specify:

- Is the registrant responsible for unregistering?
- Does the event emitter hold a strong reference to the callback?
- Does the callback hold a back-reference to the emitting object?
- When the object is destroyed, is the registration removed automatically?
- If the callback is already queued, does unregistering remove it from the queue?

### 10.2. Lifetime Management Approaches

- **Explicit unsubscribe:** the registrant explicitly cancels when no longer needing events.
- **Scoped registration:** registration is bound to a scope/handle; when the scope ends, the registration is revoked.
- **Weak reference:** the registry does not keep an object alive solely because a callback references it; verify the object still exists when invoking.
- **Cancellation token:** the owner signals that the work or callback no longer needs execution.
- **Generation/version check:** the callback checks a state version before applying results.

These approaches depend on runtime capabilities. Regardless of choice, clear rules are needed for when cancellation occurs after the callback has already begun running.

### 10.3. Unregistering Does Not Necessarily Stop a Running Callback

Unregistering might only prevent future events from triggering new invocations. If a callback has already been dequeued or is executing, it may continue. If guarantees are needed that no callbacks remain active, the cancellation API must provide explicit wait/quiescence semantics.

## 11. Errors, Results, and Cancellation

Callbacks execute after the registration site has already returned, so errors may not propagate back through the original registration call's stack.

A callback mechanism must define:

1. Does the handler report success/failure via return value, exception, event, or a separate channel?
2. Does the dispatcher catch errors to keep processing other events?
3. Does one failing subscriber affect other subscribers?
4. Are there retries? If so, can the callback be invoked multiple times?
5. Is cancellation propagated to I/O operations or background work?
6. Are results arriving after caller cancellation discarded, saved, or still processed?

### 11.1. Retries and Duplicate Execution

If a callback is retried after an error or timeout, the first attempt might have produced side effects while its response was lost. A retry can create duplicate side effects.

For handlers with side effects, consider:

- Idempotency keys or event identifiers.
- Recording processing state to detect duplicates.
- Bounded retries with backoff.
- Classifying retryable vs. non-retryable errors.
- Dead-letter queues or failed-message storage for investigation.

### 11.2. Cancellation Is Not Rollback

Cancelling a callback or task means requesting work to stop per contract. It does not automatically undo side effects that already occurred. If a handler already sent a message or updated an external system, separate compensating actions may be required.

## 12. Ordering, Delivery Guarantees, and Backpressure

When events are emitted faster than they are processed, queues can grow. The system then needs bounding and delivery policies.

### 12.1. Delivery Properties

| Property | Question |
|---|---|
| **At-most-once** | Can events be lost, yet never delivered twice by this mechanism? |
| **At-least-once** | Are events retried until acknowledged, requiring handlers to tolerate duplicates? |
| **Exactly-once effect** | Is a single business effect guaranteed within a defined scope? |
| **Ordering** | What order are events processed in: global, per-queue, per-key, or unguaranteed? |
| **Durability** | Do events survive process/worker restarts? |

Avoid saying "exactly once" without stating scope. A system may deliver messages multiple times yet use idempotency to achieve a single business effect within a specific data store.

### 12.2. Backpressure

**Backpressure** regulates the emitter when the receiver cannot keep up. Strategies include:

- Bounding queue size.
- Rejecting or delaying new events.
- Throttling emission rate or asking senders to wait.
- Coalescing equivalent events.
- Dropping old or lower-priority events per policy.
- Scaling workers within resource limits.

~~~mermaid
flowchart TD
    A["Event emitter"] --> B["Bounded queue"]
    B --> C["Dispatcher / worker"]
    C --> D["Handler"]
    B --> E{"Queue nearly full?"}
    E -->|No| F["Continue accepting"]
    E -->|Yes| G["Backpressure"]
    G --> H["Throttle / reject / coalesce / drop per policy"]
    H --> A
~~~

Adding workers is not an infinite solution: it can increase contention, connections, memory, and load on downstream systems.

## 13. Correctness and Security of Dispatch

A dispatcher is a point that decides **which code gets invoked**. If input data can arbitrarily select a call target, the dispatcher becomes a boundary requiring verification.

### 13.1. Validating Call Targets

- Look up only within allowed registries.
- Verify the handler exists and is active.
- Validate input types and structure.
- Check permissions of the event emitter or requester.
- Bound payload sizes and invocation counts.
- Define behavior for unsupported event types.

Never convert an arbitrary input string directly into a function name and invoke it without an allowlist and proper authorization checks.

### 13.2. Whose Permissions Does the Callback Run With?

A callback may run with the privileges of the process or runtime-owning component, not necessarily those of the event emitter. Therefore, determine:

- How caller identity is propagated.
- Whether the handler is allowed to access resources on behalf of the caller.
- Whether authorization must be re-checked at dispatch time.
- Whether a callback can invoke other privileged handlers.

Registering a callback must not become an unintended way to bypass system access controls.

## 14. Performance and Observability of Dispatch Paths

Indirect calls and callbacks increase flexibility, yet add costs:

| Cost component | Potential cause |
|---|---|
| Lookup | Scanning registries, handler tables, or runtime types |
| Allocation | Creating callback, event, closure, or message objects |
| Queueing | Enqueueing and dequeuing events |
| Scheduling | Selecting next worker or task |
| Synchronization | Locking registries, queues, or shared state |
| Context propagation | Attaching trace IDs, request contexts, or cancellation |
| Retry | Re-executing handlers after errors/timeouts |

Not every indirect call is noticeably slow. Costs depend on frequency, implementation, data locality, worker count, and actual workload weight. Measure rather than guessing from mechanism names.

### 14.1. Tracing an Event End-to-End

A useful trace should correlate:

- Event/request ID.
- Emitter source and timestamp.
- Chosen queue or route.
- Invoked handler and handler version.
- Worker/thread/task ID.
- Start time, end time, and queue wait duration.
- Outcome, errors, retries, and cancellation.

~~~text
event_id=evt-42
source=network-input
route=ORDER_CREATED
queue=orders
handler=process_order
task_id=task-81
worker_id=worker-3
queue_wait_ms=4
handler_duration_ms=27
result=success
~~~

These values are purely examples. Avoid logging entire payloads or sensitive data unless required for investigation.

### 14.2. Separating Queue Wait and Handler Time

A callback with high total completion time may result from:

- Events sitting long in the queue.
- Slow dispatcher lookups or insufficient workers.
- Handlers doing heavy CPU work.
- Handlers waiting on I/O or locks.
- Retries or nested callbacks.

Separating these intervals helps pinpoint the exact layer needing improvement.

## 15. Practical Scenario: Dispatching Requests to Handlers

A service receives requests to create, update, and delete profiles. Rather than writing huge conditional chains everywhere, the service registers handlers by request type.

~~~mermaid
flowchart TD
    A["Receive message"] --> B["Validate source and payload"]
    B --> C["Look up route by message type"]
    C --> D{"Handler registered?"}
    D -->|No| E["Report unsupported type"]
    D -->|Yes| F["Enqueue into matching queue"]
    F --> G["Worker picks up message"]
    G --> H["Invoke callback/handler"]
    H --> I{"Result"}
    I -->|Success| J["Record completion"]
    I -->|Retryable error| K["Bounded retry"]
    I -->|Non-retryable error| L["Dead-letter / report error"]
    K --> F
~~~

### Contracts to Define

1. Which handler does each message type map to?
2. What payload and context does the handler receive?
3. Are multiple workers allowed to process the same message type?
4. Does the same profile require sequential processing per key?
5. Can the handler be invoked repeatedly on retries?
6. When a handler fails, is the message retried, dead-lettered, or rejected?
7. When the service shuts down, how are queues and running callbacks handled?

### Example: Per-Key Ordering

Suppose two messages both update profile X, while another updates profile Y. The system can guarantee:

- Updates to X are processed sequentially.
- Updates to Y can run in parallel with X.
- Ordering across different profiles is not guaranteed.

This increases parallelism while preserving invariants for each profile. However, if the handler calls external services, one must consider idempotency and late-arriving responses.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Callbacks are always asynchronous." | Callbacks can be invoked synchronously, asynchronously, or via queues depending on the contract. |
| "Async callbacks always run on another thread." | A single-threaded event loop can invoke callbacks later on the same thread. |
| "Registering a callback means it will be called." | Events may not occur, may be cancelled, lack handlers, or be dropped under delivery policies. |
| "Unregistering stops a running callback." | Cancellation may only prevent future calls; separate semantics are needed for running/queued callbacks. |
| "FIFO guarantees global ordering." | FIFO applies only within the scope of a single queue and how items are enqueued. |
| "More workers always increases throughput." | Contention, queues, external resources, and synchronization can become bottlenecks. |
| "One failing callback must halt the dispatcher." | Error isolation and propagation depend on the dispatcher's contract. |
| "Using callbacks eliminates all dependencies." | Callbacks still have dependencies on lifetimes, ordering, data, permissions, and the scheduler. |
| "TLS suffices to keep context for every callback." | Callbacks may run on another worker or tasks may resume on different threads. |
| "Retries ensure operations happen only once." | Retries can create duplicates; idempotency and state tracking are needed. |

## 17. Applied Exercises

### Exercise 1 — Distinguishing Direct and Indirect

A system has two processing styles:

~~~text
A:
    call handle_create(record)

B:
    handler = registry[record.type]
    call(handler, record)
~~~

Point out differences in target selection, extensibility, and new failure modes that can appear in B. Why must B handle the case where the registry lacks a handler?

### Exercise 2 — Synchronous or Asynchronous Callback?

A function registers a callback. Two implementations exist:

- Approach 1 calls the callback immediately before the registration function returns.
- Approach 2 puts the callback in a queue and calls it later.

Analyze:

1. When can the callback become reentrant?
2. Which approach can alter observed ordering?
3. What does unregistering mean in each approach?
4. If the callback throws an error, who is responsible for handling it?

### Exercise 3 — Designing a Dispatcher

A service has four event types. Design the registry/route table, queues, and workers. Specify:

- Behavior when no handler exists.
- Payload validation.
- How ordering by a data key is guaranteed.
- Retry and dead-letter policies.
- How queue wait time and processing duration are observed.

### Exercise 4 — Callback Lifetime Bug

Object A registers a callback with event source B. A is destroyed while B retains the callback. When an event fires, the callback accesses A's data.

Describe the errors that can arise and propose at least two lifetime management approaches. Distinguish unregistering from cancelling a callback that has already started running.

### Exercise 5 — Task Migration and Context

A callback starts on worker T1, waits for I/O, and resumes on worker T2. Request context was stored in T1's TLS.

Explain why the callback can read the wrong context, and propose task-local/context propagation or explicit context passing.

### Exercise 6 — Backpressure

An emitter produces 5,000 events/second, while handlers process an average of 3,000 events/second. Explain why the queue grows over time if input rate stays above processing capacity. Propose throttling methods and state the trade-offs of each.

## 18. Checklist for Auditing Indirect Calls and Callbacks

When encountering a new dispatch or callback system, ask:

1. **How are call targets represented?** Pointer, interface, handler table, registry, command, or message route?
2. **Who registers and who invokes?** Which component owns the registration and decides dispatch timing?
3. **Is the callback synchronous or asynchronous?** Can it run inline, via queue, or on another worker?
4. **What is the calling contract?** How are parameters, results, errors, call counts, and ordering specified?
5. **What is the lifecycle?** Who unregisters, are queued callbacks cancelled, and how are objects kept alive?
6. **Can reentrancy happen?** Can the callback call back into the event-emitting component?
7. **Does it run concurrently?** How is shared data protected or partitioned?
8. **How is context propagated?** Is thread-local suitable if tasks switch workers?
9. **How are errors and cancellation handled?** Can retries produce duplicate side effects?
10. **Is the queue bounded?** Within what scope are backpressure, ordering, and durability guaranteed?
11. **Are call targets permission-checked?** Who is authorized to register and execute handlers?
12. **Is the path observable?** Are event IDs, routes, handlers, tasks/workers, queue wait, and handler duration recorded?

Indirect calls, callbacks, and dispatch are mechanisms that decide **who performs the next operation and when**. By clearly understanding target selection, calling contracts, registration lifecycles, queues, schedulers, and concurrency bounds, we can trace software control flow accurately — regardless of the language a program is written in or the runtime it runs on.
