# Send/Receive Buffers and Partial Reads/Writes

## 1. Why Does Sending and Receiving Network Data Require Multiple Attempts?

When a program sends data over a socket, the send call usually does not mean all of the contents have been delivered to the remote machine. The operating system may accept only a portion of the data into its send buffer; the rest must be sent in subsequent calls. On the receiving side, a read call may return fewer bytes than the program requested because only that much data is currently ready.

This phenomenon is commonly called **partial write** and **partial read**. This is normal behavior for network APIs, especially with TCP, non-blocking sockets, heavy load, or bounded buffers.

A correct network program must manage:

- The current position in the send buffer and the number of unsent bytes remaining.
- The number of bytes received and how many more bytes are needed to form a complete message.
- Message boundaries at the application layer.
- Socket state, timeouts, cancellation, and errors.
- Backpressure when the receiver or network processes slowly.

This lesson belongs to the **Networking** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes** module. Runtime here refers to the runtime of programs and software in general, not belonging to a single programming language. These principles apply to sockets, services, workers, event loops, I/O libraries, and network protocols; exact API details depend on the operating system and transport.

After this lesson, learners can distinguish TCP streams from UDP datagrams, explain partial reads/writes, build correct send/receive loops, handle framing, EOF, and errors, manage buffer lifetimes, apply non-blocking I/O and backpressure, and understand limitations when using TLS or asynchronous operations.

## 2. Buffer Layers in the Network Path

Data typically passes through multiple layers before reaching the application on the other end:

1. Buffers created and managed by the sending application.
2. Library or runtime buffers, if the API performs buffering.
3. Socket send buffer in the kernel.
4. Network stack and network device queues.
5. The network carrying the data.
6. Kernel receive buffer on the peer side.
7. Receiving runtime/library buffers.
8. Buffers managed by the receiving application.

~~~mermaid
flowchart LR
    A["Sending application<br/>send buffer"]
    B["Runtime / library"]
    C["Socket send buffer"]
    D["Network stack / NIC"]
    E["Network"]
    F["Socket receive buffer"]
    G["Runtime / library"]
    H["Receiving application<br/>receive buffer"]
    A --> B --> C --> D --> E --> F --> G --> H
~~~

Each layer has its own capacity and rules. One send call may simply copy data from the application buffer to the kernel; the kernel continues processing asynchronously after the call returns. On the receiving side, data may have arrived at the kernel, yet the application has not been scheduled to read it.

Therefore, distinguish **application handed data to the socket**, **transport transmitted the data**, **peer received at the transport layer**, and **peer application processed the data**. These are distinct milestones.

## 3. TCP Is a Byte Stream, Not a Message Protocol

TCP provides an ordered byte stream between both ends of a connection. It does not preserve boundaries between the sender's `send` calls or the receiver's `recv` calls.

For example, an application sends twice:

~~~text
send("HELLO")
send("WORLD")
~~~

The receiver may receive:

- One read returning `HELLOWORLD`.
- Two reads returning `HELLO` and `WORLD` respectively.
- One read returning `HEL`, the next returning `LOWOR`, and then `LD`.

All of these conform to TCP stream semantics. TCP guarantees byte order in the stream, not that each send corresponds to one read.

~~~mermaid
flowchart TD
    A["Sender: HELLO"]
    B["Sender: WORLD"]
    C["TCP byte stream: HELLOWORLD"]
    D["Receiver read 1: HEL"]
    E["Receiver read 2: LOWOR"]
    F["Receiver read 3: LD"]
    A --> C
    B --> C
    C --> D --> E --> F
~~~

The application must define **message framing** itself to know where one message starts and ends.

## 4. UDP Datagrams Have Message Boundaries

UDP sends discrete datagrams independently. One receive typically returns one datagram, rather than coalescing bytes from multiple datagrams into a stream like TCP. Datagrams can be lost, duplicated, or arrive out of order; UDP does not natively provide retransmission and reordering like TCP.

Key differences:

| Property | TCP | UDP |
| --- | --- | --- |
| Data model | Byte stream | Datagram/message |
| Send call boundaries | Not preserved on the receiving side | Preserved per datagram |
| Ordering | Ordered bytes within a connection | No guaranteed datagram order |
| Data loss | TCP handles retransmission within the connection | Application/higher protocol handles itself if needed |
| Partial read | Can read fewer bytes than requested; stream continues | Receive buffer too small may truncate datagram or report truncation |
| Termination | FIN/EOF in one stream direction | No stream EOF; empty datagrams are valid |

