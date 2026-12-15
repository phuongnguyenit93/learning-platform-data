# Configuring Protocol Lists via SSLParameters: TLS and ALPN in Java 9+

## 1. Goal: selecting the application protocol during the TLS handshake

A TLS connection protects data in transit, but **TLS itself does not state whether the application will exchange data over HTTP/2, HTTP/1.1, or a custom protocol**. When a client and server both support multiple application protocols on one port, they must agree on which protocol to use.

**ALPN** (*Application-Layer Protocol Negotiation*) is a TLS extension that lets both sides agree on an application protocol **during the TLS handshake**, without requiring an extra round trip after the secure connection is established. For example:

```text
Client                                          Server
    |                                              |
    | ClientHello: ALPN = ["h2", "http/1.1"]       |
    |--------------------------------------------->|
    |                                              | Supports:
    |                                              | ["http/1.1", "h2"]
    |        TLS handshake: selects "http/1.1"     | (server priority)
    |<---------------------------------------------|
    |                                              |
    |    TLS connection completes; application     |
    |    uses the exact selected protocol          |
    |<============================================>|
```

With the default selection algorithm of SunJSSE in the JDK, the **server** scans its own ALPN list in priority order and selects the first value also present in the client's list; hence the example selects `http/1.1`. A custom server selector can enforce a different policy.

**Java context:** Standard ALPN APIs for `javax.net.ssl.SSLParameters`, `SSLSocket`, and `SSLEngine` were added in **Java 9** (JEP 244) and remain the current APIs in newer Java releases. The examples below use Java 17+ and protocol names that remain applicable. This lesson focuses on **configuring the ALPN list via `SSLParameters`**, inspecting negotiation outcomes, and applying them properly in modern TLS.

## 2. Distinguishing three easily confused "protocols"

`SSLParameters` holds multiple parameter groups for a TLS connection. The most important ones for this topic are:

| API | What does it control? | Examples |
|---|---|---|
| `setApplicationProtocols(String[])` | List of **application-layer protocols** to negotiate via ALPN | `"h2"`, `"http/1.1"` |
| `setProtocols(String[])` | Allowed **TLS/DTLS protocol versions** | `"TLSv1.3"`, `"TLSv1.2"` |
| `setCipherSuites(String[])` | Allowed **TLS cipher suites** per configuration/provider | Cipher suite names supported by JDK and provider |

Correct example:

```java
SSLParameters parameters = sslSocket.getSSLParameters();
parameters.setApplicationProtocols(new String[] {"h2", "http/1.1"});
parameters.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
sslSocket.setSSLParameters(parameters);
```

This is an **illustrative snippet**; `sslSocket` is an already created `SSLSocket`. The two `set...` calls answer **two independent questions**:

- Which version can the TLS handshake use? → `TLSv1.3` or `TLSv1.2`.
- Once TLS is established, which protocol do the two sides speak? → `h2` or `http/1.1` if there is a common value and negotiation succeeds.

Do not pass `"TLSv1.3"` to `setApplicationProtocols` to select TLS 1.3, and do not pass `"h2"` to `setProtocols`. The name `h2` only denotes HTTP/2 over TLS in ALPN; merely selecting `h2` **does not automatically turn** your program's data into HTTP/2 frames, nor does it implement that protocol.

### Key terms to remember

- **Offered protocols:** the client sends the ALPN identifiers it supports in `ClientHello`.
- **Server preference list:** used by the server to pick a suitable identifier.
- **Negotiated application protocol:** a single value chosen during the handshake, read via `getApplicationProtocol()` after the handshake completes.
- **SSLParameters:** a **configuration** object; it does not hold the ALPN outcome of a specific connection session.

## 3. Two main methods on SSLParameters

### `setApplicationProtocols(String[] protocols)`

This method declares a **priority-ordered list** of application protocols that the connection may negotiate.

```java
parameters.setApplicationProtocols(
        new String[] {"h2", "http/1.1"});
```

