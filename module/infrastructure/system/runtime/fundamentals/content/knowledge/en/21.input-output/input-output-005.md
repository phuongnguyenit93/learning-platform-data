# Readiness Polling and Completion Events

## 1. Two Ways to Know an I/O Operation Can Proceed

Programs often need to wait on data from sockets, files, devices, or other I/O sources. Dedicating a separate thread to every wait causes thread counts to grow with connection counts and incurs stack, context-switching, and scheduling overhead. Modern systems typically use I/O multiplexing so a single coordination thread can monitor many pending operations.

There are two common ways to track I/O progress:

- **Readiness:** the system notifies the program that a handle can currently perform a read/write operation without blocking under present conditions. The program still invokes the I/O operation itself.
- **Completion:** the program submits an asynchronous I/O operation; once the operation yields a result, the system or runtime emits a completion event for the program to process.

Both approaches can coexist within one application, but they carry different semantics and responsibilities. Confusing readiness with completion can cause short reads, missed events, improper buffer lifetimes, or processing the same operation twice.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the mechanisms and services supporting the execution of **programs and software in general**, independent of any specific programming language. This lesson covers I/O readiness and completion at the OS, runtime, and application levels; specific APIs depend on the platform.

### Learning Objectives

After this lesson, learners can:

1. Distinguish active polling, event waiting, readiness, and completion.
2. Explain how a selector/poller reports that a handle is readable or writable.
3. Handle partial reads/writes, EOF, and transient errors in the readiness model.
4. Describe the lifecycle of an asynchronous I/O operation and completion event.
5. Distinguish reactor/readiness from proactor/completion.
6. Manage buffers, request identity, cancellation, and late completions.
7. Choose mechanisms based on I/O type, handle count, load, and latency requirements.

## 2. Polling, Event Waiting, and Event Notification

The word "polling" is sometimes applied to different behaviors. Separate two concepts:

- **Active polling:** the program repeatedly checks status in a tight loop without sleeping or waiting long.
- **Event polling/wait:** the program calls a system mechanism to wait for a set of events; the call can sleep until an event arrives or a timeout expires.

Example of active polling:

~~~text
while not dataIsReady():
    checkAgain()
~~~

This loop can consume CPU even when no data is available.

Example of event waiting:

~~~text
events = poller.wait(timeout)
process(events)
~~~

Here, the program delegates waiting to the poller. The poller can use OS facilities to monitor many handles and wake the program when events occur. An API with "poll" in its name is not necessarily active polling.

### 2.1. Why Use a Poller?

A poller or selector enables one thread to monitor many I/O sources instead of waiting on each sequentially. When one or more sources change state, the poller returns a list of events for the runtime to handle.

This is especially valuable for network servers handling many concurrent connections, monitoring tools, proxies, gateways, and programs controlling multiple devices.

### 2.2. The Poller Does Not Perform All Application Work

A poller typically supplies only event notices or I/O results per the platform contract. The application still must:

- Identify the corresponding handle and request.
- Invoke the next operation if using readiness.
- Process read/written bytes, EOF, and errors.
- Update state and manage buffers.
- Decide whether to re-register interest or close the handle.

## 3. Where Do Readiness and Completion Differ?

| Aspect | Readiness | Completion |
| --- | --- | --- |
| What the program registers | Interest in a handle's read/write state or events | A specific I/O operation along with its buffer/parameters |
| What the notification means | The operation can be attempted right now | The operation has produced a result per the API contract |
| Who performs the I/O operation? | The application/runtime after receiving readiness | The system or I/O subsystem executes the submitted operation |
| Data returned | Ready status; usually not the completed byte count of the intended operation | Status, byte count, or error of the submitted operation |
| Next step | Invoke non-blocking I/O and handle the actual outcome | Handle completion, update state, and submit the next operation if needed |
| Buffer lifetime | Buffer must stay valid while the application executes I/O | Buffer usually must stay valid from submission until completion or cancellation resolves |

