# Testing TLS Handshake Failures and Remote Identity Verification in Java

**Context:** Java 9 introduced ALPN support in JSSE; this lesson uses Java 17+ and the TLS/ALPN APIs remain supported on current JDKs. It focuses on **testing TLS handshake failures** and **verifying exact server/remote identity**, including when ALPN negotiation is involved. Examples run locally without Internet services or dependencies outside the JDK.

> **Security principle:** A TLS connection should be accepted by an application only when all applicable conditions hold: the TLS version is negotiated per policy, the certificate chain is trusted, the identity in the certificate matches the **intended target hostname**, and the post-ALPN application protocol matches. **ALPN does not authenticate the server**; a handshake that succeeds while skipping hostname verification remains vulnerable to impersonation attacks.

## 1. Distinguishing four verification layers

| Mechanism | Question it answers | Related Java APIs/objects |
| --- | --- | --- |
| **TLS handshake** | Can both ends agree on a secure TLS version, algorithm suite, and session keys? | `SSLContext`, `SSLSocket.startHandshake()`, `SSLEngine`, `SSLSession` |
| **Trust / certificate path check** | Does the peer certificate chain to a trusted anchor and satisfy policy, usage, validity, etc.? | `TrustManagerFactory`, `X509TrustManager`/`X509ExtendedTrustManager`, `KeyStore` |
| **Endpoint identity / hostname verification** | Does the validated certificate genuinely represent `api.example.com` (or the target IP) the application intends to call? | `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")`, checking DNS/IP in SAN |
| **ALPN** | Over the TLS channel, which application protocol will both sides speak: e.g., `h2` or `http/1.1`? | `SSLParameters.setApplicationProtocols(...)`, `SSLSocket.getApplicationProtocol()`, server-side selector |

These layers are independent in purpose:

- Having the server certificate in a truststore **is not enough** if the client targets the wrong hostname.
- A matching hostname **is not enough** if the certificate is untrusted or expired.
- ALPN selecting `h2` **is not enough** if peer identity is wrong; nor does ALPN **implement HTTP/2** for the application.
- An encrypted channel **does not itself prove** the server is the intended destination.
- HTTP statuses like `200` or `500` appear **after** the TLS channel and HTTP exchange exist; they do not substitute for handshake checks.

## 2. Handshake flow and potential failure points

```text
Client wants to connect to https://service.example.com
    |
    | Establish TCP connection / initiate TLS
    v
ClientHello: TLS versions, cipher suites, SNI, ALPN offered
    |
    v
ServerHello: select TLS version and matching parameters
    |
    | Server sends certificate chain, proves private key possession
    v
Client checks certificate chain / trust anchor / validity / usage
    |
    | Verify certificate SAN matches service.example.com
    v
Complete TLS handshake, establish session keys
    |
    | Confirm negotiated ALPN meets application requirements
    v
Only now send application data over the accepted TLS channel
```

This is a **conceptual diagram**, not depicting the exact message order of every TLS 1.3/TLS 1.2 handshake. On TLS 1.3, certificates and ALPN info are exchanged under TLS 1.3 mechanics; certificate verification also occurs during the handshake. If the client does not trust the certificate, cannot verify the hostname, or cannot negotiate required parameters, the application must **fail closed**: send no business data over that connection.

### Distinguishing SNI, SAN, hostname verification, and ALPN

- **SNI — Server Name Indication:** the client states the intended server name during the handshake so the server can select the right certificate/virtual host. **Sending SNI is not identity verification**.
- **SAN — Subject Alternative Name:** DNS names or IP addresses the certificate is authorized to represent. Modern certificates should rely on proper SANs; do not design systems around the `CN` field alone.
- **Hostname verification:** the client compares the hostname/IP **it intends to reach** against identities declared in the trusted certificate. A DNS SAN like `localhost` is **not** equivalent to IP SAN `127.0.0.1`.
- **ALPN — Application-Layer Protocol Negotiation:** the client provides a list of application protocols; the server chooses a compatible one. It does not replace certificate validation and does not guarantee application data actually conforms to the chosen protocol.

## 3. Current JSSE APIs to know

