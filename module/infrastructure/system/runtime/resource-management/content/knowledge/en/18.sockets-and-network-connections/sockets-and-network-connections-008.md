# Partial Reads/Writes and Buffer State Management

A TCP socket provides an ordered byte stream without preserving application message boundaries. A single read may return fewer bytes than requested even when the peer still has data; a single write may transmit only part of a buffer. Applications must preserve state for already-received bytes, incomplete frames, and unsent buffer positions to resume on subsequent I/O operations.

Assuming one read corresponds to one message or one write always sends the entire payload can cause misparsed frames, dropped bytes, duplicated bytes, or protocol corruption. With non-blocking I/O, code must also handle operations returning 0 when a socket is not currently ready. Buffers, outbound queues, timeouts, and socket lifecycles all need to be managed as bounded resources.

## 1. TCP Is a Byte Stream, Not a Message Queue

TCP guarantees an ordered stream of bytes within a connection, yet does not preserve the sender's write call boundaries. If a client calls write three times with three messages, the server may receive them in one read, multiple reads, or arbitrary byte groupings.

Example client sends:

~~~text
write("HELLO")
write("WORLD")
~~~

The server might receive:
- One read returning HELLOWORLD.
- Two reads returning HELLO and WORLD respectively.
- Multiple reads with chunks like HE, LLOWO, RLD.

All three outcomes are valid in TCP. Applications must define framing to know where a message begins and ends.

### 1.1. Do Not Equate Buffer Size with Message Size

Having an 8 KiB buffer only means the application can receive at most that many bytes in one read call. It does not mean the peer sends exactly 8 KiB per message.

A message can be smaller than the buffer, larger than the buffer, or split at any byte offset. Parsers must retain incomplete frame data and emit messages only when all components required by the protocol have arrived.

### 1.2. UDP Has Different Semantics

UDP preserves datagram boundaries at the socket layer, though datagrams may be lost, duplicated, or arrive out of order depending on protocol and environment. Partial read/write rules for TCP streams should not be applied mechanically to UDP. This lesson focuses on TCP sockets and stream-oriented channels.

## 2. Meaning of Read Return Values

Socket read APIs typically return the actual number of bytes received. Callers must use that exact value to identify the valid data region in the buffer.

### 2.1. InputStream.read

With InputStream:

- Positive value: number of bytes read.
- -1: EOF; the peer ended its output stream or the stream has no more data.
- 0: may occur in some implementations when requested length is 0; for positive lengths, the standard InputStream contract attempts to read at least one byte or return EOF.

Example:

~~~java
byte[] bytes = new byte[8192];

try (InputStream input = socket.getInputStream()) {
    int count;
    while ((count = input.read(bytes)) != -1) {
        parser.accept(bytes, 0, count);
    }
}
~~~

Never pass bytes.length to the parser if count is smaller than the buffer. Bytes past count do not belong to newly received data and may contain stale bytes from a previous read.

### 2.2. SocketChannel.read

With SocketChannel:

- Positive value: number of bytes read; buffer position advances accordingly.
- 0: no bytes currently readable, common with non-blocking channels; can also occur when the buffer has no remaining space.
- -1: peer closed the connection's output, i.e., EOF on the read direction.

On a blocking SocketChannel, read normally waits until data, EOF, or an error occurs, yet it does not have to fill the buffer. A single read may return immediately upon receiving only partial data.

On a non-blocking SocketChannel, read returns 0 when no data is currently available to read. Do not treat 0 as EOF and do not busy-spin; register OP_READ with Selector and resume when the socket becomes ready.

### 2.3. EOF Does Not Mean the Whole Socket Is Closed

TCP supports half-close. When the peer closes its send direction, the local side can observe EOF on reads while still able to send data in the reverse direction if the protocol allows.

For example, a peer finishes sending a request then shuts down output; the server reads -1 yet can still send a response. Close the entire socket only when protocol and lifecycle confirm neither direction is needed anymore.

## 3. Meaning of Write Return Values

A single write does not necessarily send the whole buffer.

With WritableByteChannel.write(ByteBuffer):
- Positive value: number of bytes written; buffer position advances accordingly.
- 0: no bytes written in that call.
- Negative values are not normal return results of channel writes; errors are reported via exceptions.