### 3.1. Readiness Is a Signal to Attempt

Readiness is not a promise that all data has arrived or that an entire buffer will be written. It indicates that current conditions allow attempting an operation without blocking. Conditions can still change before the application invokes the operation.

### 3.2. Completion Is the Result of a Submitted Operation

Completion belongs to a specific I/O request. The result can report success, transferred byte count, EOF, cancellation, or an error. The application must correlate each completion to the exact operation and request.

### 3.3. Not All Platforms Provide Both Models for Every Handle Type

Sockets, regular files, devices, and shared memory may offer different I/O capabilities. A runtime might use readiness for sockets, a thread pool for certain blocking file operations, and a completion API for other I/O types. Verify actual platform capabilities instead of assuming one model works everywhere.

## 4. Readiness: Registering Interest in Handle State

In the readiness model, the application typically places handles into non-blocking mode and registers which event types to monitor:

- Readable: can attempt to read.
- Writable: can attempt to write.
- Error or hangup: an error condition or connection change needs handling.
- Some platforms also provide priority or custom events.

Pseudocode:

~~~text
setNonBlocking(socket)
poller.register(socket, READABLE)

while running:
    events = poller.wait(timeout)

    for event in events:
        if event.readable:
            handleReadable(event.handle)
~~~

### 4.1. Why Non-Blocking Mode Is Required

A readiness notification is an observation at a single instant. If the program uses blocking operations, state could change before the call runs; the call might block and stall the coordination thread.

With non-blocking I/O, the operation returns immediately: it may transfer partial data, report nothing currently available, or fail. The runtime can process the result and return to the poller without holding the thread in a long wait.

### 4.2. Readiness Is Not Limited to Reading and Writing

A poller can report connection closure, errors, readiness to accept new connections, or device events. Exact meanings depend on handle type and API. Never interpret every returned event as a successful read.

## 5. Reading Data: Partial Reads, Would-Block, and EOF

When a socket is reported readable, a single read may:

- Return fewer bytes than the buffer size.
- Return temporarily no data per non-blocking rules.
- Report EOF when the sender has closed the sending direction.
- Report a connection or system error.

Pseudocode:

~~~text
onReadable(socket):
    while true:
        result = tryReadNonBlocking(socket, buffer)

        if result.bytes > 0:
            appendToInputState(result.bytes)
            continue

        if result.wouldBlock:
            return

        if result.eof:
            closeOrFinishReadSide(socket)
            return

        if result.error:
            handleReadError(result.error)
            return
~~~

### 5.1. Partial Reads Are Normal

A single read need not fill the buffer. If the application protocol expects a fixed-length message, the runtime must buffer received bytes and continue reading until:

- Enough data arrives for a complete message.
- EOF occurs before enough data arrives.
- A timeout expires.
- The operation is cancelled.
- A fatal error occurs.

Never treat a read returning fewer bytes as an error when the API permits partial reads.

### 5.2. Would-Block Is Not a Fatal Error

With non-blocking I/O, an operation may report that it cannot progress further right now without waiting. This is normal. The application usually exits the read loop and waits for the poller's next readiness notification.

### 5.3. EOF Is Not the Same as Would-Block

Would-block means no more data can be read right now; the connection may still be open. EOF means the sender ended the data stream per the handle's semantics. With stream-oriented sockets, EOF on the read side does not necessarily mean the write side is closed.

### 5.4. How Long Should You Read?

With edge-triggered readiness, a common pattern is continuing non-blocking reads until receiving would-block, EOF, or an error. Stopping while data remains ready may prevent receiving another edge as expected.

With level-triggered readiness, the poller normally keeps reporting as long as the readable condition holds, though the application still must respect API contracts and avoid busy loops.

## 6. Writing Data: Partial Writes and Writable

A writable handle indicates you can attempt to write without blocking under current conditions. It does not guarantee the whole buffer will be written.

