# BUFFER_UNDERFLOW, BUFFER_OVERFLOW, and Buffer Resizing

## 1. Why does SSLEngine need buffer resizing?

`SSLEngine` encrypts and decrypts TLS in a non-blocking manner: the application itself supplies input data and output buffers for each `wrap` or `unwrap` call. TLS data sizes vary by record, handshake, certificate, cipher suite, and application data. An initially allocated buffer may not suffice for the next processing pass.

Two statuses that must be handled properly:

- `BUFFER_UNDERFLOW`: currently available input data is insufficient to process the next TLS unit. The application typically must retain unconsumed bytes and read more.
- `BUFFER_OVERFLOW`: the destination buffer no longer has enough space to write the result. The application needs to free up space, increase capacity, or process already produced data, then try again.

These two statuses do not automatically mean the connection is broken. They are signals for the application to adjust I/O flow and buffer capacity.

## 2. Four buffers in the SSLEngine model

A non-blocking TLS connection typically uses four buffers:

| Buffer | Data | Direction |
| --- | --- | --- |
| `appOut` | Application plaintext to send | Application writes, `wrap` reads |
| `netOut` | TLS ciphertext to send over socket | `wrap` writes, socket writes |
| `netIn` | TLS ciphertext received from socket | Socket writes, `unwrap` reads |
| `appIn` | Plaintext after decryption | `unwrap` writes, application reads |

`wrap` transforms plaintext in appOut into TLS bytes in netOut. `unwrap` transforms TLS bytes in netIn into plaintext in appIn.

Do not mix up input and output buffers. For example, growing appIn when `wrap` overflows will not solve the problem; the target of `wrap` is netOut.

## 3. Buffers have two modes: write and read

`ByteBuffer` uses position, limit, and capacity to manage data:

- Write mode: the application writes bytes into the buffer; position advances, limit usually equals capacity.
- Read mode: the application reads written bytes; position starts at the beginning of data, limit marks the end of valid data.
- `flip()` switches from write mode to read mode.
- `compact()` retains unread bytes and switches the buffer back to write mode.
- `clear()` discards current data state and prepares to write from the start; it does not zero out bytes in memory.

Example:

~~~java
ByteBuffer buffer = ByteBuffer.allocate(1024);

buffer.put(data);      // write mode
buffer.flip();         // read mode
consume(buffer);
buffer.compact();      // giữ byte chưa consume, quay lại write mode
~~~

Calling `clear()` when unprocessed bytes still remain will lose track of those bytes. In TLS, unconsumed ciphertext bytes may be the start of the next record; they must be kept across the next socket read.

## 4. Exact meaning of BUFFER_UNDERFLOW

`BUFFER_UNDERFLOW` typically comes from `SSLEngine.unwrap` when `netIn` does not yet have enough bytes to process the next TLS record.

For example, the socket has only read part of a header or part of a record. The engine cannot complete decryption yet, so it requests more data.

Correct action:

1. Keep the remaining bytes in netIn.
2. Switch netIn to write mode using `compact()`.
3. Read more bytes from the socket into the remaining free space.
4. Flip netIn and call unwrap again.

Do not clear netIn on underflow. Nor treat underflow as an authentication or certificate error; it usually just indicates that network data has not arrived completely yet.

## 5. BUFFER_UNDERFLOW and undersized network buffers

Underflow can happen for two different reasons:

- Not enough TLS record data has arrived over the network yet, even though the buffer has an adequate capacity.
- The capacity of netIn is smaller than the packet size that needs to be processed.

You can use `SSLSession.getPacketBufferSize()` as the suggested size for TLS packet buffers. If the current capacity is smaller than the suggested value, grow netIn; if capacity is already sufficient yet underflow still occurs, retain data and read more.

Packet size is a suggested value per session/provider, not a guarantee that all data received in one socket read will fit neatly. A socket can return a partial record or multiple records at once.

## 6. Socket read and unwrap workflow

A typical cycle:

~~~java
int bytesRead = socketChannel.read(netIn);
if (bytesRead == -1) {
    try {
        engine.closeInbound();
    } catch (SSLException e) {
        handleTruncatedTlsStream(e);
    }
    return; // Không gọi unwrap sau EOF.
}

netIn.flip();
SSLEngineResult result = engine.unwrap(netIn, appIn);

// Sau khi xử lý result, giữ phần ciphertext chưa tiêu thụ.
netIn.compact();
~~~

When handling underflow, check the status before reading more. If netIn is in read mode after unwrap, call compact to keep the remaining portion. Then socketChannel can write further into the remaining space.

Do not call compact before the engine reads the data in the current unwrap pass. Do not flip a buffer already in write mode assuming newly received data is already in read mode; mode transitions must be managed at the exact boundaries.

## 7. Pattern for handling underflow and reading more

The following example illustrates the coordination part. The `readMore` function needs to handle the case where a non-blocking socket returns 0 and only continue when the channel is readable:

~~~java
netIn.flip();
SSLEngineResult result = engine.unwrap(netIn, appIn);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_UNDERFLOW) {
    netIn.compact();

    int packetSize = engine.getSession().getPacketBufferSize();
    if (netIn.capacity() < packetSize || !netIn.hasRemaining()) {
        netIn = growWriteBuffer(netIn, packetSize);
    }

    // Đọc thêm vào netIn ở write mode.
    // Nếu channel.read trả 0, chờ OP_READ rồi thử lại.
} else {
    netIn.compact();
}
~~~

If the channel returns -1, that is EOF at the TCP layer. The application needs to handle TLS closing state per policy, such as calling `closeInbound()` and handling SSLException if the peer closed the transport without sending a required close_notify. Do not loop reads infinitely on EOF.

## 8. Exact meaning of BUFFER_OVERFLOW

`BUFFER_OVERFLOW` occurs when the destination buffer passed into `wrap` or `unwrap` no longer has enough space for the engine to write the result.

Two cases:

| Call | Destination buffer | Overflow meaning |
| --- | --- | --- |
| `engine.wrap(appOut, netOut)` | netOut | Not enough space to hold generated TLS bytes |
| `engine.unwrap(netIn, appIn)` | appIn | Not enough space to hold decrypted plaintext |

The appropriate destination buffer must be handled. For wrap, grow or drain netOut. For unwrap, process plaintext already in appIn or grow appIn.

Do not confuse SSLEngine's BUFFER_OVERFLOW with a socket write returning 0. Socket write equal to 0 means the channel temporarily cannot accept more bytes; the TLS buffer may still have capacity.

## 9. Packet and application buffer sizes

`SSLSession` provides two reference sizes:

- `getPacketBufferSize()`: required packet buffer size for TLS data.
- `getApplicationBufferSize()`: required application buffer size for plaintext data.

Usage:

~~~java
SSLSession session = engine.getSession();

int packetCapacity = session.getPacketBufferSize();
int applicationCapacity = session.getApplicationBufferSize();

ByteBuffer netIn = ByteBuffer.allocate(packetCapacity);
ByteBuffer netOut = ByteBuffer.allocate(packetCapacity);
ByteBuffer appIn = ByteBuffer.allocate(applicationCapacity);
ByteBuffer appOut = ByteBuffer.allocate(applicationCapacity);
~~~

These values are useful for choosing initial capacity and deciding to grow buffers on overflow/underflow. They do not replace checking the status returned by the engine.

## 10. Session sizes can change

Session information can change during the handshake or when TLS state changes. Buffer sizes should be re-read from the current session at necessary points, rather than assuming initial values remain suitable throughout the connection's lifecycle.

After the handshake or when the engine signals an appropriate state transition, retrieve `engine.getSession()` again and read packet/application buffer sizes. If the new suggested value exceeds current capacity, grow buffers per policy.

