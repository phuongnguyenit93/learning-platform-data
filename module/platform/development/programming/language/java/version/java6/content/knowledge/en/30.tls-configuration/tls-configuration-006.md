# SSLSocket Read Timeout and Connection Management in Java TLS

`SSLSocket` belongs to `javax.net.ssl`, extends `java.net.Socket`, and adds TLS for encryption, data integrity, and peer authentication. When writing network applications in Java, you must **distinguish TCP connect timeout, TLS handshake time, application data read time, write time, connection accept time, and total request deadline**. Merely calling `setSoTimeout(3000)` does not guarantee every operation of a TLS request finishes within three seconds.

This is a Knowledge lesson under the **TLS Configuration** group, focusing on **`SSLSocket` read timeout and connection management**. Content is based on Java 17+ and Java SE 26 APIs, and does not recommend weak or legacy TLS patterns. A complete Java example uses **TLS 1.3**, test certificate/truststore created with `keytool`, **HTTPS endpoint identification**, loopback sockets, **read timeout**, **handshake timeout**, closing, and reconnecting; the example was compiled with `javac --release 17` and run on OpenJDK 21 with **12/12 checks PASS**.

**Key takeaways to remember immediately:**

- `Socket.connect(endpoint, timeoutMs)` bounds **TCP connect**.
- `SSLSocket.setSoTimeout(ms)` bounds the wait time of **a single blocking read**; with JSSE it can also bound blocking reads during the TLS handshake when set **before** `startHandshake()`.
- `SSLServerSocket.setSoTimeout(ms)` bounds waiting on **`accept()`**, and does not apply to reads on accepted sockets.
- `SO_TIMEOUT` is **not a write timeout**, is **not a total deadline**, and does not automatically close the socket after an application read timeout.
- When the TLS handshake fails, **do not reuse the connection**. If an application read timeout leaves protocol state ambiguous, the conservative choice is to close the socket and create a new connection under a retry policy.
- A raw `SSLSocket` client must trust the right certificate **and verify the hostname/IP in the certificate**; use `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` before the handshake, and never write a trust-all `TrustManager`.

## 1. Learning Objectives

After this lesson, you can:

1. Understand which layers `SSLContext`, `SSLSocketFactory`, `SSLSocket`, and `SSLServerSocket` operate at.
2. Distinguish TCP connect timeout, server accept timeout, handshake read timeout, application read timeout, idle timeout, writes, and total deadlines.
3. Use `setSoTimeout`, `getSoTimeout`, and `SocketTimeoutException` per contract, understanding `0`, positive, and negative values.
4. Create a TLS socket from `Socket.connect(endpoint, timeout)` and wrap it via `SSLSocketFactory.createSocket(Socket, String, int, boolean)`.
5. Enable `HTTPS` endpoint identification before `startHandshake()`; avoid confusing truststore setup with hostname verification.
6. Handle read timeouts separately from EOF, `SSLHandshakeException`, `SSLException`, and `SocketException`.
7. Recognize that a per-read limit does not prevent a peer from trickling small bytes continuously to stretch total duration.
8. Design application framing, max response size, total request deadlines, cancellation, and retries.
9. Manage resources with try-with-resources, socket ownership, executors, connection pools, and `close()`.
10. Know the differences between TCP `SO_KEEPALIVE` and application heartbeats, and between TLS sessions and user sessions.
11. Understand TLS 1.3 half-close, `close_notify`, and how to detect truncated responses.
12. Run the offline/localhost example and explain the 12 verified Java checks.

## 2. A TLS Connection Has Multiple Independent Phases

```text
Client                         Server
  |                              |
  |-- DNS (if hostname)          |
  |-- TCP connect -------------->|  Socket.connect(..., timeout)
  |<- TCP established -----------|
  |                              |
  |-- TLS ClientHello ---------->|
  |<- TLS handshake records -----|
  |-- TLS Finished ------------->|  startHandshake()
  |<- TLS Finished --------------|  setSoTimeout before handshake
  |                              |
  |-- application request ------>|
  |<- application response ------|  InputStream.read()
  |      read timeout           |
  |                              |
  |-- close / TLS shutdown ----->|  try-with-resources
```

This is a conceptual diagram, not a complete depiction of the TLS record flow for every protocol/version. When a request involves DNS lookup, proxies, TLS handshake, application framing, and multiple reads, a single `SO_TIMEOUT` cannot replace all those deadlines.

| Phase | Primary API | Bounded Scope | What It Does Not Solve |
| --- | --- | --- | --- |
| DNS lookup | Resolver/runtime/network policy | Address resolution time per resolver mechanism. | `Socket.connect` is not an independent DNS deadline. |
| TCP connect | `Socket.connect(address, timeout)` | TCP connect duration. | TLS handshake and reads. |
| TLS handshake | `SSLSocket.startHandshake()`, `setSoTimeout` before handshake | Blocking read waits during the handshake. | Total deadline across multiple handshake steps/writes. |
| Application read | `SSLSocket.setSoTimeout` | A single blocking `InputStream.read`. | Total time to receive the entire response. |
| TCP server accept | `SSLServerSocket.setSoTimeout` | `accept()` waiting for a new client. | Reads on the accepted socket. |
| Application write | `getOutputStream().write/flush` | No `SSLSocket.setSoWriteTimeout` in standard API. | `SO_TIMEOUT` does not constrain writes. |
| TCP liveness | `setKeepAlive(true)` | OS-configured TCP probes. | Request deadline, TLS application idle. |
| Total request | Application-built deadline/cancellation | From start until response completion. | Not produced automatically by `SO_TIMEOUT`. |

