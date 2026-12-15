# Server-Side Protocol Selector and Incompatibility Cases in TLS/ALPN

## 1. Context: server selects the application protocol during the TLS handshake

**ALPN** (*Application-Layer Protocol Negotiation*, RFC 7301) allows a client and server to agree on an **application-layer protocol** during the TLS handshake itself. For example, on the same HTTPS port, a server may support `h2` (HTTP/2 over TLS) and `http/1.1`. The client advertises the list of protocols it accepts; **the server selects at most one protocol from that list**.

~~~text
Client                                  TLS server
  | ClientHello: ALPN ["http/1.1","h2"]    |
  |-------------------------------------->|
  |                   Server policy:       |
  |                   prefer "h2"          |
  |<--------------------------------------|
  |          TLS handshake + ALPN "h2"     |
  |             ... completes ...          |
  |<========= HTTP/2 frames =============>|
~~~

The diagram above is conceptual. The placement of the ALPN field within handshake messages depends on the TLS version; applications should use JSSE APIs rather than manipulating those messages directly.

**Distinguishing three concepts:**

- **TLS protocol:** the secure channel version, such as `TLSv1.3`. It belongs to `SSLSocket.setEnabledProtocols(...)` or `SSLParameters.setProtocols(...)`.
- **ALPN application protocol:** the application protocol name, such as `h2` and `http/1.1`. It belongs to `SSLParameters.setApplicationProtocols(...)` or the ALPN selector.
- **SNI:** a hint of the server name the client intends to reach; it may influence server certificate/configuration choice, but it is not ALPN.

In Java 9, JSSE added standard ALPN APIs to `SSLParameters`, `SSLSocket`, and `SSLEngine`. These APIs remain the current approach on Java 17+, including when running TLS 1.3. Non-standard ALPN extensions from older Java versions are no longer needed.

**Core scenario:** the server wants to decide protocol priority dynamically or select based on information available during the handshake. How should incompatible cases with no common protocol be handled, and why should an empty string not be treated as an automatic "rejection" choice?

## 2. Default negotiation and custom selection

### 2.1. Default approach: `SSLParameters.setApplicationProtocols`

On an accepted server socket:

~~~java
// Illustrative snippet placed where a server-side SSLSocket is configured.
SSLParameters parameters = serverSocket.getSSLParameters();
parameters.setApplicationProtocols(new String[] {"h2", "http/1.1"});
serverSocket.setSSLParameters(parameters);
~~~

If the client advertises `["http/1.1", "h2"]`, JSSE can select `h2` because the server array is ordered by **priority**, and the first value matching the client's list is the default candidate. `setApplicationProtocols` on the client defines the list **sent**; it does not force the server to pick the client's first entry.

Conditions to remember:

- Protocol names are exact identifier strings; `"h2"` and `"http/1.1"` are distinct values with no implicit compatibility.
- The array `new String[0]` means no application protocol indicator is used via this mechanism. `null` or a `null`/`""` element is an invalid argument to `SSLParameters.setApplicationProtocols` and throws `IllegalArgumentException`.
- If there is no common value, the TLS negotiation layer determines the outcome; under ALPN per RFC 7301, the server **must** respond with a fatal `no_application_protocol` alert when an ALPN offer was made with no valid selection.
- A value may be negotiated, yet the server application still needs to **actually implement that protocol**. ALPN chooses a name; it does not turn HTTP/1.1 software into an HTTP/2 processor.

### 2.2. Custom server selector

The two corresponding APIs are:

~~~java
// SSLSocket: in server-side socket configuration code.
serverSocket.setHandshakeApplicationProtocolSelector(
        (socket, clientProtocols) -> {
            if (clientProtocols.contains("h2")) {
                return "h2";
            }
            if (clientProtocols.contains("http/1.1")) {
                return "http/1.1";
            }
            return null;
        });
~~~

~~~java
// SSLEngine: in server-side engine configuration code.
serverEngine.setUseClientMode(false);
serverEngine.setHandshakeApplicationProtocolSelector(
        (engine, clientProtocols) -> {
            if (clientProtocols.contains("h2")) {
                return "h2";
            }
            if (clientProtocols.contains("http/1.1")) {
                return "http/1.1";
            }
            return null;
        });
~~~

