# Data Copying, Batching Operations, and Reducing System Calls

An input/output (I/O) operation often traverses multiple layers: application, runtime or I/O library, kernel, driver, and storage or network device. Crossing each layer can incur costs for parameter preparation, permission checks, execution mode transitions, buffer management, synchronization, and completion waiting. If a program sends many small pieces of data via separate individual calls, coordination overhead can dwarf the actual payload transferred.

Techniques such as **buffering**, **batching**, **vectored I/O**, **copy avoidance**, and forms of **zero-copy** help reduce these costs. However, they can increase buffer memory usage, batching wait latency, ownership complexity, and the risk of reusing buffers too early.

This lesson belongs to the **Input/Output** chapter of **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of any single programming language. The focus is on understanding data paths and choosing batching strategies suited to throughput, latency, data integrity, and resource limits.

## Learning Objectives

After this lesson, learners can:

1. Describe the layers involved in an I/O path from the application to the kernel and device.
2. Distinguish data-copying costs from system-call, context-switch, and device-wait costs.
3. Explain buffering and batching, and how they reduce small-operation overhead.
4. Distinguish application buffers, runtime buffers, kernel buffers, and device buffers.
5. Describe vectored I/O, scatter-gather, and copy avoidance.
6. Explain the limits of zero-copy and why the term does not guarantee zero copies everywhere.
7. Handle partial reads/writes, flushing, backpressure, timeouts, and errors in an I/O pipeline.
8. Evaluate trade-offs among batch size, throughput, latency, and memory footprint.
9. Distinguish data placed in a buffer from data durably persisted on a device.
10. Propose measurements and tests to verify whether batching actually improves the system.

## 1. The Data Path in I/O

When an application reads or writes, the request typically crosses multiple layers. Exact structures depend on the operating system, runtime, driver, device, and API, but the general model is:

```mermaid
flowchart LR
    A["Application"] --> B["Runtime / I/O library"]
    B --> C["System call / kernel interface"]
    C --> D["Kernel and driver"]
    D --> E["Device / filesystem / network"]
    E --> D
    D --> C
    C --> B
    B --> A
```

The path may involve:
- Validating parameters and access permissions.
- Transitioning from user mode to kernel mode.
- Looking up file descriptors, handles, or I/O objects.
- Copying or mapping data between memory regions.
- Enqueuing the request in kernel or device queues.
- Waiting for completion or registering callbacks.
- Updating state and waking waiting tasks.

Not every API performs all of these steps. Asynchronous I/O, memory mapping, direct I/O, and specialized devices can take different paths.

### 1.1. Why Can Many Small Operations Be Expensive?

Suppose an application needs to write 100,000 small records. If each record triggers a separate I/O call, the system repeatedly pays fixed per-call costs: preparing arguments, traversing the runtime API, crossing the kernel boundary, updating metadata, managing queues, and handling completions.

Batching multiple records into one buffer and writing in chunks amortizes that fixed cost across more bytes of data.

| Write Strategy | Write Operations | Size per Operation | Total Payload |
| --- | ---: | ---: | ---: |
| One record at a time | 100,000 | 64 bytes | 6,400,000 bytes |
| Batch 100 records | 1,000 | 6,400 bytes | 6,400,000 bytes |
| Batch 1,000 records | 100 | 64,000 bytes | 6,400,000 bytes |

This table illustrates call counts only. Optimal batching also depends on device, protocol, API limits, latency budget, and concurrent load.

### 1.2. Distinguishing Types of Cost

| Cost Type | What Happens? | Techniques That Can Help |
| --- | --- | --- |
| Call overhead | Preparing and invoking many small API calls. | Batching, vectored I/O. |
| System-call overhead | Frequent crossings of the kernel boundary. | Coalescing requests, async I/O, batch APIs. |
| Copy overhead | Bytes copied across multiple buffers. | Buffer reuse, scatter-gather, copy avoidance. |
| Context-switch overhead | Threads blocking/waking or switching CPUs. | Async I/O, queueing, appropriate batching. |
| Device latency | Time required by the device itself to process. | Queueing, concurrency, pipelining; does not eliminate physical latency. |
| Synchronization overhead | Multiple workers contending on locks or queues. | Partitioning, per-worker buffers, clear ownership. |