**Important point:** two 2,000 ms values — one for TCP connect and one for TLS read — **do not add up to** a 2,000 ms total deadline.

## 3. Roles of the APIs

`SSLContext` holds TLS provider configuration along with `KeyManager[]`, `TrustManager[]`, and a random source. It creates `SSLSocketFactory`/`SSLServerSocketFactory`, and is not itself a connection.

`SSLSocketFactory` creates client sockets or wraps an already-connected `Socket` with TLS. When wrapping:

```java
SSLSocket ssl = (SSLSocket) context.getSocketFactory()
        .createSocket(tcp, "127.0.0.1", port, true);
```

`true` means closing the layered TLS socket will also close the wrapped underlying TCP socket. `SSLSocket` is the connection used to handshake, read/write data, and close.

`SSLServerSocket` listens for and accepts TLS-capable connections. After `accept()`, each accepted connection is its own `SSLSocket`, and must have its own timeouts and resource owner.

`SSLParameters` holds the TLS protocol list, ciphers, SNI, and **endpoint identification algorithm**. For a raw client `SSLSocket`, configure hostname/IP verification:

```java
SSLParameters params = ssl.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.setSSLParameters(params);
ssl.setSoTimeout(2000);
ssl.startHandshake();
```

This is a **code snippet** requiring `ssl` created with valid trust material; full code is in Section 9. Do not call `getSession()` or read/write before configuring, as those operations can **implicitly trigger the handshake**. Configuring TLS after the handshake can be too late.

### 3.1. `getSession` Is Not a User Session

`SSLSession.getProtocol()`/`getCipherSuite()` provide TLS negotiation details. TLS session resumption can allow multiple TLS connections to reuse prior handshake state, **not** an application login session. Never use `SSLSession.getId()` as a session token or tenant identity.

### 3.2. Current TLS Versions

Java SE 26 standardizes `SSLContext` for TLS 1.2 and TLS 1.3. For new systems, prefer **TLS 1.3**, and allow TLS 1.2 if interoperability requires it and security policy permits. Do not enable SSLv3, TLS 1.0/1.1, NULL ciphers, or bypass certificate validation just to make tests pass.

## 4. `setSoTimeout(int)`: Meaning per Socket Javadoc

`SSLSocket` inherits `Socket.setSoTimeout(int)`. In Java SE 26:

| Value | Behavior |
| --- | --- |
| `timeout > 0` | Enables per-read timeout in milliseconds; expiration throws `SocketTimeoutException`. |
| `timeout == 0` | **Disables** read timeout; reads may block indefinitely if no bytes, EOF, or I/O error occurs. |
| `timeout < 0` | Throws `IllegalArgumentException`. |

The timeout must be set **before the blocking operation** to take effect per contract. `getSoTimeout()` reads the current setting.

```java
ssl.setSoTimeout(1500);
try {
    int first = ssl.getInputStream().read();
    if (first == -1) {
        // EOF: peer closed stream. Not a timeout.
    } else {
        // Received one byte of application data.
    }
} catch (SocketTimeoutException ex) {
    // No data arrived within the per-read deadline.
}
```

This snippet omits setup/cleanup and is not runnable standalone. `SocketTimeoutException` is an `IOException`, but **is not equivalent** to every `IOException`. Do not blindly retry the whole request whenever you see this exception.

### 4.1. The Socket May Still Be Open After an Application Read Timeout

Per the `Socket` Javadoc, after a `SocketTimeoutException` from a read, the socket **is still valid**. The demo in Section 9 verifies `timeoutDoesNotAutoClose=PASS` on OpenJDK 21. However, that is **no guarantee** that every TLS implementation and application protocol can safely reuse the connection:

- TLS internal state may vary by provider.
- A response may have been partially received.
- The server may currently be executing a command with side effects.
- A byte stream does not indicate which slice is a complete message without framing.

If protocol state is unclear, **close the socket and reconnect**, checking idempotency before retrying. On handshake failure, the `SSLSocket` Javadoc states the connection is no longer usable.

### 4.2. `SO_TIMEOUT` Is Not a Total Request Deadline

A peer might send one byte every 900 ms while the client sets `SO_TIMEOUT = 1000 ms`. **Each `read`** succeeds in receiving a byte, yet a 1,000-byte message can take a very long time.

`BufferedReader.readLine()` can also perform multiple reads waiting for a newline character; do not treat `SO_TIMEOUT = 1000` as a guarantee that a full line finishes reading within 1 second.

Also design:

- Total deadline measured using monotonic clock `System.nanoTime()`.
- Max bytes and max number of records.
- Framing (newline or length prefix + completeness check).
- Per-read cap smaller than the remaining budget.
- Cancellation/socket close when the total deadline expires.
- Retry budget/idempotency policy.

### 4.3. A Pattern for Checking Remaining Budget

```java
long totalNanos = java.time.Duration.ofSeconds(5).toNanos();
long start = System.nanoTime();
// ... perform preceding steps ...
long remainingNanos = totalNanos - (System.nanoTime() - start);
if (remainingNanos <= 0) {
    // Deadline exceeded: cancel and close connection.
}
long millis = Math.max(1L,
        java.util.concurrent.TimeUnit.NANOSECONDS.toMillis(remainingNanos));
int waitMs = (int) Math.min(millis, 1200L);
ssl.setSoTimeout(waitMs);
```

