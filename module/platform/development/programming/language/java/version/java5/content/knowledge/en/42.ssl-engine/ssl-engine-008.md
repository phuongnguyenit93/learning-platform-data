# SSLEngineResult.HandshakeStatus.FINISHED and Handshake Completion

## 1. What point does FINISHED mark?

`SSLEngine` is a low-level TLS API in Java that allows applications to coordinate reading and writing encrypted data themselves via `wrap()` and `unwrap()`. This API is useful in servers or clients using non-blocking I/O, selectors, and socket channels.

During the TLS handshake, the engine exchanges control messages to negotiate the session, authenticate the peer, and establish keys. When a call to `wrap()` or `unwrap()` causes the handshake to complete, `SSLEngineResult.getHandshakeStatus()` of that result may be `FINISHED`.

`FINISHED` is a state transition signal: the handshake has just completed as a result of this I/O operation. The application can transition the connection to the application data exchange phase after processing all pending output data and necessary authentication conditions.

A very important point: `FINISHED` only appears on the `SSLEngineResult` returned by `wrap()` or `unwrap()`. `SSLEngine.getHandshakeStatus()` does not return `FINISHED`; after the handshake completes, this method usually returns `NOT_HANDSHAKING`.

This lesson focuses on how to recognize the completion signal, coordinate the handshake in a non-blocking loop, handle delegated tasks and buffers, and then safely transition to exchanging application data. `SSLEngine` was introduced in Java 5 and remains the standard API in modern JDKs, where applications should configure TLS 1.2/1.3 and appropriate certificate policies.

## 2. Distinguishing HandshakeStatus and Status

`SSLEngineResult` contains two independent statuses:

| Status | Enum | Answers the question |
| --- | --- | --- |
| I/O operation result | `SSLEngineResult.Status` | How did wrap/unwrap process data? |
| Handshake progress | `SSLEngineResult.HandshakeStatus` | After this operation, what does the handshake need to do next? |

Values of `SSLEngineResult.Status`:

- `OK`: operation completed under current conditions.
- `BUFFER_UNDERFLOW`: input data is insufficient to process a TLS record.
- `BUFFER_OVERFLOW`: destination buffer lacks space.
- `CLOSED`: engine has closed the corresponding processing direction.

Basic handshake status values:

- `NEED_WRAP`: need to call `wrap()` to produce TLS data to send to the peer.
- `NEED_UNWRAP`: need to receive more TLS data and call `unwrap()`.
- `NEED_TASK`: need to run delegated tasks provided by the engine.
- `FINISHED`: the just-performed wrap/unwrap operation completed the handshake.
- `NOT_HANDSHAKING`: currently no handshake is in progress.

Do not confuse `Status.OK` with `HandshakeStatus.FINISHED`. An operation can return `OK` while the handshake still requires additional steps. Likewise, `CLOSED` describes a closing state, not a signal of handshake success.

## 3. FINISHED only appears on wrap/unwrap results

The following code snippet illustrates how to observe the signal:

~~~java
SSLEngineResult result = engine.unwrap(
        encryptedInput, applicationOutput);

if (result.getHandshakeStatus()
        == SSLEngineResult.HandshakeStatus.FINISHED) {
    System.out.println("TLS handshake completed");
}
~~~

If calling next:

~~~java
SSLEngineResult.HandshakeStatus current =
        engine.getHandshakeStatus();
~~~

then right after the handshake completes, the value is typically `NOT_HANDSHAKING`. Do not write logic waiting for `engine.getHandshakeStatus() == FINISHED` because that condition will not occur per the API contract.

Check `getHandshakeStatus()` on every `wrap()` and `unwrap()` result while the handshake may complete. Do not check only after `unwrap()`: depending on message order and provider, the operation that completes the handshake can be either `wrap()` or `unwrap()`.

## 4. Starting the handshake

The application can explicitly call `beginHandshake()` after configuring mode and SSL parameters:

~~~java
SSLEngine engine = sslContext.createSSLEngine(
        "service.example.test", 443);

