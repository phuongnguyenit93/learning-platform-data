# Callbacks, Futures, Promises, and Representing Unready Results

An operation may start at one moment and only yield a result later. For instance, a program sends a network request, reads a file, waits on a timer, or delegates computation to a worker. If an execution unit must sit idle waiting for the result, processing resources can be tied up without useful work being done. **Asynchronous execution** lets a program start an operation, continue doing other work, and process the result once the operation finishes.

The runtime needs a way to represent the "no result yet" state, a mechanism to notify when the result is ready, and rules to deliver the result or error to consumers. **Callback**, **future**, and **promise** are three common concepts used to organize that interface. They can be combined: a promise represents the side completing the work, a future represents the side awaiting/receiving the result, and a callback or continuation describes what to do when the result appears.

Within the **RUNTIME_FUNDAMENTALS** module, this material covers runtimes of programs and software in general, independent of any specific programming language. API names, callback registration mechanisms, cancellation support, and continuation execution policies vary across runtimes; the principles below focus on state, control flow, ownership, and result delivery.

## 1. Synchronous and Asynchronous

### 1.1. Synchronous Execution

In a synchronous call, the caller typically continues only after the invoked operation returns a result or error:

~~~text
Caller
   │
   ▼
Invoke operation
   │
   ▼
Execute / wait for completion
   │
   ▼
Return result or error
   │
   ▼
Caller continues
~~~

If a file read takes a long time, the calling thread may be blocked for that entire duration. This approach is simple and suitable when operations are short, or when waiting does not cause significant waste.

### 1.2. Asynchronous Execution

In an asynchronous organization, the caller starts an operation and receives a representation for a result that will exist in the future. It can continue other work; when the operation finishes, the runtime notifies it or allows retrieving the result:

~~~text
Caller
   │
   ▼
Start asynchronous operation
   │
   ├────────► Receive unready result handle
   │
   ▼
Continue other work
   │                 Background operation / I/O
   │                         │
   │                         ▼
   │                   Complete or error
   │                         │
   └──── notification / continuation / callback
                             │
                             ▼
                      Process result
~~~

The key point is that **start time and result-availability time are decoupled**. The caller must know how to check, wait for, or register handling for when the result becomes ready.

### 1.3. Asynchronous Does Not Mean Parallel

An asynchronous operation can:

- Wait on I/O performed by the OS or device.
- Be monitored by an event loop that runs a continuation when an event arrives.
- Be submitted to a worker pool to compute on another thread.
- Be split by the runtime into steps and interleaved on the same thread.

Therefore:

- **Asynchronous** describes how waiting and resuming after an operation finishes are organized.
- **Concurrent** describes multiple tasks making progress within the same time span.
- **Parallel** describes multiple tasks actually running at the same time on different processing units.

A single-threaded event loop can handle many asynchronous operations without running application code in parallel. Conversely, a worker pool can execute asynchronous work across multiple threads.

## 2. Unready Results and Operation Lifecycle

### 2.1. Why Represent the Pending State?

When an operation has not finished, the program cannot yet return a final value. Instead of pretending to have a result or keeping a thread waiting, the runtime returns an object/handle representing the future result.

Common states of an operation:

- **Pending:** executing or waiting; no final result yet.
- **Fulfilled/Completed:** finished successfully with a result value.
- **Rejected/Failed:** finished with an error.
- **Cancelled:** cancelled via a supported mechanism.

Some APIs model cancellation as a form of error; others use a separate state. Some systems also have TimedOut or Abandoned states. Check the specific runtime's contract.

~~~text
                  start
                    │
                    ▼
                 PENDING
              /     |      \
        success   error    cancel
            │       │        │
            ▼       ▼        ▼
        COMPLETED FAILED  CANCELLED
~~~

In many promise/future models, terminal states are final: once a final result has been published, it cannot be replaced with another result. An API may define specific exceptions, but consumers should rely on a single-completion contract.

### 2.2. Result Value and Error

An asynchronous result handle must represent both outcomes:

~~~text
AsyncResult<T>
  ├── Pending
  ├── Success(value: T)
  └── Failure(error)
~~~