This is a code snippet. The first element is declared with the highest priority. For SunJSSE, when the server uses the default selection mode, the **server's** list determines the order in which a common value is picked; do not assume the client's offered order forces the server to pick `h2`.

Rules per the current API:

1. `protocols` **must not be `null`**.
2. In a non-empty array, **no element may be `null` or the empty string `""`**; violations throw `IllegalArgumentException`.
3. An empty array `new String[0]` is **valid** and means this side **does not use application protocol indicators** (no ALPN list is used).
4. Each value should be an **ALPN protocol identifier understood by the peer**, such as `h2` and `http/1.1`. ALPN identifiers on the wire are **byte** sequences; for custom names containing non-ASCII bytes, follow the JSSE provider's byte-encoding rules. Do not arbitrarily pass localized prose as protocol names.
5. The method **copies the input array**. Mutating the original Java array after the call does not alter the list stored in the `SSLParameters` object.
6. Protocol identifiers are used at **TLS handshake** time, so they must be configured before the handshake begins. Calling `setApplicationProtocols` on an `SSLParameters` instance without applying it to the socket/engine will **not** affect the connection.

Example testing invalid values:

```java
// Valid: disables the ALPN list on the configuration object.
parameters.setApplicationProtocols(new String[0]);

// Invalid: IllegalArgumentException.
parameters.setApplicationProtocols(null);
parameters.setApplicationProtocols(new String[] { "h2", "" });
```

The lines above are **not a sequential runnable program**: the last two lines illustrate errors and must be tested individually with exception handling if you want to observe them.

### `getApplicationProtocols()`

This method returns a `String[]` array that is **never `null`**, though it may be empty; elements follow the configured priority order. Each call receives **a fresh array copy**. This is useful for inspecting configuration without corrupting internal state:

```java
String[] configured = parameters.getApplicationProtocols();
System.out.println(Arrays.toString(configured));
```

This is a snippet; it requires `import java.util.Arrays;` and the `parameters` variable. If `{"h2", "http/1.1"}` was previously set, the output is `[h2, http/1.1]`.

**Important warning:** `getApplicationProtocols()` returns the **configured list**, **not the final negotiated protocol**. To learn which protocol a connection selected, call `SSLSocket.getApplicationProtocol()` or `SSLEngine.getApplicationProtocol()` after the handshake.

## 4. Applying configuration to a connection

General workflow for an `SSLSocket` or `SSLEngine`:

1. Create the connection/engine from an appropriate `SSLContext` configured with certificates and trust policy.
2. Obtain the current configuration via `getSSLParameters()`.
3. Call `setApplicationProtocols(...)` to add the ALPN list, adjusting other parameters if actually needed.
4. **Call `setSSLParameters(parameters)` back** to apply them.
5. Start the TLS handshake or run the `SSLEngine` `wrap/unwrap` loop.
6. After the handshake completes, read `getApplicationProtocol()`, validate the result, and dispatch to the corresponding application protocol handler.

State diagram:

```text
SSLContext
   |
   +--> SSLSocket / SSLEngine
            |
            +--> getSSLParameters()
            |       |
            |       +--> setApplicationProtocols(...)
            |       +--> [optional] setProtocols(...)
            |
            +--> setSSLParameters(parameters)
            |
            +--> TLS handshake
            |
            +--> getApplicationProtocol()
                         |
                +--------+---------+
                |        |         |
               "h2"  "http/1.1"    "" / null
                |        |         |
              HTTP/2  HTTP/1.1  handle explicitly per policy
```

Note: `null` at an early stage means **it has not yet been determined whether the connection will use ALPN**; an empty string `""` means **no negotiated application protocol is being used**. Once the handshake finishes, the program must check for missing protocol or negotiation failure rather than silently assuming `http/1.1`.

### Using with SSLServerSocket

