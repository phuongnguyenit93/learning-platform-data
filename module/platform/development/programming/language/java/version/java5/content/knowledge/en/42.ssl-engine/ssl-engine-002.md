# Creating SSLEngine from SSLContext and Client/Server Modes

## 1. How do SSLContext and SSLEngine work together?

TLS protects data transmitted between two ends of a connection via encryption, integrity checking, and certificate-based identity authentication. In Java, `SSLContext` is the initialization point for TLS configuration and cryptographic material; from that context, the application creates an `SSLEngine` for each connection.

`SSLEngine` implements TLS protocol state independently of sockets. The application controls network reading/writing, while the engine encrypts application data into TLS records and decrypts TLS records into application data. This organization suits servers using NIO, event loops, or asynchronous transports.

`SSLContext` and `SSLEngine` were introduced in Java 5 and remain standard APIs in modern Java. Main components:

- `SSLContext` holds protocol/provider configuration and managers used for authentication and keys.
- `KeyManager` provides the local private key and certificate when a peer requests authentication.
- `TrustManager` decides whether the peer's certificate is trusted.
- `SSLEngine.setUseClientMode()` determines whether the engine performs the handshake as a client or server.
- `beginHandshake()` initiates the TLS negotiation process.
- `wrap()` converts application data into TLS records; `unwrap()` decrypts TLS records into application data.

## 2. Lifecycle from SSLContext to a TLS connection

General workflow:

1. Load the key store or trust store according to deployment policy.
2. Create `KeyManagerFactory` and/or `TrustManagerFactory`.
3. Initialize `SSLContext` with the appropriate managers.
4. Create a separate `SSLEngine` for the connection.
5. Select client mode or server mode before the handshake.
6. Configure peer authentication and necessary TLS parameters.
7. Start the handshake, handling wrap/unwrap and delegated tasks.
8. Once the handshake completes, exchange application data through the engine.
9. Close TLS in an orderly manner to send close_notify.

```text
KeyStore / TrustStore
        |
        v
KeyManagerFactory / TrustManagerFactory
        |
        v
     SSLContext
        |
        +-----------------------+
        |                       |
        v                       v
 createSSLEngine()       createSSLEngine(host, port)
        |                       |
        v                       v
  Server SSLEngine        Client SSLEngine
  clientMode=false        clientMode=true
        |                       |
        +-----------+-----------+
                    |
                    v
             beginHandshake()
                    |
                    v
        NEED_WRAP / NEED_UNWRAP / NEED_TASK
                    |
                    v
             TLS established
                    |
                    v
             wrap / unwrap
```

`SSLContext` can be reused to create multiple engines. Each engine represents a specific connection session; do not use a single `SSLEngine` for multiple independent connections.

## 3. Initializing SSLContext

`SSLContext.getInstance("TLS")` requests the provider to supply a context for the TLS protocol family. The string `"TLS"` does not mean the application only uses one specific TLS version; supported versions and cipher suites also depend on the JDK, provider, security configuration, and peer.

```java
import javax.net.ssl.SSLContext;
import java.security.SecureRandom;

SSLContext context = SSLContext.getInstance("TLS");
context.init(keyManagers, trustManagers, new SecureRandom());
```

The three parameters of `init()`:

| Parameter | Role |
| --- | --- |
| `KeyManager[]` | Local certificate and private key, if requested by the peer |
| `TrustManager[]` | Verifies the peer's certificate |
| `SecureRandom` | Cryptographic randomness source for TLS operations |

If a manager array is `null`, the provider may use its default mechanism. In applications requiring explicit authentication behavior, managers should be explicitly initialized from a managed trust store/key store.

Do not create a `TrustManager` that accepts all certificates. A trust-all configuration eliminates peer authentication and leaves the connection vulnerable to spoofing even though the data is encrypted.

## 4. KeyManagerFactory and server-side certificates

A TLS server typically needs a certificate along with a private key to prove its identity. This information is usually stored in a key store protected by a password and appropriate access permissions.

