# Distinguishing ALPN from TLS Version Selection in Java 9+

## 1. Two distinct questions within one TLS handshake

When a client and server establish a TLS connection, they must agree on the **security protocol version** protecting the transport. For many services, they must also agree on the **application protocol** that will run *inside* that transport. These two decisions are related, yet they solve two different problems.

- **TLS version negotiation:** "Will the connection use `TLSv1.3` or `TLSv1.2` to protect the data?" This is a decision at the **TLS layer**.
- **ALPN (Application-Layer Protocol Negotiation):** "Once the TLS connection is established, will the two sides speak `h2` (HTTP/2) or `http/1.1`?" This is a decision about the **application-layer protocol running over TLS**.
- **Both can take place in the same TLS handshake.** ALPN is an extension of the TLS handshake; it is **not** a mechanism that replaces TLS version selection.
- Java 9 added ALPN APIs to JSSE under JEP 244. Those APIs remain supported in current JDKs. For learning and new implementations, examples use Java 17+ and focus on `TLSv1.3`, `TLSv1.2`, and actively used ALPN names such as `h2` and `http/1.1`.

Example of a valid outcome:

~~~text
Selected TLS version: TLSv1.3
ALPN application protocol: h2

=> HTTP/2 runs over a connection protected by TLS 1.3.
~~~

Another outcome that can also be valid (depending on policy, ciphers, and systems):

~~~text
Selected TLS version: TLSv1.2
ALPN application protocol: h2

=> HTTP/2 runs over TLS 1.2, provided HTTP/2/TLS constraints are met.
~~~

**Mistake to avoid from the outset:** `h2` is **not a TLS version**, and `TLSv1.3` is **not an HTTP version**.

## 2. Direct comparison table

| Criterion | TLS version selection | ALPN |
|---|---|---|
| Decision | **Security protocol** version. | **Application** protocol carried over the TLS channel. |
| Common values | `TLSv1.3`, `TLSv1.2`. | `h2`, `http/1.1`; other services have their own identifiers. |
| Purpose | Agree on handshake format, cryptographic algorithms/security model, and how data is protected. | Let client and server agree on the application protocol in the same handshake, avoiding an extra negotiation round trip after connecting. |
| Where configured in JSSE | `SSLParameters.setProtocols(String[])` or `SSLSocket/SSLEngine.setEnabledProtocols(String[])`. | `SSLParameters.setApplicationProtocols(String[])`. |
| Result after handshake | `SSLSession.getProtocol()`, e.g. `TLSv1.3`. | `SSLSocket.getApplicationProtocol()` or `SSLEngine.getApplicationProtocol()`, e.g. `h2`. |
| Mechanism in TLS 1.3 | Client sends `supported_versions`; server picks one valid version and returns it in `ServerHello`. | Client sends the ALPN list in `ClientHello`; server returns the chosen ALPN in `EncryptedExtensions`. |
| If no compatible choice exists | The TLS handshake cannot complete with the allowed versions/configuration. | If ALPN was sent and the server supports none of the offered identifiers, per RFC 7301 the server must report `no_application_protocol`; if ALPN was not used, the outcome depends on the application protocol. |
| Does it guarantee a secure connection? | Version selection is only part of it: certificates, hostname checks, cipher suites, trust policy... | **No.** ALPN does not authenticate the server or encrypt additional data itself. |

In JSSE, these settings can reside in the **same** `SSLParameters` object, yet they affect **two different fields**. Setting one field does not automatically configure the other.

## 3. Why Java 9 added ALPN, and what is still used?

ALPN was standardized in **RFC 7301** so a client can send the list of application protocols it can speak right inside `ClientHello`. The server selects one protocol that both support. ALPN is especially important for HTTP/2 over TLS because client and server must agree on `h2` before exchanging HTTP/2 frames.

**Java 9 / JEP 244** added methods to `javax.net.ssl.SSLParameters`, `SSLSocket`, and `SSLEngine`, including:

- `SSLParameters.setApplicationProtocols(String[])` and `getApplicationProtocols()`: configure/read the list of application identifiers, e.g. `{"h2", "http/1.1"}`.
- `SSLSocket.getApplicationProtocol()`, `SSLEngine.getApplicationProtocol()`: read the negotiated application on the connection.
- `getHandshakeApplicationProtocol()`: observe the ALPN result while a handshake is in progress.
- `setHandshakeApplicationProtocolSelector(...)`: customize server-side application selection when needed; this is not where TLS versions are selected.

These methods remain in the current Java SE API. **Do not confuse the Java 9 milestone for ALPN with a requirement for TLS 1.3**: TLS 1.3 was supported in JDKs after Java 9; ALPN can work with either TLS 1.2 or TLS 1.3 in suitable modern implementations.

Applications typically only need to set the ALPN list before the handshake and let JSSE run the negotiation. There is no need to craft `ClientHello` manually or write a TLS extension parser.

## 4. How do the two processes take place?

### 4.1. TLS 1.3 case

In TLS 1.3 (RFC 8446), the client can send both `supported_versions` and `application_layer_protocol_negotiation` inside `ClientHello`.

~~~text
CLIENT                                               SERVER
  |                                                     |
  | ClientHello                                         |
  |   supported_versions = [TLS 1.3, TLS 1.2]           |
  |   ALPN = [h2, http/1.1]                             |
  |---------------------------------------------------->|
  |                                                     |
  |                     ServerHello                     |
  |                       supported_versions = TLS 1.3  |
  |<----------------------------------------------------|
  |                                                     |
  |        {EncryptedExtensions: ALPN = h2}             |
  |<----------------------------------------------------|
  |                                                     |
  |      ... certificate / Finished / Finished ...      |
  |<===================================================>|
  |                                                     |
  | Application sends HTTP/2 frames over TLS 1.3 channel|
  |<===================================================>|
~~~

The `{...}` notation here indicates messages encrypted under the TLS 1.3 workflow; the diagram omits messages unrelated to the two concepts being studied.

Key points:

1. **TLS version** is chosen during security context setup, using `supported_versions` in TLS 1.3.
2. **ALPN** identifies the application, not the cryptographic keys. In TLS 1.3, the server puts the chosen ALPN into **`EncryptedExtensions`**.
3. ALPN does not carry `"TLSv1.3"` as an application choice. Likewise, `supported_versions` does not carry `h2` or `http/1.1`.

### 4.2. TLS 1.2 case

In TLS 1.2, the server can return the ALPN result in an extension inside **`ServerHello`** per RFC 7301. This **differs from where ALPN appears in TLS 1.3**. TLS 1.2 version selection uses the version-negotiation mechanism of that TLS generation.

What stays unchanged is the **meaning**:

~~~text
TLS version: TLSv1.2     <- security protocol
ALPN:        h2          <- application protocol
~~~

Do not treat the detail "ALPN is inside `ServerHello`" as a universal rule across all TLS versions: in TLS 1.3, the server message containing ALPN is `EncryptedExtensions`.

## 5. Two independent outcomes with compatibility constraints

Suppose a client permits `TLSv1.3` and `TLSv1.2` while proposing `h2` and `http/1.1`. If the server and security policy permit, possible outcome pairs include:

| Selected TLS | Selected ALPN | Meaning |
|---|---|---|
| `TLSv1.3` | `h2` | HTTP/2 running over TLS 1.3. |
| `TLSv1.3` | `http/1.1` | HTTP/1.1 running over TLS 1.3. |
| `TLSv1.2` | `h2` | HTTP/2 running over TLS 1.2 **when HTTP/2 TLS/cipher constraints are satisfied**. |
| `TLSv1.2` | `http/1.1` | HTTP/1.1 running over TLS 1.2. |

**Do not treat the table above as 4 options that are always available.** Both ends must have overlapping versions, matching application protocols, valid ciphers/algorithms, compatible deployment policies, and verified certificates.