These costs are related yet distinct. Reducing system calls does not automatically reduce copied bytes; zero-copy does not automatically reduce device latency; async I/O does not automatically make the device write faster.

## 2. Buffer Layers

A **buffer** is a temporary storage region for data while it is being produced, batched, transferred, or consumed. Buffers decouple producer and consumer paces while enabling block-based processing.

### 2.1. Application Buffer

Application buffers are managed by the application or high-level components, such as:
- Buffers holding data before writing.
- Buffers receiving data after reading.
- Buffers assembling multiple records into one message.
- Buffers passing data between workers.

The application usually understands the logical structure inside this memory, such as headers, payloads, records, or delimiters.

### 2.2. Runtime/Library Buffer

Runtimes or I/O libraries may maintain intermediate buffers to:
- Coalesce small writes into larger writes.
- Hold prefetched read data before the application asks for it.
- Perform encoding or format conversion.
- Track unflushed data.
- Align or optimize block-sized accesses.

A buffered API may return immediately once data is copied into the runtime buffer, even though neither the kernel nor the device has received it yet.

### 2.3. Kernel Buffers and Device Buffers

The kernel or driver may use buffers/queues to manage pending I/O data. Devices themselves can also have internal buffers or queues.

```mermaid
flowchart TB
    A["Application buffer"] --> B["Runtime buffer"]
    B --> C["Kernel buffer / queue"]
    C --> D["Driver / device queue"]
    D --> E["Device"]
    E --> D
    D --> C
    C --> B
    B --> A
```

Multiple buffer layers can improve efficiency, but also sharpen the question: "how far has the data traveled?" On errors or shutdown, know which buffers still hold unforwarded data.

### 2.4. Buffering Does Not Equal Batching

- **Buffering:** temporarily holding data in a region to decouple producer and consumer or accumulate bytes.
- **Batching:** processing multiple items or multiple requests in a single pass.

You can buffer without batching—for example, a stream reader prefetching a few kilobytes to serve small reads. You can also batch using an API that accepts a list of requests without packing them into one large payload buffer.

### 2.5. Buffer Reuse

Repeatedly allocating and freeing buffers creates allocation overhead, GC pressure, or fragmentation. Buffer reuse reduces this cost:
- Maintain a pool of buffers in common size classes.
- Return buffers to the pool after I/O completes.
- Reset read/write cursors before reuse.
- Cap total pool capacity.
- Never reuse buffers while the kernel, driver, or async tasks still access them.

The fact that a send call returned does not prove the device finished reading the buffer. Rely on the API's completion contract.

## 3. Buffering for Reads and Writes

### 3.1. Read Buffering

When an application reads single bytes or small records, the runtime can read a large block into a buffer and hand out small slices to the caller.

```mermaid
flowchart LR
    A["Device / file"] -->|"Read a block"| B["Read buffer"]
    B --> C["Record 1"]
    B --> D["Record 2"]
    B --> E["Record 3"]
    B --> F["Next record"]
```

Benefits:
- Fewer small read calls.
- Exploits sequential access.
- Reduces coordination cost per record.
- Lets parsers work on logical units.

Limitations:
- May prefetch data that is never needed.
- Consumes buffer memory.
- Data may linger in the buffer when the source updates.
- For interactive streams, waiting to accumulate data can raise latency.

### 3.2. Write Buffering

A write buffer holds application-generated data and sends it in blocks when:
- The buffer reaches a size threshold.
- Enough items accumulate.
- A delimiter or message boundary is reached.
- The application calls flush.
- A deadline or timer fires.
- The component closes or ends a phase.

```mermaid
flowchart TD
    A["Application produces data"] --> B["Append to write buffer"]
    B --> C{"Threshold or flush point reached?"}
    C -->|Not yet| B
    C -->|Yes| D["Send batch down to I/O layer"]
    D --> E["Track progress / handle remainder"]
    E --> F["Buffer ready for next round"]
```

Write buffering cuts small operations but holds unsent data in memory. If the process crashes before flushing, data residing solely in memory buffers can be lost.

### 3.3. Choosing Buffer Sizes