On the server side, you can call `SSLServerSocket.setSSLParameters(parameters)` to configure parameters for accepted connections. A clearer approach when examples focus on ALPN is to **set parameters on each `SSLSocket` returned by `accept()` before `startHandshake()`**. In environments with concurrent connections, set the list on the corresponding socket before handshake; do not arbitrarily alter configuration once a handshake is underway.

### Using with SSLEngine

`SSLEngine` is a TLS API that performs no network I/O itself, typically used by asynchronous servers or networking frameworks. The steps `getSSLParameters()` → `setApplicationProtocols(...)` → `setSSLParameters(...)` match `SSLSocket`, but the caller must drive handshake states, `wrap`/`unwrap`, and byte transport to the peer. Merely creating an `SSLEngine` **does not mean** any ALPN has been negotiated.

## 5. Standalone Java 17+ example: configuring and reading back the list

The following example uses only the JDK; **it opens no ports, needs no certificates, and performs no handshake with a real server**. It verifies applying the configuration and defensive array copying under the API contract.

**File `AlpnParametersDemo.java`:**

```java
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

public final class AlpnParametersDemo {

    private AlpnParametersDemo() {}

    public static void main(String[] args) throws Exception {
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, null);

        SSLEngine engine = context.createSSLEngine("example.com", 443);
        engine.setUseClientMode(true);

        // Modify parameters retrieved from the engine, then apply them back.
        SSLParameters parameters = engine.getSSLParameters();
        String[] offered = {"h2", "http/1.1"};

        parameters.setApplicationProtocols(offered);
        parameters.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
        engine.setSSLParameters(parameters);

        // Demonstrate that setApplicationProtocols does not retain the input array.
        offered[0] = "changed";

        // Demonstrate that getApplicationProtocols returns a copy of the array.
        String[] retrieved =
                engine.getSSLParameters().getApplicationProtocols();
        retrieved[0] = "also-changed";

        System.out.println("ALPN offer: " +
                Arrays.toString(
                        engine.getSSLParameters().getApplicationProtocols()));
        System.out.println("TLS versions: " +
                Arrays.toString(
                        engine.getSSLParameters().getProtocols()));
        System.out.println("Before handshake: " +
                String.valueOf(engine.getApplicationProtocol()));
    }
}
```

Compile and run with JDK 17+:

```bash
javac --release 17 -encoding UTF-8 AlpnParametersDemo.java
java AlpnParametersDemo
```

**Stdout with the JDK's common SunJSSE provider:**

```text
ALPN offer: [h2, http/1.1]
TLS versions: [TLSv1.3, TLSv1.2]
Before handshake: null
```

Explanation:

- `[h2, http/1.1]` remains intact even though the source array `offered` and the returned array `retrieved` were mutated; this is the effect of **defensive copying**.
- `[TLSv1.3, TLSv1.2]` are the configured TLS versions, completely separate from the ALPN list.
- `null` before the handshake represents **no negotiated result yet**. Values from `getApplicationProtocol()` before a handshake or on another provider may vary depending on state/API support; this program does not pretend to have connected to `example.com`.

The example calls `setSSLParameters(parameters)` after modification. If you omit the apply step, `engine.getSSLParameters()` still holds the prior configuration rather than the ALPN array just set on the `parameters` copy.

## 6. How to configure an SSLSocket client in a real connection

In an application with an `SSLContext` configured with proper trust managers, ALPN can be applied as follows:

```java
// SNIPPET: sslContext, host, and port variables must be provided.
// sslContext must properly trust the server's certificate.
try (SSLSocket socket = (SSLSocket)
        sslContext.getSocketFactory().createSocket(host, port)) {

    SSLParameters parameters = socket.getSSLParameters();
    parameters.setApplicationProtocols(
            new String[] {"h2", "http/1.1"});

    // When connecting to an HTTPS service, require hostname verification.
    parameters.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(parameters);

    socket.startHandshake();

    String selected = socket.getApplicationProtocol();
    if ("h2".equals(selected)) {
        // Dispatch to an actually implemented HTTP/2 handler.
    } else if ("http/1.1".equals(selected)) {
        // Dispatch to an actually implemented HTTP/1.1 handler.
    } else {
        throw new SSLHandshakeException(
                "Failed to negotiate an application-supported ALPN");
    }
}
```