| API | Role in this lesson |
| --- | --- |
| `SSLContext.getInstance("TLS")` | Creates a TLS context from the active provider; `init(...)` with key/trust managers per role. |
| `KeyManagerFactory` | Server retrieves certificate chain and private key from keystore to present identity. Also used for client certs in mutual TLS. |
| `TrustManagerFactory` | Builds a trust manager from a truststore to verify peer certificates. |
| `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` | **Enables identity checking at handshake time** when the application manages raw `SSLSocket`/`SSLEngine` directly. |
| `SSLParameters.setApplicationProtocols(...)` | Declares application protocols desired/permitted for ALPN negotiation. |
| `SSLSocket.startHandshake()` | Explicitly executes the handshake, surfacing errors before sending application data. |
| `SSLSocket.getApplicationProtocol()` | Reads negotiated ALPN post-handshake: non-empty name if negotiated; `""` if ALPN unused; `null` if undetermined. |
| `SSLSocket.setHandshakeApplicationProtocolSelector(...)` | Server-side controlled ALPN selection; can reject if peer offers are unsuitable. |
| `SSLSession.getProtocol()`, `getCipherSuite()` | Inspects actual negotiated TLS version and cipher suite **after a successful handshake**. |
| `SSLSession.getPeerCertificates()` | Retrieves the peer certificate chain of an authenticated session; does not replace trust and hostname logic. |

### Why must hostname verification be enabled on raw sockets?

When using `SSLSocket`/`SSLEngine` directly, **JSSE does not automatically match the hostname against the certificate** unless endpoint identification is configured. Therefore, on the **client side**, set it before the handshake:

```java
SSLParameters params = socket.getSSLParameters();
params.setEndpointIdentificationAlgorithm("HTTPS");
params.setApplicationProtocols(new String[] {"h2", "http/1.1"});
socket.setSSLParameters(params);
socket.startHandshake();
```

This is an **illustrative snippet**, assuming `socket` is a valid client `SSLSocket` pointing to the actual hostname the app intends to call. The ALPN list above is accurate only if the real application can implement the selected protocol.

With `java.net.http.HttpClient` and standard HTTPS clients, prefer the library's **default verification mechanisms**, keep standard trust managers intact, and avoid overrides that disable hostname/certificate checking. `HttpClient` manages ALPN internally when using HTTP/2; manually setting `SSLParameters.setApplicationProtocols` through its builder may be ignored because the protocol list is governed internally by the client. If managing `SSLEngine` yourself, apply endpoint identification before the handshake and drive the engine state machine properly.

## 4. Designing tests: passing cases and errors that must be rejected

A reliable test suite needs at least one **positive case** and multiple **negative cases**. If only successful HTTPS runs are tested, you cannot know whether the application actually enforces identity checks.

| Scenario | Trust | Target name | ALPN | Expected outcome |
| --- | --- | --- | --- | --- |
| Certificate trusted and `DNS:localhost` matches | Valid | `localhost` | Common `demo/1` | Handshake succeeds, ALPN `demo/1` |
| Self-signed cert absent from truststore | **Invalid** | `localhost` | Overlap | **TLS rejected** |
| Trusted cert having only `DNS:localhost` | Valid | **`127.0.0.1`** (no IP SAN) | Overlap | **TLS rejected** |
| Both sides have no common ALPN and server **requires** ALPN | Valid | `localhost` | **No overlap** | **TLS rejected** |
| Expired or not-yet-valid certificate | **Invalid** per cert policy | Valid | Overlap | **TLS rejected** |
| No compatible TLS version/cipher | Potentially valid | Valid | Not reached | **Handshake rejected** |
| Server requires mTLS yet client lacks valid cert | Insufficient client auth | Valid | Potentially valid | **Handshake rejected** |

**Note on ALPN:** When there is no common protocol, not every configuration fails the handshake automatically. Some connections can complete TLS with `getApplicationProtocol()` returning `""`. If an application **mandates** ALPN (e.g., a protocol that only works when both sides pick an identifier), an explicit policy is required: either the server selector rejects or the client rejects connections lacking a valid ALPN result. The hands-on example below intentionally uses a server selector to reject.

When writing assertions for negative cases, verify that **the client has no accepted TLS session to transmit application data**. You may observe `SSLHandshakeException`, other `SSLException`s, or I/O errors depending on which side sends an alert/closes the socket first; do not tie tests to one provider's exact error message string.

## 5. Standalone lab: creating certificate and truststore with JDK only

**Requirements:** JDK 17+ with `java`, `javac`, `keytool`. Run in an empty practice directory. The lab listens only on `127.0.0.1` and needs no Internet access.

