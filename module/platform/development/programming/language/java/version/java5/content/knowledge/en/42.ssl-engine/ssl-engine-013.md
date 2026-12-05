# Scope of SSLEngine Responsibilities vs. Connection Management

## 1. What does SSLEngine do and not do?

`javax.net.ssl.SSLEngine` is a byte-level TLS processor. It performs protocol operations such as the handshake, encrypting plaintext into TLS records, decrypting TLS records, checking session state, and generating alerts on closure. The application feeds bytes into the engine via `wrap()` and `unwrap()`, then reads results via `SSLEngineResult`.

`SSLEngine` is not a socket and does not establish network connections itself. It does not invoke DNS, does not open TCP connections, does not accept connections, does not read or write `SocketChannel`, does not register `Selector`, and does not manage timeouts, connection pools, or retries. Those responsibilities belong to the application's transport and connection manager.

`SSLEngine` was introduced in JSSE in Java 5 and remains a standard API in modern JDKs. It suits applications that need to decouple TLS from I/O, especially non-blocking servers/clients using NIO. The TLS portion is still handled by JSSE; the application is responsible for transporting bytes and coordinating lifecycle.

In module `JAVA_VERSION_JAVA5`, the lesson focuses on the boundary between the TLS engine and connection management. After this lesson, you can:

1. Distinguish the responsibilities of SSLEngine, SSLContext, transport, and connection manager.
2. Understand why the engine does not create or manage TCP connections itself.
3. Design a connection object holding the engine, buffers, and I/O state.
4. Coordinate the handshake, delegated tasks, and application data.
5. Manage partial read/write, backpressure, timeouts, and connection cancellation.
6. Close TLS cleanly with close_notify before closing the transport.
7. Separate certificate authentication, hostname verification, and authorization.
8. Organize thread ownership, connection pools, metrics, and testing.

## 2. Boundaries between components

A system using SSLEngine typically has the following layers of responsibility:

| Component | Responsibility |
| --- | --- |
| `SSLContext` | Configures TLS provider, KeyManager, TrustManager, and creates engines |
| `SSLEngine` | TLS handshake, record protection, wrap/unwrap, session, and alerts |
| Transport | DNS, TCP connect/accept, socket/channel, read/write, and EOF |
| Connection manager | Lifecycle, timeouts, concurrency, retries, pooling, and closing resources |
| Event loop / executor | Coordinates I/O readiness and runs delegated tasks |
| Application protocol | HTTP, custom protocol, framing, message parsing, and business logic |

Data flow can be visualized as follows:

```mermaid
flowchart LR
    A["Application protocol"] --> B["Plaintext buffers"]
    B --> C["SSLEngine"]
    C --> D["TLS network buffers"]
    D --> E["Transport: SocketChannel"]
    E <-->|"TCP bytes"| F["Peer transport"]
    F --> G["Peer SSLEngine"]
    G --> H["Peer application buffers"]
    H --> I["Peer application protocol"]
    J["Connection manager"] -.-> C
    J -.-> E
    K["Event loop / executor"] -.-> J
```

The engine knows only the buffers passed into it and its own TLS state. It does not know whether those buffers came from TCP, a file, an in-memory transport, or a custom channel. Similarly, the transport only moves bytes; it should not interpret TLS records or encrypt data itself.

Separating responsibilities helps test each layer and swap transports without rewriting TLS logic.

## 3. Why doesn't SSLEngine replace Socket or SocketChannel?

`SSLEngine` is a data-processing API, not an I/O API. When calling `wrap()`, the engine produces TLS bytes in the destination buffer; those bytes remain in memory until the application writes them over the transport. When calling `unwrap()`, the engine only decrypts bytes that the application has already read into the source buffer.

Example:

```java
SSLEngineResult result = engine.wrap(plainOut, tlsOut);

// SSLEngine chỉ tạo TLS bytes trong tlsOut.
// Ứng dụng vẫn phải flip và ghi chúng qua SocketChannel.
tlsOut.flip();
while (tlsOut.hasRemaining()) {
    int written = socketChannel.write(tlsOut);
    if (written == 0) {
        // Giữ buffer và chờ channel sẵn sàng ghi tiếp.
        break;
    }
}
```

