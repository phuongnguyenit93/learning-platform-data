# Application Protocol Negotiation in TLS with ALPN (Java 9+)

## 1. What problem does ALPN solve?

**ALPN (Application-Layer Protocol Negotiation)** is a TLS extension standardized in **RFC 7301**. It allows both ends of a connection to agree on an **application-layer protocol** during the TLS handshake itself, before any application data is sent. Typically, an HTTPS server serves both HTTP/2 and HTTP/1.1 on the same address/port 443: the client proposes the protocols it understands, and the server selects one protocol that both can use.

For example:

```text
Client (ClientHello)       Server
  ALPN: ["h2", "http/1.1"] ────────►
                          Selects "h2" because both support it
                    ◄──────────────  ALPN: "h2"
TLS handshake completes
  → Both sides know the same application protocol: "h2"
  → The HTTP/2 layer starts exchanging frames per the HTTP/2 specification
```

Points to keep distinct:

- **TLS** authenticates the peer (as configured), establishes a protected channel, and negotiates the TLS version/cipher suite.
- **ALPN** identifies the name of the protocol running **on top of** that TLS channel; for example `h2` or `http/1.1`. ALPN does **not** perform additional encryption itself, implement HTTP/2 automatically, or replace certificate verification.
- **SNI** (Server Name Indication) indicates the target server name so the appropriate configuration/certificate can be selected; **ALPN** indicates the application protocol. Both appear in the TLS handshake but serve different purposes.
- ALPN negotiation does not require a separate application round trip. The application reads the selected value after the handshake to route data to the **corresponding protocol handler**.

**Relationship to Java 9:** JDK 9 added standard ALPN APIs on `SSLParameters`, `SSLSocket`, and `SSLEngine`. The APIs remain present in current JDKs. The hands-on examples below use Java 17+ to take advantage of TLS 1.3; **TLS 1.3 does not mean it came bundled with Java 9**.

## 2. At which step of the handshake does ALPN operate?

Design-level flow:

1. **Client** builds a list of protocol names that the application layer actually supports, such as `["h2", "http/1.1"]`; JSSE places that list in the `application_layer_protocol_negotiation` extension of `ClientHello`.
2. **Server** compares the received list against the protocols it can serve. With JSSE's default selection mechanism, the server evaluates the **server's list in priority order**, picking the first entry present in the client's list.
3. **Server** returns exactly **one** protocol name that was offered by the client and accepted by the server. With TLS 1.2, the result is placed in `ServerHello` per RFC 7301; with TLS 1.3, the ALPN response appears in `EncryptedExtensions` per RFC 8446.
4. After the handshake succeeds, each side retrieves the result via `getApplicationProtocol()`, deciding whether to use HTTP/2, HTTP/1.1, or another application protocol **that the application code actually implements**.
5. If there is no common protocol on a connection **requiring ALPN**, the server rejects negotiation (typically emitting the TLS alert `no_application_protocol`). Do not silently choose a name different from the negotiated one.

**Absence of ALPN** differs from **ALPN failure**. When an application or peer does not use the extension, some connection types may still complete the TLS handshake and use a protocol predetermined through out-of-band configuration. Conversely, if a service requires `h2` via ALPN, an empty or mismatched result must be treated as a failure for that requirement.

### Common identifier names

| ALPN value | Meaning | Proper use |
| --- | --- | --- |
| `h2` | HTTP/2 over TLS (TCP) | May be advertised when the application **actually implements** HTTP/2 |
| `http/1.1` | HTTP/1.1 | May be advertised when an HTTP/1.1 handler is available |
| `h3` | HTTP/3 over QUIC with TLS 1.3 | Used in the QUIC/HTTP/3 protocol; does **not** turn a TCP `SSLSocket` into HTTP/3 |
| Registered/defined custom value | Other application protocol | Both ends must agree on the identifier bytes and handling semantics |

Per **RFC 9113**, `h2c` must not be sent/selected as ALPN for HTTP/2 over TLS; the legacy HTTP/2 cleartext upgrade mechanism is not suitable for new deployments. For modern HTTPS, choosing `h2` and `http/1.1` is the canonical example.

Protocol names are **byte** identifiers under ALPN; ASCII tokens such as `h2` and `http/1.1` are standardized to avoid encoding mismatches. For custom values, follow JSSE's encoding rules and the relevant registry; do not arbitrarily use arbitrary Unicode strings as wire identifiers.

