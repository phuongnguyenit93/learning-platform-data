# OCSP Stapling and Certificate Revocation Information in TLS/Java

## 1. Problem: a certificate within its validity period can still be revoked

In TLS, the client uses X.509 certificates to verify server identity (and may verify the client when mutual TLS is used). Building a trusted path to a CA and checking signatures, hostname, intended usage, and the `notBefore/notAfter` interval are essential steps, yet they **do not completely answer whether the CA has revoked the certificate before its expiration date**.

For example, a website's private key is compromised today while its certificate remains valid for several more weeks. The CA can mark the certificate as **revoked** so status-checking parties reject it early. A CA may also revoke a certificate due to misissuance, changed details, or other administrative reasons.

Three concepts to distinguish immediately:

- **Certificate expiry:** the certificate expires per `notAfter`, typically determined directly from the certificate.
- **Certificate revocation:** the CA or an authorized source announces that a certificate is no longer accepted before expiry; requires status data from a trusted source.
- **OCSP stapling:** a mechanism where **the server attaches a signed OCSP response** in the TLS handshake, giving the client revocation information without usually having to query the CA's OCSP responder itself.

OCSP stands for **Online Certificate Status Protocol**; "stapling" is not a new cryptographic algorithm and does not replace certificate chain checks. Most mechanism details belong to RFC 6960; current TLS 1.3 is specified by **RFC 9846 (July 2026)**.

This lesson belongs to the **TLS and ALPN** group, though OCSP stapling and ALPN solve **two independent questions**: OCSP supports certificate status checking, whereas ALPN negotiates the application protocol over TLS such as `h2` or `http/1.1`. Enabling ALPN does not automatically enable revocation checking.

## 2. Three sources of status information to know

| Checking method | Who fetches the info? | Data received | Strengths | Limitations |
| --- | --- | --- | --- | --- |
| **CRL (Certificate Revocation List)** | Client or PKI system | List of revoked certificates signed by an authoritative source | Can be cached/distributed centrally; suits internal environments | List can grow large; update interval governs detection latency |
| **Client-driven OCSP** | Client directly queries the OCSP responder | Status response for a specific certificate | Compact, directly from an authorized responder | Adds network requests/latency; can expose client lookup activity to the responder |
| **OCSP stapling** | TLS server fetches and caches the response, then sends it during the handshake | Pre-signed OCSP response, typically for the server's certificate | Reduces per-client queries, lowers responder load, improves privacy over direct queries | Depends on the server supplying a fresh response and the client actually checking it |

CRL and OCSP are **data sources** for revocation checking; stapling is a **transport method for delivering an OCSP response inside TLS**. It does not alter the status value supplied by the CA/responder.

A real verification path can combine sources. When no stapled response is present, a PKIX library may, depending on configuration, try direct OCSP, CRL, or fail the handshake. You must not assume every TLS client always performs this step.

**Short-lived certificates** are also a strategy to shrink the window during which a compromised key remains usable. They do not render OCSP stapling "useless" in every system, nor do they replace organization-specific revocation requirements.

## 3. What does an OCSP responder return?

An OCSP request identifies the certificate to check using information about the issuing CA and the serial number, rather than sending passwords or private keys. The responder address is commonly published by the CA in the certificate's **Authority Information Access (AIA)** extension, or configured via PKI policy.

Under RFC 6960, each `SingleResponse` includes the certificate identifier, status, and meaningful timestamps:

| Field/status | Core meaning | Proper conclusion |
| --- | --- | --- |
| `good` | Responder asserts the certificate is not known to be revoked at the time the status is known | **No revocation reported**; not sufficient alone to declare the certificate valid in all respects |
| `revoked` | Revoked; may include `revocationTime` and `revocationReason` | Must reject the certificate when policy requires valid status |
| `unknown` | Responder lacks sufficiently reliable information about that certificate | Must not be treated as `good` |
| `thisUpdate` | Time at which the status is known to be accurate | Verify the response does not contain stale info |
| `nextUpdate` (optional) | Time at or before which newer status information is expected | Check whether the response remains within policy freshness bounds |
| `producedAt` | Time the responder signed/generated the response | Must be evaluated alongside validity times, signature, and policy |

**Two distinct result layers:** the outer OCSP protocol response may report processing success or error (e.g., responder unavailable), whereas only a successful response contains `SingleResponse.certStatus = good/revoked/unknown`. Thus **"OCSP response status: successful" does not mean "Cert Status: good"**.

