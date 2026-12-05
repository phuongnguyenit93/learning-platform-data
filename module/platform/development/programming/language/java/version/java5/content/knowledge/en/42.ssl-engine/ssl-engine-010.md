# Closing Inbound/Outbound Streams and TLS Session Teardown

`SSLEngine` manages TLS across two independent data directions. When an application wants to end the session, it must close the outbound direction with `closeOutbound()` and emit a TLS `close_notify`; the inbound direction is considered cleanly closed only after receiving the corresponding closure alert from the peer. Closing the TCP socket right after calling `closeOutbound()` can lose an alert that has not been fully written or prevent the application from receiving the peer's final data.

Under a full two-way shutdown policy, the application finishes sending its data, emits all of its `close_notify`, receives the peer's closure alert, and processes all TLS bytes sitting in buffers/transport. There are cases where the side initiating closure does not need to wait for a response alert; this decision depends on the application protocol and truncation tolerance policy. A TCP EOF occurring before `close_notify` does not by itself prove the session closed cleanly.

This lesson belongs to chapter **SSLEngine** of module `JAVA_VERSION_JAVA5`. The module systematizes Java 5 foundations that remain practical in modern Java; `SSLEngine` is the non-blocking JSSE API introduced in Java 5. The content focuses on two-way lifecycles, orderly TLS shutdown, buffer management, and session teardown testing.

## 1. TLS has two independent closing directions

A bidirectional TLS connection can close its outbound direction first while the inbound direction remains active. In TLS 1.3, upon receiving `close_notify`, the peer's outbound direction has ended while the local outbound direction remains an independent state; the exact response rules differ from TLS 1.2. Therefore, close state is not a single flag:

| Direction | Key API | Meaning |
| --- | --- | --- |
| Outbound | `closeOutbound()` | Application will send no more TLS application data; engine must emit `close_notify` |
| Inbound | `closeInbound()` | Application signals no further TLS data will be received; if clean shutdown verification is required and `close_notify` was not received, engine signals an error |
| Outbound status | `isOutboundDone()` | Engine has no more outbound data to produce |
| Inbound status | `isInboundDone()` | Engine has no more inbound data to process |

The two directions can complete at different times. One side sending `close_notify` does not automatically prove the other side has sent its closure alert.

## 2. What is `close_notify`?

TLS uses the `close_notify` alert to signal that the sender will not send any more application data on that TLS direction. This alert is a TLS record produced and protected by the engine, not a TCP EOF byte.

Typical clean shutdown workflow:

1. Application stops generating new application data.
2. Call `engine.closeOutbound()`.
3. Continue calling `wrap()` so the engine produces the `close_notify` record.
4. Send all generated ciphertext over the socket.
5. Continue reading and `unwrap()`ping data from the peer.
6. Upon receiving `close_notify`, `unwrap()` reports `CLOSED` status.
7. If our outbound direction is not yet closed, send a closure alert in response.
8. Only close the transport when the application protocol has finished and pending TLS data has been processed.

`close_notify` protects TLS termination from being confused with an abrupt connection drop. It does not replace an application-protocol acknowledgment for a business transaction.

## 3. Two-way close lifecycle diagram

```text
Ứng dụng A                                      Ứng dụng B
    |                                                |
    |-- application data --------------------------->|
    |                                                |
    | closeOutbound()                                |
    | wrap() -> TLS close_notify                     |
    |-- ciphertext(close_notify) ------------------->|
    |                                                | unwrap()
    |                                                | nhận CLOSED
    |                                                | closeOutbound()
    |<---------------- TLS close_notify ciphertext --|
    | unwrap()                                       |
    | nhận CLOSED                                    |
    |                                                |
    | flush hết dữ liệu TLS pending                  |
    |<-------------- đóng transport ---------------->|
```

Both sides may initiate closure nearly simultaneously. In that case each side still must process the received alert and ensure its outbound alert has been completely written.