Do not grow buffers unboundedly just because the session returns a large size. The application needs a maximum limit based on resource budget and to reject connections if a request exceeds allowed limits.

## 11. Growing a buffer without losing data

When a buffer is in write mode, position marks the end of written data. To increase capacity while keeping data:

1. Create a new buffer with a larger capacity.
2. Flip the old buffer so the written region becomes the read region.
3. Put all remaining valid data into the new buffer.
4. Continue using the new buffer in write mode.

~~~java
static ByteBuffer growWriteBuffer(
        ByteBuffer oldBuffer, int minimumCapacity) {
    long doubled = (long) oldBuffer.capacity() * 2L;
    long requested = Math.max(doubled, (long) minimumCapacity);
    if (requested <= oldBuffer.capacity()
            || requested > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("Invalid buffer capacity");
    }

    int newCapacity = (int) requested;
    ByteBuffer newBuffer = oldBuffer.isDirect()
            ? ByteBuffer.allocateDirect(newCapacity)
            : ByteBuffer.allocate(newCapacity);

    newBuffer.order(oldBuffer.order());
    oldBuffer.flip();
    newBuffer.put(oldBuffer);
    return newBuffer;
}
~~~

The helper assumes oldBuffer is in write mode. It preserves all bytes from the start of the buffer to the current position and returns the new buffer in write mode. The caller must update its reference; the old buffer must no longer be used for subsequent wrap/unwrap calls.

In real applications, a hard limit must be placed on newCapacity and memory allocation errors handled. Do not let input from a peer drive unbounded buffer growth.

## 12. Growing netIn on underflow

After `unwrap` returns BUFFER_UNDERFLOW, netIn is in read mode. Call compact to keep unconsumed ciphertext and put the buffer into write mode. If capacity is still smaller than the suggested packet size, use the write-buffer growth helper:

~~~java
netIn.compact();

int packetSize = engine.getSession().getPacketBufferSize();
if (netIn.capacity() < packetSize || !netIn.hasRemaining()) {
    netIn = growWriteBuffer(netIn, packetSize);
}

// Tiếp tục đọc ciphertext vào netIn.
int count = socketChannel.read(netIn);
~~~

`compact()` keeps remaining bytes from read mode and places them at the start of the buffer in write mode. The growWriteBuffer helper then flips the old buffer and copies those exact retained bytes.

If the buffer already meets the packet size, simply read more. If there is no free space left after compact, increase capacity before reading further.

## 13. Growing appIn on unwrap overflow

On unwrap overflow, appIn is the destination buffer and is in write mode. Plaintext data written previously must be kept when increasing capacity:

~~~java
SSLEngineResult result = engine.unwrap(netIn, appIn);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
    int applicationSize =
            engine.getSession().getApplicationBufferSize();

    appIn = growWriteBuffer(appIn, applicationSize);
    // Thử unwrap lại với phần ciphertext còn lại trong netIn.
}
~~~

Do not clear appIn before growing. Plaintext generated in the current unwrap pass may not have been consumed by the application yet; the helper copies it to the new buffer.

If appIn already contains data from a previous unwrap call, process or compact it per the application protocol's framing before calling unwrap again. Do not overwrite unprocessed plaintext.

## 14. Growing netOut on wrap overflow

On wrap overflow, netOut is the destination buffer. Preserve already produced TLS bytes and then increase capacity:

~~~java
SSLEngineResult result = engine.wrap(appOut, netOut);

if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
    int packetSize = engine.getSession().getPacketBufferSize();
    netOut = growWriteBuffer(netOut, packetSize);
    // Gọi wrap lại với phần plaintext appOut còn lại.
}
~~~

Do not arbitrarily rewind appOut. The engine may have consumed part of the source; rely on appOut's position and `result.bytesConsumed()` to continue from the remaining portion.

Do not discard ciphertext already in netOut when growing the buffer. Those bytes may be handshake records or application data that must be sent in exact order.

## 15. Distinguishing overflow from partial socket write

