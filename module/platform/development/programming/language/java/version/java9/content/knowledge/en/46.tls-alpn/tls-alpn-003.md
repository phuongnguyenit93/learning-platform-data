# Reading the Selected ALPN Protocol on SSLSocket or SSLEngine (Java 9+)

## 1. Goal and context

When a client and server establish a TLS connection, they can use **ALPN (Application-Layer Protocol Negotiation)** to agree on the application protocol that will run **inside the TLS connection**, such as `h2` (HTTP/2) or `http/1.1` (HTTP/1.1). ALPN is negotiated during the **TLS handshake**, before the application exchanges data for the chosen protocol.

Since **Java 9**, both standard APIs `javax.net.ssl.SSLSocket` and `javax.net.ssl.SSLEngine` provide:

- `getApplicationProtocol()`: reads the most recently negotiated application protocol for the connection.
- `getHandshakeApplicationProtocol()`: reads the application protocol state **while a handshake is in progress**.

Both methods remain supported in current Java SE (including Java 17, 21, 25, and the Java SE 26 API) and are not legacy APIs. This lesson focuses on **reading and handling the ALPN result**; configuring the protocol list is covered only to set up a handshake that produces a readable outcome.

**Important distinction:** `getApplicationProtocol()` returns `"h2"`/`"http/1.1"` (the application protocol), whereas `getSession().getProtocol()` on `SSLSocket` or `getSession().getProtocol()` on `SSLEngine` returns the **TLS security protocol version**, such as `"TLSv1.3"`. The two results answer two different questions.

## 2. Understanding the return value accurately

Per the Java API contract, `getApplicationProtocol()` and `getHandshakeApplicationProtocol()` have **three states** and must not all be treated as ordinary strings:

| Value | Meaning | Recommended response |
| --- | --- | --- |
| `null` | Not yet determined whether ALPN will be used for the connection/handshake in question. Common when called too early. | Wait for the handshake to progress or finish. Do not infer `"http/1.1"`. |
| `""` (empty string) | Determined **not to use an application protocol via ALPN**. | Fall back to a default protocol only if the application **explicitly permits it** and both sides share a compatible contract; reject if ALPN is mandatory. |
| Non-empty string, e.g. `"h2"` | ALPN agreed on an application protocol. | Dispatch only to a handler supporting that exact protocol; do not assume every string is HTTP. |

Example handling the final result after a successful handshake:

```java
static String requireHttpAlpn(String protocol) {
    if (protocol == null) {
        throw new IllegalStateException("ALPN has not been determined");
    }
    return switch (protocol) {
        case "h2", "http/1.1" -> protocol;
        case "" -> throw new IllegalStateException("ALPN was not negotiated");
        default -> throw new IllegalStateException(
                "Unsupported application protocol: " + protocol);
    };
}
```

This is an **illustrative method**, called with the string returned by `getApplicationProtocol()`; it does not perform a handshake itself. If an application has its own fallback rule, the `""` branch can behave differently, but that decision must be explicit.

**Another exception to know:** default implementations in the abstract `SSLSocket`/`SSLEngine` classes may throw `UnsupportedOperationException` if an SSL provider does not implement the feature. Default TLS providers in modern JDKs support ALPN, though custom providers should be tested. Do not equate an unsupported-operation exception with returning `""`.

## 3. Configuring ALPN before the handshake so a result can be read

At both ends of a connection, standard Java uses `SSLParameters.setApplicationProtocols(String[])`, then applies the configuration via `setSSLParameters(...)`.

**Client using SSLSocket:**

```java
SSLParameters parameters = socket.getSSLParameters();
parameters.setApplicationProtocols(new String[] {"h2", "http/1.1"});
parameters.setEndpointIdentificationAlgorithm("HTTPS");
socket.setSSLParameters(parameters);

// Call before handshake:
socket.startHandshake();

String selected = socket.getApplicationProtocol();
System.out.println("ALPN: " + selected);
```

This is an **integration snippet**, assuming `socket` is an `SSLSocket` connected to the desired server. `setEndpointIdentificationAlgorithm("HTTPS")` enables TLS certificate hostname checking under HTTPS rules. Always configure proper trust/certificates; ALPN **does not replace server authentication**.

**Server using SSLSocket:**