Small buffers:
- Use little memory.
- Flush frequently.
- May increase I/O call counts.
- Can reduce latency for small messages.

Large buffers:
- Coalesce more data.
- Can improve throughput.
- Increase memory footprint.
- Can increase wait time to fill.
- Increase the volume of data at risk if unflushed.

Size buffers based on payload distribution, producer rate, consumer rate, latency budget, and memory limits.

## 4. Batching: Grouping Multiple Operations into One Pass

**Batching** groups multiple work items together to be handled in one dispatch pass or one API call.

For instance, instead of calling write per record:
1. Collect multiple records.
2. Encode them into a batch buffer or list of segments.
3. Submit the batch in one operation.
4. Track accepted byte counts.
5. Continue handling any incomplete remainder if needed.

### 4.1. Amortizing Fixed Costs

If an operation has a fixed cost C and a per-byte cost V, sending N records individually costs roughly N times C. Grouping N records into one batch pays C far fewer times, though payload processing cost remains.

\[
T_{\text{separate}} \approx N \cdot C + V_{\text{total}}
\]

\[
T_{\text{batch}} \approx C + V_{\text{total}} + B
\]

Here B is the extra cost of batching, copying, or encoding. Batching pays off when the saved fixed cost exceeds batch assembly and wait costs. This is a conceptual model, not an exact predictive formula for every API.

### 4.2. Flush Triggers

- **By size:** send when total payload hits a byte threshold.
- **By count:** send when N records accumulate.
- **By time:** send periodically or at a deadline.
- **By event:** send when an urgent message requires immediate delivery.
- **By lifecycle:** flush remaining data when a transaction or component shuts down.

A practical policy usually flushes when whichever condition triggers first.

```mermaid
flowchart TD
    A["Batch accumulating"] --> B{"Max bytes reached?"}
    B -->|Yes| F["Flush batch"]
    B -->|No| C{"Max items reached?"}
    C -->|Yes| F
    C -->|No| D{"Wait timeout expired?"}
    D -->|Yes| F
    D -->|No| E{"Shutdown or forced flush?"}
    E -->|Yes| F
    E -->|No| A
```

### 4.3. Batches and Ordering

Grouping operations must not violate business ordering if order is part of the contract. A batch may contain:
- Independent records processable in any order.
- Operations requiring ordering per key.
- A group of operations committing together as a transaction.
- Messages with dependencies.

Distinguish order within a batch, across batches, and completion order at the device or remote service.

## 5. Reducing System Calls

A **system call** is the interface through which a program asks the kernel to perform protected operations, such as file read/write, sending/receiving data, creating resources, or waiting on events. System calls incur fixed overhead and may involve execution-mode transitions.

### 5.1. Combining Multiple Writes

Instead of writing headers, metadata, payloads, and delimiters in separate calls, an application can:
- Assemble a single buffer containing the entire message.
- Or pass multiple segments via vectored I/O if supported by the API.

Both approaches reduce write call counts, though they differ in copying and buffer ownership.

### 5.2. Batching at High-Level APIs

A batch API can accept multiple commands in one invocation, such as:
- Reading multiple blocks.
- Sending multiple messages.
- Writing multiple database records.
- Submitting multiple I/O requests into a queue.
- Reaping multiple completions in one pass.

Batch APIs cut invocation and management overhead, though they do not always collapse everything into a single system call; implementations may split or loop internally.

### 5.3. Async I/O and Batching

Async I/O lets callers submit requests and receive completions later, avoiding blocking threads per operation. Some APIs allow submitting batches of requests and reaping batches of completions together.

- Async avoids tying up threads while waiting.
- Batching reduces submission/dispatch calls and amortizes fixed overhead across operations.

Both can be used together.

### 5.4. API Limits

System APIs may cap segment counts, outstanding requests, transfer sizes, buffer alignment, handles per wait set, or queue sizes. Applications must split batches within API limits and handle rejected or partially accepted batches.

## 6. Vectored I/O and Scatter-Gather

**Vectored I/O** allows one read or write operation to work with multiple buffer regions instead of requiring the application to copy everything into one contiguous buffer. **Gather** collects multiple segments into one logical stream; **scatter** distributes read data across multiple buffers.

