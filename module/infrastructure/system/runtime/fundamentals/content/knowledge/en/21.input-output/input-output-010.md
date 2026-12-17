# Wait Latency, Device Errors, and I/O Resource Limits

## 1. Why Is I/O Often the Bottleneck?

A program can compute rapidly yet still respond slowly because it must wait on data from files, disks, networks, databases, or peripherals. While the CPU may be ready to run other work, the current request cannot advance until I/O data or resources become available.

I/O also consumes finite resources: file descriptors, sockets, connections, buffers, queues, devices, and processing slots. If a program opens too many resources, submits requests faster than devices can handle them, or fails to release handles properly, the system can slow down, time out, or reject new work.

This lesson belongs to the **Input/Output** chapter of **RUNTIME_FUNDAMENTALS** — understanding runtime independent of programming language. Runtime here refers to the runtime of **programs and software in general**, not tied to any single programming language. The principles apply to files, networks, databases, devices, native runtimes, virtual machines, servers, and desktop applications.

**Main takeaway:** I/O carries costs for waiting, data transfer, context switching, buffer management, and device coordination. I/O errors must be classified and handled according to operation semantics; I/O resources must be bounded, monitored, and released per their lifecycle.

## 2. What Is I/O in a Runtime?

**Input/output (I/O)** is the exchange of data between a program and a source/destination outside internal computation. Sources/destinations can be:

- Files on a filesystem or storage device.
- Network sockets, remote services, or databases.
- Keyboards, displays, printers, cameras, microphones.
- USB devices, industrial equipment, or specialized hardware.
- Pipes, terminals, shared device interfaces, or another process.

From a runtime perspective, I/O typically goes through an API, operating system, or driver. The program requests reads/writes, the runtime/OS coordinates with the device, and then returns data, completion status, or errors.

### General Path of an I/O Request

```text
Application / Runtime
        |
        v
I/O API or system call
        |
        v
Operating system / I/O subsystem
        |
        v
Driver / controller / network stack
        |
        v
Device or remote endpoint
        |
        v
Completion, data, status or error
```

This is a general model. Some I/O paths use memory mapping, direct I/O, DMA, kernel-bypass, or specialized libraries; not every operation traverses the same sequence of calls.

## 3. Costs of an I/O Operation

I/O duration is not merely the time a device spends reading or writing bytes. A request can incur multiple components:

| Component | Description |
| --- | --- |
| **Queueing delay** | Wait time before the device, driver, server, or worker begins processing |
| **Submission overhead** | Cost of preparing buffers, metadata, system calls, or dispatching the request |
| **Device/service time** | Time taken by the device or service to perform the work |
| **Transfer time** | Time spent moving data across a bus, network, or memory |
| **Completion overhead** | Cost of receiving completion, waking threads, or invoking callbacks |
| **Application processing** | Time the program spends processing received data |

Total observed latency can include many of these pieces. For remote I/O, there is also network latency, server-side processing time, server-side queueing, and response transmission time.

### Latency vs. Throughput

- **Latency:** time from when a single request starts until it yields a result.
- **Throughput:** number of requests or volume of data completed per unit of time.

A device can achieve high throughput by processing many requests concurrently while per-request latency stays high due to long queues. Conversely, one small request can enjoy low latency while aggregate throughput stays low if handled strictly sequentially.

## 4. Why Can Slow I/O Leave the CPU Idle?

With blocking I/O, the calling thread can be placed in a waiting state until data or completion is ready. The CPU does not need to spin on that thread, yet the thread still holds its stack, state, context, and potentially other resources.

Example:

    data = read_from_network_blocking(socket)
    process(data)

If the network has no data yet, the thread pauses at `read`. The CPU can run another thread. If a server has too many threads simultaneously waiting on I/O, thread management and memory costs climb; worker pools can exhaust slots despite low CPU utilization.

### Waiting for I/O Is Not Computation

A CPU-bound thread is normally runnable/running and needs CPU cores. An I/O-waiting thread may be blocked/waiting. Optimizations differ:

- CPU-bound: optimize algorithms, split work, use appropriate workers or parallelism.
- I/O-bound: reduce wait times, increase overlap, use async I/O, or bound concurrency to device capacity.

## 5. Blocking, Non-Blocking, and Asynchronous I/O

These terms describe distinct aspects:

| Term | Behavior |
| --- | --- |
| **Blocking I/O** | Call waits in place until a result or return condition arrives |
| **Non-blocking I/O** | Call returns immediately if unable to proceed now; can return not-ready status or partial data |
| **Asynchronous I/O** | Registers a request and receives completion/result later via callback, event, future, or completion queue |
| **Synchronous I/O** | Caller receives result along the direct call flow; may be blocking or non-blocking depending on API |

Non-blocking does not mean the operation completed. Asynchronous also does not necessarily mean hardware performs I/O directly on a separate thread; the runtime may use a worker pool running blocking calls and emitting completions.

## 6. Readiness and Completion

Two common asynchronous models:

- **Readiness-based I/O:** the system notifies that a resource is likely ready for reading/writing. The application invokes non-blocking operations and may have to handle partial data or retries.
- **Completion-based I/O:** the application registers a request; the system notifies when that specific request succeeded or failed.

| Model | What Does Notification Mean? | How Does the Caller Proceed? |
| --- | --- | --- |
| Readiness | Operation can be attempted without blocking | Call non-blocking read/write; handle partial results or not-ready states |
| Completion | Request succeeded or failed | Read result, byte count, status, and error from completion |

Readiness does not guarantee full data is ready. Completion typically ties to a specific request, yet actual byte counts and statuses still must be checked.

## 7. Buffering and Copy Overhead

I/O frequently uses buffers to stage outbound data or hold incoming data. Buffers can reside in:

- Application memory.
- Runtime- or library-managed buffers.
- Kernel buffers.
- Driver or device buffers.
- DMA memory or specialized regions.

An I/O path may copy data across multiple buffers. Each copy consumes CPU cycles and memory bandwidth; oversized buffers raise memory footprint, while undersized buffers increase system calls or request counts.

### What Does Buffering Help With?

- Batching many small writes into larger chunks.
- Reducing calls to the operating system or device.
- Decoupling producer and consumer speeds within buffer limits.
- Enabling runtimes to prefetch or defer writes for higher throughput.

### What Does Buffering Trade Off?

- Data may not be sent/written immediately when the application calls write.
- Buffers consume memory and require clear lifecycles.
- On failure, you must determine how much data was consumed or committed.
- Unflushed data can be lost if the process or machine stops abruptly.

## 8. Flush, Close, and Durability

A write call returning success does not necessarily mean data is durable on the storage device.

With buffered file I/O:

1. The application writes data into a buffer.
2. The runtime or kernel may retain data in caches.
3. Data is flushed down to the next layer.
4. The device may write into an internal cache.
5. Data reaches durability only per the semantics and synchronization mechanisms provided by the platform.

Operations usually carry different meanings:

- **Flush buffer:** push data from application/runtime buffers to the next layer; does not prove physical persistence.
- **Close handle:** end handle usage and potentially trigger a flush per API; never assume close guarantees durability.
- **Sync-to-storage operation:** request the system to synchronize data/metadata per API and device semantics.

If an application needs critical data to survive crashes/power loss, understand the filesystem, sync API, device, and write-ordering contracts. Durability is typically a stricter guarantee than write returning success.

## 9. I/O Can Complete Partially

A read/write operation may process fewer bytes than requested:

- Read returns available bytes without necessarily filling the buffer.
- Write can transfer partially due to buffers, sockets, signals, or device conditions.
- Non-blocking operations may process only ready data.
- APIs may return continuation statuses rather than failing outright.

Example:

    total_written = 0
    while total_written < buffer.length:
        n = write_nonblocking(handle, buffer[total_written:])
        if n > 0:
            total_written += n
        else if n == WOULD_BLOCK:
            wait_until_writable(handle)
        else:
            handle_error()

This is illustrative pseudocode. Real APIs use return codes, exceptions, completion events, or distinct statuses.

**Never assume a single write transfers the entire buffer.** Check processed byte counts and continue per API semantics.

## 10. EOF, Zero Bytes, and Data Not Ready

A read yielding no data can mean several things:

- **EOF (end of file/stream):** source ended normally per API semantics.
- **Would block / not ready:** no data right now; wait for readiness or retry later.
- **Zero-length request:** caller requested reading 0 bytes; meaning depends on API.
- **Connection closed:** peer closed or ended the stream.
- **Device-specific status:** device may report custom statuses.