Per **RFC 9113**, HTTP/2 over TLS requires at least TLS 1.2 and places restrictions on certain TLS 1.2 cipher suites. HTTP/2 over TLS **uses the ALPN identifier `h2`**. `h2c` is not an ALPN identifier used in HTTPS connections; do not put `h2c` in `setApplicationProtocols` to negotiate HTTP/2 over TLS.

**ALPN does not upgrade TLS 1.2 to TLS 1.3:** if policy allows only TLS 1.2, the server may select `h2` over TLS 1.2, but having `h2` does not turn it into TLS 1.3.

**TLS 1.3 does not force HTTP/2:** if the server only supports `http/1.1` and the client agrees, ALPN can still choose `http/1.1` inside a TLS 1.3 channel.

## 6. Java configuration with `SSLParameters`

### 6.1. Allowed TLS version list

~~~java
SSLParameters p = engine.getSSLParameters();
p.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
engine.setSSLParameters(p);
~~~

`SSLParameters.setProtocols(...)` **restricts the TLS versions eligible for negotiation**; it does not declare that `TLSv1.3` has been chosen. The actual result is only known **after the handshake**. `engine.getEnabledProtocols()` reads the currently enabled list, whereas `engine.getSupportedProtocols()` reads what the provider can support (which is not necessarily enabled or allowed by security policy).

### 6.2. Proposed ALPN list

~~~java
SSLParameters p = engine.getSSLParameters();
p.setApplicationProtocols(new String[] {"h2", "http/1.1"});
engine.setSSLParameters(p);
~~~

`setApplicationProtocols` configures **application identifiers**, not enabling/disabling TLS versions. The array is ordered by **priority**; the side selecting the application (typically the server) determines the appropriate match. The client proposing `h2` first does not guarantee the server will choose `h2` if the server has a different priority order or custom selection rule.

If the ALPN array is empty (`new String[0]`), the application protocol indication extension is not used. The method rejects a `null` argument or `null`/empty-string elements. ALPN names are **protocol identifiers** per registered conventions; `h2` and `http/1.1` are standard values, not arbitrary strings made up around TLS version numbers.

Both types of configuration can be applied to an `SSLEngine` or `SSLSocket` via `setSSLParameters(...)`. Apply them before starting the handshake. On the server side using ALPN lists, `SSLSocket`/`SSLEngine` also provide `setHandshakeApplicationProtocolSelector(...)` to customize selection.

### 6.3. Reading results after the handshake

| Value to read | Correct Java API | Illustrative value |
|---|---|---|
| **Negotiated TLS** version | `engine.getSession().getProtocol()` or `socket.getSession().getProtocol()` after handshake | `TLSv1.3` |
| **Negotiated ALPN** application protocol | `engine.getApplicationProtocol()` or `socket.getApplicationProtocol()` | `h2` |
| ALPN value during an active handshake | `getHandshakeApplicationProtocol()` | May not be ready at a given moment |

**Pay attention to `getApplicationProtocol()` return values:** `null` means whether an application protocol will be used is undetermined; `""` means no application protocol is used; a non-empty string is the chosen identifier. With a provider that does not implement this operation, `UnsupportedOperationException` may be thrown. Never treat `null`/`""` as `http/1.1` by default; the application protocol must be handled according to its rules.

`getHandshakeApplicationProtocol()` is only useful while a handshake is underway and can return `null` before the result is determined. In normal applications, calling `getApplicationProtocol()` after `startHandshake()` succeeds is sufficient.

## 7. Runnable Java 17+ example: configuring TLS and ALPN separately

The following self-contained example uses only JSSE built into the JDK, **makes no network access, and needs no certificates or server**. It creates an `SSLEngine`, configures the TLS version list and ALPN list separately, and demonstrates that **neither a TLS version nor an ALPN protocol has actually been negotiated yet because no handshake has occurred**.

Create file **`TlsAlpnDemo.java`**:

~~~java
import java.util.Arrays;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLEngine;
import javax.net.ssl.SSLParameters;

