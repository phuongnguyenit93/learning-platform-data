# Partial Reads/Writes, End-of-Stream, Retries, and Interrupted Calls

A read or write call takes a desired data size, yet the actual outcome does not necessarily match that size. A read may return only part of the available data; a write may transfer only some bytes; a stream may end; or an operation may temporarily be unready or interrupted by an external event.

Consequently, programs must distinguish **partial I/O**, **EOF (end of file/end of stream)**, **would-block**, **interruption**, and genuine errors. Confusing these states can cause truncated data, infinite loops, dropped bytes, duplicate processing, or premature buffer deallocation.

This lesson belongs to the **Input/Output** chapter of **RUNTIME_FUNDAMENTALS**. Runtime here refers to the runtime of programs and software in general, not specific to one programming language. The principles apply to files, sockets, pipes, devices, buffers, synchronous APIs, and asynchronous I/O; exact result representations and error codes depend on the operating system and runtime.

## 1. Requested Length and Actual Transferred Bytes

An I/O operation involves two quantities:

- **Requested length:** the number of bytes the program wants to read or write.
- **Transferred length:** the actual number of bytes transferred by that call.

These two values can differ. For instance, a program requests reading 4,096 bytes while only 1,200 bytes are currently in a pipe. The API can succeed and return 1,200 bytes. This is not necessarily an error or EOF.

Similarly, a program requests writing 8,000 bytes to a socket while the system accepts only 2,500 bytes in the current call. Sending the remainder stays the caller's responsibility if the protocol requires transmitting the entire payload.

### 1.1. Interpreting I/O Results Per API Contract

A result can signify:

| Result | General Meaning |
| --- | --- |
| Byte count > 0 and < requested | Partial progress made |
| Byte count == requested | Full requested transfer completed in this call |
| Byte count == 0 when reading a stream | Often signals EOF per API contract |
| Would-block / try-again | Cannot progress right now without waiting |
| Interrupted | Operation was interrupted; may need retry |
| Error | Operation failed with a specific error code |

Never assume all APIs treat 0 and negative values identically. Some return byte counts; some return status/result objects; some throw exceptions. Read the exact contract of the handle and I/O type.

## 2. Partial Reads (Short Reads)

A **short read** occurs when a read operation returns fewer bytes than requested, without necessarily failing.

Common causes:

- A stream/socket currently has only partial data.
- A pipe or terminal returns currently available data rather than waiting to fill the buffer.
- A file has fewer bytes left near the end of the file.
- An API is designed to return immediately once any data is available.
- An async read completes with fewer bytes than the buffer length.

Example:

```text
Caller requests: 4,096 bytes
Read 1:          1,200 bytes
Read 2:          2,000 bytes
Read 3:            896 bytes
Total:           4,096 bytes
```

If the application needs a full 4,096 bytes to parse a header or record, it must accumulate across multiple reads until enough data arrives, or EOF, timeout, or error occurs.

### 2.1. Short Read Does Not Equal EOF

If a read returns 1,200 bytes when 4,096 were requested, you only know 1,200 bytes arrived. You cannot conclude the stream ended. More bytes may arrive later.

EOF is normally signaled by a distinct API-defined outcome, such as a stream read returning 0 bytes when the requested length was greater than 0. Some APIs use a dedicated EOF flag or exception.

## 3. EOF: Out of Data or End of Stream?

**EOF (End of File)** is a state indicating no further data is available to read from the source per API semantics at that point.

Exact meaning depends on source type:

- For regular files, the current read position reached the end of file content.
- For stream sockets, the sender performed an orderly shutdown of the sending direction; the receiver will get no further bytes from that direction.
- For pipes, no writers hold the write end open and buffered data has been drained.
- For specialized devices or APIs, EOF may be represented by a dedicated status.

### 3.1. EOF Differs from Temporarily Unavailable Data

For a non-blocking socket:

- No data right now while the connection stays open: typically returns would-block/try-again.
- Peer closed the sending side and remaining data was read: can return EOF.

These two states are not interchangeable. Treating would-block as EOF closes connections prematurely. Treating EOF as would-block and waiting forever causes the program to hang.

### 3.2. EOF Is Not Necessarily an Error

Reading to EOF is often the normal conclusion of a file or stream. The application decides whether EOF is valid in protocol context:

- Reading a config file to the end: usually success.
- Reading a stream where the protocol allows closing the connection: usually normal.
- EOF before receiving a complete fixed header: truncated input.
- EOF mid-way through a required record: protocol error.

EOF reports source status; whether it counts as success or failure depends on business rules.

### 3.3. Zero-Length Read Requests

Some APIs allow requesting a 0-byte read and immediately return 0. That outcome cannot be used to infer EOF. When interpreting a zero byte count, account for both requested length and the API contract.

## 4. Stream vs. Message-Oriented I/O

A common mistake is assuming one read equals one message. That does not hold for byte streams.

### 4.1. Byte Streams

In a byte stream, data is a continuous sequence of bytes. Sender write boundaries are not guaranteed to be preserved on the receiving side.

For example, the sender executes:

```text
write("HELLO")
write("WORLD")
```

The receiver might read:

```text
read -> "HEL"
read -> "LOWOR"
read -> "LD"
```

Or it might read `"HELLOWORLD"` in one call. Applications must define framing: fixed lengths, delimiters, length prefixes, or equivalent protocols.

### 4.2. Message-Oriented I/O

With datagrams or message queues, message boundaries are usually preserved per the API contract. Even so:

- A message may be rejected if the receive buffer is too small.
- The API may report that the message was truncated.
- Messages can be lost or duplicated depending on transport.
- Maximum sizes and receive rules differ across platforms.

Never apply a stream-reading loop mechanically to message-oriented I/O. Issuing a second receive call reads the *next* message, not the remaining bytes of a truncated previous message.

### 4.3. Comparison Table

| I/O Type | Data Unit | What the Caller Must Manage |
| --- | --- | --- |
| Byte stream | Continuous byte sequence | Framing, accumulating short reads, writing full payloads |
| Datagram | Single message/datagram | Truncation, size limits, transport loss/duplication |
| Message queue | API-defined message/record | Acknowledgements, retries, ordering, and queue capacity |
| File | Bytes at read/write offset or mapped region | Offsets, EOF, partial transfers, and file sync |

## 5. Partial Writes (Short Writes)

A **short write** occurs when the API writes only a portion of the bytes requested by the caller.

Example:

```text
Payload to write: 10,000 bytes
Write 1:           4,096 bytes
Write 2:           3,000 bytes
Write 3:           2,904 bytes
Total:            10,000 bytes
```

After each partial write succeeds, the caller must advance the offset so the next call resumes at the unwritten byte. Resending from the beginning duplicates data.

### 5.1. Why Do Short Writes Happen?

- The socket send buffer lacks enough free space.
- A pipe or device accepts only part of the data.
- A non-blocking API writes only as much as can be accepted immediately.
- A signal or system condition terminates the call after partial progress.
- Data size exceeds what a single call can handle.

Short writes can be valid outcomes. Callers must check actual transferred counts and continue per protocol.

### 5.2. Writing a Complete Payload

Pseudocode for byte streams:

```text
offset = 0
while offset < payload.length:
    result = write(handle, payload[offset:])

    if result.bytes_written > 0:
        offset += result.bytes_written
        continue

    if result.would_block:
        wait_until_writable(handle)
        continue

    if result.interrupted:
        continue

    if result.bytes_written == 0:
        handle_no_progress()
        break

    handle_error(result.error)
```

This is illustrative pseudocode. Result distinctions and retry rules must follow the specific API. Loops must ensure forward progress or a stopping condition; never spin endlessly if write keeps returning 0.

## 6. Interrupted Operations

An I/O operation can be interrupted by a signal, interrupt, or control event. In some system APIs, this is represented as **EINTR** or an equivalent interrupted status.

This does not necessarily mean data is corrupted or the device failed. It may simply indicate the current call was interrupted before finishing.

### 6.1. When to Retry?

In POSIX-style APIs, if an operation is interrupted before transferring any bytes, the call may return `EINTR`. The caller can usually retry if:

- The operation remains valid.
- The deadline has not expired.
- The caller has not been cancelled.
- No application policy requires stopping.

If the operation already transferred some bytes, many APIs return the transferred byte count instead of `EINTR`. The caller must record progress before continuing.

Details vary across APIs, devices, and runtimes. Some calls auto-restart per signal settings; some async APIs report interruption via completion status.

### 6.2. Do Not Retry Every Error

Not all errors are transient. Examples:

- Invalid handle: retrying identically accomplishes nothing.
- Permission denied: permissions or config must change.
- Filesystem full: tight retries only generate wasted load.
- Connection closed: establish a new connection per policy.
- Malformed data: fix the input instead of repeating the same call.

Retry only errors classified as retryable and while operation state permits.

## 7. EINTR, Would-Block, and EOF Are Not the Same

These three states are frequently mishandled:

| State | Meaning | Common Action |
| --- | --- | --- |
| Interrupted / EINTR | Call was interrupted | Retry if operation stays valid and within deadline/cancel |
| Would-block / EAGAIN | Cannot progress right now without waiting | Register/wait for readiness or apply appropriate backoff |
| EOF | Source has no more data per stream/file semantics | End reading or handle incomplete record per protocol |
| Short read/write | Transferred part of the data | Update offset and continue the remainder |
| Permanent error | Failed with non-retryable error | Stop, clean up, and report error |

### 7.1. Would-Block Should Not Trigger Immediate Tight Retries

With non-blocking I/O, calling read/write when unready can return `EAGAIN`/`EWOULDBLOCK`. Retrying immediately in a hot loop turns into busy polling.

Instead of retrying immediately:

1. Register wait interest for handle readability/writability via an event mechanism.
2. Yield the worker or event loop.
3. Retry the operation upon receiving readiness notification.
4. Still handle short reads/writes and would-block again if state changed in between.

Readiness only signals that the operation may progress; it does not guarantee the entire payload will transfer in one call.

## 8. Read Loops for Fixed-Length Data

If a protocol requires exactly N bytes, the application can accumulate until reaching N:

```text
received = 0
while received < expected_length:
    result = read(handle, buffer[received:])

    if result.bytes_read > 0:
        received += result.bytes_read
        continue

    if result.eof:
        return TRUNCATED_INPUT

    if result.interrupted:
        continue

    if result.would_block:
        wait_until_readable(handle)
        continue

    return IO_ERROR

return COMPLETE_RECORD
```

For files, sockets, or pipes, EOF and readiness semantics depend on handle type. If data may arrive slowly, enforce a deadline so reading does not hang forever.

### 8.1. Do Not Wait for Full Buffers When the Protocol Does Not Require It

Interactive streams may need to process partial data as soon as it arrives rather than waiting to fill a large buffer. Terminals or streaming protocols, for example, emit chunk by chunk.

Read policies depend on the application layer:

- Fixed-header parsers need the full header.
- Streaming decoders can process chunk by chunk.
- File copying typically reads until EOF.
- Message protocols need a full frame before dispatching a message.

## 9. Non-Blocking I/O and Readiness Notification

With non-blocking handles, read/write need not wait when unable to progress. Callers receive would-block and register to wait for events.

Processing flow:

```mermaid
flowchart TD
    A["Call non-blocking read/write"] --> B{"Outcome?"}
    B -->|Bytes transferred| C["Update offset / process chunk"]
    C --> D{"More data or payload?"}
    D -->|Yes| A
    D -->|No| E["Complete current step"]
    B -->|Would-block| F["Register readiness wait"]
    F --> G["Event loop receives notification"]
    G --> A
    B -->|Interrupted| H["Check deadline/cancel and retry"]
    H --> A
    B -->|EOF or terminal error| I["Finish / report error"]
```

### 9.1. Readiness Does Not Guarantee Data Is Still Available

A handle may be reported readable, yet before the handler runs:

- Another worker already read all available data.
- Connection state changed.
- Another operation consumed the resource.

Hence, operations after notifications must still handle would-block, EOF, partial results, and errors normally.

### 9.2. Level-Triggered and Edge-Triggered

In level-triggered mode, the event mechanism keeps firing while the ready condition holds. In edge-triggered mode, handlers typically must drain until would-block so remaining bytes from the same readiness batch are not stranded.

Exact rules depend on the API. Under edge-triggered mode, reading just one chunk and returning to wait without draining available data can leave the program stalled with no new edge firing.

## 10. Timeouts, Deadlines, and Cancellation in Retry Loops

Retries must never run indefinitely. An operation should have a deadline or time limit:

```text
deadline = monotonic_now() + timeout

while not complete:
    if cancellation_requested:
        return CANCELLED

    remaining = deadline - monotonic_now()
    if remaining <= 0:
        return TIMEOUT

    result = attempt_io()
    handle_progress_or_status(result, remaining)
```