This is a conceptual model. Some APIs separate status and value; some throw exceptions when retrieving the result; some return a Result/Either type; some pass errors as a callback parameter.

Crucially, errors must not vanish simply because the operation has left the caller's stack. The runtime needs an error delivery path to the consumer.

### 2.3. Does an Operation Complete Once or Multiple Times?

Futures/promises typically represent a single final result for one logical operation. Callbacks can be used in several styles:

- One-shot completion callbacks receiving a result or error.
- Event callbacks invoked multiple times whenever new data/events arrive.
- Progress callbacks invoked multiple times followed by one completion.

Do not assume every callback is invoked only once. The contract should specify invocation count, ordering, execution thread, and deregistration.

## 3. Callback

### 3.1. What Is a Callback?

A **callback** is a function or procedure passed to another component so that component can invoke it when an event or condition occurs. For asynchronous operations, callbacks are commonly used to process the result when work finishes.

~~~text
Caller
   │
   ├── start operation
   └── register callback
             │
             ▼
       Operation proceeds
             │
             ▼
        Result ready
             │
             ▼
       Call callback(result)
             │
             ▼
       Caller processes result
~~~

Depending on the API, callbacks may be invoked by an event loop, an I/O completion thread, a worker pool, or directly on the current thread. Callers must know where callbacks run and when they may execute.

### 3.2. Completion Callbacks

A completion callback can receive results and errors per a contract:

~~~text
start_operation(input, callback)

callback(error, result):
    if error exists:
        handle_error(error)
    else:
        handle_result(result)
~~~

This is the error-first callback style common in some ecosystems, though not a universal standard. Other APIs may use two separate callbacks, a result object, or a status data type.

### 3.3. Callbacks May Run Synchronously or Asynchronously

Having "async" in a function name is not enough to conclude the callback always runs after the starter function returns. Some APIs invoke the callback immediately if the result is already ready; others guarantee the callback is always queued to run on a later turn.

~~~text
start_operation(callback)
  ├─ case A: callback runs immediately inside the call
  └─ case B: callback is scheduled to run later
~~~

If a callback can run immediately, caller state must be prepared before registration or API invocation. If the API guarantees deferred callbacks, still verify queue ordering and execution thread documentation.

### 3.4. Nested Callbacks and Callback Hell

When one async step depends on the result of the previous step, programs may nest callbacks:

~~~text
read_config(callback:
    load_data(callback:
        process_data(callback:
            save_result(callback:
                notify_completion()
            )
        )
    )
)
~~~

Deep nesting makes control flow hard to read, hard to handle errors uniformly, and hard to manage cancellation. This phenomenon is commonly called **callback hell** or the pyramid of doom.

Ways to reduce complexity:

- Extract callbacks into named functions with clear responsibilities.
- Use a consistent error-handling path.
- Use promises/futures to chain operations.
- Use async state machines or await syntax if the runtime supports it.
- Group independent steps and await all of them with an appropriate primitive.

### 3.5. Callback Risks

- Callback runs on an unexpected thread and accesses data unsafely.
- Callback is invoked more times than expected.
- Callback is never invoked due to registration errors or an uncompleted operation.
- Callback holds references to objects whose lifetime has expired.
- Callback reenters a component in the middle of a partial state update.
- Callback throws an error, and the runtime lacks an appropriate error-forwarding mechanism.
- Callback runs too long and blocks an event loop or completion thread.

A callback contract should specify call count, execution thread/queue, ordering, error handling, cancellation, and ownership of passed data.

## 4. Future

### 4.1. What Is a Future?

A **Future** is a handle representing the result of work that will complete in the future. Consumers can hold a future to:

- Check whether the work has finished.
- Wait for the result.
- Retrieve the value or error once completed.
- Register a continuation to process when the result becomes ready.
- Combine the future with other asynchronous operations.

~~~text
Start work
    │
    ▼
Future<T>
    │
    ├── check status
    ├── wait for result
    ├── retrieve value/error
    └── register continuation
~~~

A future typically represents the consumer side of a result. It does not necessarily perform the work itself, nor does it necessarily grant authority to cancel the operation.

### 4.2. Futures Can Be Unready