## 3. Core ALPN APIs in Java

All of the following APIs belong to **`javax.net.ssl`** and work with JSSE providers that support ALPN. The existence of these methods since Java 9 does not mean every third-party TLS provider implements them fully.

| API | When to use | Behavior |
| --- | --- | --- |
| `SSLParameters.setApplicationProtocols(String[])` | Before handshake, on client and server | Configures the priority-ordered list of ALPN names |
| `SSLParameters.getApplicationProtocols()` | Inspecting configuration before handshake | Returns the configured list; **not** the negotiated result |
| `SSLSocket.setSSLParameters(params)` | With TLS sockets | Applies configured parameters to the socket; must be called before `startHandshake()` |
| `SSLEngine.setSSLParameters(params)` | With nonblocking TLS engines | Applies the ALPN list on the engine before running the handshake loop |
| `SSLSocket.getApplicationProtocol()` | After handshake succeeds | ALPN result for the socket connection |
| `SSLEngine.getApplicationProtocol()` | After the engine finishes the handshake | ALPN result for the engine connection |
| `getHandshakeApplicationProtocol()` | **During** handshake | Provisional value if already determined at the current negotiation stage |
| `setHandshakeApplicationProtocolSelector(BiFunction<..., List<String>, String>)` | Primarily on the **server**, before handshake | Optional callback selecting an ALPN name from the client's list; overrides default selection |

### Client-side configuration

```java
// Illustrative snippet; clientSocket is a newly created SSLSocket,
// handshake has not started, and appropriate trust configuration is already set.
SSLParameters params = clientSocket.getSSLParameters();
params.setApplicationProtocols(new String[] {"h2", "http/1.1"});
clientSocket.setSSLParameters(params);
clientSocket.startHandshake();

String selected = clientSocket.getApplicationProtocol();
if (!"h2".equals(selected) && !"http/1.1".equals(selected)) {
    throw new IllegalStateException("Failed to select HTTP via ALPN");
}
```

The client **advertises the protocols it is capable of handling**, rather than forcing the server to choose the first item. If using a TCP socket directly, you must implement the corresponding HTTP processing layer yourself; merely receiving the string `"h2"` is not enough to send valid HTTP/2 frames.

### Default server-side configuration

```java
// Illustrative snippet; acceptedSocket is an accepted server SSLSocket,
// but handshake has not started yet.
SSLParameters params = acceptedSocket.getSSLParameters();
params.setApplicationProtocols(new String[] {"h2", "http/1.1"});
acceptedSocket.setSSLParameters(params);

acceptedSocket.startHandshake();
String selected = acceptedSocket.getApplicationProtocol();
```

In default JSSE, the server's list defines priority order. If the client offers `["http/1.1", "h2"]` and the server configures `["h2", "http/1.1"]`, **the result is `h2`** when configuration and provider support it. The server must have a real HTTP/2 handler before advertising `h2`.

### Three-state return value

Per the `SSLSocket`/`SSLEngine` API contract:

- `null`: not yet determined whether application protocol information will be used (for example, called too early).
- Empty string `""`: the connection is not using a negotiated application protocol value.
- Non-empty string (for example `"h2"`): a negotiated application protocol value is present.

Therefore, do not write `socket.getApplicationProtocol().equals("h2")` when the result may be `null`. Use `"h2".equals(socket.getApplicationProtocol())` or check each state explicitly. During callbacks/handshakes, `getHandshakeApplicationProtocol()` may return `null` before or after the negotiation phase; use `getApplicationProtocol()` after the handshake to dispatch data.

## 4. Standalone Java 17+ example: TLS 1.3 ALPN negotiation on localhost

The example consists of **one Java program** and **three `keytool` commands** to generate a test certificate set. Both ends communicate over `localhost`, require no external network, and **do not disable certificate verification**. The client explicitly trusts the self-signed certificate generated solely for this test.

The goal is to demonstrate:

- The client advertises `http/1.1` before `h2`.
- The server prioritizes `h2` before `http/1.1`.
- Both sides complete a TLS 1.3 handshake and agree on `h2`.
- The result is read from `SSLSocket.getApplicationProtocol()` on **both sides**.

**Note:** The program stops right after the handshake; it **does not implement HTTP/2** and does not send HTTP requests. The ALPN names are only used to illustrate the selection mechanism. When building a real server, only advertise `h2` if a valid HTTP/2 stack is present.

### 4.1. Generating test keys and truststore