Both snippets are **illustrative**; `serverSocket` and `serverEngine` must be created in real TLS code. The selector is a `BiFunction<SSLSocket, List<String>, String>` or `BiFunction<SSLEngine, List<String>, String>`. The `clientProtocols` parameter is the list advertised by the client during the handshake; returning a string denotes the chosen protocol.

**Important:** once a custom callback is registered, **the callback's choice replaces** the default selection algorithm based on `SSLParameters.setApplicationProtocols`. Do not assume the default array still constrains what the callback returns. The callback itself must enforce the rules: pick only a value **advertised by the client** and **actually supported by the server**, compatible with TLS/application configuration.

### 2.3. Installing the selector at the right time

- For a server `SSLSocket` created via `SSLServerSocket.accept()`, register the selector and finish configuration **before** starting the handshake or any I/O operation that implicitly starts it.
- For `SSLEngine`, register before `beginHandshake()`/the first `wrap` or `unwrap` that starts the handshake. `SSLEngine` handling code must still drive handshake states, buffers, and delegated tasks per the contract; the selector does not do those.
- `SSLServerSocket` is a listener; the standard callback is placed on the **accepted `SSLSocket`** or specific `SSLEngine`, not as a global callback on `SSLServerSocket`.
- The callback should be fast, deterministic, and perform no network I/O or database waits. It can read `getHandshakeSession()` to inspect TLS version/cipher suite/SNI when needed, but must apply policy properly and not depend on unavailable info.
- To revert to default selection, you can register a `null` selector (clearing the callback); **returning `null` from a running callback has a completely different meaning**.

## 3. Three return values of a selector: do not confuse them

Per the API contract of `SSLSocket.setHandshakeApplicationProtocolSelector` and `SSLEngine.setHandshakeApplicationProtocolSelector`:

| Callback return | Meaning | Behavior to understand |
| --- | --- | --- |
| `"h2"` or another non-empty name advertised by the client | Server selects one exact protocol | Handshake may succeed if all other TLS/configuration checks pass. |
| `null` | **No protocol advertised by the client is acceptable** | In ALPN, typically emits the fatal `no_application_protocol` alert and fails the handshake. |
| `""` (empty string) | **Do not use an application protocol indicator** | Not equivalent to ALPN rejection; TLS may finish without selecting an application protocol. |
| Non-empty name **not advertised by the client** | Returns an invalid protocol for the client | ALPN may terminate the handshake with `no_application_protocol`. |

Distinction to keep clear:

~~~java
// Client advertised protocols, but server has no common protocol:
return null; // Reject selection: ALPN handshake will fail.

// Only when design permits a handshake without ALPN:
return ""; // Do not use an application protocol indicator.
~~~

**Do not use `return ""` as a routine fallback when both sides are incompatible.** Doing so can allow TLS to connect while leaving the application protocol ambiguous; if server and client disagree on the subsequent bytes, protocol confusion or misparsing risks arise. RFC 9325 recommends strictly enforcing rejection when there is no common ALPN to mitigate *cross-protocol* risks.

Also distinguish a callback returning `null` from calling `setHandshakeApplicationProtocolSelector(null)`: the registration call removes the callback; returning `null` from an executing callback reports that no valid selection exists.

## 4. Protocol selection algorithm per server policy

A standalone function runnable on any Java 17+:

~~~java
import java.util.List;

public final class ProtocolChoice {
    private static final List<String> SUPPORTED =
            List.of("h2", "http/1.1"); // Server priority order.

    private ProtocolChoice() {}

    public static String select(List<String> clientOffers) {
        for (String serverPreferred : SUPPORTED) {
            if (clientOffers.contains(serverPreferred)) {
                return serverPreferred;
            }
        }
        return null; // No common protocol.
    }

    public static void main(String[] args) {
        System.out.println(select(List.of("http/1.1", "h2")));
        System.out.println(select(List.of("http/1.1")));
        System.out.println(select(List.of("mqtt")));
    }
}
~~~

Save as `ProtocolChoice.java` and run:

~~~bash
javac -encoding UTF-8 ProtocolChoice.java
java ProtocolChoice
~~~

Stdout:

~~~text
h2
http/1.1
null
~~~