Similarly, receiving data:

```java
int read = socketChannel.read(tlsIn);

if (read > 0) {
    tlsIn.flip();
    SSLEngineResult result = engine.unwrap(tlsIn, plainIn);
    tlsIn.compact();
}
```

There are no socket calls inside either wrap/unwrap example. If the application does not read bytes from the network, the engine cannot receive handshake messages from the peer. If the application does not write TLS bytes produced by the engine, the peer will not receive that data.

The engine can be used with blocking or non-blocking transports. Non-blocking NIO is the common case because the application coordinates many connections on a few threads, yet the engine itself does not require the transport to use Selector.

## 4. Transport is responsible for establishing the connection

For a client, the transport typically performs these steps:

1. Resolve hostname per the application's DNS policy.
2. Open a SocketChannel or socket.
3. Connect to the target address and port.
4. Complete TCP connect, including the connect-pending state of non-blocking channels.
5. Create an SSLEngine with appropriate peer info.
6. Start the TLS handshake and transport bytes in both directions.

Example of creating a non-blocking TCP channel:

```java
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);

boolean connected = channel.connect(
        new InetSocketAddress(host, port));

if (!connected) {
    // Đăng ký OP_CONNECT và gọi finishConnect()
    // khi Selector báo channel có thể hoàn tất connect.
}
```

`SSLEngine` does not call `connect()` or `finishConnect()`. The connection manager tracks TCP state and only starts TLS in the proper sequence once the transport is connected.

For a server, a ServerSocketChannel or server socket accepts the TCP connection first. Then the application creates a dedicated SSLEngine for the accepted connection and puts the engine in server mode before the handshake.

Do not share one engine across multiple TCP connections. TLS record sequences, handshake state, sessions, and buffers belong to each logical connection.

## 5. SSLContext provides TLS configuration, not connection management

`SSLContext` is the source of configuration and factory for creating engines. It is initialized with KeyManager, TrustManager, and SecureRandom appropriate for the application's role.

Example of initializing a client-side engine:

```java
SSLContext context = createTrustedClientContext();

SSLEngine engine =
        context.createSSLEngine("api.example.com", 443);

engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
parameters.setEndpointIdentificationAlgorithm("HTTPS");

engine.setSSLParameters(parameters);
engine.beginHandshake();
```

This is an illustrative configuration for modern JDKs. You must verify protocols supported by the provider and choose a TLS policy appropriate for the deployment environment. `createSSLEngine(host, port)` supplies peer info to the engine; merely passing a hostname does not mean the application has opened a TCP connection or completed hostname verification itself.

A configured `SSLContext` can create many engines. Applications typically initialize a context with trusted configuration and reuse the context; each connection still gets its own engine. Context does not replace a connection pool, socket, or timeout manager.

## 6. What state must the connection manager hold?

A connection object is usually where the engine meets transport and buffers:

```java
final class TlsConnection {
    final SocketChannel channel;
    final SSLEngine engine;

    ByteBuffer networkIn;
    ByteBuffer networkOut;
    ByteBuffer applicationIn;
    ByteBuffer applicationOut;

    SelectionKey selectionKey;

    boolean tcpConnected;
    boolean handshakeComplete;
    boolean closeRequested;
    boolean failed;

    long connectDeadlineNanos;
    long handshakeDeadlineNanos;
    long idleDeadlineNanos;

    TlsConnection(SocketChannel channel, SSLEngine engine) {
        this.channel = channel;
        this.engine = engine;
    }
}
```

This is a sketch of ownership, not a complete implementation. In practice, a connection also needs bounded queues for application data, delegated task state, peer info, metrics, and close reason.

The connection manager maintains application-level lifecycle, for example:

```mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> TLS_HANDSHAKING: TCP connected
    TLS_HANDSHAKING --> OPEN: TLS handshake complete
    OPEN --> CLOSING: close requested
    TLS_HANDSHAKING --> FAILED: handshake error / timeout
    OPEN --> FAILED: I/O or TLS error
    CLOSING --> CLOSED: close_notify flushed / transport closed
    FAILED --> CLOSED: cleanup
    CLOSED --> [*]
```

These states do not coincide completely with `SSLEngineResult.HandshakeStatus`. The engine describes the next TLS step; the connection manager describes the entire lifecycle of TCP, TLS, and the application protocol.

## 7. Buffers are application-owned resources

SSLEngine does not allocate and manage the full lifecycle of transport buffers itself. The application must maintain separate data regions:

| Buffer | What it holds | Who manages it |
| --- | --- | --- |
| Application input | Newly unwrapped plaintext to pass to protocol | Connection/application layer |
| Application output | Plaintext awaiting wrap | Application layer/connection queue |
| Network input | TLS bytes just read from channel | Transport/connection |
| Network output | Wrapped TLS bytes waiting to be written | Connection/transport |

Initial capacity can be obtained from `SSLSession.getPacketBufferSize()` and `getApplicationBufferSize()`. These are allocation hints, not a replacement for overflow handling or system-wide memory budgets.

The application must manage ByteBuffer modes:

- After reading or writing data into a buffer in write mode, call `flip()` before reading.
- After the engine consumes part of the source data, use `compact()` to retain the remainder.
- Only `clear()` when all old bytes have been processed or sent.
- Do not reuse a buffer while another connection or task still owns it.

A connection manager may use a buffer pool, yet must ensure buffers are returned to the pool after the connection closes completely and no I/O or delegated tasks still reference them.

## 8. Transport manages partial read and partial write

TCP is a byte stream; it does not guarantee a single read returns a complete TLS record or a single write sends all data. A non-blocking SocketChannel may return 0 when unable to progress at the moment, or read/write fewer bytes than requested.

The transport must:

- Retain unsent network output.
- Register `OP_WRITE` only when bytes are actually waiting to be written.
- Resume writing when the Selector reports the channel writable.
- Read new bytes into the free space of the network input buffer.
- Retain un-unwrapped bytes after `BUFFER_UNDERFLOW`.
- Never discard data just because a single I/O pass handled only part of it.

For example, after wrap, network output is in read mode. If the channel does not write everything, the connection must keep that buffer and wait for a writable event. Do not call wrap again onto the same buffer holding unsent TLS bytes, because the new operation can overwrite old data.

Do not keep OP_WRITE registered continuously when no data is waiting. Sockets are writable most of the time; unnecessary registration can make the Selector wake up continuously and create a busy loop.

## 9. SSLEngine coordinates handshake, application coordinates progress

The engine reports `HandshakeStatus` so the application knows the next TLS step. The connection/event loop must perform the exact action and move bytes through the transport:

| HandshakeStatus | Engine's part | Application's part |
| --- | --- | --- |
| `NEED_WRAP` | Has TLS bytes to generate | Call wrap and send network output |
| `NEED_UNWRAP` | Needs TLS bytes from peer | Read channel then call unwrap |
| `NEED_TASK` | Has delegated tasks | Retrieve Runnable, run via suitable executor, and resume connection |
| `NEED_UNWRAP_AGAIN` | Needs to unwrap again with existing data/state | Call unwrap again, do not wait for new read |
| `FINISHED` | Handshake just completed in result | Update connection state and open application protocol |
| `NOT_HANDSHAKING` | Currently requires no handshake step | Continue monitoring engine and processing application data |

`FINISHED` appears in the result of the operation completing the handshake; it is not a long-lived status returned by `engine.getHandshakeStatus()`. `NEED_UNWRAP_AGAIN` exists from JDK 9; code targeting older runtimes must note that this enum constant cannot be referenced at compile time.

The engine does not run an event loop itself and does not wait on the network itself. If the status is NEED_UNWRAP and no bytes are available yet, the application should wait for read readiness instead of looping repeatedly. If it is NEED_TASK, the connection manager must wait for tasks to finish before continuing engine operations.

