# SSLEngine and Transport-Independent TLS

## 1. What problem does SSLEngine solve?

TLS protects data exchanged between two ends of a connection through encryption, authentication, and integrity checking. With standard socket usage, applications typically let JSSE manage most TLS operations through SSLSocket or SSLServerSocket.

`SSLEngine` provides a different model: it performs TLS transformations on buffers provided by the application, without opening sockets, reading from the network, or writing to the network itself. The application is responsible for transporting TLS bytes between the two ends.

This approach is suitable when you need to:

- Combine TLS with non-blocking SocketChannel and Selector.
- Build an event loop serving many connections.
- Integrate TLS into a custom transport or protocol.
- Control backpressure, buffers, timeouts, and connection lifecycle.
- Separate TLS encryption logic from network read/write mechanisms.

`SSLEngine` was introduced into JSSE in Java 5 and remains a standard API. The key point is that the engine only handles TLS; the application must coordinate the handshake, delegated tasks, buffers, I/O, and connection closing.

The fact that the API has existed since Java 5 does not mean a Java 5 JVM can use modern TLS standards. Available protocols and features depend on the running JDK/provider version; the practical sections below target a modern Java runtime.

## 2. Distinguishing SSLSocket and SSLEngine

| Component | Responsibility |
|---|---|
| `SSLSocket` | Combines a socket with TLS; provides read/write streams for the application |
| `SSLServerSocket` | Creates server connections using TLS |
| `SSLEngine` | Transforms application data into TLS records and vice versa, without performing network I/O itself |
| `SSLContext` | Creates engines/sockets and holds key/trust material configuration |
| `SSLSession` | TLS session information, peer identity, negotiated protocol and cipher suite |
| `SSLParameters` | Protocol parameters, ciphers, endpoint identification, SNI, ALPN, and client authentication |

SSLSocket is usually simpler when one connection is bound to one blocking processing thread. SSLEngine is suitable when the application needs to control I/O itself or integrate into an event loop.

Do not choose SSLEngine just because you want to use TLS. If standard blocking sockets meet your requirements, SSLSocket is usually less complex.

## 3. A TLS engine is not a network transport

SSLEngine takes plaintext and produces encrypted TLS records via `wrap`. Conversely, `unwrap` takes TLS bytes and produces plaintext.

```text
Application data
      |
      v
  SSLEngine.wrap()
      |
      v
TLS records / encrypted bytes
      |
      v
SocketChannel or custom transport
      |
      v
       Network
      |
      v
SocketChannel or custom transport
      |
      v
TLS records / encrypted bytes
      |
      v
 SSLEngine.unwrap()
      |
      v
Application data
```

The application must perform socket connect/accept itself, read bytes into the network buffer, write encrypted bytes out to the transport, handle partial read/write, and manage backpressure.

SSLEngine does not package application protocol messages on its own. After TLS decryption, the application still has to handle framing such as length-prefix, delimiter, or the protocol's message format.

## 4. Buffers and data directions

An SSLEngine connection typically requires at least four buffers:

| Buffer | Direction | Content |
|---|---|---|
| network input | Network → engine | TLS bytes just read from the socket |
| application input | Engine → application | Plaintext just decrypted |
| application output | Application → engine | Plaintext to be sent |
| network output | Engine → Network | Encrypted TLS bytes to be written |

These buffers cannot swap roles. For example, do not send plaintext directly to a SocketChannel once using SSLEngine; data sent over the network must be bytes produced by wrap.

Initial sizes can reference `SSLSession.getPacketBufferSize()` and `getApplicationBufferSize()`. During the handshake or when the protocol changes, the required size may change; the application must handle BUFFER_OVERFLOW instead of assuming a fixed capacity is always enough.

## 5. Creating an SSLContext

`SSLContext` contains cryptographic configuration and trust/key material used to create engines. A configured context can be reused for multiple connections, whereas each connection needs its own SSLEngine.

Example of initializing a client context with an application-managed truststore:

```java
import java.security.KeyStore;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

KeyStore trustStore = loadTrustedCertificates();

TrustManagerFactory trustManagers =
        TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
trustManagers.init(trustStore);

SSLContext context = SSLContext.getInstance("TLS");
context.init(
        null,                       // Client không cần key manager nếu không dùng mTLS.
        trustManagers.getTrustManagers(),
        null);                      // SecureRandom mặc định của provider.
```