First, generate a **self-signed test certificate** whose SAN contains **only** `DNS:localhost`. `changeit` is a local lab keystore password, **never for production use**.

```bash
keytool -genkeypair -noprompt -alias localhost -keyalg RSA -keysize 2048 -sigalg SHA256withRSA -validity 7 -keystore server.p12 -storetype PKCS12 -storepass changeit -keypass changeit -dname "CN=localhost,OU=Lab,O=Example,C=US" -ext "SAN=dns:localhost"
```

Export the public certificate, then import it as a trust anchor **for the lab client only**:

```bash
keytool -exportcert -rfc -alias localhost -keystore server.p12 -storepass changeit -file server.crt
keytool -importcert -noprompt -alias localhost -file server.crt -keystore client-trust.p12 -storetype PKCS12 -storepass changeit
```

After these commands:

- `server.p12`: holds the lab server's private key and certificate.
- `server.crt`: public certificate, **containing no private key**.
- `client-trust.p12`: lab truststore holding the server certificate so the client **explicitly trusts it**.
- `SSLContext.getDefault()`: in a standard JDK environment, **does not** trust this newly created self-signed certificate because it is absent from the default truststore. This is what we will test.
- `DNS:localhost` matches hostname `localhost`; there is no `IP:127.0.0.1` SAN, so identity verification against the IP address will fail.

Generating a self-signed cert via `keytool` only **simulates** trust anchors and test cases. In production systems, use certificates issued by a managed PKI with proper trust, rotation, and revocation policies.

## 6. Complete Java example: one passing handshake and three failing handshakes

Save into `TlsHandshakeLab.java` **in the same directory** as the two `.p12` files. The program runs a loopback TLS server on an ephemeral port, tries four clients sequentially, and prints results. No real application data is exchanged; ALPN names `demo/1` and `demo/2` serve only as lab labels without assuming HTTP/2 implementation.

```java
import java.io.*;
import java.net.*;
import java.nio.file.*;
import java.security.*;
import java.util.concurrent.*;
import javax.net.ssl.*;

public class TlsHandshakeLab {
    static final char[] PW = "changeit".toCharArray();
    static SSLContext server;

    static SSLContext ctx(String path, boolean serverSide) throws Exception {
        KeyStore ks = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(Path.of(path))) {
            ks.load(in, PW);
        }

        SSLContext x = SSLContext.getInstance("TLS");
        if (serverSide) {
            KeyManagerFactory f = KeyManagerFactory.getInstance(
                    KeyManagerFactory.getDefaultAlgorithm());
            f.init(ks, PW);
            x.init(f.getKeyManagers(), null, null);
        } else {
            TrustManagerFactory f = TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
            f.init(ks);
            x.init(null, f.getTrustManagers(), null);
        }
        return x;
    }

    static void check(String label, SSLContext clientCtx, String host,
                      String offered, boolean expected) throws Exception {
        try (SSLServerSocket listener = (SSLServerSocket) server
                .getServerSocketFactory().createServerSocket(
                        0, 1, InetAddress.getByName("127.0.0.1"))) {
            listener.setSoTimeout(5000);
            ExecutorService ex = Executors.newSingleThreadExecutor();
            try {
                Future<String> response = ex.submit(() -> {
                    try (SSLSocket peer = (SSLSocket) listener.accept()) {
                        peer.setSoTimeout(5000);
                        SSLParameters p = peer.getSSLParameters();
                        p.setApplicationProtocols(new String[]{"demo/1"});
                        peer.setSSLParameters(p);
                        peer.setHandshakeApplicationProtocolSelector(
                                (s, offers) ->
                                        offers.contains("demo/1") ? "demo/1" : null);
                        peer.startHandshake();
                        return peer.getApplicationProtocol();
                    } catch (IOException e) {
                        // When client rejects TLS, server may also observe socket abort.
                        return "TLS_REJECTED";
                    }
                });

                boolean ok = false;
                String alpn = "";
                try (Socket tcp = new Socket("127.0.0.1", listener.getLocalPort());
                     SSLSocket c = (SSLSocket) clientCtx.getSocketFactory()
                             .createSocket(tcp, host, listener.getLocalPort(), true)) {
                    c.setSoTimeout(5000);
                    SSLParameters p = c.getSSLParameters();
                    p.setEndpointIdentificationAlgorithm("HTTPS");
                    p.setApplicationProtocols(new String[]{offered});
                    c.setSSLParameters(p);
                    c.startHandshake();  // Exercise trust, identity, TLS, ALPN.
                    ok = true;
                    alpn = c.getApplicationProtocol();
                } catch (SSLException e) {
                    ok = false;
                }

                String serverResult = response.get(10, TimeUnit.SECONDS);
                if (ok != expected ||
                        ok && (!"demo/1".equals(alpn) ||
                               !"demo/1".equals(serverResult))) {
                    throw new AssertionError(label + ": ok=" + ok
                            + ", alpn=" + alpn + ", server=" + serverResult);
                }
                System.out.println(label + ": " +
                        (ok ? "OK (ALPN=" + alpn + ")" : "TLS_REJECTED"));
            } finally {
                ex.shutdownNow();
            }
        }
    }

    public static void main(String[] args) throws Exception {
        server = ctx("server.p12", true);
        SSLContext trusted = ctx("client-trust.p12", false);

        check("trusted-name", trusted, "localhost", "demo/1", true);
        check("untrusted-cert", SSLContext.getDefault(), "localhost", "demo/1", false);
        check("wrong-hostname", trusted, "127.0.0.1", "demo/1", false);
        check("alpn-no-overlap", trusted, "localhost", "demo/2", false);
    }
}
```

