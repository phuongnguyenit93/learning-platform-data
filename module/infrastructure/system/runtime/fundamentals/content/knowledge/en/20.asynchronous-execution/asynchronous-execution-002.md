# Registering Work and Receiving Completion Notifications

An operation may need to wait on the network, disk, a device, or another component. If the calling flow must wait until the operation finishes, that wait time can occupy a worker and reduce capacity to serve other work. Under the **asynchronous execution** model, the caller registers the work, receives an identifier or tracking object, and continues doing other work. When the operation completes or fails, the runtime notifies the result so the program can continue processing.

The core of this model is separating **the time an operation is initiated** from **the time its result is received**. Successful registration only indicates that the system accepted or started the request per the API contract; it does not mean the operation is finished. The program must track the lifecycle, correlate results with the right requests, and keep required data alive until no party is using it.

This lesson belongs to the **Asynchronous Execution** chapter of **RUNTIME_FUNDAMENTALS**. Here, "runtime" means the runtime of programs and software in general, independent of any single programming language. The concepts apply to I/O, worker pools, event loops, background tasks, processes, and devices; exact registration and completion mechanisms depend on the operating system or runtime.

## 1. Why Register First and Receive Notifications Later?

Suppose a service needs to read data from the network:

- Request A issues a read and must wait for a network response.
- While A waits, requests B and C can still be processed.
- When A's data arrives, the runtime notifies the program to resume processing A.

If every request had to keep a worker blocked for the entire I/O duration, the number of workers required could grow very quickly when wait times are long. The asynchronous model allows a worker to initiate the operation and yield execution control.

A generalized flow:

1. Prepare the data and state needed for the operation.
2. Register/submit the work to the runtime, OS, or service.
3. Receive an acceptance status, operation ID, handle, or future.
4. Continue other work instead of waiting for the result immediately.
5. Upon completion, the runtime emits a callback, event, or completion record.
6. The program retrieves the result, handles data/errors, and finishes the operation's lifecycle.

## 2. How Do Synchronous and Asynchronous Differ?

**Synchronous** generally means the caller receives the result within the current control flow and may have to wait for the operation to finish. **Asynchronous** separates initiation from receiving the result; the caller can proceed before the operation completes.

| Aspect | Synchronous | Asynchronous |
| --- | --- | --- |
| Initiation | Calls the operation and waits for the result | Submits/registers the operation |
| Calling flow | May be blocked | Can continue other work |
| Result | Returned directly upon completion | Arrives later via callback, event, future, or completion queue |
| State management | Typically lives on the current call stack | Must retain operation state across multiple points in time |
| Errors | May be returned directly or thrown as exceptions | May arrive when receiving completion |
| Cancellation | Caller may stop waiting or request cancellation depending on API | Requires an explicit cancellation protocol and handling of late completions |

Not every API named async guarantees non-blocking behavior in every phase. Creating a request, allocating buffers, acquiring locks, or submitting to the OS may still perform some synchronous work. Read the API contract.

## 3. Asynchronous Does Not Mean Running in Parallel

Three concepts are often confused:

- **Asynchronous:** the caller does not need to wait for the operation to finish before continuing.
- **Concurrent:** multiple tasks have overlapping lifetimes and can make progress interleaved over time.
- **Parallel:** multiple tasks actually execute at the same instant on different processing units.

A single-threaded event loop can handle many asynchronous operations: it submits I/O, processes other work, and receives completions later. Operations have overlapping lifetimes, yet callbacks may execute one after another on a single thread.

Conversely, a worker pool can process completions or background tasks across multiple threads and run in parallel. Asynchrony itself does not determine thread count or degree of parallelism.

## 4. Lifecycle of an Asynchronous Operation

An asynchronous operation typically has the following conceptual states:

| State | Meaning |
| --- | --- |
| Created | Work descriptor and necessary data have been created |
| Submitted | Request has been sent to the runtime/OS/service |
| Pending | Waiting for execution or resources |
| Completing | Result is being delivered or processed |
| Completed | Finished successfully |
| Failed | Finished with an error |
| Cancellation requested | Cancellation was requested, though not necessarily stopped yet |
| Cancelled | System confirmed the operation was cancelled per contract |