Open a terminal in a **dedicated test directory** (with `keytool` from JDK 17+):

```bash
keytool -genkeypair -alias alpn-local -keyalg RSA -keysize 2048 -validity 7 -storetype PKCS12 -keystore server.p12 -storepass changeit -keypass changeit -dname "CN=localhost" -ext "SAN=dns:localhost,ip:127.0.0.1" -noprompt

keytool -exportcert -alias alpn-local -keystore server.p12 -storetype PKCS12 -storepass changeit -file server.cer

keytool -importcert -alias alpn-local -file server.cer -keystore trust.p12 -storetype PKCS12 -storepass changeit -noprompt
```

This produces three files: `server.p12` holds the private key and certificate for the **server**; `server.cer` contains only the public certificate; `trust.p12` holds the certificate that the **client** trusts for the test session. The password `changeit` is intentionally used for the local example and must **not** be used in production. A self-signed certificate is not a substitute for a trusted CA chain in real deployments.

### 4.2. Complete program: `AlpnLoopbackDemo.java`

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLServerSocket;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.TrustManagerFactory;

public class AlpnLoopbackDemo {
    private static final char[] PASSWORD = "changeit".toCharArray();

    public static void main(String[] args) throws Exception {
        // Server holds the private key (server.p12); client only trusts
        // the certificate explicitly imported into trust.p12.
        KeyStore serverKeys = loadStore("server.p12");
        KeyManagerFactory keyManagers = KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm()
        );
        keyManagers.init(serverKeys, PASSWORD);