A future can be in a pending state. In that case, retrieving the result in a blocking way can cause the current thread to wait. If the result is already ready, retrieving it can return immediately.

~~~text
future.status
    │
    ├── Pending ──► wait / register continuation
    │
    ├── Success ──► retrieve value
    │
    └── Failure ──► receive or throw error per API
~~~

### 4.3. Future Does Not Mean Thread or Task

A future represents a result and completion status. The work behind a future may execute on:

- A thread pool.
- An event loop.
- An OS I/O subsystem.
- A remote device or service.
- A runtime-managed task.

A future does not prove a new thread was created, nor does it guarantee parallel execution.

### 4.4. Blocking Wait/Get and Blocking Risks

Some APIs provide wait or get operations to wait for a result. Calling them on an event loop thread or the sole worker needed to process the very event that completes the future can cause deadlock or halt progress.

Conceptual example:

~~~text
Event loop thread:
  future = start_async_io()
  future.get()          // blocks event loop

I/O completion:
  needs event loop to process and complete the future
~~~

If completion requires the very event loop that is currently blocked, the future can never complete. Therefore, use non-blocking continuations/await, or only wait on threads permitted to block by design.

## 5. Promise

### 5.1. What Is a Promise?

A **Promise** typically represents the side creating or completing an asynchronous result (producer). The component owning the promise publishes one of the final outcomes:

- Complete successfully with a value.
- Fail with an error.
- Potentially transition to cancelled if the API supports it.

In many designs, a promise creates or yields a corresponding future. The consumer holds the future; the producer holds the promise and completes it.

~~~text
             Producer
                 │
                 ▼
              Promise
              /     \
       success      failure
           │           │
           └─────┬─────┘
                 ▼
             Future<T>
                 │
                 ▼
              Consumer
~~~

### 5.2. Completing a Promise

Pseudocode:

~~~text
promise = create_promise()
future = promise.get_future()

perform_work:
    if succeeded:
        promise.set_value(result)
    if failed:
        promise.set_error(error)
~~~

Actual operation names might be resolve/reject, set_value/set_exception, or complete/fail. What matters is that the promise is responsible for publishing the result to the future per the API contract.

### 5.3. Completing Once

In a single-result promise model, a promise may only be completed once. Calling set_value after set_error, or completing twice, can return an error, throw an exception, or violate the contract.

If work produces multiple events or chunks of data over time, a single future is usually not the right representation. You may need a stream, observable, async iterator, channel, or queue instead.

### 5.4. Promises Do Not Run Work on Their Own

A promise describes the authority to publish a result; it does not necessarily spawn a thread or execute background work. The producer could be:

- A callback receiving an I/O completion.
- A worker performing computation.
- A component receiving messages from another process.
- A timer or event source.
- Another layer forwarding results from an external system.

The promise bridges completion processing with whoever holds the future.

## 6. Relationship Between Callbacks, Futures, and Promises

### 6.1. Comparing Roles

| Concept | Primary Role | How Results Are Delivered |
|---|---|---|
| Callback | Describes a function to be called when an event/result occurs | Runtime invokes the registered function |
| Future | Consumer-side handle for a future result | Wait, retrieve result, or register continuation |
| Promise | Producer-side handle to publish the final result | Set/resolve value or reject/fail |

### 6.2. Promise and Future as Two Sides of One Result

A common pattern:

1. Producer creates a promise.
2. Promise provides a future.
3. Consumer receives the future and registers handling.
4. Producer completes the promise with a value or error.
5. Future transitions to a terminal state and the consumer is notified.

Not every API uses these exact names or permission splits. Some systems use a combined promise/future object; some only return a future and manage the producer internally inside the runtime.

### 6.3. Callbacks Can Implement Continuations

When a consumer registers "do this work after the future completes," the runtime may store an internal callback. Hence callbacks and futures are not necessarily mutually exclusive:

~~~text
Future completes
      │
      ▼
Runtime retrieves registered continuation
      │
      ▼
Enqueue callback into appropriate queue
      │
      ▼
Execute continuation
~~~

Futures provide state/result representation; callbacks provide one way to express follow-up work.

## 7. Continuations and Chaining

### 7.1. What Is a Continuation?