public class TlsAlpnDemo {
    public static void main(String[] args) throws Exception {
        SSLEngine engine = SSLContext.getDefault()
                .createSSLEngine("example.invalid", 443);
        engine.setUseClientMode(true);

        // Question 1: Which TLS security versions are allowed?
        SSLParameters p = engine.getSSLParameters();
        p.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});

        // Question 2: Which application protocols are offered via ALPN?
        p.setApplicationProtocols(new String[] {"h2", "http/1.1"});

        // Apply both configurations to the SSLEngine itself.
        engine.setSSLParameters(p);

        System.out.println("Allowed TLS versions: "
                + Arrays.toString(engine.getEnabledProtocols()));
        System.out.println("Offered ALPN protocols: "
                + Arrays.toString(
                        engine.getSSLParameters().getApplicationProtocols()));

        // Handshake has not run yet: negotiated outcomes cannot be read.
        String alpn = engine.getApplicationProtocol();
        System.out.println("ALPN before handshake: "
                + (alpn == null ? "undetermined"
                        : alpn.isEmpty() ? "none" : alpn));
        System.out.println("TLS negotiated: "
                + (engine.getHandshakeSession() == null
                        ? "not yet" : "handshake in progress"));
    }
}
~~~

Compile and run with a standard JDK 17+ supporting TLS 1.3/1.2:

~~~bash
javac TlsAlpnDemo.java
java TlsAlpnDemo
~~~

**Stdout verified with OpenJDK 24/SunJSSE:**

~~~text
Allowed TLS versions: [TLSv1.3, TLSv1.2]
Offered ALPN protocols: [h2, http/1.1]
ALPN before handshake: undetermined
TLS negotiated: not yet
~~~

This output clearly shows:

1. `[TLSv1.3, TLSv1.2]` is the **allowed** set, not yet a chosen version.
2. `[h2, http/1.1]` is the **offered** list, not yet a chosen ALPN.
3. `ALPN before handshake: undetermined` means there is not yet enough data to conclude an application protocol.
4. `TLS negotiated: not yet` means `SSLEngine` has not run a handshake round, so no TLS version result exists.

The example uses `example.invalid` purely as a *peer host* hint when creating the engine and opens no socket. It is a complete standalone program and does not verify negotiation results against a live server.

## 8. Reading both results together on a real TLS connection

When connecting to a real server with a valid certificate/truststore, an application can use `SSLSocket` and read **both results after the handshake completes**. The snippet below is **integration code** to place inside an appropriate method; there is no fixed stdout because outcomes depend on the server, certificates, and TLS policy.

~~~java
// Integration snippet: requires javax.net.ssl.* imports and suitable Java environment.
String host = "example.com";

try (SSLSocket socket = (SSLSocket) SSLContext.getDefault()
        .getSocketFactory().createSocket(host, 443)) {

    SSLParameters p = socket.getSSLParameters();
    p.setProtocols(new String[] {"TLSv1.3", "TLSv1.2"});
    p.setApplicationProtocols(new String[] {"h2", "http/1.1"});
    p.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(p);

    socket.startHandshake(); // Server and truststore decide success or failure.

    String selectedTls = socket.getSession().getProtocol();
    String selectedAlpn = socket.getApplicationProtocol();

    System.out.println("Negotiated TLS: " + selectedTls);
    System.out.println("Negotiated ALPN: "
            + (selectedAlpn == null ? "undetermined"
                : selectedAlpn.isEmpty() ? "(none)" : selectedAlpn));

    // Sending HTTP/1.1 or HTTP/2 must follow selectedAlpn.
}
~~~

`setEndpointIdentificationAlgorithm("HTTPS")` specifies host identity verification under HTTPS rules. This is part of connection security, **not an ALPN operation**. In real HTTPS applications, you should generally use `java.net.http.HttpClient` (Java 11+) or a trusted HTTP library so it manages HTTP framing, ALPN, and standard TLS verification for you. The `SSLSocket` snippet is for **observing both outcomes explicitly**.