~~~text
onWritable(connection):
    while outputQueue.hasData():
        chunk = outputQueue.currentChunk()
        result = tryWriteNonBlocking(connection, chunk.remaining)

        if result.bytes > 0:
            chunk.advance(result.bytes)
            continue

        if result.wouldBlock:
            keepWriteInterest(connection)
            return

        if result.error:
            handleWriteError(result.error)
            return

    disableWriteInterest(connection)
~~~

### 6.1. Tracking Offsets

If only part of a buffer is written, the application must save the offset so the next attempt resumes from the unsent byte. Resending the whole buffer duplicates data on the receiving end.

### 6.2. Register Writable Only When Data Needs to Be Written

Many sockets remain writable most of the time. Keeping write interest registered when the output queue is empty can make the poller fire continuously, burning event-loop CPU without making progress.

A common strategy is enabling write interest only while outbound data is queued and disabling it once the queue drains.

### 6.3. Write Errors and Closed Connections

Writable does not guarantee the write will succeed. The peer may close the connection, resource limits may change, or an error may occur. Programs must inspect the write result instead of assuming success from readiness alone.

## 7. Level-Triggered and Edge-Triggered Readiness

Some pollers support two common notification styles:

- **Level-triggered:** the poller continues reporting while the readiness condition remains true.
- **Edge-triggered:** the poller reports when state transitions to ready per API rules; the application usually must drain current work before waiting for the next edge.

~~~text
Level-triggered:
Readable stays true
     |       |       |
     v       v       v
   Event   Event   Event

Edge-triggered:
Not ready -> Ready
                |
                v
              Event
~~~

### 7.1. Level-Triggered

The advantage is simpler usage: if the application has not processed all data yet, the condition stays true and the poller can notify again. The drawback is that an unhandled handle can reappear repeatedly, increasing event volume.

### 7.2. Edge-Triggered

Edge-triggered mode can reduce duplicate notifications and suits systems tracking many handles. However, the application must follow the rule of reading/writing until no further progress is possible or until a designed budget limit. Leaving data behind without a self-rescheduling mechanism can cause the program to wait forever with no new edge firing.

### 7.3. Long Work and Processing Budgets

Inside an event loop, draining a handle until would-block can take too long if data streams in continuously. A runtime may enforce a byte or time budget to preserve fairness. When capping work before draining completely, save state and explicitly reschedule continuation; never rely on waiting for another edge if the API does not guarantee one will fire.

### 7.4. One-Shot and Rearm

Some APIs support one-shot notifications: after an event is delivered, registration is disabled until the application re-registers. This prevents multiple workers from handling the same handle concurrently and gives the runtime control over reactivation timing.

Rearming too early can cause overlapping execution; rearming too late can reduce throughput. Follow the poller's rules and define clearly whether the worker or event loop owns the handle.

## 8. Completion: Submitting Operations and Receiving Results

In the completion model, a program does not merely register interest in handle state. It submits a specific I/O operation—such as reading N bytes into a buffer or writing a data region—and receives the result when the operation finishes.

~~~text
operation = {
    kind: READ,
    handle: socket,
    buffer: receiveBuffer,
    requestId: requestId
}

submitAsync(operation)

while running:
    completions = completionQueue.wait(timeout)
    for completion in completions:
        handleCompletion(completion)
~~~

### 8.1. What Does a Completion Event Contain?

Depending on the API, a completion may carry:

- Operation identifier or context key.
- Associated handle or request.
- Number of bytes read/written.
- Status or error code.
- Buffer or data region info.
- Timestamps or diagnostic metadata.

Never assume all APIs use the same event layout. Applications must map each completion back to the exact operation submitted.

### 8.2. An Operation Can Complete Partially

Completion does not necessarily mean the entire application message is done. It usually reports the outcome of one submitted I/O operation. If that operation transferred only part of the data, the application may need to submit another operation with updated offset and remaining buffer.