`loadTrustedCertificates()` is a function implemented by the application to load the truststore. If using mutual TLS, the client also needs a KeyManager initialized from a keystore containing the client certificate/private key.

Do not use a TrustManager that accepts all certificates in production. That disables server identity verification and leaves TLS encryption unable to protect the application against spoofed servers.

## 6. Creating an SSLEngine for the client

A client engine is created from SSLContext and configured in client mode before starting the handshake:

```java
String host = "api.example.com";
int port = 443;

SSLEngine engine = context.createSSLEngine(host, port);
engine.setUseClientMode(true);
```

The host/port information helps the provider handle the appropriate session context and SNI. Use the actual service hostname when validating certificates; do not replace it with an IP address if the certificate was issued for a DNS name and has no corresponding IP SAN.

`setUseClientMode(true)` must be called before `beginHandshake()`. Do not change the mode during the handshake or after the connection has started.

## 7. Creating an SSLEngine for the server

A server typically creates an engine without passing a peer host, then switches to server mode:

```java
SSLEngine engine = context.createSSLEngine();
engine.setUseClientMode(false);

// Chỉ bật nếu giao thức yêu cầu mutual TLS.
engine.setNeedClientAuth(true);
```

The server context must be initialized with a KeyManager that has an appropriate certificate and private key. Without key material, the server usually cannot complete the handshake in the server role.

`setNeedClientAuth(true)` requires the client to provide a certificate. If you only want to request it optionally, you can use `setWantClientAuth(true)` according to the application's authentication policy.

## 8. Configuring modern TLS protocols

The SSLEngine API can work with multiple protocols supported by the provider. The application needs to avoid enabling older protocols that are no longer secure.

In modern systems, TLS 1.3 and TLS 1.2 are typically prioritized according to platform policy. TLS 1.3 has been supported since JDK 11; TLS 1.2 has been supported on earlier modern JDKs depending on the provider. The JDK/provider may disable protocols or cipher suites via security configuration.

You can inspect the list of supported and currently enabled protocols:

```java
String[] supported = engine.getSupportedProtocols();
String[] enabled = engine.getEnabledProtocols();

for (String protocol : enabled) {
    System.out.println("Enabled: " + protocol);
}
```

If pinning protocols is needed, only choose protocols supported by the provider and permitted by deployment policy. Do not copy cipher suites from an old tutorial without checking the security configuration of the running JDK.

`SSLContext.getInstance("TLS")` does not mean the engine only uses one specific TLS version; the actual list of protocols depends on the provider and configuration.

## 9. Configuring allowed protocols

If the application policy requires an explicit allowlist, you can filter protocols from the supported list:

```java
import java.util.ArrayList;
import java.util.List;

List<String> allowed = new ArrayList<String>();

for (String protocol : engine.getSupportedProtocols()) {
    if ("TLSv1.3".equals(protocol)
            || "TLSv1.2".equals(protocol)) {
        allowed.add(protocol);
    }
}

if (allowed.isEmpty()) {
    throw new IllegalStateException(
            "No approved TLS protocol is supported");
}

engine.setEnabledProtocols(
        allowed.toArray(new String[allowed.size()]));
```

The code snippet selects protocols present in both the supported list and the example's allowlist. On a JDK that does not support TLS 1.3, the engine can still enable TLS 1.2 if the provider allows it.

Do not add TLS 1.0, TLS 1.1, or SSLv3 for "compatibility to make it work" without a risk-assessed and narrowly scoped exception. It is best to upgrade the legacy peer instead of downgrading system-wide security.

## 10. Hostname verification on the client side

Checking the certificate chain and checking the hostname are two related but distinct tasks. TrustManager verifies the certificate chain against the trust policy; endpoint identification verifies that the certificate belongs to the correct service hostname.