A stapled DER/ASN.1 response must be verified for: signature, queried certificate, signing authority of the CA or delegated responder, timestamps/freshness, and PKIX rules. A byte sequence that "looks like OCSP" is not enough proof. A delegated OCSP responder's certificate must carry proper authority and key usage under the PKI structure.

Exact nuance: RFC 6960 notes that `good` indicates at minimum that the queried serial number is not on the revocation list at the status time; this value alone **does not guarantee the certificate was ever issued**. The client must still validate the certificate chain to a trust anchor, signatures, validity period, hostname, key usage/extended key usage, and applicable policies.

## 4. How does OCSP stapling occur in a TLS handshake?

An ideal flow:

```text
             Before/between connections
             ┌──────────────────────────────┐
             │ TLS server                   │
             │ fetches OCSP response from CA│
             │ validates/stores in cache    │
             └──────────────┬───────────────┘
                            │   signed OCSP response (valid)
                            ▼
TLS client                                     TLS server
    │                                             │
    ├── ClientHello + status_request ────────────>│
    │                                             │
    │<── ServerHello / handshake messages ────────┤
    │<── certificate + stapled OCSP response ─────┤
    │                                             │
    │ verifies cert chain, hostname,              │
    │ OCSP signature, status, freshness           │
    │ per PKIX policy                             │
    │                                             │
    ├── handshake completes if valid ────────────>│
    │<────────── application data ───────────────>│
```

Initially, the server can fetch and cache responses from the CA-designated OCSP responder. When the client sends the `status_request` TLS extension, the server can return the cached response. The client does not need to query the responder separately **if a suitable response is present and accepted by policy**.

**Format by TLS version in use:**

- With **TLS 1.3**, the stapled OCSP response is carried as a `status_request` extension of the corresponding `CertificateEntry` inside the `Certificate` message. This is the current rule in **RFC 9846 §4.5.1.1**.
- When operating systems still using **TLS 1.2**, the OCSP response is transported via a dedicated `CertificateStatus` message. This detail is only for recognizing packet captures/compatibility traffic, not a recommendation to pick an older version.
- `status_request_v2` / "multiple certificate status request" has been **deprecated for TLS 1.3**. Do not build new TLS 1.3 architectures on `status_request_v2` or RFC 6961. RFC 9846 replaces RFC 8446 and obsoletes RFC 6961.

OCSP stapling **does not separately encrypt the response content**; information authenticity rests on the OCSP signature and TLS/PKIX verification. Having the server hold a pre-signed OCSP copy does not grant the server the ability to forge a valid `good` status without the CA/responder's signature.

## 5. When missing, expired, or reporting revoked: understanding policy

Do not only ask "did the server send a staple?"; you must ask **whether the client checks it, how thoroughly it checks, and how it handles errors**.

| Situation | What is received | Safe handling |
| --- | --- | --- |
| `good` response, valid signature, matching cert, valid times | Evidence of non-revocation from an authorized source within acceptable freshness | Continue remaining PKIX/hostname checks |
| Valid `revoked` response | Certificate has been revoked | Reject |
| `unknown` response | Neither good nor bad concluded | Handle per validation policy; do not default to good |
| Tampered response / bad signature / wrong certificate | Untrustworthy | Do not accept as valid OCSP evidence |
| `nextUpdate` passed or invalid times | Stale / not-yet-valid data | Do not use a stale response as fresh evidence; apply fallback or fail per policy |
| Server staples nothing | No status data from stapling channel | May query OCSP/CRL if configured; do not infer the cert is "revoked" |
| OCSP responder or network unreachable | Cannot obtain fresh status | Distinguish infrastructure failure from `revoked` status; define fail-open/fail-closed deliberately |

**Soft-fail** means allowing continuation on certain status-undetermined errors (like a temporarily unreachable responder). **Hard-fail** means rejecting whenever the required status cannot be verified. Both choices carry trade-offs between availability and risk; in environments requiring mandatory revocation, configure PKIX and fallback paths carefully to prevent unintended fail-open behavior.

Do not assume a given browser, proxy, or JDK version always hard-fails when a staple is missing. Behavior depends on the implementation, trust manager, policy, and configuration. Certificates carrying the TLS Feature / "Must-Staple" extension per RFC 7633 may express a requirement to guarantee `status_request` presence on some clients, **but do not assume every client enforces it**.