With non-blocking SocketChannel, write often returns 0 or a partial count when the OS send buffer lacks sufficient space. With blocking channels, write may wait, yet you still should not rely on a single call consuming the entire buffer. Socket.getOutputStream().write does not return a byte count; if it throws IOException, the caller usually cannot tell exactly how many bytes were pushed down before the error.

~~~java
static void writeFully(SocketChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            // This helper treats zero progress as an error; non-blocking uses Selector.
            throw new IOException("write made no progress");
        }
    }
}
~~~

This is a helper for bounded blocking situations where lack of progress should fail. SocketChannel.write normally returns a non-negative byte count; closed-connection errors throw IOException. For non-blocking channels, do not loop like this to wait; keep the buffer in an outbound queue and resume on OP_WRITE.

### 3.1. Do Not Recreate the Buffer from Scratch After a Partial Write

Suppose a buffer has 1,000 bytes and the first write sends 350 bytes. The buffer's position is now 350. The next call must continue from the current position to send the remaining 650 bytes.

Calling rewind or creating a new buffer from the full payload can resend the first 350 bytes. TCP does not know those are duplicates of the same message; the peer will receive them as new bytes in the stream.

### 3.2. A Successful Write Is Not an Application Acknowledgement

When SocketChannel.write returns a positive byte count, it only indicates those bytes were accepted into the OS send layer per API semantics. It does not prove the peer received, parsed, or business-committed them.

If processing confirmation is required, the application protocol must include a corresponding response/acknowledgement. Transport-layer TCP ACK does not replace business acknowledgement.

## 4. ByteBuffer and position/limit/capacity State

ByteBuffer has three key properties:

- capacity: total buffer size.
- limit: current read or write boundary.
- position: next index to read or write.

Operations flip, clear, and compact mutate this state. Using them out of order can cause parsers to drop bytes or resend stale bytes.

### 4.1. Write Mode and Read Mode

When receiving data from a channel, the buffer is in write mode:
- position marks where the channel writes next bytes.
- limit usually equals capacity.
- remaining is available free space.

After reading, call flip to switch to read mode:
- limit is set to the old position, the end of newly received data.
- position resets to 0.
- The consumer reads from start up to limit.

Once the consumer finishes processing, call clear to discard all data, or compact if unprocessed bytes remain.

### 4.2. The clear -> read -> flip -> consume -> compact Cycle

~~~java
ByteBuffer buffer = ByteBuffer.allocate(16 * 1024);

while (channel.isOpen()) {
    int count = channel.read(buffer);

    if (count < 0) {
        break;
    }
    if (count == 0) {
        throw new IOException("blocking read made no progress or buffer has no remaining space");
    }

    buffer.flip();
    parser.consumeAvailable(buffer);
    buffer.compact();
}
~~~

Meaning:
1. read writes bytes into the region from position to limit.
2. flip switches the buffer to read mode.
3. parser consumes complete frames.
4. compact retains trailing partial-frame bytes, shifts them to the beginning of the buffer, and sets position right after the retained data.
5. The next read writes into the remaining free space.

With non-blocking channels, do not spin when read returns 0. Manage OP_READ and schedule processing via Selector.

### 4.3. compact Differs from clear

clear sets position to 0 and limit to capacity; old data is considered invalid. compact retains remaining bytes from position to limit, copies them to the start of the buffer, and places position right after the preserved bytes.

If the parser has an incomplete frame and calls clear, those bytes are lost. If the parser consumed everything and calls compact, it remains correct though unnecessary; clear is simpler when no pending bytes remain.

## 5. Framing: Knowing When a Complete Message Has Arrived

TCP provides no message boundaries. Application protocols must define how to recognize complete frames.

Common strategies:

| Framing Approach | How Messages Are Delimited | Key Considerations |
| --- | --- | --- |
| Fixed length | Every frame has fixed length | Easy to parse but can waste space |
| Length-prefixed | Header carries payload length | Must validate length before allocating |
| Delimiter-based | Ends with a delimiter such as newline | Escape delimiters and bound frame size |
| Connection-close delimited | EOF terminates message | Unsuitable when connection reuse is needed |
| Multiplexed protocol | Stream ID and frame header | Must track per-stream state |