For HTTPS connections using SSLEngine, configure the endpoint identification algorithm before the handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
```

Setting the endpoint identification algorithm to HTTPS enables JSSE to perform hostname verification according to HTTPS rules when authenticating the peer. This API has been available since Java 7. Not only is the certificate checked to see if it was signed by a trusted CA; the certificate must also match the target hostname.

Do not write your own hostname verifier using simple CN string comparison. Use the standard JSSE mechanism and ensure the engine has the correct peer host.

## 11. SNI and server names

A server may serve multiple hostnames on the same IP address. SNI allows the client to send the intended server name in ClientHello so the server can select the appropriate certificate.

When creating the engine with `context.createSSLEngine(host, port)`, provide the real peer hostname instead of just creating an engine without a host if the application needs SNI and a peer-bound session context. APIs for configuring server names in `SSLParameters` have been available since Java 8.

Since Java 8, `SSLParameters` has an explicit API for configuring server names. Not every provider or configuration uses the exact same way to select SNI; verify behavior on the production runtime.

Do not send sensitive hostnames or arbitrary data in SNI. Server names are connection metadata and may appear in the handshake depending on TLS version, ECH support, and environment.

## 12. Starting the TLS handshake

After configuring the mode, protocols, and endpoint policy, call `beginHandshake()`:

```java
engine.beginHandshake();

SSLEngineResult.HandshakeStatus status =
        engine.getHandshakeStatus();

System.out.println(status);
```

The handshake exchanges TLS records to negotiate protocol/cipher, authenticate certificates, and establish session keys. SSLEngine does not send those records itself; the application must call wrap/unwrap and transport bytes between the two ends.

Do not send arbitrary application data before the handshake completes, unless implementing a TLS feature with specific semantics that is explicitly supported by the provider/API.

## 13. Handshake statuses

`SSLEngineResult.HandshakeStatus` indicates the next step the engine needs the application to perform:

| Status | Application action |
|---|---|
| `NEED_WRAP` | Call wrap to generate TLS records to send out |
| `NEED_UNWRAP` | Read more network bytes if needed, then call unwrap |
| `NEED_TASK` | Run delegated tasks provided by the engine |
| `FINISHED` | Handshake just completed; this status appears in the operation result |
| `NOT_HANDSHAKING` | Currently no handshake to process; application data can be processed according to connection state |

`FINISHED` is a special status typically observed via `SSLEngineResult.getHandshakeStatus()` of the wrap/unwrap operation that completes the handshake. `engine.getHandshakeStatus()` thereafter typically returns NOT_HANDSHAKING.

Do not just call beginHandshake and wait for a boolean flag to flip automatically. The application must properly coordinate each state and continue handling handshake/post-handshake messages when required by the provider.

## 14. Meaning of wrap

`wrap` takes plaintext from the source buffer and produces TLS bytes into the destination buffer:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

ByteBuffer plaintext = ByteBuffer.wrap(
        "hello".getBytes(StandardCharsets.UTF_8));

ByteBuffer encrypted = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

SSLEngineResult result = engine.wrap(plaintext, encrypted);

System.out.println(result.getStatus());
System.out.println("consumed=" + result.bytesConsumed());
System.out.println("produced=" + result.bytesProduced());
```

The destination buffer must be in write mode when passed into wrap. After wrap, the buffer contains encrypted bytes in write mode; it must be flipped before writing to the channel.

During the handshake, wrap can be called with an empty buffer to generate ClientHello, Finished, or TLS control records. Therefore, wrap is not only used for application data.

## 15. Meaning of unwrap

`unwrap` takes TLS bytes from the source buffer and writes plaintext into the destination buffer:

```java
ByteBuffer encryptedInput = networkInput;
ByteBuffer plaintextOutput = ByteBuffer.allocate(
        engine.getSession().getApplicationBufferSize());

encryptedInput.flip();

SSLEngineResult result =
        engine.unwrap(encryptedInput, plaintextOutput);

encryptedInput.compact();
plaintextOutput.flip();

while (plaintextOutput.hasRemaining()) {
    byte value = plaintextOutput.get();
    // Chuyển byte plaintext tới parser/giao thức ứng dụng.
}
```

The example assumes `networkInput` is in write mode after reading from the channel. Flip switches it to read mode for unwrap; compact retains unconsumed bytes and puts the buffer back into write mode to continue reading.

Do not treat one unwrap call as corresponding to exactly one application message. A single unwrap call can produce partial plaintext, multiple pieces of data, or only process a TLS control record.

## 16. Rules for flip, compact, and partial I/O

NIO ByteBuffer has two common states:

- Write mode: the application/engine writes data into the buffer.
- Read mode: the application/engine reads data from the buffer.

Cycle for network input:

```text
channel.read(networkIn)       // write mode
networkIn.flip()              // read mode
engine.unwrap(networkIn, appIn)
networkIn.compact()           // write mode, giữ byte còn dư
```

Cycle for network output:

```text
engine.wrap(appOut, networkOut) // write mode
networkOut.flip()               // read mode
channel.write(networkOut)       // có thể ghi một phần
networkOut.compact()            // write mode, giữ byte chưa gửi
```

If channel.write sends only a partial amount, do not clear the buffer and overwrite the remaining portion. Compact preserves the unsent bytes so the next write continues from the exact position.

## 17. Handling BUFFER_UNDERFLOW

When unwrap returns `BUFFER_UNDERFLOW`, network input does not yet have enough bytes for the engine to process the next record. Retain the unconsumed bytes, read more data from the transport, and then call unwrap again.

```java
networkInput.flip();

SSLEngineResult result =
        engine.unwrap(networkInput, applicationInput);

networkInput.compact();

if (result.getStatus()
        == SSLEngineResult.Status.BUFFER_UNDERFLOW) {
    // Giữ bytes còn lại trong networkInput.
    // Đăng ký/đợi sự kiện đọc thêm từ transport.
}
```

Do not discard the remaining bytes when encountering underflow. If networkInput is cleared, partially received TLS record data will be lost and handshake/record parsing may fail.

If the capacity of network input is smaller than the required packet buffer size, it may be necessary to expand the buffer and retry. Distinguish between insufficient data on the network and insufficient buffer capacity.

If the buffer is already full after `compact()` and still receives BUFFER_UNDERFLOW, no more bytes can be read into that buffer. Expand the capacity, retain the remaining bytes, and continue reading; otherwise, the loop will make no progress.

## 18. Handling BUFFER_OVERFLOW

`BUFFER_OVERFLOW` indicates that the destination buffer does not have enough space for the operation's output. For wrap, the destination is network output; for unwrap, the destination is application output.

You need to expand the destination buffer and retry according to the proper buffer state. Do not discard data already in the buffer and do not proceed with other operations that cause data to be overwritten.

Example helper for expanding a buffer in write mode:

```java
static ByteBuffer growWriteBuffer(ByteBuffer current, int minimumCapacity) {
    long doubled = (long) current.capacity() * 2L;
    int newCapacity = (int) Math.min(
            Integer.MAX_VALUE - 8L,
            Math.max(doubled, (long) minimumCapacity));

    if (newCapacity < minimumCapacity
            || newCapacity <= current.capacity()) {
        throw new IllegalStateException("Buffer capacity limit reached");
    }

    ByteBuffer larger = ByteBuffer.allocate(newCapacity);
    current.flip();
    larger.put(current);
    return larger;
}
```

The helper preserves the written content and returns a buffer in write mode. In real applications, a maximum capacity limit is needed to prevent peer input from growing memory unboundedly.

If network output still has unwritten data, you can flush the pending portion before retrying or expand the buffer while keeping the pending bytes intact.

## 19. Handling SSLEngineResult and byte counts

Each wrap/unwrap call returns an `SSLEngineResult`, where you must check:

- `getStatus()`: OK, BUFFER_UNDERFLOW, BUFFER_OVERFLOW, or CLOSED.
- `getHandshakeStatus()`: which handshake step the engine needs next.
- `bytesConsumed()`: number of source bytes consumed by the engine.
- `bytesProduced()`: number of bytes written to the destination.

Do not assume OK means the entire source buffer was processed. Nor assume bytesProduced is greater than zero; an operation may only update handshake state or wait for more data.

The loop needs to make progress based on bytesConsumed/bytesProduced and handshake status. If there is no progress, do not loop infinitely on the same buffer; wait for a network event, delegated task, or appropriate buffer condition.

## 20. Delegated tasks and NEED_TASK