```java
SSLParameters parameters = serverSideSocket.getSSLParameters();
parameters.setApplicationProtocols(new String[] {"h2", "http/1.1"});
serverSideSocket.setSSLParameters(parameters);

serverSideSocket.startHandshake();
String selected = serverSideSocket.getApplicationProtocol();
```

This snippet assumes `serverSideSocket` is a server-side `SSLSocket`. You can also configure `SSLServerSocket` so sockets returned by `accept()` inherit the settings; the complete runnable example below uses that approach.

**Equivalent syntax with SSLEngine:**

```java
SSLEngine engine = sslContext.createSSLEngine(host, port);
engine.setUseClientMode(true);
SSLParameters parameters = engine.getSSLParameters();
parameters.setApplicationProtocols(new String[] {"h2", "http/1.1"});
parameters.setEndpointIdentificationAlgorithm("HTTPS");
engine.setSSLParameters(parameters);

// Next, the application must drive the handshake via wrap/unwrap.
engine.beginHandshake();
```

This is a **configuration snippet**, not a complete program. `sslContext` must be initialized with suitable trust managers/certificates; `host` and `port` identify the target; `SSLEngine` itself neither opens sockets nor transmits data.

**Notes on the protocol list:**

- `SSLParameters.getApplicationProtocols()` reports only the **configured/proposed list**, not the selected protocol.
- `"h2"` and `"http/1.1"` are standard ALPN codes; names must match exactly and are case-sensitive.
- The list in `setApplicationProtocols` is priority-ordered. When the server uses JSSE's default selection mechanism, the first matching candidate in the server's priority list may be selected.
- When **there is no common protocol**, the TLS handshake may fail due to `no_application_protocol`. Do not assume the result will always be an empty string.
- If the server uses `setHandshakeApplicationProtocolSelector(...)`, the selection callback can override the default list-matching mechanism; inspect the server policy.

## 4. With SSLSocket: reading the result after startHandshake()

`SSLSocket.startHandshake()` triggers a handshake explicitly. For the **initial handshake**, the method is synchronous and returns once negotiation finishes, or throws `IOException`/`SSLException` on error.

Standard pattern:

```java
try (SSLSocket socket = /* create socket via SSLSocketFactory */) {
    SSLParameters p = socket.getSSLParameters();
    p.setApplicationProtocols(new String[] {"h2", "http/1.1"});
    p.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(p);

    socket.startHandshake();  // Initial handshake completes or throws.
    String protocol = socket.getApplicationProtocol();

    if ("h2".equals(protocol)) {
        // Only now dispatch data to the HTTP/2 handler.
    } else if ("http/1.1".equals(protocol)) {
        // Use the HTTP/1.1 handler.
    } else {
        // null, "", or another value: apply an explicit policy.
    }
}
```

This is **integration illustration code**: the comment placeholder for socket creation must be replaced with a real `SSLSocket`. Do not write HTTP/2 data onto the wire before verifying the peer agreed on `h2` and the application actually has an HTTP/2 handler.

You can call `getApplicationProtocol()` **before** `startHandshake()` to observe state, though it will typically be `null`. Do not use it to decide the protocol before a result exists. If you need information **while the handshake is running** (for instance inside a callback or handshake checkpoint), call `getHandshakeApplicationProtocol()`; that value can still be `null` while undetermined and is **not a signal that the handshake succeeded**.

## 5. Complete example: two SSLSockets negotiating ALPN locally

The example creates a **TLS server and client on 127.0.0.1** in the same process. Both sides support `h2` and `http/1.1`; once the handshake completes, both call `getApplicationProtocol()` to read the result. No Internet or database is needed.

To avoid disabling security checks, the example uses a self-signed certificate **for localhost only** and loads it into the client's truststore. The certificate includes SAN `127.0.0.1`; the client still enables hostname verification via `HTTPS`.

### 5.1. Creating a test certificate (JDK keytool)

Run in an empty directory using **JDK 17+**:

```bash
keytool -genkeypair -alias localhost -keyalg RSA -keysize 2048 -validity 7 -storetype PKCS12 -keystore demo.p12 -storepass changeit -keypass changeit -dname "CN=localhost" -ext "SAN=DNS:localhost,IP:127.0.0.1" -noprompt
```