Example of initializing a key manager from PKCS12:

```java
import java.security.KeyStore;
import javax.net.ssl.KeyManagerFactory;

KeyStore keyStore = KeyStore.getInstance("PKCS12");
keyStore.load(keyStoreInputStream, keyStorePassword);

KeyManagerFactory kmf = KeyManagerFactory.getInstance(
        KeyManagerFactory.getDefaultAlgorithm());
kmf.init(keyStore, privateKeyPassword);

KeyManager[] keyManagers = kmf.getKeyManagers();
```

`keyStoreInputStream` is an opened stream to the key store file managed by the deployment. Close the stream in `finally` after loading completes. Do not write real passwords into source code, command lines, or logs; retrieve secrets from a secret manager or the environment's secure provisioning mechanism.

Creating a context for the server:

```java
SSLContext serverContext = SSLContext.getInstance("TLS");
serverContext.init(
        keyManagers,
        null,
        new SecureRandom());
```

In the example, a TrustManager is not specified because the server does not yet require client certificate authentication. If implementing mutual TLS (mTLS), the server needs a TrustManager to verify client certificates and must configure the engine to require client authentication.

## 5. TrustManagerFactory and peer verification

A trust manager checks the peer's certificate chain against configured trust anchors. The client typically must verify the server certificate; the server only needs to verify the client certificate if the application protocol requires mTLS.

Using the runtime's default trust store:

```java
import java.security.KeyStore;
import javax.net.ssl.TrustManagerFactory;

TrustManagerFactory tmf = TrustManagerFactory.getInstance(
        TrustManagerFactory.getDefaultAlgorithm());
tmf.init((KeyStore) null);

TrustManager[] trustManagers = tmf.getTrustManagers();
```

`init((KeyStore) null)` instructs the provider to use the default trust store per runtime configuration. If the application uses a dedicated trust store, load the corresponding `KeyStore` and pass it into `init()`.

Creating a context for the client:

```java
SSLContext clientContext = SSLContext.getInstance("TLS");
clientContext.init(
        null,
        trustManagers,
        new SecureRandom());
```

If the client needs to send its own certificate in mTLS, also pass `KeyManager[]` as the first parameter. Trust manager and key manager have different responsibilities: one verifies the peer, while the other provides local identity.

### 5.1. Certificate chain verification and hostname verification

Certificate chain verification answers the question: is the certificate signed by a trusted CA or trust anchor, still valid, and compliant with policy?

Hostname verification answers a different question: was that valid certificate issued for the exact hostname the client intends to connect to?

These two steps cannot replace each other. A valid certificate for host A does not prove the identity of host B.

On modern JDKs, a client using `SSLParameters` can set the endpoint identification algorithm before the handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);
```

`SSLParameters` was added in Java 6; the `setEndpointIdentificationAlgorithm()` method has existed since Java 7. The value `"HTTPS"` applies HTTPS endpoint verification rules. For other application protocols, use the identification policy appropriate for that protocol. This is a modern configuration, not an API available in Java 5.

Do not disable hostname verification just to work around certificate errors. Fix the SAN/hostname, trust chain, or endpoint configuration properly.

## 6. Creating SSLEngine for the client role

A client usually knows the target host and port. Use the overload with peer host/port to provide peer information to the engine:

```java
String host = "api.example.net";
int port = 443;

SSLEngine engine = clientContext.createSSLEngine(host, port);
engine.setUseClientMode(true);
```

Client mode makes the engine initiate the handshake in the client role. `setUseClientMode(true)` must be called before `beginHandshake()` or before the engine implicitly starts a handshake via wrap/unwrap.

Afterward, configure hostname verification and other SSLParameters before starting the handshake:

```java
SSLParameters parameters = engine.getSSLParameters();
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);