A **continuation** is the portion of work executed after a prior operation completes. It represents the "next step" in an asynchronous processing flow.

~~~text
Future A
   │ completes
   ▼
continuation: parse(data)
   │ completes
   ▼
continuation: save(result)
   │ completes
   ▼
continuation: notify()
~~~

### 7.2. Chaining

Futures can provide chaining operations: when the first future succeeds, the continuation runs and returns the next value or future. The runtime creates a new result handle representing the entire operation chain.

~~~text
Future A
   │ then(parse)
   ▼
Future B
   │ then(save)
   ▼
Future C
   │ then(notify)
   ▼
Final Future
~~~

If a step fails, the error can propagate to the next future without running success branches. An error-handling continuation can recover or transform the error so the chain continues.

### 7.3. Errors in Continuations

The runtime needs rules for when a continuation:

- Returns a normal value.
- Throws or produces an error.
- Returns another future.
- Is cancelled or cannot run.

A common model is that an error produced by a continuation transitions the output future to failed. If a continuation returns another future, the output future can track that inner future's result instead of treating a nested future as the final value. Details depend on the API.

### 7.4. Flattening

If a continuation returns another future, a flatten/unwrap operation can link the inner future's state to the outer future:

~~~text
Future<A>
   │ continuation returns Future<B>
   ▼
Future containing Future<B>
   │ flatten
   ▼
Future<B>
~~~

Flattening avoids multiple levels of nested futures and keeps error and cancellation flow clear.

## 8. Combining Multiple Asynchronous Operations

### 8.1. Waiting for All (all/join)

If multiple independent operations must complete before proceeding, the runtime may provide primitives similar to all, when-all, or join:

~~~text
Future A ──┐
Future B ──┼──► Wait for all ───► Aggregated result
Future C ──┘
~~~

The combined future usually completes only after all input futures complete. Error policies vary: fail-fast when any future fails, wait for all and then report errors, or preserve a collection of results/errors.

### 8.2. Waiting for the First (any/race)

A primitive similar to any or race completes when one of the operations satisfies a defined condition:

~~~text
Future A ──┐
Future B ──┼──► Pick first result
Future C ──┘
~~~

The first result may be a success or an error depending on the API. Remaining operations are not necessarily cancelled automatically; stopping them requires explicit cancellation.

### 8.3. Timeout via Race

An operation with a timeout can be structured as a race between a work future and a timer future. If the timer finishes first, the caller receives a timeout. However, that does not automatically stop the original work.

~~~text
Work future  ──┐
               ├──► First result
Timer future ──┘
~~~

If the original operation continues, you must decide how to handle late results and whether background resources can be cancelled.

## 9. Event Loops and Where Continuations Execute

### 9.1. Event Loop

An event loop waits for events such as I/O completions, timers, or messages. When an event arrives, it places the corresponding callback/continuation into a queue and executes it on the loop's thread.

~~~text
I/O / Timer / Message
          │
          ▼
    Event notification
          │
          ▼
    Ready callback queue
          │
          ▼
       Event loop
          │
          ▼
    Run continuation
~~~

In this model, many operations can be pending without each operation holding a dedicated thread. However, if one callback runs too long, the event loop cannot process other callbacks during that time.

### 9.2. Thread Pool

A runtime may submit continuations to a thread pool. Idle workers pull continuations from a queue and execute them. This allows CPU-bound work to run in parallel, but introduces synchronization requirements when multiple continuations access shared data.

### 9.3. Continuations May Run Inline

Some APIs execute a continuation directly on the thread that completes the future if the future is already ready or if policy allows inline execution. Other APIs always enqueue continuations onto a designated executor.

Differences impact:

- Reentrancy and call ordering.
- Deadlocks if callbacks run while locks are held.
- Thread affinity for UI or resources.
- Latency and fairness across tasks.

Explicitly specify which executor/scheduler is responsible for running continuations rather than relying on assumptions about the current thread.

## 10. Await and Asynchronous State Machines

### 10.1. Await as a Continuation Point

Some runtimes provide syntax or APIs similar to await to express: if the result is not yet ready, suspend the task and resume the remainder once the result is available.