## 4. Calling `closeOutbound()` to initiate outbound shutdown

`closeOutbound()` notifies the engine that the application has no further TLS application data to send. The method is idempotent: calling it multiple times does not initiate multiple closures:

```java
engine.closeOutbound();
```

This call initiates the outbound shutdown process; it does not write bytes to the socket itself. The application still must call `wrap()` to obtain the TLS record containing `close_notify`, then pass the generated bytes to the transport.

After calling `closeOutbound()`, do not continue sending new application data through the engine. Subsequent `wrap()` calls serve to complete control data needed for the shutdown process.

## 5. `wrap()` emits the close alert

`SSLEngine` produces outbound data only when the application calls `wrap()`. Once outbound is closed, call `wrap()` with an empty source so the engine emits remaining control data:

```java
engine.closeOutbound();

ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOut = ByteBuffer.allocate(
    engine.getSession().getPacketBufferSize()
);

while (!engine.isOutboundDone()) {
    networkOut.clear();
    SSLEngineResult result = engine.wrap(empty.duplicate(), networkOut);

    if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
        networkOut = enlarge(networkOut);
        continue;
    }

    networkOut.flip();
    enqueueForSocketWrite(networkOut);
    runDelegatedTasksIfNeeded(engine, result.getHandshakeStatus());

    if (result.getStatus() == SSLEngineResult.Status.CLOSED) {
        break;
    }
    if (result.bytesConsumed() == 0 && result.bytesProduced() == 0
            && result.getHandshakeStatus()
                == SSLEngineResult.HandshakeStatus.NEED_UNWRAP) {
        return; // Chờ dữ liệu peer trong event loop, không lặp bận.
    }
}
```

`enlarge()` and `enqueueForSocketWrite()` are transport-layer helpers: the first helper increases buffer capacity while retaining needed data; the second copies remaining bytes in the flipped buffer into the socket write queue. This is a skeleton for an event loop, not a complete standalone runnable program. The `NEED_UNWRAP` branch returns control to the event loop to wait for peer data instead of spinning without progress.

Do not discard `networkOut` after `wrap()`. If `close_notify` bytes have not been completely written and the application closes the socket, the peer may only see TCP EOF and consider the session abruptly severed.

## 6. Distinguishing `isOutboundDone()` from finishing all socket writes

`isOutboundDone()` reflects the state of `SSLEngine`: the engine has no more outbound data to generate. It does not prove that all generated bytes have been written by the socket to the peer.

For example with non-blocking `SocketChannel`, a `write()` call may write partially or write zero bytes because the socket is not ready. The remaining portion must be kept in the write queue and sent next when the channel is writable.

Therefore, track separately:

- Whether the engine has finished producing `close_notify`.
- Whether the ciphertext buffer still holds pending bytes.
- Whether the transport has finished writing all outbound TLS bytes.

Only when both the engine and the transport queue are done can the outbound direction be considered flushed from the application.

## 7. Receiving `close_notify` via `unwrap()`

The peer sends `close_notify` as a TLS record. The application receives bytes from the socket, puts them into the network input buffer, and calls `unwrap()`:

```java
networkIn.flip();
SSLEngineResult result = engine.unwrap(networkIn, applicationIn);
networkIn.compact();

if (result.getStatus() == SSLEngineResult.Status.CLOSED) {
    // Peer đã đóng chiều gửi TLS.
    // Không chờ thêm application data từ peer.
}
```

When `unwrap()` returns `CLOSED`, the engine has received a valid inbound closure notification. Stop processing new application data from the peer. If our outbound direction is not yet closed, the application typically needs to call `closeOutbound()` to send a response alert before ending the transport.

Do not confuse `CLOSED` with `BUFFER_UNDERFLOW`: underflow means the current buffer does not yet have enough of a TLS record to process and needs more bytes from the socket.

## 8. `closeInbound()` and the meaning of EOF