```mermaid
flowchart LR
    A["Header buffer"] --> D["Gather write"]
    B["Metadata buffer"] --> D
    C["Payload buffer"] --> D
    D --> E["Single outbound data stream"]
```

Benefits:
- Avoids always copying segments into one large buffer.
- Can eliminate an application-level memory copy.
- Keeps data structures in separate regions.
- Can reduce read/write call counts.
- Fits protocols with separate headers and payloads.

Verify:
- Maximum segment limit.
- Segment ordering.
- Partial read/write support.
- Alignment and lifetime of each segment.
- Whether the API retains buffer references after submission.

Vectored I/O does not guarantee the kernel or driver avoids copying data. It merely describes multiple regions in one request; the actual path underneath depends on the implementation.

## 7. Copy Avoidance and Zero-Copy

### 7.1. Copying Costs

Copying consumes memory bandwidth, CPU cycles, cache capacity, energy, and retention time of source/destination buffers. For large payloads or high throughput, copy costs can become a bottleneck. For small payloads, simple copying is sometimes cheaper than managing complex zero-copy paths.

### 7.2. Copy Avoidance

**Copy avoidance** designs eliminate unnecessary copies. Examples:
- Writing directly from application buffers when APIs permit.
- Using buffer pools to avoid reallocating buffers.
- Using vectored I/O instead of concatenating segments.
- Passing handles or references to shared memory regions per contract.
- Using memory mapping for suitable access patterns.

The goal is removing intermediate copies while preserving ownership, isolation, and integrity.

### 7.3. Path-Specific Zero-Copy

**Zero-copy** typically denotes a data transfer path that avoids certain CPU memory copies performed by conventional paths. It does not mean zero bytes are ever copied anywhere by any component.

Mechanisms used may include:
- Kernel referencing pinned pages or buffers.
- Transferring buffer ownership across layers.
- Memory mapping so applications access mapped regions directly.
- Device DMA reading/writing suitable memory directly.
- Kernel transferring page references instead of copying payloads.

Copies can still happen when converting encodings/formats, handling unaligned buffers, encrypting/compressing, coalescing in the kernel, or when a driver lacks support for the direct path.

### 7.4. Trade-Offs

| Potential Benefit | Cost or Risk |
| --- | --- |
| Lower CPU usage for copying. | More complex buffer and ownership management. |
| Lower memory bandwidth consumption. | May require pinning pages, hindering page migration/reclaim. |
| Lower latency for large payloads. | Path setup overhead can outweigh gains for small payloads. |
| Fewer intermediate buffers. | Buffers must stay alive longer until completion. |
| Higher throughput. | Larger memory footprint if buffers stay pinned in flight. |
| Fewer buffer-concatenation steps. | Harder debugging when buffers are shared across layers. |

### 7.5. Example: Sending a File Over a Socket

A conventional path might read a file into an application buffer, copy it into a networking library buffer, and copy it into a kernel buffer. A copy-avoidance API lets the kernel or subsystem stream data from file to socket without routing the whole payload through user-space buffers.

The degree of copy avoidance depends on OS, filesystem, socket, driver, encryption, and API. Measure on the actual deployment path.

## 8. Buffer Ownership and Lifetime

Reducing copies often means multiple layers share buffers or hold references to the same memory. Ownership and lifetimes must therefore be explicit.

### 8.1. When Can a Buffer Be Reused?

A buffer may be reused only after every party with access has finished per contract. With synchronous I/O, the API may guarantee the buffer is free once the call returns. With asynchronous I/O, the buffer usually must stay untouched until completion arrives.

```mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime / I/O
    participant D as Device
    A->>R: Submit buffer B
    R->>D: Start async I/O
    Note over A,D: B is still in use
    D-->>R: Completion
    R-->>A: Notify finished
    A->>A: Reuse or return B to pool
```

Never modify, free, or return a buffer to a pool before the completion point if the API requires buffer stability. Doing so can cause the device to read mutated data or overwrite memory assigned to another object.

### 8.2. Ownership Transfer

Some APIs transfer buffer ownership upon submission; the caller may not touch the buffer until ownership returns. Other APIs only borrow the buffer and require the caller to keep it alive. Read the contract carefully.