This is an **illustrative** snippet, not a complete deadline manager. Update remaining time before each new read; never pass `0` to `setSoTimeout` to represent "out of time", because **0 disables the timeout**. If a hard total deadline including blocked writes is needed, the orchestration layer must close the socket/cancel the task per policy.

## 5. TCP Connect Timeout: Must Happen Before TLS

Common mistake:

```java
SSLSocket ssl = (SSLSocket) factory.createSocket(host, port);
ssl.setSoTimeout(3000);
```

Calling `createSocket(host, port)` can **already perform the TCP connect** before your code ever reaches `setSoTimeout`. To control connect properly:

```java
Socket tcp = new Socket();
tcp.connect(new InetSocketAddress("127.0.0.1", port), 2000);
SSLSocket ssl = (SSLSocket) sslContext.getSocketFactory()
        .createSocket(tcp, "127.0.0.1", port, true);
ssl.setSoTimeout(2000);
ssl.startHandshake();
```

This is just a snippet, **lacking cleanup if an exception occurs mid-way**. The complete program in Section 9 demonstrates wrapping the TCP socket and cleaning up. In production, close **the layered socket as well if any configuration step after `createSocket` fails**.

When using a hostname instead of an IP, DNS lookup can take its own time; connect timeout is not a global DNS timeout. Do not assume a successful TCP connect means the TLS handshake passed certificate verification.

### 5.1. Why Are There Two 2,000 ms Numbers?

`tcp.connect(..., 2000)` applies to **TCP**. `ssl.setSoTimeout(2000)` applies to **blocking reads** (including handshake reads in JSSE). They start in different phases, not from a single combined budget.

### 5.2. Set the Timeout on the Right Socket

Once you have the layered `SSLSocket`, configure `ssl.setSoTimeout`. Do not set the timeout on the raw TCP socket and expect every TLS provider to inherit and enforce it identically. Ensure the actual object performing blocking reads has the required policy.

## 6. TLS Handshake and Hostname Verification

`SSLSocket.startHandshake()` is synchronous for the initial handshake. A TLS peer may:

- Fail to respond on the accepted TCP connection.
- Send handshake records slowly.
- Return an untrusted certificate.
- Return a valid-CA certificate that **does not match the hostname**.
- Share no common TLS protocol/cipher suite.
- Send a TLS alert or close abnormally.

### 6.1. Apply Configuration Before the Handshake

```java
ssl.setEnabledProtocols(new String[]{"TLSv1.3"});
SSLParameters params = ssl.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
ssl.setSSLParameters(params);
ssl.setSoTimeout(1500);
ssl.startHandshake();
```

This is a code snippet. `setSoTimeout(1500)` helps bound **blocking reads during the handshake** on the tested provider, yet does not establish an independent total deadline for all handshake I/O. For a hard handshake deadline, an outer timeout/cancellation layer with resource cleanup is required.

### 6.2. Trust Chain Differs from Endpoint Identity

`TrustManagerFactory` validates certificates against trust material. On a raw `SSLSocket`, **do not assume** hostname verification is enabled automatically as in high-level HTTPS clients. `setEndpointIdentificationAlgorithm("HTTPS")` makes the provider match the host/IP against the certificate per HTTPS endpoint identification rules during the TLS handshake.

For an IP literal, the test certificate has **SAN=IP:127.0.0.1**; for DNS name `localhost`, it has the matching DNS SAN. Do not disable identity checks or use a trust-all `X509TrustManager` to work around certificate mismatch errors.

### 6.3. Discard the Connection When the Handshake Fails

The `SSLSocket` Javadoc states that an initial handshake failure closes the connection, making further communication impossible. Upon `SSLHandshakeException`, `SSLException`, or a handshake timeout:

1. Stop exchanging application data.
2. Close the socket/underlying transport.
3. Classify the error across trust, protocol, network, and timeout.
4. Retry only when the cause may be transient and retry policy allows.
5. Never downgrade TLS, disable hostname verification, or trust all certificates.

## 7. Server Accept Timeout and Connection Lifetime

`SSLServerSocket` inherits `setSoTimeout` from `ServerSocket`. It bounds `accept()`, **not reads on accepted sockets**.

```java
try (SSLServerSocket listener = createListener()) {
    listener.setSoTimeout(3000); // Bounds accept() only.
    try (SSLSocket peer = (SSLSocket) listener.accept()) {
        peer.setSoTimeout(2000); // Bounds peer handshake/reads.
        peer.startHandshake();
        // Read application request with framing, quotas, and deadline.
    }
}
```

This snippet requires helper `createListener` and exception handling. If `accept()` times out, the listener normally **remains valid** and can keep accepting requests. If a peer is accepted but sends no TLS handshake, the accepted socket/worker itself needs a timeout.

### 7.1. Do Not Set Timeouts Only on the Listener

A listener can accept many connections. Accepted sockets have their own lifecycles, and each connection needs:

- Handshake timeout and total handshake budget.
- Application read timeout, max size, and idle timeout.
- Concurrent connection quota and bounded executor.
- Failure cleanup.
- TLS client authentication/authorization when required by protocol.
- Max lifetime and drain/shutdown policy.

`backlog` is neither a thread pool size nor a max active TLS connections limit. A peer deliberately connecting without handshaking can cause resource exhaustion if the server does not bound workers/connection lifetimes.

## 8. Certificates and Truststore Dedicated to the Example

The program in Section 9 uses neither the Internet nor any real website's certificate. Create test key/trust material in a **temporary directory, not production/repo**:

- `server.p12`: PKCS12 keystore holding the test private key and certificate.
- `server.crt`: exported public certificate.
- `trust.p12`: PKCS12 truststore containing that exact test server certificate.
- `SAN=DNS:localhost,IP:127.0.0.1`: hostname/IP matching client endpoint verification.
- Password `changeit` **for disposable lab use only**. Never hardcode secrets or pass passwords on production command lines.

### 8.1. Bash / Linux / macOS

```bash
keytool -genkeypair \
  -alias localtls -keyalg RSA -keysize 3072 \
  -sigalg SHA256withRSA -validity 2 \
  -storetype PKCS12 -keystore server.p12 \
  -storepass changeit -keypass changeit \
  -dname "CN=localhost,OU=Local Test,O=Example,C=VN" \
  -ext "SAN=DNS:localhost,IP:127.0.0.1" -noprompt

keytool -exportcert -rfc -alias localtls \
  -keystore server.p12 -storetype PKCS12 \
  -storepass changeit -file server.crt

keytool -importcert -noprompt -alias localtls \
  -file server.crt -keystore trust.p12 \
  -storetype PKCS12 -storepass changeit
```

These `keytool` commands and the Java program ran successfully on JDK 21. The certificate is valid for 2 days from creation, so **regenerate** it before running the demo and delete the files afterward.

### 8.2. Windows PowerShell

PowerShell can run the same `keytool` commands **each on a single line**, without Bash `\` line continuation. Example for the first command:

```powershell
keytool -genkeypair -alias localtls -keyalg RSA -keysize 3072 -sigalg SHA256withRSA -validity 2 -storetype PKCS12 -keystore server.p12 -storepass changeit -keypass changeit -dname "CN=localhost,OU=Local Test,O=Example,C=VN" -ext "SAN=DNS:localhost,IP:127.0.0.1" -noprompt
```

Then run `-exportcert` and `-importcert` as above, each on one line. Never commit `server.p12` since it contains a private key. In production, use managed certificates/CAs/truststores and key management policies rather than test passwords/certificates.

## 9. Complete Java 17+ Program

**File:** `SSLSocketTimeoutDemo.java`

Three internal TLS connections:

1. First connection completes handshake, server stays silent for 650 ms; client reads with `SO_TIMEOUT` 150 ms, catches `SocketTimeoutException`, and closes.
2. Second connection completes handshake and reads a line `"chao TLS"`, checks `SO_TIMEOUT=0`, negative value rejection, and independent `SO_KEEPALIVE`.
3. Third connection has the server accept TCP and wait 700 ms without sending a TLS handshake; client calls `startHandshake()` with `SO_TIMEOUT` 150 ms and receives a timeout.

Source uses separate server/client `SSLContext`s, a test truststore **without bypassing trust**, `HTTPS` endpoint verification, and loopback `127.0.0.1`.

```java
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.TrustManagerFactory;

import java.io.BufferedReader;
import java.io.InputStreamReader;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

public final class SSLSocketTimeoutDemo {
    private static final char[] PASS = "changeit".toCharArray();