**This is an integration snippet**, not standalone runnable code. It requires `SSLSocket`, `SSLParameters`, and `SSLHandshakeException` from `javax.net.ssl`, plus appropriate `sslContext`, `host`, and `port`. It also illustrates **protocol selection only**: to actually speak HTTP/2, the application needs a compliant HTTP/2 implementation.

For HTTPS clients using modern HTTP libraries or frameworks (such as `java.net.http.HttpClient`), the library typically already manages TLS and ALPN. Use the supported configuration API of that library instead of trying to manipulate internal sockets. The direct `SSLSocket` pattern fits when **the application itself owns the TLS connection**.

**Secure configuration:** `setEndpointIdentificationAlgorithm("HTTPS")` makes the TLS client check server identity under HTTPS rules; a proper trust manager is still required to verify the certificate chain. Do not use a trust-all manager in real applications just to make an ALPN example work.

## 7. Server configuration and priority order

On the server, configuring the ALPN list is similar but has an important difference: under SunJSSE's default algorithm, **the server's priority order determines the first protocol chosen from the intersection**.

The following example accepts **one connection**. It assumes `serverContext` has a key manager with a valid server certificate and `port` is configured:

```java
// SNIPPET: serverContext and port are provided by the application.
try (SSLServerSocket server = (SSLServerSocket)
        serverContext.getServerSocketFactory().createServerSocket(port);
     SSLSocket socket = (SSLSocket) server.accept()) {

    SSLParameters parameters = socket.getSSLParameters();
    parameters.setApplicationProtocols(
            new String[] {"h2", "http/1.1"});
    socket.setSSLParameters(parameters);

    socket.startHandshake();

    String selected = socket.getApplicationProtocol();
    if ("h2".equals(selected)) {
        // Serve HTTP/2 on this connection.
    } else if ("http/1.1".equals(selected)) {
        // Serve HTTP/1.1 on this connection.
    } else {
        throw new SSLHandshakeException(
                "No suitable application protocol");
    }
}
```

This is a **code snippet** without certificate setup, a server loop, or an HTTP implementation. It needs `SSLSocket`, `SSLServerSocket`, `SSLParameters`, and `SSLHandshakeException` imported from `javax.net.ssl`.

If the client advertises `["http/1.1", "h2"]` and the server configures `["h2", "http/1.1"]`, default SunJSSE may choose `h2` because `h2` is first in the server's list. If the server's list is `["http/1.1", "h2"]`, the default choice with the same client will be `http/1.1`.

**Do not treat setting the list as a guarantee of handshake success.** For a protocol to be selected, both ends must share a matching identifier, TLS must also agree on security parameters, certificates must be valid, and the provider must support ALPN. If there is no common protocol, exact behavior depends on the TLS/ALPN mechanism; SunJSSE typically terminates the handshake with a `no_application_protocol` alert. Do not conflate "no common protocol" with "one side intentionally not using ALPN".

## 8. Custom server ALPN selector

When the server must consider additional context (such as SNI, service routing, or actual HTTP/2 handling readiness), `SSLSocket` and `SSLEngine` provide:

- `setHandshakeApplicationProtocolSelector(BiFunction<SSLSocket, List<String>, String>)` for `SSLSocket`;
- a corresponding overload on `SSLEngine` for nonblocking TLS communication.

Selector pattern on a server `SSLSocket`, **registered before the handshake**:

```java
// SNIPPET: socket is a server-side SSLSocket,
// serverSupportsHttp2 is a boolean from actual configuration.
socket.setHandshakeApplicationProtocolSelector(
        (handshakingSocket, clientProtocols) -> {
            if (serverSupportsHttp2 && clientProtocols.contains("h2")) {
                return "h2";
            }
            if (clientProtocols.contains("http/1.1")) {
                return "http/1.1";
            }
            return null;
        });
```