engine.beginHandshake();
```

Peer host/port lets the engine know peer information during TLS processing. Passing the host should not be understood as replacing hostname verification; the application needs to enable endpoint identification or perform identity checks according to its protocol.

## 7. Creating SSLEngine for the server role

A server usually creates an engine without needing peer host/port:

```java
SSLEngine engine = serverContext.createSSLEngine();
engine.setUseClientMode(false);
```

Server mode makes the engine wait for ClientHello and negotiate in the server role. The server context must have a key manager providing an appropriate certificate/private key for the TLS configuration and client requirements.

Do not use a client context lacking a private key to create a server engine and expect the server to automatically have a certificate. Context initialization must accurately reflect the role and cryptographic material of the endpoint.

## 8. Mutual TLS and requiring client certificates

In mTLS, both client and server authenticate using certificates. The server requires the client to send a certificate; the client needs a key manager holding an appropriate identity; the server needs a trust manager that trusts the CA issuing the client certificate.

On the server engine:

```java
SSLEngine engine = serverContext.createSSLEngine();
engine.setUseClientMode(false);
engine.setNeedClientAuth(true);
```

`setNeedClientAuth(true)` requires the client to provide a certificate. If the client does not send a suitable certificate or the certificate is not accepted by the trust manager, the handshake will fail.

On the client, the context must have a key manager if the client needs to present a certificate:

```java
SSLContext mutualTlsClientContext =
        SSLContext.getInstance("TLS");
mutualTlsClientContext.init(
        clientKeyManagers,
        trustManagers,
        new SecureRandom());

SSLEngine clientEngine =
        mutualTlsClientContext.createSSLEngine(host, port);
clientEngine.setUseClientMode(true);
```

Only enable mTLS when the system has a process for issuing, rotating, and revoking client certificates. Do not share a single certificate across multiple users or services if policy requires individual identification.

## 9. Selecting protocols and cipher suites per current policy

The TLS protocol and cipher suite are negotiated between both ends. The JDK/provider has a supported set and defaults that change across versions, security updates, and system policies.

Inspecting engine configuration:

```java
System.out.println(
        Arrays.toString(engine.getSupportedProtocols()));
System.out.println(
        Arrays.toString(engine.getEnabledProtocols()));
System.out.println(
        Arrays.toString(engine.getEnabledCipherSuites()));
```

Principles:

- Use a JDK that is still supported and receives security patches.
- Prioritize TLS 1.3 and TLS 1.2 when supported by the runtime/provider and allowed by system policy.
- Do not enable SSLv3, TLS 1.0, or TLS 1.1 for new systems.
- Do not force weak cipher suites or algorithms that have been removed from security policy.
- Prefer modern JDK secure defaults; only override when there is an evaluated compatibility requirement with a clear deprecation deadline.

`SSLContext.getInstance("TLS")` does not guarantee the same set of protocols on every JDK. Do not rely on the context name to infer the actual TLS version; inspect enabled protocols and deployment policy.

TLS 1.3 does not exist on the Java 5 runtime. The `SSLContext` and `SSLEngine` concepts started in Java 5, but current secure deployments must run on a modern JDK with appropriate protocol support and patches. Do not deploy new systems on an end-of-life Java 5 runtime.

## 10. Handshake and SSLEngine states

After configuring the role, call:

```java
engine.beginHandshake();
```

The engine may ask the application to perform one of the following actions:

| HandshakeStatus | Meaning | What the application needs to do |
| --- | --- | --- |
| `NEED_WRAP` | Needs to generate TLS records to send to the peer | Call `wrap()` and send bytes out to the transport |
| `NEED_UNWRAP` | Needs to receive more TLS records from the peer | Read bytes into the network buffer then call `unwrap()` |
| `NEED_TASK` | Has delegated tasks that need to run | Fetch tasks via `getDelegatedTask()` and execute them |
| `NEED_UNWRAP_AGAIN` | The JDK can process additional data already inside the engine without reading new network bytes | Call `unwrap()` again with current data/buffers per engine state |
| `FINISHED` | Handshake just completed in the operation result | Switch to exchanging application data |
| `NOT_HANDSHAKING` | No handshake is pending | Can process application data or start a handshake when appropriate |

`FINISHED` typically appears in the `SSLEngineResult` of the wrap/unwrap call that completes the handshake. When calling `engine.getHandshakeStatus()` afterward, the engine usually returns `NOT_HANDSHAKING`.

`NEED_UNWRAP_AGAIN` was added in Java 9. When encountering this status, the event loop should not mechanically wait for the socket to become readable; the engine is requesting to continue unwrapping data already held internally or in the current buffer. For code that must stay Java 5 compatible, this status does not exist; on modern JDKs, you must handle the statuses the runtime can return.

A handshake may require multiple rounds of wrap/unwrap. Do not assume a single `beginHandshake()` call is enough for the connection to be ready.

## 11. wrap() and unwrap()

Two core methods:

- `wrap(src, dst)` reads plaintext data from the source buffer, encrypts it, and writes TLS records into the destination network buffer.
- `unwrap(src, dst)` reads TLS records from the source network buffer, decrypts them, and writes plaintext into the destination application buffer.

```text
Ứng dụng gửi dữ liệu
      |
      v
 applicationOut (plaintext)
      |
      v
  SSLEngine.wrap()
      |
      v
 networkOut (TLS records)
      |
      v
 SocketChannel / transport

