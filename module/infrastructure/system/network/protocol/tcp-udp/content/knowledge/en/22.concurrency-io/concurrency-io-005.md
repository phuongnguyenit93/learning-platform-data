# Per-Connection Read/Write Buffers and Partial I/O Management

## Lesson Objectives

After this lesson, you will be able to:

- Explain why a single read or write on TCP may process only part of the data.
- Organize a dedicated read buffer, write queue, and protocol state for each connection.
- Use `ByteBuffer` in the proper read/write mode and handle incomplete frames.
- Manage partial reads and partial writes in Java NIO without dropping or duplicating bytes.
- Enable `OP_WRITE` only when outbound data is pending and handle backpressure via queue limits.
- Distinguish TCP stream buffering from UDP datagram boundaries.
- Diagnose I/O bottlenecks, buffer overflow, and slow connections using metrics, `ss`, and Wireshark.

## 1. Why is partial I/O management needed?

TCP provides a continuous byte stream. Writing an 8 KB frame in an application does not mean the kernel will emit a single segment, and calling `read()` once on the receiving side does not mean all 8 KB will be returned. Data may be split across multiple reads, or multiple application writes may be coalesced into a single read.

With blocking sockets, a read operation usually waits until at least some data is available or EOF/an error occurs. A single `InputStream.read(byte[])` call can still return fewer bytes than the array length. If the application needs to read a complete header or payload, it must loop or use a helper like `DataInputStream.readFully()`.

With non-blocking `SocketChannel`, `read()` and `write()` can return `0` when no progress can be made at the moment. The application must preserve buffer state and continue when the selector reports the appropriate event. Ignoring partial I/O can cause the application to lose bytes, send duplicate bytes, misparse frames, or busy-spin the event loop.

Foundational principles:

- Each TCP connection maintains its own read/write state.
- Bytes read from a channel must be retained until the parser consumes or hands them off successfully.
- Bytes not yet written must remain in a write queue to be sent later.
- Never assume one `read()` or `write()` corresponds to one message or one packet.
- All buffers and queues need size limits so backpressure can propagate back to where data is produced.

## 2. Per-connection I/O state

A server handling multiple TCP clients typically maintains a state object for each connection. At a minimum, this state needs:

| Component | Role |
|---|---|
| Socket/channel | TCP endpoint belonging to that specific client. |
| Read buffer | Stores newly received bytes and incomplete frame fragments. |
| Write queue | Holds buffers needing transmission that have not been fully written. |
| Decoder/parser state | Tracks headers, payloads, and framing currently being parsed. |
| Queue byte count | Measures pending outbound data to enforce limits. |
| Connection state | EOF, closing, timeout, error, and selector registration state. |

~~~mermaid
flowchart TD
    A[Event loop / Selector] --> B[Connection A]
    A --> C[Connection B]
    A --> D[Connection C]
    B --> B1[Read buffer A]
    B --> B2[Write queue A]
    B --> B3[Parser state A]
    C --> C1[Read buffer B]
    C --> C2[Write queue B]
    C --> C3[Parser state B]
    D --> D1[Read buffer C]
    D --> D2[Write queue C]
    D --> D3[Parser state C]
~~~

Do not share a mutable `ByteBuffer` across multiple connections. If two clients write into or read from the same buffer, data can get mixed and `position`/`limit` updates will conflict. Shared buffers are only appropriate with explicit synchronization and ownership design; normally each connection owns its own buffers.

## 3. Lifecycle of a `ByteBuffer`

`ByteBuffer` has `capacity`, `position`, and `limit`:

- When **writing into the buffer**, data is placed at `position`, then `position` advances.
- `flip()` switches the buffer from write mode to read mode: `limit` takes the current `position` value and `position` resets to 0.
- When **reading from the buffer**, `position` advances up to `limit`.
- `compact()` preserves unread bytes, shifts them to the front of the buffer, and switches back to write mode for appending.
- `clear()` sets `position` to 0 and `limit` to `capacity`; it does not erase old bytes, only allows overwriting.