The password `changeit` is only for local demonstration, and `demo.p12` should be protected/deleted after practice. Do **not** use self-signed certificates and demo passwords as production configuration. In real systems, use properly managed TLS credentials and trust chains.

### 5.2. Complete Java program

Save file **`AlpnSocketDemo.java`** in the same directory as `demo.p12`:

```java
import java.net.InetAddress;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import javax.net.ssl.*;

public class AlpnSocketDemo {
    public static void main(String[] args) throws Exception {
        char[] password = args[1].toCharArray();
        KeyStore keys = KeyStore.getInstance("PKCS12");
        try (var in = java.nio.file.Files.newInputStream(Path.of(args[0]))) {
            keys.load(in, password);
        }

        KeyManagerFactory kmf = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(keys, password);
        TrustManagerFactory tmf = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        tmf.init(keys);

        SSLContext serverContext = SSLContext.getInstance("TLS");
        serverContext.init(kmf.getKeyManagers(), null, null);
        SSLContext clientContext = SSLContext.getInstance("TLS");
        clientContext.init(null, tmf.getTrustManagers(), null);

        ExecutorService threads = Executors.newSingleThreadExecutor();
        try (SSLServerSocket listener = (SSLServerSocket)
                serverContext.getServerSocketFactory().createServerSocket(
                        0, 1, InetAddress.getByName("127.0.0.1"))) {
            SSLParameters serverOptions = listener.getSSLParameters();
            serverOptions.setApplicationProtocols(new String[] {"h2", "http/1.1"});
            listener.setSSLParameters(serverOptions);

            Future<String> serverResult = threads.submit(() -> {
                try (SSLSocket server = (SSLSocket) listener.accept()) {
                    server.startHandshake();
                    return server.getApplicationProtocol();
                }
            });

            try (SSLSocket client = (SSLSocket)
                    clientContext.getSocketFactory().createSocket(
                            "127.0.0.1", listener.getLocalPort())) {
                SSLParameters options = client.getSSLParameters();
                options.setApplicationProtocols(new String[] {"h2", "http/1.1"});
                options.setEndpointIdentificationAlgorithm("HTTPS");
                client.setSSLParameters(options);

                String before = client.getApplicationProtocol();
                client.startHandshake();

                System.out.println("Truoc handshake: "
                        + (before == null ? "chua xac dinh" : before));
                System.out.println("Client ALPN: " + client.getApplicationProtocol());
                System.out.println("Server ALPN: " + serverResult.get());
            }
        } finally {
            threads.shutdownNow();
        }
    }
}
```

The program creates two separate `SSLContext` instances: the server uses the private key in the keystore; the client uses a trust manager holding the trusted certificate for the **local demo**. `listener` binds to loopback on an ephemeral port. The server runs its handshake on a worker thread; the client runs its handshake on the main thread. `Future` lets `main` retrieve the server's result once the server finishes the handshake.

**Compile and run:**

```bash
javac -encoding UTF-8 --release 17 AlpnSocketDemo.java
java AlpnSocketDemo demo.p12 changeit
```

**Stdout verified on OpenJDK 24.0.2, compiled with `--release 17`:**

```text
Truoc handshake: chua xac dinh
Client ALPN: h2
Server ALPN: h2
```

This output comes from a demo environment where both ends are controlled by the same JDK. On real connections, **a different server might choose `http/1.1`, omit ALPN, or reject the handshake**. In this example only the name `h2` is negotiated; **no HTTP/2 frames are transmitted**. Real HTTP/2 communication requires an HTTP/2 library/implementation, not merely calling the ALPN APIs.

## 6. With SSLEngine: reading the result after the handshake loop completes

`SSLEngine` is a TLS engine that **does not read/write network sockets itself**. The application or framework must pass TLS data through `wrap()` (encrypt/package) and `unwrap()` (decrypt/unpackage), inspect `SSLEngineResult`, run delegated tasks from `getDelegatedTask()`, and manage `ByteBuffer`s. This is a common choice in NIO/reactive networking.

A simplified flow:

```text
createSSLEngine() + setUseClientMode(...) + setSSLParameters(...)
                            |
                     beginHandshake()
                            |
                    +-------+--------+
                    |                |
                NEED_WRAP        NEED_UNWRAP
                    |                |
                  wrap()           unwrap()
                    |                |
                 send bytes      receive bytes
                    +-------+--------+
                            |
                   NEED_TASK if present
                            |
                 run getDelegatedTask()
                            |
                  loop per handshake status
                            |
                  FINISHED / NOT_HANDSHAKING
                            |
                 getApplicationProtocol()
                            |
              handle "h2", "http/1.1", "", null
```