engine.setUseClientMode(true);
engine.beginHandshake();

SSLEngineResult.HandshakeStatus status =
        engine.getHandshakeStatus();
~~~

Client/server mode and necessary configurations must be set before the handshake starts. For a server, the engine is typically configured in server mode and may enable requiring client certificates depending on policy.

`beginHandshake()` starts the handshake explicitly. Some engine usage flows can trigger the handshake implicitly via the first I/O operation, but initiating explicitly makes the state machine easier to coordinate and test.

After `beginHandshake()`, do not assume status is always one fixed value. The engine may ask for wrap, unwrap, or delegated tasks depending on client/server role, TLS version, and provider.

## 5. General handshake lifecycle

The handshake is a two-way exchange sequence, not a single call:

1. The application starts the handshake or the engine starts automatically when I/O begins.
2. The engine requests `NEED_WRAP` to generate TLS messages to send.
3. The application sends all generated bytes, even when the channel writes only partially.
4. The engine requests `NEED_UNWRAP` to receive and process data from the peer.
5. The engine may request `NEED_TASK` to run verification or auxiliary processing work.
6. Wrap, unwrap, and task steps continue until a result reports `FINISHED`.
7. The application records handshake completion, checks session/peer policy, and transitions to application data.

A simplified diagram:

~~~mermaid
flowchart TD
    A[beginHandshake] --> B{HandshakeStatus}
    B -->|NEED_WRAP| C[wrap tạo TLS bytes]
    C --> D[Gửi hết bytes còn pending]
    D --> F
    B -->|NEED_UNWRAP| E[Nhận bytes và unwrap]
    E --> F{Result.HandshakeStatus}
    F -->|FINISHED| H[Handshake hoàn tất]
    F -->|Khác| B
    B -->|NEED_TASK| G[Chạy delegated tasks]
    G --> B
    B -->|NOT_HANDSHAKING| I[Không có handshake đang chạy]
    H --> J[Kiểm tra session và chính sách peer]
    J --> K[Application data]
~~~

The diagram illustrates the idea. An actual loop must also handle buffer overflow/underflow, channel partial I/O, connection closing, and TLS errors.

## 6. NEED_WRAP: generating TLS data to send

When `getHandshakeStatus()` returns `NEED_WRAP`, the application calls `wrap()`. During the handshake phase, the source application buffer is usually an empty buffer because the engine is generating TLS control messages:

~~~java
ByteBuffer emptyApplicationData = ByteBuffer.allocate(0);
ByteBuffer networkOutput = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(
        emptyApplicationData, networkOutput);
~~~

`wrap()` reads data from the source buffer and writes encrypted TLS data into the destination buffer. After the call, the output buffer is in write mode; it must be `flip()`ped before sending over the channel.

~~~java
networkOutput.flip();

while (networkOutput.hasRemaining()) {
    int written = socketChannel.write(networkOutput);

    if (written == 0) {
        // Giữ networkOutput ở read mode và chờ channel sẵn sàng ghi.
        break;
    }
}

if (!networkOutput.hasRemaining()) {
    networkOutput.clear();
}
~~~

This illustrates partial write handling. With a non-blocking channel, if unsent bytes remain, the buffer must be kept in read mode and registered to wait for the writable event; do not clear the buffer or invoke a new wrap that overwrites pending TLS data.

After every wrap call, check both `result.getStatus()` and `result.getHandshakeStatus()`. If the result's handshake status is `FINISHED`, record that the handshake has completed even if the signal appeared on a wrap operation.

## 7. NEED_UNWRAP: receiving and decrypting TLS data

When the engine requests `NEED_UNWRAP`, the application needs TLS bytes from the peer and calls `unwrap()`:

~~~java
networkInput.flip();

SSLEngineResult result = engine.unwrap(
        networkInput, applicationInput);

networkInput.compact();
~~~

Before calling `unwrap()`, network input must be in read mode. After processing, `compact()` retains unconsumed bytes and switches the buffer to write mode to continue reading new data.