Never lump every 0-byte result into one category. Consult API docs, socket/file state, and accompanying error codes.

## 11. Classifying I/O Errors

Classifying errors guides whether to retry, stop, alert users, or release resources.

| Error Category | Examples | Handling |
| --- | --- | --- |
| **Transient** | Temporary overload, interrupted operation, recoverable network reset | Bounded retry with backoff if operation is safe |
| **Permanent** | Bad path, permission denied, unsupported format | Report error and require config/input fix |
| **Resource exhaustion** | Out of file descriptors, buffers, connections, or queue capacity | Release resources, reduce concurrency, or scale capacity carefully |
| **Timeout** | Failed to finish within deadline | Cancel/stop waiting per contract, handle ambiguous outcome |
| **Partial completion** | Read/wrote only part of data | Resume remainder or handle partial state |
| **Device failure** | Device disconnected, hardware fault, media error | Check device, failover, or report error |
| **Protocol/application error** | Peer sent malformed data, error status code, invalid schema | Handle per protocol; do not retry blindly |
| **Cancellation** | Request or task cancelled | Stop if possible, clean up, do not publish incomplete results |

The same error can manifest differently across OSes and devices. Preserve original context for diagnostics instead of collapsing everything into "I/O failed."

## 12. Transient Errors and Retries

Transient errors may resolve when retried after a delay—such as momentary service overload or brief network blips. Yet retries are not always safe.

### Exponential Backoff

A common policy increases wait delay after each retry:

[
t_n = \min(t_{\max}, t_0 \times 2^n)
]

In practice, **jitter** (randomness) is added so multiple clients do not retry in lockstep:

[
t_n' = \operatorname{random}(0, t_n)
]

These formulas are illustrative; systems may use full jitter, equal jitter, or other policies.

### Retry Limits

- Cap maximum retry attempts or total deadline.
- Do not retry permanent errors like permission denied or invalid path.
- Respect `Retry-After` or server overload signals if provided.
- Avoid concurrent retries at multiple layers multiplying total attempts.
- Emit metrics for retry counts and reasons.

## 13. Idempotency and Side Effects During Retries

An **idempotent** operation can be repeated while leaving the final business state equivalent to executing once, per the operation's contract.

For instance, reading a file at a fixed offset can usually be retried safely if source state is unchanged. Sending "create order" or "deduct balance," however, can apply the side effect a second time if the first attempt succeeded on the server while the response was lost.

On timeout, the client may not know whether the operation ran. Therefore:

- Use idempotency keys or transaction IDs when supported by the API.
- Query status before retrying side effects.
- Distinguish "no response received" from "server did not execute."
- Enforce server-side deduplication or transaction semantics.

**A timeout does not prove the operation failed.** It only indicates the waiter received no result within the deadline.

## 14. Timeouts, Deadlines, and Cancellation

- **Timeout:** wait time limit for a single operation or step.
- **Deadline:** absolute final time by which the entire work item must finish.
- **Cancellation:** request to stop work that is no longer needed.

If a request spans multiple services, long per-step timeouts can push total duration past targets. Propagating deadlines end-to-end lets downstream steps know how much time remains.

### Cancellation Does Not Always Halt Devices Immediately

An I/O request may already have been sent to a device or remote service. Cancelling a runtime task may merely stop waiting or discard the completion; it does not automatically undo already-executed side effects.

On cancellation:

- Verify whether the API supports true I/O cancellation.
- Ensure late callbacks/completions do not overwrite cancelled state.
- Free buffers/handles only at safe milestones.
- Record uncertain state if remote side effects may have occurred.

## 15. File Descriptors, Handles, and Open Resource Limits

Operating systems usually represent files, sockets, pipes, or I/O resources via **descriptors/handles**—identifiers processes use to reference open resources.

Handle counts are bounded:

- Per-process limits.
- System-wide limits.
- Runtime or library limits.
- Device/service-specific limits.

If a program opens files/sockets without closing them promptly, active handle counts climb. Once limits are hit, new open calls fail even while heap memory remains plentiful.

### Common Causes

- Forgetting to close on error or exception branches.
- Connection pools failing to return connections.
- Opening a file/socket per request without cleanup.
- Retries allocating new handles while old ones stay open.
- Timers/callbacks retaining resources beyond business lifetimes.