SocketChannel / transport
      |
      v
 networkIn (TLS records)
      |
      v
 SSLEngine.unwrap()
      |
      v
 applicationIn (plaintext)
      |
      v
 Ứng dụng nhận dữ liệu
```

`SSLEngine` does not read or write sockets itself. The application must manage the transport, buffers, partial read/write, and backpressure.

## 12. Distinguishing SSLEngineResult.Status from HandshakeStatus

Each call to `wrap()` or `unwrap()` returns an `SSLEngineResult`. The result has two distinct categories of status:

| Status group | Value | Meaning |
| --- | --- | --- |
| Result status | `OK` | Operation completed under current conditions |
| Result status | `BUFFER_OVERFLOW` | Destination buffer does not have enough space |
| Result status | `BUFFER_UNDERFLOW` | Source buffer does not yet have enough bytes for a TLS record |
| Result status | `CLOSED` | Engine has closed the corresponding direction |
| Handshake status | `NEED_WRAP` | Need to generate more TLS records |
| Handshake status | `NEED_UNWRAP` | Need to receive more TLS records |
| Handshake status | `NEED_UNWRAP_AGAIN` | Need to call unwrap again without waiting for a new network read |
| Handshake status | `NEED_TASK` | Need to run delegated tasks |
| Handshake status | `FINISHED` | Handshake completed in this operation |
| Handshake status | `NOT_HANDSHAKING` | No handshake pending |

Do not confuse `OK` with `FINISHED`: `OK` speaks about the buffer operation result; `FINISHED` speaks about the handshake status.

## 13. Delegated tasks

When a handshake requires auxiliary work, the engine returns `NEED_TASK`. The application retrieves tasks:

```java
Runnable task;
while ((task = engine.getDelegatedTask()) != null) {
    task.run();
}
```

Tasks can perform work such as certificate verification or provider-dependent cryptography. Required tasks must finish running before continuing the handshake.

In an NIO server with many connections, slow tasks should not run on the event-loop thread if doing so blocks other connections. Tasks can be offloaded to an appropriate executor, but you must ensure the engine does not continue wrap/unwrap before its tasks finish.

Do not invent tasks on behalf of the engine and do not skip `NEED_TASK`. If delegated tasks are not executed, the handshake may not progress.

## 14. ByteBuffer management

`SSLEngine` requires the application to manage buffers. It is necessary to understand the two modes:

- Write mode: the buffer has free space to write new bytes.
- Read mode: the buffer has been flipped and has data ready to read.

### 14.1. Network input

After the transport reads bytes into `networkIn`, the buffer is in write mode. Before calling `unwrap()`, you must `flip()`. After unwrap, call `compact()` to retain unprocessed bytes and make room for the next read:

```java
networkIn.flip();
SSLEngineResult result =
        engine.unwrap(networkIn, applicationIn);