If the server cannot agree on TLS versions/ciphers or its certificate is invalid, the handshake can throw `SSLHandshakeException` before results are read. If both sides use ALPN but **have no common application identifier**, `no_application_protocol` can fail the handshake. Do not fix ALPN issues by skipping certificate verification or enabling weak TLS versions.

## 9. Common implementation misconceptions

### Misconception 1: "`TLSv1.3` means HTTP/2"

**False.** TLS 1.3 protects the connection, whereas HTTP/2 is an application protocol. A TLS 1.3 connection can speak HTTP/1.1 if ALPN chooses `http/1.1`. ALPN does not alter the TLS version.

### Misconception 2: "`h2` means TLS 1.2"

**False.** `h2` is the ALPN name for HTTP/2 running over TLS. HTTP/2 can run over TLS 1.2 or TLS 1.3 if RFC 9113 requirements are satisfied. The `h2` identifier carries no TLS version information.

### Misconception 3: "`setApplicationProtocols(...)` enables TLS 1.3"

**False.** It only sets **application protocol** options. To adjust allowed TLS versions, use `setProtocols(...)` or `setEnabledProtocols(...)`.

### Misconception 4: "`setProtocols(...)` forces the server to run HTTP/2"

**False.** It only changes the TLS version set. To propose HTTP/2 via ALPN, configure `setApplicationProtocols(new String[] {"h2", "http/1.1"})` and ensure the server supports it.

### Misconception 5: "The configured list is the negotiated result"

**False.** `getEnabledProtocols()` and `getApplicationProtocols()` return **allowed/proposed** lists. Only `SSLSession.getProtocol()` and `getApplicationProtocol()` **after the handshake** reveal the actual result.

### Misconception 6: "ALPN is always in ServerHello"

**Incorrect for TLS 1.3.** Under RFC 7301 in the TLS 1.2 context, the server picks ALPN in `ServerHello`. In TLS 1.3, the ALPN result is in `EncryptedExtensions`. Do not diagnose a TLS 1.3 packet capture using TLS 1.2 layout assumptions.

### Misconception 7: "Client prioritizing `h2` first guarantees HTTP/2"

**False.** The server chooses a protocol from those supported by both sides according to its own policy/priorities. If there is no overlap while using ALPN, the handshake may end with `no_application_protocol`. If ALPN is not used, application rules dictate behavior, with no universal mapping to HTTP/1.1.

### Misconception 8: "ALPN makes a connection secure"

**False.** ALPN only picks the application protocol. Checking certificate chains, hostnames, allowed TLS versions/ciphers, and runtime policies remains necessary. Focus on configuring TLS 1.3; retain TLS 1.2 when genuinely needed for compatibility with a secure configuration. Do not rely on TLS 1.0/1.1 in new deployments.

### Misconception 9: "`getApplicationProtocol()` returning `null` means HTTP/1.1"

**False.** Per Javadoc, `null` means ALPN usage is undetermined; an empty string means no application protocol is used; only a non-empty string is a negotiated identifier. An application may define its own behavior when ALPN is absent according to its own standard, but it must not treat that as a value returned by ALPN.

## 10. Troubleshooting by the right layer

| Symptom | Check first | Do not do |
| --- | --- | --- |
| `SSLHandshakeException` due to no common TLS version/cipher | `getEnabledProtocols()` on both sides, JDK/OS policy, and cipher suites. | Add `h2` to ALPN to "fix the TLS version." |
| Handshake reports `no_application_protocol` | Client and server ALPN name sets (`h2`, `http/1.1`, etc.) and server selection order/logic. | Enable weaker TLS versions when the error is lack of a common application protocol. |
| Connection succeeds with `TLSv1.3` yet application uses HTTP/1.1 | Read `getApplicationProtocol()` and check HTTP/2 config on server, proxy, load balancer. | Assume TLS 1.3 automatically enables HTTP/2. |
| ALPN has no value before handshake | Have `startHandshake()` / `SSLEngine.wrap/unwrap` orchestration completed? | Use the configured list as if it were a selected result. |
| `h2` is selected yet HTTP/2 fails | Inspect framing/HTTP/2 preface, HTTP/2 TLS/cipher requirements, HTTP library. | Blame every HTTP/2 failure on TLS version negotiation. |
| Discrepancy when going through a reverse proxy | Check both TLS legs (client–proxy, proxy–backend); each leg can have its own TLS version and ALPN. | Assume ALPN on the client-facing connection always matches the backend. |

