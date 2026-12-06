# HTTPS, Certificate Verification, and Hostname Verification

> **Chapter:** HTTP and Connections  
> **Module:** SPRING_WEB_SERVICES — contract-first SOAP service development with Spring Web Services (Spring-WS), XSD/WSDL design, JAXB mapping, endpoints and SOAP clients; operating SOAP Faults, interceptors, XML security, WS-Security, certificates, and compatibility testing in enterprise integrations.

## 1. Goal: Proper HTTPS Connections, Not Just "Silencing SSL Errors"

A SOAP client calling `https://...` must verify that it is **talking to the right trusted server** before sending business data. When hitting `PKIX path building failed` or `No subject alternative DNS name matching`, the proper fix is never bypassing SSL, enabling "trust-all" mode, or disabling hostname verification.

Three independent questions:

1. **Is the connection protected by TLS?** Both sides negotiate an appropriate TLS version, cipher suite, and session keys.
2. **Is the server certificate trusted?** Java validates the certificate path up to a trust anchor, validity dates, and constraints per the configured PKIX/JSSE rules.
3. **Does the certificate belong to the exact server the client intends to call?** Hostname verification matches the URL's DNS name/IP against identities declared in the certificate, primarily via `subjectAltName` (SAN).

A valid certificate chain **is not enough** if it was issued for another machine's name. And a matching hostname **is not enough** if the certificate chain is untrusted.

After this lesson, you will be able to:

- Distinguish `HTTPS`, `TLS handshake`, `PKIX trust validation`, and `hostname verification`.
- Read `DNS SAN`, `IP SAN`, `SNI`, certificate chains, and truststores accurately.
- Configure Spring-WS `WebServiceTemplate` with an HTTP sender using TLS and JVM truststores.
- Know when a dedicated truststore is needed and when a client certificate is needed for **mTLS**.
- Diagnose TLS failures layer by layer without disabling security.
- Inspect connections with `keytool`, OpenSSL, `curl`, and integration tests; distinguish mock SOAP tests from real HTTPS tests.
- Explain the boundaries between HTTPS and WS-Security, SOAP Faults, certificate rotation, and proxies.

## 2. Where Does SOAP over HTTPS Sit in the Processing Chain?

A contract-first request may flow through:

~~~mermaid
flowchart TD
  A["OrderService: Java request DTO"] --> B["JAXB / OXM marshal"]
  B --> C["SOAP Envelope, Body, Header"]
  C --> D["WebServiceTemplate / ClientInterceptor"]
  D --> E["HTTP MessageSender"]
  E --> F["TLS handshake and peer verification"]
  F --> G["HTTPS via proxy/load balancer"]
  G --> H["SOAP server"]
  H --> I["SOAP response / Fault"]
  I --> G
  G --> E
  E --> J["Unmarshal, fault handling"]
~~~

This diagram is a high-level view. In practice, TLS may **terminate at a reverse proxy/gateway**, which then opens another TLS connection to the backend or forwards internally by design. Each hop must be evaluated separately.

### 2.1. Layers That Must Not Be Confused

| Layer | What it verifies | Does not replace |
|---|---|---|
| DNS/TCP | Which IP/port is the client connecting to? | Certificate trust |
| TLS/HTTPS | Encrypted session, server authentication, hostname verification | SOAP payload validation |
| HTTP | URL path, `Content-Type`, `SOAPAction`, credentials, status code | WS-Security signature verification |
| SOAP | Envelope, Header, Body, SOAP 1.1/1.2 | TCP/TLS connection |
| XSD/WSDL | QName, data types, operations, binding, and `soap:address` | Truststore |
| JAXB/OXM | Java object ↔ XML conversion | Certificate validation |
| WS-Security | Message-level signatures, encryption, timestamps/tokens per policy | TLS peer verification |
| Business authorization | Is the principal allowed to invoke the operation/access the resource? | DNS name in SAN |

**Diagnostic consequence:** when the TLS handshake fails, the request typically **never reaches the SOAP endpoint to produce a SOAP Fault**. Tweaking `@PayloadRoot`, JAXB packages, or `SOAPAction` will not fix a TLS failure.

## 3. Certificate Chains: Why "Having HTTPS" Is Not Enough

A server's X.509 certificate normally includes its public key, validity window, issuer, subject, SANs, key usage, extended key usage, and the issuing CA's signature. The server typically sends its **leaf certificate** plus required **intermediate CA certificates**; the trust anchor (usually a root CA) is trusted by the client through its truststore or custom trust policy.

Example:

~~~text
Client truststore (trusted)
└── Trusted Root CA
    └── Intermediate CA
        └── Server leaf certificate
            ├── Subject Alternative Name: DNS:soap.partner.example
            ├── Public key
            ├── Validity: notBefore - notAfter
            └── Extended Key Usage: TLS Web Server Authentication
~~~

During the TLS handshake, Java must validate a **valid certification path** to a trust anchor honoring algorithm and policy constraints; merely "seeing a certificate" is never sufficient.

### 3.1. What Does a Truststore Hold?

A **truststore** stores certificates/trust anchors the client is permitted to use when verifying peers. In Java JSSE, it is commonly JKS or PKCS#12. It is **not** the SOAP server's private key file, nor should it become a dumping ground for every certificate encountered on the Internet.

Having a public certificate inside a truststore does not prove it is trustworthy on its own: verify provenance, fingerprint, or issuance process out-of-band.

### 3.2. Typical Path Validation Checks

- The certificate chain leads to an appropriate CA/trust anchor.
- Signatures along the chain verify using permitted algorithms and key lengths.
- Certificates are within their validity window (`notBefore`/`notAfter`).
- CA certificates satisfy Basic Constraints and Key Usage rules.
- The leaf certificate fits TLS server authentication per deployment policy.
- Name constraints and policy constraints are enforced where present.
- Revocation (CRL/OCSP) **is checked fully only when the trust policy/runtime is configured accordingly**; never assume Java checks OCSP by default or fails soft/hard as desired.

**Two distinct final questions remain:** is the chain valid up to a trust anchor, and **does that certificate match the target hostname**?

### 3.3. Missing Intermediate vs. Untrusted Root

If a partner fails to send a required intermediate certificate, clients can fail with PKIX errors even when the root CA sits in the truststore. Depending on JVM/OS/config, some stacks fetch intermediates, yet **never rely on automatic AIA downloads over the Internet** as an operational strategy.

Fix: ask the partner to configure the server to send the full intermediate chain; add a CA/trust anchor to the client only after verifying provenance under trust policy. Never blindly import every failing leaf certificate just to hide the root cause.

## 4. Hostname Verification: Verifying Identity in the URL

Suppose the configured SOAP URL is:

~~~text
https://soap.partner.example/services/orders
~~~

The Java HTTP client must match the **URL host `soap.partner.example`** against DNS identities declared by the server certificate, normally via `subjectAltName`:

~~~text
X509v3 Subject Alternative Name:
    DNS:soap.partner.example
    DNS:api.partner.example
~~~

Another certificate containing only:

~~~text
DNS:old.partner.example
~~~

may have a valid chain, yet is **invalid for `soap.partner.example`**.

### 4.1. SAN and Common Name

For modern TLS, issue certificates with proper **SANs**. Never rely on Common Name (CN) as a standard substitute for SAN; CN fallback behavior varies across clients/platforms and is widely deprecated/removed.

