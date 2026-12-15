# DTLS with SSLEngine for Datagram Communication (Java 9+)

## 1. What problem does DTLS solve?

**Datagram Transport Layer Security (DTLS)** brings the security properties of TLS to **datagram** transports such as UDP: peer authentication when configured, and payload confidentiality and integrity. Unlike ordinary TLS layered over a reliable byte stream like TCP, UDP can **drop packets, duplicate packets, reorder them, or deliver datagrams with varying latency**. DTLS designs its records and handshake around those traits; it **does not turn UDP into TCP**, and does not promise every application payload arrives or arrives in order.

Java 9 added DTLS to the Java Secure Socket Extension (JSSE) and the SunJSSE provider via `SSLEngine`. Modern JDKs continue to provide DTLS 1.2. Per current SunJSSE documentation, the advertised versions are `DTLSv1.2` and `DTLSv1.0`; **choose DTLS 1.2** for current practice. DTLS 1.0 is disabled under modern JDK default security policy and should not be re-enabled. RFC 9147 defines DTLS 1.3, yet the existence of a specification does not mean `SSLContext.getInstance("DTLS")` in the current JDK implements `DTLSv1.3`; verify provider capabilities rather than guessing protocol names.

### Where do DTLS, UDP, and SSLEngine sit in the stack?

```text
Application               Application
  |                          ^
  v                          |
Plaintext ByteBuffer     Plaintext ByteBuffer
  |                          ^
  v                          |
SSLEngine.wrap()         SSLEngine.unwrap()
  |                          ^
  v                          |
DTLS record bytes        DTLS record bytes
  |                          ^
  v                          |
DatagramSocket.send() -> UDP network -> DatagramSocket.receive()
```

`SSLEngine` **opens no sockets, sends no UDP packets, and waits on no timers itself**. It handles encryption/decryption and handshake progression. The application owns the `DatagramSocket` or `DatagramChannel`, peer address identity, packet queues, timer scheduling, and event loop.

Practical comparison:

| Mechanism | Application data | Primary concern |
| --- | --- | --- |
| Plain UDP | Datagrams containing data unprotected by DTLS | No default guarantees for authentication, encryption, integrity, or delivery |
| TLS + TCP | Secure byte stream over a TCP connection | TCP handles ordering/retransmission; application still frames its own messages |
| DTLS + UDP | Protected records sent inside datagrams | Protects payloads, yet application still handles packet loss, delay, duplication, and ordering |
| `SSLEngine` | Converts plaintext `ByteBuffer` ↔ TLS/DTLS records | I/O loop and handshake progress are driven entirely by the application |

**When to use:** application protocols that genuinely need datagram semantics (e.g., telemetry, real-time signaling, UDP-based systems) while requiring protected exchanges. If you only want to secure a normal TCP connection, `SSLSocket` or higher-level TLS APIs are simpler. Do not choose DTLS merely assuming UDP is always faster than TCP; reliability and operational complexity fall on the application.

## 2. Creating a secure DTLS engine

Both sides must take opposite roles: **client** calls `setUseClientMode(true)` and **server** calls `setUseClientMode(false)`. Create the engine via `SSLContext.getInstance("DTLS")`; set protocols and `SSLParameters` **before** `beginHandshake()`.

Core configuration example (`context`, `peerHost`, `peerPort` are application parameters; this snippet sits inside an existing method):

```java
SSLEngine engine = context.createSSLEngine(peerHost, peerPort);
engine.setUseClientMode(isClient);
engine.setEnabledProtocols(new String[] {"DTLSv1.2"});

SSLParameters params = engine.getSSLParameters();
params.setMaximumPacketSize(1200);
params.setEnableRetransmissions(true);
if (isClient) {
    params.setEndpointIdentificationAlgorithm("HTTPS");
}
engine.setSSLParameters(params);
engine.beginHandshake();
```