### 5.1. Length-Prefixed Frames

A simple protocol uses a 4-byte header holding payload length:

~~~text
+----------------------+----------------------+
| length: 4 bytes      | payload: N bytes     |
+----------------------+----------------------+
~~~

The parser must:
1. Wait for all 4 header bytes.
2. Read length in the specified byte order.
3. Validate length is non-negative and within maximum frame size.
4. Wait for all N payload bytes.
5. Emit the complete frame.
6. Continue parsing the next frame if data remains in the buffer.

Never allocate an array by length before validating limits. Untrusted headers can declare huge sizes to trigger memory exhaustion.

### 5.2. Incremental Parser Example

~~~java
final class LengthPrefixedParser {
    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int MAX_FRAME_BYTES = 1024 * 1024;

    void consume(ByteBuffer input, Consumer<byte[]> frames) {
        while (input.remaining() >= HEADER_BYTES) {
            input.mark();
            int length = input.getInt();

            if (length < 0 || length > MAX_FRAME_BYTES) {
                throw new IllegalArgumentException("invalid frame length");
            }

            if (input.remaining() < length) {
                input.reset();
                return;
            }

            byte[] payload = new byte[length];
            input.get(payload);
            frames.accept(payload);
        }
    }
}
~~~

This parser assumes input holds contiguous data and the caller compacts the remainder after consume. mark/reset rolls back to the header start if the payload is incomplete. ByteBuffer defaults to BIG_ENDIAN; if the protocol uses another byte order, set order explicitly.

In production, define behavior for 0-length frames, protocol errors, total allocation limits, and exceptions thrown by the frames callback. Never let consumers retain the input buffer after the parser compacts or reuses it.

### 5.3. One Buffer Can Contain Multiple Frames

If a buffer holds two complete frames and part of a third frame, the parser must emit the two frames and retain the third frame's bytes. Do not stop after the first frame and clear the buffer; likewise, do not emit the third frame before its full payload arrives.

An incremental parser must handle:
- Headers split across multiple reads.
- Payloads split across multiple reads.
- Multiple frames within a single read.
- Next frame starting immediately after the previous frame.
- EOF mid-header or mid-payload.

### 5.4. EOF Mid-Frame Is Incomplete Data

If the peer sends EOF while the parser awaits more bytes to finish a header or payload, that is typically a truncated frame under a length-prefixed protocol. Do not treat partially received data as a complete message.

If the protocol defines EOF as a valid terminator, the parser must know connection-close-delimited semantics. For persistent-connection protocols, EOF mid-frame is usually a protocol error and missing byte counts should be recorded.

## 6. Reading Data in Chunks Without Losing Bytes

With a fixed buffer, a parser can retain unconsumed data across multiple reads.

~~~java
ByteBuffer inputBuffer = ByteBuffer.allocate(64 * 1024);

while (true) {
    int count = socketChannel.read(inputBuffer);

    if (count < 0) {
        inputBuffer.flip();
        parser.endOfInput(inputBuffer);
        break;
    }

    if (count == 0) {
        throw new IOException("blocking read made no progress or buffer has no remaining space");
    }

    inputBuffer.flip();
    parser.consumeAvailable(inputBuffer);
    inputBuffer.compact();
}
~~~

This snippet illustrates a blocking read loop and buffer state management, not a complete non-blocking event loop. If a blocking read returns 0 because the buffer has no remaining space, the parser failed to free space; check frame limits or parser bugs. With non-blocking channels, when read returns 0 exit the callback so the selector waits for OP_READ rather than looping. If inputBuffer fills while the parser still cannot consume bytes, the frame may exceed buffer size or the parser is buggy. Detect this condition and report frame-too-large/protocol error.

### 6.1. Do Not Let Parsers Retain Reused ByteBuffers

If a parser stores a slice or duplicate of a buffer and the caller later compacts and overwrites that memory, the parser's retained data mutates. To keep payloads past the callback, copy the exact byte range or transfer buffer ownership under a pool with explicit lifecycles.

Slice/duplicate creates a shared-content view without copying bytes. This matters especially for direct buffers or buffer pools where use-after-recycle corrupts message payloads.