Examples:

| URL called by client | SAN in cert | Identity conclusion |
|---|---|---|
| `https://soap.partner.example/ws` | `DNS:soap.partner.example` | Name matches |
| `https://soap.partner.example/ws` | `DNS:api.partner.example` | Mismatch |
| `https://127.0.0.1:8443/ws` | `DNS:localhost` | IP mismatch |
| `https://127.0.0.1:8443/ws` | `IP:127.0.0.1` | Matches if cert is also trusted |
| `https://api.partner.example/ws` | `DNS:*.partner.example` | May match per verifier's wildcard rules |
| `https://partner.example/ws` | `DNS:*.partner.example` | Does not match bare apex domain |
| `https://a.b.partner.example/ws` | `DNS:*.partner.example` | Usually fails due to extra subdomain level |

This table assumes valid trust chains, dates, and algorithms, isolating **hostname matching**. Wildcards, IDNs, and IP literals have subtle rules across client/TLS implementations; verify against your actual runtime rather than assuming wildcards match arbitrary depths.

### 4.2. Hostname Is the URL Host, Not the Path

For URL `https://soap.partner.example:8443/orders/v1`:

- Name verified: `soap.partner.example`.
- Port `8443` is not part of the SAN entry.
- Path `/orders/v1` is not compared against the certificate.
- An HTTP `Host` header or SOAP Header must not be used to "spoof" hostname verification when connecting to a different host.

If a team insists on calling a **raw IP address** in the URL, the certificate needs a matching `IP SAN`; a better practice is using a hostname with a valid certificate and letting DNS resolve the IP.

### 4.3. SNI Differs from Hostname Verification

**Server Name Indication (SNI)** is a TLS extension allowing the client to advertise the desired server name during the handshake so a server/proxy serving multiple hosts can pick the right certificate.

**Hostname verification** checks the returned certificate's identity against the requested host. The two are related yet **not identical**:

- Missing/wrong SNI can make a gateway serve the default virtual host's certificate.
- Hostname verification will reject that certificate if it does not match the target host.
- Fixing `SNI` helps the server pick the right certificate, yet **must never replace or disable hostname verification**.
- Calling by raw IP can affect SNI transmission depending on the JSSE implementation.

### 4.4. TLS Termination at a Reverse Proxy

The real network path may look like:

~~~text
SOAP client
  └─ HTTPS → api.partner.example (gateway TLS certificate)
                 └─ HTTPS → orders-backend.internal
                    (different backend certificate)
~~~

Your client verifies the **gateway certificate for `api.partner.example`**. The gateway is responsible for verifying the backend certificate if gateway → backend also uses HTTPS. A valid backend certificate for `orders-backend.internal` **is not valid** for external clients calling `api.partner.example`.

Also verify that WSDL `soap:address` advertises the **externally reachable URL**, not an internal `http://localhost` or internal hostname.

## 5. Handshake Flow and Where Errors Appear in SOAP

Simplified model:

~~~mermaid
sequenceDiagram
    participant C as Spring-WS SOAP client
    participant T as JSSE/HTTP sender
    participant S as Partner HTTPS endpoint
    C->>T: POST https://soap.partner.example/ws
    T->>S: TLS ClientHello (SNI)
    S-->>T: Certificate chain + TLS handshake data
    T->>T: PKIX chain/trust checks
    T->>T: Hostname verification
    alt TLS verification succeeds
        T->>S: HTTP POST + SOAP Envelope
        S-->>T: HTTP response + SOAP message/Fault
        T-->>C: Response / fault handling
    else Verification fails
        T-->>C: TLS/SSL exception
    end
~~~

TLS 1.3 and TLS 1.2 differ in handshake details; this diagram emphasizes that **the client must never transmit SOAP data to a peer unverified by policy**. HTTP proxy `CONNECT`, mTLS, and session resumption add their own steps.

Common indicators:

- `javax.net.ssl.SSLHandshakeException` caused by `PKIX path building failed`: usually **chain/trust validation**.
- `No subject alternative DNS name matching ...` or `No name matching ...`: **hostname verification**.
- `CertificateExpiredException`: check validity dates.
- `handshake_failure` or `protocol_version`: may stem from TLS version, ciphers, mTLS client cert, or algorithm mismatch—not always "bad cert."
- `WebServiceIOException` in Spring-WS may wrap HTTP/TLS transport exceptions; inspect the **root cause** to locate the exact layer.

**Never alter `SOAPAction`, JAXB, XSD, or endpoint mappings to fix errors occurring before HTTP/SOAP is even sent.**

## 6. Java JSSE and Default Truststores

Spring-WS does not build an isolated TLS verifier per SOAP operation. When using an HTTP sender backed by JDK `HttpsURLConnection`, **JSSE's** default trust and hostname verification govern the connection per JVM and HTTP stack configuration.

### 6.1. When a Public CA Is Trusted by Java

A SOAP endpoint serving HTTPS with a valid certificate from a CA already in the JVM's truststore typically **does not need** a custom trust manager. Example Spring-WS client:

~~~java
package com.example.orders.client;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.oxm.jaxb.Jaxb2Marshaller;
import org.springframework.ws.client.core.WebServiceTemplate;
import org.springframework.ws.transport.http.HttpUrlConnectionMessageSender;

@Configuration
public class PartnerSoapClientConfig {

    @Bean
    public Jaxb2Marshaller ordersMarshaller() {
        Jaxb2Marshaller marshaller = new Jaxb2Marshaller();
        marshaller.setContextPath("com.example.orders.contract");
        return marshaller;
    }

    @Bean
    public WebServiceTemplate ordersWebServiceTemplate(
            Jaxb2Marshaller ordersMarshaller) {
        WebServiceTemplate template = new WebServiceTemplate();
        template.setMarshaller(ordersMarshaller);
        template.setUnmarshaller(ordersMarshaller);

        template.setDefaultUri(
            "https://soap.partner.example/services/orders");

        // Example using the JDK URLConnection-based HTTP sender.
        template.setMessageSender(new HttpUrlConnectionMessageSender());
        return template;
    }
}
~~~

This assumes package `com.example.orders.contract` holds JAXB models generated from XSD with JAXB API/runtime matching your Spring-WS version. The config above **does not** generate certificates, publish a WSDL, enable WS-Security, or set timeouts/HTTP authentication.

With this sender choice, preserve JDK **default TLS server trust validation and hostname verification**. If the application switches to Apache HttpClient, JDK HttpClient, or another sender, verify **that specific sender's** TLS settings—never assume all HTTP libraries share identical default `SSLContext` and hostname verifiers.

### 6.2. Calling Contract-First SOAP

Java client example (JAXB classes depend on real schema):

~~~java
GetOrderRequest request = new GetOrderRequest();
request.setOrderId("ORD-1001");

GetOrderResponse response = (GetOrderResponse)
        ordersWebServiceTemplate.marshalSendAndReceive(
            request,
            new SoapActionCallback(
                "urn:example:orders:v1/GetOrder"));

String status = response.getStatus();
~~~

Import `org.springframework.ws.soap.client.core.SoapActionCallback` and inject `ordersWebServiceTemplate`. This sample assumes XJC generated `GetOrderRequest` with root mapping; another schema may require `JAXBElement` from `ObjectFactory`. `SOAPAction` must come from the **actual WSDL binding**.