~~~mermaid
flowchart LR
    A[Buffer in write mode] --> B[Channel reads bytes into buffer]
    B --> C[flip]
    C --> D[Parser reads available bytes]
    D --> E{Incomplete frame remaining?}
    E -->|Yes| F[compact preserves remaining bytes]
    E -->|No| G[clear or compact]
    F --> B
    G --> B
~~~

Basic operation example:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

// Assume the channel wrote some bytes into the buffer.
int count = channel.read(buffer);

buffer.flip();
while (buffer.hasRemaining()) {
    byte value = buffer.get();
    // Feed byte into parser or handle per protocol.
}

buffer.clear();
~~~

The snippet illustrates the case where the parser consumes all data. If part of an incomplete frame remains, never call `clear()` because it discards those bytes; retain them using `compact()` or an equivalent storage mechanism.

## 4. Reading TCP and retaining incomplete frames

Suppose the application protocol uses a 4-byte big-endian length-prefix header followed by the payload. A single read might receive only:

- the first 2 bytes of the header;
- the full header with only part of the payload;
- multiple complete frames at once;
- one complete frame plus part of the next frame.

The parser must handle all four cases. Never assume `readBuffer` holds exactly one frame.

The example below uses a 64 KiB read buffer and a 60 KiB frame limit so any valid frame fits completely inside the buffer. Protocols needing larger frames must use a bounded growable buffer or a streaming parser processing payload chunks.

~~~java
static final int READ_BUFFER_SIZE = 64 * 1024;
static final int MAX_FRAME_SIZE = 60 * 1024;

static void onReadable(Connection connection) throws IOException {
    ByteBuffer input = connection.readBuffer;
    int byteBudget = 256 * 1024; // Limit work per event turn.

    while (byteBudget > 0) {
        int count = connection.channel.read(input);

        if (count == -1) {
            handlePeerEof(connection);
            return;
        }
        if (count == 0) {
            break; // Non-blocking channel currently has no more bytes.
        }

        byteBudget -= count;
        input.flip();

        while (input.remaining() >= Integer.BYTES) {
            input.mark();
            int length = input.getInt();

            if (length < 0 || length > MAX_FRAME_SIZE) {
                throw new IOException("Invalid frame length: " + length);
            }

            if (input.remaining() < length) {
                input.reset(); // Keep the header to re-parse after the next read.
                break;
            }

            byte[] payload = new byte[length];
            input.get(payload);
            handleFrame(connection, payload);
        }

        input.compact(); // Retain incomplete header/payload bytes.
        if (!input.hasRemaining()) {
            throw new IOException("Read buffer full; frame limit or parser is inconsistent");
        }
    }
}
~~~

`Connection`, `handlePeerEof()`, and `handleFrame()` are application-defined components. The example focuses on buffer state and parsing rather than a complete server. In real implementations, `handleFrame()` should have time and resource bounds; if business logic is heavy, offload work to a bounded-queue worker rather than holding the event loop too long.

When EOF occurs, the application needs to check whether the parser still holds bytes of an incomplete frame. EOF mid-header or mid-payload indicates a truncated frame; EOF right at a frame boundary can be a valid stream termination under the protocol. TCP does not know message boundaries by itself.

## 5. Partial writes and the write queue

With `SocketChannel.write(buffer)`, the channel writes at most the number of bytes it can currently accept. After the call, the buffer's `position` advances by the number of bytes written. If `buffer.hasRemaining()` is still true, the remainder must be kept and sent on the next writable event.

Never recreate the buffer from the beginning after a partial write, as bytes already written would be sent twice. Nor should you discard the buffer before it is fully written, as the remainder would be lost.

A connection commonly uses a `Deque<ByteBuffer>` as a write queue. Each buffer represents an encoded chunk conforming to application framing:

~~~java
static void enqueue(Connection connection, byte[] payload) {
    ByteBuffer frame = ByteBuffer.allocate(Integer.BYTES + payload.length);
    frame.putInt(payload.length);
    frame.put(payload);
    frame.flip();

    connection.writeQueue.addLast(frame);
    connection.queuedBytes += frame.remaining();
    enableWriteInterest(connection); // Add OP_WRITE to the key.
}

static void onWritable(Connection connection) throws IOException {
    int byteBudget = 256 * 1024;

    while (!connection.writeQueue.isEmpty() && byteBudget > 0) {
        ByteBuffer head = connection.writeQueue.peekFirst();
        int written = connection.channel.write(head);

        if (written == 0) {
            break; // Socket not accepting more data yet; wait for next OP_WRITE.
        }

        connection.queuedBytes -= written;
        byteBudget -= written;

        if (!head.hasRemaining()) {
            connection.writeQueue.removeFirst();
        }
    }

    if (connection.writeQueue.isEmpty()) {
        disableWriteInterest(connection); // Remove OP_WRITE when no data remains.
    }
}
~~~

This is Java NIO-style pseudocode; `Connection` and the interest-ops helper functions depend on server structure. The queue must retain buffers in exact protocol order. If multiple workers generate responses concurrently, there must be explicit synchronization and ordering rules before inserting buffers into the queue.

### Why enable `OP_WRITE` only when data is present?

A TCP socket is writable most of the time. If `OP_WRITE` remains registered continuously while the write queue is empty, the selector can keep firing writable events and make the event loop burn CPU without doing useful work.

Practical rule:

1. When the write queue transitions from empty to having data, enable `OP_WRITE`.
2. Write until the queue is empty, the channel returns 0, or the event turn's byte budget is reached.
3. If the queue is empty, disable `OP_WRITE`.
4. If unsent bytes remain, keep `OP_WRITE` to continue later.

## 6. Queue limits and backpressure

An unbounded write queue can grow endlessly if the application produces responses faster than the network or client consumes data. One slow client can then hold large amounts of memory and affect other clients.

Set a **high watermark** and **low watermark** for pending outbound bytes:

- When `queuedBytes` exceeds the high watermark, pause reading more from the client or slow down response production.
- When the queue drops below the low watermark, allow reading/accepting work again.
- Set a higher hard limit to close or reject the connection if the client keeps accumulating backlog beyond the limit.

~~~mermaid
flowchart TD
    A[Write queue grows] --> B{Exceeds high watermark?}
    B -->|No| C[Continue reading and processing]
    B -->|Yes| D[Pause OP_READ / reduce production]
    D --> E[Socket drains data gradually]
    E --> F{Queue below low watermark?}
    F -->|No| E
    F -->|Yes| G[Allow OP_READ / resume production]
    G --> C
~~~

For example, a server might set a 1 MiB high watermark, 256 KiB low watermark, and 4 MiB hard limit per connection. These numbers are illustrative only; real values must reflect connection counts, frame sizes, memory, throughput, and latency requirements.

Backpressure should propagate back to where data is produced. If only `OP_READ` is paused while another worker keeps pushing responses into the queue unboundedly, the memory problem remains. Work queues between the event loop and workers also need bounds; when full, the application must wait, reject, shed load, or drop data according to an explicit policy.

## 7. Buffer ownership and concurrency

`ByteBuffer` has mutable state (`position`, `limit`, `mark`). Do not let multiple threads mutate the same buffer without synchronization. A simple model for an NIO server is:

- The event loop owns the channel, read buffer, write queue, and selector key.
- Workers receive a detached copy of data from the read buffer, run business logic, and produce responses.
- Workers submit enqueue commands back to the event loop via a thread-safe queue.
- The event loop mutates the write queue and calls `selector.wakeup()` to process commands promptly.