With UDP, the receive buffer must be large enough for the datagram sizes the application accepts. If the buffer is too small, the remainder of the datagram may be discarded and the API may provide a truncation flag depending on the platform.

## 5. Partial Write: Not All Data Sent Yet

A `send` or `write` call on a socket may return the number of bytes accepted, which is smaller than the number of bytes the program requested to send.

For example, a buffer has 12,000 bytes, but the first call only sends 4,000 bytes. The program must continue from offset 4,000; it must not resend from the beginning if it wants to avoid duplicating data.

~~~text
offset = 0

while offset < data.length:
    n = send(socket, data[offset:])

    if n > 0:
        offset += n
    if n is a transient error:
        wait until socket is writable and retry
    if n is an unrecoverable error:
        handle error and terminate
~~~

This is pseudocode. Real APIs may return exceptions, error codes, or specific statuses. If a call is interrupted by a signal, some APIs report `EINTR`; if a non-blocking socket cannot send further yet, there is usually a status equivalent to `EAGAIN`/`EWOULDBLOCK`.

### 5.1. Do Not Resend the Entire Buffer After a Partial Write

Suppose the first call sends 4 KB out of 10 KB. If the program resends all 10 KB, the peer can receive the first 4 KB twice. With TCP, the already-accepted bytes remain in the stream; resending from the start adds new bytes rather than overwriting old bytes.

Therefore, maintain an offset or segment queue to track exactly which portion has been accepted by the API.

### 5.2. Send Succeeding Does Not Mean the Peer Processed It

When `send` returns a positive byte count, that typically only confirms a certain number of bytes were accepted at the local socket layer per API semantics. It does not prove the peer read, parsed, committed, or processed the data.

Even a TCP acknowledgment is a transport-layer confirmation, not a business-level confirmation from the peer application. If you need to know the peer processed it, the application protocol must have its own response/acknowledgment.

## 6. Partial Read: Not Enough Data Received Yet for the Application

A `recv` call on TCP typically returns whatever bytes are currently available without exceeding the buffer capacity. It does not wait until a full message arrives unless an API or helper is explicitly built to do so.

For example, an application needs to read an 8-byte header, but the first read receives only 3 bytes. Keep those 3 bytes, read the remaining 5 bytes, and only then parse the header.

~~~text
received = 0
while received < required:
    n = recv(socket, buffer[received:required])

    if n > 0:
        received += n
    if n == 0:
        handle EOF / peer closed send direction
    if transient error:
        wait until readable and retry
    if other error:
        handle error
~~~

With non-blocking sockets, `recv` can report that no data is available instead of waiting. With blocking sockets, the call can still return fewer bytes than requested if data is already available or the connection state changes.

### 6.1. Reading Exactly N Bytes Is an Application-Layer Helper

A helper like `read_exactly(N)` is typically a loop over multiple reads. The function must explicitly define behavior when EOF occurs before receiving all N bytes: return a truncated-message error, return the number of bytes received, or provide a partial result.

Do not parse a structure requiring N bytes when only part of the buffer has arrived. Check length before reading fields and retain unconsumed data for the next message.

## 7. EOF and Closing a TCP Connection

With TCP, when the peer closes its send direction in an orderly manner, the receiving side can read all previously sent data and then observe an EOF result. In many stream socket APIs, `recv` returning 0 indicates no more bytes remain and the peer has closed its send direction.

TCP supports **half-close**: one side can stop sending while continuing to receive. Therefore, EOF on the receive side does not necessarily mean the bidirectional socket is completely unusable.

Distinguish:

- **EOF on a TCP stream:** the peer orderly closed its send direction.
- **Connection reset/error:** the connection terminated abnormally or cannot continue.
- **Empty UDP datagram:** a datagram with a 0-byte payload; not EOF.

Applications must rely on the socket type and API. Never treat every 0-byte receive result across all transports as having the same meaning.

## 8. Message Framing: Determining Message Boundaries

Because TCP only provides a byte stream, the application layer needs framing rules. Common approaches:

| Framing Approach | How It Works | Notes |
| --- | --- | --- |
| Fixed-size | Every message has a fixed length. | Simple, but can waste space or be hard to extend. |
| Delimiter-based | Terminated by a delimiter character/byte sequence. | Must escape the delimiter if it can appear in the payload. |
| Length-prefixed | Header contains the payload length. | Must validate length, overflow, and memory limits. |
| Self-describing format | Structured format with its own termination rules. | Parser still must handle partially arriving data. |
| Connection-per-message | Each connection carries only one message per contract. | Higher connection/handshake cost and still needs clear close rules. |