`closeInbound()` informs the engine that the application will receive no more TLS data. If the engine has not received `close_notify` from the peer, the method throws `SSLException` to report that the inbound direction ended uncleanly:

```java
try {
    engine.closeInbound();
} catch (SSLException e) {
    // Peer/transport kết thúc mà không có close_notify hợp lệ.
    // Ghi nhận truncation hoặc kết nối bị cắt theo chính sách ứng dụng.
}
```

Do not call `closeInbound()` as an unconditional cleanup step and then ignore the exception. If the peer has not sent `close_notify`, this error may indicate that application data was truncated mid-message.

Once `unwrap()` has received the alert and returned `CLOSED`, inbound has already been marked complete by the engine; there is no need to call `closeInbound()` to simulate receiving the alert. This method is also idempotent if inbound is already closed.

## 9. TCP EOF does not equal TLS `close_notify`

TCP EOF only indicates the transport has no more bytes to read. It does not prove the peer terminated TLS per protocol. Before handling EOF, consume all remaining bytes in the network input buffer and call `unwrap()` to process the final complete record. Afterward:

1. Check `engine.isInboundDone()`.
2. If inbound is already complete after receiving `close_notify`, this is a valid inbound termination.
3. If inbound is not yet complete and policy requires verifying the peer close alert, call `closeInbound()` so the engine confirms the missing alert. If the application initiated shutdown and the specification/protocol allows not waiting for a response alert, apply that policy explicitly.
4. Handle `SSLException` as an unclean close / truncation error.
5. Do not treat application data received before EOF as complete if the protocol has not verified application-layer framing or integrity.

Oracle JSSE notes that the party that actively called `closeOutbound()` may, in certain cases under the TLS specification, not need to wait for the corresponding close alert from the peer. If the application adopts that policy, clearly document it as a one-way protocol close and do not report it as proof of receiving a close alert from the peer. If the application requires verifying clean peer closure, call `closeInbound()` after processing all received bytes and treat `SSLException` as an error/truncation signal.

## 10. Closing one direction and continuing the other

TLS allows one direction to end before the other. After A sends `close_notify`, B knows A will send no more data on that outbound direction. With TLS 1.3, B's outbound direction remains independent and B may continue sending if the application protocol permits; data received after A's closure alert must be ignored. With TLS 1.2, closure rules require the receiver to respond with `close_notify` and close the connection immediately, discarding pending writes.

This is useful for request/response protocols or protocols with one-way terminating messages. However, the application must distinguish:

- TLS outbound is closed.
- TLS inbound is closed.
- The application protocol has completed.
- The TCP transport is closed.

Do not use `isOutboundDone()` as the sole condition for releasing the entire bidirectional connection.

## 11. Common state table

| `isOutboundDone()` | `isInboundDone()` | Interpretation |
| --- | --- | --- |
| `false` | `false` | Both TLS directions are still active |
| `true` | `false` | Outbound direction closed; can still receive from peer |
| `false` | `true` | Peer closed its outbound direction; application can still send |
| `true` | `true` | Both TLS directions complete; also check write queue before closing transport |

These are engine states, not business states. The application must also account for unconsumed application buffer data, unwritten ciphertext, and running background tasks.

## 12. `SSLEngineResult.Status` values

Each time `wrap()` or `unwrap()` returns `SSLEngineResult`, handle its status:

| Status | Meaning | Handling direction |
| --- | --- | --- |
| `OK` | Operation progressed or completed validly | Check bytes consumed/produced and handshake status |
| `BUFFER_OVERFLOW` | Destination buffer lacks space | Increase destination capacity and retry |
| `BUFFER_UNDERFLOW` | Source lacks enough bytes for next record (common in `unwrap()`) | Read more data into network input buffer |
| `CLOSED` | Engine closed the relevant direction during the operation | Stop application data in that direction and complete alert/transport handling |

Do not treat every status as `OK`. In particular, ignoring `CLOSED` can cause the application to keep waiting for data that will never be valid.