~~~text
async function process():
    data = await read_async()
    result = await parse_async(data)
    await save_async(result)
    return result
~~~

This is pseudocode. Await does not necessarily block a thread. The runtime can save necessary state, register a continuation, and return the thread/worker to the pool.

### 10.2. State Machine Underneath

An asynchronous function can be transformed into a state machine:

~~~text
START
  │
  ▼
Call read data
  │
  ├── not done ──► SUSPENDED_1
  │                   │ completed
  └───────────────────┘
                      ▼
                 Parse data
                      │
                      ├── not done ──► SUSPENDED_2
                      │                   │ completed
                      └───────────────────┘
                                          ▼
                                      Completed
~~~

The runtime stores the resumption position, variables still needed, and error/cancellation state. When the awaited operation finishes, the state machine is scheduled to continue.

### 10.3. Await Does Not Create Parallelism by Itself

If a task performs two sequential awaits, the second operation usually starts only after the first finishes, unless the API has different semantics. If two operations are independent, start both first and then await both using an appropriate all/join primitive.

~~~text
future_A = start_A()
future_B = start_B()

a, b = await all(future_A, future_B)
~~~

This is the difference between serializing two waits and overlapping two independent operations.

## 11. Error Handling in Asynchronous Flows

### 11.1. Errors No Longer Live on the Original Call Stack

With synchronous calls, errors can propagate back up the active stack. With async operations, the initiating function may have returned long before the error occurs. Thus errors must be stored in result state and routed via callbacks, futures, promises, or task continuations.

### 11.2. Three Places Errors Can Appear

- **Initiation error:** unable to create or register the operation—for example, invalid arguments or resource exhaustion at call time.
- **Operation error:** I/O, computation, or external service fails after the operation has started.
- **Continuation error:** result-handling code itself raises an error.

An API may report initiation errors immediately via return/exception, while operation errors are delivered through the future/callback. Both paths must be handled.

### 11.3. Do Not Neglect Errors

If a future is discarded without anyone observing its error, the runtime may:

- Log or emit a warning.
- Retain the error until the future is read.
- Leave the error unhandled per the API contract.

Do not assume the runtime always logs every async error automatically. Each operation needs a designated party responsible for handling or forwarding errors.

### 11.4. Errors When Combining Multiple Futures

With all, know whether one failure cancels the remaining tasks. With any, know whether the first error ends the race or only the first success is chosen. When multiple operations fail, decide whether to keep the first error, a collection of errors, or partial results.

## 12. Cancellation, Timeout, and Late Results

### 12.1. Cancellation Is Typically Cooperative

A cancel request does not guarantee the operation stops immediately. Many APIs use cancellation tokens or signals so operations check at safe points, stop, release resources, and finish with a cancelled state.

~~~text
Pending operation
      │
      ├── completes normally ──► Success/Failure
      │
      └── receives cancel request
                │
                ▼
          Check cancellation
                │
                ▼
          Stop safely / cleanup
                │
                ▼
             Cancelled
~~~

An I/O operation or remote service may not support true cancellation. In that case, the runtime may simply stop waiting on the caller side while background work continues.

### 12.2. Timeout Does Not Mean Cancellation

A timeout states that the caller no longer wants to wait past a deadline. It does not necessarily prove the background operation stopped or produced no side effects.

For example, a request sent to an external service may finish on the server after the client has timed out. If the client retries without an idempotency key or reconciliation mechanism, the business operation could be executed twice.

### 12.3. Late Results

If the caller timed out or cancelled but a completion still arrives, the runtime needs rules:

- Discard the result if no recipient remains.
- Log or capture state for reconciliation.
- Complete resource cleanup.
- Do not invoke deregistered callbacks.
- Do not wake finished or cancelled tasks.

A generation/token or terminal state can distinguish completions from an older wait versus a new operation.

## 13. Lifetime and Ownership in Asynchronous Code

### 13.1. Callbacks Can Run After the Registering Function Returns

The function initiating an operation may return while the callback is still waiting for I/O. If the callback holds references to local variables or destroyed objects, it can cause use-after-free.

~~~text
function start():
    buffer = create_buffer()
    start_io(callback:
        process(buffer)
    )
    return