~~~mermaid
sequenceDiagram
    participant E as Event loop
    participant W as Worker
    participant Q as Task queue
    E->>E: Read and parse frame
    E->>W: Hand off detached payload
    W->>W: Process business logic
    W->>Q: Enqueue response command
    W->>E: selector.wakeup()
    E->>Q: Poll command
    E->>E: Append ByteBuffer to write queue
    E->>E: Enable OP_WRITE and write when writable
~~~

If a worker holds a reference to memory backing the read buffer while the event loop continues calling `compact()` or overwriting it, the worker may read mutated data. Copy the payload, transfer ownership cleanly, or use a buffer pool with strict acquire/return rules.

Never hold locks while waiting on network I/O. Long-held locks can let one slow client block other workers or cause deadlocks between the event loop and workers.

## 8. Fairness across connections and per-turn work budgets

A client might send data continuously or generate large responses. If the event loop processes all data for that client in one turn, other clients may wait long even when they are already ready.

Set a byte budget or frame budget per processing turn:

- Read up to a bounded number of bytes before returning to the selector.
- Process up to a bounded number of frames before serving other keys.
- Write up to a bounded number of bytes during a writable turn.
- Use bounded work queues and fair scheduling across connections.

Budgets do not replace backpressure. They only distribute CPU time; if queues keep growing, you must slow down or reject work.

## 9. UDP: datagram buffering, not byte-stream reassembly

UDP has different semantics from TCP. Each UDP receive corresponds to one datagram; datagram boundaries are preserved at the UDP layer. The application does not reassemble byte fragments across multiple reads like a TCP stream, yet it must allocate buffers large enough for datagrams per protocol limits.

With non-blocking `DatagramChannel`:

- `receive(buffer)` receives at most one datagram into the buffer and returns the sender's address; it can return `null` if no datagram is available.
- If the buffer is too small, excess payload of the datagram may be truncated; the truncated part is not returned in a subsequent `receive()` call.
- `send(buffer, target)` sends one datagram to the destination; in non-blocking mode, if it cannot be sent immediately, it can return 0. The application must retain the whole datagram to retry according to policy.
- Never concatenate multiple datagrams into one buffer and treat them like a TCP stream; each datagram has its own header and boundary.

Example receiving one datagram:

~~~java
ByteBuffer datagram = ByteBuffer.allocate(2048);
SocketAddress sender = datagramChannel.receive(datagram);

if (sender != null) {
    datagram.flip();
    byte[] payload = new byte[datagram.remaining()];
    datagram.get(payload);
    handleDatagram(sender, payload);
}
~~~

A 2,048-byte buffer is only appropriate if the application protocol caps datagrams at or below that size. Choose the size based on protocol and path MTU; avoid sending oversized IP datagrams because fragmentation increases the risk of losing the entire datagram. If truncated datagrams must be detected, design an application header with an explicit length or checksum and enforce size limits.

UDP lacks TCP-style receive-window backpressure. If the application receives too slowly, the kernel receive queue can fill and datagrams get dropped. Monitor socket drops, throttle senders via feedback, or drop stale data under real-time policies.

## 10. Closing connections and cleaning up state

When a TCP channel closes or an unrecoverable error occurs, clean up all associated state:

1. Cancel the `SelectionKey` so the selector stops firing events for the closed channel.
2. Close the channel and release resources.
3. Clear the read buffer, write queue, and parser state.
4. Decrement connection and memory usage counters.
5. Cancel or mark pending worker tasks so they do not enqueue responses onto a closed connection.
6. Log the close reason, endpoint, and processed byte/frame counts.

If the peer sends FIN, the channel may report EOF on the read side while the application can still send data on the remaining direction depending on half-close state and protocol. Do not close the entire socket immediately if the application still needs to send a final response. Conversely, if the protocol dictates full termination, close once the write queue is drained or the deadline expires.

## 11. Diagnosing partial I/O and buffer pressure

When latency rises, CPU spikes, or clients hang, collect per-connection metrics:

| Metric | What to look for |
|---|---|
| Bytes read/written | Actual throughput and which data direction stalled. |
| Partial write count | How often `write()` did not consume the full buffer. |
| Zero-byte read/write | How often channels make no immediate progress in non-blocking mode. |
| Read buffer occupancy | Whether the parser frequently holds incomplete frames or buffers stay nearly full. |
| Write queue bytes | Whether clients or network paths are slower than response generation. |
| Queue wait time | Whether workers or the event loop are backlogged. |
| Frame size and parse errors | Whether peers send oversized, malformed, or incomplete frames. |
| Connection close reason | EOF, timeout, reset, or application error. |

On Linux, inspect sockets and memory queues:

~~~bash
ss -tinm
ss -ltnp
~~~

Output depends on the kernel and iproute2 version. You can inspect TCP state, RTT, retransmissions, and socket memory; not every field appears on every machine.

In Wireshark, useful filters:

| Filter | Purpose |
|---|---|
| `tcp.stream == 0` | Isolate a single TCP connection. |
| `tcp.len > 0` | Show segments carrying payload. |
| `tcp.analysis.retransmission` | Find retransmissions detected by Wireshark. |
| `tcp.analysis.zero_window` | Find receivers advertising a zero receive window. |
| `tcp.flags.fin == 1 \|\| tcp.flags.reset == 1` | Track connection closes or resets. |

Packet captures cannot tell you exactly how many bytes a single Java `read()` call returned; the TCP stack may coalesce or split data differently from packet boundaries. Correlate captures with logs of bytes per read/write and application buffer/queue metrics.

### Isolation workflow

1. Confirm handshake and endpoints are correct.
2. Compare bytes/second at sender and receiver.
3. Check whether the read buffer is filling due to incomplete frames or a slow parser.
4. Check whether the write queue grows continuously, exceeds the high watermark, or fails to drain.
5. Verify `OP_READ`/`OP_WRITE` are toggled accurately with state.
6. Cross-check retransmissions, zero windows, RTT, and FIN/RST in captures.
7. Inspect worker queues, thread dumps, locks, and business processing times.

## 12. Common mistakes

- **"One TCP read receives exactly one message."** TCP is a byte stream; reads can return a fraction, multiple frames, or incomplete headers/payloads.
- **"You can clear the read buffer after every read."** If an incomplete frame remains, `clear()` loses bytes; compact or preserve the remainder.
- **"Partial write is an error."** It is a normal outcome; keep the buffer and continue from the current position.
- **"Resend the whole buffer after a partial write."** This can duplicate bytes already accepted by the channel; continue from the remaining position.
- **"Always register OP_WRITE."** Sockets are writable nearly continuously; enable only when the queue has data to avoid busy wakeups.
- **"A larger write queue is always safer."** Unbounded queues can exhaust memory and inflate latency; enforce high/low watermarks and hard limits.
- **"One ByteBuffer can be shared across all clients."** Mutable buffers have their own position/limit; each connection needs separate ownership and state.
- **"UDP also needs partial read reassembly like TCP."** UDP preserves datagram boundaries; undersized buffers truncate datagrams rather than leaving the rest for the next read.
- **"TCP ACK proves the application processed the data."** ACK confirms delivery at the transport layer; only an application response confirms business processing.

## Key takeaways

Because TCP is a byte stream, reads and writes can advance only partially. Every connection needs its own read buffer, write queue, and parser state. Use `flip()` to parse received bytes, `compact()` to preserve incomplete frame parts, and resume partial writes from the buffer's current position. In NIO, enable `OP_WRITE` only when outbound data is waiting; enforce queue limits, high/low watermarks, and byte budgets so backpressure and fairness work properly. Mutable buffers require clear ownership between the event loop and workers. UDP preserves datagram boundaries, so each receive processes one datagram; undersized buffers lose excess payload. Diagnose with per-connection metrics, socket state, and packet captures without inferring `read()` boundaries from TCP packet boundaries.