## 7. Writing Frames Over Sockets: Preserving Outbound State

Outbound messages are typically encoded into ByteBuffers and placed into a queue. With non-blocking I/O, the queue holds unsent buffers; each time OP_WRITE signals writable, the writer resumes from the current position.

~~~java
Deque<ByteBuffer> outbound = new ArrayDeque<>();

void enqueue(ByteBuffer frame) {
    outbound.addLast(frame);
}

void onWritable(SocketChannel channel) throws IOException {
    while (!outbound.isEmpty()) {
        ByteBuffer current = outbound.peekFirst();
        int written = channel.write(current);

        if (current.hasRemaining()) {
            if (written == 0) {
                return;
            }
            return;
        }

        outbound.removeFirst();
    }
}
~~~

This pattern keeps each buffer in the queue until position reaches limit. When unsent bytes remain, the callback returns and waits for the next writable event. Only when a frame completes is its buffer removed to move to the next frame.

In a real event loop, keep OP_WRITE enabled while the queue is non-empty; clear OP_WRITE when the queue drains so the selector does not wake continuously and spin the CPU.

### 7.1. Do Not Remove a Buffer After Only a Partial Write

Remove a buffer from the outbound queue only when hasRemaining returns false. Removing it after a single write regardless of byte count loses the remaining bytes.

If write returns 0, leave the buffer untouched and wait for readiness. Do not rewind, recreate buffers from original payloads, or re-enqueue entire frames.

### 7.2. Multiple Buffers for One Frame

A frame may be represented by separate header and payload buffers. GatheringByteChannel.write(ByteBuffer[]) can write multiple buffers in one call yet still write only part of the total data.

Retain the position of each buffer and resume from the first buffer still having remaining bytes. Never assume a gathering write consumes the entire buffer array.

## 8. Non-Blocking I/O and Selector

Non-blocking SocketChannel allows read/write to return quickly when progress cannot be made right now. Selector notifies when a channel is ready for operations like accept, connect, read, or write.

### 8.1. OP_READ

Register OP_READ when the application is ready to receive more bytes. When the selector reports readable:
- Read into a buffer with remaining space.
- If positive bytes read, pass data to the parser.
- If 0 read, no new bytes are available at that moment.
- If -1 read, handle EOF/half-close.
- If the buffer is full and the parser cannot free space, pause OP_READ or report frame too large.

### 8.2. OP_WRITE

Sockets are writable most of the time whenever the send buffer has space. Keeping OP_WRITE always registered causes the selector to wake the event loop repeatedly even with nothing to send.

Enable OP_WRITE only when the outbound queue has pending bytes. Once all buffers are written, clear OP_WRITE from interestOps.

### 8.3. Do Not Busy-Spin When Read/Write Returns 0

Do not loop with while to call read/write repeatedly on a non-blocking channel when the result is 0. That burns CPU without making progress.

Instead:
- Preserve buffer state.
- Register appropriate interest ops.
- Return to the selector.
- Resume when a readiness event arrives.
- Use deadlines and cancellation to prevent connections from waiting indefinitely.

### 8.4. Readiness Does Not Guarantee All Data Is Ready

Readable only means a read operation can proceed without blocking per channel semantics. It does not guarantee a complete frame or a full buffer.

Writable likewise only means some bytes can be written without blocking; it does not guarantee the entire outbound queue will drain.

## 9. Backpressure and Bounding Outbound Buffers

If the producer generates responses faster than the socket sends them, the outbound queue grows. Each ByteBuffer holds payload in heap or direct memory. Without queue limits, slow clients can grow memory until OOM.

Bound:
- Total pending outbound bytes per connection.
- Total outbound bytes server-wide.
- Number of connections with large backlogs.
- Maximum frame size.
- Duration a connection holds pending data.
- Concurrent writers/encoders.

### 9.1. Byte Watermarks

Set high-water and low-water marks:
- When outbound bytes exceed the high watermark, pause accepting new requests or slow the producer.
- When the queue drops below the low watermark, resume reading/receiving.
- If a hard limit is breached, reject requests, close the connection, or return an error per protocol.

Using two thresholds avoids toggling reading rapidly around a single threshold.

### 9.2. Bidirectional Backpressure