### 8.3. Shared Buffers and Race Conditions

If a producer writes into a buffer while a consumer or device reads it, versions can mix and corrupt data. Controls include:
- Single owner at a time.
- Alternating dual buffers (double buffering).
- Ring buffers with synchronized producer/consumer indices.
- Immutable buffers after publication.
- Appropriate locks or atomic protocols.

### 8.4. Pools and Capacity Limits

Pools support reuse yet can retain substantial idle memory. Enforce max buffer count/bytes, size classes, trim policies, checkout timeouts, and metrics for in-use/idle/pending buffers. Define clear behavior when the pool is exhausted.

## 9. Partial Reads and Partial Writes

A read/write call does not always transfer every requested byte. APIs can return transferred counts, ask to retry, signal EOF, or return errors.

### 9.1. Partial Write

If requesting to write 10,000 bytes accepts only 4,000 bytes, the remaining 6,000 bytes still must be sent. Update the offset and resume per contract.

```text
offset = 0

while offset < total_bytes:
    n = write(buffer[offset : total_bytes])

    if n > 0:
        offset = offset + n
    else if operation_would_block:
        wait_for_writable()
    else:
        handle_error()
```

This is conceptual pseudocode. Real APIs may use iovecs, handles, completion queues, or distinct status codes.

### 9.2. Partial Read

Read can return fewer bytes than requested without failing. On streams, a single read does not necessarily correspond to a complete message. Parsers must accumulate data until a full header/payload arrives or EOF occurs.

### 9.3. EOF Differs from Empty Data

EOF indicates the source has no more bytes per API semantics. It differs from a temporary non-blocking no-data state or a message with a zero-length payload. Distinguish return statuses instead of looking solely at byte counts.

### 9.4. Safe Retries

When retrying writes or network sends, know which bytes were already accepted. Resending the entire batch after partial completion can duplicate data. Track offsets, sequence numbers, or protocol-level idempotency.

## 10. Flush, Close, and Durability

Buffer layers create multiple "written" milestones:

1. Data created by the application.
2. Data copied into application/runtime buffers.
3. Runtime passes data down to the kernel.
4. Kernel accepts data into page cache or queues.
5. Device receives write commands.
6. Device confirms completion per contract.
7. Data reaches the durability guarantee required by the system.

Not every flush API guarantees durable persistence on physical media. Runtime flushing may only push runtime buffers to the kernel; durability may require dedicated sync APIs or commit mechanisms.

### 10.1. Flush

Flush typically pushes pending data from one buffer layer down to the next layer. Know which buffer is flushed and what is guaranteed.

### 10.2. Close

Close terminates a handle or stream and may flush remaining data per API contract. However, close is not always equivalent to physical device durability.

### 10.3. Durability

**Durability** is the requirement that committed data survives failures within a defined failure model, such as process crash, OS crash, or power loss. Guarantees depend on filesystem, device, controller caches, sync APIs, and transaction protocols.

For critical data:
- Define which failures must be survived.
- Call flush/sync/commit at the appropriate layers.
- Verify ordering of data and metadata writes.
- Handle flush/close errors properly.
- Do not acknowledge success before reaching the contracted milestone.

### 10.4. Flushing Too Often

Flushing every record destroys batching benefits and raises latency. Flushing too rarely increases data at risk in intermediate buffers. Base flush policies on data criticality, loss tolerance, throughput, latency, buffer size, and transaction boundaries.

## 11. Backpressure and Bounded Queues

If producers generate data faster than consumers or devices can drain it, buffers and queues expand. Left unbounded, memory footprint and latency climb until memory exhaustion.

**Backpressure** throttles producers based on downstream capacity to accept work.

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded buffer / queue"]
    Q --> C["Consumer / I/O device"]
    Q -.->|"full"| B["Backpressure"]
    B -.-> P