Use a monotonic clock for elapsed intervals if supported by the platform, since wall-clock time can jump. After each interruption or readiness wake-up, recompute remaining time.

### 10.1. Timeouts Do Not Automatically Cancel I/O

The caller may time out while background I/O keeps running. With async I/O, issue API cancellation and wait for terminal completion before freeing buffers/handles still used by the operation.

### 10.2. Avoiding Retry Storms

If many workers hit would-block or transient errors and retry immediately, load surges. Mitigations include:

- Waiting on readiness instead of immediate retries.
- Exponential backoff with jitter for retryable network errors.
- Capping retry counts.
- Backpressure and limits on pending operations.
- Circuit breakers when downstream fails persistently.

## 11. Partial Writes and Data Integrity

When writing multi-part payloads, programs must track transferred bytes accurately. An error occurring after a partial write does not mean the receiver saw nothing.

Example:

```text
Payload: "TRANSFER 100"

First write: "TRANSFER "
Connection fails before sending the remainder
```

The receiver may already have received the prefix. If the caller reconnects and resends the entire payload without protocol framing or idempotency, the receiver could misparse or process duplicates.

### 11.1. Writing All Bytes Does Not Mean the Transaction Finished

On sockets, `send` accepting all bytes usually proves only that data entered the local transport layer per API contract; it does not prove the remote application read or processed it.

On files, write completion may mean only that data entered system caches/buffers, not durable storage media. When durability is required, call appropriate flush/sync APIs and check their errors.

### 11.2. Framing and Acknowledgements

Application protocols should define:

- Message/record boundaries.
- How lengths are encoded.
- How truncated records are detected.
- When the sender is considered done.
- Whether acknowledgements exist.
- Whether retries can produce duplicate side effects.

You cannot infer business completion from written byte counts alone.

## 12. Safe Retries and Idempotency

An I/O operation is safe to retry when the caller knows what progressed and repeating it causes no unintended side effects.

Cases:

- **Reading from a seekable file:** can resume from the read offset if the file did not change and offsets are tracked properly.
- **Reading from a stream:** generally cannot rewind over consumed bytes without buffering/replay.
- **Writing to a file:** can resume from the written offset if the API returns exact counts and no concurrent writers conflict.
- **Writing to a socket:** keep payload offset; if the connection drops mid-write, remote state may be ambiguous.
- **Transaction-creating RPC:** needs idempotency keys or status queries before resending.

### 12.1. Idempotency

An idempotent operation can be repeated while yielding the same final business outcome as executing once per contract.

For instance, setting an order state to a specific value can be idempotent if versioned and side effects are guarded. Commands to deduct money or insert new records are usually not inherently idempotent.

### 12.2. Retry Only the Remainder or Resend Everything?

Within a live byte stream connection, if the API confirms K bytes were written, the caller resumes from offset K.

If the connection dropped and you do not know how many bytes the peer received, you cannot safely resume from K based solely on old sender counts. Reconnect/resume protocols need sequence numbers, acknowledgements, or idempotency keys.

## 13. Asynchronous I/O: Partial Completion and Operation Lifetime

With async I/O, completion records can report actual transferred byte counts. Callers apply the same offset rules as synchronous I/O:

- Completion reports 1,000 bytes on a 4,096-byte buffer: update progress.
- If more data is needed, submit the next operation or continue per API.
- Completion reports EOF: end reading per protocol.
- Completion reports interrupted/retryable: decide retry based on state and deadline.
- Operation cancelled: wait for final contract status before cleanup.

### 13.1. Buffers Must Stay Alive Until Completion

Never free or reuse buffers right after submitting async I/O if the OS/device may still read or write them.

Operation contexts should retain:

- Buffer and length.
- Transferred offset.
- Handle.
- Operation ID.
- Deadline/cancellation state.
- Callback/future/completion owner.

After completion, if bytes remain, submit the next operation. Clean up only once no operation still references the buffer.

## 14. File I/O: Offsets, EOF, and Durable Writes

With positioned files, manage offsets explicitly:

- Sequential I/O uses the file handle's current cursor.
- Positional I/O supplies explicit offsets per call.
- Multiple workers sharing one file handle contend on the shared file offset if using cursor-based APIs.

To parallelize I/O at independent offsets, positional read/write APIs or equivalents avoid mutating shared cursors.

### 14.1. Files Being Truncated or Modified