// callback may run after the function has returned
// buffer lifetime may have ended if ownership is not retained.
~~~

Ensure data used by callbacks stays alive until the callback finishes or is safely cancelled. You can copy data, transfer ownership, or use handles with managed lifetimes.

### 13.2. Promises/Futures Also Have Lifetimes

A promise destroyed before completion may cause the corresponding future to receive a broken-promise error, be cancelled, or enter an API-dependent state. A dropped future does not necessarily cancel background work.

Determine who owns the promise, who holds the future, and who is responsible for completing or failing if the producer terminates abnormally.

### 13.3. Do Not Hold Resources Longer Than Necessary

A continuation may capture closures or contexts containing large amounts of data. If a future is held in a cache or queue for a long time, those references can extend the lifetime of buffers, connections, or large objects.

Release unneeded references, deregister callbacks when appropriate, and bound pending operations.

## 14. Backpressure and Bounding Pending Work

### 14.1. Pending Work Can Grow Without Bound

If a program starts operations faster than they complete, pending futures and waiting callbacks can grow continuously. Each operation can retain metadata, buffers, connections, or object references.

~~~text
Submit rate > Completion rate
             │
             ▼
      Pending queue grows
             │
             ▼
  Memory / connections / workers load rises
             │
             ▼
     Latency and errors increase
~~~

### 14.2. Backpressure

**Backpressure** limits work acceptance rate based on downstream processing capacity. Techniques include:

- Bounded queues.
- Limiting pending futures/tasks.
- Semaphores limiting concurrent operations.
- Batching or coalescing requests.
- Rejecting or delaying work acceptance when overloaded.
- Applying timeouts and bounded retry policies.

Asynchrony avoids blocking threads while waiting, but it does not eliminate resource limits. A system can still overload if it accepts too many pending operations.

## 15. Common Design Mistakes

| Mistake | Consequence | Mitigation |
|---|---|---|
| Blocking an event loop with synchronous future waits | Event loop cannot process needed completions | Use non-blocking continuations/await |
| Deeply nested callbacks | Hard to read, handle errors, and cancel | Extract functions or use chaining/async state machines |
| Ignoring future errors | Errors lost or surfaced late | Attach error handlers and define error ownership |
| Assuming callbacks always run after function returns | Reentrancy or uninitialized state | Read callback contract and prepare state beforehand |
| Callbacks invoked more times than expected | Duplicate processing, repeated updates | Clarify one-shot vs repeating callback; guard state |
| Dropping a future thinking work cancels | Background work keeps running and holding resources | Use explicit cancellation APIs |
| Retrying after timeout when operation still has side effects | Retries duplicate operations | Idempotency keys and result reconciliation |
| Continuations running on the wrong thread | Thread affinity violations or data races | Specify executor/scheduler |
| Closures holding references too long | Increased memory retention or UAF if lifetime is wrong | Define ownership and release captures |
| Unbounded submission | Uncontrolled growth of pending work and memory | Bounded queues, semaphores, and backpressure |
| Awaiting a future depending on the blocked worker itself | Deadlock or thread pool starvation | Avoid blocking waits on workers needed for completions |
| Combining futures with unclear error rules | Lost errors or wrong branch cancellation | Define fail-fast, collect-all, and cancellation policies |

## 16. Comprehensive Example: Loading Data and Generating a Report

A service needs to read data, load additional metadata, generate a report, and save the result. The first two operations are independent:

~~~text
start_read_data() ──────┐
                       ├──► When both finish
start_load_metadata() ─┘           │
                                   ▼
                              create_report
                                   │
                                   ▼
                               save_report
                                   │
                                   ▼
                                 notify
~~~

### 16.1. Expressing with Futures

~~~text
data_future = start_read_data()
meta_future = start_load_metadata()

combined = when_all(data_future, meta_future)

report_future = combined.then(results:
    create_report(results.data, results.metadata)
)

saved_future = report_future.then(save_report)
final_future = saved_future.then(notify)
~~~

Pseudocode illustrates the dependency chain. If create_report or save_report returns a future, the chaining API needs flattening so the final future represents the actual outcome.

### 16.2. Error Flow