```

When a queue is full, the system can:
- Block producers until space clears.
- Return errors or reject new items.
- Throttle producer rates.
- Coalesce or drop data per policy.
- Spill temporary data to alternate storage.
- Adjust worker counts or concurrency levels.

Choose policies based on semantics. Not all data can be dropped; not all producers can block safely.

### 11.1. Bounded Queues

Bounded queues cap pending memory usage. When item sizes vary widely, capping item count alone is insufficient; enforce max bytes or payload caps as well.

### 11.2. Backpressure in Networking

When a receiver lags, the sender must slow down. TCP has transport flow control and congestion control; applications may still need bounded buffers, limits on outstanding requests, and policies when downstream slows.

Never confuse transport flow control with end-to-end application pipeline backpressure. In-process queues can keep growing even while sockets throttle.

## 12. Throughput vs. Latency Trade-Offs

Batching typically boosts throughput by shrinking fixed per-item overhead. Waiting to fill batches, however, can increase latency.

### 12.1. Small Batches

- Dispatch promptly.
- Lower latency under light load.
- More API/system calls.
- Higher per-item overhead and potentially lower device efficiency.

### 12.2. Large Batches

- Better amortization of call and dispatch overhead.
- Higher potential throughput.
- Longer wait to accumulate items.
- Larger memory footprint and more in-flight data.
- A single failure can affect many items in the batch.

### 12.3. Batch Size and Wait Time

A policy can flush when reaching a size threshold or when a wait timer expires, whichever happens first.

```mermaid
flowchart TD
    A["Receive item"] --> B["Append to batch"]
    B --> C{"Batch size reached?"}
    C -->|Yes| F["Submit"]
    C -->|No| D{"Max wait expired?"}
    D -->|Yes| F
    D -->|No| A
    F --> G["Handle completion"]
    G --> H["Start new batch"]
```

### 12.4. Do Not Optimize Solely for Throughput

Large batches can raise average throughput while degrading p95/p99 latency. Measure:
- Throughput in bytes/records/requests per second.
- Mean and tail latencies.
- Queue wait times.
- Batch fill ratios.
- Submission and completion counts.
- Memory footprint and in-flight buffer counts.
- Error, retry, and partial-completion rates.

## 13. Synchronous and Asynchronous I/O in Pipelines

### 13.1. Synchronous I/O

In synchronous I/O, callers wait until calls complete or return status per API. This is simple when operations are few or latency is acceptable. With many slow operations, waiting threads sit tied up.

### 13.2. Asynchronous I/O

Async I/O submits requests and resumes other work. When operations finish, the runtime handles completions or callbacks.

```mermaid
sequenceDiagram
    participant A as Application
    participant R as Runtime
    participant D as Device
    A->>R: Submit read/write
    R->>D: Enqueue request
    R-->>A: Return execution control
    Note over A: Perform other work
    D-->>R: Completion
    R-->>A: Callback / continuation
```

Async I/O improves worker utilization under high wait concurrency, while adding complexity around buffer lifetimes, completion ordering, cancellation, and error handling.

### 13.3. Pipelines

Pipelines split work into stages:
1. Producer generates data.
2. Encoder/formatter prepares buffers.
3. I/O stage sends or writes.
4. Completion stage confirms.
5. Consumer processes outcomes.

Each stage can have its own bounded queue and limits. If one stage slows down, backpressure must propagate upstream to prevent unbounded queue growth.

### 13.4. Completion Order Differs from Submission Order

Some APIs complete requests out of submission order. If logical ordering is required, use sequence numbers, reorder buffers, or cap concurrent outstanding requests appropriately.

Never assume a batch of submitted requests will complete in the exact order sent unless guaranteed by the API/protocol.

## 14. Designing an Efficient and Safe I/O Path

Before optimizing, characterize:
- Payload sizes and distribution.
- Operations per second.
- Producer and consumer speeds.
- Latency budgets.
- Memory and queue bounds.
- Ordering and durability guarantees.
- Partial I/O and error behavior.
- Buffer lifetimes and ownership.
- Runtime, OS, and device capabilities.

### 14.1. Design Workflow

1. Benchmark a baseline with realistic workloads.
2. Identify whether costs stem mostly from calls, copying, waiting, or device latency.
3. Batch small operations if fixed overhead is substantial.
4. Tune buffer sizes and flush policies to latency/memory budgets.
5. Use vectored I/O when data already sits in separate segments.
6. Consider copy avoidance/zero-copy for large payloads on supported paths.
7. Enforce bounded queues and backpressure.
8. Handle partial reads/writes and completions explicitly.
9. Define flush, close, and durability semantics clearly.
10. Re-measure under light load, heavy load, and failure modes to verify gains.

### 14.2. Decision Table

| Scenario | Techniques to Consider | Watch Out For |
| --- | --- | --- |
| Many tiny sequential writes | Write buffering and batching | Flush deadlines and crash data loss. |
| Multiple segments forming one message | Vectored/gather I/O | Segment caps and buffer lifetimes. |
| Reading a stream in small records | Read buffering | Read-ahead and message boundaries. |
| Large payloads, high copy CPU cost | Appropriate copy avoidance/zero-copy | API/driver support and ownership. |
| Many pending I/Os | Async I/O and bounded in-flight queues | Completion, cancellation, and ordering. |
| Producer outpaces consumer | Backpressure and bounded queues | Block, reject, drop, or spill policies. |
| Durable writes required | Flush/sync/transaction per contract | Durability boundaries and error handling. |
| Frequent repeated buffer allocations | Buffer pools/reuse | Byte caps and avoiding premature reuse. |

## 15. Comprehensive Example: Batch Logging

Suppose a service produces many small log events. Writing each individually increases I/O call counts and overhead.

### 15.1. Writing Event by Event

```text
for each event:
    encoded = encode(event)
    write(file, encoded)