- `SSLContext` holds the `KeyManager` and `TrustManager`. The server needs a private key and suitable certificate to authenticate; the client needs a trust source to verify the server certificate. Never use a custom "trust everything" manager.
- `peerHost` and `peerPort` passed to `createSSLEngine` serve as hints to the provider/identity checks and do **not** make the engine open a UDP connection. Only `DatagramSocket`/`DatagramChannel` selects actual send/receive addresses.
- `setEndpointIdentificationAlgorithm("HTTPS")` requires host identity checking in the certificate when the client uses corresponding DNS/IP names; appropriate when the service uses that identity style. A valid trust chain is **not enough** without verifying the intended peer. The demo certificate below declares SAN `localhost`/`127.0.0.1`.
- `setMaximumPacketSize(1200)` sets the expected packet limit so the provider sizes DTLS records/fragments accordingly. Pick this value considering path MTU plus IP/UDP overhead. It is not a guarantee against network packet loss or fragmentation on every path; never manually split a single DTLS record's bytes arbitrarily across two packets.
- `setEnableRetransmissions(true)` enables the DTLS engine's **handshake** retransmission support; the application must still supply timers and trigger `wrap()` upon receive timeouts.
- For servers requiring client authentication (mTLS), configure `setNeedClientAuth(true)` **and** provide matching `KeyManager`/`TrustManager` on both sides. Do not enable mTLS merely by flipping a boolean when clients lack certificates.

`SSLParameters` also offers `setApplicationProtocols(...)` for **ALPN**, letting both sides agree on an application protocol during the handshake. The full demo below uses ALPN with a custom label `telemetry/1`; this label is only an example, not a universal standard.

## 3. An SSLEngine is a state machine

`SSLEngine.wrap(plain, network)` consumes plaintext from `plain` and writes protected DTLS records into `network`. During a handshake, `plain` can be an empty buffer while `wrap` still emits ClientHello, ServerHello, certificates, Finished, or retransmissions. One DTLS `wrap` call produces **at most one DTLS record** per SunJSSE documentation; if status remains `NEED_WRAP`, call it again to emit remaining records of the same handshake flight.

`SSLEngine.unwrap(network, plain)` reads a record received from the network and writes verified plaintext into `plain`, or advances the handshake. Never pass UDP application payloads into business logic **before** `unwrap` successfully authenticates them.

### HandshakeStatus: what must the application do?

| `engine.getHandshakeStatus()` | Action the application must take |
| --- | --- |
| `NEED_WRAP` | Call `wrap` with an empty app buffer; extract bytes from the net buffer and **send via UDP to the right peer**. Continue looping while status still needs wrap |
| `NEED_UNWRAP` | Receive a datagram from the peer and call `unwrap`; on handshake timeout, call `wrap` to let the engine generate retransmissions |
| `NEED_UNWRAP_AGAIN` | **Do not wait for more UDP**; call `unwrap` again, possibly with `ByteBuffer.allocate(0)`, to process handshake messages already buffered by the engine |
| `NEED_TASK` | Fetch and run all tasks from `getDelegatedTask()`, then recheck status |
| `NOT_HANDSHAKING` | Initial handshake is complete or engine is not currently handshaking; after `beginHandshake` and processing all states, application data can flow |

`FINISHED` is an `SSLEngineResult.HandshakeStatus` reported **when a `wrap/unwrap` call has just completed the handshake**; Java documentation explicitly notes `engine.getHandshakeStatus()` does not return `FINISHED`. Inspect `SSLEngineResult.getHandshakeStatus()` if you need to detect that exact transition, or observe `NOT_HANDSHAKING` after an initiated handshake.

### Status of a single wrap/unwrap call

`SSLEngineResult` also provides `getStatus()`, `bytesConsumed()`, `bytesProduced()`, and `getHandshakeStatus()`. Do not confuse `Status` with `HandshakeStatus`:

- `OK`: operation succeeded; still inspect bytes consumed/produced and the next handshake status.
- `BUFFER_OVERFLOW`: destination buffer is too small. Grow per `SSLSession.getPacketBufferSize()` or `getApplicationBufferSize()` and retry. Do not emit partial datagrams.
- `BUFFER_UNDERFLOW`: insufficient data to read a record; in DTLS communication, verify the received datagram/record. Do not blindly concatenate bytes of two arbitrary datagrams as in a TCP stream.
- `CLOSED`: engine has closed or is closing; process alerts and session teardown.

Every `ByteBuffer` tracks `position`/`limit`: after `wrap`, call `flip()` before reading bytes to send; after `unwrap`, call `flip()` on the application buffer before decoding. Size buffers using `getSession().getPacketBufferSize()` and `getSession().getApplicationBufferSize()`; refresh after handshake if needed since record sizes may change.

### Retransmission timers: how DTLS differs from TLS/TCP