Some TLS operations such as certificate verification may require work delegated by the engine to the application. When the handshake status is `NEED_TASK`, retrieve the tasks with `getDelegatedTask()` and run them:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
```

Required delegated tasks must be completed before continuing to call wrap/unwrap for that engine. Otherwise, the handshake may not progress.

Tasks can be CPU-intensive or perform provider-specific operations. In an event loop, running long tasks directly can block other connections; tasks can be offloaded to an executor, but connection state must be preserved and the engine resumed only after all tasks have finished.

Do not concurrently execute multiple engine operations while that engine's delegated tasks have not yet completed.

## 21. NEED_UNWRAP_AGAIN on modern JDKs

Modern JDKs have the `NEED_UNWRAP_AGAIN` status in HandshakeStatus. This status was added after Java 5 and appears in certain modern TLS flows, including TLS 1.3 processing.

When the engine returns NEED_UNWRAP_AGAIN, the application calls unwrap again with an empty source buffer and an appropriate application destination; do not wait for a new network read or register OP_READ solely because of this status. Then handle the result's status and byte counts.

Do not write an event loop that only knows NEED_WRAP/NEED_UNWRAP/NEED_TASK and assumes every other status means completion. When deploying on a newer JDK, you must handle additional enum states per the target runtime's Javadoc.

This is a version difference to keep in mind when a Java 5 codebase is run on a modern JDK with TLS 1.3 enabled.

## 22. Coordinating the handshake as a state machine

A handshake loop needs to perform the exact action the engine requires and pause to wait for I/O when needed:

```text
beginHandshake
      |
      v
inspect engine/result handshake status
      |
      +-- NEED_TASK ----------> run all delegated tasks
      |                              |
      |                              v
      |                         inspect status
      |
      +-- NEED_WRAP ----------> wrap(empty or pending data)
      |                              |
      |                              v
      |                         flush network output
      |                              |
      |                              v
      |                         inspect status
      |
      +-- NEED_UNWRAP --------> read network bytes if needed
      |                              |
      |                              v
      |                            unwrap
      |                              |
      |                              v
      |                         inspect status
      |
      +-- NEED_UNWRAP_AGAIN --> unwrap with empty source buffer
      |                         (JDK 9+)
      |
      +-- FINISHED (result) --> handshake completed
      |
      +-- NOT_HANDSHAKING ----> application phase
```

This is a coordination diagram, not a complete blocking loop. In a non-blocking transport, NEED_UNWRAP when there is not enough data yet must register to wait for OP_READ; NEED_WRAP when encrypted output remains must register OP_WRITE.

`FINISHED` is obtained from the `SSLEngineResult` of the operation that just completed the handshake; do not wait for `engine.getHandshakeStatus()` to return FINISHED.

The handshake may produce application data or post-handshake messages depending on the protocol/provider. After the initial handshake completes, the application still must continue handling engine states arising during data exchange.

## 23. Buffer sizes and memory limits

`SSLSession.getPacketBufferSize()` provides the suggested packet buffer size; `getApplicationBufferSize()` provides the suggested application buffer size.

Buffers can be initialized based on the session:

```java
SSLSession session = engine.getSession();

ByteBuffer networkInput =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer networkOutput =
        ByteBuffer.allocate(session.getPacketBufferSize());

ByteBuffer applicationInput =
        ByteBuffer.allocate(session.getApplicationBufferSize());
```

These values are guidelines for buffer sizing, not a guarantee that every wrap/unwrap call will always fit. After the handshake or when the provider/protocol changes state, check the result and increase capacity when needed.

Set maximum thresholds for each buffer, total memory per connection, and total number of connections. Do not let a peer send data that causes buffers to grow indefinitely; when a threshold is exceeded, close the connection per policy.

## 24. Sending application data after the handshake

After the handshake completes, the application puts plaintext into the application output buffer and then calls wrap to encrypt:

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

ByteBuffer applicationData = ByteBuffer.wrap(
        "request".getBytes(StandardCharsets.UTF_8));

ByteBuffer networkData = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

SSLEngineResult result =
        engine.wrap(applicationData, networkData);

if (result.getStatus() == SSLEngineResult.Status.OK) {
    networkData.flip();
    // Ghi networkData ra SocketChannel.
}
```

A single wrap call may consume only part of the plaintext. If the source still has data, continue wrapping when network output has been flushed or still has enough capacity.

Do not send plaintext directly down to the transport. Do not assume one application write corresponds to one TLS record or one channel.write call.

## 25. Receiving application data

When network input has bytes, unwrap to obtain plaintext:

```java
networkInput.flip();

SSLEngineResult result =
        engine.unwrap(networkInput, applicationInput);

networkInput.compact();

switch (result.getStatus()) {
    case OK:
        break;

    case BUFFER_UNDERFLOW:
        // Giữ byte còn lại, chờ đọc thêm.
        break;

    case BUFFER_OVERFLOW:
        // Tăng applicationInput capacity rồi thử lại.
        break;

    case CLOSED:
        // Inbound TLS đã đóng; xử lý đóng kết nối.
        break;
}
```