Compile and run:

```bash
javac --release 17 TlsHandshakeLab.java
java TlsHandshakeLab
```

**Stdout when run with JDK 24 and the certificates generated in Section 5:**

```text
trusted-name: OK (ALPN=demo/1)
untrusted-cert: TLS_REJECTED
wrong-hostname: TLS_REJECTED
alpn-no-overlap: TLS_REJECTED
```

### Reading each result

1. **`trusted-name`**: The client loads the lab truststore, receives certificate `DNS:localhost`, requests HTTPS endpoint verification, and offers `demo/1` in ALPN. The server accepts that label; only this case passes every check.
2. **`untrusted-cert`**: The client uses the JDK default trust configuration, which lacks the newly generated certificate in its trust anchors. Even with matching hostname and potential ALPN match, the certificate path is untrusted so the handshake is rejected.
3. **`wrong-hostname`**: The client still uses the **exact lab truststore**, so the certificate **is trusted**. However, the client specifies target identity IP `127.0.0.1` while the SAN only contains `DNS:localhost`; `setEndpointIdentificationAlgorithm("HTTPS")` fails the handshake. This is an essential test to catch apps that check trust while skipping hostname checks.
4. **`alpn-no-overlap`**: Trust and hostname both match, yet the client offers only `demo/2`. The server selector accepts only `demo/1`; finding no suitable protocol, it returns `null`, causing JSSE in the lab to reject the handshake via ALPN.

Two details of the program to understand:

- `new Socket("127.0.0.1", port)` only makes the physical connection to the local server; the `host` argument passed to `SSLSocketFactory.createSocket(tcp, host, port, true)` is the **identity the client intentionally asks to verify**. In production, this value must come from the trusted target hostname in config/URL, never from peer-supplied input.
- The program catches `IOException` on the server side because when the client rejects a handshake, Windows can report a socket abort instead of an `SSLHandshakeException`. The client classifies `SSLException`s in the test; **never** catch and ignore this error to continue sending data in production code.

**Testing scope:** The lab program uses a self-signed server certificate intentionally imported into a truststore to construct exact trust/hostname scenarios. It does not test public CA certificates, OCSP/CRL, or mutual TLS. The output above reflects the tested JDK/provider configuration; other providers may surface different exceptions or messages, while **security expectations** remain identical.

## 7. Advanced negative testing

### 7.1 Wrong-identity certificate

Create a certificate whose SAN contains only `DNS:another.local` yet connect to `localhost` with a test client enabling endpoint identification. The right outcome is **rejection**, even if the certificate was placed in the truststore.

If the app still accepts it, check whether a trust-all manager is active or `HTTPS` endpoint identification was disabled. **Never fix a hostname error by turning off hostname verification**. The right fix is issuing a certificate with the proper SAN and connecting using the intended hostname.

### 7.2 Expired certificate, wrong purpose, broken chain

Test sequentially with an expired/not-yet-valid certificate, missing intermediate CA, certificate disallowed for server authentication, or an algorithm blocked by JDK policy. Certificate validation must reject whenever policy conditions fail. Do not fix by importing random peer certs into the truststore; resolve the chain/CA/certificate and real trust properly.