If `Status.BUFFER_UNDERFLOW`, currently available data is insufficient to process a record. Keep the unconsumed bytes, read more from the channel, then retry. If the buffer runs out of space, grow it based on session packet buffer size and preserve existing bytes.

If `Status.BUFFER_OVERFLOW`, the destination application buffer lacks room for the generated plaintext. Grow the destination buffer capacity, preserve existing content if needed, and continue processing per engine result.

When `unwrap()` returns `FINISHED` in handshake status, the handshake just completed as a result of that unwrap call. Do not ignore this signal simply because the operation also has plaintext data or other I/O state to process.

## 8. NEED_TASK: running delegated tasks

The engine may return `NEED_TASK` when it needs the application to perform auxiliary work. Use `getDelegatedTask()` to retrieve each task:

~~~java
Runnable task;

while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
~~~

Tasks may perform work such as certificate checking or provider-dependent processing. Tasks delegated by the engine must be run before continuing the handshake per the new status.

Running inline suits small programs or demos. In a non-blocking server, potentially time-consuming work should not run on the selector thread because it blocks handling of other connections. Tasks can be submitted to an executor, marking the engine as waiting and only resuming engine coordination after the tasks have completed.

Do not arbitrarily run delegated tasks in parallel without ordering guarantees from the design/provider. The simple and predictable approach is to execute them in the order retrieved, then read `engine.getHandshakeStatus()` again.

## 9. Recognizing FINISHED after every engine operation

A small helper centralizes detection logic:

~~~java
private boolean handshakeComplete;

private void processResult(
        SSLEngine engine,
        SSLEngineResult result) {

    if (result.getHandshakeStatus()
            == SSLEngineResult.HandshakeStatus.FINISHED) {

        handshakeComplete = true;

        SSLSession session = engine.getSession();
        System.out.println("Protocol: " + session.getProtocol());
        System.out.println("Cipher suite: " + session.getCipherSuite());
    }
}
~~~

Call the helper after every `wrap()` or `unwrap()`. Do not call it in only one branch because the handshake can complete in the other operation.

If the application actively initiates a new handshake as supported by protocol/provider, the tracking flag must be reset before starting that cycle. In modern application design, creating a new TLS connection is usually preferred over relying on renegotiation to change identity or policy.

A boolean flag is only a minimal example. In real servers, handshake status should reside in a dedicated state object for each connection and be updated only by the thread owning that engine.

## 10. FINISHED does not mean everything for the connection is done

`FINISHED` confirms the current handshake just completed. It does not by itself guarantee:

- The application has authenticated identity at the business layer.
- The user is authorized to call every API.
- Application data has already been sent or received.
- All output bytes sitting in the network buffer have finished writing.
- The connection will never have more TLS control messages.
- The application has finished handling all errors or close events.

After FINISHED, finish sending any remaining pending TLS bytes, verify the application's security conditions, and only then transition the connection state to application-ready.

TLS verifies the peer based on TrustManager configuration and certificate policy. For clients connecting over HTTPS, hostname verification must also be enabled properly; do not infer that the hostname has been verified solely from handshake success. On modern JDKs, configure the appropriate endpoint identification algorithm, such as `HTTPS`, via SSLParameters before the handshake.

## 11. Reading the session after handshake completion

After receiving FINISHED, `engine.getSession()` provides the negotiated session:

~~~java
SSLSession session = engine.getSession();

String protocol = session.getProtocol();
String cipherSuite = session.getCipherSuite();

System.out.println("TLS protocol: " + protocol);
System.out.println("Cipher suite: " + cipherSuite);
~~~

This information is useful for controlled diagnostic logging and operational metrics. Do not log sensitive data such as keys, secrets, or full certificates/personal identifiers unnecessarily.

If peer certificates need to be read, the API can throw `SSLPeerUnverifiedException` when the peer has not been authenticated per session configuration. Handle that case instead of assuming every connection has a client certificate.