After wrap produces ciphertext, the application switches netOut to read mode and writes it to the SocketChannel:

~~~java
netOut.flip();

while (netOut.hasRemaining()) {
    int written = socketChannel.write(netOut);
    if (written == 0) {
        break; // Chờ OP_WRITE trong event loop.
    }
}

netOut.compact();
~~~

A non-blocking SocketChannel may write partially or write 0 bytes. This is not BUFFER_OVERFLOW. Remaining ciphertext must be preserved in netOut via compact and sent next when the channel is ready.

Before calling wrap again, ensure old ciphertext has been sent or is still preserved in order. Do not write a new record ahead of an old pending record.

## 16. Retrying wrap/unwrap without duplicating data

When the destination buffer has been grown, call wrap/unwrap again with the buffers retaining the positions updated by the engine:

- Source position indicates which bytes have been consumed by the engine.
- Destination position indicates which bytes have been produced by the engine.
- `bytesConsumed()` and `bytesProduced()` help observe the progress of the call.
- Do not reset source to the beginning if the engine already consumed part of the data.

For example, if unwrap returns overflow after consuming part of the ciphertext, the remaining source portion is still in netIn in read mode. Grow appIn and then call unwrap again on that remaining portion.

Retrying only makes sense after the cause of overflow/underflow has been addressed. Repeating the same call with the same capacity and same buffer state can create a no-progress loop.

## 17. Checking SSLEngineResult.Status and HandshakeStatus

Each wrap/unwrap call returns an `SSLEngineResult`. There are two kinds of status to read separately:

- `getStatus()`: buffer processing outcome such as OK, BUFFER_UNDERFLOW, BUFFER_OVERFLOW, or CLOSED.
- `getHandshakeStatus()`: next handshake work such as NEED_WRAP, NEED_UNWRAP, NEED_TASK, FINISHED, or NOT_HANDSHAKING.

BUFFER_OVERFLOW does not mean the handshake failed; the engine may just need more capacity and then continue. BUFFER_UNDERFLOW does not mean the peer was rejected; the engine may just need more ciphertext.

After each call, check both status and bytesConsumed/bytesProduced to decide the next step. Do not look only at handshake status and ignore buffer status.

## 18. Avoiding a no-progress loop

A TLS processing loop can get stuck if it keeps calling unwrap when netIn has no new bytes, or keeps calling wrap when netOut has no free space.

Tracking progress:

~~~java
int consumed = result.bytesConsumed();
int produced = result.bytesProduced();

if (consumed == 0 && produced == 0
        && result.getStatus() == SSLEngineResult.Status.OK) {
    // Không lặp lại vô hạn; chờ I/O hoặc handshake event tiếp theo.
}
~~~

On BUFFER_UNDERFLOW, more data must be read or EOF handled. On BUFFER_OVERFLOW, the destination buffer must be grown/drained. On CLOSED, transition to the closing procedure. On NEED_TASK, run delegated tasks; on NEED_WRAP/NEED_UNWRAP, perform the corresponding handshake step.

Do not use a continuous spin loop in the event loop when the channel is not ready. Register OP_READ or OP_WRITE according to actual state.

## 19. Limiting growth and controlling resources

A peer can send abnormal data or force the application to allocate large buffers. Limits are needed:

- Maximum capacity for netIn/netOut/appIn/appOut.
- Total memory limit per connection and for the entire server.
- Limit on the number of concurrent handshaking connections.
- Handshake timeout and I/O wait timeout.
- Message size limit at the application protocol layer.
- Policy to reject connections if suggested packet/application size exceeds the hard limit.

If the helper cannot allocate a larger buffer due to exceeding the limit, signal an appropriate connection error and release resources. Do not keep trying to allocate infinitely or keep the connection waiting unboundedly.

Using direct buffers can be useful for native I/O but is not the default choice for every buffer. Measure performance and account for native memory management costs.

## 20. Per-connection buffer ownership