Another process can truncate or modify a file mid-read. Short reads or EOF can appear earlier than a previously observed file size. If a stable snapshot is needed, use locking, versioning, separate descriptors, or suitable protocols.

### 14.2. Writes and Durability

A write returning the full byte count does not guarantee physical disk persistence. Data may sit in the page cache or write buffers.

When durability is required:

1. Write full content handling partial writes.
2. Check write errors.
3. Call flush/sync mechanisms matching platform and requirements.
4. Check flush/sync errors.
5. For critical file updates, consider ordering of data writes and metadata/rename per filesystem contracts.

Durability is a stronger requirement than "write returned all bytes."

## 15. Example: Reading a Frame from a Socket

Suppose a protocol uses a 4-byte payload-length header followed by a variable-length payload.

### 15.1. Reading the Header

Accumulate all 4 bytes. On short reads, continue from the current offset. EOF before 4 bytes means a truncated frame.

### 15.2. Parsing the Length

Once 4 header bytes arrive, parse payload length and validate against a maximum cap before allocating buffers. Never trust peer-sent lengths without validation.

### 15.3. Reading the Payload

Keep reading until the full payload length arrives. On would-block, register for readable events; on interruption, check deadline and retry; on EOF before full payload, report a truncated frame.

### 15.4. Why One Read Is Not Enough

TCP provides a byte stream without preserving peer write boundaries. The header may arrive split across reads, and the payload across multiple chunks. Parsers must retain state across reads.

```mermaid
sequenceDiagram
    participant A as Receiving application
    participant S as Socket stream
    A->>S: read 4-byte header
    S-->>A: 2 bytes
    A->>S: read remaining 2 bytes
    S-->>A: 2 bytes
    Note over A: Parse payload length
    A->>S: read payload
    S-->>A: Partial payload
    A->>A: Retain offset and keep waiting
    A->>S: Read remaining data
    S-->>A: Full payload
    A->>A: Validate and dispatch frame
```

## 16. Example: Writing a Payload to a Non-Blocking Socket

A worker needs to send a 32 KiB payload:

1. Initialize offset to 0.
2. Call send/write starting at current offset.
3. If K bytes are sent, advance offset by K.
4. When all bytes are sent, mark payload handed off to transport per API contract.
5. On would-block, register for writable readiness.
6. On readiness, resume from current offset.
7. On interruption, check cancellation/deadline and retry.
8. On closed connection or fatal error, stop and handle partially sent payload state.

If the connection drops mid-send, do not assume the peer received nothing. Application protocols need sequence numbers, acknowledgements, or idempotency for recovery.

## 17. Measurement and Diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Requested bytes | Total bytes requested by callers |
| Transferred bytes | Actual bytes read/written |
| Short I/O count | Number of outcomes smaller than requested |
| EOF count | Number of EOF statuses observed |
| Interrupted count | Number of interrupted operations |
| Would-block count | Number of times handle was not ready |
| Retry count | Retries broken down by status/reason |
| Zero-progress count | Calls returning zero progress |
| Partial-frame/truncated record count | Incomplete records encountered |
| I/O wait duration | Time spent waiting on readiness or completion |
| Write backlog | Bytes queued waiting to be sent |
| Flush/sync latency | Time spent waiting on durability calls |

### 17.1. Symptoms and Possible Causes

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Data truncated at the end | Treating short read as complete | Track requested/transferred lengths and EOF |
| Duplicated payload | Resending from offset 0 after short write | Inspect written offset tracking |
| High CPU when socket is idle | Tightly retrying EAGAIN | Switch to readiness wait or backoff |
| Reader hangs after peer closes | Confusing EOF with would-block or ignoring EOF | Check close state and loop exit condition |
| File copy misses bytes | Stopping after first read/write | Verify read loop and write-all logic |
| Retries create duplicate transactions | Unclear if peer applied side effect | Use idempotency keys, sequences, and ACKs |
| Data corruption in async I/O | Buffer freed/reused prematurely | Inspect operation lifetimes |
| Full bytes written yet data lost after crash | Confusing write completion with durability | Check flush/sync and filesystem contracts |
| Edge-triggered handler stalls | Reading one chunk instead of draining to would-block | Inspect event-handling loop |

### 17.2. Investigation Steps