**Common pitfall:** `SSLEngineResult.HandshakeStatus.FINISHED` is returned in the result of the **`wrap/unwrap` call that finishes the handshake**; calling `engine.getHandshakeStatus()` afterwards usually returns `NOT_HANDSHAKING`. Do not simply wait for `getHandshakeStatus() == FINISHED` — that is not a state the engine typically remains in. When your loop driver confirms the handshake has succeeded, read:

```java
String selected = engine.getApplicationProtocol();
if ("h2".equals(selected)) {
    // Route plaintext to HTTP/2 parser/encoder.
} else if ("http/1.1".equals(selected)) {
    // Route plaintext to HTTP/1.1 parser/encoder.
} else if (selected == null) {
    throw new IllegalStateException("TLS/ALPN undetermined");
} else if (selected.isEmpty()) {
    throw new IllegalStateException("Connection does not use ALPN");
} else {
    throw new IllegalStateException("Unsupported ALPN: " + selected);
}
```

This is a **snippet for integrating into an existing SSLEngine handshake loop**, not a program with `main`, and it does not create a TLS endpoint pair itself. It must be called **after** `wrap/unwrap` reports handshake completion; if the loop is still in `NEED_UNWRAP`, `NEED_WRAP`, or `NEED_TASK`, it is too early.

In callbacks that observe progress, you can read:

```java
String handshakeProtocol = engine.getHandshakeApplicationProtocol();
// null: undetermined; "": ALPN not used; non-empty: value available.
```

Do not use `handshakeProtocol` as proof of connection authentication. The ALPN value may appear before all TLS checks finish; you must continue driving the handshake, certificate trust evaluation, and `SSLException` handling. Only send application data once TLS policy and the handshake have completed.

### Server-side SSLEngine configuration

If the server uses `SSLEngine`, it must call `setUseClientMode(false)` **before** the handshake, configure `SSLParameters.setApplicationProtocols(...)` or a custom selector, and provide a key manager/certificate in `SSLContext`. After the handshake, the server also calls `engine.getApplicationProtocol()` just like the client. Both sides must agree on ALPN; the client putting `h2` in its list alone does not guarantee the server will pick it.

## 7. Choosing the right API by stage

| API | When to call | Meaning |
| --- | --- | --- |
| `SSLParameters.setApplicationProtocols(...)` | **Before** handshake | Declares candidate ALPN protocols that may be negotiated. |
| `SSLParameters.getApplicationProtocols()` | When inspecting configuration | Proposed list, **not** the selected value. |
| `SSLSocket.getHandshakeApplicationProtocol()` | During an active handshake | ALPN value at the moment of inspection; may still be undetermined. |
| `SSLEngine.getHandshakeApplicationProtocol()` | Inside the `wrap/unwrap` loop | ALPN value in the active engine handshake. |
| `SSLSocket.getApplicationProtocol()` | After `startHandshake()` succeeds | Final ALPN value for the socket connection, or `""` if unused. |
| `SSLEngine.getApplicationProtocol()` | After the engine handshake loop succeeds | Final ALPN value for the engine connection, or `""` if unused. |
| `SSLSession.getProtocol()` | After the TLS handshake | **TLS version**, not the ALPN identifier. |

For both `SSLSocket` and `SSLEngine`, ALPN methods may throw `UnsupportedOperationException` when an implementation/provider lacks support. For direct endpoints supporting JSSE ALPN, rely on the returned string, but **never** assume it is always non-null or non-empty.

## 8. Rules for protocol handling after selection