These concerns are **independent**:

- The Java HTTP sender opens HTTPS and verifies the peer.
- `SoapActionCallback` sets `SOAPAction` on the outgoing SOAP message.
- JAXB marshals the Body matching XSD QName/structure.
- The SOAP server validates SOAP request, WS-Security policy, and business rules.

If the certificate hostname is wrong, editing `SOAPAction` does nothing. If TLS succeeds yet the request violates XSD, swapping the truststore does nothing.

### 6.3. Which Truststore Does the JVM Use?

JSSE selects a truststore from system properties and runtime config, typically involving `javax.net.ssl.trustStore` and `jssecacerts`/`cacerts`. Exact precedence and availability depend on JDK distribution, version, security providers, and application policy.

Inspect the **actual Java runtime** (not just the compile-time JDK) and startup flags. Never assume Java uses the OS truststore automatically or that a container JVM holds the same CA list as your laptop.

A **process-level** configuration might set:

~~~text
-Djavax.net.ssl.trustStore=/opt/app/security/partners-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

`javax.net.ssl.trustStorePassword` is typically needed when deploying a password-protected truststore, yet **never write passwords in docs, source code, command history, or logs**. Use an appropriate secret-management/deployment mechanism, restrict file permissions, and avoid exposing secrets via process arguments if command lines are visible.

**Warning:** specifying a custom truststore can **replace** JSSE's default trust anchors for the entire process rather than "appending one CA." If the new file holds only Partner A's CA, other HTTPS calls inside the same JVM may suddenly fail to trust public CAs. Design the anchor set intentionally or use per-partner `SSLContext` instances.

### 6.4. Never Swap Truststores While Requests Are Running

Calling `System.setProperty("javax.net.ssl.trustStore", ...)` after an `SSLContext` or connection pool has initialized may not affect active TLS connections or cached default contexts. Never write code that mutates global truststore properties per request in a multithreaded app: concurrent requests A and B will collide.

When partners need different trust policies:

- Build **separate HTTP message senders or HTTP clients** with dedicated `SSLContext` instances per partner.
- Wire each sender to its own `WebServiceTemplate`.
- Keep hostname verification enabled and certificate policies isolated.
- Verify pool connection reuse, rotation/reloading, and resource cleanup.
- Never mutate global `HttpsURLConnection.setDefaultSSLSocketFactory(...)` or `setDefaultHostnameVerifier(...)` in a multi-client app without strict scoping.

## 7. Building a Truststore from a Verified CA

An internal partner may use a private CA absent from the JVM default truststore. The right fix is **importing the verified, approved CA/trust anchor**, never skipping TLS checks.

### 7.1. Obtain and Verify the Certificate Out-of-Band

The partner should provide root/intermediate CAs via an official channel and the **SHA-256 fingerprint** via an independent trusted channel. Inspect contents before importing:

~~~bash
keytool -printcert -file partner-root-ca.pem -v
~~~

Or with OpenSSL:

~~~bash
openssl x509 -in partner-root-ca.pem -noout -subject -issuer -dates -fingerprint -sha256
~~~

Confirm with the CA administrator that issuer/subject, fingerprint, and usage match. Printing a fingerprint **only aids comparison**; a fingerprint fetched from the same untrusted website as the certificate creates no trust.

### 7.2. Importing a Trust Anchor into PKCS#12

Prompt for the password interactively instead of passing it on the command line:

~~~bash
keytool -importcert \
  -alias partner-approved-root \
  -file partner-root-ca.pem \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

Verify afterward:

~~~bash
keytool -list -v \
  -keystore partner-truststore.p12 \
  -storetype PKCS12
~~~

`keytool` will prompt for password and import confirmation. Confirm only after verifying fingerprint and policy. If a partner uses a self-signed leaf in testing, you may trust it as an anchor in a **narrow test scope**, though production should follow clear CA and rotation policies.

Never import **every leaf certificate** a server presents just to "silence PKIX." Doing so turns the truststore into an unreviewed exception list, complicates rotation, and risks trusting impostor peers.

### 7.3. Root vs. Intermediate vs. Leaf

| Artifact | Purpose | Notes |
|---|---|---|
| Root CA trust anchor | End point of the trust path | Must be organizationally approved; protect integrity |
| Intermediate CA | Links leaf to root; normally sent by server | Missing intermediate breaks path building |
| Leaf server certificate | HTTPS service identity; carries SANs | Often rotated on short lifetimes |
| Certificate pinning | Restricts peer/key tighter than standard CA trust | Carries rotation/failover cost; never deploy casually |
| Client certificate (mTLS) | Proves **client** identity to the server | Lives with private key in client keystore |

**Do not use the single word "certificate" for every role.** A `PKIX` error points to path/trust; a hostname mismatch requires fixing SAN/URL; mTLS requires client key material—an entirely different concern.

## 8. Dedicated `SSLContext`: Truststore Does Not Eliminate Hostname Verification

When building a custom TLS context for a partner, standard JSSE APIs load a `KeyStore` and `TrustManagerFactory` to construct an `SSLContext`.

### 8.1. Building an `SSLContext` from a Trusted Truststore

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class PartnerTlsContexts {
    private PartnerTlsContexts() {}

    public static SSLContext createServerTrustContext(
            Path trustStorePath, char[] storePassword)
            throws IOException, GeneralSecurityException {

        KeyStore trustStore = KeyStore.getInstance("PKCS12");

        try (InputStream in = Files.newInputStream(trustStorePath)) {
            trustStore.load(in, storePassword);
        }

        TrustManagerFactory trustManagers =
                TrustManagerFactory.getInstance(
                    TrustManagerFactory.getDefaultAlgorithm());
        trustManagers.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
                null,
                trustManagers.getTrustManagers(),
                new SecureRandom());

        return context;
    }
}
~~~

This code creates an `SSLContext` backed by trust anchors inside a PKCS#12 file. `storePassword` is passed as `char[]`; callers must fetch secrets securely, clear `char[]` when finished, and lock down file permissions on the truststore. Never pass passwords as string literals in source code.

**Critical boundary:** `SSLContext` and `TrustManagerFactory` handle **trust/path validation**. They **do not automatically guarantee the HTTP sender performs proper hostname verification**. When plugging the context into an HTTP client/message sender, ensure endpoint identity checking stays enabled on the sender.

This snippet only constructs the context; it **does not wire** `SSLContext` into `HttpUrlConnectionMessageSender`. How an `SSLContext`, SSL socket factory, and hostname verifier are injected **depends on the sender implementation/version**. Never guess that `new HttpUrlConnectionMessageSender(sslContext)` exists. For Apache HttpClient-based senders, use the TLS builder for your exact HttpClient version, configuring both trust strategy and hostname verifier.

### 8.2. Checking Hostname on a Raw `SSLSocket`

On a low-level `SSLSocket`, hostname verification **cannot be assumed enabled by default**. Java enables it via:

~~~java
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLSocket;

// sslContext was built from approved trust anchors.
String hostname = "soap.partner.example";

try (SSLSocket socket = (SSLSocket)
        sslContext.getSocketFactory().createSocket(hostname, 443)) {

    SSLParameters params = socket.getSSLParameters();
    params.setEndpointIdentificationAlgorithm("HTTPS");
    socket.setSSLParameters(params);

    socket.startHandshake();
    // Proceed with protocol exchange only after valid handshake.
}
~~~