### 8.3. Both Success and Failure Are Outcomes to Handle

A completion can report success, EOF, cancellation, or an error. An operation that completes with an error is still a completion event that must be processed to release state and decide the next action.

### 8.4. Do Not Wait for Completion by Polling Readiness

In the completion model, the operation has already been submitted and the system will post its result per contract. Wait on the completion queue or corresponding notification mechanism. Polling handle readiness does not substitute for consuming the completion of a submitted operation.

## 9. Reactor and Proactor

Two architectural patterns are often used to describe readiness and completion:

- **Reactor:** waits for readiness events and invokes handlers so the application executes non-blocking I/O.
- **Proactor:** submits asynchronous operations; when an operation completes, the system invokes a handler or delivers a completion event to the runtime.

~~~text
REACTOR / READINESS
Application registers READ
        |
        v
Poller reports READABLE
        |
        v
Application calls read()
        |
        v
Process actual bytes

PROACTOR / COMPLETION
Application submits READ operation
        |
        v
System executes I/O
        |
        v
Completion event + result
        |
        v
Application processes result
~~~

### 9.1. Not Every Runtime Is Pure Reactor or Pure Proactor

An application might use readiness for sockets, completion for another I/O type, and a thread pool for blocking APIs. A runtime can hide these differences behind a unified asynchronous interface.

### 9.2. Worker-Emulated Completion

If the operating system lacks a suitable completion API for an operation type, the runtime can dispatch blocking operations onto a thread pool. Once a worker finishes, the runtime emits an internal completion. To the application, it looks like completion, though underneath a worker executed synchronously on a separate thread.

This matters when analyzing limits: worker counts, queues, and pool wait times can become bottlenecks.

## 10. Lifecycle of a Completion I/O Operation

A completion operation typically passes through these states:

~~~text
CREATED
   |
   v
SUBMITTED
   |
   +------> COMPLETED
   |
   +------> FAILED
   |
   +------> CANCELLATION_REQUESTED
                    |
                    v
             COMPLETED_OR_CANCELLED
~~~

This is a conceptual diagram; exact states depend on the API.

### 10.1. Buffers Must Remain Valid

When submitting an async read/write, the system may continue accessing the buffer after `submit` returns. Thus, the buffer must remain alive, unmoved, and unused for other purposes until the API confirms the operation is no longer using it.

### 10.2. Request Context Must Remain Valid

State linking the operation to a request must also live long enough. Use a heap/managed operation object, token, or unique ID. Never pass a pointer to a temporary stack variable for an async operation to use after the enclosing function returns.

### 10.3. Each Completion Must Match the Right Operation

Multiple operations on the same handle can complete in a different order than submission, unless the API or application protocol specifies otherwise. Completions must carry an operation ID or context to identify which operation produced the result.

### 10.4. Do Not Assume the Completion Queue Preserves Business Order

Completion reflects operation progress, not automatic application-level message or request ordering. If ordering is required, the application must track sequence numbers or allow only one relevant operation in flight at a time.

## 11. Cancellation and Late Completions

Cancelling an asynchronous operation is usually a request sent to the system, not proof that the operation stopped immediately.

Possible outcomes:

- The operation completed before the cancellation request was processed.
- Cancellation succeeded and completion reports cancelled status.
- Cancellation is unsupported or no longer effective.
- A successful completion was already sitting in the queue before the application processed cancellation.
- A completion arrives after the application-level request already timed out.

### 11.1. Cancellation and Completion Can Race

Applications should model request state so only one terminal outcome is accepted:

~~~text
PENDING -> COMPLETED
PENDING -> CANCELLED
PENDING -> TIMED_OUT
PENDING -> FAILED
~~~

Once a terminal state has been accepted, later events must be handled as late results, duplicates, or cleanup info. Never deliver a final result twice.