DTLS includes a **handshake message** retransmission mechanism, yet `SSLEngine` knows nothing about UDP sockets and has no network clock. When `NEED_UNWRAP` exceeds a timeout, the application calls `wrap` with an empty app buffer; the DTLS provider can then re-emit the appropriate handshake flight. Timeout durations, backoff, retry counts, and overall deadlines are controlled by the application. Do not declare handshake failure after a single lost packet; nor should you loop forever in a broken environment.

`NEED_UNWRAP_AGAIN` handles cases where the engine retained an out-of-order handshake message received early and can now process it internally. This is **not** a request to receive another datagram. **Retransmission** and **processing already-buffered messages** are two separate mechanisms.

Application data after the handshake **is not automatically retransmitted by DTLS to guarantee delivery**. If exactly-once delivery, strict ordering, or delivery acknowledgments are required, the application protocol must design sequences, ACKs, timeouts, and idempotency itself, or choose a more suitable transport.

## 4. Complete example: client/server exchanging DTLS 1.2 datagrams on localhost

This demo uses **Java 17+**, PKCS#12 keystores, and a server and client running in the same JVM using **two real UDP `DatagramSocket`s** over loopback. The server holds a certificate; the client trusts that exact certificate and verifies the `localhost` name. Both sides perform a DTLS handshake, agree on ALPN `telemetry/1`, the client encrypts a message, and the server decrypts it.

**This is a runnable lab**, not an Internet deployment configuration: self-signed certificates and hardcoded passwords are for local environments only. The demo exchanges a single short datagram and does not replace real-world networking layers needing multiple connections, authorization, monitoring, rate limiting, and proper session shutdown.

### 4.1. Generating certificates for the lab

From a dedicated working directory, use the JDK's `keytool` (one command per line):

```bash
keytool -genkeypair -alias dtls-server -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 365 -dname "CN=localhost" -ext "SAN=DNS:localhost,IP:127.0.0.1" -storetype PKCS12 -keystore server.p12 -storepass changeit -keypass changeit -noprompt
keytool -exportcert -alias dtls-server -keystore server.p12 -storepass changeit -rfc -file server.cer
keytool -importcert -alias dtls-server -file server.cer -keystore trust.p12 -storetype PKCS12 -storepass changeit -noprompt
```