Diagram:

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Submitted: Submit
    Submitted --> Pending: Accepted
    Submitted --> Failed: Submit failed
    Pending --> Completing: Completion arrived
    Pending --> CancellationRequested: Request cancel
    CancellationRequested --> Cancelled: Cancel confirmed
    CancellationRequested --> Completing: Completion won the race
    Completing --> Completed: Success result
    Completing --> Failed: Error result
    Completed --> [*]: Consume and cleanup
    Failed --> [*]: Consume and cleanup
    Cancelled --> [*]: Cleanup
```

This is a general model. A specific API may merge some states, return a result synchronously upon submit, or report a completion even when the operation finishes very quickly.

### 4.1. Successful Submit Is Not Completion

A submit call may return:

- Request accepted; the result will arrive later.
- Operation completed immediately and the result is ready.
- Unable to register due to invalid arguments, resource exhaustion, or handle state.

The caller must distinguish **registration errors** from **execution errors**. If submit fails immediately, no completion record may ever be emitted. If submit succeeds and the I/O operation fails afterward, the error usually surfaces in the completion.

## 5. Registering Work: What Needs to Be Stored?

To handle completion accurately, the runtime or application must keep sufficient context associated with the operation. A conceptual descriptor might include:

```text
Operation:
    operation_id
    resource_handle
    operation_type
    input_buffer
    output_buffer
    requested_length
    deadline
    cancellation_state
    completion_handler
    user_context
```

Not every API requires the caller to construct this structure manually; some runtimes encapsulate most state inside a task/future or request object. Nevertheless, the required information must exist somewhere until completion is handled.

### 5.1. Operation ID and Correlation ID

**Operation ID** identifies a specific asynchronous operation. When multiple operations are pending concurrently, each completion must be matched with the right operation.

**Correlation ID** can link an operation to a larger business request—for example, an order-creation request involving multiple I/O steps. One request can spawn multiple operation IDs sharing the same correlation ID.

Both IDs help:

- Locate the correct buffer and state to process.
- Match completions to the original request.
- Log and trace across multiple workers/services.
- Detect duplicate or late completions.
- Avoid mixing up results between operations of the same type.

Do not use a reusable array index without a generation/version counter; a stale completion could arrive after the slot has been reassigned to a new operation.

## 6. Ways to Receive Completion Notifications

Runtimes and operating systems provide several completion communication styles. Common ones include:

### 6.1. Callback

The caller registers a handler function to be invoked when the operation finishes:

```text
submit_read(handle, buffer, on_complete)

function on_complete(result):
    if result.success:
        process(buffer, result.bytes_read)
    else:
        handle_error(result.error)
```

Callbacks directly connect completion to follow-up processing. However, you must know where the callback runs:

- On an event loop thread.
- On a worker pool.
- On a thread managed by the OS or library.
- Immediately inside the submit call if the operation finishes synchronously on a fast path.

If the callback runs on an event loop thread, taking too long can block all other handlers. If it runs on another thread, shared state requires synchronization.

### 6.2. Future and Promise

A **Future** is an object representing a result that will exist in the future. A **Promise** (or completion source) is the side responsible for setting the success result or error.

```text
future = submit_async_operation()