This is a **low-level JSSE example**, not a full SOAP client. In senders built on `HttpsURLConnection`, hostname verification is normally supplied by the HTTP client; **never** replace it with a `HostnameVerifier` that accepts every name. Under SNI/virtual hosting, ensure connections target the actual hostname rather than a bare IP or alias.

### 8.3. Differences Between Default Trust and Partner-Specific Trust

When isolating an `SSLContext` per partner, answer:

1. Which CAs are trusted **exclusively** for this partner?
2. Should default public roots remain alongside the private CA?
3. Which HTTP redirects, DNS aliases, or failover hosts are permitted?
4. Does every host carry the matching SAN?
5. When certificates/CAs rotate, are contexts or pooled connections reloaded cleanly?
6. Are secrets/certificates of two partners isolated across message senders?

Never combine trust managers with an "accept if any trust manager approves" composite without security review; doing so widens the trusted peer set.

## 9. Mutual TLS (mTLS): The Client Presents a Certificate Too

In standard HTTPS, the client verifies the **server**. With **mTLS**, the server also requires the client to prove its identity using a **client certificate and private key** during the handshake.

~~~mermaid
flowchart LR
  A["SOAP client"] -->|"Server certificate + hostname verification"| B["HTTPS server"]
  B -->|"Request client certificate"| A
  A -->|"Client certificate + proof of private key"| B
  B -->|"Server validates client chain/policy"| C["SOAP endpoint"]
~~~

### 9.1. Keystore and Truststore Have Different Roles

| In a Spring-WS client | Contents | Purpose |
|---|---|---|
| **Truststore** | Approved CAs/trust anchors to verify the server | Client verifies the HTTPS server |
| **Keystore** | Client private key and certificate chain | Client presents identity when server demands mTLS |
| **WSS4J signing keystore** | Key/certificate used to sign SOAP messages | WS-Security message signature; may differ from mTLS key |
| **TLS session** | Keys negotiated during handshake | Encrypts traffic; not application key storage |

`javax.net.ssl.keyStore` and `javax.net.ssl.trustStore` are not interchangeable names. Keep passwords, file paths, store types, and rotation cycles distinct.

Conceptual **process-wide** configuration:

~~~text
-Djavax.net.ssl.keyStore=/opt/app/security/client-identity.p12
-Djavax.net.ssl.keyStoreType=PKCS12

-Djavax.net.ssl.trustStore=/opt/app/security/partner-truststore.p12
-Djavax.net.ssl.trustStoreType=PKCS12
~~~

Load passwords via deployment secret management; avoid exposing them in source code, logs, command history, or process lists. In multi-partner setups, prefer per-client TLS settings over sharing a single identity across all outbound calls.

### 9.2. Creating an `SSLContext` with Both Client Key and Trust Anchors

~~~java
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

// clientIdentity and approvedServerTrust loaded into KeyStores
// from securely managed sources.
KeyManagerFactory kmf =
        KeyManagerFactory.getInstance(
            KeyManagerFactory.getDefaultAlgorithm());
kmf.init(clientIdentity, clientKeyPassword);

TrustManagerFactory tmf =
        TrustManagerFactory.getInstance(
            TrustManagerFactory.getDefaultAlgorithm());
tmf.init(approvedServerTrust);

SSLContext mTlsContext = SSLContext.getInstance("TLS");
mTlsContext.init(
        kmf.getKeyManagers(),
        tmf.getTrustManagers(),
        new SecureRandom());
~~~

This is a **code fragment**: `clientIdentity`, `approvedServerTrust`, and `clientKeyPassword` must be initialized from secure application configuration. For mTLS to take effect, the HTTP sender must actually use `mTlsContext` while **keeping hostname verification active**. The server must also trust the client certificate chain and require client authentication. Merely dropping a keystore into the project does not make the server ask for a certificate.

### 9.3. mTLS Does Not Grant Business Authorization Automatically

mTLS proves the client holds the private key matching an accepted certificate. It **does not automatically decide** which orders that request may modify; map identity → principal/role and enforce authorization. Likewise, if WSDL/`WS-SecurityPolicy` mandates a SOAP signature, mTLS **does not replace** message-level signatures.

## 10. "Quick SSL Fixes" You Must Always Avoid

### 10.1. Trust-All `TrustManager`

~~~java
// ANTI-PATTERN — DO NOT USE:
X509TrustManager insecure = new X509TrustManager() {
    public void checkClientTrusted(
            X509Certificate[] chain, String authType) {}
    public void checkServerTrusted(
            X509Certificate[] chain, String authType) {}
    public X509Certificate[] getAcceptedIssuers() {
        return new X509Certificate[0];
    }
};
~~~

This is an anti-pattern: `checkServerTrusted` skips chain verification, accepting any server and opening a man-in-the-middle risk. Shown solely to illustrate the mistake, not for deployment; never wire it into an `SSLContext`.

### 10.2. Always-True `HostnameVerifier`

~~~java
// ANTI-PATTERN — DO NOT USE:
HostnameVerifier insecureVerifier =
        (hostname, session) -> true;
~~~

Even with a valid trust chain, another server's certificate would be accepted for the target URL. This breaks binding **the certificate to the intended host**.

### 10.3. Disabling Verification in Diagnostic Tools

Flags like `curl -k` or `--insecure` skip certificate verification and must **never serve as proof of safe production connectivity**. When testing a private-CA endpoint, supply the right CA via `--cacert` or an appropriate truststore; if a certificate lacks a SAN, fix the certificate or URL instead of disabling verification.

### 10.4. Skipping TLS Because "We Also Use WS-Security"

WS-Security can sign/encrypt selected parts per policy, yet does not protect all HTTP metadata, URLs, certificates, unencrypted headers, or attachments by default. TLS and WS-Security cover different scopes; enterprise systems normally mandate both. Never use SOAP signatures as an excuse to drop HTTPS/hostname verification.

## 11. Diagnostic Toolkit for Certificates and HTTPS

Do not immediately modify application code when `SSLHandshakeException` strikes. Gather reproducible evidence first in an **authorized environment**, keeping certificate/key secrets out of public logs.

### 11.1. Inspecting the Certificate the Server Actually Sends

OpenSSL can query the endpoint with proper SNI:

~~~bash
openssl s_client \
  -connect soap.partner.example:443 \
  -servername soap.partner.example \
  -showcerts
~~~

This shows the presented chain, issuer, subject, and TLS metadata. However, **`-showcerts` alone does not confirm trust or hostname match**. Verify strictly against a trusted CA bundle:

~~~bash
openssl s_client \
  -connect soap.partner.example:443 \
  -servername soap.partner.example \
  -verify_hostname soap.partner.example \
  -verify_return_error \
  -CAfile partner-approved-ca.pem
~~~

`partner-approved-ca.pem` must be a **provenance-verified CA/trust bundle**, never an arbitrary file downloaded from the server under test. Check the verify return code and errors. OpenSSL accepting a certificate **does not prove Java will**, as OpenSSL and the JVM can differ in CAs, algorithms, and policies.

If the endpoint uses mTLS, the OpenSSL command may also need a partner-issued **test client certificate/key**. Never test production private keys in commands saved to shell history or untrusted hosts.

### 11.2. Inspecting a Certificate File