## 10. Delegated tasks belong to the engine, yet the executor belongs to the application

Some handshake work, such as checking certificate chains, is delegated by the engine to the application as `Runnable`s:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    taskExecutor.execute(task);
}
```

`SSLEngine` provides tasks; it does not own the application's thread pool and does not decide queuing policy. The connection manager must manage the executor, limit task counts, handle task rejections, and wake up the event loop when tasks finish.

Do not continue calling wrap/unwrap on the same engine while that engine's delegated tasks have not finished. A common design is one connection owner serializing all engine operations; delegated tasks run on an executor, then report results back to the owner.

The executor needs a bounded queue and concurrency limit. A burst of concurrent handshakes can cause certificate verification to consume significant CPU. Do not use an unbounded queue or let TLS tasks starve workers meant for business work.

## 11. Timeouts and cancellation do not belong to SSLEngine

`SSLEngine` has no API to configure connect timeout, handshake deadline, idle timeout, or write timeout for a TCP connection. Nor does it schedule connection cancellation itself.

The connection manager should define independent deadlines:

| Deadline | Starts from | Purpose |
| --- | --- | --- |
| Connect timeout | Start of TCP connect | Avoid holding connections in connecting state too long |
| Handshake timeout | TCP connected / start of handshake | Stop silent peers or prolonged handshakes |
| Read/idle timeout | Most recent valid data received | Reclaim inactive connections per policy |
| Write-stall timeout | Bytes waiting to be sent without progress | Avoid holding buffers and connections indefinitely |
| Application deadline | Start of request or operation | Bound total business duration |

An application-layer timer or scheduler checks deadlines and requests the connection to close upon expiration. In NIO, monotonic deadlines from `System.nanoTime()` can be combined with the Selector loop; do not rely on wall-clock time that can jump backward/forward.

`Future.cancel(true)` or interrupts do not guarantee every provider immediately stops an active TLS operation. For untrusted workloads requiring hard timeouts, processing may need isolation in worker processes/containers using OS resource limits.

On graceful cancellation, the connection manager can initiate TLS close_notify. When an urgent abort is needed due to error or deadline, close the transport and release resources per policy; note that the peer may observe an abnormally severed connection.

## 12. Backpressure and resource limits

The engine does not decide how many additional requests the application should accept or how much plaintext to keep in queues. If a producer sends data faster than the transport can write, application output and network output can grow without bound.

The connection manager needs:

- Bounded queue for outbound plaintext.
- Limit on TLS bytes waiting to be written.
- Limit on plaintext bytes waiting to be processed.
- Pause socket reads when downstream has not consumed data.
- Limit on concurrent connections and handshakes.
- Buffer quotas per connection and across the whole process.
- Reject or apply back-pressure when queues are full instead of continuing to allocate.

If the application input buffer is full, do not continue unwrapping new data into the same buffer. Plaintext can be handed off to the application protocol, remaining bytes compacted, or reading paused until space is available.

If network output still has unsent bytes, do not produce more TLS output unboundedly. Preserve data order and continue wrapping only when capacity and engine state allow.

Backpressure is a contract between application, TLS, and transport. SSLEngine reports BUFFER_OVERFLOW when the destination buffer is insufficient; it does not decide request-rejection policies or total memory limits.

## 13. Closing TLS and closing TCP are two separate things

Closing a socket does not mean TLS was closed cleanly. TLS uses the `close_notify` alert to tell the peer the sender is intentionally finishing data.

A graceful close workflow is typically:

1. Application protocol stops accepting new messages and finishes or cancels in-flight requests per policy.
2. Connection manager calls `engine.closeOutbound()`.
3. Continue wrapping when needed to produce close_notify.
4. Send all network output containing the alert.
5. Continue reading and processing data/close alert from the peer per policy.
6. Once both TLS directions complete or the deadline expires, close the channel/socket and release buffers.

`SSLEngine` does not flush the alert out to the network itself and does not close the SocketChannel itself. The transport is responsible for writing the final bytes and closing the file descriptor.

If TCP EOF arrives without a valid close_notify from the peer, distinguish truncation/abrupt close from a clean TLS close. Do not treat every EOF as a normal TLS termination message, especially when the application receives data where whole-message integrity matters.

## 14. Peer authentication is not the responsibility of the connection pool

JSSE handles certificate verification according to the TrustManager configured in SSLContext. However, the application still must choose the right trust policy and verify endpoint identity per protocol requirements.

For HTTPS clients, configure endpoint identification before the handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
```