Each SSLEngine and the buffer set attached to a connection must have clear ownership. Do not allow two threads to concurrently call wrap/unwrap on the same engine or modify position/limit of the same buffer.

An event loop can own the engine and the four buffers of a connection. If the application passes plaintext to another worker, use a bounded queue and copy/transfer data according to a clear ownership protocol.

Do not share a mutable ByteBuffer across connections. Position, limit, and remaining bytes of connection A must not affect connection B.

## 21. Distinguishing buffer errors from TLS errors

| Symptom | Meaning | Handling |
| --- | --- | --- |
| BUFFER_UNDERFLOW | Not enough input to process | Retain remaining and read more |
| BUFFER_OVERFLOW | Destination lacks capacity | Drain or grow destination then retry |
| CLOSED | Engine has closed the corresponding direction | Perform close/cleanup |
| SSLException | TLS/protocol/engine error | Handle as connection error |
| Socket read = 0 | No new bytes on non-blocking channel | Wait for OP_READ |
| Socket write = 0 | Channel cannot accept more ciphertext yet | Retain remaining and wait for OP_WRITE |
| Socket read = -1 | TCP EOF | Handle TLS closing/truncation per policy |

Do not turn every BUFFER_UNDERFLOW into an SSLException. Nor treat overflow as a peer error. Only conclude a TLS error when the engine or I/O reports the corresponding error or connection state cannot continue per protocol.

## 22. Buffer testing matrix

Specific scenarios should be tested:

| Scenario | Outcome to verify |
| --- | --- |
| netIn holds only part of a TLS record | unwrap returns underflow; remaining bytes are retained |
| netIn meets packet size but socket reads in chunks | reads additionally until record can be processed |
| netIn is smaller than packet buffer size | increases capacity without losing bytes |
| appIn is too small | unwrap overflows; already produced plaintext is retained |
| netOut is too small | wrap overflows; already produced ciphertext is retained |
| SocketChannel writes partially | unsent ciphertext is retained |
| SocketChannel write returns 0 | waits for OP_WRITE, does not spin |
| Session size changes | updates capacity per new session within limits |
| EOF mid-TLS record | handles closeInbound/truncation cleanly |
| Buffer hits hard limit | rejects or closes connection per policy |
| Handshake needs delegated tasks | runs tasks and continues handshake |
| Engine returns OK with no progress | does not loop infinitely |

Tests should cover both heap and direct buffers if the application supports both types. Track position, limit, capacity, bytesConsumed, and bytesProduced in every branch.

## 23. Condensed state coordination example

The following pseudocode shows the decision order; this is not a complete event loop:

~~~text
on readable:
    read socket bytes into netIn
    flip netIn
    repeat unwrap:
        if BUFFER_UNDERFLOW:
            compact netIn
            grow netIn if below packet size or full
            wait for more socket bytes
            stop unwrap loop

        if BUFFER_OVERFLOW:
            grow appIn using application buffer size
            retry unwrap with remaining netIn
            continue

        if CLOSED:
            begin inbound close handling
            stop unwrap loop

        if OK:
            process/retain plaintext in appIn
            continue only if progress is possible
    compact netIn when returning to socket-read mode

on writable or handshake NEED_WRAP:
    ensure netOut has pending bytes sent in order
    wrap appOut into netOut
    if BUFFER_OVERFLOW:
        grow netOut and retry with remaining appOut
    otherwise:
        flip netOut, write to socket, compact unsent ciphertext
~~~

In real code, the event loop must handle handshake status, delegated tasks, EOF, exceptions, cancellation, and backpressure. Splitting wrap/unwrap logic into small functions helps test each state without creating one large hard-to-follow loop.