### Management Principles

- Open resources within clear scopes.
- Close along every success, error, timeout, and cancellation path.
- Use scope guards/context managers or equivalent cleanup constructs.
- Track open handles, idle/in-use connections, and resource age.
- Do not hold handles longer than needed solely for convenience if pools are unbounded.

## 16. Connection Pools and Connection Limits

Connection pools keep pre-established connections for reuse, avoiding repeated handshake or setup costs. Pools are bounded because each connection consumes sockets, memory, server state, and sometimes transaction context.

A pool must manage:

- **Maximum size:** upper cap on connections.
- **Minimum/idle size:** baseline connections kept warm.
- **Acquire timeout:** how long callers wait for a connection.
- **Idle timeout/lifetime:** max idle duration or total connection age.
- **Validation/health check:** verify the connection remains usable.
- **Return/release:** return the connection to the pool when done.

### Pool Exhaustion

If all connections are checked out, new requests wait. Causes include:

- Load exceeding capacity.
- Slow queries or transactions holding connections too long.
- Leaked connections never returned.
- Slow downstream dependencies.
- Retries multiplying in-flight requests.

Enlarging the pool is not always beneficial. Databases have connection limits and can slow down further under overload. Size pools to match downstream capacity.

## 17. Buffers, Queues, and Memory Limits

Buffers and queues are finite resources despite sitting in RAM:

- Socket send/receive buffers.
- File read/write buffers.
- Queues holding pending I/O requests.
- Completion queues.
- Device buffer pools.
- DMA rings or descriptor rings.

If producers write faster than consumers read, buffers fill. The system may block producers, return would-block, drop data, or raise errors per contract.

### Backpressure

Backpressure signals producers to slow down when consumers or devices cannot keep up. Common mechanisms:

- Bounded queues by item count or total bytes.
- Capping in-flight I/O requests.
- Waiting for readiness or completion before sending the next batch.
- Throttling producers or pausing request intake.
- Dropping/coalescing data only when semantics allow.

Never use unbounded queues to mask a slow downstream; backlogs consume RAM and drive up latency.

## 18. Queue Depth and Device Throughput

Devices can process multiple I/O requests concurrently. **Queue depth** is the number of requests waiting or actively being serviced by a device, depending on measurement.

- Too low queue depth can underutilize device capability.
- Too high queue depth inflates queueing latency and delays critical requests.
- Optimal queue depth depends on device type, I/O size, workload, and latency/throughput targets.

### Example

A storage drive can achieve high throughput with multiple independent requests in flight. Submitting thousands of small requests simultaneously, however, inflates queueing delay substantially. Raising concurrency boosts throughput up to a point, after which latency degrades.

No universal queue depth fits all hardware. Measure on the target workload and hardware.

## 19. Network I/O: Limits and Common Failures

Network I/O adds extra factors:

- Network transmission latency and peer processing latency.
- Packet loss, retransmissions, and congestion.
- Connection setup, TLS handshakes, and DNS lookups.
- Connection resets, peer closes, and timeouts.
- Limits on sockets, ephemeral ports, buffers, and connection pools.

### TCP Is a Byte Stream

Over TCP, applications receive an ordered stream of bytes rather than natural message boundaries. One `send` does not guarantee one matching `recv`. Data can arrive fragmented or coalesced across writes.

Applications need a framing protocol—such as length prefixes, delimiters, or fixed message structures. Never assume a single read yields one complete message.

### Peer Connection Closure

Peers may close cleanly, reset connections, or stop responding. Applications must distinguish EOF, connection resets, timeouts, and protocol errors. After fatal errors, do not keep using sockets in invalid states.

## 20. File and Storage I/O: Caches, Flushes, and Device Errors

File reads/writes interact with the page cache, filesystem, block layer, drivers, and storage devices. Reads may serve from RAM cache without touching physical hardware; writes may buffer prior to flushing.

Failure causes:

- Missing file or invalid path.
- Permission denied.
- Disk space or quota exhausted.
- Device ejected or disconnected.
- Media error or controller fault.
- Filesystem read-only or transitioned into error state.
- I/O timed out or cancelled.

### Post-Error Checks