networkIn.compact();
```

If `BUFFER_UNDERFLOW` is received, the record may be incomplete. Keep the remaining bytes in the buffer, read more from the transport, and try again.

### 14.2. Network output

Before wrap, the destination buffer must have free space. After wrap, flip the buffer so the transport can read:

```java
networkOut.clear();
SSLEngineResult result =
        engine.wrap(applicationOut, networkOut);
networkOut.flip();

while (networkOut.hasRemaining()) {
    channel.write(networkOut);
}
```

With a non-blocking channel, `write()` may write partially or return 0. Do not clear the buffer and write new data while old TLS bytes are still unsent; the remaining portion must be preserved to continue on the next writable event.

### 14.3. Buffer overflow

`BUFFER_OVERFLOW` means the destination buffer lacks space for the operation's output. Larger buffers can be allocated based on the session's suggested sizes:

```java
int packetSize = engine.getSession().getPacketBufferSize();
int applicationSize =
        engine.getSession().getApplicationBufferSize();
```

These are initial suggested sizes, not a guarantee that every wrap/unwrap call will always fit. When growing a buffer, preserve unsent/unprocessed data.

## 15. Client and server engine configuration example

The example below shows the configuration order. Loading the key store and trust store is performed in the preceding context initialization step:

```java
// Client
SSLEngine clientEngine =
        clientContext.createSSLEngine("api.example.net", 443);
clientEngine.setUseClientMode(true);

SSLParameters clientParameters =
        clientEngine.getSSLParameters();
clientParameters.setEndpointIdentificationAlgorithm("HTTPS");
clientEngine.setSSLParameters(clientParameters);

clientEngine.beginHandshake();

// Server
SSLEngine serverEngine = serverContext.createSSLEngine();
serverEngine.setUseClientMode(false);

// Bật nếu hệ thống yêu cầu mutual TLS.
serverEngine.setNeedClientAuth(true);