~~~bash
keytool -printcert -v -file server-cert.pem
~~~

With OpenSSL:

~~~bash
openssl x509 \
  -in server-cert.pem \
  -noout -subject -issuer -dates -ext subjectAltName
~~~

Notes:

- `Subject` or `CN` does not replace SAN.
- `Issuer` is just the issuer name; verify the **cryptographic signature path** to a trust anchor.
- `Not Before`/`Not After` depend on system clock accuracy.
- Seeing a certificate in a file does not prove the endpoint holds its private key; the TLS handshake proves key possession per protocol.

### 11.3. Using `curl` with an Approved CA

~~~bash
curl -v \
  --cacert partner-approved-ca.pem \
  https://soap.partner.example/services/orders.wsdl
~~~

This checks HTTPS and the WSDL URL against a designated trust anchor. Depending on OS, `curl` may use OpenSSL, Schannel, or another TLS backend; a successful `curl` WSDL GET does not prove the production JVM shares the same truststore/policy.

When testing connectivity to a **specific IP** during DNS checks while keeping hostname and SNI verification intact:

~~~bash
curl -v \
  --cacert partner-approved-ca.pem \
  --resolve soap.partner.example:443:203.0.113.10 \
  https://soap.partner.example/services/orders.wsdl
~~~

`203.0.113.10` is a documentation IP range, not a live server. `--resolve` is valuable in tests because the URL keeps `soap.partner.example`—certificate identity is still verified against that hostname. That is **fundamentally different** from changing the URL to `https://203.0.113.10` and disabling hostname verification.

### 11.4. Enabling JSSE Debugging Judiciously

On supporting JVMs, these properties reveal handshake and path-building details:

~~~text
-Djavax.net.debug=ssl,handshake
-Djava.security.debug=certpath
~~~

Enable **temporarily in controlled environments** with log retention/cleanup and redaction policies. TLS debug logs emit verbose certificate and connection metadata; avoid enabling broadly in production, especially under high traffic.

When reading logs:

1. Confirm actual target hostname/port and SNI.
2. Inspect the certificate chain presented by the server.
3. Look for trust anchor, path-building errors, or algorithm constraints.
4. Check for hostname/SAN mismatches.
5. For mTLS, confirm the server requests a client cert and Java selects the right identity.
6. Compare system clocks, proxies, and truststores on the **actual running JVM**, not just a developer laptop.

Never share raw logs containing key material paths, internal certificates, tokens, or sensitive data without redacting unnecessary details.

## 12. HTTPS Troubleshooting Table for SOAP Clients

| Symptom | Common cause | Safe remediation |
|---|---|---|
| `PKIX path building failed` / `unable to find valid certification path` | Untrusted root, missing intermediate, wrong truststore, path constraints | Check chain/SNI; verify and add approved CA; have server send intermediates |
| `No subject alternative DNS name matching...` | URL hostname absent from DNS SAN | Fix URL or certificate SAN; never disable hostname verification |
| `No subject alternative names present` | Certificate lacks SANs | Reissue certificate with proper SANs |
| `No subject alternative IP address matching...` | Using IP URL when certificate lacks IP SAN | Use DNS URL with DNS SAN, or issue IP SAN if mandatory |
| `CertificateExpiredException` | Leaf or chain certificate expired | Renew/rotate chain cleanly; update trust/monitoring |
| `CertificateNotYetValidException` | Cert not yet active or skewed clock | Check clock/NTP and certificate validity |
| `Algorithm constraints check failed` | Key size or signature algorithm blocked by policy | Reissue compliant cert/key; never disable constraints |
| TLS `protocol_version` | Peer and client disagree on TLS version | Check TLS support; upgrade/align both sides per policy |
| `handshake_failure` | Cipher/protocol, mTLS/client cert, SNI, or policy mismatch | Check TLS debug and server logs; do not guess from "handshake" alone |
| `bad_certificate` / `certificate_required` | Server rejected or demanded client cert | Check mTLS keystore, alias, chain, key usage, and server trust |
| `HTTP 401/403` after TLS | HTTPS succeeded; HTTP/business auth rejected | Check credentials, authorization/WS-Security; do not touch truststore |
| `HTTP 404` on WSDL/SOAP URL | Wrong path/servlet/proxy, not a chain error | Compare WSDL address, gateway route, and context path |
| SOAP Fault after POST | SOAP/XSD/WS-Security/business error | Analyze SOAP Fault and contract; do not blame TLS |
| `SSLPeerUnverifiedException` | Peer identity unverified in TLS session or hostname check failed | Inspect peer/auth policy and root cause |
| Works on laptop, fails in container | Different JDK CA bundle/truststore, clock, DNS/SNI, or proxy | Inspect the actual container/JVM rather than assuming dev parity |
| Fails only after cert rotation | Leaf/chain/SAN/CA changed, stale pool/cache or pinning | Compare new cert, trust anchors; reload contexts/pools cleanly |

Messages vary across Java versions, JSSE providers, and HTTP senders. `WebServiceTemplate` may wrap transport errors in Spring-WS exceptions; always read the **root cause chain**.

### 12.1. Ordered Investigation Flow

~~~mermaid
flowchart TD
  A["SOAP call failed"] --> B{"Did TLS handshake complete?"}
  B -->|"No"| C{"PKIX/path validation?"}
  C -->|"Yes"| D["Check root/intermediate/truststore/clock"]
  C -->|"No"| E{"Hostname / SAN mismatch?"}
  E -->|"Yes"| F["Fix DNS URL or certificate SAN"]
  E -->|"No"| G["SNI, TLS version/ciphers, mTLS, proxy"]
  B -->|"Yes"| H{"HTTP response?"}
  H -->|"401/403/404"| I["HTTP authentication, path, gateway"]
  H -->|"SOAP Fault"| J["SOAPAction, QName, XSD, WS-Security"]
  H -->|"SOAP response"| K["JAXB/XSD/unmarshal, business result"]
~~~

This workflow prevents "upside-down fixes": changing XML namespaces when a certificate is wrong, or importing a CA when the service returned a valid SOAP Fault.

## 13. Lab: Test Certificate with Valid SAN and Hostname Mismatch

A meaningful lab proves **two outcomes**: the same server/certificate is accepted for the matching hostname and rejected for a mismatched hostname, **even when the truststore trusts the certificate**.

### 13.1. Generating a Test-Only Self-Signed Certificate

Use `keytool` to generate a keystore holding a private key/certificate for a local HTTPS server:

~~~bash
keytool -genkeypair \
  -alias local-soap-server \
  -keyalg RSA \
  -keysize 2048 \
  -validity 14 \
  -dname "CN=localhost" \
  -ext "SAN=dns:localhost" \
  -keystore local-soap-server.p12 \
  -storetype PKCS12
~~~

This creates a **short-lived test certificate** carrying only DNS SAN `localhost` (no IP SAN `127.0.0.1`). `keytool` prompts for a password; never use production passwords in labs.

Export the public cert so the test client can trust it:

~~~bash
keytool -exportcert \
  -alias local-soap-server \
  -keystore local-soap-server.p12 \
  -storetype PKCS12 \
  -rfc \
  -file local-soap-server.pem
~~~

Import into a test truststore:

~~~bash
keytool -importcert \
  -alias local-soap-server-test \
  -file local-soap-server.pem \
  -keystore local-client-trust.p12 \
  -storetype PKCS12