## 24. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Treating BUFFER_UNDERFLOW as a TLS error | Closes connection when data has simply arrived partially | Keep remaining and read more |
| Clearing netIn after underflow | Loses leading bytes of TLS record | Compact to preserve remaining |
| Growing appIn when netIn underflows | Adjusts the wrong buffer | Grow/read more into netIn |
| Growing netIn on unwrap overflow | Does not solve destination lacking space | Grow appIn |
| Growing appIn on wrap overflow | Does not solve netOut lacking space | Grow netOut |
| Growing and discarding old buffer | Loses unprocessed ciphertext/plaintext | Flip and copy valid data |
| Rewinding source after overflow | Re-processes already consumed bytes | Rely on position and bytesConsumed |
| Calling wrap while netOut still has unsent old ciphertext | Can corrupt record order | Keep and send pending bytes in order |
| Confusing socket write 0 with BUFFER_OVERFLOW | Mishandles non-blocking state | Wait for OP_WRITE and keep remaining |
| Keeping initial capacity forever | Cannot accommodate larger session/records | Read packet/application size and grow within limits |
| Growing buffers unboundedly | Memory DoS | Set hard caps and per-connection budgets |
| Looping with no bytesConsumed/Produced | CPU spin | Wait for I/O or handshake events |
| Sharing engine/buffers across threads | Races on state and position | Single sequential owner per connection |

## 25. Practice exercises

**Exercise 1 — Observing underflow.** Using client/server SSLEngine in a test, split ciphertext into small chunks and feed parts into netIn. Record when unwrap returns BUFFER_UNDERFLOW and verify remaining bytes are not lost.

**Exercise 2 — Undersized buffer.** Initialize netIn smaller than packet buffer size, trigger underflow, and increase capacity. Verify bytes received before growing remain intact.

**Exercise 3 — Unwrap overflow.** Supply a small appIn, create plaintext large enough to force overflow. Grow appIn and verify plaintext is reassembled exactly once without duplicate or missing bytes.

**Exercise 4 — Wrap overflow.** Supply a small netOut, perform wrap in a TLS test. Grow netOut and verify ciphertext is sent in exact order.

**Exercise 5 — Partial write.** Use a non-blocking SocketChannel to simulate partial writes or write 0. Verify compact keeps unsent ciphertext and the event loop waits for OP_WRITE.

**Exercise 6 — Session sizing.** Record getPacketBufferSize and getApplicationBufferSize before/after handshake. Verify code re-reads size when needed and still obeys the hard cap.

**Exercise 7 — No progress.** Simulate unwrap returning OK without consumed/produced bytes. Ensure the event loop does not spin and instead waits for an appropriate event.

**Exercise 8 — EOF mid-record.** Cut the connection while netIn holds a partial record. Check closeInbound and handle truncation/SSLException per policy.

**Exercise 9 — Ownership.** Create multiple parallel connections, verify each connection has its own engine and buffers, without sharing mutable ByteBuffers across connections.

## 26. Key takeaways

- BUFFER_UNDERFLOW usually means netIn does not yet hold enough ciphertext to unwrap; compact to keep remaining bytes then read more.
- BUFFER_OVERFLOW means the destination buffer lacks space: unwrap needs appIn, wrap needs netOut.
- Distinguish SSLEngine status from socket I/O results: socket read/write returning 0 is not BUFFER_UNDERFLOW/OVERFLOW.
- Use SSLSession.getPacketBufferSize and getApplicationBufferSize as reference sizes; re-read when the session changes.
- When growing a buffer in write mode, flip the old buffer then copy written data into the new buffer; keep position/remaining accurate.
- Do not arbitrarily clear or rewind source after wrap/unwrap; rely on buffer position and bytesConsumed/bytesProduced.
- Handle pending ciphertext in netOut in exact order; partial writes must compact to retain unsent bytes.
- Monitor SSLEngineResult.Status and HandshakeStatus; avoid no-progress loops.
- Set hard caps for buffers, total memory, connections, and handshake duration to prevent DoS.
- Each connection needs sequential ownership of SSLEngine and mutable ByteBuffers; do not share concurrently.
- The SSLEngine, ByteBuffer, and SSLSession APIs were introduced in Java 5 and still apply in modern Java.