## 13. Handshake status and delegated tasks during shutdown

`SSLEngineResult.getHandshakeStatus()` describes the next TLS work:

- `NEED_WRAP`: need to call `wrap()` to generate TLS control records.
- `NEED_UNWRAP`: need to receive more bytes and call `unwrap()`.
- `NEED_TASK`: run delegated tasks provided by the engine.
- `FINISHED`: handshake just completed in the current operation.
- `NOT_HANDSHAKING`: currently no handshake step pending.

During shutdown, handle handshake status per the event loop's state machine. If the engine requests delegated tasks, fetch tasks via `getDelegatedTask()` and run them per the application's executor model. Do not skip tasks and wait for `NEED_WRAP`/`NEED_UNWRAP` to disappear on its own.

## 14. Non-blocking reading and writing

With a non-blocking `SocketChannel`, `read()` and `write()` can make partial progress. The event loop must maintain buffers across callbacks:

```text
Socket readable
   -> đọc byte vào networkIn
   -> flip networkIn
   -> engine.unwrap(...)
   -> compact networkIn
   -> xử lý applicationIn

Engine cần gửi record
   -> engine.wrap(...)
   -> flip networkOut
   -> đưa vào write queue

Socket writable
   -> ghi phần networkOut còn lại
   -> giữ buffer nếu write chưa hết
   -> chỉ bỏ buffer khi đã ghi hết
```

When starting outbound shutdown, `close_notify` goes through the same write queue. Do not create a separate write path that could reorder the alert relative to previously wrapped application data.

## 15. Do not close the socket before flushing the alert

A common mistake:

```java
engine.closeOutbound();
channel.close(); // Sai: có thể làm mất close_notify chưa được ghi.
```

`closeOutbound()` only changes engine state. The alert must be generated with `wrap()` and the ciphertext must be completely written. Closing the channel immediately after this call can turn an intended graceful close into an abrupt transport termination.

## 16. Do not send application data after initiating outbound shutdown

After calling `closeOutbound()`, do not enqueue further application data onto the outbound direction. If the application still needs to send a final message, send and wrap that message before initiating shutdown.

A sensible order:

1. Finish the final message per the application protocol.
2. Wrap and enqueue all ciphertext of the message into the write queue.
3. Call `closeOutbound()`.
4. Wrap `close_notify`.
5. Write the write queue in order.

This order ensures the final application data appears before the closure alert on the same TLS direction.

## 17. Peer sends `close_notify` first

When the peer closes its outbound direction first, the application receives `CLOSED` from `unwrap()`. Afterward:

- Do not expect further new application data from the peer; discard data arriving after the closure alert.
- Finish processing already decrypted data remaining in the application buffer.
- Depending on TLS version and application protocol, decide when to close outbound; when ending the local outbound direction, call `closeOutbound()` to send your own alert.
- Flush all pending ciphertext.
- Close the transport when no data or work remains to be processed.

Do not continue waiting for a new request on an already closed inbound direction. If the application needs a new connection, create a new TLS connection with its own lifecycle.

## 18. Application initiates shutdown first

When the application decides to terminate:

1. Stop accepting new application work for the connection.
2. Finish or gracefully cancel in-flight responses.
3. Call `closeOutbound()`.
4. Continue driving `wrap()` and flush the alert.
5. Keep reading the socket to receive final data and the peer's `close_notify`.
6. Once inbound closes or the wait timeout expires, apply the termination policy.

Do not block the event loop waiting for the peer if the architecture uses one thread managing many connections. Instead, store shutdown state and continue processing readable/writable events.

## 19. Timeout for graceful shutdown

The peer may fail to send `close_notify`, hang, or lose connectivity. The application should have a wait deadline for closing:

- Start a timer when sending local `close_notify`.
- Continue reading and processing TLS records during the wait period.
- If the peer alert arrives, mark inbound complete.
- If time expires before inbound closes, record a shutdown timeout/truncation per policy.
- Clean up the transport and remaining resources.