In server operations: monitor response refresh times, cap cache lifetime by `nextUpdate` and TTL, keep clocks synchronized, monitor responder alerts, and avoid serving expired responses. If TLS terminates at an ingress, load balancer, or reverse proxy, **that is where stapling must be configured**, not merely on a backend application behind it.

## 6. Modern Java JSSE: three switches to distinguish

Java supports TLS through **JSSE** (`javax.net.ssl`). The JDK has supported OCSP stapling and `ExtendedSSLSession.getStatusResponses()` since Java 9. With the common SunJSSE/OpenJDK provider, the main settings currently documented in Oracle's JSSE guide are:

| Property | Where set? | Role | Default per Oracle docs |
| --- | --- | --- | --- |
| `jdk.tls.client.enableStatusRequestExtension` | Java system property on **client** | Enables sending the extension requesting OCSP stapling | `true` |
| `com.sun.net.ssl.checkRevocation` | Java system property on **client** | Enables revocation checking when using the default PKIX trust manager configuration | Not enabled by default in common setups |
| `ocsp.enable` | **Java security property**, not an ordinary system property | Enables client-driven OCSP, including fallback when no suitable stapled response exists | Must be enabled when direct OCSP path is desired |
| `jdk.tls.server.enableStatusRequestExtension` | Java system property on **server** | Lets the JSSE server fetch and send stapled responses | `false` |
| `jdk.tls.stapling.cacheLifetime` | Java system property on server | Limits response lifetime in cache | 3,600 seconds |
| `jdk.tls.stapling.responseTimeout` | Java system property on server | Timeout fetching an OCSP response | 5,000 ms |
| `jdk.tls.stapling.responderURI` | Java system property on server | Fallback responder URI if cert lacks AIA | None preset |

Note: **sending `status_request` does not automatically enforce rejecting revoked certificates**. For JSSE to use the stapled OCSP response during verification, revocation checking must be enabled. Per Oracle's guide, you can enable it via `com.sun.net.ssl.checkRevocation=true` or by configuring `PKIXParameters.setRevocationEnabled(true)` in the trust manager actually in use. When falling back to direct OCSP, `ocsp.enable` must be set as a **security property**.

### 6.1. Client: configuring via JVM options

For an application using the default trust manager and SunJSSE, you can launch as (example; runnable class provided by the app):

```bash
java -Djdk.tls.client.enableStatusRequestExtension=true \
     -Dcom.sun.net.ssl.checkRevocation=true \
     -jar app.jar
```

Line continuation with `\` is Unix shell syntax; on PowerShell/Windows, place `-D...` options on **one line** or use the corresponding line continuation syntax. Both system properties should be configured **before creating `SSLContext`/TLS clients**; HTTP libraries using their own trust manager may ignore default settings. To enable direct OCSP in a Java app, set the security property `ocsp.enable=true` in the JDK security config file or call `Security.setProperty("ocsp.enable", "true")` early enough in the process lifecycle.

Do not pass `-Docsp.enable=true` and assume it reliably sets the security property. Real libraries/applications must be tested with the actual provider and configuration.

### 6.2. JSSE server: configuring stapling

When a **Java server/SunJSSE directly terminates TLS**, configure before `SSLContext` initialization:

```bash
java -Djdk.tls.server.enableStatusRequestExtension=true \
     -Djdk.tls.stapling.cacheLifetime=3600 \
     -jar server.jar
```

The server must also have a valid certificate/private key, complete certificate chain, and reachable OCSP responder. Enabling the property turns the feature on, **without guaranteeing** the server will always have a response to attach. If HTTPS is handled by Nginx, Envoy, a CDN, or an ingress, configure the **actual TLS-terminating component** per its documentation; JVM properties behind it do not alter the external handshake.

Do not arbitrarily extend caching past `nextUpdate`; when certificates rotate or the CA/responder changes, the cache must reflect fresh status in a timely manner.

## 7. Java 17+ example: checking configuration and observing stapled responses

The standalone example below **does not fake OCSP responses**. When run **with no arguments**, it only verifies TLS 1.3 capability and configured properties; it needs no network, so stdout is deterministic on JDKs supporting TLS 1.3. When passed a hostname, the program runs a real TLS handshake, enables **hostname verification**, uses the default trust manager with revocation checking, and retrieves the count of DER responses from `ExtendedSSLSession.getStatusResponses()` if the provider supports it.

**Crucial point:** the number of OCSP responses **is not a `good/revoked` result**; do not print DER bytes and declare validity yourself. When a server does not staple or the provider supplies no response, the count can be 0; when authentication/revocation fails, the TLS handshake may throw an exception before printing results.

Save as `OcspStaplingDemo.java`:

```java
import java.security.Security;
import java.util.Arrays;
import javax.net.ssl.ExtendedSSLSession;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSession;
import javax.net.ssl.SSLSocket;