**Do not assume revocation is always checked.** OCSP/CRL checks depend on provider config, PKIX/revocation policy, and environment. If business logic requires revocation checking, configure and separately test scenarios where OCSP/CRL servers are unreachable.

### 7.3 Incompatible TLS version/cipher

If the server accepts only TLS 1.3 while the client attempts only TLS 1.2, no version overlaps and the handshake must fail. For modern systems, prefer TLS 1.3 and allow TLS 1.2 only when compatibility is truly needed using currently accepted cipher suites. Never re-enable SSLv3 or TLS 1.0/1.1 just to "make tests green."

In an **isolated test**, you can force a mismatch (snippet is not standalone; assumes two `SSLSocket`s already created):

```java
serverSideSocket.setEnabledProtocols(new String[]{"TLSv1.3"});
clientSideSocket.setEnabledProtocols(new String[]{"TLSv1.2"});
```

Apply settings **before the handshake**; lists must be supported by the runtime/provider. If inspecting cipher suite names, check `getSupportedCipherSuites()` and runtime policy before specifying, avoiding hardcoded suites disallowed by the environment.

### 7.4 ALPN mismatch

With ALPN, test **two distinct policy styles**:

- **Mandatory ALPN:** when the server supports only fixed application protocols, choose a selector that rejects if the client fails to offer them. This is the case verified by the lab.
- **Optional ALPN:** if no protocol ID is negotiated, the handshake can succeed with an empty result. The app must reject or apply an **explicitly designed** fallback, never silently assuming `""` means `http/1.1` or `h2`.

The `getApplicationProtocol()` value **does not verify** certificates and does not ensure the matching application codec is actually installed.

### 7.5 Mutual TLS (mTLS)

In mTLS, **both sides** verify each other's certificates. The server needs trust material for client certificates and must enable client auth, e.g., via `SSLParameters.setNeedClientAuth(true)` or `SSLServerSocket.setNeedClientAuth(true)` **before the handshake**. Test clients without certificates, expired/untrusted certificates, and certificates revoked per policy.

Even after a client certificate passes TLS acceptance, the application still needs **authorization** based on verified identity/attributes; "client holds a valid cert" does not mean "client may invoke every API."

## 8. Diagnosing handshake failures on the JDK

Typical errors:

| Symptom | Common explanation | Investigation step |
| --- | --- | --- |
| `SSLHandshakeException`, cause contains `PKIX path building failed` | Client could not build a trust path to a CA/trust anchor | Inspect truststore, certificate chain, and CA; do not write trust-all |
| Message like `No subject alternative names matching ...` | DNS/IP SAN does not match expected hostname | Check SANs and connection target address |
| `handshake_failure` / `protocol_version` | Both sides disagree on TLS version/cipher or hit another policy rejection | Inspect supported/enabled versions and policies on both sides |
| `no_application_protocol` | Failed to negotiate ALPN when server required it | Check offered list, selector, and real application protocol |
| `bad_certificate` / `certificate_unknown` | Certificate rejected by peer or local policy | Check chain, usage, expiry, mTLS settings |
| `SSLPeerUnverifiedException` when reading peer cert | Suitable peer identity not established for session | Check handshake and peer authentication |
| `SocketException: connection reset/aborted` | Peer closed connection during/around handshake | Correlate logs on **both sides** to find earlier alert/cause |

**Do not treat the table as a strict one-to-one mapping:** a single root cause can surface different exception types across stages and providers. In tests, assert "connection must be rejected" alongside the test configuration conditions, rather than asserting only a substring of an error message.

Enable JSSE debug in a **controlled test environment**:

```bash
java -Djavax.net.debug=ssl,handshake,trustmanager TlsHandshakeLab
```

This log is typically verbose and varies by provider/JDK. It may contain hostnames, identities, certificates, connection details, and sensitive data; **never enable broadly in production or share raw logs**. Avoid `all`, `data`, `plaintext`, or `packet` unless truly necessary, as they increase exposed data. When investigating, examine ClientHello/ServerHello, peer certificates, and trust decisions; debug output has no stable structure for application parsers to rely on.

A short investigation checklist:

1. Record the **intended target hostname/IP**, not just socket address; verify SNI and SANs match.
2. Check the active truststore/client `SSLContext`; distinguish trust errors from identity errors.
3. Log TLS version and `getApplicationProtocol()` **only after handshake success**; for failed handshakes use client/server traces.
4. Check ALPN requirements; if no suitable value exists, should the app accept fallback or reject?
5. Avoid infinite retries on certificate errors or falling back to weaker protocols/ciphers; fix the config or certificate.