The function iterates in **server priority order**, accepting only protocols offered by the client. `List.contains` is clear enough when the ALPN list is small; in systems with many protocols, supported entries can be normalized once (without altering/normalizing client ALPN names in ways that change their identity).

Selection matrix for the example policy:

| Client offers | Server actually supports | Callback selects | Conclusion |
| --- | --- | --- | --- |
| `["http/1.1","h2"]` | `["h2","http/1.1"]` | `"h2"` | Both share protocols; server prefers h2. |
| `["http/1.1"]` | `["h2","http/1.1"]` | `"http/1.1"` | Valid; do not force h2 when client did not offer it. |
| `["mqtt"]` | `["h2","http/1.1"]` | `null` | No overlap; reject ALPN. |
| `["h2"]` | Only implements HTTP/1.1 | `null` | Do not pretend to support HTTP/2. |
| **No ALPN extension** | Two protocols on server | Callback may not be invoked | TLS may complete **without ALPN**; application decides policy after handshake. |

**The case where a client sends no ALPN at all** differs from a client sending a list where none are compatible. A server serving only HTTP/2 over TLS should require the exact result `"h2"`; a server that also supports HTTP/1.1 and permits connections without ALPN must have an explicit application-layer fallback policy. Do not apply the same action to every system.

## 5. Real TLS example on localhost: success, incompatibility, and no offer

This example runs on **Java 17+**, using real `SSLSocket`s on both client and server. The self-signed certificate and truststore are only for localhost testing; the client still **authenticates the server via the truststore and checks the IP in SAN**, without a "trust-all" trust manager. No third-party libraries need to be downloaded.

### 5.1. Generating a test certificate

Use `keytool` bundled with the JDK, running from an empty test directory:

~~~bash
keytool -genkeypair -alias localhost -keyalg RSA -keysize 2048 -validity 2 -storetype PKCS12 -keystore demo.p12 -storepass changeit -keypass changeit -dname "CN=localhost" -ext "SAN=ip:127.0.0.1" -noprompt
~~~

This certificate has a short validity and is only for demo purposes. Never put `demo.p12` or the example password into a repository or production system. In real environments, use certificates and truststores managed by your organization/CA.

### 5.2. Complete program code

Save file `AlpnServerDemo.java` in the same directory as `demo.p12`:

~~~java
import javax.net.ssl.*;
import java.io.IOException;
import java.io.InputStream;
import java.net.InetAddress;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.util.List;
import java.util.concurrent.atomic.AtomicReference;

public class AlpnServerDemo {
    static SSLContext sslContext(Path storePath) throws Exception {
        char[] password = "changeit".toCharArray();
        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream stream = Files.newInputStream(storePath)) {
            store.load(stream, password);
        }

        KeyManagerFactory keys = KeyManagerFactory.getInstance(
                KeyManagerFactory.getDefaultAlgorithm());
        keys.init(store, password);