Before inspecting status, if `applicationInput.position() > 0`, switch the buffer to read mode, pass the produced plaintext to `consumePlaintext`, then compact to retain unconsumed parser bytes. On BUFFER_OVERFLOW, expand the application buffer after preserving the remaining data and retry. `consumePlaintext` is application protocol logic; the parser must maintain framing state if messages arrive in parts.

Do not use TLS record boundaries as business message boundaries. TLS protects a byte stream; the upper protocol determines framing.

## 26. Integrating with non-blocking SocketChannel

In non-blocking mode, `SocketChannel.read` and `write` may only process partial data or return zero. The application needs to maintain buffer state and register appropriate interest operations with the Selector.

Common rules:

- Encrypted bytes need to be sent: enable OP_WRITE.
- More encrypted bytes needed to unwrap: enable OP_READ.
- Plaintext needs wrapping: run wrap when the engine is ready and network output has space.
- Delegated task is running: pause engine operations, resume after the task completes.
- Output buffer has pending data: do not clear; continue writing when the channel is writable.

Do not keep OP_WRITE continuously enabled when network output is empty, because the channel is usually always writable and the selector can create a busy loop.

SSLEngine does not manage Selector keys or connection state itself. The application needs to keep a dedicated state object for each connection.

## 27. Backpressure and queue limits

If the application produces plaintext faster than the network can send encrypted bytes, queues will grow. Conversely, the peer may send faster than the application consumes plaintext.

Limits are needed for:

- Plaintext waiting to be wrapped.
- TLS bytes waiting for socket write.
- Network bytes read but not yet unwrapped.
- Decrypted plaintext not yet processed by the application.
- Number of connections and running delegated tasks.

When a queue reaches its threshold, pause accepting more application data or lower OP_READ by design. When the queue drains, restore reading. Limits must avoid deadlocks caused by stopping reads of TLS control records needed for other progress.

Backpressure is a responsibility of the transport/application, not an automatic feature of SSLEngine.

## 28. Closing TLS properly with close_notify

TLS has a session closure alert `close_notify` to signal that the sender has finished sending data in an orderly manner. Call `closeOutbound()` to ask the engine to generate this alert:

```java
engine.closeOutbound();

ByteBuffer empty = ByteBuffer.allocate(0);
ByteBuffer networkOutput = ByteBuffer.allocate(
        engine.getSession().getPacketBufferSize());

while (!engine.isOutboundDone()) {
    SSLEngineResult result =
            engine.wrap(empty, networkOutput);

    networkOutput.flip();
    // Flush toàn bộ networkOutput ra transport.
    networkOutput.compact();

    if (result.getStatus() == SSLEngineResult.Status.BUFFER_OVERFLOW) {
        // Tăng capacity rồi tiếp tục.
    }
}
```

This is an illustrative skeleton; the flush operation must handle partial writes and retain unsent bytes. Do not close the socket immediately after closeOutbound if close_notify is still in the network output buffer.

With non-blocking SocketChannel, you cannot assume the flush finishes in a single call. If pending bytes remain, keep the buffer in read mode or compacted according to the connection state convention, wait for OP_WRITE, and then continue sending; do not call subsequent wrap in a way that overwrites the pending alert.

One side may close outbound while still needing to read data from the peer. Handling half-close must follow the application protocol and the separate inbound/outbound states.

## 29. Detecting truncated connections without close_notify

If the transport reports EOF before the peer sends TLS close_notify, call `closeInbound()` for the engine to check the closure state. The engine may throw `SSLException` when receiving an abnormal EOF.

Do not treat TCP EOF as equivalent to TLS close_notify. EOF without an alert may indicate a mid-stream truncated connection, and the application cannot know whether trailing data was lost.

```java
try {
    engine.closeInbound();
} catch (SSLException e) {
    // Peer đóng transport mà không gửi TLS close_notify.
    // Xử lý như kết thúc TLS bất thường.
}
```

Do not ignore truncation errors if the data is used for transactions, authentication, or tasks requiring integrity. Log the closure status and handle it according to protocol policy.

## 30. ALPN and application protocol selection

ALPN allows the two TLS endpoints to negotiate the application-layer protocol, such as HTTP/2 or HTTP/1.1. The APIs `SSLParameters.setApplicationProtocols` and `SSLEngine.getApplicationProtocol` were added in Java 9.