If the server cannot process requests fast enough, it can temporarily stop reading the socket so the TCP receive window slows down the peer. However, this works only if the framework has not already buffered the entire request beforehand.

If the outbound queue is full, stop generating new responses or reject new work. Never keep allocating large ByteBuffers hoping the socket will catch up.

### 9.3. Per-Connection and Global Budgets

Per-connection limits stop one client from exhausting all memory; global budgets protect total process memory. Both are necessary because thousands of connections each below the per-connection threshold can still sum to a massive total.

## 10. EOF, Half-Close, and Closing Sockets

When read returns -1, the peer ended its send direction. This is not necessarily an error. The protocol may allow the server to send a final response before closing the socket.

Socket supports shutdownInput and shutdownOutput to close one direction:
- shutdownOutput signals no further bytes will be sent locally.
- shutdownInput stops receiving data locally.
- close releases the socket and both directions per socket lifecycle.

Do not call close immediately upon receiving EOF if the protocol requires sending a response after the client ends its request. Conversely, do not keep sockets open indefinitely after both directions have completed.

### 10.1. EOF Mid-Frame

If EOF arrives while the parser still holds incomplete header/payload bytes, mark the connection as terminated with an incomplete frame. Log bytes received and bytes still expected if known. Never emit a truncated frame as a valid message.

### 10.2. FIN Differs from Reset

EOF usually reflects the peer closing output orderly. Connection reset is typically reported via IOException such as Connection reset or Broken pipe depending on OS/API. Reset can occur after part of the data was already sent or received.

When a connection errors out, do not infer the peer received zero bytes. For operations with side effects, application-level idempotency keys or acknowledgements are needed for safe retries.

## 11. Timeouts and Stalled-Progress Limits

A socket may remain open without exchanging data for a long time. Set timeouts per operation type plus an overall deadline.

With java.net.Socket, SO_TIMEOUT applies to blocking reads on InputStream; it is not a blanket timeout for all socket operations. With non-blocking SocketChannel, timeouts are typically managed at the application layer via timestamps/deadlines and Selector.

Timeouts to consider:
- Connect timeout.
- Read idle timeout.
- Write progress timeout.
- Overall request/connection deadline.
- Connection time-to-live.
- Timeout waiting for outbound queue drain.
- TLS handshake timeout if applicable.

If writes continuously make no progress, do not keep buffers and connections forever. After the deadline, close/cancel per policy and release connection-owned memory.

## 12. Charsets and Text Data Split Across Reads

UTF-8 uses a variable number of bytes per character. One read can end mid-character byte sequence. Creating a standalone String per chunk can cause decoders to emit replacement characters or fail on split code points.

Use InputStreamReader/BufferedReader or a stateful CharsetDecoder across chunks. With CharsetDecoder:
- Retain trailing bytes that do not yet form a complete character.
- Decode complete characters.
- On EOF, call decode with endOfInput=true.
- Flush the decoder to finalize state.
- Handle malformed/unmappable input per policy.

Never decode each chunk independently when chunk boundaries do not align with character boundaries.

## 13. TLS and Additional Framing Layers

With TLS, applications interact with SSLEngine or SSLSocket instead of treating TCP bytes directly as plaintext. TLS has its own record framing; a single socket read may hold part of a TLS record or multiple records. An unwrap may require more network bytes or more application buffer space.

With SSLEngine:
- Manage netIn, netOut, and appIn/appOut buffers separately.
- Track handshake status.
- Handle BUFFER_UNDERFLOW when more network data is needed.
- Handle BUFFER_OVERFLOW when application buffers are too small.
- Continue wrap/unwrap according to status and handshake results.
- Never drop remaining bytes when compacting/flipping buffers.
- Close outbound/inbound per TLS close_notify semantics when appropriate.

Never run an application parser directly on encrypted network bytes. Decrypt TLS first, then parse the application protocol. Buffer limits and timeouts still apply at both layers.

## 14. Thread Safety and Buffer Ownership

SocketChannel supports one reading thread and one writing thread concurrently per API contract, but multiple threads must not read or write concurrently on the same channel arbitrarily. ByteBuffer itself is not thread-safe.