### 11.2. Do Not Free Buffers Immediately After Requesting Cancellation

A cancellation request might still be pending. Buffers and operation contexts may only be freed once the API contract confirms the system is no longer accessing them, typically via completion or an equivalent termination signal.

### 11.3. Generation Tokens Against Stale Completions

If request slots or handles are reused, an old completion can arrive late and point to a slot now belonging to a new request. Attaching a generation number to the operation context allows the event loop to verify the completion belongs to the active session.

## 12. Multiple Concurrent Operations on the Same Handle

A connection can have reads and writes pending simultaneously. Some APIs allow multiple operations of the same kind; others require limiting outstanding operations or following specific rules.

Questions to answer:

- Can multiple reads be submitted concurrently?
- Do writes preserve submission order?
- Which buffer belongs to which operation?
- When closing a handle, what status do pending operations receive?
- Can individual operations be cancelled or only the entire handle?
- Which loop receives the completion dispatch?

### 12.1. Byte Order vs. Operation Order

With stream protocols, byte order on the connection matters. Even if a runtime processes multiple internal requests concurrently, it needs a strategy to assemble and emit bytes in protocol order. Never infer sent byte order solely from callback completion order.

### 12.2. Avoid Multiple Readers Racing on the Same Data Stream

If multiple read operations run concurrently on the same socket, incoming bytes can split across reads in ways incompatible with the application parser. Many designs assign a single reader to own the inbound stream and dispatch parsed messages as separate tasks.

## 13. Differences Among Sockets, Files, and Devices

Not all I/O types share the same readiness or completion capabilities.

| I/O Source | Key Characteristics |
| --- | --- |
| **Network socket** | Usually supports readiness multiplexing; reads/writes can be partial; connection can close or error between readiness checks |
| **Regular file** | May not provide useful socket-like readiness; async file operations depend on OS and runtime |
| **Device** | Events may arrive via interrupts, event queues, or drivers; access rules depend on the device |
| **Pipe or channel** | May support readiness; must handle EOF, writer closure, and buffer limits |
| **Timer** | Carries no I/O payload; generates events when due, though callbacks may run late |

### 13.1. Readiness of Regular Files

A file already in system cache can be read immediately, yet that does not guarantee all file operations won't block. Some pollers do not provide meaningful readiness for regular files or handle them differently from sockets.

To avoid blocking an event loop on file reads, a runtime may use true asynchronous file APIs or offload operations to a thread pool.

### 13.2. Device I/O and Memory-Mapped I/O

Devices may require strict access ordering, alignment, cache policies, and memory barriers. Never treat reads/writes on memory-mapped device regions like socket readiness events. Follow driver and platform API documentation.

## 14. Registration, Unregistration, and Handle Lifecycles

Pollers maintain an association between handles and monitored event types. When a handle closes or is reused, the runtime must update registrations so stale events are not misapplied.

### 14.1. Stale Events

An event may be returned by the poller and sit unprocessed while the handle gets closed. If the system reuses the ID or descriptor for a new handle, the old event can be mistaken for the new handle.

Mitigations include:

- Tokens or generation numbers tied to each registration.
- Checking closed state before handling.
- Ownership rules ensuring only one component closes the handle.
- Unregistering and draining events per the poller's contract.

### 14.2. Unregistering Does Not Necessarily Remove Already-Returned Events

If a poller already produced an event batch, unregistering might not remove an event already present in that batch. Handlers must verify state and tokens before accessing resources.

### 14.3. Closing a Handle While I/O Is Pending

When closing a socket or file, pending operations may fail, cancel, or complete depending on the API. Handle final outcomes properly and ensure buffers are not released too early.

## 15. Backpressure and Bounding Pending Operations

A program can receive I/O faster than it can process it. If every readiness event spawns more tasks or every request submits more operations without bounds, queues and buffers can grow uncontrollably.

Limit:

- Active connection counts.
- Outstanding operations per handle and process-wide.
- Total buffer bytes held.
- Unprocessed completions.
- Work items enqueued to thread pools.
- Pending requests to downstream dependencies.

### 15.1. Pausing Reads When Overloaded

For stream sockets, an application can temporarily stop registering read interest or pause reading when processing queues fill up. This pushes pressure back toward the sender via protocol flow control.

When capacity returns, the application re-registers read interest per poller rules.

### 15.2. Byte-Based Limits

Counting operations alone is insufficient if buffers vary widely in size. Track total buffer, payload, and pending data bytes. Byte limits control memory usage more accurately.

### 15.3. Completion Queues Must Also Be Drained

If workers or the system produce completions faster than the event loop processes them, queues grow. Monitor queue depth, set per-iteration processing budgets, and throttle submission rates.

## 16. Fairness Across Multiple Event Sources

An event loop may handle readiness events, completions, timers, and internal callbacks. Processing one source indefinitely before moving to others can starve timers or other I/O.

A policy can cap events handled per loop tick:

~~~text
while running:
    process up to N completions
    process due timers
    process up to M readiness events
    run up to K internal callbacks
    wait for more events
~~~

Exact ordering and budgets depend on runtime goals. What matters is preventing one busy source from starving other sources.

### 16.1. Repeated Events and Busy Loops

If an application forgets to clear write interest when outbound data is gone, or mishandles edge-triggered events, the poller can fire continuously. The event loop stays busy without doing useful work.

### 16.2. High-Priority Events

Timeouts, cancellations, or connection errors may need prompt handling. However, strict priority for one event class can cause starvation. Use budgets, aging, or separate queues to balance responsiveness.

## 17. Readiness Example: A Socket Server

Suppose a server handles many TCP connections. Each connection maintains an input buffer, parser, output queue, and closing state.

~~~text
onReadable(connection):
    while true:
        result = nonBlockingRead(connection, inputBuffer)

        if result.bytes > 0:
            parser.append(inputBuffer, result.bytes)
            dispatchCompleteMessages(parser)
            continue

        if result.wouldBlock:
            return

        if result.eof:
            markPeerWriteClosed(connection)
            finishOrCloseWhenOutputDrained(connection)
            return

        handleConnectionError(connection, result.error)
        return

onWritable(connection):
    while outputQueue.hasData():
        result = nonBlockingWrite(connection, outputQueue.remaining)

        if result.bytes > 0:
            outputQueue.advance(result.bytes)
            continue

        if result.wouldBlock:
            keepWriteInterest(connection)
            return

        handleConnectionError(connection, result.error)
        return

    disableWriteInterest(connection)
~~~

### 17.1. Key Guarantees to Maintain

- Sockets are in non-blocking mode.
- The parser retains incomplete message fragments.
- Read loops stop cleanly on would-block or designed budgets.
- Output queues track offsets to avoid resending bytes.
- Write interest is enabled only when outbound data exists.
- EOF on the read side does not automatically discard queued outbound data.
- Closing connections disables or guards against stale events.

## 18. Completion Example: Reading a File Asynchronously

Suppose a program reads a file region without blocking the coordination thread. The runtime creates an operation context and submits a read request:

~~~text
operation = createReadOperation(
    fileHandle,
    offset,
    buffer,
    requestedLength
)

if not submitAsync(operation):
    handleSubmissionFailure(operation)
    releaseOperationWhenSafe(operation)

onCompletion(completion):
    operation = lookupOperation(completion.operationId)

    if operation is missing:
        handleStaleCompletion(completion)
        return

    if completion.error:
        handleReadFailure(operation, completion.error)
    else if completion.eof:
        finishRead(operation)
    else:
        consumeBytes(operation.buffer, completion.bytes)
        continueIfMoreDataNeeded(operation)

    releaseOperationAfterCompletion(operation)
~~~