This is a snippet; the variables must be supplied by the application. The `clientProtocols` parameter holds the ALPN identifiers **advertised by the peer**. When this selector is used, the callback decides the result and **overrides the default list rule** of `SSLParameters.setApplicationProtocols`.

Selector return values:

| Callback return | Meaning |
|---|---|
| A string present in the client's list (e.g. `"h2"`) | Proposes selecting that application protocol |
| `""` | Do not use an application protocol indicator for this handshake |
| `null` | Rejects all protocols offered by the peer; ALPN implementations typically raise an error and abort the handshake |
| A string never advertised by the client | Invalid under ALPN selection rules; may cause a handshake failure |

Do not use a callback merely to reorder a list when the default priority list already meets requirements. Customization adds complexity and must match the message format required by the chosen protocol.

**Distinguishing the two result-reading APIs:**

- `getHandshakeApplicationProtocol()` reads the protocol decided **while the handshake is in progress**; if undetermined it may return `null`.
- `getApplicationProtocol()` reads the most recently negotiated protocol **on the connection** and is typically used after `startHandshake()`.

Do not rely on `SSLSession.getProtocol()` to get `h2` or `http/1.1`: that method returns the **TLS version**, such as `TLSv1.3`. ALPN is a property of the connection and is retrieved from `SSLSocket` or `SSLEngine`.

## 9. Error cases and how to inspect them

| Symptom | Possible cause | How to handle |
|---|---|---|
| `getApplicationProtocols()` returns `[]` | ALPN not configured or empty array set | Set the list before handshake and apply it to the socket/engine |
| Called `parameters.setApplicationProtocols(...)` yet connection still offers no ALPN | Forgot `socket.setSSLParameters(parameters)` or applied too late | Fetch parameters from the right connection, modify, and apply before handshake |
| `getApplicationProtocol()` is `null` | Negotiation not yet finished/determined, or provider does not support the call | Check handshake timing; avoid reading right after initializing an engine |
| `getApplicationProtocol()` is `""` | No application protocol used for the connection | Explicitly define whether continuing with another protocol is permitted; do not assume `http/1.1` |
| `SSLHandshakeException` or `no_application_protocol` | No common protocol or selection policy rejected the offers | Compare both sides' lists, selector callback, and actual protocol support |
| `IllegalArgumentException` when setting list | Passed `null` array or `null`/`""` element | Pass a valid array; use `new String[0]` if you genuinely want no ALPN |
| `UnsupportedOperationException` | An SSL provider does not implement the corresponding ALPN API | Verify the deployed JSSE provider/JDK; do not assume all providers behave identically |
| TLS handshake succeeds but application misparses data | Selected `h2` in ALPN yet used an HTTP/1.1 parser or vice versa | Route to the handler matching the selected protocol |
| Certificate or hostname handshake failure | Misconfigured truststore, certificate, or hostname verification | Fix TLS authentication settings; ALPN does not replace identity checks |
| Put `"TLSv1.3"` in the ALPN list | Confused TLS version with application protocol | Use `setProtocols` for TLS and `setApplicationProtocols` for ALPN |

### Debugging at the right layer

During integration testing, check in order:

1. **Is TLS security right?** Confirm certificate/trust, hostname, enabled TLS versions, and appropriate cipher suites.
2. **Was it configured before the handshake?** Inspect `getSSLParameters().getApplicationProtocols()` on the **actual** socket/engine.
3. **Do both sides have intersecting ALPN identifiers?** For example, `"h2"` and `"http/1.1"` must match **exactly**.
4. **Is a protocol selector callback active?** If so, verify the callback's result and what the peer offered.
5. **What was actually selected after the handshake?** Call `getApplicationProtocol()`, log the result safely, and dispatch to the matching application handler.

When you need to inspect handshakes in a test environment, you can enable JSSE debugging tools, for example:

```bash
java -Djavax.net.debug=ssl,handshake AlpnParametersDemo
```

**Note:** Running `AlpnParametersDemo` from Section 5 **performs no handshake**, so it cannot produce a real ALPN negotiation trace. To see `ClientHello`, the ALPN extension, and the selection result, enable debug on an **application that actually performs a TLS connection**. Handshake logs may contain configuration details and server identities; collect/share them only within an appropriate scope.

## 10. Modern considerations when applying ALPN

**Advertise only application protocols that your program can actually handle.** If the application has no HTTP/2 handler, do not put `h2` just to "prefer a newer protocol." Successful negotiation forces both ends to speak that protocol.

**Do not treat ALPN as an encryption mechanism.** Data protection depends on the TLS handshake, identity verification, and cryptographic algorithms; ALPN only picks the application protocol. A secure TLS session can still negotiate `http/1.1`.

**TLS 1.2 and TLS 1.3 remain the common modern choices.** You do not need to re-enable legacy TLS versions to use ALPN. When restricting versions, check standards and system TLS policy instead of breaking secure provider defaults arbitrarily.

**Prefer framework APIs when the framework owns the connection.** In modern HTTP applications, the HTTP client/server library often controls ALPN itself. Modifying an `SSLSocket` the framework does not use has no effect; arbitrarily altering a framework's TLS parameters can also cause conflicts.

**Respect state and lifecycle.** Negotiation occurs during the handshake. Afterwards, `getApplicationProtocol()` reflects the protocol of that **specific connection**, not global config in `SSLParameters`; every connection must be checked individually.

**Keep provider compatibility in mind.** While APIs have been in the JDK since Java 9, ALPN implementation and detailed alert behavior depend on the SSL provider, security policy, and peer systems. Test interoperability against the actual JDK/TLS provider versions you deploy.

## 11. Self-check questions

1. **What is the difference between `setProtocols` and `setApplicationProtocols`?** The first configures TLS versions; the second configures application protocol identifiers for ALPN.
2. **Why might calling `setApplicationProtocols` on an `SSLParameters` object not be enough?** Because you must also call `SSLSocket.setSSLParameters` or `SSLEngine.setSSLParameters` to apply the configuration to the connection.
3. **Does the array `{"h2", "http/1.1"}` mean both will be used simultaneously?** No. It is a candidate list; if ALPN negotiation succeeds, **one** protocol is selected for the connection.
4. **The server sets `{"http/1.1", "h2"}` and the client offers `{"h2", "http/1.1"}`. What does default SunJSSE pick?** `http/1.1`, because it is the first common value in the server's priority order.
5. **What does `getApplicationProtocols()` return after configuration?** An array containing the **configured protocols**, not the negotiated result.
6. **After the handshake, which API tells you the selected protocol?** `SSLSocket.getApplicationProtocol()` or `SSLEngine.getApplicationProtocol()`.
7. **Does passing `null` or `{""}` to `setApplicationProtocols` disable ALPN?** No. Both are invalid inputs; to omit the ALPN list, pass an **empty array** `new String[0]`.
8. **Does configuring `h2` mean HTTP/2 works immediately?** No. The program still has to actually support HTTP/2 framing, streams, and rules.
9. **Why must you never disable certificate verification just to make ALPN work?** Because ALPN does not verify peer identity; disabling verification strips TLS of proper protection against spoofed servers.

## Official documentation

- [SSLParameters — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html)
- [SSLSocket — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html)
- [SSLEngine — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html)
- [SSLServerSocket — Java SE 26 API](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLServerSocket.html)
- [Java Secure Socket Extension (JSSE) Reference Guide — Oracle JDK 25](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html)
- [JEP 244 — TLS Application-Layer Protocol Negotiation Extension](https://openjdk.org/jeps/244)
- [RFC 7301 — TLS Application-Layer Protocol Negotiation](https://www.rfc-editor.org/rfc/rfc7301)