You can enable JSSE diagnostics during development:

~~~bash
java -Djavax.net.debug=ssl,handshake TlsAlpnDemo
~~~

**Note:** because `TlsAlpnDemo` performs no handshake, the debug flag above produces no real negotiation transcript. In a real application connecting to a server, handshake logs help inspect `supported_versions`, `application_layer_protocol_negotiation`, and related errors. TLS logs can contain sensitive details about connections and environments; enable them in a controlled manner during investigation.

## 11. Self-check questions

**Question 1.** Client proposes `TLSv1.3`, `TLSv1.2` and ALPN `h2`, `http/1.1`. Server selects `TLSv1.2` and `h2`. Is there a contradiction?

**Answer:** No. Those are two different decisions. This pair is valid if the HTTP/2 over TLS 1.2 deployment meets RFC 9113 requirements.

**Question 2.** You need the actual TLS version of a handshaken `SSLSocket`. Which method do you use?

**Answer:** `socket.getSession().getProtocol()`, such as `TLSv1.3`. Do not use `getApplicationProtocol()`.

**Question 3.** You need the connection's ALPN result. Which method do you use?

**Answer:** `socket.getApplicationProtocol()` or `engine.getApplicationProtocol()` after the handshake; you may receive `h2` or `http/1.1`.

**Question 4.** Are `SSLParameters.setProtocols(...)` and `setApplicationProtocols(...)` interchangeable?

**Answer:** No. The first selects the allowed **TLS version set**, while the second proposes **application protocols**.

**Question 5.** Why does RFC 7301 refer to ALPN in `ServerHello`, whereas TLS 1.3 places it in `EncryptedExtensions`?

**Answer:** Different handshake layouts. TLS 1.3 keeps only what is needed for cryptographic/version selection in `ServerHello` and moves other extensions like ALPN into encrypted `EncryptedExtensions`.

**Question 6.** Does ALPN replace hostname/certificate verification?

**Answer:** No. ALPN only agrees on an application name. Authentication and TLS cryptographic policy remain separate responsibilities.

## Applicable references

- [Java SE 26 — `SSLParameters`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): `setProtocols`, `setApplicationProtocols`, configuring on `SSLSocket`/`SSLEngine`.
- [Java SE 26 — `SSLEngine`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLEngine.html): `getApplicationProtocol`, `getHandshakeApplicationProtocol`, handshake configuration.
- [Java SE 26 — `SSLSocket`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): `startHandshake`, reading negotiated ALPN.
- [Java SE 26 — `SSLSession`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSession.html): `getProtocol()` returning the TLS/DTLS version used for the session.
- [Java SE 26 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/26/security/java-secure-socket-extension-jsse-reference-guide.html): setting up ALPN and outcomes with real TLS.
- [JEP 244 — TLS Application-Layer Protocol Negotiation Extension](https://openjdk.org/jeps/244): addition of ALPN in Java 9 and JSSE APIs.
- [RFC 7301 — TLS ALPN](https://www.rfc-editor.org/rfc/rfc7301): ALPN names, offer/select flow, and `no_application_protocol` error.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): `supported_versions`, `EncryptedExtensions`, and ALPN placement in TLS 1.3.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): `h2` ALPN identifier and HTTP/2's TLS constraints.

**Keep both post-handshake results straight:** `SSLSession.getProtocol()` answers **"Which TLS version?"**; `getApplicationProtocol()` answers **"Which application runs over TLS?"**. The two selections work together for the connection to function, but neither replaces the other.