        TrustManagerFactory trust = TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());
        trust.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(keys.getKeyManagers(), trust.getTrustManagers(), null);
        return context;
    }

    static String select(List<String> offered) {
        // Server policy: prefer h2, then http/1.1.
        for (String preferred : List.of("h2", "http/1.1")) {
            if (offered.contains(preferred)) {
                return preferred;
            }
        }
        return null; // No mutual protocol: reject ALPN negotiation.
    }

    static String negotiate(SSLContext context, String... clientOffers)
            throws Exception {
        try (SSLServerSocket listener =
                (SSLServerSocket) context.getServerSocketFactory()
                        .createServerSocket(0, 16,
                                InetAddress.getByName("127.0.0.1"))) {
            AtomicReference<String> serverState = new AtomicReference<>("UNSET");
            Thread server = new Thread(() -> {
                try (SSLSocket socket = (SSLSocket) listener.accept()) {
                    socket.setEnabledProtocols(new String[] {"TLSv1.3"});
                    SSLParameters params = socket.getSSLParameters();
                    params.setApplicationProtocols(
                            new String[] {"http/1.1", "h2"});
                    socket.setSSLParameters(params);
                    socket.setHandshakeApplicationProtocolSelector(
                            (sslSocket, offered) -> select(offered));
                    socket.startHandshake();
                    serverState.set("OK:" + socket.getApplicationProtocol());
                } catch (SSLException failure) {
                    serverState.set("REJECTED");
                } catch (IOException failure) {
                    serverState.set("IO_ERROR");
                }
            });
            server.start();

            String clientState;
            try (SSLSocket client = (SSLSocket) context.getSocketFactory()
                    .createSocket("127.0.0.1", listener.getLocalPort())) {
                client.setEnabledProtocols(new String[] {"TLSv1.3"});
                SSLParameters params = client.getSSLParameters();
                params.setApplicationProtocols(clientOffers);
                params.setEndpointIdentificationAlgorithm("HTTPS");
                client.setSSLParameters(params);
                try {
                    client.startHandshake();
                    String chosen = client.getApplicationProtocol();
                    clientState = chosen.isEmpty() ? "NO_ALPN" : "OK:" + chosen;
                } catch (SSLException failure) {
                    clientState = "REJECTED";
                }
            }

            server.join(5000);
            if (server.isAlive()) {
                throw new IllegalStateException("Server handshake did not finish");
            }
            if ("UNSET".equals(serverState.get())
                    || "IO_ERROR".equals(serverState.get())) {
                throw new IllegalStateException(
                        "Server failed: " + serverState.get());
            }
            return clientState;
        }
    }

    public static void main(String[] args) throws Exception {
        SSLContext context = sslContext(Path.of("demo.p12"));
        System.out.println("compatible: "
                + negotiate(context, "http/1.1", "h2"));
        System.out.println("incompatible: "
                + negotiate(context, "mqtt"));
        System.out.println("ALPN absent: " + negotiate(context));
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 AlpnServerDemo.java
java AlpnServerDemo
~~~

Program stdout on JDK 24 with the default SunJSSE provider:

~~~text
compatible: OK:h2
incompatible: REJECTED
ALPN absent: NO_ALPN
~~~

**Output explanation:**

1. **`compatible: OK:h2`** — the client advertises both `http/1.1` and `h2`; the server selector prioritizes `h2`, even though server-side `SSLParameters` was configured in the reverse order. This proves the custom callback governs selection.
2. **`incompatible: REJECTED`** — the client only advertises `mqtt`; the callback returns `null` because the server does not support it. With ALPN on SunJSSE, the handshake fails (for example, TLS alert `no_application_protocol`).
3. **`ALPN absent: NO_ALPN`** — the client passes an empty protocol array, so it advertises no ALPN. TLS 1.3 can still finish, but `getApplicationProtocol()` returns `""`. This is **not** a case of "a default protocol was chosen."

The test harness records the client-side result while the server thread records its state to verify completion. It intentionally exchanges no HTTP/2 or HTTP/1.1 frames after TLS; after the handshake, a real application must dispatch to the right parser/protocol handler.

**Verification limits:** the example was run on JDK 24/SunJSSE, though exact exception/message wording, cipher sets, and no-ALPN behavior can be affected by security policy/provider. What matters are the API contracts and select/reject policy; do not couple business logic to a single provider's message string.

## 6. Reading the ALPN value and deciding post-handshake handling

`SSLSocket.getApplicationProtocol()` and `SSLEngine.getApplicationProtocol()` return the negotiated application value on the **connection**:

- `null` when it is not yet determined whether ALPN is used for the connection;
- `""` if the connection does not use an application protocol value;
- a non-empty name like `"h2"` or `"http/1.1"` if negotiation succeeded.

`getHandshakeApplicationProtocol()` is for **while the handshake is in progress**; a result may not yet exist. After the handshake completes, use `getApplicationProtocol()` to decide how to handle data.

A strict policy for a server **serving only HTTP/2 over TLS**:

~~~java
// Illustrative snippet placed after socket.startHandshake() succeeds.
String negotiated = socket.getApplicationProtocol();
if (!"h2".equals(negotiated)) {
    socket.close();
    throw new javax.net.ssl.SSLHandshakeException(
            "Server requires ALPN h2");
}
// Only afterwards hand the connection to the HTTP/2 handler.
~~~

If the server allows both HTTP/2 and HTTP/1.1:

~~~java
// Illustrative snippet: a real dispatcher must have two separate handlers.
String negotiated = socket.getApplicationProtocol();
switch (negotiated) {
    case "h2":
        // Use HTTP/2 frame handler.
        break;
    case "http/1.1":
        // Use HTTP/1.1 handler.
        break;
    case "":
        // No ALPN: apply intentional policy or close connection.
        socket.close();
        break;
    default:
        socket.close();
        throw new IllegalStateException(
                "Unexpected application protocol: " + negotiated);
}
~~~

These two snippets are **not standalone runnable code** because `socket` represents an already handshaken TLS connection and the application handlers are unimplemented. They illustrate the safety boundary: **picking a name** does not automatically make the application speak that protocol. Do not use `getSession().getProtocol()` (which returns the TLS version like `TLSv1.3`) in place of `getApplicationProtocol()`.

RFC 7301 binds ALPN selection to the **connection**, not as a fixed session attribute that can be reused arbitrarily. After session resumption or on a new connection, always rely on the ALPN result of the current connection/handshake.

## 7. Incompatibility cases and proper handling

| Case | Observable symptom | Cause | Appropriate action |
| --- | --- | --- | --- |
| Client offers `h2`, server only supports `http/1.1` | `SSLHandshakeException` / TLS alert `no_application_protocol` | No common protocol | Enable only protocols implemented on **both ends** or reject the connection. |
| Callback returns `null` due to no common protocol | Handshake fails during ALPN | Selection rejected | This is the sound branch for a strict policy; log normalized protocol offers appropriately. |
| Callback returns `""` on incompatible offers | TLS may succeed but ALPN is empty | Deselected application protocol | Do not use as a "fix"; need an explicit no-ALPN handling policy. |
| Callback returns a string not offered by client | Handshake usually fails | Violates peer's list | Always compute the intersection of server/client protocols before choosing. |
| Client does not advertise ALPN | Handshake may succeed; `getApplicationProtocol() == ""` | No ALPN info to select from | If the application requires ALPN, close the connection; otherwise fall back only per actual contract. |
| Client/server disagree on TLS/cipher/cert | `SSLHandshakeException`, not necessarily an ALPN alert | TLS security, trust, certificate, or cipher suite failure | Diagnose TLS first; do not change the selector to mask errors. |
| Client offers `h2` but server HTTP stack lacks an HTTP/2 handler | TLS may succeed, subsequent data fails | Selected a protocol the app does not implement | Fix supported list/selector; ensure matching dispatcher. |
| Selector API throws `UnsupportedOperationException` | Fails when installing callback | SSL provider lacks corresponding capability | Check JDK and provider; use a supporting provider or verified default config. |

**Not every `SSLHandshakeException` is an ALPN error.** It can also result from invalid certificates, no shared protocol/cipher, SNI, mTLS, truststore, or security policy. Inspect the real cause and use selective JSSE logs.

## 8. Configuration and security in real-world systems

### 8.1. TLS security and application selection are two independent layers

ALPN does not replace TLS authentication, verify hostnames, or provide HTTP authorization. On the client, configure truststore/hostname verification properly; on the server, manage certificates, cipher suites, TLS versions, and mTLS according to organizational policy. Using `TLSv1.3` in the example is a modern test setup; if a system requires TLS 1.2 it can still be supported per policy, but never enable TLS 1.0/1.1 just to reduce ALPN errors.

Do not "fix" ALPN compatibility errors by skipping certificate checks, using a trust-all `TrustManager`, or returning whatever protocol name the client wants when the server has not implemented it.

### 8.2. Interaction with HTTP/2

`h2` is the ALPN identifier for HTTP/2 over TLS; `http/1.1` is for HTTP/1.1. A server advertising `h2` must simultaneously satisfy HTTP/2's TLS/cipher/protocol requirements and implement HTTP/2 framing. The selector can use `getHandshakeSession()` for TLS details when policy requires; JSSE also advises that TLS settings be compatible with the application protocol selected by the callback.

When using Netty, Jetty, Tomcat, or a TLS/HTTP framework, ALPN should usually be configured through the framework/container, letting it route handlers. Write JSSE callbacks directly only when you own the TLS layer or need a very specific policy; avoid attaching extra callbacks that conflict with a framework's ALPN configuration.

### 8.3. Controlled logging and testing

Log at the necessary level: client offers, selected protocol, TLS version, provider name, and exception type/cause. Do **not** log private keys, session secrets, raw key material, or sensitive handshake data.

In test environments you can temporarily turn on JSSE debug:

~~~bash
java -Djavax.net.debug=ssl:handshake AlpnServerDemo
~~~

TLS debug output is typically voluminous; use it only while diagnosing and avoid pushing logs containing sensitive connection info into public log systems. You can filter for `application_layer_protocol_negotiation`, `no_application_protocol`, and TLS alerts; exact log strings depend on provider/JDK.

Test at least these cases: client supports only a lower-priority protocol; client supports the higher-priority protocol; client sends a disjoint list; client sends no ALPN; callback returns an unadvertised protocol; multiple consecutive connections; invalid trust/certificate (to ensure TLS errors are not misattributed to ALPN).

## 9. Common reasoning mistakes

1. **Using `return ""` when there is no common protocol.** This bypasses ALPN selection instead of rejecting incompatible protocols. For strict ALPN, return `null`.
2. **Thinking the selector is still constrained automatically by `setApplicationProtocols`.** Once a callback is installed, the array-based default algorithm is replaced; the callback must verify server/client protocols itself.
3. **Confusing `setHandshakeApplicationProtocolSelector(null)` with a callback returning `null`.** One removes the callback; the other signals no acceptable protocol while the callback is executing.
4. **Assuming the callback is guaranteed to run even if the client sends no ALPN.** When the ALPN extension is absent, you cannot rely on the callback as the sole rejection mechanism. Check the post-handshake result if policy mandates ALPN.
5. **Confusing `getSession().getProtocol()` with ALPN.** The former is the TLS version; ALPN belongs to `getApplicationProtocol()`.
6. **Forgetting handler routing:** selecting `h2` while running HTTP/1.1 afterwards; TLS can still succeed before the application fails.
7. **Skipping hostname/certificate checks to make a demo work:** that introduces a vulnerability independent of ALPN.
8. **Trying to fix every handshake exception by changing the ALPN protocol:** this can mask other certificate/cipher/trust errors; inspect the evidence.
9. **Using proprietary ALPN workarounds from older Java versions:** JSSE in Java 9+ provides standard APIs, so prefer the current APIs.
10. **Assuming the ALPN result is permanently bound to the TLS session:** use the result for the specific connection, including after resumption.

## 10. Self-check

**Question 1.** Server supports `["h2", "http/1.1"]`, client sends `["http/1.1", "h2"]`. Must the server choose the client's first entry?

**No.** The server applies its own priority policy and must pick a value from the client's list. In this example it selects `h2`.

**Question 2.** When the client sends ALPN `["mqtt"]` but the server only implements HTTPS, should the selector return `null` or `""`?

**`null`** to indicate no advertised protocol is acceptable. `""` means do not use an ALPN indicator and may allow TLS to continue without an application protocol selected.

**Question 3.** After `startHandshake()` succeeds, `getApplicationProtocol()` returns `""`. Can you infer the server is using HTTP/1.1?

**No.** That is the no-ALPN state; falling back to HTTP/1.1 requires an explicit policy/contract and a supporting handler.

**Question 4.** Why is it wrong for a callback to return `"h2"` even when the client did not advertise `h2`?

ALPN requires the selection to be present in the client's list. Returning a value outside that list may terminate the handshake with `no_application_protocol`.

**Question 5.** Why does using `TLSv1.3` not guarantee HTTP/2?

`TLSv1.3` is only the security version; ALPN must select `h2` and a working HTTP/2 handler must be present.

## Maintained standards and API documentation

- [Oracle Java 25 — `SSLSocket.setHandshakeApplicationProtocolSelector`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLSocket.html#setHandshakeApplicationProtocolSelector(java.util.function.BiFunction))
- [Oracle Java 25 — `SSLEngine.setHandshakeApplicationProtocolSelector`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLEngine.html#setHandshakeApplicationProtocolSelector(java.util.function.BiFunction))
- [Oracle Java 25 — `SSLParameters.setApplicationProtocols`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/net/ssl/SSLParameters.html#setApplicationProtocols(java.lang.String%5B%5D))
- [Oracle — JSSE Reference Guide: TLS Application Layer Protocol Negotiation](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html)
- [IETF RFC 7301 — TLS Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301.html)
- [IETF RFC 9325 — Recommendations for Secure TLS/DTLS Use, ALPN section](https://www.rfc-editor.org/rfc/rfc9325.html#section-3.8)