A timeout does not turn an alert-less close into a graceful shutdown. It only limits how long resources are held and helps the system recover.

## 20. TLS 1.3 and closing the outbound direction

TLS 1.3 uses `close_notify` to notify that the sender will send no more messages on its outbound direction. This alert does not automatically close the receiver's local outbound direction; the two directions are independent. The receiver may continue sending per the application protocol, but must discard data received after the peer's closure alert and send its own `close_notify` before closing its outbound direction.

TLS 1.2 has different rules: the recipient of `close_notify` must respond with its own `close_notify` and close the connection immediately, discarding pending writes. Therefore, do not apply TLS 1.2 shutdown behavior to TLS 1.3 or vice versa. Determine the actual negotiated TLS version before choosing the shutdown policy.

Do not confuse `close_notify` with other warning alerts or with TCP FIN. Applications should let `SSLEngine` produce and process alerts rather than manually assembling TLS records or writing alert bytes directly to the socket.

## 21. Preserving the final application data

TLS shutdown only indicates the outbound direction has no further TLS application data. It does not by itself confirm that the final business operation was successfully processed at the peer.

When sending a final transaction, command, or record, use an application-protocol acknowledgment before closing TLS when the business logic requires confirmation. For example:

- Send request.
- Receive response/ack with correlation ID.
- Confirm business outcome.
- Only then initiate TLS shutdown.

This prevents the application from mistaking "wrote bytes to socket" for "peer processed the transaction".

## 22. Testing shutdown properly

A test suite for `SSLEngine` should cover:

1. Client actively calls `closeOutbound()`, server receives `CLOSED`.
2. Server sends `close_notify` in response, client receives `CLOSED`.
3. Both sides call `closeOutbound()` nearly simultaneously.
4. With TLS 1.3, client closes outbound yet continues reading final responses from server if the application protocol permits.
5. Network output buffer writes partially then continues on a later writable event.
6. Destination buffer is too small and `wrap()` returns `BUFFER_OVERFLOW`.
7. Network input lacks a complete record and `unwrap()` returns `BUFFER_UNDERFLOW`.
8. TCP EOF arrives before `close_notify`, `closeInbound()` reports `SSLException`.
9. Peer fails to respond with a closure alert and shutdown timeout triggers.
10. Final application data is wrapped before `close_notify` and preserves exact order.

Testing with two `SSLEngine`s in memory can validate the state machine without opening real sockets. However, integration tests with `SocketChannel` are still needed to check real partial read/write, EOF, and backpressure.

## 23. Two-engine in-memory test model

In tests, ciphertext output from engine A can be wired into network input of engine B and vice versa:

```text
Engine A.wrap()  -> bytesAB -> Engine B.unwrap()
Engine B.wrap()  -> bytesBA -> Engine A.unwrap()
```

After the handshake completes, call `closeOutbound()` on one side in turn, drive `wrap()` until the alert is produced, transfer ciphertext to the peer, and drive `unwrap()` until `CLOSED` is received. Repeat for the remaining direction.

When writing test helpers, you must handle `BUFFER_OVERFLOW`, `BUFFER_UNDERFLOW`, `NEED_TASK`, and buffer compact/flip just as in a production event loop. If a helper only assumes each wrap/unwrap processes all data, tests may miss buffer bugs.