    static SSLContext serverContext(Path file) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (var in = Files.newInputStream(file)) {
            store.load(in, PASS);
        }
        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(store, PASS);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(), null, new SecureRandom());
        return context;
    }

    static SSLContext clientContext(Path file) throws Exception {
        KeyStore trust = KeyStore.getInstance("PKCS12");
        try (var in = Files.newInputStream(file)) {
            trust.load(in, PASS);
        }
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(trust);
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(), new SecureRandom());
        return context;
    }

    static SSLSocket connect(SSLContext context, int port)
            throws Exception {
        Socket tcp = new Socket();
        boolean handedOff = false;
        try {
            tcp.connect(new InetSocketAddress("127.0.0.1", port), 2000);
            SSLSocket ssl = (SSLSocket) context.getSocketFactory()
                    .createSocket(tcp, "127.0.0.1", port, true);
            handedOff = true;
            ssl.setEnabledProtocols(new String[]{"TLSv1.3"});
            SSLParameters params = ssl.getSSLParameters();
            params.setEndpointIdentificationAlgorithm("HTTPS");
            ssl.setSSLParameters(params);
            ssl.setSoTimeout(2000);
            return ssl;
        } finally {
            if (!handedOff) tcp.close();
        }
    }

    static void check(String label, boolean condition) {
        if (!condition) throw new AssertionError(label);
        System.out.println(label + "=PASS");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                    "server.p12 and trust.p12 required");
        }
        SSLContext serverCtx = serverContext(Path.of(args[0]));
        SSLContext clientCtx = clientContext(Path.of(args[1]));
        ExecutorService workers = Executors.newSingleThreadExecutor();

        try (SSLServerSocket listener =
                     (SSLServerSocket) serverCtx.getServerSocketFactory()
                             .createServerSocket(0, 8,
                                     InetAddress.getByName("127.0.0.1"))) {
            listener.setEnabledProtocols(new String[]{"TLSv1.3"});
            listener.setSoTimeout(5000);
            Future<?> server = workers.submit(() -> {
                try {
                    try (SSLSocket first =
                                 (SSLSocket) listener.accept()) {
                        first.setSoTimeout(3000);
                        first.startHandshake();
                        Thread.sleep(650);
                    }
                    try (SSLSocket second =
                                 (SSLSocket) listener.accept()) {
                        second.setSoTimeout(3000);
                        second.startHandshake();
                        second.getOutputStream().write(
                                "chao TLS\n".getBytes(StandardCharsets.UTF_8));
                        second.getOutputStream().flush();
                    }
                    try (SSLSocket silent =
                                 (SSLSocket) listener.accept()) {
                        Thread.sleep(700);
                    }
                } catch (Exception e) {
                    throw new RuntimeException(e);
                }
            });

            int port = listener.getLocalPort();

            try (SSLSocket first = connect(clientCtx, port)) {
                check("endpointIdEnabled", "HTTPS".equals(
                        first.getSSLParameters()
                                .getEndpointIdentificationAlgorithm()));
                first.startHandshake();
                check("handshakeProtocolTLS13",
                        "TLSv1.3".equals(first.getSession().getProtocol()));
                first.setSoTimeout(150);
                check("readTimeoutConfigured",
                        first.getSoTimeout() == 150);
                boolean timedOut = false;
                try {
                    first.getInputStream().read();
                } catch (SocketTimeoutException expected) {
                    timedOut = true;
                }
                check("readTimeoutObserved", timedOut);
                check("timeoutDoesNotAutoClose", !first.isClosed());
            }

            try (SSLSocket second = connect(clientCtx, port)) {
                second.startHandshake();
                check("reconnectedAfterTimeout", "TLSv1.3".equals(
                        second.getSession().getProtocol()));
                String result = new BufferedReader(
                        new InputStreamReader(
                                second.getInputStream(),
                                StandardCharsets.UTF_8)).readLine();
                check("utf8Message", "chao TLS".equals(result));

                second.setSoTimeout(0);
                check("zeroMeansInfinite", second.getSoTimeout() == 0);
                boolean negativeRejected = false;
                try {
                    second.setSoTimeout(-1);
                } catch (IllegalArgumentException expected) {
                    negativeRejected = true;
                }
                check("negativeTimeoutRejected", negativeRejected);
                second.setKeepAlive(true);
                check("keepAliveIsNotReadTimeout",
                        second.getKeepAlive()
                                && second.getSoTimeout() == 0);
            }

            boolean handshakeTimedOut = false;
            try (SSLSocket third = connect(clientCtx, port)) {
                third.setSoTimeout(150);
                try {
                    third.startHandshake();
                } catch (SocketTimeoutException expected) {
                    handshakeTimedOut = true;
                }
            }
            check("handshakeReadTimeoutObserved", handshakeTimedOut);

            server.get(10, TimeUnit.SECONDS);
            check("serverFinished", true);
            System.out.println("checks=12/12");
        } finally {
            workers.shutdownNow();
            workers.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
```

### 9.1. Run Commands

```bash
javac --release 17 -encoding UTF-8 SSLSocketTimeoutDemo.java
java SSLSocketTimeoutDemo server.p12 trust.p12
```

`java.base` already contains `javax.net.ssl`; no external TLS library or `--add-exports` is needed. Save the UTF-8 encoded Java file in the same directory as `server.p12` and `trust.p12` (or pass their real paths).

### 9.2. Stdout Verified on OpenJDK 21

```text
endpointIdEnabled=PASS
handshakeProtocolTLS13=PASS
readTimeoutConfigured=PASS
readTimeoutObserved=PASS
timeoutDoesNotAutoClose=PASS
reconnectedAfterTimeout=PASS
utf8Message=PASS
zeroMeansInfinite=PASS
negativeTimeoutRejected=PASS
keepAliveIsNotReadTimeout=PASS
handshakeReadTimeoutObserved=PASS
serverFinished=PASS
checks=12/12
```

There are **12 PASS assertions** and a summary line. `keytool` may print its own logs beforehand; this is **only the Java demo stdout**, containing no private keys, random key bytes, or local ports. Test certificates are freshly generated, so key/certificate values should not be treated as fixed output.

### 9.3. Meaning of Each Check

**`endpointIdEnabled`:** the client configured `SSLParameters` for HTTPS endpoint checking before the handshake. The certificate has a SAN for the IP literal; the truststore contains the test cert.

**`handshakeProtocolTLS13`:** after the handshake, `SSLSession.getProtocol()` shows `TLSv1.3`.

**`readTimeoutConfigured`:** the `Socket` getter confirms 150 ms was set before reading.

**`readTimeoutObserved`:** the server completed the handshake but sent no application bytes for 650 ms. The client threw `SocketTimeoutException` per its 150 ms per-read wait.

**`timeoutDoesNotAutoClose`:** after the application read timeout, `SSLSocket.isClosed()` remained `false` in the tested runtime. Do not use this result to assume you can continue parsing messages on the old socket.

**`reconnectedAfterTimeout`:** the client **closed the old connection** and created a new TLS connection. This is a simple recovery when message state is uncertain.

**`utf8Message`:** the new server sent a UTF-8 line and the client received `chao TLS` accurately.

**`zeroMeansInfinite`:** `setSoTimeout(0)` reset the option to zero; the program does not attempt an infinite read to demonstrate it.

**`negativeTimeoutRejected`:** `setSoTimeout(-1)` threw `IllegalArgumentException` per contract.

**`keepAliveIsNotReadTimeout`:** enabling TCP keepalive does not change the current read timeout from zero to another number. This is not a broken-network detection test.

**`handshakeReadTimeoutObserved`:** the server accepted TCP but returned no handshake records; client `startHandshake()` timed out on blocking read.

**`serverFinished`:** the server handled all three connections and the `Future` finished within 10 seconds.

### 9.4. Limitations and Stability

The test uses `Thread.sleep` to simulate a silent peer, so heavily loaded CI environments may experience timing jitter; these results were **verified on OpenJDK 21** and do not guarantee every provider/OS exhibits identical timing. Never treat the demo's millisecond numbers as production SLAs.

The `connect` helper closes the raw TCP socket if the layered SSL socket has not been created yet; **in production**, also add cleanup if setup fails after creating the layered socket. The program is a **timeout verification exercise**, not a network client framework handling all failure paths.

## 10. Connection and Resource Management

### 10.1. Try-with-Resources

`SSLSocket` is `AutoCloseable`. Maintain clear ownership:

```java
try (SSLSocket socket = obtainConfiguredTlsSocket()) {
    socket.startHandshake();
    // Write request and read response with framing/deadline.
}
```

This snippet requires an application-provided `obtainConfiguredTlsSocket()` helper. With a layered socket created via `createSocket(raw, host, port, true)`, closing the SSL socket also closes the underlying raw TCP socket.

When a thread is interrupted, a `Future` is cancelled, or a timeout occurs, the caller/owner must ensure `close()` is invoked. Never cancel a `Future` while leaving a blocking socket open with no resource manager able to close it.

### 10.2. `SO_KEEPALIVE` Is Not a Read Timeout

`socket.setKeepAlive(true)` enables OS-policy TCP probes. It:

- Does not ensure the TLS application peer is still processing requests.
- Does not set a maximum read wait for `InputStream.read`.
- Does not give `OutputStream.write` a deadline.
- Does not replace application timeouts/heartbeats.

`getSoTimeout()` is independent of `getKeepAlive()`. If a response is needed within three seconds, separate per-read/total deadlines are required.

### 10.3. `SO_TIMEOUT` Does Not Bound Writes

There is no `SSLSocket.setSoWriteTimeout` in the public Java 17+ API. `OutputStream.write` can block due to TCP buffers or an unread peer. For a hard deadline covering writes:

- Enforce outbound byte limits and backpressure.
- Pair worker cancellation with socket closing from the management layer.
- Track an overall deadline using `System.nanoTime()`.
- Evaluate `SSLEngine`/nonblocking transport or an HTTP client/server with explicit timeout APIs for complex requirements.
- Do not treat `setSoLinger` as a write deadline; close behavior can be complex and block.

### 10.4. TLS `close_notify` and TLS 1.3 Half-Close

The JSSE Reference Guide notes that TLS 1.2 and earlier generally used duplex-close, whereas TLS 1.3 has **half-close semantics**: inbound and outbound `close_notify` are independent. When designing streaming/protocol parsing, account for full completion and close messages, and do not assume one side closing outbound means it has finished reading all data from the other side.

`SSLSocket.close()` is the normal resource cleanup mechanism in blocking code. `SSLEngine.closeOutbound()/closeInbound()` is a different API for nonblocking TLS engines; do not mix the two lifecycles.

### 10.5. EOF Does Not Mean the Full Message Arrived

If the application protocol expects 1,000 bytes and the client receives only 600 bytes before hitting EOF, **do not accept those 600 bytes as a complete response**. TLS record integrity does not replace application message framing. Always verify length prefixes, terminators, checksums/serialization, and resource limits; distinguish EOF from timeout.

## 11. Connection Reuse, Pooling, and TLS Session Resumption

`SSLSocket` itself does not provide a full HTTP connection pool. If you build a pool:

- Place a socket into the pool **only after handshake, trust, and endpoint identification succeed**.
- A request must finish complete framing before returning the socket to the pool.
- After a TLS handshake failure, serious `SSLException`, truncated response, or timeout leaving state unclear: **discard** the socket rather than handing it to the next borrower.
- Track idle lifetime, max age, max concurrent connections, acquire deadline, and shutdown.
- Isolate credentials/client certificates and authorization contexts if multiple principals share a service.
- Define retry idempotency, backoff, and total time budgets.
- Do not confuse a TLS `SSLSession`/session ticket with a user application session.

**Technology choice:** if the goal is simply calling standard HTTPS APIs, use `java.net.http.HttpClient` with its request timeouts and `SSLContext`/trust options rather than hand-rolling HTTP over `SSLSocket`. Do not try to set `SSLSocket.setSoTimeout` on internal connections inside `HttpClient`, as those are implementation details and the HTTP client provides its own timeout APIs.

## 12. Exception Classification for Proper Handling

| Signal | Typical Phase | Analysis Direction |
| --- | --- | --- |
| `ConnectException` / connection refused | TCP connect. | Address/port not listening, firewall, or service down. |
| `SocketTimeoutException` at `tcp.connect` | TCP connect. | Network/route failed to connect in time. |
| `SocketTimeoutException` at `startHandshake` | TLS handshake read. | Peer failed to return TLS records in time. |
| `SSLHandshakeException` | TLS negotiation/trust. | Certificate chain, SAN, algorithms, versions, peer alert. |
| `SSLException` | TLS protocol processing. | Record/certificate/protocol errors; discard uncertain socket. |
| `SocketTimeoutException` at `read` | Application data read. | Peer sending slowly/silent or response too long. |
| `read() == -1` | Stream EOF. | Check message completeness; may be truncated. |
| `SocketException` connection reset | Transport. | Peer/network closed abnormally. |
| `IOException` during close | Resource cleanup. | Preserve original exception; log metadata without secrets. |

**Log the phase**, not just the exception class name. The same `SocketTimeoutException` means different things during connect vs. read. Never retry indefinitely when certificate/hostname validation fails.

### 12.1. Retrying Requests That Already Have Side Effects

Suppose a payment command succeeded on the server, but the response reached the client slowly. The client experiences a **read timeout**, and retrying the POST without an idempotency key can execute it twice.

Therefore:

- Evaluate idempotent/at-most-once/at-least-once semantics of the protocol.
- Use an idempotency key if the server supports it.
- Retry on a new connection if the old state is uncertain.
- Limit attempts and total deadline, with backoff/jitter.
- Do not retry certificate errors as if they were transient timeouts.
- Prevent pools from reusing broken sockets.

## 13. Logging and Observability

Log safe metadata, without logging private keys, passwords, plaintext secrets, or TLS session tokens:

| Field | Purpose |
| --- | --- |
| `connectionId` | Secret-free correlation. |
| `destinationHost/port` | Target server; never log URLs containing credentials. |
| `tcpConnectMs` | TCP connect duration. |
| `tlsHandshakeMs` | Separate TLS handshake duration. |
| `soTimeoutMs` | Per-read wait value at time of error. |
| `overallBudgetMs` | Total deadline and elapsed time. |
| `negotiatedProtocol` | `TLSv1.3`/`TLSv1.2` after successful handshake. |
| `phase` | `CONNECT`, `HANDSHAKE`, `WRITE`, `READ`, `CLOSE`. |
| `outcome` | `SUCCESS`, `CONNECT_TIMEOUT`, `READ_TIMEOUT`, `TLS_FAIL`, `TRUNCATED`, `EOF`. |
| `retryAttempt` | Track retry storms and idempotency. |

When debugging JSSE locally, you can use:

```bash
java -Djavax.net.debug=ssl,handshake SSLSocketTimeoutDemo server.p12 trust.p12
```

This mode writes very verbose TLS logs to stderr; never use it as permanent stdout or enable it broadly in production without data protection. On Java 17+, always track security updates and cipher defaults for your deployed provider/JDK.

## 14. Common Mistakes

| Mistake | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| Treating `setSoTimeout` as TCP connect timeout. | Connect may already occur before setting it. | `Socket.connect(endpoint, timeout)`. |
| Using `SO_TIMEOUT=0` to "avoid timeout errors". | Reads can hang forever. | Positive limit + total deadline. |
| Thinking `SO_TIMEOUT=-1` means infinite. | Throws `IllegalArgumentException`. | `0` means disabled. |
| Thinking every read timeout auto-closes the socket. | Socket Javadoc says it may stay valid. | Decide close/reuse by protocol state. |
| Reusing after handshake failure. | TLS connection is unusable. | Close and open a new connection. |
| Calling `getSession()` before `SSLParameters`. | Can trigger implicit handshake. | Set trust/hostname/protocol/timeout first. |
| Using a trust-all `TrustManager`. | Loses TLS authentication, invites MITM. | Proper truststore/CA. |
| Trusting certificate without verifying hostname. | May connect to wrong peer identity. | `HTTPS` endpoint identification/SAN. |
| Setting timeout only on `SSLServerSocket`. | Accepted sockets can still hang on reads. | Set timeout on each accepted `SSLSocket`. |
| Thinking `SO_KEEPALIVE` is a 1s app deadline. | TCP probes depend on OS. | Dedicated application timeout. |
| Thinking one `read()` receives the whole message. | TLS is a byte stream. | Framing and length/max bytes. |
| Not bounding total response time. | Peer can trickle bytes to stall indefinitely. | Monotonic deadline/cancellation. |
| Thinking `SO_TIMEOUT` bounds writes. | No public write-timeout counterpart exists. | Bounded work, cancellation/close. |
| Accepting EOF as a complete response. | Data may be truncated. | Check framing/content completeness. |
| Retrying POST immediately after read timeout. | Server may already have completed the operation. | Idempotency key/policy. |
| Not closing sockets on exception paths. | Leaks resources/connections/threads. | Try-with-resources, cleanup. |
| Confusing TLS session with user session. | Wrong authentication/authorization. | Separate domain session. |
| Logging full `javax.net.debug` in production. | Data exposure and high log volume. | Scoped debugging, redaction. |

## 15. Production Checklist

- [ ] Distinguished TCP connect, TLS handshake, read, write, accept, and total request deadline?
- [ ] Used `Socket.connect(..., positiveTimeoutMs)` instead of only `setSoTimeout` after connecting?
- [ ] Set `setSoTimeout(positive)` **before handshake/read**?
- [ ] Configured `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`?
- [ ] Using trusted CA/certificates, no trust-all?
- [ ] Certificate SAN matches real hostname/IP?
- [ ] Policies in place for TLS 1.3/1.2 and current cipher suites?
- [ ] Total deadline, framing, max body size, and max lifetime enforced?
- [ ] Timeouts handled separately from EOF and TLS handshake failures?
- [ ] Connections closed after uncertain protocol errors?
- [ ] Ownership/cleanup established for raw sockets and layered `SSLSocket`s?
- [ ] Server accepted sockets have separate timeouts and connection limits?
- [ ] Executor/queue/connection pool have bounded capacities?
- [ ] `SO_KEEPALIVE` distinguished from application heartbeats?
- [ ] Message completeness and `close_notify`/truncation checked?
- [ ] Retry/idempotency policy applied to side-effecting operations?
- [ ] Exception-phase logging, metrics, backoff, and alerts configured?
- [ ] Not using SSLv3/TLS 1.0/1.1 or disabling certificate validation to fix errors?
- [ ] Test keystores or production private keys never committed to repo?
- [ ] Tests exist for silent handshake, slow data, wrong certificate, wrong hostname, and reconnect?
- [ ] Integration tests run on the exact JDK/provider/OS of the production environment?

## 16. Practice Exercises

**A.** Change `setSoTimeout(150)` to 350 ms on the first connection; explain why it can still time out when the server waits 650 ms.

**B.** Prove `Socket.connect(endpoint, 2000)` is not a total TLS request deadline by having the server complete TCP but delay the handshake.

**C.** Change `SO_TIMEOUT=0` in a sandbox and design cancellation so the test does not hang forever.

**D.** Have the server send one byte every 500 ms for 20 seconds while the client sets `SO_TIMEOUT` 600 ms. Explain why a total deadline is needed even though each read succeeds.

**E.** Create a test truststore without the server certificate. Predict `SSLHandshakeException`, and do not fix it with trust-all.

**F.** Use a SAN that does not match the client's IP/hostname. Observe endpoint identification failing, and explain how it differs from trust chain verification.

**G.** Set `setSoTimeout(300)` on the listener while leaving accepted sockets without a timeout. Analyze where the server hangs.

**H.** Have the server send 4/10 bytes and close; the client must reject the truncated response via length-prefix validation.

**I.** Enable `setKeepAlive(true)`; verify `getSoTimeout()` stays unchanged and explain how it differs from application liveness.

**J.** Simulate a slow writer: server stops reading the request body; propose total deadline, cancellation, and socket closing.

**K.** Design a reusable TLS connection pool with states `NEW`, `HANDSHAKING`, `READY`, `IN_USE`, `BROKEN`, `CLOSED`. On a read timeout, which state should it transition to?

**L.** Read the JSSE `close_notify` guidance for TLS 1.3 half-close; write tests for normal peer close and abrupt close.

**M.** Build a retry policy for idempotent GET and non-idempotent POST with max attempts/backoff/total time budget.

**N.** Use monotonic `System.nanoTime()` to compute `remainingMillis` before each read, never passing 0 to `setSoTimeout` when the deadline expires.

**O.** Write a monitoring table covering handshake duration, connect failures, read timeout rate, truncated data, and active connections.

## 17. Self-Check Questions

**1. Which class does `SSLSocket` inherit its timeout from?** — `java.net.Socket`.

**2. What does `setSoTimeout(1500)` control?** — Blocking `InputStream` read wait, not the total request.

**3. What does value `0` mean?** — Disables the read timeout.

**4. Are negative values accepted?** — No; `IllegalArgumentException`.

**5. Which API bounds TCP connect?** — `Socket.connect(SocketAddress, int)`.

**6. What does server listener `setSoTimeout` control?** — `accept()`, not automatically reads on accepted sockets.

**7. Why set `SO_TIMEOUT` before `startHandshake()`?** — The handshake performs blocking reads.

**8. Does `setSoTimeout` guarantee a total handshake deadline?** — No, it only bounds individual blocking reads.

**9. Is a truststore sufficient to verify the right hostname?** — Do not assume so; enable HTTPS endpoint identification.

**10. Is `SSLSession` a user login session?** — No; it is TLS negotiation/resumption state.

**11. On an application read timeout, is the socket auto-closed?** — Per `Socket` contract it can remain valid; the JDK 21 demo observed it not closed, though closing is recommended if protocol state is uncertain.

**12. On an initial TLS handshake failure, can the `SSLSocket` be reused?** — No.

**13. Does `SO_KEEPALIVE` replace read timeout?** — No.

**14. Does `SO_TIMEOUT` bound writes?** — No.

**15. Does EOF guarantee a full response?** — No; framing is required.

**16. Is retrying a POST upon read timeout always safe?** — No, the server may have executed it; idempotency is required.

**17. Does the example use the Internet, trust-all, or external libraries?** — No. It uses TLS testing over loopback with dedicated cert/truststore.

**18. How many tests did the example verify?** — 12/12, compiled for Java 17 and run on OpenJDK 21.

## 18. Official Still-Valid References

- [Oracle Java SE 26 — SSLSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): TLS handshake, socket lifecycle, `SSLSession`, protocol settings.
- [Oracle Java SE 26 — Socket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/Socket.html): `connect(endpoint, timeout)`, `setSoTimeout`, `getSoTimeout`, `SO_KEEPALIVE`.
- [Oracle Java SE 26 — ServerSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/net/ServerSocket.html): `accept` timeout and socket listener semantics.
- [Oracle Java SE 26 — SSLServerSocket](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLServerSocket.html): server TLS socket.
- [Oracle Java SE 26 — SSLParameters](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): endpoint identification, SNI, protocols, and cipher suites.
- [Oracle Java SE 26 — SSLContext](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLContext.html): key/trust managers, TLS 1.2/1.3, socket factories.
- [Oracle Java SE 26 — SSLSocketFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocketFactory.html): layered TLS socket.
- [Oracle Java SE 26 — KeyManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/KeyManagerFactory.html): server key material.
- [Oracle Java SE 26 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): trusted certificates.
- [Oracle Java SE 17 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/17/security/java-secure-socket-extension-jsse-reference-guide.html): `close_notify`, TLS 1.3, JSSE security.
- [Oracle Java SE 17 — SSLSocket](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/net/ssl/SSLSocket.html): API compatible with `--release 17`.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS protocol, handshake, and closure.

**Key takeaway:** `SSLSocket.setSoTimeout(ms)` is a **read wait timeout**, not a TCP connect timeout, write timeout, or total deadline. Separate each phase, enable trust and hostname verification before the handshake, enforce framing and a total budget, close failed/uncertain connections, and retry only under an idempotency policy. This is the foundation of proper TLS connection management in modern Java applications.