public class OcspStaplingDemo {
    public static void main(String[] args) throws Exception {
        // Set configurations before creating SSLContext.
        System.setProperty("jdk.tls.client.enableStatusRequestExtension", "true");
        System.setProperty("com.sun.net.ssl.checkRevocation", "true");
        Security.setProperty("ocsp.enable", "true");

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, null, null);
        boolean tls13 = Arrays.asList(context.getSupportedSSLParameters()
                .getProtocols()).contains("TLSv1.3");

        System.out.println("tls13Supported=" + tls13);
        System.out.println("clientStatusRequest="
                + System.getProperty("jdk.tls.client.enableStatusRequestExtension"));
        System.out.println("revocationChecking="
                + System.getProperty("com.sun.net.ssl.checkRevocation"));
        System.out.println("ocspFallback=" + Security.getProperty("ocsp.enable"));

        if (args.length == 0) {
            System.out.println("networkHandshake=SKIPPED");
            return;
        }

        String host = args[0];
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 443;
        try (SSLSocket socket = (SSLSocket) context.getSocketFactory()
                .createSocket(host, port)) {
            socket.setSoTimeout(10_000);
            SSLParameters parameters = socket.getSSLParameters();
            parameters.setEndpointIdentificationAlgorithm("HTTPS");
            socket.setSSLParameters(parameters);
            socket.startHandshake();

            SSLSession session = socket.getSession();
            System.out.println("negotiatedTls=" + session.getProtocol());
            if (session instanceof ExtendedSSLSession extended) {
                System.out.println("stapledResponses="
                        + extended.getStatusResponses().size());
            } else {
                System.out.println("stapledResponses=UNAVAILABLE");
            }
        }
    }
}
```

Compile/run offline:

```bash
javac -encoding UTF-8 OcspStaplingDemo.java
java OcspStaplingDemo
```

Verified output when run on JDK 24:

```text
tls13Supported=true
clientStatusRequest=true
revocationChecking=true
ocspFallback=true
networkHandshake=SKIPPED
```

If you want to test against a server **you manage or are authorized to test**, run:

```bash
java OcspStaplingDemo tls.example.test 443
```

Replace `tls.example.test` with a valid hostname whose certificate is trusted by the truststore, with AIA/OCSP or CRL accessible per policy and an endpoint serving TLS. Results `negotiatedTls=...` and `stapledResponses=...` **depend on the server, TLS version, truststore, time, and provider**, so they cannot be hardcoded as one "guaranteed" stdout.

**Testing note:** `SSLContext.getSupportedSSLParameters()` only reports versions supported by the runtime, not that a connection negotiated TLS 1.3; to know a connection's version, inspect `SSLSession.getProtocol()`. Likewise, `System.getProperty` shows **applied configuration**, not proof that a server sent a staple and the client validated status.

In real applications, never disable hostname verification, never install a "trust all certificates" `TrustManager`, and never swallow `SSLHandshakeException` to force a connection forward. The example calls `SSLParameters.setEndpointIdentificationAlgorithm("HTTPS")` because raw `SSLSocket` does not behave like a fully configured HTTP client by default.

## 8. Integrating PKIX policy into a Java application

If you want per-TLS-client configuration rather than changing JVM-wide defaults, instantiate a dedicated trust manager based on `PKIXBuilderParameters` and `CertPathTrustManagerParameters`. This is an **integration snippet** illustrating the API; it assumes `trustStore` is a `KeyStore` already loaded with trusted root CAs per application policy, not an arbitrary file from the network:

```java
PKIXBuilderParameters pkix = new PKIXBuilderParameters(
        trustStore, new X509CertSelector());
pkix.setRevocationEnabled(true);

PKIXRevocationChecker checker =
        (PKIXRevocationChecker) CertPathValidator.getInstance("PKIX")
                .getRevocationChecker();