Checking the session should follow application policy: allowed protocols, allowed cipher suites, peer identity, and additional authentication requirements. Do not hardcode an old cipher suite simply because it appears in examples.

## 12. Certificate verification, hostname, and application authorization are separate steps

A successful handshake indicates the TLS engine completed the protocol under the current configuration. Authentication quality depends on TrustManager, KeyManager, SSLParameters, and how the application creates the engine.

For client connections:

- Use a trust store and TrustManager from managed trust sources.
- Enable hostname verification per protocol intent, especially for HTTPS.
- Do not disable certificate checking as a "quick fix" for handshake failures.
- Do not treat the IP address/hostname passed to `createSSLEngine()` as automatically verified if endpoint identification has not been configured.

For servers requiring client authentication, configure need-client-auth or want-client-auth before the handshake per policy. After the handshake, the application layer still must map the authenticated principal/certificate to access permissions. TLS authentication does not replace authorization.

`SSLParameters.setEndpointIdentificationAlgorithm()` exists on JDKs from Java 7 onward; when compiling Java 5-compatible source, do not call this method directly. On modern JDKs, configure it before starting the handshake.

## 13. Distinguishing FINISHED from NOT_HANDSHAKING

Two statuses are related yet carry different meanings:

| Value | Source | Meaning |
| --- | --- | --- |
| `FINISHED` | `SSLEngineResult.getHandshakeStatus()` | The wrap/unwrap call just completed the handshake |
| `NOT_HANDSHAKING` | `SSLEngine.getHandshakeStatus()` or result | Currently no handshake is in progress |

`NOT_HANDSHAKING` can also appear before the handshake is started. Therefore, looking at this status alone is not enough to know whether the handshake ever succeeded.

The application should track the FINISHED event to know the initial transition. When needing to distinguish "not started" from "completed", store an explicit connection state, such as `NEW`, `HANDSHAKING`, `APPLICATION_READY`, `CLOSING`, `CLOSED`.

Do not use a single check `getHandshakeStatus() == NOT_HANDSHAKING` to allow sending sensitive data if the application has never confirmed FINISHED and verified peer policy.

## 14. Buffer sizes and handling overflow/underflow

`SSLSession` provides suggested buffer sizes:

- `getPacketBufferSize()` for buffers holding encrypted TLS records.
- `getApplicationBufferSize()` for buffers holding plaintext after unwrap.

These sizes are suggestions for minimum sizes fitting the current session; the application still must handle overflow/underflow results because records, providers, or protocol state may require adjustments.

Handling patterns:

- When wrap returns BUFFER_OVERFLOW, grow the network output buffer, keep necessary data, and retry.
- When unwrap returns BUFFER_UNDERFLOW, compact network input, read more bytes, then retry.
- When unwrap returns BUFFER_OVERFLOW, grow the application output buffer without losing already produced plaintext.
- Do not assume one read corresponds to exactly one TLS record.
- Do not assume one write sends all data generated by wrap.

FINISHED is a handshake status independent of these buffer situations. Even when an operation returns FINISHED, the application still must properly manage remaining output bytes.

## 15. Partial I/O in non-blocking channels

`SocketChannel.write()` may write only part of a buffer or return 0. `SocketChannel.read()` may return 0 when no data is currently available. This is normal in non-blocking I/O.

When wrap produces TLS bytes:

1. Flip the network output buffer.
2. Write until the buffer is empty or the channel can write no more.
3. If bytes remain, keep the buffer in read mode and wait for OP_WRITE.
4. Only clear/compact after pending data has been fully sent per buffer rules.
5. Only then continue wrapping if required by the state machine.

When receiving TLS bytes:

1. Read into the network input buffer in write mode.
2. Flip before unwrapping.
3. Unwrap and check bytes consumed/produced.
4. Compact to retain unconsumed bytes.
5. On underflow, wait for more data; on overflow, grow the destination buffer.

Do not discard unsent TLS data upon receiving FINISHED. The handshake may be protocol-complete while some bytes produced by wrap are still waiting for the channel to write.