Client-side example:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setApplicationProtocols(
        new String[] { "h2", "http/1.1" });
engine.setSSLParameters(parameters);

// Sau khi handshake hoàn tất:
String selected = engine.getApplicationProtocol();
```

The server must configure supported protocols and a corresponding protocol selection policy. Only use application protocols that the application actually implements.

If the runtime is older than Java 9, these ALPN APIs are unavailable in the JDK. Do not use reflection or assume the TLS handshake automatically selects the right application-layer protocol without ALPN.

## 31. Mutual TLS and client authentication

In mutual TLS, both client and server verify the peer's certificate. The server requests a client certificate using `setNeedClientAuth(true)` or an appropriate policy; the client must have a KeyManager containing its certificate/private key.

Certificate authentication is only part of authorization. After the handshake, the application still must map the identity in the certificate (subject/SAN or policy-verified information) to a principal/role and check access permissions.

Do not automatically grant high privileges just because a certificate is signed by a trusted CA. The trust chain proves the certificate is trusted per the truststore, while business permissions require a separate policy.

## 32. SSLSession and negotiated session information

After the handshake, you can retrieve the session and record the protocol/cipher suite:

```java
SSLSession session = engine.getSession();

String protocol = session.getProtocol();
String cipherSuite = session.getCipherSuite();
String peerHost = session.getPeerHost();