When an event loop owns the channel:
- The event loop owns read/write state.
- Other threads submit outbound messages through a thread-safe queue.
- Only the event loop modifies position/limit of buffers being written.
- Buffers are recycled only after write completion or after the connection closes with no remaining consumers.
- Producers must not mutate a byte array after wrapping it into a ByteBuffer while the writer still uses it.

If using a direct buffer pool, manage reference counts or ownership transfers so buffers are not reused before socket transmission finishes.

## 15. Retries and Data Correctness

When an error occurs mid-frame:
- The peer may have received a prefix.
- The peer may have received everything while the acknowledgement was lost.
- The local buffer may still hold unsent bytes.
- The connection may have reset and cannot continue on the same TCP stream.

You cannot simply reconnect and resend the entire frame while guaranteeing no duplicate side effects. The protocol must define request IDs, sequence numbers, idempotency keys, or acknowledgements.

### 15.1. Application-Layer Retries

A possible design:
1. Assign a unique request ID to the operation.
2. Send the frame carrying the request ID.
3. The peer processes idempotently or records processed request IDs.
4. The peer returns an acknowledgement containing the request ID.
5. The client retries only when policy allows using the same request ID.
6. The peer returns the previous result upon receiving a duplicate.

TCP guarantees byte order within a single connection, not exactly-once business execution across reconnects.

### 15.2. Do Not Blindly Reuse Unsent Buffer Remainders on Reconnect

When the old connection closes, pending buffers cannot simply resume writing onto a new socket unless the protocol has a resume mechanism. You must determine how far the peer received the operation and retry per application protocol. Retaining a ByteBuffer only keeps local data; it does not tell how much the peer committed.

## 16. Metrics and Diagnostics

Monitor I/O and buffer state at the connection level:

| Metric | Meaning | Abnormal Sign |
| --- | --- | --- |
| Bytes read/written | Actual throughput | Drops or diverges from workload |
| Partial read/write count | Multi-step I/O operations | Sharp increase may reflect load/socket pressure |
| Zero-progress count | Reads/writes returning 0 | Non-blocking channel waiting long for readiness |
| Inbound buffer bytes | Received but unparsed bytes | Parser backlog growing |
| Outbound queued bytes | Bytes awaiting send | Slow client or network congestion |
| Oldest outbound age | Age of oldest queued buffer | Write progress stalled |
| Frame parse errors | Invalid header/length/EOF | Protocol mismatch or buggy client |
| Connection reset/EOF | Connection terminations | Client disconnects or network faults |
| Selector wakeups | Event loop wakeup frequency | Busy loop or OP_WRITE left enabled |
| Open connections | Open socket count | Approaching FD/connection budget |
| Buffer pool usage | Borrowed heap/direct buffers | Leaks or insufficient buffer capacity |

Record aggregate metrics rather than logging every small read/write. On error, log connection ID, peer, frame/request ID, buffer position/limit, byte count, and deadline; never log sensitive payloads.

## 17. Workflow for Handling Partial I/O

When encountering incomplete messages or unfinished writes:

1. Identify the API in use: InputStream/OutputStream or SocketChannel.
2. Log read/write return values and buffer position/limit.
3. Check whether the channel is blocking or non-blocking.
4. Check whether the parser is awaiting header or payload.
5. Verify framing and maximum frame length.
6. If read returns 0 on a non-blocking channel, wait for OP_READ.
7. If write leaves remaining bytes, keep the buffer in the outbound queue and wait for OP_WRITE.
8. If EOF occurs mid-frame, mark input truncated.
9. If connection resets, determine whether the peer may have already received the operation.
10. Inspect queue bytes, buffer pools, and connection budgets.
11. Apply deadlines, cancellation, and cleanup.
12. Retry only when the protocol provides proper idempotency/acknowledgements.

## 18. Event Loop Example Managing an Outbound Queue

The simplified example below shows how to retain buffers until fully written:

~~~java
final class ConnectionState {
    private final Deque<ByteBuffer> outbound = new ArrayDeque<>();
    private long queuedBytes;
    private final long maxQueuedBytes = 4L * 1024 * 1024;

    void enqueue(ByteBuffer frame) {
        int bytes = frame.remaining();
        if (bytes > maxQueuedBytes - queuedBytes) {
            throw new IllegalStateException("outbound budget exceeded");
        }
        outbound.addLast(frame);
        queuedBytes += bytes;
    }