- Identify whether the operation was a read or write and at what offset.
- Check completed byte counts.
- Verify whether the handle remains valid.
- Determine whether partial writes may have occurred.
- Distinguish device errors, filesystem errors, permission errors, and application bugs.
- If durability matters, determine how far data was flushed/synced.

## 21. Device Failures and Disappearing Devices

Devices can become unavailable during an application's lifetime:

- USB drives or peripherals unplugged.
- Storage volumes disconnected or controllers reset.
- Camera/microphone permissions revoked by the OS.
- Sockets losing peers or network interfaces changing.
- Drivers reporting faults or requiring reinitialization.

Applications must never assume an opened handle stays valid forever. Handle device-unavailable states, reinitialization, reconnection, or failover according to device capabilities.

### Avoid Reusing Old Handles After Reconnect

After reconnecting, a new handle or session represents a distinct instance. Do not reuse stale state if the API requires reallocating buffers, re-registering callbacks, or re-authenticating permissions.

## 22. How Do Device Errors and Software Errors Differ?

Operation failures can originate across multiple layers:

| Layer | Examples | What to Investigate |
| --- | --- | --- |
| **Application** | Malformed data, out-of-range offset | Inspect inputs and invariants |
| **Runtime/library** | Buffer exhaustion, closed handle, invalid state | Inspect lifecycle and API contracts |
| **Operating system** | Permission denied, descriptor exhaustion, interrupted syscall | Inspect permissions, limits, and process state |
| **Driver/controller** | Device reset, request timeout, controller error | Check system logs and driver state |
| **Physical/remote device** | Disconnected, media failure, peer unavailable | Check hardware, network, or remote service |

Do not retry permission errors or dead devices endlessly. Neither treat every OS error as hardware failure; preserve error codes and operation context.

## 23. Resource Leaks and Exhausting I/O Resources

Resource leaks happen when programs fail to release resources after finishing with them. Leaked I/O resources include:

- File descriptors or OS handles.
- Sockets or database connections.
- Native buffers or device buffers.
- In-flight I/O requests.
- Subscription/completion registrations.
- Pool locks, slots, or permits.

### Symptoms

- Handle/socket counts rise steadily over time.
- Opening new files fails despite available disk space.
- Connection pools show zero idle connections even when load drops.
- In-flight queues do not shrink after requests end.
- Memory climbs due to retained buffers or request contexts.
- Failures emerge only after hours or days of uptime.

### Prevention

- Tie resources to explicit scopes or owners.
- Clean up on every exit path.
- Apply timeouts to operations and connections.
- Count acquisitions/releases and alert on drift.
- Verify cancellation frees resources rather than merely stopping waits.
- Implement recovery flows when devices or peers disappear.

## 24. I/O Work and Completion Ordering

When submitting multiple I/O requests, completion order can differ from submission order:

    submit read A
    submit read B
    submit read C

    completion: B, C, A

This is normal for independent requests. If data must be applied sequentially, the application must:

- Attach sequence numbers or offsets.
- Reorder buffered results until contiguous order arrives.
- Allow only one in-flight request over regions requiring serialization.
- Use ordered transactions or protocols.

Never infer completion order from API call order. Also check whether the API permits concurrent operations on the same handle.

## 25. Retry Storms and Cascading Overload

When a device or service slows down, many clients can time out around the same time and retry. If all retry immediately, request volume spikes right when the system is overloaded.

This is a **retry storm**. It creates a feedback loop:

1. Service slows down.
2. Clients time out.
3. Clients retry in unison.
4. Queues and load rise.
5. Service slows further.
6. More clients time out and retry.

Countermeasures:

- Exponential backoff and jitter.
- Retry budgets or attempt caps.
- Circuit breakers when downstream fails persistently.
- Admission control and concurrency limits.
- Idempotency keys for side effects.
- Respecting `Retry-After` or overload signals.

Retries help only when failures are recoverable and retry policies do not push load past capacity.

## 26. Circuit Breakers and Failover

A **circuit breaker** temporarily stops sending requests to a persistently failing dependency instead of piling on timeouts and retries. After a cooldown, the system probes carefully to see if the dependency recovered.

General states:

- **Closed:** lets requests pass; monitors failure rates.
- **Open:** fails fast or falls back immediately once error thresholds trip.
- **Half-open:** permits limited probe requests to test recovery.

**Failover** switches to an alternate device, endpoint, or replica when redundancy exists.