// Use only if policy prefers OCSP and disallows fallback to CRL.
checker.setOptions(Set.of(PKIXRevocationChecker.Option.NO_FALLBACK));
pkix.addCertPathChecker(checker);

TrustManagerFactory tmf = TrustManagerFactory.getInstance("PKIX");
tmf.init(new CertPathTrustManagerParameters(pkix));

SSLContext context = SSLContext.getInstance("TLS");
context.init(null, tmf.getTrustManagers(), null);
```

Relevant imports include `java.security.KeyStore`, `java.security.cert.PKIXBuilderParameters`, `java.security.cert.X509CertSelector`, `java.security.cert.CertPathValidator`, `java.security.cert.PKIXRevocationChecker`, `java.util.Set`, `javax.net.ssl.TrustManagerFactory`, `javax.net.ssl.CertPathTrustManagerParameters`, and `javax.net.ssl.SSLContext`. Before this snippet, the application must load its own trusted truststore. This is **not a standalone runnable program**; do not copy it straight into `main` without a truststore.

`PKIXRevocationChecker.Option.NO_FALLBACK` has a very specific meaning: do not try a fallback revocation mechanism (such as CRL) if the preferred path encounters an error. It does **not** mean "ignore errors"; options `SOFT_FAIL` and `PREFER_CRLS` mean different things. Do not toggle options by trial and error: specify clearly whether direct OCSP, CRL, or both are used, and decide whether network failures fail validation. When operating inside closed networks, truststores and responders are typically organization-managed; a working revocation data path must be provided.

**Creating the checker alone is not enough.** `PKIXRevocationChecker` takes effect only when attached to the PKIX parameters/trust manager actually used for the handshake or corresponding `CertPathValidator` pipeline. Never instantiate a checker without passing it anywhere and assume revocation checking is enabled.

With HTTP framework libraries (for instance, using a custom `SSLContext`), verify it uses the **exact** context/trust manager you configured. ALPN or HTTP/2 operates via a different mechanism; revocation is evaluated at the TLS/PKIX layer.

## 9. Deployment and monitoring in production

A sound setup should include these operational steps:

1. **Identify where TLS terminates.** With a reverse proxy/CDN, configure OCSP stapling on the outermost TLS layer; with direct Java JSSE, configure it on the server JVM.
2. **Validate the PKI path.** Ensure leaf/intermediate certificates, hostname, trust anchors, AIA OCSP URLs, and connectivity from the TLS server to the responder are accurate. Do not serve an old certificate's OCSP response after rotating certs.
3. **Enable stapling on the server and revocation checking on clients needing strict authentication.** Even when a client sends `status_request`, actual verification depends on PKIX policy.
4. **Refresh responses on time.** Monitor `thisUpdate/nextUpdate`, clock skew, cache TTL, responder errors, malformed/invalid-signature responses, and handshake failure counts. Never treat a response from an old check as valid forever.
5. **Design fallback and failure behavior explicitly.** Define fail-open or fail-closed based on risk and availability; test revoked, unknown, no-staple, stale-response, and responder-down scenarios.
6. **Test from real clients.** Client TLS settings, truststores, JSSE providers, application proxies, and certificate policies may differ from dev environments. Monitor logs/metrics at appropriate layers without recording sensitive data.

One way to observe on a machine with a compatible OpenSSL (depends on real network/target):

```bash
openssl s_client -connect host.example:443 \
  -servername host.example -status -tls1_3