- If reading data fails, report the error for the combined result per the when_all policy.
- If metadata fails, decide whether to use default values or fail completely.
- If report creation fails, do not run the save step.
- If saving succeeds but sending the notification fails, the business result might be "saved, notification unsent" rather than treating the whole operation as failed in a way that hides information.

### 16.3. Timeout and Cancellation

If the caller times out while waiting for data reading, decide whether to cancel both input operations. If one operation finished and the other did not, cleanup and handling of late results must be defined. If saving the report already succeeded, timing out on notification must not cause the system to regenerate the report unintentionally.

This example shows that futures/promises/callbacks are not merely syntax; they force designs to be explicit about dependencies, errors, lifetimes, and terminal states.

## 17. Asynchronous API Design Checklist

When designing or using an asynchronous API, determine:

1. **How is the result represented?** Callback, future, promise, task, stream, or another handle?
2. **Which states are supported?** Pending, success, failure, cancelled, timeout?
3. **Who produces and who consumes the result?** Who holds the promise, future, or callback?
4. **How many times does it complete?** One final result or multiple events?
5. **Where do callbacks/continuations run?** Inline, event loop, worker pool, or designated executor?
6. **Can it block?** Which wait/get operations are safe on the current thread?
7. **Which path do errors take?** How are initiation errors, operation errors, and continuation errors delivered?
8. **How effective is cancellation?** Does it truly stop work or merely stop waiting?
9. **How are lifetimes guaranteed?** How long do captured data, buffers, and resources stay alive?
10. **How is load bounded?** Are there bounded queues, concurrency limits, and backpressure?

## 18. Self-Check Questions

**Question 1.** How does asynchronous execution differ from synchronous execution?

**Answer:** The caller can start an operation and continue without waiting for the result immediately within the call; the result is received or processed after the operation finishes.

**Question 2.** Does asynchronous mean running in parallel?

**Answer:** No. A single-threaded event loop can coordinate many asynchronous operations without running application code in parallel.

**Question 3.** What does pending signify?

**Answer:** The operation has been started or registered, but does not yet have a final result.

**Question 4.** What is a callback?

**Answer:** A function passed to another component so that component invokes it when an event or result occurs.

**Question 5.** How do futures and promises typically differ?

**Answer:** A future is usually the consumer-side handle for awaiting/receiving a result; a promise is usually the producer-side handle for publishing a value or error. Exact splits depend on the API.

**Question 6.** Does a future necessarily create a new thread?

**Answer:** No. A future represents state and a result; the work can run on an event loop, worker pool, I/O subsystem, or another mechanism.

**Question 7.** Why can a blocking wait inside an event loop cause deadlock?

**Answer:** If the event loop itself is needed to process completions to settle the future, blocking the loop prevents completions from being processed.

**Question 8.** What is a continuation?

**Answer:** The portion of work performed after a previous asynchronous operation completes.

**Question 9.** Does a timeout automatically cancel background work?

**Answer:** No. A timeout may only end the caller's wait; background work needs an explicit cancellation mechanism.

**Question 10.** Why do callbacks require clear lifetime rules?

**Answer:** Callbacks can run after the registering function has returned. Data or objects referenced by the callback must stay alive until the callback finishes or is safely cancelled.

**Question 11.** Why is backpressure needed in asynchronous systems?

**Answer:** To bound the number of pending operations and prevent queues, memory, connections, or workers from growing uncontrollably when intake exceeds completion rate.

## 19. Mental Summary

Asynchronous execution decouples when work starts from when its result becomes available. While work is unfinished, the runtime needs to represent the **pending** state and provide a way to notify or resume once the result becomes ready.

A **callback** describes a function invoked when an event occurs. A **future** is the consumer-side handle for a future result. A **promise** is typically the producer-side handle for publishing a value or error. Continuations and chaining link async steps together; event loops or worker pools determine where they execute.

Issues requiring explicit design include errors, cancellation, timeouts, late results, execution threads, data lifetimes, and backpressure. Asynchrony does not automatically create parallelism and does not remove resource limits. Understanding these states and contracts properly helps build predictable, safe, and diagnosable asynchronous runtimes and software.