Both mechanisms require clear semantics: is data synchronized, are requests idempotent, does switching endpoints break sessions, and when should traffic return to the primary dependency?

## 27. Measuring and Observing I/O

To locate bottlenecks accurately, measure latency, throughput, queues, and resources:

| Metric | Meaning |
| --- | --- |
| **I/O latency** | Duration from submit to completion |
| **Queueing delay** | Wait time before device/worker starts handling |
| **Service time** | Execution time inside the device or dependency |
| **Throughput** | Requests or bytes completed per second |
| **Bytes/read-write count** | Data volume and operation counts |
| **Partial completion rate** | Fraction of operations transferring partial data |
| **Error/timeout rate** | Failure rates by error type and dependency |
| **Retry count** | Number of retries and breakdown by cause |
| **Open handles/sockets** | Active open resources |
| **Pool active/idle/waiters** | Connection or worker pool status |
| **Queue depth/age** | Pending request count and age of oldest queued item |
| **Buffer memory** | Memory currently held for I/O |

### Percentile Analysis

Average latency can hide a subset of requests waiting far longer. Tracking p50, p95, and p99 exposes tail latency. Correlate metrics with request sizes, device types, endpoints, and load levels.

## 28. I/O Incident Diagnostic Workflow

1. **Identify the resource:** file, socket, database connection, device, or buffer?
2. **Identify the operation:** read, write, flush, connect, accept, ioctl, or which completion?
3. **Break down timing phases:** queueing, submission, device/service, transfer, and completion.
4. **Check execution mode:** blocking, non-blocking, async, partial completion, or timeout?
5. **Classify the error:** transient, permanent, timeout, resource exhaustion, device failure, or protocol error?
6. **Check limits:** handle counts, connection pools, queue depth, buffers, and in-flight requests.
7. **Check lifecycles:** are resources closed/released across success, error, and cancellation paths?
8. **Correlate with device/dependency:** system logs, driver statuses, network health, or service metrics.
9. **Inspect retries:** are there retry storms, missing backoff, or non-idempotent retries?
10. **Retest under controlled load:** measure latency, throughput, error rates, and resource counts before/after changes.

I/O error logs need context: resource type, operation, offset/endpoint, processed byte count, wait duration, error code, and cancellation state. Redact sensitive payloads per security policy.

## 29. Applied Example: File Upload Service

A server accepts uploads from many clients and writes files to storage.

### Potential Bottlenecks

- Slow clients keep connections and buffers tied up for long periods.
- Full storage queues drive up write latency.
- Workers blocking on flush exhaust the thread pool.
- Large files exhaust RAM buffers if buffered completely before writing.
- Client retries after timeouts create duplicate uploads.
- File handles leak when clients disconnect mid-transfer.

### Controlled Design

- Stream data in chunks rather than buffering entire files in RAM.
- Cap maximum upload size and concurrent uploads.
- Place a bounded queue between network receivers and storage writers.
- Apply backpressure when storage falls behind.
- Write to temporary files and commit/rename per filesystem semantics on completion.
- Handle partial writes and track written byte counts.
- Clean up temporary files and handles on timeout/cancellation.
- Use upload IDs/idempotency to handle retries safely.
- Monitor storage latency, queue age, open handles, and buffer bytes.

The design must clarify when an upload counts as finished and what durability level the API promises clients.

## 30. Design and Operations Checklist

- [ ] Identify I/O resources and OS/runtime/device limits.
- [ ] Select blocking, non-blocking, readiness, or completion per workload.
- [ ] Measure queueing delay separately from service/transfer time.
- [ ] Handle partial reads/writes and EOF per API contract.
- [ ] Distinguish transient, permanent, timeout, cancellation, and device errors.
- [ ] Retry with limits, backoff, jitter, and idempotency where needed.
- [ ] Propagate deadlines across dependencies.
- [ ] Cap handles, sockets, connections, buffers, and in-flight requests.
- [ ] Use bounded queues and backpressure.
- [ ] Close/release resources across every success/error/cancel path.
- [ ] Monitor pool exhaustion and connection hold times.
- [ ] Understand flush/close/sync and required durability.
- [ ] Monitor latency percentiles, throughput, error rates, and retry rates.
- [ ] Test device removal, reconnect, reset, and failover.
- [ ] Test high load, partial completion, timeouts, and lost devices.