serverEngine.beginHandshake();
```

In the server example, `setNeedClientAuth(true)` is only appropriate if the server context has been configured with a TrustManager and the client has a suitable certificate/key manager. If not using mTLS, omit this setting.

Client and server must exchange TLS records over an actual transport. The two code snippets above do not create sockets, do not send ClientHello, and do not complete the handshake themselves.

## 16. Closing TLS connections properly

TLS has a session closure message `close_notify`. When the application wants to finish sending data:

```java
engine.closeOutbound();
```

Then continue calling `wrap()` with an empty application buffer to generate the TLS close_notify, and send all remaining bytes out to the transport. Upon receiving closure data from the peer, `unwrap()` may return the `CLOSED` status.

If the transport closes abruptly without receiving close_notify, trailing stream data may be truncated. Do not treat socket EOF as a clean TLS session termination in every case. You need to distinguish a TLS-confirmed close from an abnormally aborted connection.

## 17. Thread-safety and engine ownership

`SSLEngine` is not designed for multiple threads to concurrently call wrap, unwrap, or alter handshake state on the same instance. Common organization:

- Each connection has its own `SSLEngine`.
- A single event loop or owner thread serializes operations on the engine.
- If delegated tasks run on an executor, synchronize the completion point before the engine continues processing.
- Do not share network buffers currently undergoing wrap/unwrap across connections.
- `SSLContext` can be used as a shared configuration to create engines; engines still must be isolated per connection.

Do not create a single shared engine as a singleton for the entire server. Handshake state, session, and buffers are per-connection state.

## 18. Common mistakes

| Mistake | Cause | Resolution |
| --- | --- | --- |
| Using a server context for a client or vice versa without appropriate managers | Context lacks required trust/key material | Initialize managers according to role and authentication policy |
| Forgetting `setUseClientMode()` | Engine runs in the wrong default role or unwanted configuration | Select mode explicitly before the handshake |
| Changing mode after handshake has started | Engine has already transitioned protocol state | Create a new engine and configure before `beginHandshake()` |
| Thinking `createSSLEngine(host, port)` verifies hostname automatically | Peer metadata does not replace endpoint identification | Configure hostname verification per protocol |
| Using a TrustManager that accepts all certificates | Skips peer verification | Use a proper trust store and certificate validation |
| Enabling mTLS without a client key manager | Client cannot provide a certificate | Issue a client certificate and configure KeyManagerFactory |
| Thinking SSLEngine reads/writes sockets itself | Engine only processes TLS records and buffers | Integrate with SocketChannel or a transport yourself |
| Ignoring `NEED_TASK` | Handshake does not complete | Run delegated tasks then continue |
| Confusing `BUFFER_UNDERFLOW` with a certificate error | Network record may not have been fully read yet | Retain bytes and read more |
| Calling `clear()` when output is not yet fully sent | Drops remaining TLS bytes | Keep the unwritten portion and continue when transport is writable |
| Using one engine for multiple connections | Mixes handshake/session state | Create one engine per connection |
| Enabling legacy protocols/ciphers indefinitely for compatibility | Reduces protection level | Prioritize TLS 1.3/1.2 with a clear deprecation plan for legacy compatibility |
| Treating transport EOF as close_notify | Can miss truncation | Check TLS close status and handle abnormal disconnects |

## 19. Self-check exercises

1. Explain the roles of SSLContext and SSLEngine.
2. State the difference between KeyManager and TrustManager.
3. Why does a TLS server usually need a key store while a client needs a trust store?
4. Write a snippet creating an SSLContext with a TrustManagerFactory using the default trust store.
5. Create a client SSLEngine with host and port, then select client mode.
6. Create a server SSLEngine and explain why a key manager is required.
7. What configuration does mutual TLS require on the server and client?
8. Why is verifying the certificate chain not enough to verify the hostname?
9. Explain the difference between wrap() and unwrap().
10. List the HandshakeStatus values and their corresponding actions.
11. Distinguish SSLEngineResult.Status from HandshakeStatus.
12. Why must delegated tasks be run when the engine returns NEED_TASK?
13. Explain how flip() and compact() are used for the network input buffer.
14. What happens if a non-blocking write sends only part of a TLS record?
15. Why should an SSLEngine not be shared across multiple threads or multiple connections?
16. Why should new deployments not run on a Java 5 runtime even though SSLEngine was introduced in Java 5?

## 20. Principles for applying in modern Java

- Use `SSLContext` to manage TLS configuration and create engines; use one `SSLEngine` per connection.
- Configure KeyManager/TrustManager from managed key stores and trust stores; do not use trust-all.
- Select client/server mode before starting the handshake.
- For clients, verify both the certificate chain and hostname according to the protocol.
- Enable mTLS only when two-way certificate management processes are in place.
- Use a supported JDK/provider, prioritizing TLS 1.3/1.2 and current security defaults.
- Properly handle NEED_WRAP, NEED_UNWRAP, NEED_TASK, and buffer result statuses.
- Handle NEED_UNWRAP_AGAIN on JDK 9+ by continuing unwrap per engine state without waiting for new network data.
- Manage network transport, partial I/O, buffer modes, and backpressure yourself.
- Serialize operations on each engine; do not share engines across connections.
- Close TLS in an orderly manner and distinguish close_notify from abnormally terminated transport.
- Treat Java 5 as the API's origin milestone; real-world deployments today must use a modern JDK supporting secure TLS.

## References

- [Java SE 25 API – SSLContext](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLContext.html) — initializing contexts and creating engines.
- [Java SE 25 API – SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html) — client/server modes, handshake, wrap, unwrap, and closing engines.
- [Java SE 25 API – SSLEngineResult](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngineResult.html) — operation statuses and handshake statuses.
- [Java SE 25 API – SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html) — endpoint identification and TLS parameters.
- [Java SE 25 JSSE Reference Guide](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html) — JSSE architecture, TLS, and certificate management.
- [RFC 8446 – TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html) — handshake, record protocol, and TLS session closure.