## 16. Transitioning from handshake to application data

After receiving FINISHED and completing policy checks, the engine can process application data using the same two operations:

- Send plaintext via `wrap()`, taking TLS ciphertext from network output.
- Receive TLS ciphertext via `unwrap()`, taking plaintext from application output.

Example of sending application data after the handshake completes:

~~~java
if (!handshakeComplete) {
    throw new IllegalStateException(
            "TLS handshake is not complete");
}

ByteBuffer applicationData = ByteBuffer.wrap(
        new byte[] { 80, 73, 78, 71 });

SSLEngineResult result = engine.wrap(
        applicationData, networkOutput);
~~~

This is only the core of the wrap operation; you still must handle status, handshake status, buffers, and partial channel writes as in previous sections.

Do not send plaintext directly over the socket channel once using SSLEngine. All application data must pass through wrap/unwrap to be encrypted/decrypted under the TLS session.

## 17. TLS 1.3 and post-handshake messages

In modern JDKs, TLS 1.3 has some control messages that can appear after the initial handshake, such as KeyUpdate or post-handshake authentication in supported configurations. Therefore, FINISHED marks completion of the handshake currently being processed; it does not mean the engine will not need to process TLS control traffic over the connection's lifetime.

JDK 9 added `SSLEngineResult.HandshakeStatus.NEED_UNWRAP_AGAIN`. This status requests calling unwrap again without waiting for more network data, because the engine still has internal data to process. This status was added after Java 5; Java 5-compatible code cannot reference this enum constant, but a state machine running on modern JDKs must handle it if returned by the provider.

When multiple JDKs must be supported, isolate version-compatibility logic or use appropriate libraries/protocol adapters. Do not treat `NOT_HANDSHAKING` after FINISHED as a reason to ignore all future TLS operations.

## 18. Closing the connection differs from handshake completion

`FINISHED` is not a closed state. A TLS connection is typically closed in an orderly manner with `closeOutbound()` to request sending close_notify:

~~~java
engine.closeOutbound();

ByteBuffer empty = ByteBuffer.allocate(0);
SSLEngineResult closeResult = engine.wrap(
        empty, networkOutput);

// Flip và gửi hết networkOutput theo quy tắc partial write.
// Nếu cần tạo thêm close data, gọi wrap tiếp sau khi buffer đã được drain.
~~~

Upon receiving closure data from the peer, `unwrap()` may return `SSLEngineResult.Status.CLOSED`. The application needs to finish inbound/outbound handling per policy and close the channel when appropriate.

If the peer cuts TCP abruptly without sending TLS close_notify, `closeInbound()` can report `SSLException` depending on state. Do not treat TCP socket closure as proof that TLS shutdown completed safely.

Handshake completion, application data completion, and TLS close_notify are three distinct milestones in a connection's lifecycle.

## 19. Handling handshake errors

A handshake can fail due to untrusted certificates, incompatible protocols/ciphers, record errors, peer closing the connection, or failed delegated tasks.

Handling principles:

- Catch `SSLException` around beginHandshake, wrap, and unwrap.
- Do not continue sending application data after a handshake error.
- Record error type and connection state without logging secrets.
- Close the connection appropriately; do not reuse a failed engine as if the handshake were still valid.
- Do not disable certificate verification or downgrade protocols to bypass errors.
- Distinguish trust/hostname configuration errors from network errors and protocol errors.

`SSLEngineResult.Status.CLOSED` does not mean handshake success. If the engine closes before FINISHED, the connection has not reached the application-ready state.

## 20. A simple state object for tracking the handshake

In an application with many connections, each engine needs its own state:

~~~java
public final class TlsConnectionState {
    private final SSLEngine engine;
    private boolean handshakeComplete;
    private boolean closing;

    public TlsConnectionState(SSLEngine engine) {
        this.engine = engine;
        this.handshakeComplete = false;
        this.closing = false;
    }

    public void begin() throws SSLException {
        handshakeComplete = false;
        engine.beginHandshake();
    }