~~~

This setup is strictly for **test environments**. Trusting a self-signed leaf as an anchor in a lab is not a pattern for production certificate management.

### 13.2. Running an HTTPS Test Server

Run a real local HTTPS server using `local-soap-server.p12` on port `8443`. In a Spring Boot test app, configure something like:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
    key-store: file:/path/to/local-soap-server.p12
    key-store-type: PKCS12
    key-store-password: ${TEST_TLS_KEYSTORE_PASSWORD}
~~~

This YAML is a **lab sample**; this lesson does not build the full server app. Provide `TEST_TLS_KEYSTORE_PASSWORD` via a safe test secret mechanism and adjust the path. If the SOAP servlet maps to `/ws/*`, the test URL is `https://localhost:8443/ws`.

A server need not implement business SOAP just to test TLS, yet testing **both TLS and SOAP** requires `MessageDispatcherServlet` and matching endpoints/WSDL.

### 13.3. Two Mandatory Checks

**Matching hostname case:**

~~~text
https://localhost:8443/ws
~~~

When the client trusts the test certificate and chain/dates/policy pass, hostname verification sees `DNS:localhost` and accepts it.

**Mismatched hostname case:**

~~~text
https://127.0.0.1:8443/ws
~~~

The certificate contains only `DNS:localhost`, not `IP:127.0.0.1`. A client with proper hostname verification must **reject** this IP connection, even though the truststore trusts the certificate.

If both URLs succeed in the lab with the same certificate, check whether hostname verification was accidentally disabled or an insecure client setting is active. For real TLS policy, verify both chain and hostname on the actual sender, not just an HTTP status code.

### 13.4. Testing with `curl`

~~~bash
curl -v \
  --cacert local-soap-server.pem \
  https://localhost:8443/ws
~~~

And:

~~~bash
curl -v \
  --cacert local-soap-server.pem \
  https://127.0.0.1:8443/ws
~~~

Both may return HTTP 404/405 after TLS if the server does not serve GET `/ws`; the goal of the lab is **separating TLS verification success from HTTP application status**. The second command must fail certificate name matching when `curl` enforces TLS verification. Then repeat with Spring-WS's Java HTTP sender to compare JSSE behavior.

### 13.5. Mock Tests Are Not Enough

`MockWebServiceServer` is great for verifying `WebServiceTemplate` SOAP Body, `SOAPAction`, headers, and responses. However, it typically **opens no real TCP/TLS connections**; a passing mock test does not prove truststores, certificate chains, hostname verification, proxies, or mTLS are correct.

Include **at least one integration test over real HTTPS** with a test server/CA and negative cases (wrong CA, wrong host, expired cert with fixtures) alongside standard SOAP payload tests.

## 14. Proxies, DNS, Redirects, Timeouts, and Certificate Rotation

### 14.1. HTTP CONNECT Proxies and TLS Interception

An enterprise SOAP client may pass through a corporate proxy:

~~~text
Spring-WS client → HTTP CONNECT proxy → TLS with partner host
~~~

When the proxy only tunnels, TLS peer identity must still match the target URL hostname. If the proxy performs **TLS interception** and re-signs certificates with an internal CA, the client sees a different chain. Adding a corporate CA to the truststore is an **approved security/policy decision**, not an automatic fix.

Especially with WS-Security, proxies/gateways may inspect HTTP metadata yet **must not alter signed SOAP parts** without a valid trusted transformation/re-signing mechanism.

### 14.2. DNS, SNI, and Multiple Backend IPs

DNS may return multiple addresses for one hostname. Whether connecting to IP A or IP B, the TLS certificate returned must still be valid for `soap.partner.example`. SNI can determine which certificate a load balancer selects.

If only one backend fails hostname matching, test each IP individually while keeping the **same hostname URL/SNI** using `curl --resolve` in a test environment. Never change the URL to an IP and disable verification to paper over a failover misconfiguration.

### 14.3. Redirects: Never Break the Trust Boundary

WSDL URLs can redirect; SOAP POSTs can also receive redirects, though following redirects with POST bodies/credentials varies by HTTP client. Safe rules:

- Permit redirects only when explicitly supported by the business protocol and sender.
- Never automatically downgrade from `https://` to `http://` on sensitive requests.
- Enforce hostname/certificate verification **on every new HTTPS destination**.
- Never forward Basic auth, bearer tokens, or mTLS identities to another host without authorization.
- Never fetch WSDL/XSD from URLs taken from untrusted SOAP input (SSRF).
- Capture the final redirected URL in tests rather than inspecting only the initial URL.

### 14.4. Which Layer Does a Timeout Belong To?

| Timeout type | Meaning |
|---|---|
| TCP connect timeout | Unable to establish network connection in time |
| TLS handshake timeout | Handshake/certificate exchange did not finish in time; either a dedicated setting or part of connect/read timeout depending on sender |
| HTTP read/socket timeout | Waiting too long for response bytes |
| SOAP/application timeout | Business operation or partner backend is slow |
| Connection pool timeout | Unable to borrow a connection from the pool in time |

Exact timeout APIs depend on `HttpUrlConnectionMessageSender`, HttpComponents senders, and Spring-WS/HTTP client versions. Never assume setting a single "read timeout" bounds the **entire** request end-to-end. After a timeout, the partner may have already processed the operation; retries must consider idempotency.

### 14.5. Certificate Rotation and Expiration

Server certificates may renew or switch CAs before expiring. Operational practices:

1. Monitor expiration of the **live served certificate** across every gateway/backend.
2. Validate SANs and chains on incoming certificates.
3. When switching root/intermediate CAs, plan a controlled truststore update and overlap window.
4. When pinning leaf/public keys, maintain an explicit rotation plan—broken pinning causes outages.
5. Reload or recreate client `SSLContext`s or connection pools as required by your implementation.
6. Verify failover regions/URLs and fresh client JVM/container images.
7. Exercise rotation for both mTLS client identities and WS-Security signing certificates when distinct.
8. Document rollbacks and alert well ahead of expiry.

Do not wait until certificates expire to import a new CA—and equally do not leave revoked or retired trust anchors in truststores forever.

## 15. Testing HTTPS in Java and Spring-WS

### 15.1. Testing the TLS Handshake with `HttpsURLConnection`

Use Java to verify **JSSE itself** inside the app rather than relying solely on OpenSSL from another machine. The helper below uses an `SSLContext` configured with **lab trust anchors** while keeping `HttpsURLConnection`'s **default hostname verifier**:

~~~java
import java.io.IOException;
import java.net.URL;
import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;

public final class TlsProbe {

    private TlsProbe() {}

    public static String verifyConnection(
            String httpsUrl, SSLContext sslContext)
            throws IOException {

        HttpsURLConnection connection =
                (HttpsURLConnection) new URL(httpsUrl)
                        .openConnection();

        connection.setSSLSocketFactory(
                sslContext.getSocketFactory());
        // DO NOT set HostnameVerifier = (host, session) -> true.

        connection.setConnectTimeout(3000);
        connection.setReadTimeout(3000);

        try {
            connection.connect(); // Triggers TLS connection/handshake.
            return connection.getCipherSuite();
        } finally {
            connection.disconnect();
        }
    }
}
~~~

Key points:

- `setSSLSocketFactory(...)` scopes `SSLContext` to **this connection**, avoiding JVM-wide `SSLContext.setDefault(...)`.
- Standard `HttpsURLConnection` performs hostname verification unless overridden unsafely elsewhere.
- Reading the cipher suite after handshake **does not validate SOAP payloads**, yet confirms TLS succeeded with the peer through JSSE itself.
- This is an integration-test probe. In real SOAP clients, configure the **message sender** to use `SSLContext` via the sender's API.
- Constructing URLs from untrusted input risks SSRF; in production, endpoint URLs must come from an approved allowlist/configuration.

### 15.2. Identity Test Matrix

When the section 13 lab serves HTTPS with cert `DNS:localhost`, test:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLException;
import org.junit.jupiter.api.Test;

class SoapTlsIdentityTest {

    // testTrustContext() loads the lab's local-client-trust.p12.
    // Implement in test fixtures and NEVER commit literal
    // passwords in the repository.
    private final SSLContext tls = testTrustContext();

    @Test
    void matchingDnsNameIsAccepted() {
        assertDoesNotThrow(() ->
            TlsProbe.verifyConnection(
                "https://localhost:8443/ws", tls));
    }

    @Test
    void ipWithoutIpSanIsRejected() {
        assertThrows(SSLException.class, () ->
            TlsProbe.verifyConnection(
                "https://127.0.0.1:8443/ws", tls));
    }
}
~~~

**Test prerequisites:** HTTPS server running, certificate trusted via `testTrustContext()`, hostname verifier intact, port and DNS right. `testTrustContext()` is an illustrative helper; you can back it with `PartnerTlsContexts.createServerTrustContext(...)` from section 8 and the test truststore. Do not run this test without starting the live HTTPS fixture.

An `SSLException` in the negative test must be **verified for root cause**: rejection due to wrong SAN is the goal, not an expired cert, missing trust anchor, or stopped server. `assertThrows` alone is not enough to prove the hostname verifier caught it; inspect the root cause/logs in the test setup.

### 15.3. Testing SOAP After TLS Succeeds

Against a server running `MessageDispatcherServlet` and a Spring-WS endpoint:

~~~java
Object response = webServiceTemplate.marshalSendAndReceive(
    "https://localhost:8443/ws",
    requestRoot,
    new SoapActionCallback("urn:example:orders:v1/GetOrder"));
~~~

Passing tests should also verify:

- WSDL/`soap:address`, `SOAPAction`, and payload QName match.
- XSD/JAXB marshalling and unmarshalling work cleanly.
- SOAP version and HTTP `Content-Type` match the binding.
- No redirects downgrade to HTTP or hit unapproved hosts.
- When mTLS/WS-Security is required, client certificates and SOAP signatures are genuinely verified.
- Requests violating XSD or carrying invalid security tokens fail with the proper errors.

Before invoking SOAP, attach an **HTTP sender configured with the test `SSLContext`**. The call snippet above does not create or install an `SSLContext` by itself.

### 15.4. Mock SOAP Tests Do Not Replace HTTPS Tests

| Test kind | Proves | Does not prove |
|---|---|---|
| `MockWebServiceServer` | SOAP Body, Action, Headers, marshalling, mocked responses | Real DNS, TCP, CA trust, SAN, TLS/mTLS |
| XSD/JAXB unit tests | Schema, QName, data types | HTTPS identity |
| `TlsProbe` over local HTTPS | JSSE trust/hostname validation with test cert | SOAP request/response contract |
| Spring-WS integration test over HTTPS | TLS + servlet + SOAP request/response | Every production partner policy |
| Partner sandbox endpoint test | Real config, WSDL/WS-Security interoperability | All production edge cases if data/region/certs differ |

A thorough test plan includes **both positive and negative tests**. If tests only prove "connections succeed," someone replacing `HostnameVerifier` with `-> true` can slip past undetected.

## 16. Case Study: Outage After a Partner Rotates Certificates

### 16.1. Context

A Spring Boot application uses `WebServiceTemplate` to call:

~~~text
https://api.partner.example/soap/orders
~~~

The partner swaps gateways and certificates. Afterward, roughly half of all requests fail with `SSLHandshakeException`, while the other half succeed. An operator suggests temporarily "disabling certificate validation to restore stability."

**Do not** do that. Gather target-by-target evidence first:

1. Check which IPs DNS returns and which endpoints are failing.
2. Against each IP, keep host `api.partner.example` and SNI intact using `curl --resolve` or OpenSSL with `-servername`.
3. Compare certificate chains, SANs, expiry, and trust anchors across gateways.
4. Check whether gateways/backends share the same TLS policy, whether an intermediate is missing, or whether a default virtual host cert is served.
5. Check the Java runtime truststore and client connection pool: is the process holding stale contexts/trust state?
6. Run a negative test with a different hostname to verify the verifier is still enforced.

### 16.2. Example Root Cause

Gateway A serves:

~~~text
SAN: DNS:api.partner.example
Chain: leaf -> intermediate-v2 -> approved-root
~~~

Gateway B serves:

~~~text
SAN: DNS:internal-gw.partner.example
Chain: leaf -> intermediate-v2 -> approved-root
~~~

Both have valid chains, yet **Gateway B fails hostname verification** for the public URL. Adding intermediates/roots to the truststore **cannot fix a wrong SAN**. The proper fix is the partner configuring Gateway B with a valid certificate for `api.partner.example`, or fixing routing/SNI per contract.

Another case: both SANs match, yet B omits the intermediate certificate. Fix the server's certificate chain config—never disable the hostname verifier.

### 16.3. Deliverables

- Root cause: specify chain, hostname, SNI, mTLS, or TLS policy—never just "SSL error."
- Evidence: host/SNI/IP, subject/issuer/SAN, and verification result—**never collect private keys**.
- Layer-appropriate fix: gateway certificate, intermediate chain, approved truststore, or client config.
- Regression tests: successful SOAP call, wrong-host rejection, wrong-CA rejection, expired cert test where fixtures exist, and WS-Security signature if used.
- Monitoring: certificate expiry, TLS handshake failure rate, and errors per region/gateway.
- Rollback/rotation plan: controlled support for old/new chains without resorting to trust-all.

If anyone proposes switching the URL to `https://10.x.x.x` and disabling hostname verification, demand a **proper DNS name and valid certificate**, or an approved mTLS/proxy design. Never trade away identity checks to hide infrastructure bugs.

## 17. Practice Exercises and Answers

### Exercise 1 — Valid Trust Chain, Wrong SAN

A client calls `https://orders.partner.example/ws`. The server returns a certificate signed by a CA the client trusts, with SAN `DNS:billing.partner.example` only. May the connection proceed?

**Answer:** No. A valid PKIX trust chain does not mean the certificate matches hostname `orders.partner.example`. Fix the certificate SAN or contract URL—never disable the hostname verifier.

### Exercise 2 — Calling an IP Instead of DNS

A client works against `https://soap.partner.example/ws`. Ops changes the URL to `https://198.51.100.20/ws` to "avoid DNS issues." The certificate lists only `DNS:soap.partner.example`. Why does it fail?

**Answer:** The new URL uses an IP literal, requiring a matching IP SAN. Do not disable validation; restore the DNS URL, fix DNS, or deploy an IP-SAN certificate per policy. `198.51.100.20` is a documentation IP, not a real target.