1. **Branch strictly by value:** `"h2"` uses the HTTP/2 implementation, `"http/1.1"` uses the HTTP/1.1 implementation. Do not call `getSession().getProtocol()` to branch HTTP handling.
2. **Do not downgrade silently when disallowed:** `""` may fall back only if connection requirements and the service accept a default protocol; for mandatory protocols (such as an RPC requiring a specific ALPN), reject.
3. **Do not pass plaintext before TLS authentication succeeds:** ALPN may be negotiated early in the handshake, yet the application must still enforce certificate validation, hostname verification, and TLS errors.
4. **Do not treat ALPN as a complete HTTP router:** it only negotiates an identifier. Managing parsers, framing, multiplexing, flow control, and content negotiation belongs to the application layer.
5. **Do not automatically equate `"h2"` with TLSv1.3:** HTTP/2 can run over suitable TLS without implying a fixed TLS version; TLS protocol and ALPN are two separate pieces of information.
6. **Keep testing modern:** use TLSv1.2/1.3 per JDK and system policy. Do not re-enable SSLv3/TLSv1.0/TLSv1.1 to "fix" an ALPN issue.

## 9. Common errors

| Symptom | Cause / remediation |
| --- | --- |
| `getApplicationProtocol() == null` | Called before handshake or ALPN not yet determined. For `SSLEngine`, check `wrap/unwrap`/delegated task progress. |
| `getApplicationProtocol().isEmpty()` | Handshake determined ALPN is not used; check list configuration on **both client and server** and fallback policy. |
| Handshake reports `no_application_protocol` | Both ends lack a common ALPN choice or server selector rejected. Align protocol lists; do not silently ignore the error. |
| `UnsupportedOperationException` | SSL provider does not implement ALPN methods. Verify the actual configured provider/JDK; do not treat as empty string. |
| `SSLHandshakeException` | May be caused by certificate/trust/hostname/TLS protocol/cipher suite **or** ALPN; inspect cause, stack trace, and safe JSSE logs. |
| Reads `TLSv1.3` when expecting `h2` | Called `SSLSession.getProtocol()`; use `getApplicationProtocol()`. |
| `SSLParameters.getApplicationProtocols()` returns `h2` but result differs | That is only the configured list; the peer may legitimately select another value, select none, or fail the handshake. |
| `SSLEngine` stuck in `NEED_WRAP`/`NEED_UNWRAP` | Handshake driver lacks byte-transfer loop, `BUFFER_UNDERFLOW`/`BUFFER_OVERFLOW` handling, or delegated tasks. This is a TLS orchestration bug, not solved by ALPN getters alone. |
| Server and client read different values | Verify both are reading the same connection/handshake, configuring ALPN on the accepted `SSLSocket` or right engine instance; correlate against the same session. |

When debugging JDK SunJSSE in a test environment, you can launch with `-Djavax.net.debug=ssl:handshake` to observe the TLS process. Handshake logs can contain sensitive metadata; restrict access and do not leave verbose logging enabled indiscriminately in production.

## 10. Self-check questions

1. After `socket.startHandshake()` succeeds, which method do you call to know whether the application is using HTTP/2 or HTTP/1.1?  
   **Answer:** `socket.getApplicationProtocol()`, then check `"h2"` or `"http/1.1"`.

2. How do `getApplicationProtocol()` returning `null` and returning `""` differ?  
   **Answer:** `null` means **whether ALPN will be used is not yet determined**; `""` means **it has been determined that ALPN is not used**.

3. Once `engine.beginHandshake()` returns, can you read the final ALPN result immediately?  
   **Answer:** No. With `SSLEngine`, `beginHandshake()` only initiates the handshake; you must drive `wrap/unwrap` and tasks until the handshake finishes.

4. Does `SSLParameters.getApplicationProtocols()` returning `["h2", "http/1.1"]` prove the server selected `h2`?  
   **Answer:** No. That is only the configured list. Read `getApplicationProtocol()` after the handshake to know the outcome.

5. Can the ALPN result be used instead of hostname/certificate verification?  
   **Answer:** No. ALPN and TLS authentication are two steps with distinct functions.

## 11. Maintained official documentation

- [`SSLSocket` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): `getApplicationProtocol()`, `getHandshakeApplicationProtocol()`, and `startHandshake()`.
- [`SSLEngine` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): ALPN getters and `wrap/unwrap` handshake mechanism.
- [`SSLParameters` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setApplicationProtocols` and `getApplicationProtocols`.
- [`SSLEngineResult.HandshakeStatus` — Java SE 26](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngineResult.HandshakeStatus.html): `NEED_WRAP`, `NEED_UNWRAP`, `NEED_TASK`, `FINISHED`, `NOT_HANDSHAKING`.
- [RFC 7301 — TLS Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301): standard for exchanging application protocol names in TLS.