    public void onEngineResult(SSLEngineResult result) {
        if (result.getHandshakeStatus()
                == SSLEngineResult.HandshakeStatus.FINISHED) {
            handshakeComplete = true;
        }

        if (result.getStatus() == SSLEngineResult.Status.CLOSED) {
            closing = true;
        }
    }

    public boolean isHandshakeComplete() {
        return handshakeComplete;
    }

    public boolean isClosing() {
        return closing;
    }
}
~~~

This state object only illustrates recording events. A full implementation also needs network buffers, delegated task scheduling, channel read/write state, errors, timeouts, and connection closing policy.

Placing the state object per connection avoids a single static handshake flag shared across multiple engines. Only the thread owning the connection should update state, or access must be explicitly synchronized.

## 21. Thread safety and SSLEngine ownership

`SSLEngine` is not designed for multiple threads to concurrently call wrap/unwrap and mutate state without synchronization. A common pattern is a single event loop owning the engine and the connection's buffers.

If delegated tasks run on an executor:

- Pause wrap/unwrap operations on the engine while tasks are running.
- Wait for tasks to finish before resuming reading handshake status.
- Do not let the selector thread and worker thread operate on the engine simultaneously.
- Pass completion results back to the event loop to update state.
- Do not share mutable ByteBuffers across threads without clear ownership/locking.

Do not run two unwrap calls concurrently on the same engine. Do not let one thread clear a network buffer while another thread is writing. Separate delegated tasks from the I/O event loop via controlled queues or completion callbacks.

## 22. Timeouts and stalled handshake progress

The handshake can make no progress if the peer stops sending data, the channel is not registered for the right events, or delegated tasks do not complete.

Production applications should have:

- Per-connection handshake timeout.
- Limits on input data size and retry counts.
- Monitoring of delegated task wait times.
- Limits on concurrently handshaking connections.
- Backpressure when network output is still pending.
- Metrics for handshake success/failure and completion duration.
- Cleanup of buffers, tasks, and channels upon timeout.

Timeouts do not replace status checks. When time expires, mark the connection failed, cancel/close resources per lifecycle, and do not transition it to application-ready.

## 23. Common mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Waiting for `engine.getHandshakeStatus() == FINISHED` | Never receives the event that way | Check `result.getHandshakeStatus()` |
| Confusing `Status.OK` with handshake success | Transitions to application data too early | Check HandshakeStatus separately |
| Checking FINISHED only after unwrap | Misses handshakes completing in wrap | Check every wrap/unwrap result |
| Treating NOT_HANDSHAKING as previously completed | Allows processing before handshake | Track the FINISHED event separately |
| Sending application data before confirming FINISHED | Data runs in the wrong phase | Only transition to application-ready after handshake |
| Clearing network output on partial channel write | Loses TLS bytes | Retain pending buffer until fully sent |
| Calling unwrap when input buffer is in write mode | Reads wrong data region | Flip before unwrap, compact after |
| Ignoring BUFFER_UNDERFLOW | Loses incomplete record bytes | Retain bytes and read more |
| Ignoring BUFFER_OVERFLOW | Loses data or loops infinitely | Grow destination buffer then continue |
| Ignoring delegated tasks | Handshake makes no progress | Run tasks and re-read status |
| Running slow tasks on selector thread | Blocks other connections | Offload and resume in a controlled manner |
| Thinking FINISHED verifies hostname | Could accept wrong peer | Enable appropriate endpoint identification |
| Thinking FINISHED means TLS connection is closed | Wrong connection lifecycle | Use close_notify and handle CLOSED separately |
| Sharing SSLEngine across multiple threads | Race conditions and protocol errors | One owner/event loop per engine |
| Not handling modern TLS states | Misses NEED_UNWRAP_AGAIN | Handle additional statuses on modern JDKs |

## 24. Practice exercise

A client uses `SSLEngine` in non-blocking mode to connect to a TLS server. After several wrap/unwrap calls, the engine returns `SSLEngineResult.Status.OK`, while `getHandshakeStatus()` of the result is still `NEED_UNWRAP`. On the next unwrap call, the result reports `FINISHED`.