```

This is simple but triggers many small operations. If each write handles only a few bytes, call and management overhead dominates.

### 15.2. Batching into a Buffer

```text
buffer = acquire_buffer()

for each event:
    encoded = encode(event)
    append(buffer, encoded)

    if buffer.bytes >= max_bytes or deadline_reached():
        write_all_or_track_partial(file, buffer)
        wait_or_handle_completion()
        reset(buffer)

flush_remaining_data()
release_buffer_when_safe()
```

Additional handling required:
- Buffer fills mid-record: avoid splitting a record if format integrity forbids it.
- Partial write: resume from the unwritten offset.
- Write error: record which batches were accepted.
- Shutdown: flush remaining data per policy.
- Buffer pool: return buffer only after I/O completes.
- Durability: library flushing may be insufficient if logs must survive crashes.

### 15.3. Can Batching Alter Semantics?

If only per-worker ordering matters, batching usually preserves it. Multiple workers writing to one file, however, can interleave batches. If global ordering is required, use a single logging worker, sequence numbers, or explicit serialization.

If logs serve auditing or recovery, define the exact commit milestone. Never report an event as durable just because it entered an application buffer.

## 16. Common Misconceptions

| Misconception | More Accurate Understanding |
| --- | --- |
| "Every write call equals one physical write to the device." | The call may only put data in runtime/kernel buffers; the device may write later. |
| "Buffering and batching are the same thing." | Buffering holds data temporarily; batching groups items/requests into one pass. |
| "Fewer system calls is always faster." | Oversized batches, extra copies, or long waits can worsen latency and memory footprint. |
| "Async I/O automatically cuts data copies." | Async primarily changes waiting and coordination; copy paths depend on the API. |
| "Vectored I/O is zero-copy." | Vectored I/O describes multiple segments in one call; kernels/drivers may still copy. |
| "Zero-copy means zero bytes copied anywhere." | The term typically means avoiding certain copies along a specific path; transforms and devices may still copy. |
| "Buffers can be reused right after submit." | Async I/O may keep accessing buffers until completion or an API-defined milestone. |
| "One read always returns the exact requested byte count." | Read can return partial data, EOF, or would-block. |
| "Flush means data is durable." | Flush may only push data to the next layer; durability depends on sync/commit APIs. |
| "Close guarantees everything reached the device." | Close semantics vary by API and do not necessarily survive power loss. |
| "Bigger queues are always better." | Huge queues hide congestion, inflate latency, and exhaust memory; use bounded queues/backpressure. |
| "The largest batch always yields peak throughput." | Devices, caches, queues, latency, and concurrency determine the optimum. |
| "Partial write is an abnormal error." | Partial completion is valid behavior in many APIs and must be handled. |

## 17. Self-Check Exercises

### Exercise 1. Many Small Writes

A program writes 50,000 records of 80 bytes each. Compare writing per record against batching 100 records.

- How does the write call count change?
- Which costs decrease?
- Which new costs may arise?

**Hint:** Ideal call count drops from 50,000 to 500 if each batch uses one operation. Call/system-call overhead shrinks; batching, copying, or wait costs arise.

### Exercise 2. Selecting Buffer Size

A service sends small messages with low traffic at night and high traffic during the day.

- Why can flushing only when full cause high latency at low load?
- Why can flushing strictly on a timer increase call counts at high load?
- Propose a combined policy.

**Hint:** Use max bytes/items alongside max wait time; flush on whichever triggers first. Measure p95/p99 latency and batch fill ratio to tune.

### Exercise 3. Vectored I/O

A message consists of a header, metadata, and payload stored in three separate memory regions.

- How does vectored write help?
- Is assembling a single contiguous buffer necessary?
- Which limits should be checked?

**Hint:** Describes three segments in one request, skipping manual concatenation and potentially cutting calls. Check segment limits, ordering, partial writes, and segment lifetimes.

### Exercise 4. Async Buffer Lifetime

An application submits a buffer for async I/O and immediately returns it to a pool.

- What bug can happen?
- When is reuse safe?
- What must the ownership API specify?

**Hint:** The device/runtime may still read memory now reassigned to another task. Reuse only after completion or an API-defined milestone; contracts must state whether the caller retains or transfers ownership.

### Exercise 5. Partial Write

A write requests 4,096 bytes but reports 1,500 bytes written.

- How many bytes remain?
- Why is resending the whole buffer wrong?
- What state must be tracked?

**Hint:** 2,596 bytes remain. Resending from byte 0 duplicates data; track offset or sequence state and handle errors/would-block.

### Exercise 6. Flush and Durability

An application writes critical data, calls flush on the writer, and reports success.

- What might flush actually guarantee?
- Which confirmation layers should be distinguished?
- How should appropriate durability be defined?

**Hint:** Flush may only push runtime buffers to the kernel; clarify whether sync/commit is needed against process/OS crashes or power loss. Define the failure model and call the corresponding APIs.

### Exercise 7. Backpressure

A producer generates 20 MB/s while a consumer processes only 12 MB/s.

- If the queue is unbounded, what happens over time?
- How can a bounded queue react?
- What determines whether to drop or reject?

**Hint:** The queue grows by an average of 8 MB per second, driving up memory and latency. It can block, reject, throttle, drop per policy, or spill to disk; the choice depends on data-loss tolerance and semantics.

### Exercise 8. Evaluating Zero-Copy

An API claims zero-copy support, yet CPU usage remains high.

- Which steps can still consume CPU?
- Where might copies still happen?
- What should be measured to verify benefits?

**Hint:** Protocol processing, checksums, encryption, scheduling, queue management, and drivers still use CPU; encoding or alignment can force copies. Measure CPU cycles, memory bandwidth, copied bytes if observable, throughput, latency, and buffer residency.

## Key Takeaways

- I/O spans multiple layers; costs stem from calls, mode transitions, context switches, copying, synchronization, and device waiting.
- **Buffering** holds data temporarily; **batching** groups items or requests into one pass.
- Buffers can live in the application, runtime, kernel, driver, or device; know which layer holds your data.
- Batching amortizes fixed costs but can increase latency, memory footprint, and unflushed data risk.
- Vectored I/O describes multiple segments in one request; it does not itself guarantee zero-copy.
- Copy avoidance eliminates intermediate copies; zero-copy applies to specific paths and may still involve copies at other layers.
- Buffers may be reused only after all consumers finish per contract; async I/O usually requires retaining buffers until completion.
- Reads/writes can complete partially; applications must track offsets, EOF, would-block, and safe retries.
- Flush, close, and durability are distinct milestones; verify data guarantees before reporting success.
- Bounded queues and backpressure prevent producers from driving unbounded memory/latency growth when downstream slows.
- Evaluate optimizations using throughput, tail latency, batch fill, queue depth, call counts, copy cost, and memory footprint.
- These principles apply to the **runtime of programs and software in general**, not tied to any single programming language.