### Exercise 3 — Custom JVM Truststore Breaks Other Services

After setting `-Djavax.net.ssl.trustStore=partners.p12`, the SOAP client to Partner A succeeds, while a REST client to public service B suddenly fails with `PKIX`.

**Answer:** A custom truststore can replace the process's default trust anchors. Build a complete root set or use per-client `SSLContext`/HTTP senders—never trust-all and never mutate global properties per request.

### Exercise 4 — Root Trusted, Server Missing Intermediate

The truststore holds the root CA, and the server's leaf was issued by an intermediate CA, yet the server omits the intermediate. Why can path building fail?

**Answer:** The client lacks the intermediate link needed to chain the leaf up to the root. Have the server send the full intermediate chain or configure a compliant cert-path policy; never assume every JVM fetches intermediates over the Internet.

### Exercise 5 — mTLS Differs from WS-Security

A partner requires mTLS and a signed SOAP Body. You configure the client certificate successfully, TLS accepts the SOAP POST, yet a SOAP Fault reports a missing signature. Is that a contradiction?

**Answer:** No. mTLS proves client identity on the transport connection, while WS-Security signs the message. Configure both per policy and verify the respective keys/identities.

### Exercise 6 — WSDL over HTTPS, SOAP Endpoint over HTTP

The client downloads the WSDL over `https://partner.example/ws/orders.wsdl`, yet `soap:address` inside is `http://internal.example/ws`. Can you assume SOAP traffic is protected by HTTPS?

**Answer:** No. The **WSDL** download URL and the **SOAP POST** destination URL can differ. Verify the live URL `WebServiceTemplate` uses and update contract/proxy settings to enforce HTTPS per policy.

### Exercise 7 — `curl` Passes, Java Fails

`curl --cacert partner-ca.pem` fetches the WSDL cleanly, while the Java SOAP client throws PKIX. What should you do?

**Answer:** Check the actual Java runtime/truststore, CA chain, SNI/hostname, and TLS debug output. `curl` may use a different CA bundle, TLS backend, or policy than JSSE. Never treat `curl` success as proof Java is configured right.

### Exercise 8 — Disabling Hostname Verifier in Tests

A test only asserts `https://localhost:8443` returns HTTP 200. A developer installs an always-true hostname verifier to make it pass. Why is this test unsafe?

**Answer:** The test has no negative hostname case, so dropping identity checks goes undetected. Generate a test cert with `DNS:localhost`, trust it properly, and assert `https://127.0.0.1:8443` is rejected when no IP SAN exists.

### Exercise 9 — Is a TLS Handshake Failure a SOAP Fault?

The app receives `SSLHandshakeException` before the server verifies certificates. Should you edit `SoapFaultMappingExceptionResolver` on the server?

**Answer:** No. A TLS handshake failure occurs at the transport/certificate layer before the SOAP endpoint or Fault resolver runs. Fix TLS config or server certificates; a fault resolver cannot emit a SOAP Fault for a failed HTTPS handshake.

### Exercise 10 — Certificate Rotation and Truststores

A partner announces migrating from CA A to CA B in two weeks. The client currently trusts only CA A. How do you prepare?

**Answer:** Verify CA B out-of-band, inspect SANs/chains/policies, update the truststore or isolated `SSLContext` under change control, plan an overlap window and connection pool reload, test both old and new chains before cutover, and retire the old trust anchor per approval workflow.

### Exercise 11 — SSL Debug Logs from Client

To diagnose an issue, a developer enables TLS debug in production and emails the raw logs to the partner. What concerns arise?

**Answer:** Logs may reveal certificate chains, internal endpoints, algorithms, and internal metadata. Sample sparingly, redact sensitive details, minimize debug duration, restrict access, and share only what is necessary for diagnosis.

### Exercise 12 — Revocation

A company mandates rejecting revoked certificates. Can you assert Java always hard-fails by default when an OCSP responder is unreachable?

**Answer:** No. Design and test the revocation policy (CRL/OCSP, caching, soft- vs. hard-fail, stapling where available) against your JDK/provider, security requirements, and real network reachability.

## 18. HTTPS Implementation Checklist for Spring-WS SOAP Clients

### Trust and Hostname Verification

- [ ] SOAP URLs enforce HTTPS per policy; no sensitive payloads sent over plain HTTP.
- [ ] Verified exact **runtime JVM** and HTTP message sender in use.
- [ ] Server certificate chain leads to an approved trust anchor.
- [ ] Server presents required intermediate CA certificates.
- [ ] Certificates are within validity dates and comply with algorithm/key-usage policies.
- [ ] DNS SAN/IP SAN matches the **actual URL host**; never rely on CN alone.
- [ ] No `TrustManager` bypassing `checkServerTrusted`.
- [ ] No always-true `HostnameVerifier` or disabled endpoint identity checking.
- [ ] With custom `SSLContext`, the sender still enforces hostname verification.
- [ ] SNI/virtual-host certificates are accurate across every gateway/IP.
- [ ] Revocation policy explicitly defined and tested rather than assuming JVM defaults.
- [ ] Certificates never imported blindly just to silence PKIX errors.

### Keystores, mTLS, Transport, and Operations

- [ ] Truststore (verifying server) kept distinct from keystore (client private key).
- [ ] mTLS certificates/keys/chains managed via secret manager with tight file permissions.
- [ ] TLS signing identity separated from WS-Security message signing identity.
- [ ] Truststore/keystore passwords absent from source, logs, and public CLI args.
- [ ] Per-partner clients isolate trust/identity configs where needed.
- [ ] HTTP sender timeouts, proxies, pools, and TLS settings match dependency versions.
- [ ] Redirects controlled; never downgrade HTTPS → HTTP or leak credentials to new hosts.
- [ ] Certificate rotation, expiry alerts, and reload/rollback have clear owners.
- [ ] Proxy → backend connections also enforce proper TLS policy if required.
- [ ] WSDL `soap:address` and all XSD/import URLs verified from the client perspective.
- [ ] No unnecessary logging of SOAP Bodies, tokens, private keys, TLS secrets, or internal certs.

### Testing

- [ ] Java TLS integration test proves matching hostnames are accepted.
- [ ] Java TLS negative test proves mismatched hosts and untrusted CAs are rejected.
- [ ] Tests cover expired certs, missing intermediates, and mTLS rejection where applicable.
- [ ] SOAP Body, `SOAPAction`, JAXB, and XSD tested separately with `MockWebServiceServer`.
- [ ] SOAP request/response tested over **real** HTTPS, not mocks alone.
- [ ] WS-Security signed/tampered messages and authorization tested per policy.
- [ ] Failover gateways, container runtimes, and cert rotation tested.
- [ ] Timeouts/retries/idempotency tested, separating TLS exceptions from SOAP Faults.
- [ ] Security debug/logging scoped and purged per policy.

**Remember:** A secure SOAP client needs more than a URL starting with `https://`. It must **validate the certificate path and trust anchor**, **verify the SAN matches the target hostname**, and protect TLS/mTLS configuration inside the HTTP sender. In Spring Web Services, HTTPS secures the **transport channel**, SOAP/XSD/JAXB enforces the data contract, and WS-Security adds policy-driven **message security**. Enterprise compatibility is proven only when negative TLS tests, real SOAP integration, and certificate rotation are all verified under control.