**Questions:**

1. Why did the first result have Status.OK yet the handshake was not complete?
2. Which method provides FINISHED?
3. Why not wait for `engine.getHandshakeStatus()` to return FINISHED?
4. Does FINISHED appear only after unwrap?
5. What must be done when the engine returns NEED_WRAP?
6. What must be done when the engine returns NEED_UNWRAP?
7. When must delegated tasks be run?
8. Why must network output be kept when SocketChannel.write() writes partially?
9. How do BUFFER_UNDERFLOW and BUFFER_OVERFLOW differ?
10. After FINISHED, which session information should be checked?
11. Why is a successful handshake insufficient to allow the user to call every function?
12. How does TLS close_notify differ from FINISHED?
13. Why should one SSLEngine not be shared across multiple threads?
14. What does NEED_UNWRAP_AGAIN added in JDK 9 mean?

### Guided answers

1. Status describes the I/O operation; handshake status tells whether the engine still needs to exchange messages.
2. `SSLEngineResult.getHandshakeStatus()`.
3. `SSLEngine.getHandshakeStatus()` does not return FINISHED; after handshake it returns NOT_HANDSHAKING.
4. No. FINISHED can appear from either a wrap or unwrap result.
5. Call wrap, flip the buffer, and send all TLS bytes, keeping any unwritten portion.
6. Read more data into the network buffer, flip, and call unwrap.
7. When handshake status is NEED_TASK; run the Runnables provided by the engine.
8. If the buffer is cleared, unsent TLS data will be lost.
9. Underflow means insufficient input; overflow means destination buffer lacks space.
10. Protocol, cipher suite, and peer info per authentication policy.
11. Application-layer authorization is a separate decision; TLS only establishes the channel and authenticates per configuration.
12. FINISHED means handshake completed; close_notify is the orderly TLS closing message.
13. The engine and buffers have mutable state and are not thread-safe for arbitrary concurrent operations.
14. The engine needs to unwrap additional internal data without waiting for more network bytes.

## 25. Handshake completion verification checklist

Before allowing a connection to transition to application-ready, confirm:

1. **Start:** were client/server modes and SSL parameters configured before the handshake?
2. **Progress:** does the state machine handle NEED_WRAP, NEED_UNWRAP, and NEED_TASK?
3. **Event:** is HandshakeStatus checked on every wrap/unwrap result?
4. **FINISHED:** is the completion flag set only when a result reports FINISHED?
5. **Current status:** is engine.getHandshakeStatus() NOT used to wait for FINISHED?
6. **Buffers:** are network input/output flipped, compacted, and retaining partial bytes properly?
7. **Overflow/underflow:** are buffers grown or fed additional data when needed?
8. **Delegated tasks:** are tasks run to completion before continuing the engine?
9. **Session:** do the protocol and cipher suite meet policy?
10. **Peer identity:** are trust and hostname verification configured properly?
11. **Application gate:** is no application data sent/received before the handshake succeeds?
12. **TLS lifecycle:** are FINISHED, CLOSED, and close_notify distinguished?
13. **Concurrency:** does each engine have a clear owner and are buffers free from concurrent access?
14. **Modern status:** on modern JDKs, is NEED_UNWRAP_AGAIN handled if returned by the provider?
15. **Timeout:** does the handshake have timeouts, cleanup, and metrics?
16. **Tests:** do tests cover completion via wrap, completion via unwrap, tasks, partial I/O, and handshake failure?

`SSLEngineResult.HandshakeStatus.FINISHED` is the event indicating that a wrap or unwrap operation just completed the TLS handshake. Check this value on every engine result, store a dedicated completion state per connection, and transition to application data only after flushing all pending TLS bytes along with necessary verification steps. `NOT_HANDSHAKING`, `Status.OK`, and `CLOSED` each have distinct meanings; properly distinguishing these statuses keeps non-blocking state machines reliable in modern Java.