        KeyStore trustedCertificates = loadStore("trust.p12");
        TrustManagerFactory trustManagers = TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm()
        );
        trustManagers.init(trustedCertificates);

        SSLContext serverContext = SSLContext.getInstance("TLS");
        serverContext.init(keyManagers.getKeyManagers(), null,
            new SecureRandom());

        SSLContext clientContext = SSLContext.getInstance("TLS");
        clientContext.init(null, trustManagers.getTrustManagers(),
            new SecureRandom());

        // Port 0: OS allocates an available localhost port.
        try (SSLServerSocket listener = (SSLServerSocket)
                serverContext.getServerSocketFactory().createServerSocket(0)) {
            listener.setEnabledProtocols(new String[] {"TLSv1.3"});
            ExecutorService pool = Executors.newSingleThreadExecutor();
            try {
                Future<String> serverResult = pool.submit(() -> {
                    try (SSLSocket accepted = (SSLSocket) listener.accept()) {
                        accepted.setEnabledProtocols(
                            new String[] {"TLSv1.3"}
                        );

                        // Server prioritizes HTTP/2.
                        SSLParameters p = accepted.getSSLParameters();
                        p.setApplicationProtocols(
                            new String[] {"h2", "http/1.1"}
                        );
                        accepted.setSSLParameters(p);

                        accepted.startHandshake();
                        return accepted.getApplicationProtocol();
                    }
                });

                try (SSLSocket client = (SSLSocket)
                        clientContext.getSocketFactory().createSocket(
                            "localhost", listener.getLocalPort())) {
                    client.setEnabledProtocols(new String[] {"TLSv1.3"});

                    SSLParameters p = client.getSSLParameters();
                    p.setApplicationProtocols(
                        new String[] {"http/1.1", "h2"}
                    );
                    // Enable certificate hostname verification.
                    p.setEndpointIdentificationAlgorithm("HTTPS");
                    client.setSSLParameters(p);

                    client.startHandshake();
                    String clientProtocol = client.getApplicationProtocol();
                    String serverProtocol =
                        serverResult.get(10, TimeUnit.SECONDS);

                    if (!"h2".equals(clientProtocol)
                            || !clientProtocol.equals(serverProtocol)) {
                        throw new IllegalStateException(
                            "ALPN failed to select h2 on both ends");
                    }

                    System.out.println(
                        "TLS: " + client.getSession().getProtocol()
                    );
                    System.out.println("Client ALPN: " + clientProtocol);
                    System.out.println("Server ALPN: " + serverProtocol);
                }
            } finally {
                pool.shutdownNow();
            }
        }
    }

    private static KeyStore loadStore(String file) throws Exception {
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(file))) {
            store.load(in, PASSWORD);
        }
        return store;
    }
}
```

Compile and run in the same directory as `server.p12` and `trust.p12`:

```bash
javac -encoding UTF-8 AlpnLoopbackDemo.java
java AlpnLoopbackDemo
```

**Expected stdout on a standard JDK 17+ with TLS 1.3/ALPN:**

```text
TLS: TLSv1.3
Client ALPN: h2
Server ALPN: h2
```

Progress messages from `keytool` (if any) are not stdout of the Java program. If the environment disables TLS 1.3 or applies a custom provider policy, the example will fail and the configuration should be inspected; **do not disable certificate verification** just to make it pass.

Explanation of notable steps:

1. `serverContext` has a `KeyManager` containing the private key/certificate so the server can prove its identity in the TLS handshake.
2. `clientContext` has a `TrustManager` built from `trust.p12`; the client trusts only the certificate we explicitly imported. `setEndpointIdentificationAlgorithm("HTTPS")` checks the `localhost` hostname identity against the certificate's SAN.
3. `listener.accept()` and `client.startHandshake()` run on two threads to avoid blocking each other. `SSLParameters.setApplicationProtocols(...)` is called **before** the handshake on both sockets.
4. The two lists overlap on `h2` and `http/1.1`; by default JSSE picks `h2` according to server priority order.
5. Each end reads the result and the program compares them to ensure both sides agree, never treating `null`/empty as a valid protocol.

### 4.3. Testing a scenario with no common protocol

In the example, change **only** the server configuration to:

```java
p.setApplicationProtocols(new String[] {"h2"});
```

and the client configuration to:

```java
p.setApplicationProtocols(new String[] {"http/1.1"});
```

Now the two sides have no common token. Under standard ALPN, the handshake is expected to be rejected, typically manifesting as an `SSLHandshakeException` and the TLS alert `no_application_protocol` (exact message depends on JDK/provider). Because the handshake failed, `getApplicationProtocol()` cannot be treated as a valid protocol value. What should be tested is that **the connection does not begin exchanging application data as if negotiation had succeeded**.

After testing, restore the original lists before re-running the success case. For a service requiring HTTP/2, an empty `""` result must also be rejected even if a TLS handshake can complete without ALPN.

## 5. Custom ALPN selection on the server

By default, JSSE picks the **first element in the server's priority list** present in the client's list. For applications with multiple protocol handlers or where selection depends on handshake state, a callback can be registered:

```java
// ILLUSTRATIVE SNIPPET: accepted is the server-side SSLSocket.
// http2Ready must reflect the application's actual HTTP/2 capability.
accepted.setHandshakeApplicationProtocolSelector(
    (socket, offeredProtocols) -> {
        if (http2Ready && offeredProtocols.contains("h2")) {
            return "h2";
        }
        if (offeredProtocols.contains("http/1.1")) {
            return "http/1.1";
        }
        return null; // No acceptable protocol.
    }
);
```

Register the callback **before `startHandshake()`**. This is an **illustrative snippet**, not a standalone Java program: `accepted` and `http2Ready` are variables from a real system. The callback is invoked by the TLS layer during the handshake, so it should perform only fast, predictable selection logic.

Callback contract:

- **Return exactly one string present in the client's offered list** when selection succeeds.
- **Return `null`** when no offered protocol is suitable. With ALPN, this can trigger a `no_application_protocol` alert and terminate the handshake.
- **Return `""`** when intentionally not using an application protocol indicator; this is not a substitute for `null` in a policy that requires a common protocol.
- **Returning a name absent from the client's list** violates negotiation rules; the TLS layer may reject it.
- Once `setHandshakeApplicationProtocolSelector(...)` is set, the callback **overrides the default selection based on `SSLParameters.setApplicationProtocols(...)`**. Do not assume the server's array still governs the outcome.

For `SSLEngine` (event-driven/nonblocking TLS server), the corresponding API is:

```java
// ILLUSTRATIVE SNIPPET; serverEngine is configured in server mode before handshake.
serverEngine.setHandshakeApplicationProtocolSelector(
    (engine, offered) -> offered.contains("h2") ? "h2" : null
);
```

`SSLEngine` does not perform network I/O on its own: the application/framework must properly handle the `wrap`/`unwrap` loop, `HandshakeStatus`, `NEED_TASK`, and TLS buffers. ALPN lives in the TLS engine configuration; it does **not** replace `SSLEngine`'s handshake completion flow.

### Callbacks based on cipher suite or hostname

Some systems may select different protocols depending on SNI, the negotiated cipher suite, or server policy. In that case, the callback can read `getHandshakeSession()` and information already available during the handshake. Ensure the chosen protocol is **compatible with the TLS configuration** and security policy. For instance, HTTP/2 has TLS/cipher suite constraints under RFC 9113; do not simply pick `h2` when the server cannot perform valid HTTP/2 over that connection.

## 6. Connecting ALPN with HTTP/2 in Java

Using `SSLSocket`/`SSLEngine` directly is only appropriate when you **build or integrate your own network protocol layer**. If your goal is simply to call HTTP APIs from an application, the JDK provides the current `java.net.http.HttpClient` (available since Java 11; the Java 9 incubator API has been superseded and is not the choice for new code).

Example **configuration snippet for an HTTP client program**, not standalone because it requires a URI/response and appropriate imports:

```java
HttpClient http = HttpClient.newBuilder()
    .version(HttpClient.Version.HTTP_2)
    .build();