This is pseudocode. API contracts vary in how they represent EOF, errors, cancellation, and when buffers may be reused. If submission fails immediately, handle it according to whether the system accepted the operation.

### 18.1. Successful Submit Does Not Mean I/O Is Done

Successful submission usually means only that the system accepted the request. Buffers and operation contexts must stay alive until a terminal status arrives per contract.

### 18.2. Completed Bytes May Be Less Than Requested

To read a full region, submit a follow-up operation advancing the offset by the bytes received. Enforce stopping rules for EOF, errors, cancellation, or completion.

## 19. Observability and Diagnostics

To analyze I/O performance, measure durations and counts at each stage.

| Metric | Question to Answer |
| --- | --- |
| **Registered handles** | How many handles are currently monitored? |
| **Readiness events** | How many readable/writable/error events are returned? |
| **Completion count** | How many operations complete in a given interval? |
| **Outstanding operations** | How many operations have been submitted without a final result yet? |
| **Partial I/O rate** | What fraction of reads/writes transfer only part of the request? |
| **Would-block rate** | How many I/O attempts stop and wait again? |
| **Completion latency** | How long from submit to completion? |
| **Dispatch delay** | Once available, how long until the event loop processes the completion? |
| **Queue depth** | How deep are the I/O, completion, and worker queues? |
| **Buffer bytes in flight** | How many bytes are tied up by pending operations? |
| **Timeout/cancellation count** | How many operations expire or get cancelled? |
| **Event loop lag** | How late does the loop process events compared to schedule? |

### 19.1. Distinguishing Slow I/O from Slow Dispatch

If submit-to-completion takes a long time, the bottleneck is likely the device, network, system queues, or I/O load. If completions arrive promptly yet the event loop handles them late, look at long callbacks, busy loops, or growing completion queues.

### 19.2. Attaching Identifiers to Operations

Logging operation ID, request ID, handle generation, submit timestamp, completion status, byte count, and cancellation state helps correlate events. Never log a bare "read completed" line without knowing which operation it belongs to.

### 19.3. Logging Does Not Replace State Management

Logs aid investigation but do not make operations safe. Every completion must still pass state, token, and ownership checks before touching buffers or updating requests.

## 20. Common Bugs

| Bug | Consequence | Prevention |
| --- | --- | --- |
| Treating readiness as completion | Assuming data is ready without reading | Perform non-blocking I/O and check byte counts |
| Using blocking I/O after readiness | Event loop can stall | Use non-blocking operations |
| Ignoring partial reads/writes | Data loss or duplicate sends | Track offsets and parser state |
| Treating would-block as a connection error | Unnecessarily closing connections | Wait for the next readiness event |
| Treating EOF as would-block | Waiting forever on a read-closed connection | Handle EOF per handle semantics |
| Keeping write interest when idle | Event loop busy-loops | Disable write interest when output queue is empty |
| Failing to drain edge-triggered events | Missing ready data | Drain until would-block or self-schedule continuation |
| Freeing buffers before completion | System reads/writes invalid memory | Retain buffers until operation finishes per contract |
| Applying stale completion to new request | State corruption after slot/handle reuse | Use operation IDs and generation tokens |
| Assuming completions arrive in submit order | Mismatched results or wrong business order | Identify each operation and manage ordering explicitly |
| Freeing immediately after cancel | Use-after-free while I/O still touches buffer | Wait for terminal cancel/completion status |
| Unbounded queues | Memory growth and rising latency | Apply backpressure and item/byte bounds |
| Ignoring stale events after unregister | Accessing closed handles | Check generation and state before processing |

## 21. Common Misconceptions

**Misconception 1 — "Polling is always a busy loop."**  
Pollers can wait for events and sleep until notified; active polling is what continuously checks status.

**Misconception 2 — "Readable means reading is finished."**  
Readable only indicates you can try reading. The call can still return partial data, would-block, EOF, or an error.