## 24. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Calling `closeOutbound()` then closing socket immediately | Peer does not receive `close_notify` | Wrap alert and flush ciphertext first |
| Thinking `isOutboundDone()` means socket has finished writing | Loses bytes still in write queue | Track engine and transport state separately |
| Waiting only for TCP EOF | Cannot verify TLS close alert | Handle `CLOSED` from unwrap and check inbound |
| Ignoring `SSLException` from `closeInbound()` | May accept truncated data | Classify truncation and apply policy |
| Confusing `BUFFER_UNDERFLOW` with `CLOSED` | Stops reading too early | Underflow needs more bytes; Closed is shutdown state |
| Sending application data after `closeOutbound()` | Violates shutdown ordering | Send final data before initiating shutdown |
| Not reading peer alert after closing outbound | Connection does not complete both ways | Continue driving inbound |
| Skipping delegated tasks | Engine makes no progress | Run tasks via executor and resume state machine |
| Partial socket write then discarding buffer | TLS record gets severed | Keep remainder in write queue |
| Not setting a shutdown timeout | Connection holds resources indefinitely | Use deadline and cleanup |
| Treating TLS alert as business acknowledgment | Can lose final transaction | Use application-layer acknowledgment |

## 25. Practice exercises

### Exercise 1: Closing the outbound direction

**Question:** After `engine.closeOutbound()`, why must `wrap()` still be called?

**Answer:** `closeOutbound()` only initiates the closing state. `wrap()` is what generates the ciphertext containing TLS `close_notify` to send to the peer.

### Exercise 2: Receiving the alert

**Question:** What does `unwrap()` returning `SSLEngineResult.Status.CLOSED` indicate?

**Answer:** The engine has received a valid inbound closure alert; the peer will send no further application data on that direction.

### Exercise 3: Abrupt TCP EOF

**Question:** Socket EOF arrives while `isInboundDone()` is still false. What should the application do?

**Answer:** Call `closeInbound()` and handle `SSLException` if the peer has not sent `close_notify`; do not assume by default that it is a clean close.

### Exercise 4: Two independent directions

**Question:** After inbound has closed, can the application still send data?

**Answer:** Possible, if outbound has not closed and the application protocol permits.

### Exercise 5: Partial write

**Question:** `isOutboundDone()` is already true but `networkOut` still has bytes. Can the socket be closed yet?

**Answer:** Not yet. The engine will not produce new data, but already produced ciphertext must be written completely.

### Exercise 6: Alert and business logic

**Question:** Does receiving `close_notify` prove the final request was successfully processed?

**Answer:** No. An acknowledgment or response per the application protocol is required.

## 26. Principles for applying in modern Java

1. Treat inbound and outbound as two independent TLS states.
2. Use `closeOutbound()` to initiate closing the outbound direction.
3. Continue `wrap()` to emit `close_notify`; do not manually construct TLS alerts with raw bytes.
4. Write all pending ciphertext before closing the transport.
5. Use `unwrap()` and status `CLOSED` to recognize the peer has closed its outbound direction.
6. If transport hits EOF before the alert, verify buffered bytes; call `closeInbound()` and handle `SSLException` if policy requires a peer close alert.
7. Do not use `isOutboundDone()` in place of socket write queue state.
8. Handle `BUFFER_OVERFLOW`, `BUFFER_UNDERFLOW`, handshake status, and delegated tasks in the event loop.
9. Set a timeout for graceful shutdown and clean up resources when the peer is unresponsive.
10. Do not send application data after outbound has started closing.
11. Use application-layer acknowledgments when needing confirmation that final data was processed.
12. Test one-way closing, simultaneous closing, partial writes, abrupt EOF, and timeouts.

`SSLEngine` gives applications fine-grained control over the TLS lifecycle, yet also requires applications to properly coordinate engine state with buffer and transport state. Closing each direction with `close_notify`, verifying the peer's alert, and distinguishing TLS shutdown from TCP EOF prevent losing trailing data or accepting a mid-stream truncated session.

## API reference documentation

- [SSLEngine — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html)
- [SSLEngineResult — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html)
- [SSLSession — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSession.html)
- [RFC 8446, section 6.1 — TLS 1.3 Closure Alerts](https://www.rfc-editor.org/rfc/rfc8446.html#section-6.1)
- [RFC 5246, section 7.2.1 — TLS 1.2 Closure Alerts](https://www.rfc-editor.org/rfc/rfc5246.html#section-7.2.1)