// When sending an HTTPS request, use HttpResponse.version()
// to see whether HTTP_2 or HTTP_1_1 was actually used.
```

`HttpClient.Version.HTTP_2` is a **version preference**, not a guarantee that every request will use HTTP/2: proxies, TLS peers, runtime configuration, and connection capabilities may lead to HTTP/1.1. Do not blindly tweak ALPN via `HttpClient.sslParameters(...)`: the high-level HTTP client manages handshake/HTTP version negotiation itself, and certain TLS parameters are controlled internally by the implementation.

On the server, use an HTTP framework supporting HTTP/2 (for example, a properly configured web server/Netty) rather than merely setting `"h2"` on an `SSLSocket` and sending HTTP/1.1 text. **ALPN selecting `h2` means post-handshake data must follow HTTP/2 framing and its state machine.**

### The HTTP/3 case

HTTP/3 uses **QUIC**, integrating TLS 1.3 and the ALPN token `h3` per RFC 9114. Java's `SSLSocket` uses traditional TCP/TLS; merely calling `setApplicationProtocols(new String[]{"h3"})` on an `SSLSocket` does **not** create a QUIC or HTTP/3 connection. A dedicated QUIC/HTTP3 stack supporting ALPN is required. That is outside the scope of the JSSE TCP examples here.

## 7. Security and compatibility in deployment

### TLS certificates always need verification

Successful ALPN negotiation **does not prove the peer is the intended server**. In a custom TLS client, you need a valid truststore, certificate chain verification, and hostname verification (`SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` for HTTPS). Never use an `X509TrustManager` that always accepts, disable hostname checks, or ignore `SSLHandshakeException` to "fix" ALPN.

The `keytool` example uses a self-signed certificate **for localhost only**. Production should use certificates issued for the right hostname/trust chain, protect private keys, enforce certificate lifecycle policies, and configure trust properly.

### Protocol and TLS version guarantees

- **ALPN does not set the TLS version.** The same ALPN APIs can be used across TLS versions supported by current JSSE; choosing TLS version/cipher suites is separate. Prefer TLS 1.3 in new systems when compatible; with TLS 1.2, evaluate HTTP/2 constraints under RFC 9113.
- If only HTTP/2 is accepted, **advertise only `h2`** (if supported by the stack) and reject the connection when negotiation fails; do not send HTTP/1.1 on a connection where both sides selected `h2`.
- If both HTTP/2 and HTTP/1.1 are accepted, configure both and keep server selection consistent. **Fallback** must be an allowed policy outcome, not an automatic workaround for handshakes failing due to certificate/cipher suite errors.
- Each TLS connection has its own ALPN result. Do not use a previous connection's ALPN value as proof for a new connection; even with TLS session resumption, the ALPN value must be tied to the relevant handshake/connection.
- When using a proxy or TLS termination at an ingress/load balancer, ALPN between client and proxy **does not automatically determine** the protocol of the proxy ↔ backend connection. Verify each TLS hop independently.
- If ALPN is unused or returns empty, do not guess `"http/1.1"` unless the system's protocol **explicitly defines** that default and the endpoint actually accepts it.

### Protocol names are a contract between two layers

A dangerous misconfiguration is advertising `"h2"` while always running an HTTP/1.1 handler after the TLS handshake. Successful negotiation still leads to a protocol failure. For custom protocols, pin down the identifier (bytes), semantics, versioning, and test both sides. Do not treat ALPN as an arbitrary feature discovery system outside defined protocols.

## 8. Common errors and diagnostics

| Symptom | Common cause | How to verify and handle |
| --- | --- | --- |
| `getApplicationProtocol() == null` | Queried too early; result not yet determined | Wait for `startHandshake()`/`SSLEngine` handshake completion |
| `getApplicationProtocol().isEmpty()` | Connection does not use an ALPN value | Check whether both ends configure ALPN and whether application policy permits it |
| TLS handshake fails with `no_application_protocol` | No common protocol name or callback rejected | Compare exact client/server lists and the selector's return value |
| Client offers both `h2` and `http/1.1` but HTTP/1.1 is chosen | Server ordering, custom selector, or framework config | Inspect the actual list on the socket/engine and active callback |
| Changing `SSLParameters` has no effect | Forgot `socket.setSSLParameters(params)`, or set after handshake | Reapply parameters **before** handshake begins |
| Callback does not appear to run or runs unexpectedly | Selector set on a different socket, wrong client/server role, or unsupported provider | Check actual socket/engine, `getHandshakeApplicationProtocolSelector()`, and provider exceptions |
| Certificate handshake failure | Missing cert in truststore, SAN hostname mismatch, expired cert | Fix trust/identity; **never** disable verification |
| Peer sends HTTP/1.1 after ALPN selected `h2` | Failed to dispatch to HTTP/2 handler | Attach the right application handler based on the ALPN string and test framing |
| HTTP/3 does not run over `SSLSocket` | `h3` requires QUIC/TLS 1.3, not plain TCP TLS | Use a proper QUIC/HTTP3 stack |
| Works on default JDK but breaks on another provider | Provider lacks ALPN support or differs in TLS policy | Check provider docs, verify deployment environment, and test real handshakes |

You can temporarily enable **JSSE debug** in a test environment:

```bash
java -Djavax.net.debug=ssl,handshake AlpnLoopbackDemo
```

Inspect logs for `ClientHello`, the ALPN extension, TLS selection, and handshake errors. Logs can be very verbose or expose sensitive connection metadata; collect only in appropriate environments and never enable indiscriminately in production. With TLS 1.3, the ALPN response is an extension inside `EncryptedExtensions`.

For high-level HTTP clients, the authoritative result is `HttpResponse.version()`; for `SSLSocket`/`SSLEngine`, use `getApplicationProtocol()` **after** the handshake. The configured value from `SSLParameters.getApplicationProtocols()` is only the **proposed list**, not proof of mutual selection.

## 9. Testing checklist for real systems

1. Advertise only application protocols that actually have corresponding handlers.
2. Overlapping client/server lists → TLS handshake succeeds, ALPN result matches on both ends, and data routes to the right handler.
3. No overlapping names → connections requiring ALPN must fail properly without exchanging data under a guessed protocol.
4. Change server order → default selection changes by priority when both tokens are offered by the client.
5. Wrong truststore/hostname → TLS fails even when ALPN names overlap.
6. Incompatible TLS version/cipher suite → do not weaken security policy just to "fix" ALPN.
7. Connections via proxy, load balancer, or TLS termination → verify ALPN per hop and the backend protocol separately.
8. In operations, observe the selected token, TLS version, and handshake errors **without logging keys or secret data**.

## Applicable references

- [RFC 7301 — TLS Application-Layer Protocol Negotiation Extension](https://www.rfc-editor.org/rfc/rfc7301): ALPN protocol standard and `no_application_protocol` alert.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): `application_layer_protocol_negotiation` extension inside `EncryptedExtensions`.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `h2` identifier, TLS requirements, and why `h2c` is not sent in ALPN.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): `h3`, QUIC, and TLS 1.3.
- [Oracle — JSSE Reference Guide, TLS Application Layer Protocol Negotiation section](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): configuration, priority order, callbacks, and ALPN diagnostics.
- [Java SE 25 — SSLParameters](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setApplicationProtocols`, `getApplicationProtocols`, and hostname configuration.
- [Java SE 25 — SSLSocket](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSocket.html): `getApplicationProtocol` and server selector.
- [Java SE 25 — SSLEngine](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html): equivalent API for nonblocking I/O.
- [Java SE 25 — HttpClient.Builder](https://docs.oracle.com/en/java/javase/25/docs/api/java.net.http/java/net/http/HttpClient.Builder.html): HTTP/2 preference and real-world HTTP/1.1 fallback cases.

This article focuses on **ALPN APIs still maintained in current Java**, using Java 17+ for TLS 1.3 examples and avoiding incubator APIs or obsolete HTTP/2 cleartext upgrade mechanisms.