    void writeReady(SocketChannel channel) throws IOException {
        while (!outbound.isEmpty()) {
            ByteBuffer current = outbound.peekFirst();
            int written = channel.write(current);
            queuedBytes -= written;

            if (current.hasRemaining()) {
                if (written == 0) {
                    return;
                }
                return;
            }

            outbound.removeFirst();
        }
    }

    boolean hasPendingWrites() {
        return !outbound.isEmpty();
    }
}
~~~

This example assumes enqueue and writeReady are called sequentially by a single event loop. If multiple threads can call enqueue, use a thread-safe queue or marshal enqueue commands to the event loop. queuedBytes must stay non-negative. Never let producers mutate buffers after enqueueing.

After each enqueue, enable OP_WRITE. When hasPendingWrites returns false, clear OP_WRITE. If writeReady returns while a buffer still has remaining bytes, keep OP_WRITE enabled so the selector invokes it again when writable.

Production also needs:
- Server-wide hard limits in addition to per-connection limits.
- Maximum frame sizes and pre-enqueue validation.
- Deadlines for outbound pending items.
- IOException and connection close handling to release all queued buffers.
- Ownership/release if buffers come from a pool.
- Never updating queuedBytes from multiple threads without synchronization.

## 19. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming one read receives one message | Parser gets incomplete or coalesced frames | Use framing and incremental parsing |
| Treating a short read as EOF | Drops remainder of message | Only -1 is EOF per API |
| Treating read returning 0 as EOF | Closes connection wrongly | Non-blocking: wait for OP_READ |
| Assuming one write sends entire buffer | Drops remaining bytes | Retain buffer and resume from position |
| Rewinding after partial write | Resends prefix | Do not reset position |
| Removing buffer after one write | Drops unsent bytes | Remove only when no remaining bytes left |
| Leaving OP_WRITE always enabled | Continuous selector wakeups, high CPU | Enable only when outbound queue has data |
| Clearing buffer while parser holds partial frame | Loses frame prefix | compact to preserve unconsumed bytes |
| Decoding UTF-8 per independent chunk | Corrupts characters across chunk boundaries | Stateful CharsetDecoder |
| Unbounded outbound queue | Slow client causes memory exhaustion | Per-connection and global byte budgets |
| Retrying full frame after reset | Duplicate side effects | Request IDs, idempotency, and acknowledgements |
| Closing socket immediately on read EOF | Cannot send response after half-close | Track both directions and protocol state |
| Sharing ByteBuffer across threads | Position/limit races and data corruption | Single owner for buffers undergoing I/O |

## 20. Design Checklist

- [ ] Defined protocol framing; do not rely on read sizes.
- [ ] Use actual byte counts returned by read.
- [ ] Distinguish 0, EOF (-1), and IOException.
- [ ] Maintain parser state across multiple reads.
- [ ] Use flip/compact/clear matching buffer mode.
- [ ] Validate frame length before allocation.
- [ ] Handle EOF mid-header/payload as incomplete frame if protocol requires.
- [ ] Retain outbound buffers until hasRemaining is false.
- [ ] Never rewind or re-enqueue entire frames after partial writes.
- [ ] With non-blocking I/O, use Selector instead of busy loops.
- [ ] Enable OP_WRITE only when pending data exists.
- [ ] Bound outbound bytes per connection and server-wide.
- [ ] Enforce read/write progress timeouts and connection deadlines.
- [ ] Distinguish EOF, half-close, and connection reset.
- [ ] Design idempotency/acknowledgements for retries across reconnects.
- [ ] Manage ByteBuffer ownership and thread safety.
- [ ] Monitor queue age, partial I/O, zero progress, and connection counts.

Reliable socket I/O requires tracking progress rather than assuming every API call completes a whole message. TCP provides only a byte stream; parsers must preserve incomplete frames, writers must preserve positions of unsent buffers, and Selector decides when non-blocking I/O can proceed. Designing framing, buffer lifecycles, backpressure, timeouts, and acknowledgements together prevents dropped or duplicated bytes, keeps memory bounded, and handles slow or disconnected connections cleanly.