`createSSLEngine(host, port)` passes peer information to the engine yet does not replace configuring hostname verification. Do not use a TrustManager that accepts all certificates to bypass configuration errors. Do not disable hostname checking just to make connections succeed.

The connection manager manages peer identity metadata, deadlines, and handshake results; application authorization still decides what a user or service is allowed to do after the TLS connection is established.

TLS protects the channel and authenticates the peer per configuration. It does not authenticate users at the business layer itself, does not grant resource access permissions, and does not replace authorization.

## 15. Managing TLS protocols, ALPN, and application protocols

The engine can negotiate the TLS protocol and, on supporting JDKs, the application protocol via ALPN. However, handling HTTP/1.1, HTTP/2, or custom protocol messages belongs to the application protocol layer.

With modern JDKs, configure TLS protocols per deployment policy:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setProtocols(new String[] {
        "TLSv1.3",
        "TLSv1.2"
});
engine.setSSLParameters(parameters);
```

Do not assume every provider supports the exact same protocols/cipher suites. Check supported capabilities and runtime policy. Do not enable SSLv3, TLS 1.0, or TLS 1.1 for new systems.

ALPN only negotiates the application protocol name; it does not create HTTP/2 streams, parse frames, or multiplex requests. The application protocol handler or corresponding library handles those tasks. ALPN APIs for SSLEngine were added in JDK 9; if targeting an older runtime, do not reference these new methods.

## 16. Connection pool and TLS session resumption

A connection pool holds established connections to reuse TCP/TLS connections rather than creating a new one for each operation. The pool belongs to the client/connection manager layer, not SSLEngine.

Each connection in the pool still has its own engine and buffer state. The pool must check that a connection is still open, not in closing/failed state, has not exceeded idle lifetime, and matches the peer/protocol/security policy before handing it out again.

TLS session resumption is a TLS mechanism that reduces handshake cost when creating a new connection under suitable conditions. It does not mean reusing the same SSLEngine or the same TCP socket. Session cache and resumption behavior depend on SSLContext, provider, TLS version, and server policy.

Do not hold connections indefinitely just to avoid handshakes. Limit pool size, idle timeout, maximum lifetime, connections per peer, and eviction policy when certificates/trust configuration change.

## 17. Thread ownership and concurrency

An SSLEngine maintains ordered protocol state, including sequence numbers, handshake, records, and session. Do not call wrap/unwrap or mutate the engine concurrently from multiple threads.

A simple design is one owner per connection:

- The event loop or connection worker owns the engine and buffers.
- Application threads submit plaintext via a bounded queue.
- The owner invokes wrap and unwrap sequentially.
- Delegated tasks run on a separate executor; the owner waits for tasks to complete before resuming the engine.
- When tasks finish, the callback only wakes up or posts an event to the owner, never arbitrarily calling the engine from the task thread.

Many connections can run on one event loop; each connection still has its own engine. Do not share engines across connections or let multiple threads drive one engine together.

Application callbacks should not hold connection locks for long durations or call back into the engine from a non-owning thread. Establishing clear ownership boundaries avoids deadlocks, races, and corrupted TLS state.

## 18. Metrics, logging, and operational observability

SSLEngine provides status and session info; the connection manager must aggregate them into operational metrics.

Useful metrics:

| Metric | Meaning |
| --- | --- |
| TCP connect duration | Time to establish transport |
| TLS handshake duration | Time to complete handshake |
| Handshake failure count | Trust, protocol, timeout, or peer errors |
| Active/open connections | Connection count by state |
| Pending network bytes | Write/backpressure pressure |
| Pending application bytes | Pressure at the protocol layer |
| Delegated task queue depth | Handshake processing pressure |
| Close reason | Graceful close, timeout, truncation, or error |
| Negotiated protocol/cipher | Verify actual TLS policy |

Logs should record connection ID, normalized peer, client/server role, TLS state, negotiated protocol/cipher after handshake, duration, and error code. Do not log sensitive plaintext, private keys, session secrets, or full TLS payloads.

Do not turn peer error messages into unbounded logs. Cap message lengths, strip control characters if needed, and use correlation IDs to link connection events.

## 19. Example of a client's responsibility flow

The following example is coordination pseudocode, not a complete TLS client. It shows which layer performs each task:

```java
// 1. Transport: tạo và kết nối TCP.
SocketChannel channel = SocketChannel.open();
channel.configureBlocking(false);
boolean connected = channel.connect(
        new InetSocketAddress(host, port));