**Misconception 3 — "Writable means the entire buffer can be written."**  
A single write may transfer only a fraction of the bytes.

**Misconception 4 — "Completion is just another readiness event."**  
Readiness reports handle state; completion reports the outcome of a submitted operation.

**Misconception 5 — "Successful submit means the operation is complete."**  
Submit usually confirms only that the system accepted the request; wait for completion.

**Misconception 6 — "Cancelling an operation frees the buffer immediately."**  
The buffer may still be in use by the system until a terminal state is confirmed.

**Misconception 7 — "Completions always arrive in submission order."**  
Multiple operations can finish out of order; identify operations and manage ordering at the application layer.

**Misconception 8 — "All file types have socket-like readiness."**  
Polling and async I/O capabilities differ across sockets, regular files, and devices.

**Misconception 9 — "Unregistering deletes all old events."**  
Events already returned or in the current batch may still arrive and must be filtered as stale events.

**Misconception 10 — "Adding a huge queue solves high load."**  
Large queues often just hold more buffers and inflate latency; enforce bounds and backpressure.

## 22. Self-Check Scenarios

### Scenario A: Readiness Without Enough Data

The poller signals a socket is readable, but the read returns 20 bytes while the parser needs 100 bytes. What should the program do?

**Hint:** Save the 20 bytes, keep waiting, and read the rest on future readiness events; do not treat one read as a complete message.

### Scenario B: Would-Block

A socket reported readable, yet the non-blocking read returns would-block. Is this necessarily a fatal error?

**Hint:** No. Readiness is an instantaneous signal; state can change. Exit the read loop and wait for the next event.

### Scenario C: Edge-Triggered

An application receives a readable edge, reads only part of the data, and goes back to wait. Why might it hang?

**Hint:** Because data remains ready, state does not undergo a new transition edge. Drain to would-block or explicitly reschedule continuation per protocol.

### Scenario D: Completion and Buffers

An async read is submitted. Submit returns, and the application wants to reuse the buffer for another request. Is that safe?

**Hint:** Not yet. The buffer must stay valid until the system confirms the operation is no longer accessing it.

### Scenario E: Timeout and Completion

A request timed out at the application layer, yet a successful completion arrives later. What should you do?

**Hint:** Check state and operation token; do not deliver the result twice. Handle or free the late data according to ownership.

### Scenario F: Out-of-Order Completions

Two read/write operations were submitted as A then B, but completion B arrives before A. Can results be matched by arrival order?

**Hint:** No, if exact operation matching or business ordering is needed. Use operation IDs and sequence numbers to correlate results.

### Scenario G: Busy Event Loop

The completion queue constantly gets new events and the loop drains until empty, delaying timers. How can this be improved?

**Hint:** Enforce a per-iteration completion count or time budget, then yield to process timers and readiness.

## 23. Core Takeaways

**Readiness indicates an I/O operation can be attempted; completion indicates a submitted operation has produced a result.** These are distinct contracts that determine how the runtime manages progress, buffers, and state.

- Active polling checks continuously; event polling sleeps until the poller wakes it.
- Readiness typically pairs with non-blocking I/O; applications must handle partial reads/writes, would-block, EOF, and errors.
- Level-triggered mode keeps firing while conditions hold; edge-triggered mode requires draining or self-scheduling remaining work.
- Completion ties to a submitted operation and carries byte counts, status, or errors.
- Buffers and operation contexts must live long enough; cancellation does not mean the system stopped accessing them.
- Operation IDs, generation tokens, and state machines protect against late completions, stale events, and handle reuse.
- Backpressure, caps on outstanding operations, and per-iteration budgets protect memory, fairness, and latency.
- Sockets, regular files, and devices differ in readiness/completion support; follow actual API contracts.

Understanding readiness and completion helps programs perform I/O efficiently without blocking coordination threads and safely manage pending operations. This is foundational knowledge for the **runtime of programs and software in general**, independent of programming language.