```

Replace `host.example` with a hostname of a server you are authorized to test. `-status` requests and displays stapled OCSP info if sent by the server. If the output shows `OCSP response: no response sent`, that means **no response was stapled**, which is not enough to conclude the cert is revoked. If a response is present, inspect `Cert Status`, timestamps, and signature; the tool displays fields separately, and a single successful connection does not replace evaluating the application's PKIX policy.

## 10. Common misconceptions

| Misconception | Correction |
| --- | --- |
| "An unexpired certificate is definitely safe." | Being unexpired does not rule out CA revocation or private key compromise. |
| "Having `good` lets you skip hostname and chain validation." | `good` only supplies part of revocation info; full PKIX validation is still required. |
| "Server sends a staple, so the client definitely verifies it." | The client must have revocation checking enabled and a supporting implementation. |
| "`jdk.tls.client.enableStatusRequestExtension=true` is enough." | That only asks for a staple; it does not turn on revocation checking. |
| "Passing `-Docsp.enable=true` equals setting the security property." | `ocsp.enable` is a Java security property; configure it via the appropriate security mechanism. |
| "OCSP responder not answering means the cert is revoked." | Reachability failure is an undetermined status; fallback/failure policy decides behavior. |
| "Status response saying `successful` means the certificate is `good`." | OCSP processing status differs from `SingleResponse.certStatus`. |
| "Stapled responses need no signature because the TLS server delivers them." | Responder authenticity, cert matching, and timestamps must still be verified. |
| "Enabling it in a Java app behind a load balancer is enough." | OCSP stapling must be configured at the actual TLS termination point. |
| "TLS 1.3 sends a `CertificateStatus` message like TLS 1.2." | TLS 1.3 places OCSP inside a `CertificateEntry` extension. |
| "Use `status_request_v2` for better TLS 1.3 support." | RFC 9846 deprecated `status_request_v2`; use `status_request`. |
| "OCSP stapling and ALPN are the same extension." | The two extensions have completely different roles and policies. |
| "`getStatusResponses().size()==0` means revoked." | An empty list can result from no stapling or a provider not exposing the info. |

## 11. Self-check questions

**Question 1.** Server sends an unexpired certificate with a valid signed chain, but a verified OCSP response reports `revoked`. Should the client accept it under a policy requiring valid revocation status? **Answer:** No; a revoked certificate must be rejected.

**Question 2.** On a Java client, you set `jdk.tls.client.enableStatusRequestExtension=true` without enabling revocation checking. Can you assert JSSE rejected revoked certs thanks to stapling? **Answer:** No. Requesting the extension and performing PKIX verification are two separate things.

**Question 3.** In TLS 1.3, where does the stapled OCSP response reside? **Answer:** In the `status_request` extension attached to the relevant certificate's `CertificateEntry` per RFC 9846; do not look for a separate `CertificateStatus` message as in TLS 1.2.

**Question 4.** An OCSP response indicates `unknown` or is past `nextUpdate`; can it be treated as equivalent to `good`? **Answer:** No. Apply policy and fallback if configured to allow it.

**Question 5.** A Java service runs behind an ingress handling HTTPS. Where should stapling be enabled for external Internet clients? **Answer:** On the ingress/device publicly terminating TLS.

**Question 6.** A developer prints `stapledResponses=1` and declares the certificate valid. What is wrong? **Answer:** Counting responses checks neither signature, certificate match, timestamps, status, nor chain/hostname. You must rely on properly configured PKIX verification.

**Question 7.** Why does stapling generally reduce privacy exposure compared to client-driven OCSP? **Answer:** The server fetches/caches responses from the responder and delivers them to many clients, so the responder does not receive direct queries from each client.

## Maintained standards and guides

- [RFC 9846 — The Transport Layer Security (TLS) Protocol Version 1.3, §4.5.1.1](https://www.rfc-editor.org/rfc/rfc9846.html): current TLS 1.3 standard (2026), `status_request` placement, updating and superseding earlier TLS 1.3 documents.
- [RFC 6960 — X.509 Online Certificate Status Protocol (OCSP)](https://www.rfc-editor.org/rfc/rfc6960.html): format, verification, and meaning of `good/revoked/unknown`, `thisUpdate/nextUpdate`.
- [RFC 7633 — X.509v3 TLS Feature Extension](https://www.rfc-editor.org/rfc/rfc7633.html): details on TLS Feature/Must-Staple policy; enforcement varies by client.
- [Oracle JDK 27 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/27/security/java-secure-socket-extension-jsse-reference-guide.html): client/server stapling configuration, certificate revocation, and SunJSSE cache/fallback.
- [Oracle Java SE 21 — ExtendedSSLSession.getStatusResponses()](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/ExtendedSSLSession.html#getStatusResponses()): Java 9+ API reading DER OCSP responses list when supported by the provider.
- [Oracle Java SE 21 — PKIXRevocationChecker](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/cert/PKIXRevocationChecker.html): revocation checking options and PKIX integration approach.

**Core takeaway for practice:** OCSP stapling lets a server deliver signed certificate revocation information to clients during the TLS handshake; **whether a client actually rejects a revoked certificate depends on enabled PKIX/JSSE checks, response quality/freshness, and policy when data is unavailable**. Always inspect the actual TLS termination point and trust manager configuration.