## 31. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Low CPU means I/O is fast." | The CPU may sit idle while threads block waiting on devices or dependencies. |
| "Write returning success means data is durable on the device." | Data may still sit in buffers/caches; durability depends on flush/sync and platform contracts. |
| "One read always fills the buffer." | Reads can return partial data or EOF per API semantics. |
| "One write always writes all data." | Partial writes happen; track written byte counts. |
| "Timeout proves the remote operation failed." | The server may have applied side effects while the response arrived late or was lost. |
| "Retrying always helps recovery." | Retrying permanent errors or non-idempotent ops can corrupt data and amplify load. |
| "Non-blocking means no waiting needed." | Callers may still need to wait for readiness/completion or try again later. |
| "Async I/O always uses native device async." | Runtimes may use worker pools wrapping blocking calls. |
| "Growing connection pools always raises throughput." | Downstream has limits; oversized pools can overload target services. |
| "Unbounded queues absorb all load spikes." | Unbounded queues grow memory and latency until resource exhaustion. |
| "An opened handle stays valid forever." | Devices, peers, or permissions can change; handles can become invalid. |
| "Close always equals durable flush." | Close and durability semantics depend on API, filesystem, and device. |

## 32. Self-Check

**Question 1.** Why can a server exhibit low CPU utilization yet suffer high I/O latency?

**Question 2.** How does queueing delay differ from device service time?

**Question 3.** A non-blocking read returns `WOULD_BLOCK`. How should the caller interpret and handle this?

**Question 4.** Why must partial writes be handled instead of assuming one write sends the whole buffer?

**Question 5.** A client times out while creating an order. Why can retrying immediately create a duplicate order?

**Question 6.** Why do connection pools have size limits and acquire timeouts?

**Question 7.** If a file write returns success, can you conclude the data will survive power loss?

**Question 8.** A producer generates I/O requests faster than the device processes them. Which mechanisms control the backlog?

**Question 9.** Why can synchronized retries after a wave of timeouts slow a dependency down further?

**Question 10.** A USB device is unplugged after its handle was opened. What should the application assume about the handle and I/O state?

### Suggested Answers

1. Threads may be blocked waiting on I/O or the worker pool may be out of slots; CPU is idle while requests remain incomplete.
2. Queueing delay is time spent waiting before processing starts; service time is time the device/dependency spends executing the work.
3. No data is currently ready without blocking; wait for readiness/events or retry per API, avoiding busy waiting.
4. APIs can write partially; accumulate byte counts, send the remainder, or handle errors at the right offset.
5. The server may already have created the order while the response was lost; retrying triggers the side effect twice without idempotency/deduplication.
6. Connections consume client and server resources; caps protect capacity, and acquire timeouts prevent infinite waits.
7. **No.** Data may still sit in caches/buffers; appropriate sync/durability semantics for the filesystem and device are needed.
8. Bounded queues, in-flight caps, backpressure, and admission control.
9. Many clients inject retry traffic simultaneously, inflating queues and service times and causing even more timeouts.
10. The handle may no longer be valid; handle device removal/errors, halt uncontinuable operations, clean up, and reinitialize/reconnect per API.

## 33. Summary

When an I/O operation is slow or fails, ask:

1. **Where is it waiting?** Queue, thread, kernel, driver, device, or remote service?
2. **Which phase takes time?** Submission, queueing, transfer, service, or completion?
3. **How much finished?** Full, partial, EOF, would-block, or unknown state?
4. **What class of error occurred?** Transient, permanent, timeout, resource exhaustion, device failure, or protocol?
5. **Which resources are held?** Handles, sockets, connections, buffers, queues, or I/O requests?
6. **Are bounds and recovery defined?** Backpressure, retry budgets, deadlines, cleanup, reconnect, and failover?

I/O incurs costs for waiting, data transfer, queueing, and resource management. Successful calls do not automatically imply durable persistence; operations can complete partially; timeouts do not prove remote side effects never ran. Runtime design must classify errors, retry safely, bound handles/connections/buffers, and apply backpressure so load never exceeds device capacity.

For the **runtime of programs and software in general**, understanding I/O costs and resource limits explains high latency despite idle CPUs, prevents handle/connection exhaustion, protects data during device failures, and sustains stable throughput under real-world load.