1. Identify handle type: file, stream socket, datagram, pipe, device, or message queue.
2. Review API contracts for short results, EOF, interruptions, and would-block.
3. Log requested length, transferred length, and offset per call.
4. Verify loops make forward progress or have explicit stopping conditions.
5. Check deadlines, cancellation, and readiness registrations.
6. For streams, verify framing and partial-record handling.
7. For writes with side effects, determine peer state and idempotency.
8. For files, separate write completion from flush/sync durability.
9. For async I/O, verify buffer lifetimes through final completion.

## 18. Safe Implementation Principles

- **Always use actual byte counts:** never assume one read/write transfers the full requested length.
- **Maintain offsets:** after partial transfers, resume from the untransferred slice.
- **Distinguish statuses:** short I/O, EOF, would-block, interruption, and permanent errors need distinct handling.
- **Wait for readiness instead of busy retrying:** with non-blocking I/O, wait on events when unable to proceed.
- **Enforce deadlines:** prevent endless retry or wait loops.
- **Check cancellation:** stop retrying once an operation is cancelled.
- **Respect message boundaries:** never apply stream loops to datagram/message APIs.
- **Preserve buffer lifetimes:** especially with async I/O and DMA.
- **Never retry side effects blindly:** require offsets, acknowledgements, sequences, or idempotency.
- **Separate writes from durability:** flush/sync may be an explicit separate step.
- **Guarantee forward progress:** if an API repeatedly returns 0 bytes or zero progress, stop or wait per policy instead of spinning forever.

## 19. Common Misconceptions

**"A read returning fewer bytes than requested is an error."** Not necessarily. It can be a valid short read.

**"Short read means EOF."** Incorrect. EOF is a separate API-defined state; more data may still arrive.

**"A single write always sends the whole buffer."** Not guaranteed. Callers must handle short writes and track offsets.

**"EINTR and EAGAIN are the same."** Incorrect. `EINTR` means interrupted; `EAGAIN`/`EWOULDBLOCK` means currently unable to proceed without waiting.

**"On would-block, retry immediately in a loop."** Can cause busy polling. Wait for readiness or use appropriate backoff.

**"EOF is always an error."** Incorrect. EOF is usually normal termination, though it is a protocol error if a record is incomplete.

**"TCP preserves write boundaries."** Incorrect. TCP is a byte stream; applications need framing.

**"Send returning all bytes means the peer processed it."** Incorrect. It does not replace application-layer acknowledgements.

**"Write returning all bytes means data is durable on disk."** Not necessarily. Flush/sync is required per durability needs.

**"A timeout lets you free async buffers immediately."** Incorrect if the operation can still access the buffer.

## 20. Self-Check

**Question 1.** A caller asks to read 4,096 bytes and receives 1,000 bytes. Can it conclude EOF?

**Answer:** No. That is a short read; keep reading or process the chunk per protocol. EOF must be detected via the API's dedicated status.

**Question 2.** A write returns 2,000 bytes on a 5,000-byte payload. Where should the next write start?

**Answer:** At offset 2,000—the 3,000 bytes not yet confirmed transferred.

**Question 3.** On a non-blocking socket, does `EAGAIN` mean the peer closed the connection?

**Answer:** No. It normally means the operation cannot progress right now without waiting. EOF/close is signaled differently.

**Question 4.** When a read hits `EINTR` before transferring any bytes, what can be done?

**Answer:** Retry if the operation stays valid, uncancelled, and within deadline; follow the specific API contract.

**Question 5.** Why can't you assume one TCP read corresponds to one message?

**Answer:** TCP is a byte stream and does not preserve sender write boundaries. Applications must define framing and accumulate bytes.

**Question 6.** Send returned all bytes, yet the server has not confirmed the transaction. Can the business action be considered complete?

**Answer:** No. Send confirms only transport-layer acceptance per API; an acknowledgement or business result is required.

**Question 7.** Why must async buffers stay alive until completion?

**Answer:** The OS or device can keep reading/writing the buffer after submission returns. Freeing early risks use-after-free or data corruption.

**Key Takeaway:** **Short reads/writes represent partial progress, not automatically EOF or errors.** Callers must rely on actual byte counts, track offsets, and resume with the remainder. EOF, would-block, and interrupted are distinct states; retries require conditions, deadlines, and cancellation checks. Streams need framing; writes with side effects need acknowledgements/idempotency; async I/O requires keeping buffers until completion. These are foundational principles for reliable I/O in the runtime of programs and software in general, independent of programming language.