// 2. TLS configuration: context tạo engine, connection giữ engine.
SSLEngine engine = sslContext.createSSLEngine(host, port);
engine.setUseClientMode(true);

SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);

// 3. Connection coordinator: tạo buffer và khởi động handshake.
TlsConnection connection =
        new TlsConnection(channel, engine);

connection.allocateBuffers();
engine.beginHandshake();

// 4. Event loop: điều phối connect/read/write/handshake.
selector.register(channel, connected
        ? SelectionKey.OP_READ
        : SelectionKey.OP_CONNECT);

// 5. Khi connect hoàn tất, event loop gọi finishConnect(),
//    sau đó driveHandshake(connection).
//
// 6. driveHandshake đọc engine.getHandshakeStatus():
//    NEED_WRAP -> wrap và flush network output
//    NEED_UNWRAP -> chờ/read channel rồi unwrap
//    NEED_TASK -> submit delegated task và resume owner
//    FINISHED -> đánh dấu TLS ready
//
// 7. Application protocol chỉ gửi/nhận plaintext
//    thông qua queue của connection.
```

Example breakdown of responsibilities:

- Transport opens the channel and completes TCP connect.
- SSLContext creates the engine with peer metadata.
- Connection coordinator owns the engine, buffers, and state.
- Event loop handles Selector readiness.
- Executor runs delegated tasks.
- Application protocol processes plaintext once TLS is ready.

In real code, you must manage partial I/O, buffer modes, deadlines, cancellation, backpressure, and close_notify. Do not copy pseudocode as a complete production implementation.

## 20. Testing responsibility boundaries

Tests must confirm the engine and connection manager do not mix responsibilities:

| Case | Component to verify |
| --- | --- |
| DNS failure or TCP connect timeout | Transport/connection manager |
| TCP connected yet peer sends no handshake | Connection manager's handshake deadline |
| Engine returns NEED_WRAP | Coordinator calls wrap and transport sends output |
| Engine returns NEED_UNWRAP | Transport reads bytes, coordinator calls unwrap |
| Engine returns NEED_TASK | Executor runs tasks, owner resumes |
| Partial channel write | Transport retains remaining network output |
| Channel read splits TLS record | Transport keeps bytes and coordinator handles underflow |
| Application queue full | Connection/application layer backpressure |
| Invalid certificate or hostname | Trust/endpoint identification policy |
| Peer does not send close_notify | Connection manager detects abrupt close/truncation |
| Delegated task executor full | Application-layer queue/reject/close policy |
| One connection closes | Only that connection's engine/buffers are released |

Use client/server SSLEngines over an in-memory transport to test the TLS state machine. Use SocketChannel or transport test doubles to simulate partial read/write, connect pending, EOF, and timeouts.

Tests must verify no TLS bytes are lost when buffers still hold data, no engine is used concurrently, and no queues grow unboundedly. Test hostname verification with matching/mismatched test certificates; never use trust-all in tests and reuse that config for production.

## 21. Common mistakes and fixes

| Mistake | Why it is wrong | Fix |
| --- | --- | --- |
| Thinking SSLEngine opens TCP itself | Engine has no transport responsibility | Use Socket/SocketChannel or another transport |
| Thinking wrap sends bytes over the network itself | wrap only writes into a ByteBuffer | Transport must flush network output |
| Thinking unwrap reads the socket itself | unwrap only consumes the source buffer | Transport reads first then provides bytes |
| Using one engine for many connections | TLS state and sequence numbers belong to each connection | Create a separate engine per connection |
| Using an engine concurrently from multiple threads | Engine state is not thread-safe | One owner serializes operations |
| Letting engine manage timeouts | API has no connection deadlines | Connection manager manages timers |
| Caring only about HandshakeStatus | Misses connect, queues, partial I/O, and close | Combine engine state with connection lifecycle |
| Skipping delegated tasks | Handshake can stall or fail | Executor runs tasks and notifies owner |
| Always registering OP_WRITE | Selector can busy-spin | Enable only when network output has bytes |
| Unbounded queues | Heap exhaustion when peer reads slowly | Bounded queues and backpressure |
| Closing TCP before close_notify | Peer may see TLS truncation | Flush alert before closing transport |
| Thinking hostname is verified just because host was passed to createSSLEngine | Peer metadata does not replace endpoint identification | Configure HTTPS endpoint identification |
| Thinking ALPN handles HTTP/2 | ALPN only negotiates protocol name | Use an application protocol implementation |
| Confusing session resumption with connection pooling | Two mechanisms have different lifecycles | Manage pool and session policies separately |
| Using old TLS arbitrarily for compatibility | Weakens connection security | Follow current TLS policy and verified providers |

## 22. Checklist for designing a connection manager using SSLEngine

1. Is TCP connect/accept managed by the transport?
2. Does each TCP connection have its own SSLEngine?
3. Is SSLContext configured with trusted KeyManager/TrustManager and reused reasonably?
4. Are client/server modes set before the handshake?
5. Is hostname verification enabled for HTTPS clients?
6. Does the connection object clearly own the engine, buffers, queues, and SelectionKey?
7. Does the event loop coordinate Selector readiness and partial I/O?
8. Are buffers flipped/compacted/cleared in the right mode and retaining unprocessed data?
9. Is HandshakeStatus handled along with delegated tasks?
10. Does the delegated task executor have a bounded queue and concurrency limit?
11. Does the engine have a single owner serializing all operations?
12. Are connect, handshake, idle, and write-stall timeouts managed at the application layer?
13. Do application/network queues have limits and backpressure?
14. Is TLS output flushed before closing the transport?
15. Is EOF without close_notify distinguished from a graceful close?
16. Do TLS protocols, certificate trust, and endpoint identification follow current policy?
17. Are ALPN/application protocols handled at the right layer?
18. Do pool size, idle lifetime, session resumption, and cleanup have explicit policies?
19. Are metrics/logs sufficient for diagnostics without exposing sensitive data?
20. Do tests simulate partial I/O, timeouts, tasks, trust failures, close, and queue saturation?

## 23. References

- [Java SE 26 API — SSLEngine](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): engine roles, wrap/unwrap, handshake, and delegated tasks.
- [Java SE 26 API — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): JSSE configuration and engine creation.
- [Java SE 26 API — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): protocols, endpoint identification, and application protocols.
- [Java SE 26 API — SocketChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/SocketChannel.html): TCP channel, connect, read, and write.
- [Java SE 26 API — Selector](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/Selector.html): multiplexing readiness for non-blocking channels.
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): JSSE architecture, TLS, certificates, and security configuration.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html): record protocol, handshake, alerts, and close_notify.

**Key takeaway:** SSLEngine processes the TLS protocol over buffers. The transport establishes TCP and moves bytes; the connection manager owns lifecycle, timeouts, queues, backpressure, thread ownership, and socket closing. SSLContext provides trust configuration to create engines; the application protocol processes plaintext after the handshake. Keeping this boundary clear allows non-blocking systems to operate reliably and stay testable.