This creates `server.p12` (containing the server's private key and certificate) and `trust.p12` (containing the certificate trusted by the client). `server.cer` is an intermediate export for importing; the lab reads the two `.p12` files. Never commit real keystores or production passwords to repositories.

### 4.2. DtlsAlpnDemo.java

Save this content into **`DtlsAlpnDemo.java`** in the same directory as the two PKCS#12 files:

```java
import javax.net.ssl.*;
import java.net.*;
import java.nio.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.security.*;
import java.util.concurrent.*;

public class DtlsAlpnDemo {
    private static final ByteBuffer EMPTY = ByteBuffer.allocate(0);

    private static SSLContext serverContext() throws Exception {
        char[] password = "changeit".toCharArray();
        KeyStore keys = KeyStore.getInstance("PKCS12");
        try (var in = Files.newInputStream(Path.of("server.p12"))) {
            keys.load(in, password);
        }
        KeyManagerFactory kmf =
                KeyManagerFactory.getInstance(KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(keys, password);

        SSLContext context = SSLContext.getInstance("DTLS");
        context.init(kmf.getKeyManagers(), null, new SecureRandom());
        return context;
    }

    private static SSLContext clientContext() throws Exception {
        char[] password = "changeit".toCharArray();
        KeyStore trusted = KeyStore.getInstance("PKCS12");
        try (var in = Files.newInputStream(Path.of("trust.p12"))) {
            trusted.load(in, password);
        }
        TrustManagerFactory tmf =
                TrustManagerFactory.getInstance(TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trusted);

        SSLContext context = SSLContext.getInstance("DTLS");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());
        return context;
    }

    private static SSLEngine configure(
            SSLContext context, boolean client, String peerHost, int peerPort) {
        SSLEngine engine = context.createSSLEngine(peerHost, peerPort);
        engine.setUseClientMode(client);
        engine.setEnabledProtocols(new String[] {"DTLSv1.2"});

        SSLParameters parameters = engine.getSSLParameters();
        parameters.setMaximumPacketSize(1200);
        parameters.setEnableRetransmissions(true);
        parameters.setApplicationProtocols(new String[] {"telemetry/1"});
        if (client) {
            parameters.setEndpointIdentificationAlgorithm("HTTPS");
        }
        engine.setSSLParameters(parameters);
        return engine;
    }

    // Produces at most one DTLS record and sends it over UDP, even with an empty app buffer.
    private static void sendHandshakeRecord(
            SSLEngine engine, DatagramSocket socket, SocketAddress peer)
            throws Exception {

        ByteBuffer network =
                ByteBuffer.allocate(engine.getSession().getPacketBufferSize());
        SSLEngineResult result = engine.wrap(EMPTY.duplicate(), network);

        switch (result.getStatus()) {
            case OK, CLOSED -> { }
            case BUFFER_OVERFLOW ->
                    throw new SSLException("Network buffer too small");
            case BUFFER_UNDERFLOW ->
                    throw new SSLException("Unexpected wrap underflow");
        }

        network.flip();
        if (network.hasRemaining()) {
            byte[] bytes = new byte[network.remaining()];
            network.get(bytes);
            socket.send(new DatagramPacket(bytes, bytes.length, peer));
        }
    }

    private static void unwrapHandshake(
            SSLEngine engine, ByteBuffer network) throws Exception {

        ByteBuffer application =
                ByteBuffer.allocate(engine.getSession().getApplicationBufferSize());
        int attempts = 8;

        do {
            if (--attempts < 0) {
                throw new SSLException("Too many unwrap operations");
            }

            SSLEngineResult result = engine.unwrap(network, application);
            switch (result.getStatus()) {
                case OK -> { }
                case BUFFER_OVERFLOW ->
                        throw new SSLException("Application buffer too small");
                case BUFFER_UNDERFLOW ->
                        throw new SSLException("Incomplete DTLS datagram");
                case CLOSED ->
                        throw new SSLException("Peer closed during handshake");
            }

            if (result.bytesConsumed() == 0 && result.bytesProduced() == 0) {
                break;
            }
        } while (network.hasRemaining());
    }

    private static void handshake(
            SSLEngine engine, DatagramSocket socket, SocketAddress peer)
            throws Exception {

        engine.beginHandshake();
        long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(20);
        socket.setSoTimeout(350);
        int attempts = 0;

        while (System.nanoTime() < deadline && attempts++ < 300) {
            switch (engine.getHandshakeStatus()) {
                case NEED_TASK -> {
                    Runnable task;
                    while ((task = engine.getDelegatedTask()) != null) {
                        task.run();
                    }
                }
                case NEED_WRAP ->
                        sendHandshakeRecord(engine, socket, peer);

                case NEED_UNWRAP -> {
                    DatagramPacket packet =
                            new DatagramPacket(new byte[4096], 4096);
                    try {
                        socket.receive(packet);
                        if (!peer.equals(packet.getSocketAddress())) {
                            continue;
                        }
                        unwrapHandshake(engine, ByteBuffer.wrap(
                                packet.getData(),
                                packet.getOffset(),
                                packet.getLength()));
                    } catch (SocketTimeoutException timeout) {
                        // In DTLS, wrap() while in NEED_UNWRAP
                        // can trigger retransmission of handshake records.
                        sendHandshakeRecord(engine, socket, peer);
                    }
                }

                case NEED_UNWRAP_AGAIN ->
                        unwrapHandshake(engine, ByteBuffer.allocate(0));

                case NOT_HANDSHAKING, FINISHED -> {
                    return;
                }
            }
        }
        throw new SSLException("DTLS handshake timed out");
    }

    private static void sendMessage(
            SSLEngine engine, DatagramSocket socket,
            SocketAddress peer, String message) throws Exception {

        ByteBuffer plaintext =
                ByteBuffer.wrap(message.getBytes(StandardCharsets.UTF_8));

        while (plaintext.hasRemaining()) {
            ByteBuffer network =
                    ByteBuffer.allocate(engine.getSession().getPacketBufferSize());
            SSLEngineResult result = engine.wrap(plaintext, network);
            if (result.getStatus() != SSLEngineResult.Status.OK) {
                throw new SSLException(
                        "Cannot encrypt: " + result.getStatus());
            }

            network.flip();
            byte[] bytes = new byte[network.remaining()];
            network.get(bytes);
            socket.send(new DatagramPacket(bytes, bytes.length, peer));
        }
    }

    private static String receiveMessage(
            SSLEngine engine, DatagramSocket socket,
            SocketAddress peer) throws Exception {

        DatagramPacket packet = new DatagramPacket(new byte[4096], 4096);
        socket.setSoTimeout(2500);

        do {
            socket.receive(packet);
        } while (!peer.equals(packet.getSocketAddress()));

        ByteBuffer plaintext =
                ByteBuffer.allocate(engine.getSession().getApplicationBufferSize());
        SSLEngineResult result = engine.unwrap(
                ByteBuffer.wrap(
                        packet.getData(),
                        packet.getOffset(),
                        packet.getLength()),
                plaintext);

        if (result.getStatus() != SSLEngineResult.Status.OK) {
            throw new SSLException("Cannot decrypt: " + result.getStatus());
        }

        plaintext.flip();
        return StandardCharsets.UTF_8.decode(plaintext).toString();
    }

    public static void main(String[] args) throws Exception {
        InetAddress loopback = InetAddress.getLoopbackAddress();

        try (DatagramSocket serverSocket = new DatagramSocket(0, loopback);
             DatagramSocket clientSocket = new DatagramSocket(0, loopback)) {

            SocketAddress serverAddress =
                    new InetSocketAddress(loopback, serverSocket.getLocalPort());
            SocketAddress clientAddress =
                    new InetSocketAddress(loopback, clientSocket.getLocalPort());

            SSLEngine server = configure(
                    serverContext(), false, "localhost", clientSocket.getLocalPort());
            SSLEngine client = configure(
                    clientContext(), true, "localhost", serverSocket.getLocalPort());

            ExecutorService executor = Executors.newSingleThreadExecutor();
            try {
                Future<String> serverReceived = executor.submit(() -> {
                    handshake(server, serverSocket, clientAddress);
                    return receiveMessage(server, serverSocket, clientAddress);
                });

                handshake(client, clientSocket, serverAddress);
                sendMessage(client, clientSocket, serverAddress, "Xin chao DTLS");

                System.out.println(
                        "negotiated: " + client.getSession().getProtocol());
                System.out.println(
                        "ALPN: " + client.getApplicationProtocol());
                System.out.println(
                        "server read: " + serverReceived.get(10, TimeUnit.SECONDS));
            } finally {
                executor.shutdownNow();
            }
        }
    }
}
```

Compile and run (from the directory containing `server.p12` and `trust.p12`):

```bash
javac -encoding UTF-8 DtlsAlpnDemo.java
java DtlsAlpnDemo
```

Output on a JDK whose SunJSSE provider supports the configured mechanisms (verified running on JDK 24):

```text
negotiated: DTLSv1.2
ALPN: telemetry/1
server read: Xin chao DTLS
```

**What happened:**

1. `serverContext` loads the private key and certificate from `server.p12`; `clientContext` loads the trusted identity from `trust.p12`. No certificate verification step is bypassed.
2. `configure` creates both engines, assigns opposite modes, restricts to `DTLSv1.2`, sets a 1200-byte packet size, and advertises ALPN `telemetry/1` on both.
3. Two `DatagramSocket`s bind ephemeral ports on loopback. Each engine gets its peer address hint; there is no TCP connection.
4. Server and client run `handshake` concurrently. On `NEED_WRAP`, `wrap(EMPTY, ...)` emits records sent via socket. On `NEED_UNWRAP`, they await UDP and feed datagrams into `unwrap`. `NEED_TASK`/`NEED_UNWRAP_AGAIN` are handled separately.
5. Client finishes the handshake, `sendMessage` encrypts the application message, and server `receiveMessage` receives UDP, calls `unwrap`, and only then decodes `Xin chao DTLS`.
6. After the handshake, `getSession().getProtocol()` reflects `DTLSv1.2` and `getApplicationProtocol()` returns the selected ALPN. **ALPN is the application protocol atop the DTLS session**, not a DTLS version and not a substitute for encryption.

**Intentional lab limitations:** one peer on localhost, one short message, one application record decryption, fixed timeouts, and no `close_notify` sent at teardown. Real services need multi-connection socket/event loops, tuned buffers and timers, protocol-compliant session closure, address-change handling, and network error handling. Do not deploy this demo as an Internet-facing UDP server without adding those mechanisms.

## 5. Integrating SSLEngine into a real-world UDP loop

### 5.1. Each session is bound to an identified peer

DTLS has no TCP connection to distinguish clients. The server receives a `DatagramPacket` with source `SocketAddress`; it must identify the corresponding session and allocate a dedicated `SSLEngine` per accepted session. Never share a single engine to decrypt datagrams from arbitrary clients.

Many applications map sessions by peer address or authenticated session ID, yet must account for NAT rebinding, UDP source spoofing, handshake cookies/challenges, resource limits, session timeouts, and session eviction. **Checking only `packet.getSocketAddress()` as in the lab is minimal for loopback and not a full DoS defense.** Never let datagrams from an unknown address mutate an already trusted peer.

### 5.2. Datagram boundaries, buffers, and MTU

- For incoming datagrams, use the **exact offset and length** received when calling `ByteBuffer.wrap(packet.getData(), packet.getOffset(), packet.getLength())`. Never feed unused trailing bytes of the buffer into `unwrap`.
- DTLS records have framing; preserve record boundaries when sending. SunJSSE may fragment handshake messages into multiple DTLS records to respect packet size. Never split a ciphertext record across two packets arbitrarily or merge multiple datagrams into a "stream."
- Call `wrap` repeatedly while the engine remains in `NEED_WRAP`, sending **each produced record** before switching to receive. Watch for `bytesProduced() == 0` to avoid sending empty packets.
- Handle `BUFFER_OVERFLOW` with a larger buffer; on `BUFFER_UNDERFLOW`, verify datagram size, valid framing/record, and sender source instead of assuming two UDP packets can be concatenated. If the provider buffered an early handshake message, the resulting status is `NEED_UNWRAP_AGAIN`.
- Effective datagram size is bounded by path MTU plus IP/UDP and DTLS overhead; 1200 bytes is a **lab choice**, not a constant valid for every network.

### 5.3. Timers and packet loss

While in `NEED_UNWRAP` and the socket times out, call `wrap` so the provider can emit any needed handshake retransmissions. The application must send all generated retransmission records, enforce appropriate deadlines and backoff, and stop after a reasonable retry limit. If one side already received the full handshake while the other missed the final flight, the application must handle that state/timer properly as well.

Common mistake examples:

- **No timeout:** both ends wait in `NEED_UNWRAP` forever when a packet drops.
- **Always calling `unwrap` on an empty buffer:** unlike the special `NEED_UNWRAP_AGAIN` state, normal `NEED_UNWRAP` requires a new datagram.
- **Calling `wrap` only once for an entire handshake flight:** may fail to emit all required records.
- **Assuming handshake completion means data is ACKed:** DTLS authenticates/protects payloads, not whether the application processed a record.
- **Using a single unbounded deadline:** bound total time, loop iterations, packet sizes, and per-peer resources to protect the server.

### 5.4. Closing a session

When shutting down a DTLS session, call `engine.closeOutbound()`, keep calling `wrap` to produce the close alert (`close_notify`) and send it over UDP; meanwhile receive/process the peer's close alert via `unwrap`, then close inbound at the right time. Calling `closeInbound()` before receiving a valid close alert can raise an error for abnormal termination. Because UDP does not guarantee delivery of close packets, production requires timeout/cleanup rules and never reusing a closed engine.

### 5.5. What role does ALPN play?

`SSLParameters.setApplicationProtocols(String[])` can declare a priority-ordered list of application protocols, such as `telemetry/1` in the demo. After the handshake, `engine.getApplicationProtocol()` reports the selected result if negotiated by provider and peer; the application must verify the result is a protocol it supports **before** dispatching payloads to the corresponding decoder.

ALPN avoids guessing which protocol a payload belongs to, though it **does not handle retransmission or define serialization itself**. A system with a single message format may not need ALPN. In the demo, both client and server configure one label so the result is easy to verify.

## 6. Testing and troubleshooting

| Symptom | Likely cause | Check / remediation |
| --- | --- | --- |
| `NoSuchAlgorithmException: DTLS` | Provider/JDK does not support `DTLS` | Check JDK and JSSE provider; do not assume DTLS 1.3 is built in |
| `SSLHandshakeException` / certificate path validation | Client does not trust server cert, or missing private key/chain | Verify PKCS#12, trust anchors, cert validity, and KeyManager/TrustManager config |
| `No subject alternative DNS name matching localhost` | Certificate SAN does not match configured host | Issue a certificate with matching SAN and verify the right name; do not disable hostname checks |
| Handshake hangs in `NEED_UNWRAP` | Dropped datagrams, wrong peer/port, missing timer | Verify addresses, status, UDP receive timeout, and retransmission path |
| Repeatedly gets `NEED_UNWRAP_AGAIN` without progress | Not calling `unwrap` to drain buffered data | Call `unwrap` for this special state instead of waiting on the socket prematurely |
| `BUFFER_OVERFLOW` / `BUFFER_UNDERFLOW` | Buffer too small, incomplete datagram, or wrong `ByteBuffer` positions | Use session buffer sizes, `flip/clear` properly, check `offset/length` |
| Handshake succeeds, cannot read app data | UDP packet loss, wrong engine/session, decode loop bug | Bind datagrams to the right peer, inspect `getStatus()`, check app delivery design |
| ALPN empty or unexpected | Disjoint lists, provider didn't negotiate, handshake incomplete | Verify `setApplicationProtocols` on both sides and read result after handshake |
| Using `DTLSv1.3` throws `IllegalArgumentException` | Provider does not advertise the requested version | Use actual supported protocols; current SunJSSE docs confirm DTLS 1.2 |

To inspect handshakes in a lab environment, run:

```bash
java -Djavax.net.debug=ssl,handshake DtlsAlpnDemo
```

JSSE debug output is verbose and may expose sensitive session/certificate metadata. Enable only in appropriate test environments and never treat debug text as an application protocol.

## 7. What production applications remain responsible for

1. **Identity control:** PKI-aligned truststore, verifying peer hostname or designed identity; consider mTLS if mutual authentication is needed. Never use a trust-all `TrustManager`.
2. **Datagram control:** routing records to the right engine/session; separating unauthenticated records from decrypted payloads and bounding resources spent on unauthenticated peers.
3. **Packet loss and ordering:** adding ACKs/sequences/idempotency or choosing another transport when business logic demands delivery guarantees; DTLS will not do this for you.
4. **Sizing and pacing:** sizing for MTU, handling `BUFFER_OVERFLOW`, bounding memory/socket buffers, timeouts, and retry counts. Avoid oversized datagrams causing uncontrolled IP fragmentation.
5. **Lifecycle management:** initiating handshakes, checking outcomes, transitioning to application data, closing with `close_notify` when possible, and reaping timed-out sessions.
6. **Compatibility:** testing against the real target JDK, provider, cipher suites, and network gear; SunJSSE advertises DTLS 1.2, whereas the DTLS 1.3 spec exists internationally without automatically appearing in every JDK.
7. **ALPN (if used):** dispatching by the actually negotiated protocol, never trusting a protocol string self-reported in payload before the handshake.

## 8. Self-check questions

1. Why is `SSLEngine` insufficient to build a DTLS application without `DatagramSocket` or `DatagramChannel`?
2. When `engine.getHandshakeStatus() == NEED_WRAP`, what messages can an input of `ByteBuffer.allocate(0)` generate?
3. When encountering `NEED_UNWRAP_AGAIN`, why can waiting for another UDP packet stall the handshake?
4. Who provides timers and decides handshake retransmissions? Does DTLS automatically resend lost application payloads?
5. What does `SSLParameters.setMaximumPacketSize` relate to? Why must you care about UDP path MTU?
6. Why must you map peer/session state and verify server certificates even when the UDP traffic is "encrypted"?
7. In the example, how do `getSession().getProtocol()` and `getApplicationProtocol()` return two distinct kinds of information?
8. How would replacing `trust.p12` with an empty file affect the handshake? Why should you not fix that by skipping trust validation?

**Remember:** `SSLEngine` brings DTLS security to records; the **application** must send/receive UDP datagrams, drive handshake states, timeouts, retransmissions, and peer lifecycles. Use SunJSSE-supported `DTLSv1.2`, real certificate/trust validation, ALPN when needed, and application-layer packet-loss handling.

## Official documentation

- [Oracle Java 25 — JSSE Reference Guide, SSLEngine for DTLS Protocols](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): creating engines, handshake states, retransmissions, `NEED_UNWRAP_AGAIN`, and one record per DTLS `wrap`.
- [Oracle Java 25 — SSLEngine API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html): `wrap`, `unwrap`, statuses, buffer sizes, and session closure.
- [Oracle Java 25 — SSLParameters API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setMaximumPacketSize`, `setEnableRetransmissions`, ALPN, endpoint identification.
- [Oracle Java 25 — SunJSSE protocol support](https://docs.oracle.com/en/java/javase/25/security/oracle-providers.html): DTLS protocols advertised by the provider.
- [IETF RFC 9147 — DTLS 1.3](https://www.rfc-editor.org/rfc/rfc9147.html): newer specification to distinguish DTLS standard status from specific provider support.