System.out.println(protocol);
System.out.println(cipherSuite);
System.out.println(peerHost);
```

Before the handshake completes, session information may be in an initial state or not yet reflect the negotiated session. Only record results such as protocol/cipher after the handshake completes.

Do not log private keys, secrets, session tickets, or sensitive data. Log metadata needed for diagnostics, while avoiding storing certificates/tokens or unnecessary personal information.

## 33. Thread safety and engine ownership

`SSLEngine` is not designed for multiple threads to call wrap, unwrap, beginHandshake, or close concurrently without synchronization. A manageable model is a single event loop or a single connection owner coordinating the engine.

Principles:

- Each connection has its own SSLEngine.
- Do not share an engine between two connections.
- Do not call wrap/unwrap concurrently on the same engine.
- Delegated tasks must finish before the engine continues progress that depends on the tasks.
- If tasks are offloaded to an executor, only the owner thread resumes the engine after the tasks complete.
- Manage buffers and Selector state under the same connection owner or explicit lock.

An SSLContext configuration can be shared across multiple connections per application design, but do not share an SSLEngine as a singleton.

## 34. Timeouts, handshake, and resources

The handshake can be delayed by the peer or never complete. The application must set timeouts for:

- TCP connect before TLS.
- TLS handshake.
- Delegated task wait time.
- Inactivity/no-progress during read/write.
- TLS closing and waiting for close_notify per policy.

Limit the number of concurrent handshakes and certificate verification cost to prevent a flood of new connections from exhausting CPU or memory.

Timeouts must be coordinated with the selector, buffers, and engine lifecycle. When canceling a connection, stop related tasks, close the channel, release queues, and prevent stale callbacks from continuing to operate on a closed engine.

## 35. Common errors and diagnostics

| Error | Consequence | Resolution |
|---|---|---|
| Thinking SSLEngine reads/writes sockets itself | No data is transmitted | Implement transport I/O yourself |
| Forgetting setUseClientMode/setting server mode | Handshake fails | Select mode before beginHandshake |
| Not handling NEED_TASK | Handshake stalls | Run delegated tasks |
| Only handling NEED_WRAP/NEED_UNWRAP | Incompatible with some newer JDK flows | Handle NEED_UNWRAP_AGAIN when runtime supports it |
| Calling wait/block in the event loop | Blocks other connections | Use a non-blocking state machine |
| Clearing buffer after partial write | Encrypted bytes are lost | Flip/write/compact and retain pending bytes |
| Discarding bytes on BUFFER_UNDERFLOW | TLS record gets corrupted | Compact and read more |
| Not growing buffer on BUFFER_OVERFLOW | Cannot make progress | Bounded grow and retry |
| Not draining network output | Peer does not receive handshake/data | Flush encrypted bytes |
| Not verifying hostname | Connects to spoofed server | HTTPS endpoint identification |
| Trust-all certificates | Peer authentication lost | Truststore and PKIX validation |
| Enabling legacy protocols/ciphers | Downgraded security level | Follow current TLS policy |
| Closing TCP before close_notify | Peer sees truncation | Send and flush close_notify |
| Treating TCP EOF as TLS close_notify | Misses abnormal termination | Call closeInbound and handle SSLException |
| Sharing engine across threads | Race conditions, corrupted state | Single connection owner |
| Using TLS record as message boundary | Application parser gets wrong framing | Frame at the upper protocol layer |
| Unbounded buffers/queues | Memory exhaustion | Backpressure and per-connection quotas |

## 36. Practice exercises

**Context:** Build a Java client that connects to a TLS server using a non-blocking SocketChannel. The client must support handshake, sending requests, receiving responses, and properly closing the connection.

### Exercise A — Engine initialization

1. Create an SSLContext with a managed truststore.
2. Create an SSLEngine for the hostname and port.
3. Set client mode.
4. Enable the HTTPS endpoint identification algorithm.
5. Select protocols according to the runtime allowlist.

### Exercise B — Handshake state machine

1. Call beginHandshake.
2. Handle NEED_WRAP by wrapping an empty buffer and flushing network output.
3. Handle NEED_UNWRAP by reading from the network and unwrapping.
4. Run delegated tasks on NEED_TASK.
5. Handle NEED_UNWRAP_AGAIN on supporting JDKs.
6. Confirm the handshake completes before application data.

### Exercise C — Buffers and partial I/O

1. Create network input/output and application input/output buffers.
2. Perform flip/compact in the right direction.
3. Simulate partial SocketChannel.write.
4. Handle BUFFER_UNDERFLOW and BUFFER_OVERFLOW.
5. Limit buffer capacity and queues.

### Exercise D — TLS application data

1. Wrap plaintext request.
2. Write all encrypted bytes to the channel.
3. Read response and unwrap into plaintext.
4. Handle message framing separately from TLS records.
5. Inspect protocol/cipher after the handshake.

### Exercise E — Closing and error handling

1. Call closeOutbound.
2. Wrap and flush close_notify.
3. Handle peer close_notify and abnormal EOF.
4. Add handshake timeout and delegated task timeout.
5. Run tests with wrong-hostname certificates, untrusted certificates, and mid-stream truncated connections.

**Completion criteria:** able to explain the TLS/transport boundary, properly coordinate the handshake, manage buffers and partial I/O, authenticate peers, handle close_notify, and build a state machine that does not block the event loop.

## 37. Key takeaways

- `SSLEngine` performs TLS on buffers but does not read/write sockets itself.
- `wrap` turns plaintext into TLS bytes; `unwrap` turns TLS bytes into plaintext.
- Each connection needs its own engine and a single connection owner coordinating state.
- Select client/server mode before `beginHandshake()`.
- Handle NEED_WRAP, NEED_UNWRAP, NEED_TASK, and modern states such as NEED_UNWRAP_AGAIN.
- FINISHED is typically observed via the SSLEngineResult of the operation completing the handshake.
- Delegated tasks must finish before continuing related engine operations.
- Properly manage flip, compact, partial read/write, and pending encrypted bytes.
- BUFFER_UNDERFLOW requires more input; BUFFER_OVERFLOW requires a larger destination.
- Use packet/application buffer sizes from SSLSession as hints, with memory limits and backpressure.
- A TLS record is not an application message boundary.
- Use a trusted truststore and endpoint identification to verify the server.
- Prioritize TLS 1.3/1.2 per provider and security policy; avoid obsolete protocols/ciphers.
- Close outbound with close_notify and treat EOF missing close_notify as abnormal termination.
- ALPN has JDK APIs since Java 9; TLS 1.3 is supported since JDK 11.
- SSLEngine is an API since Java 5 and still applies to non-blocking transport in modern Java.

Key version milestones: `SSLEngine` since Java 5; `SSLParameters` since Java 6; endpoint identification algorithm since Java 7; `StandardCharsets` since Java 7; SNI API in `SSLParameters` since Java 8; ALPN and `NEED_UNWRAP_AGAIN` since Java 9; TLS 1.3 since JDK 11.

### Standard reference documents

- [Java SE API — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html)
- [Java SE API — SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html)
- [Java SE API — SSLContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html)
- [Java SE API — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html)
- [Java SE API — SSLSession](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSession.html)
- [Java SE API — ByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/ByteBuffer.html)
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446.html)
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325.html)
- [Java Secure Socket Extension (JSSE) Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html)