### 8.1. Length-Prefixed Framing

A protocol can send a 4-byte header representing the payload length, followed by that exact number of payload bytes:

~~~text
+----------------------+----------------------+
| length: 4 bytes      | payload: length bytes|
+----------------------+----------------------+
~~~

The receiver performs:

1. Read the full 4-byte header.
2. Parse length according to the byte order specified by the protocol.
3. Verify length does not exceed allowed limits.
4. Read the full `length` bytes of payload.
5. Parse the message and continue with any remaining bytes in the buffer.

If the declared length is too large, do not immediately allocate a huge buffer. Bound sizes, check for overflow, validate message types, and enforce timeouts to defend against peers sending a header and then holding the connection open indefinitely.

### 8.2. Delimiter-Based Framing

With line-delimited protocols, the receiver can accumulate bytes until encountering a newline. However, a single `recv` might contain half a line, multiple lines, or a newline in the middle of the buffer. The parser must retain bytes after the delimiter to process the next message.

If payloads can contain the delimiter, the protocol must define unambiguous escaping, quoting, or encoding.

## 9. Application-Layer Fragmentation and Coalescing

With TCP, a single message may be split across multiple receives (fragmentation from the application's perspective), and multiple messages may arrive within the same receive (coalescing).

~~~mermaid
flowchart TD
    A["Message A"]
    B["Message B"]
    C["TCP stream: bytes A followed by bytes B"]
    D["recv #1: incomplete start of A"]
    E["recv #2: rest of A + start of B"]
    F["recv #3: rest of B"]
    G["Framing parser"]
    H["Complete Message A"]
    I["Complete Message B"]
    A --> C
    B --> C
    C --> D
    C --> E
    C --> F
    D --> G
    E --> G
    F --> G
    G --> H
    G --> I
~~~

The parser needs an accumulation buffer or state machine. After extracting one complete message, it must keep all leftover bytes belonging to subsequent messages.

Never assume one network packet corresponds to one application message. Segmentation, retransmission, buffering, and coalescing can all alter boundaries.

## 10. Accumulation Buffers and Parser State Machines

A stream receiver typically maintains:

- A buffer holding received but unconsumed bytes.
- Current read position.
- Parser state: waiting for header, waiting for payload, or message ready.
- Current message length and permitted limits.
- Connection state and deadlines.

~~~text
on_bytes_received(bytes):
    append bytes to input_buffer

    while parser has enough data for next step:
        if no complete header yet:
            if not enough bytes for header:
                return
            parse and validate length

        if not enough bytes for payload:
            return

        extract one complete message
        dispatch message to processing layer
        discard consumed bytes from buffer
~~~

Under heavy load, continuously deleting/shifting bytes at the front of a buffer can be expensive. You can use read/write indices, ring buffers, segmented buffers, or slice/reference-counted buffers to reduce copies. However, manage lifetimes carefully and avoid pinning an entire large buffer simply because one small slice is still referenced.

## 11. Non-Blocking I/O and Not-Ready States

With a non-blocking socket, `send`/`recv` calls do not wait indefinitely when progress cannot be made right now. They can:

- Send/receive a partial number of bytes.
- Report unable to progress right now (`EAGAIN`/`EWOULDBLOCK` or equivalent status).
- Be interrupted (`EINTR`) and require handling per the API.
- Return a connection error or other error.

Applications typically combine non-blocking sockets with readiness notifications such as `select`, `poll`, `epoll`, `kqueue`, or completion-based I/O depending on the platform.

### 11.1. Readiness Does Not Mean Completion

A socket reporting writable usually only means it is currently capable of sending at least some data without blocking. It does not guarantee an entire large buffer can be sent in one call.

A socket reporting readable may have some bytes, an EOF, or an error state that needs to be read/checked. It does not guarantee an entire application message is ready.

### 11.2. Edge-Triggered Mode and Draining Until EAGAIN

With some edge-triggered readiness mechanisms, the application typically must read or write repeatedly until the API reports it can no longer make progress. If it reads only partially and returns to waiting for a new event, it can miss the chance to process data still sitting in the kernel buffer depending on notification semantics.

Conceptual pattern:

~~~text
on_readable:
    loop:
        n = recv(socket, buffer)
        if n > 0:
            feed_parser(buffer[0:n])
            continue
        if n == 0:
            handle EOF
            stop
        if would_block:
            stop loop and wait for next event
        if other error:
            handle error
            stop
~~~

With completion-based I/O, the rules differ: the application submits an operation and handles the completion record; do not mechanically apply readiness loops to completion models.

## 12. Send Buffers and Queues for Unsent Data

A connection can have multiple messages to send. Instead of calling `send` directly from multiple places, applications typically put data into an outbound queue managed by a single writer or event loop.

Each queue entry can store:

- Buffer or list of segments.
- Offset of bytes already sent.
- Total length.
- Message metadata/correlation ID.
- Deadline or cancellation policy.
- Rule for releasing the buffer after sending completes.

~~~mermaid
flowchart LR
    A["Producer A"]
    B["Producer B"]
    C["Outbound queue"]
    D["Single writer"]
    E["Socket send"]
    A --> C
    B --> C
    C --> D --> E
~~~

The single-writer pattern prevents concurrent producers from interleaving bytes of application frames. If multiple threads call `send` directly on the same stream, byte ordering can reflect call interleaving; do not rely on a single `send` call as an atomic message boundary.

## 13. Buffer Ownership and Lifetime

When an asynchronous send API is called, it may continue referencing the buffer after the submit function returns. If the application mutates or frees the buffer too early, the sent data can be altered, corrupted, or access invalid memory.

Know the contract clearly:

- Does the API copy data immediately on call or hold a reference?
- When is the buffer allowed to be reused?
- Which completion/cancellation notification confirms it is no longer accessed?
- If the operation is cancelled, might the OS or device still be using the buffer?
- Can multiple operations reference the same buffer simultaneously?

With synchronous send-style APIs, after the call returns, the application can typically reuse the portion of bytes accepted by the API per the API contract; the unsent portion remains the application's responsibility. With async I/O, wait for the completion milestone or ownership rule specified in the documentation.

### 13.1. Zero-Copy Does Not Mean No Lifetime Management

Zero-copy or scatter/gather can avoid some copies, but it usually makes buffer ownership even more critical. Buffers must stay valid and unmodified while the kernel/runtime is using them. Follow completion semantics strictly.

## 14. Scatter/Gather I/O and Partial Progress

Some APIs allow sending multiple memory regions in a single operation (`writev`/`sendmsg` or equivalent), reducing call count and avoiding buffer concatenation. Yet the operation can still send only a fraction of the total data.

For example, given three segments:

~~~text
segment 1: header (4 bytes)
segment 2: metadata (12 bytes)
segment 3: payload (4096 bytes)
~~~

If the API reports 10 bytes sent, that means the 4 bytes of header and the first 6 bytes of metadata were accepted. The next call must start at offset 6 of the metadata segment, without resending the header.

Therefore, the queue needs to represent progress over a list of segments: drop completely sent segments and update the offset of the first incomplete segment.

## 15. Backpressure: When the Sender Is Faster Than the Receiver

**Backpressure** is the mechanism of slowing down or throttling a producer when a consumer cannot keep up. If the producer keeps generating data while the socket send buffer or outbound queue is full, memory can grow without bound.

A system needs to define:

- Maximum capacity of the outbound queue.
- Threshold to begin pausing the producer.
- Condition to resume when the queue drains.
- Policy when the queue is full: block, reject, drop, shed load, or persist elsewhere.
- Deadlines and cancellation for queued messages.

~~~mermaid
flowchart TD
    A["Producer generates data"]
    B["Outbound queue"]
    C{"Queue exceeds high-water mark?"}
    D["Pause / throttle producer"]
    E["Writer sends data"]
    F{"Queue drops to low-water mark?"}
    G["Resume producer"]
    A --> B --> C
    C -->|"Yes"| D
    C -->|"No"| E
    D --> E
    E --> F
    F -->|"Yes"| G
    F -->|"Not yet"| E
    G --> A
~~~

High-water and low-water marks create hysteresis, avoiding rapid pause/resume oscillation around a single threshold. Queues should have practical limits based on byte count, not only message count, because message sizes can vary widely.

## 16. TCP Flow Control and Congestion Control

Two mechanisms often confused:

- **Flow control:** regulates how much data the sender may transmit to the receiver based on the receiver's capacity/buffers, typically expressed via the receive window.
- **Congestion control:** regulates sending rate to avoid overloading the network path, based on congestion signals and transport algorithms.

Both can make the sending rate lower than the rate at which the application generates data. However, they do not replace application-layer backpressure: in-process queues can still grow unboundedly if producers are not throttled.

Applications must monitor queued data volume, queue wait times, drain rate, and connection state rather than assuming TCP will automatically solve all memory issues.

## 17. Error Handling, Retries, and Partial Progress

When a send/receive fails, you need to know how many bytes were processed:

- If a partial write is followed by a connection error, part of the data may have been sent; you cannot assume the peer received nothing.
- If a partial read is followed by a connection reset, the application may hold an incomplete partial message.
- If a timeout occurs during sending, you cannot arbitrarily resend the entire message on the same stream without knowing the offset and protocol state.
- If the connection closes, the remainder usually must be handled per reconnect/protocol policy.

### 17.1. Do Not Blindly Retry Messages

If part of a frame was sent and then the connection drops, the peer may have received the frame's prefix. On the old TCP connection, the stream cannot resume after connection loss. Upon reconnecting, resending the message could create a duplicate operation if the peer already processed the full message before the response was lost.

Application protocols should include message IDs, sequence numbers, or idempotency keys if operations have side effects and require safe retries.

### 17.2. Bounded Send-All Helpers

A `send_all`-style helper typically loops until the entire buffer is accepted or an error occurs. If an error occurs after sending a portion, the helper can report the error, yet it cannot deduce how many bytes the peer processed at the application layer. Callers still need a policy for uncertain states.

## 18. TLS Adds Another Layer of Buffering and Framing

When using TLS, application data is packaged into TLS records before traversing TCP. One plaintext write can produce one or more records; one read from a TLS API can return less plaintext than the application requested.

TLS APIs can also require multiple internal steps: a read operation may need the socket to be readable or writable depending on handshakes, renegotiation/key updates, and library protocol state. Some APIs report statuses equivalent to `WANT_READ`/`WANT_WRITE`.

Do not assume:

- One plaintext write corresponds to one TCP segment.
- One TLS read corresponds to one complete record.
- Data handed to the TLS library means the peer received it.
- Raw socket I/O can be freely mixed with TLS API calls on the same stream.

Applications should consistently use the TLS abstraction and adhere to the library's buffer/ownership states.

## 19. Cancellation and Timeouts During Send/Receive

A task may be cancelled while the outbound queue still holds data or while waiting to read a complete message. Determine:

- Is unsent data removed from the queue?
- Can already-sent parts continue on the connection?
- If a frame was partially sent, can the rest be dropped while keeping the connection alive?
- Is the buffer still being used by an async API?
- How does a reader accumulating an incomplete message reset its parser?

With TCP, if you cancel mid-frame and drop the remaining bytes, the peer will interpret bytes of the next message as the missing payload of the previous frame. Typically you must finish the frame, use a protocol with explicit cancellation framing, or close the connection to discard the desynchronized stream.

A caller timeout also does not automatically stop the OS I/O operation. Propagate cancellation to supporting APIs and wait for completion/cancellation per the contract before freeing buffers.

## 20. Multiple Readers/Writers on the Same Socket

Multiple tasks may want to read from or write to the same socket simultaneously. A clear ownership policy is needed:

- A single reader owns the stream and distributes parsed messages to consumers.
- A single writer serializes frames into an outbound queue.
- If multiple readers are allowed, define how bytes/messages are partitioned and avoid two readers consuming parts of the same header.
- If multiple writers are allowed, ensure frames do not interleave; use locks or a serialization queue.

A TCP stream does not provide message isolation among multiple producers. If two producers send headers and payloads across multiple calls, bytes can interleave depending on execution scheduling. The single-writer pattern is usually simpler for preserving framing and protocol order.

## 21. Diagnosing Buffer and Partial I/O Issues

When an application hangs, loses data, or grows queues, monitor:

| Metric | Question |
| --- | --- |
| Bytes requested / bytes transferred | How much progress is each call actually making? |
| Send offset / receive offset | How many unprocessed bytes remain in the buffer? |
| Socket send/receive queue | How much data is the kernel holding? |
| Application queue bytes | How much faster is the producer generating than the writer? |
| Partial read/write count | How frequent is partial progress? |
| EAGAIN/EWOULDBLOCK count | How often is the socket not ready? |
| Queue wait / drain rate | Where is backpressure occurring? |
| Frame parse errors | Are headers missing, lengths invalid, or messages truncated? |
| EOF/reset/timeout | How did the connection terminate? |
| Buffer lifetime/completion | Are buffers mutated or released too early? |

### 21.1. Symptoms and Investigation Directions

- **Messages glued together:** the parser assumes one `recv` equals one message.
- **Messages split apart:** the parser does not accumulate bytes across multiple reads.
- **Duplicated data:** the sender resends the entire buffer after a partial write.
- **Corrupted/misaligned frames:** multiple writers send concurrently or cancellation aborts mid-frame.
- **Memory growth over time:** unbounded outbound/inbound queues or a slow consumer.
- **High CPU when socket is not ready:** busy-spin loops instead of waiting for readiness.
- **Trailing data lost:** the application closes the socket without draining the outbound queue per policy.
- **Buffer corruption in async I/O:** the application reuses buffers before completion.
- **UDP messages missing tails:** small receive buffers causing datagram truncation.

## 22. Common Misconceptions

**“One send always sends the entire buffer.”** No. The API may accept only a subset of bytes.

**“One recv returns exactly one message.”** Not with TCP. TCP is a byte stream and does not preserve send call boundaries.

**“Send succeeding means the peer processed it.”** No. It usually only confirms data was accepted at the local layer.

**“TCP packet boundaries are message boundaries.”** No. Segments and read calls are not application boundaries.

**“UDP is also a stream, so you can read the remainder next.”** No. UDP preserves datagram boundaries; an undersized buffer can truncate the datagram.

**“recv returning 0 is always EOF.”** No. On TCP streams, 0 usually signals EOF; UDP can have zero-length payload datagrams.

**“Socket writable means the entire queue can be sent.”** No. Only a partial amount may be sendable; track offsets and wait for the next opportunity.

**“If kernel buffers fill up, the application doesn't need to do anything.”** No. The application still needs backpressure and queue limits to prevent memory growth.

**“To cancel mid-frame, just drop the remaining bytes.”** No. The peer can lose framing synchronization; you may have to finish the frame or close the connection.

**“Once async send returns, the buffer can be modified.”** Not necessarily. Follow the API's ownership/completion contract.

## 23. Self-Check Scenarios

**Scenario A — Partial write.** An application wants to send 10 KB, and `send` returns 4 KB. Where should the next call send from? **From offset 4 KB**, sending only the remaining portion.

**Scenario B — TCP framing.** A sender calls `send` twice for two messages. Can the receiver get both in a single `recv`? **Yes.** TCP does not preserve message boundaries.

**Scenario C — Partial read.** An application needs an 8-byte header, but `recv` has returned only 3 bytes so far. Should it parse the header? **No.** Accumulate all 8 bytes before parsing.

**Scenario D — EOF.** TCP `recv` returns 0 after all data has been read. What does this typically indicate? **The peer orderly closed its send direction.**

**Scenario E — UDP.** A 2 KB datagram is received using a 1 KB buffer. What can happen? **The datagram can be truncated; the remainder cannot be read in a subsequent `recv` call of the same datagram.**

**Scenario F — Non-blocking.** A socket is writable, yet `send` accepts only 512 bytes out of an 8 KB buffer. Is this valid? **Yes.** Readiness does not guarantee the entire buffer can be sent.

**Scenario G — Backpressure.** A producer generates 50 MB/s while the writer sends only 10 MB/s. If the queue is unbounded, what happens? **Pending memory can grow continuously; throttle, bound queues, or shed load.**

**Scenario H — Concurrent writers.** Two producers send headers and payloads over the same TCP socket without serialization. What is the risk? **Frames can interleave bytes, causing the peer to misparse the protocol.**

**Scenario I — Cancel mid-frame.** A sender sent a header and part of the payload, then cancelled the rest. Why might it have to close the connection? **The peer is waiting for the missing payload and would interpret subsequent bytes as the continuation of the old frame.**

**Scenario J — Send success.** `send` returns the full requested byte count. Can you conclude the server committed the business operation? **No.** Application-layer acknowledgment or status lookup is required.

## 24. Core Takeaways

With TCP, `send` and `recv` operate on a **byte stream**: one send may be received across multiple reads, and multiple sends may be received in a single read. Partial writes require tracking offsets to send only the remaining portion; partial reads require accumulating data and a framing parser to construct complete messages. With UDP, each receive corresponds to a datagram, and an undersized buffer can truncate the datagram.

Manage buffer ownership/lifetimes, distinguish readiness from completion, bound queues, and apply backpressure when producers outpace consumers. Send succeeding does not prove the peer processed data; timeouts or mid-frame cancellation can leave protocol state undefined. Design readers/writers, framing, retries, and cleanup according to transport and API semantics. These principles apply to program and software runtimes in general, independent of any programming language.