future.then(function(result):
    process(result)
).catch(function(error):
    handle_error(error)
```

Futures make it easy to compose multiple async steps into a processing chain. A future typically completes once with a single result or error; multiple consumers may observe it depending on the API contract.

### 6.3. Completion Queue

With a completion queue, the runtime or OS pushes a record into a queue when an operation completes. A worker dequeues the record and looks up the corresponding operation state.

A completion record may contain:

- Operation ID or user context.
- Associated handle.
- Completion type.
- Byte count or result.
- Error/status code.

A completion queue works well when many I/O operations are active and you want centralized result processing via one or more workers.

### 6.4. Event or Notification

An event may signal that state has changed. The handler then reads state or fetches results from the corresponding storage. A notification does not necessarily carry the full result payload.

Crucially, understand whether the API reports **readiness** (the operation can be attempted) or **completion** (the operation has finished). These two models are not arbitrarily interchangeable.

## 7. How Do Callbacks, Futures, and Completion Queues Differ?

| Mechanism | How Results Are Received | Strengths | What Must Be Managed |
| --- | --- | --- | --- |
| Callback | Runtime invokes handler | Direct, few steps to obtain result | Callback context, runtime duration, reentrancy, errors inside handler |
| Future/promise | Consumer observes future result | Easy chaining and aggregation of multiple results | Future lifetime, exception propagation, cancellation semantics |
| Completion queue | Worker dequeues completion record | Centralized handling of many operations | ID matching, queue draining, backpressure, record lifetime |
| Event/notification | Receives state-change signal and reads state | Decouples signaling from data | Avoiding missed states, synchronization, and predicates |

A runtime can combine multiple mechanisms. For instance, the OS pushes a completion record to a queue; the runtime reads the record and completes a future; the future then invokes a callback or continuation.

## 8. Completions Can Arrive Very Fast or Out of Submit Order

Do not assume:

- Completion always arrives after the submit function returns.
- Operations complete in submission order.
- Callbacks always run on the same thread.
- Each notification carries only one result.
- An operation only completes after a noticeable wait.

An operation can complete immediately if data is already cached or no waiting is needed. A later-submitted operation can complete before an earlier one if resources and processing times differ.

### 8.1. Out-of-Order Completion

Example submitting three requests:

```text
Submit: A -> B -> C
Complete: B -> C -> A
```

If the program needs results in original order, it must store results by ID/sequence and emit them only when earlier items are ready. Never infer submit order from completion order.

### 8.2. Inline Completion and Reentrancy

Some APIs may invoke the callback directly inside the submit call if the operation finishes instantaneously. If the caller has not finished initializing state or is holding a lock, the callback can reenter the same component and cause reentrancy bugs or deadlock.

Read the API contract to know whether callbacks can run inline or are always deferred. If needed, make handlers reentrancy-safe or dispatch callbacks to an appropriate executor/queue.

## 9. Handling Results and Errors

A completion must distinguish at least:

- Success with data/result.
- Success with only partial processing.
- Operation error.
- Confirmed cancellation.
- Timeout per API contract.
- Intermediate status or need to continue the operation.

For I/O, success does not necessarily mean the whole request was processed. A read may return fewer bytes than requested; the caller must continue reading if the protocol requires full data.

### 9.1. Submit Errors and Completion Errors

Two error groups:

| Timing | Examples | How to Handle |
| --- | --- | --- |
| Submit/register | Invalid handle, insufficient resources, bad arguments | Handle immediately; no completion may arrive |
| Completion | Connection lost, device error, read/write failure | Look up operation state, release resources, decide retry/fail |

Never assume a submit returning "accepted" guarantees the operation will succeed.

### 9.2. Partial Completion

An operation may complete partially—for example, reading 512 bytes when the caller needed 2 KiB. Check actual byte counts, remaining state, and continuation rules. For writes, part of the data may have been sent before an error occurred; retrying the whole write without idempotency can duplicate data.

### 9.3. Error Propagation Across Asynchronous Chains

If operation A spawns B and B spawns C, C's error must propagate cleanly down the chain or be handled at an explicit boundary. If a callback swallows an error or a future is abandoned, the system can lose failure information.

Every chain should define:

- Which component owns the error.
- Which errors are retryable and max attempts.
- Whether timeouts/deadlines apply per operation or to the whole request.
- How cleanup runs when a step fails.
- How logging/tracing links back to the original operation.

## 10. Keeping Buffers and Data Alive Long Enough

A severe bug in asynchronous execution is freeing or reusing a buffer before the operation completes.

Example:

```text
function start_read():
    buffer = allocate_buffer()
    submit_async_read(handle, buffer)
    free(buffer)  // dangerous if I/O has not completed
```

The OS or device may still be writing into the buffer after the submit call returns. If the buffer was freed or reassigned to another operation, data can be corrupted or memory no longer belonging to the request overwritten.

Principles:

- The buffer must remain valid until completion or cancellation is confirmed per the API contract.
- Handles and operation contexts must not be closed/destroyed prematurely.
- Callbacks must not reference objects whose lifetimes have ended.
- If multiple operations share a buffer, manage ownership and synchronization.
- After completion, reuse a buffer only when no operation or consumer still holds it.

This is a **lifetime/ownership** problem, not merely a callback-delivery issue.

## 11. Cancellation and Completion Can Race

Requesting cancellation of an operation does not necessarily stop it immediately. While cancellation is being processed, the operation may complete normally.

Scenarios:

1. Cancel is accepted and completion reports cancelled.
2. Operation completes before cancel takes effect; a success completion still arrives.
3. Cancel request is rejected because the operation already finished or does not support cancellation.
4. Caller stops waiting while the background operation continues.

Therefore, **cancellation requested does not mean cancelled**. Only when the API confirms a terminal state can you decide to release buffers/handles according to the contract.

### 11.1. Avoiding Double Completion Handling

If both a cancellation handler and a completion handler can run, they must coordinate so only one path transitions the operation to a terminal state and performs cleanup.

Use a state machine with atomic transitions, a single owner, or a completion gate. Never let both the cancel path and the normal completion path release the same buffer, permit, or handle.

## 12. Timeout Differs from Cancellation

**Timeout** usually limits how long the caller waits for a result. **Cancellation** is a request to stop the background operation. The two can be related, but they are not synonymous.

Example:

- An HTTP request hits its deadline and returns a timeout to the client.
- A DNS lookup or network operation continues running if the API does not cancel it.
- Completion may arrive after the upstream request has already ended.

On timeout:

- Mark the business request as expired.
- Request cancellation of the operation if the API supports it and policy allows.
- Keep the operation context/buffer alive until certain no party uses it anymore.
- Ignore or record late completions by correlation ID.
- Do not send late results to the client if the request contract has already ended.

## 13. Backpressure: Do Not Register Unbounded Work

Asynchrony frees the caller from blocking, but that does not mean you can submit an unlimited number of operations.

If producers generate operations faster than completion rate:

- Pending operations grow continuously.
- Buffers and operation contexts consume large amounts of RAM.
- Completion queues can grow deep.
- Downstream becomes overloaded.
- Latency and timeouts cascade.

**Backpressure** regulates producers when downstream systems cannot keep up:

- Bound the number of pending operations.
- Use bounded queues.
- Pause acceptance or slow down submission rates.
- Return BUSY/overloaded or ask callers to retry later.
- Use semaphores to limit concurrency.
- Batch or coalesce operations where possible.
- Prioritize deadlines and discard expired work.

A semaphore limits operations holding a permit; a bounded queue limits waiting work. Both limits often need to work together.

## 14. Event Loop, Executor, and Completion Dispatch

Completions need a place to run handlers/continuations:

- **Event loop:** receives events and invokes handlers on a dispatch thread or group of threads.
- **Executor/worker pool:** queues callbacks or continuations for workers to execute.
- **Completion port/queue:** receives records from the OS, which workers then process.
- **Dedicated thread:** a thread dedicated to receiving completions and dispatching work.

### 14.1. Where Callbacks Run Matters

If callbacks run on an event loop thread:

- Avoid long CPU processing.
- Avoid calling blocking APIs.
- Offload heavy work to a worker pool when appropriate.
- Keep handlers short so the event loop keeps receiving other completions.

If callbacks run on a worker pool:

- Protect shared state.
- Concurrent callback execution can occur.
- Avoid exhausting all workers with callbacks blocking on one another.
- Enforce queue limits and backpressure.

Do not guess the callback thread from an API name. The runtime contract must state it explicitly, or supported behavior must be verified.

## 15. Registering Multiple Operations and Combining Results

A business request may need multiple independent operations—for instance, reading config, looking up a profile, and checking inventory. The program can submit multiple operations and continue once all finish or once a sufficient condition is met.

### 15.1. Waiting for All

An all-of model:

```text
f1 = submit(read_profile)
f2 = submit(check_inventory)
f3 = submit(load_policy)

when_all(f1, f2, f3).then(function(results):
    build_response(results)
)
```

Results are aggregated only when every operation completes per contract. If one operation fails, policy must decide whether to cancel the remaining operations or still wait for their results.

### 15.2. Waiting for the First Matching Operation

A race/any-of model can proceed when the first operation completes—for example, querying multiple replicas and using the first valid result.

However, the remaining operations may still be running. Cancellation must be requested, late completions ignored, and resources kept alive until each operation actually finishes.

### 15.3. Do Not Assume Completions Follow Submit Order

Each result must be matched by operation ID or stored slot. If results require business ordering, the application must sort them or track sequence numbers.

## 16. End-to-End Example: Customer Profile Loading Service

An API needs to return a profile containing account info, order history, and delivery status. The three data sources can be queried independently.

### 16.1. Submit

The API creates a correlation ID for the request, then registers three operations:

```text
profile_op = submit_async(load_profile, customer_id)
orders_op = submit_async(load_orders, customer_id)
delivery_op = submit_async(load_delivery_status, customer_id)
```

Each operation has its own operation ID while sharing the same correlation ID.

### 16.2. Receiving Completions

When an operation completes, the runtime dispatches the callback/future completion to an executor. The handler identifies the operation, checks for errors, and stores the result in the corresponding request context.

### 16.3. Aggregation

Once all three results arrive, the API validates them, builds the response, and completes the request. If one source fails, the API applies its policy: return an error, use fallback data, or return a partial response if allowed by contract.

### 16.4. Deadline and Late Completion

If the request exceeds its deadline before all three operations complete:

- The API marks the request expired.
- Requests cancellation of still-running operations if possible.
- Does not send a late response.
- Still keeps necessary contexts and buffers alive until all operations reach terminal states.
- Records late completions by correlation ID to observe long-held resources.

Diagram:

```mermaid
sequenceDiagram
    participant C as Client/API
    participant R as Runtime
    participant P as Profile service
    participant O as Order service
    participant D as Delivery service
    C->>R: Register 3 operations
    R->>P: Submit load profile
    R->>O: Submit load orders
    R->>D: Submit load delivery
    P-->>R: Completion profile
    O-->>R: Completion orders
    D-->>R: Completion delivery
    R->>R: Match by operation ID
    R-->>C: Return response when criteria met
```

## 17. Measurement and Diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Submit rate | Operations registered per second |
| Pending operation count | Operations submitted but not yet terminal |
| Completion rate | Operations completed per second |
| Submit-to-completion latency | Time from submit to completion |
| Queueing delay | Wait time before the operation actually runs |
| Completion dispatch delay | Time from completion recorded to handler execution |
| Completion status distribution | Share of success, error, partial, timeout, and cancelled |
| Cancellation success/late completion | Cancel outcomes and completions arriving after cancel request |
| Buffer/context bytes in flight | Memory held for unfinished operations |
| Completion queue depth | Number of completion records awaiting handling |
| Callback duration | Time handlers occupy executor/event loop |
| Orphan/duplicate completion | Unmatched completions or duplicate handling |

### 17.1. Symptoms and Likely Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Pending operations grow continuously | Submitting faster than completion or missing backpressure | Compare submit/completion rates, queue depth, and downstream latency |
| Completions arrive but handling is slow | Busy executor or long callback queue | Measure dispatch delay, worker utilization, and callback duration |
| Results matched to wrong request | Broken operation ID/correlation mapping or slot reuse | Check IDs, generations, and lifecycle |
| Buffer corrupted after I/O | Buffer freed/reused before completion | Check ownership and cleanup timing |
| Requests time out yet resources keep growing | Background operations not cancelled or late completions | Measure pending count after timeouts and cancellation results |
| Nested callbacks cause failures | Inline completion/reentrancy | Check callback dispatch contract and held locks |
| Submit error has no error handler | Confusing submit failure with completion error | Handle registration result immediately at caller |
| Operation handled twice | Both cancel path and completion path clean up | Use state transitions/gates for exactly-once terminal handling |
| Event loop responds slowly | Callbacks do heavy or blocking work | Measure handler duration and offload heavy work to executor |

### 17.2. Investigation Workflow

1. Log operation ID and correlation ID at submit time.
2. Record submit results separately from completion results.
3. Track timestamps for submit, execution start, completion, and handler dispatch.
4. Verify completions match the right operation, request, and generation.
5. Verify buffers/handles stay alive until terminal state.
6. Count pending operations, completion queue depth, and callback duration.
7. Inspect timeouts/cancellations and late completions.
8. Test under high load, out-of-order completions, submit failures, partial I/O, and shutdown.

## 18. Safe Design Principles

- **Separate submit from completion:** do not treat acceptance as completion.
- **Handle submit errors immediately:** do not wait for a callback if the API emits no completion for failed submits.
- **Correlate by identifier:** do not rely on completion order.
- **Preserve lifetimes:** buffers, handles, and contexts must live until the operation no longer uses them.
- **Handle terminal state exactly once:** success, failure, and cancellation must not duplicate cleanup.
- **Distinguish timeout from cancellation:** a caller timing out does not mean background work stopped.
- **Know where callbacks run:** avoid blocking event loops or exhausting worker pools.
- **Apply backpressure:** bound pending operations, queues, and in-flight buffers.
- **Track late completions:** do not send results to finished requests, yet still clean up properly.
- **Design shutdown:** stop new submits, process or cancel running operations, drain completions, and release resources.

## 19. Common Pitfalls

**"Successful submit means the work is done."** Incorrect. Submit usually only confirms the request was accepted.

**"Asynchronous always runs on another thread."** Incorrect. A single-threaded event loop can manage many async operations; callbacks can be dispatched on the same thread.

**"Completions arrive in submit order."** Incorrect. Operations finish based on their own timing and resource state; correlate using IDs.

**"Cancel returning means the operation stopped."** Not necessarily. Cancel may only be a request; the operation can complete while cancellation is underway.

**"If the caller times out, the buffer can be freed."** Incorrect if I/O or a device is still using the buffer. Wait for terminal status per contract.

**"Callbacks always run after submit returns."** Not every API guarantees this; inline completion can trigger reentrancy.

**"Futures make errors disappear automatically."** Incorrect. Errors must be observed or propagated; ignoring a future can leave errors unhandled.

**"You can submit endlessly because it doesn't block."** Incorrect. Pending operations and in-flight buffers still consume resources; backpressure is needed.

## 20. Self-Check

**Question 1.** Does successfully submitting an I/O operation prove the data has finished being read?

**Answer:** No. It usually only indicates the operation was accepted. The read outcome and actual byte count are only available when completion is received.

**Question 2.** Why are operation IDs needed when multiple operations are pending?

**Answer:** To match each completion with the right buffer, state, handler, and original request, especially when completions arrive out of submit order.

**Question 3.** Can a callback execute directly inside the submit call?

**Answer:** Depending on the API contract. If inline completion is possible, the caller must prepare state before submitting and avoid holding locks that cause reentrancy/deadlock.

**Question 4.** The caller times out while I/O is still running. Can the buffer be freed immediately?

**Answer:** No. The buffer must remain valid until the operation completes or cancellation is confirmed and no party is using it.

**Question 5.** How do a future and a completion queue differ?

**Answer:** A future is an object representing a future result; a completion queue is where completion records are received. A runtime may use a completion queue to complete a future.

**Question 6.** Why is backpressure needed even though async operations do not block the caller?

**Answer:** Pending operations, buffers, contexts, and queues still consume memory/resources. Submitting faster than completion can overload the system.

**Question 7.** An operation receives a cancel request, and then a success completion arrives later. What should the program do?

**Answer:** Follow the state machine and API contract: allow only one path to transition the operation to terminal and clean up; record the late completion and do not process the result as an active request if the request has already expired.

**Summary:** **Registration** creates a pending operation; **completion** reveals the actual outcome. Callbacks, futures/promises, events, and completion queues are ways to deliver results back to the program. Correlate completions by operation ID, separate submit errors from execution errors, keep buffers and contexts alive long enough, handle cancellation/timeout as distinct states, and enforce backpressure so pending operations do not grow without bound. These principles apply to runtimes of programs and software in general, independent of programming language.