## 9. Writing tests without creating false confidence

TLS tests often "pass" falsely when mocks strip out security checks. For meaningful tests:

- Use a **real local TLS server** and **real trust manager** when verifying certificate validation. Mocking `SSLSocket.startHandshake()` only proves code called the API, not peer verification.
- Include a **trusted certificate + matching hostname** case as a baseline. If every case fails because of a missing file or closed port, negative tests can give false greens.
- For negative cases, confirm the server **actually listened and presented the expected certificate**; verify the specific failure condition rather than accepting any random `IOException`.
- Keep cases isolated: create fresh contexts/connections, use scoped truststores/test certificates, and test hostname mismatch **after** proving trusted-name succeeds.
- Check ALPN on **both client and server** when relevant, rather than concluding solely from the client's offered list.
- Do not test by mutating global `HostnameVerifier`, global truststore, or disabling verification just to "get connected"; that can silently weaken other tests.
- In CI, avoid public Internet dependencies: flaky networks, CA rotations, and proxies cause random test failures. The loopback lab pattern keeps failures reproducible and depends only on the JDK.
- The lab does not measure performance, session resumption, certificate revocation, or application-protocol correctness; add separate integration tests if business logic needs them.

### Security mistakes to avoid

1. **Trust-all `X509TrustManager`:** accepts any certificate, nullifying peer authentication.
2. **Disabling hostname verification:** a certificate trusted for host A could be wrongly accepted when reaching host B.
3. **Thinking SNI replaces verification:** SNI only helps the server pick a certificate, not prove it belongs to the intended server.
4. **Thinking ALPN replaces certificate validation:** it only selects an application codec, not identity.
5. **Catching a handshake error yet continuing to send requests:** you must stop using the failed socket/connection; never silently "fall back" to plain HTTP or weak TLS.
6. **Importing unknown certs indiscriminately into the main truststore:** overly widens trust anchors; for labs, create isolated truststores.
7. **Coupling test assertions to one exception message:** brittle when JDK or OS wording changes.

## 10. Self-check questions

1. Why does a certificate already present in the truststore still fail the handshake when calling `127.0.0.1` if the certificate declares only `DNS:localhost`?
2. With a handwritten `SSLSocket`, which statement makes JSSE verify hostname during the handshake? Why is merely calling `startHandshake()` insufficient?
3. The client sends ALPN `["h2", "http/1.1"]` while the server allows only `http/1.1`. What can the ALPN outcome be, and who must implement the selected protocol?
4. Why can a TLS connection succeed while `getApplicationProtocol()` still returns `""`?
5. What is the difference between the `untrusted-cert` and `wrong-hostname` tests in the lab?
6. An mTLS server successfully verifies the client certificate. May the application skip user/role authorization?

**Answer guidance:** Trust path and SAN identity are two distinct checks; with raw JSSE use `setEndpointIdentificationAlgorithm("HTTPS")`; ALPN negotiates application protocol names and may go unused; mTLS authentication does not replace authorization. Accept a peer only when all security conditions appropriate to the application are met.

## Maintained official documentation

- [Java SE 26 — `SSLParameters`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLParameters.html): endpoint identification, ALPN, TLS parameters.
- [Java SE 26 — `SSLSocket`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLSocket.html): `startHandshake`, `getApplicationProtocol`, server ALPN selector (added in Java 9).
- [Java SE 26 — `SSLHandshakeException`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/javax/net/ssl/SSLHandshakeException.html): exception when both ends fail to negotiate security.
- [Java SE 26 — `java.net.http.HttpClient`](https://docs.oracle.com/en/java/javase/26/docs/api/java.net.http/java/net/http/HttpClient.html): high-level HTTPS client with implementation-managed TLS/ALPN.
- [Oracle JSSE Reference Guide (JDK 25)](https://docs.oracle.com/en/java/javase/25/security/java-secure-socket-extension-jsse-reference-guide.html): hostname verification on raw `SSLSocket`/`SSLEngine` and debugging.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446) and [RFC 7301 — ALPN](https://www.rfc-editor.org/rfc/rfc7301).

**Remember:** A passing test only proves the positive connection case; to guarantee **remote identity verification**, include negative tests for untrusted certificates and mismatched hostnames. ALPN is an application compatibility condition, never a substitute for trust or endpoint identity.