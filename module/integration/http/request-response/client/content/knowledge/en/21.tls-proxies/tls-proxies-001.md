# HTTPS, Server Certificates, and Trust Chains

An Orders application calls `https://inventory.example/api/stocks/SKU-42` using an HTTP client. The source code already uses an `https://` URL, yet the connection can still fail with `SSLHandshakeException: PKIX path building failed`, `certificate_unknown`, or `No subject alternative DNS name matching ... found`. Conversely, a "quick fix" that disables certificate validation can cause the application to send Basic credentials, a Bearer token, or order data to **a spoofed server**. Therefore, HTTPS is only truly trustworthy when the HTTP client **verifies the server certificate, service name, trust chain, and TLS policy** before exchanging sensitive data.

This lesson belongs to the **TLS and Proxies** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In line with the goal of designing a reliable HTTP client—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection pooling, and testing network failures—we will systematically cover the TLS handshake, X.509 certificate chains, root/intermediate CAs, trust anchors, SAN/hostname verification, Java truststores and keystores, TLS over proxies, configuring JDK HttpClient / Spring RestClient / WebClient, managing certificate rotation, and testing anomalous network scenarios.

> **Core Principle:** HTTPS is not merely HTTP running over port 443. The client must verify the **right server** through PKIX path validation and service identity, while also controlling every hop through gateways/proxies. **Never disable certificate validation or hostname verification to work around environment errors.**

The hostnames `inventory.example`, `orders.example`, and the illustrative certificate paths are not real servers or secrets. Examples target Java 21, or Java 17+ where APIs support it; Spring/Netty require compatible versions. Public TLS certificate requirements may change over time; when deploying to production, verify against the current baseline.

## 1. Operational Scenario: GET Succeeds Locally, Fails in Production

In the development environment, Inventory returns JSON as expected:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

In production, the Java client throws:

~~~text
javax.net.ssl.SSLHandshakeException:
    PKIX path building failed:
    unable to find valid certification path to requested target
~~~

This is not a `404`, `503`, or JSON decoder error: the TLS handshake **failed to establish an authenticated channel**, so there is usually no HTTP response from the origin. Possible causes include:

- The server presents a leaf certificate without sending the required intermediate CA.
- The matching root CA does not exist in the JVM/HTTP client's truststore.
- The organization uses an internal CA, while the client still trusts only public roots.
- A TLS inspection proxy replaces the server certificate with a certificate signed by a corporate CA.
- The certificate chain is out of order, has invalid key usage/basic constraints, or has expired.
- The Java runtime uses a different truststore than the operator assumes.

Another error:

~~~text
javax.net.ssl.SSLHandshakeException:
    No subject alternative DNS name matching inventory.example found
~~~

In this case, the signing CA may be **trusted**, but the certificate was **not issued for the host name being called**. Adding the CA to the truststore will not fix a name mismatch. Disabling hostname verification opens the door for a server holding a valid certificate for **a different host** to impersonate Inventory.

### 1.1. Four Questions to Answer

For every HTTPS request:

1. **Who are we calling?** What scheme/hostname/port does the URL have, and has it passed through a proxy or redirect?
2. **What proof does the server present?** The leaf certificate and X.509 chain, public key, SAN, validity period, and EKU.
3. **On what basis does the client trust it?** Which root/intermediate trust anchors are configured, and what are the algorithm/CA constraints and revocation policies?
4. **What does the channel protect after the handshake?** Are HTTP headers and body encrypted all the way to the intended TLS endpoint, and what happens on hops behind a gateway?

Do not answer questions 2–3 simply with "the website opens on my machine": browsers, the JDK, container runtimes, proxies, and native Netty may use **different trust material**.

## 2. HTTPS in HTTP Client Architecture

HTTPS is typically HTTP running inside a TLS connection to an authenticated peer. For HTTP/1.1 or HTTP/2 over TLS:

~~~mermaid
flowchart LR
    A["Orders HTTP client"] --> B["DNS / routing / TCP"]
    B --> C["TLS handshake"]
    C --> D{"PKIX chain + service identity valid?"}
    D -->|No| X["Fail closed: SSLHandshakeException / validation error"]
    D -->|Yes| E["TLS record layer established"]
    E --> F["HTTP request headers + body"]
    F --> G["Inventory HTTP response"]
~~~

Under this model, the TCP connection may open successfully while the TLS handshake fails. Therefore, **TCP connect timeout** and **TLS handshake timeout** are not the same thing. Similarly, an HTTP response timeout occurs after the application exchange begins, which can differ from the timeout during TLS authentication.

### 2.1. How Far Does HTTPS Protect Data?

| Component | Within a TLS connection to the intended endpoint | What is not guaranteed |
| --- | --- | --- |
| HTTP method, path, headers, body | Typically encrypted and integrity-checked in TLS application data | A TLS terminator can read them; data can leak into application logs |
| DNS lookup | Not automatically encrypted by HTTPS TLS | Resolvers/observers may see the host depending on topology; requires a separate DNS policy |
| TCP IP address/port | Still required for routing | Does not hide the destination IP from network infrastructure |
| SNI in traditional TLS ClientHello | May expose the hostname in plaintext | ECH is only available where infrastructure supports it; not on by default |
| HTTP status/body | Protected by TLS on that hop | Not protected if a proxy decrypts and forwards plain HTTP |
| Server identity | Verified by chain + service name | Does not automatically authenticate the user without app auth/mTLS |

TLS protects **the transport link to the TLS peer**; it does not replace access token checks, request authentication, authorization, SSRF protection, retry handling, or business correctness.

## 3. TLS 1.2, TLS 1.3, and Handshake Steps to Understand

TLS uses asymmetric cryptography/signatures during authentication and key exchange, then uses symmetric AEAD keys to protect data. TLS 1.3, defined in [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446), simplifies the handshake, removes several legacy mechanisms, and encrypts more handshake messages than TLS 1.2.

Typical TLS 1.3 flow (with record/extension details omitted):

~~~mermaid
sequenceDiagram
    participant C as HTTPS client
    participant S as Inventory TLS server
    C->>S: ClientHello (supported versions, key share, SNI, ALPN)
    S-->>C: ServerHello (selected version/key share)
    Note over C,S: Both sides compute handshake traffic keys
    S-->>C: EncryptedExtensions
    S-->>C: Certificate (leaf + possibly intermediates)
    S-->>C: CertificateVerify (proves private key ownership)
    S-->>C: Finished
    Note over C: Verify PKIX path + hostname + policy
    C->>S: Finished
    Note over C,S: HTTP application data protected by TLS
    C->>S: GET /api/stocks/SKU-42
    S-->>C: 200 application/json
~~~

A certificate is **not a private key**. The server sends the public-key certificate (and appropriate intermediate chain); the private key **must remain** on the server or in an HSM/key vault and is used to prove ownership of the certificate via the handshake signature.

### 3.1. Handshake Terminology

| Term | Role | Notes |
| --- | --- | --- |
| `ClientHello` | Supported TLS versions, key share, SNI, ALPN, etc. | Client proposes policy; server selects from the compatible set |
| `ServerHello` | Determines key exchange parameters | Does not mean server identity has been verified |
| `Certificate` | Presents the chain for client evaluation | Leaf usually comes first, followed by intermediates; root does not have to be sent |
| `CertificateVerify` | Proves the peer possesses the corresponding private key | Does not replace SAN/chain verification |
| `Finished` | Confirms handshake integrity | Does not guarantee application authorization without app auth |
| SNI | Hints the target hostname when multiple TLS sites share an IP | Not proof of server identity |
| ALPN | Negotiates the application protocol such as `h2` / `http/1.1` | Does not select HTTP/2 if the peer/proxy does not support it |
| TLS session resumption | Allows resuming a session conditionally | Does not bypass required client certificate/security policies |

### 3.2. Do Not Re-enable Legacy Protocols

Modern systems should prefer **TLS 1.3** and allow **secure TLS 1.2** where compatibility is still required; never enable SSLv3, TLS 1.0, or TLS 1.1 to "fix a handshake" in production. Cipher lists, key exchange/signature algorithms, JDK security providers, and organizational baselines must be managed consistently.

Do not force every HTTP client to use TLS 1.3 only without first checking legitimate upstreams, proxies, and consumers; security upgrades must be paired with compatibility testing and a rollout plan.

## 4. What Components Make Up an X.509 Certificate?

An X.509 server certificate is a **digitally signed** document binding a public key to identifiers and policies verified by a CA. Common fields:

| Field / extension | Example | Purpose |
| --- | --- | --- |
| Subject | `CN=inventory.example` | Descriptive info; **do not use CN instead of SAN for modern DNS hostname verification** |
| Issuer | `CN=Example Intermediate CA` | CA that signed and issued this certificate |
| Subject Public Key Info | RSA/ECDSA public key | Public key used to verify signatures/handshake per protocol |
| Serial Number | CA-assigned serial number | Identifies the certificate within the issuer scope; used in revocation |
| Not Before / Not After | Validity date range | Certificate is invalid outside the policy-permitted window |
| Subject Alternative Name (SAN) | `DNS:inventory.example`, `IP:192.0.2.10` | Service identifiers used for hostname/IP verification |
| Basic Constraints | `CA:FALSE` (leaf), `CA:TRUE` (CA) | Distinguishes whether the certificate is permitted to sign CA/other certs |
| Key Usage | digitalSignature / keyCertSign | Restricts permitted key purposes |
| Extended Key Usage (EKU) | `serverAuth` | Indicates certificate is suitable for TLS server authentication |
| Authority Key Identifier | Issuer's key identifier | Aids chain building and identifying the signing CA |
| Subject Key Identifier | Key identifier | Aids path construction |
| Authority Information Access (AIA) | Issuer URL / OCSP URL depending on cert | Helps locate issuer or status; runtimes are not guaranteed to fetch it automatically |
| CRL Distribution Points | URL to CRL | Revocation checking when enabled by policy |

**Containing `CN=inventory.example` is not enough to accept a certificate:** it must be valid with respect to chain, SAN, validity window, KeyUsage/EKU, algorithm policy, and service name. Two certificates with the same hostname may belong to different trust boundaries if their trust anchors differ.

### 4.1. Public Certificate and Private Key Are Not the Same File

~~~text
server.crt / fullchain.pem   -> public leaf cert + intermediate certs
server.key                  -> private key (must be kept secret)
ca.crt                     -> root/intermediate CA public certificate
server-keystore.p12         -> may contain private key + certificate chain
client-truststore.p12       -> typically contains trusted certificates, no server private key needed
~~~

File names/extensions are only conventions: PEM is a text-based encoding/container that can hold a certificate or a private key; PKCS#12 (`.p12`/`.pfx`) is a container typically password-protected with multiple entries. Never send `server.key` to an HTTP client to "make it trust the server."

## 5. Trust Chain: Leaf → Intermediate → Root

Common PKI model:

~~~mermaid
flowchart TD
    R["Root CA / trust anchor\nconfigured in client truststore"]
    R -->|"signs certificate"| I["Intermediate CA\nCA:TRUE, keyCertSign"]
    I -->|"signs certificate"| L["Leaf server certificate\nSAN: DNS:inventory.example\nEKU: serverAuth"]
    L --> S["Inventory TLS server\nholds leaf private key"]
~~~

**The signing direction is Root → Intermediate → Leaf**; when a client builds a trust path, it typically starts from the received server leaf and verifies each issuer back to an **accepted trust anchor**. A root may be self-signed and usually **does not need to be sent by the server**; the client must possess the trusted anchor according to its policy.

### 5.1. What Must the Server Send?

The server typically sends the **leaf** along with the required **intermediates** in the certificate chain. Some clients can fetch intermediates via AIA/cache, but you must not assume every JVM, container, or proxy will automatically download missing CA certificates. Properly configuring `fullchain.pem` on the server/gateway reduces `PKIX path building failed` errors.

Notes:

- Do not confuse the certificate chain **presented by the peer** with the certificate path **built and verified by the client**; path validation may select a different trust anchor when cross-signing is present.
- Cross-signed intermediates/roots can yield multiple paths, varying by truststore and JDK security policy.
- A server sending a self-signed certificate does **not** make the client automatically trust it; a self-signature does not create a trust anchor.
- Do not import arbitrary self-signed leaf certificates into the JVM global truststore just to "make it pass" without assessing ownership, rotation, and scope.

### 5.2. What Makes a Chain Valid?

Under PKIX path validation ([RFC 5280](https://www.rfc-editor.org/rfc/rfc5280)), the client must verify multiple conditions, not just "the signature hash matches":

1. A path exists from the leaf to a trusted anchor.
2. The certificate signature on every link is valid.
3. Basic Constraints and path length constraints of intermediate CAs are valid.
4. Key Usage/EKU and algorithms/keys satisfy the client's policy.
5. Relevant certificates are within their validity window at verification time.
6. Name constraints, policy constraints, and critical extensions are processed properly.
7. Revocation/policy validation passes when configured and applicable.
8. **Service identity** (hostname/IP) of the leaf matches the URI being connected to under the appropriate rules.

A certificate chain whose **CA is trusted** but whose **name does not match** must still be rejected. A certificate whose name matches but is signed by an untrusted CA must also be rejected.

## 6. Trust Anchors, Truststores, and Keystores in Java

### 6.1. A Truststore Is the Client's Set of Trust Bases

In JSSE, `TrustManager` evaluates the certificate presented by the peer. `TrustManagerFactory` can be initialized from a `KeyStore` containing trust material. Trust anchors may be OS/JDK root CAs, an organization's private truststore, or PKIX parameters depending on the runtime.

~~~text
JDK HttpClient
    -> JSSE SSLContext
       -> TrustManagerFactory / X509TrustManager
          -> truststore entries / trust anchors
             -> PKIX chain validation
                -> hostname/service identity check
~~~

In Java, the `KeyStore` API name can be misleading: it is a **container API** that can hold trusted cert entries **or** private-key entries. By operational purpose:

- **Client truststore**: contains the CAs/certificates the client trusts when verifying a TLS server.
- **Server keystore**: contains the private key and cert chain the server uses during the handshake.
- **mTLS client keystore**: contains the client private key and cert chain for client certificate authentication.

There is no rule saying "truststores only use `.jks`, keystores only use `.p12`." JKS and PKCS#12 are formats; the function depends on the entries and how they are configured.

### 6.2. Default Truststore vs. Custom Truststore

Java typically uses trust material via `javax.net.ssl.trustStore` or the runtime's `cacerts` file according to JSSE defaults. Container images, runtime distributions, JDK vendors, and custom `SSLContext` configurations can change the trust source. **Do not assume** that because a browser trusts a site, the running JVM trusts it too.

If you create an `SSLContext` with a **custom truststore containing only a corporate root**, you may unintentionally **replace** the default public CA roots. HTTPS calls to public services can then fail even if they previously worked. Decide intentionally:

| Policy | When to use | Risk |
| --- | --- | --- |
| Default JDK trust anchors | Public HTTPS endpoints matching the baseline | Older JDKs may lack newer CAs |
| Custom truststore for Inventory only | Internal service signed by a private CA | Must manage roots/rotation and separate clients |
| Combined public + private roots | One client genuinely needs both | Expands trusted CA set; must review blast radius |
| Trust a specific leaf certificate | Constrained environments/special controls | Cert rotation can cause outages; not equivalent to hostname pinning |
| Trust-all/disable validation | **Never use in production** | Loses server authentication; vulnerable to MITM |

When changing trust roots, avoid arbitrarily setting global JVM `-Djavax.net.ssl.trustStore=...` if the application has multiple dependencies with different trust requirements. A client-specific `SSLContext` or connector controls the scope.

### 6.3. Public CA vs. Private CA Servers

An Internet endpoint typically presents a certificate chaining up to a **publicly trusted CA** in the corresponding trust stores. An internal service may use a **private CA** not present in public roots; in that case, the client must be provisioned with the private root (or appropriate CA) through an authenticated distribution mechanism.

"Self-sign a leaf certificate and import it into the client" can be used in controlled tests, but production should generally use an internal CA with clear issuance, rotation, revocation, and audit processes. Never copy a self-signed PEM from an untrusted email/chat and import it JVM-wide.

## 7. SAN and Hostname Verification: Trusting the CA Is Not Enough

An HTTPS call to `https://inventory.example` must verify that the certificate **was issued for the exact name `inventory.example`**. Modern service identity principles are described in [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): use appropriate identifiers in the `subjectAltName` extension and do not rely on the Subject's `Common Name` as a DNS identity fallback.

Example certificate:

~~~text
Subject: CN=inventory.example
X509v3 Subject Alternative Name:
    DNS:inventory.example
    DNS:inventory.internal.example
Extended Key Usage:
    TLS Web Server Authentication
~~~

When calling `https://inventory.example/...`, the client compares the reference identity from the URI against `DNS:inventory.example`. If only `CN=inventory.example` is present without a matching DNS SAN, RFC 9525-compliant design does not treat CN as a substitute.

### 7.1. Hostname Matching Table

| Reference identity in URL | Leaf SAN | Expected |
| --- | --- | --- |
| `inventory.example` | `DNS:inventory.example` | Match |
| `inventory.example` | `DNS:pricing.example` | **Reject** |
| `api.example` | `DNS:*.example` | May match valid single-label wildcard |
| `api.dev.example` | `DNS:*.example` | Does **not** match multiple levels |
| `example` | `DNS:*.example` | Does **not** match base domain |
| `inventory.example` | Only `CN=inventory.example`, no SAN | Do not rely on CN fallback per RFC 9525 |
| `192.0.2.10` | `IP:192.0.2.10` | May match when properly issued IP cert |
| `192.0.2.10` | Only `DNS:inventory.example` | Does **not** match IP literal |

Detailed matching algorithms follow client policy/RFCs, especially for internationalized domain names and canonicalization. Never hand-roll hostname verification with `String.endsWith(".example")` or substring checks; use the TLS stack's validation and test with real certificates.

### 7.2. Wildcard Certificates and Scope

A wildcard like `*.example` matches **only a single leftmost label**, such as `api.example`, and does not match `a.b.example` or the base `example`. Broad wildcards increase the blast radius if the private key is compromised; avoid sharing one wildcard private key across all services unnecessarily.

Issue certificates tight to application boundaries, and separate keystores and private key read permissions per workload. A gateway may use a wildcard cert at the edge, but that does **not** verify backend certificates or give the backend mTLS automatically.

### 7.3. Connecting by IP with a Domain Host Header

A common operational mistake:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
~~~

If the Java client's URI is actually `https://192.0.2.10`, the reference identity for TLS verification may be the **IP literal 192.0.2.10**, not the hostname in the HTTP `Host` header. Changing the `Host` header does not automatically change the hostname used for TLS verification/SNI. The right approach is normally to call `https://inventory.example` and configure DNS/routing to the desired IP; if an IP literal must be used, the certificate needs an appropriate IP SAN and the transport must be designed accordingly.

### 7.4. SNI Is Not Server Authentication

SNI (*Server Name Indication*) lets the client hint the hostname to the TLS server so it can select the right certificate when multiple domains share an IP. A server can return any certificate; **the client must still verify** the chain and SAN. When SNI is missing or wrong, the server may send a default certificate that does not match the name, and the client must reject it.

Do not "fix" a mismatch by skipping the hostname check, because doing so turns certificate misselection into an unauthenticated channel to the wrong target.

## 8. Expiration, Algorithms, and Certificate Issuance Policies

### 8.1. Not Before / Not After

The client verifies the certificate against the appropriate validity window. If the JVM/host clock drifts significantly, a newly issued certificate can appear "not yet valid" or an expired certificate can be misused. Synchronize time using a trusted source and monitor clock drift.

| Condition | Impact |
| --- | --- |
| `NotBefore` in the future | Not yet permitted for use at verification time |
| `NotAfter` in the past | Expired certificate |
| Valid dates but wrong SAN | Must still reject |
| Valid dates but untrusted CA | Must still reject |
| Valid dates but wrong KeyUsage/EKU | May be rejected by PKIX/TLS policy |
| Valid dates but weak algorithm/key | Rejected by JDK/provider policy |
| Valid dates but revoked | Depends on revocation information/method the client policy can verify |

### 8.2. Public TLS Certificates Have Separate Validity Limits

As of **2026-12-11**, the [CA/Browser Forum TLS Baseline Requirements v2.3.2, dated 2026-12-03](https://cabforum.org/working-groups/server/baseline-requirements/requirements/), mandate a **maximum validity of 200 days** for subscriber certificates **issued from 2026-03-15 until before 2027-03-15**. Subsequent milestones in the document are **100 days** from 2027-03-15 until before 2029-03-15, and **47 days** starting 2029-03-15.

**Scope:** these are Baseline Requirements for **publicly-trusted TLS server certificates** within the applicable ecosystem, not a universal mandatory limit for every internal private PKI. CA issuance rules and root program policies must be checked at deployment time. Do not assume a 365-day private CA certificate automatically violates public CA Baseline Requirements.

Operational consequence: **automated certificate renewal and distribution** are increasingly critical. Do not wait until the exact `NotAfter` date to schedule replacement; monitor the expiration window, test the new version, keep safe rollback, and verify the chain and SAN after every rotation.

### 8.3. Key Usage and Extended Key Usage

A server certificate must have usages appropriate for TLS authentication. Key fields:

- `BasicConstraints CA:FALSE` for standard leaf certificates.
- `KeyUsage digitalSignature` where appropriate for the handshake/key type.
- `ExtendedKeyUsage serverAuth` when EKU is declared for a TLS server.
- Intermediate CAs must be permitted to sign CA certificates via `CA:TRUE`/`keyCertSign` and applicable constraints.

Do not use a `clientAuth`-only certificate as a server cert when provider policy requires `serverAuth`. Do not fix it by removing EKU validation; reissue the leaf cert with the proper usage.

## 9. Revocation: An Unexpired Certificate Is Not Necessarily Trustworthy

A CA may revoke a certificate before `NotAfter` due to private key compromise, misissuance, loss of domain ownership, or other events. Two common mechanisms:

| Mechanism | Concept | Dependencies |
| --- | --- | --- |
| CRL (*Certificate Revocation List*) | CA publishes a list of revoked serials | URL/distribution/cache/large list size |
| OCSP (*Online Certificate Status Protocol*) | Queries status for a specific certificate | Responder availability, privacy/cache |
| OCSP stapling | Server provides a signed OCSP response during handshake when supported | Server/CA/TLS/client policy |

A Java HTTP client is **not guaranteed by default** to query OCSP/CRL online simply because it uses `https://`. Enabling, checking, soft-fail/hard-fail behavior, caching, and timeouts depend on JSSE/provider, PKIX configuration, OS, or gateway. For high-security requirements, define a **specific revocation policy** and write integration tests for unavailable/revoked states.

### 9.1. Revocation Timing and Availability

If an OCSP responder is unreachable:

- **Soft-fail** may allow the connection to proceed when revocation status is unknown, prioritizing availability.
- **Hard-fail** rejects when status cannot be verified, prioritizing security at the risk of outage.

No single choice fits every system; weigh the threat model, OCSP/CRL dependencies, and latency budget. If an organization uses a private CA with short-lived certificates and tight rotation, it may have custom workflows; do not assume "short-lived certs" completely replace key compromise handling.

### 9.2. Do Not Confuse CA Trust with "Not Revoked"

A trust path to a root can be valid while the leaf has been revoked. Conversely, if the truststore lacks the root, an OCSP "good" response does not create a trust path. **Chain building, hostname verification, and revocation are complementary checks**, not substitutes for one another.

## 10. Diagnosing Certificates with OpenSSL and keytool

CLI tools let you inspect the **certificate chain presented by the peer**, though standalone output does not always prove the actual Java client will trust it and match the hostname.

### 10.1. Inspecting the Certificate Chain from a Peer

~~~bash
openssl s_client \
  -connect inventory.example:443 \
  -servername inventory.example \
  -showcerts </dev/null
~~~

Output can include `Certificate chain`, `subject`, `issuer`, `Verify return code`, and TLS version/cipher details. `-servername` specifies SNI so the server picks the right certificate.

**Caution:** `s_client -showcerts` prints the certificates sent by the server; it does not replace hostname/path validation under the JVM's trust policy. OpenSSL's default parameters/CA store may differ from the JDK, so OpenSSL reporting OK does not prove Java uses the same truststore.

### 10.2. Explicitly Checking a CA File and Hostname

~~~bash
openssl s_client \
  -connect inventory.example:443 \
  -servername inventory.example \
  -CAfile /secure/trust/inventory-root.pem \
  -verify_hostname inventory.example \
  -verify_return_error </dev/null
~~~

`inventory-root.pem` in the example must come from a trusted CA source distributed through proper procedures. Checking an IP literal requires the corresponding IP verification option for your OpenSSL version. This is an **offline/CLI diagnostic command**, not how you configure a Java client to trust a CA: Java uses its own JSSE trust material unless configured compatibly.

### 10.3. Viewing PEM Cert Metadata Without Printing the Private Key

~~~bash
openssl x509 -in server-leaf.pem \
  -noout -subject -issuer -dates \
  -ext subjectAltName -ext extendedKeyUsage
~~~

Options/syntax for `-ext` may vary by OpenSSL version; to view full extensions, use `openssl x509 -in server-leaf.pem -noout -text`. Run only on authorized **public certificates**, and never print private keys or passwords into logs.

### 10.4. Using Java keytool to Inspect a Truststore

~~~bash
keytool -list -v \
  -keystore /secure/trust/inventory-truststore.p12 \
  -storetype PKCS12
~~~

`keytool` can prompt interactively for the password. Avoid passing `-storepass <password>` directly on the command line in environments with process logging/history. Fields such as `Entry type`, alias, issuer, subject, SAN, fingerprint, and expiration date help determine what the truststore actually holds. Avoid pasting overly detailed output if it exposes sensitive internal identifiers.

### 10.5. JSSE Debugging When Needed

In isolated test JVMs, partial logging can be enabled:

~~~text
-Djavax.net.debug=ssl,handshake,trustmanager
~~~

TLS debug output can log extensive metadata, paths, SANs, certificate chains, and negotiated session info; **enable only briefly in controlled environments**, redact, and purge per retention policy. Never leave `javax.net.debug=all` enabled in production or post logs containing system info/secrets to public issues.

**Diagnostic workflow:** check the actual endpoint → inspect the chain sent by the server → verify the actual JVM truststore → match SAN/hostname → check validity/EKU/algorithms → check for proxy TLS interception → only then decide on the fix. Never import a new root based solely on a stack trace without evidence.

## 11. JDK HttpClient: SSLContext and Dedicated Truststore for Inventory

JDK `java.net.http.HttpClient` uses JSSE to establish TLS. The safest approach for ordinary public HTTPS is to **keep default truststore/hostname verification**, configure the correct endpoint, and verify supported TLS versions. When Inventory is signed by a **private corporate CA**, create an `SSLContext` with specifically provisioned trust material instead of disabling verification.

### 11.1. Default Public HTTPS Configuration

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create("https://inventory.example/api/stocks/SKU-42"))
        .timeout(Duration.ofSeconds(4))
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> response = client.send(
        request, HttpResponse.BodyHandlers.ofString());

if (response.statusCode() != 200) {
    throw new IllegalStateException(
            "Inventory HTTP status=" + response.statusCode());
}
String json = response.body();
~~~

**Do not** create a trust-all `SSLContext`, and do not set internal properties to disable hostname verification. JDK `HttpClient` performs HTTPS server identity checks per HTTP client and JSSE semantics; avoid custom low-level `SSLSocket` code that forgets `endpointIdentificationAlgorithm("HTTPS")`.

Assumptions of the snippet: the HTTPS endpoint has a valid certificate, the runtime truststore is appropriate, the JSON is small, and the client does not use an incorrect hostname. Very large response bodies require a streaming `BodyHandler` with byte limits and body closing.

### 11.2. Using a PKCS#12 Truststore Distributed via a Trusted Channel

When **only Inventory** uses an internal corporate CA, create a dedicated client:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.net.http.HttpClient;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.time.Duration;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class InventoryTlsClients {
    private InventoryTlsClients() {}

    public static HttpClient withPrivateTrustStore(
            Path trustStoreFile, char[] trustStorePassword)
            throws GeneralSecurityException, IOException {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in = Files.newInputStream(trustStoreFile)) {
            store.load(in, trustStorePassword);
        }

        TrustManagerFactory tmf =
                TrustManagerFactory.getInstance("PKIX");
        tmf.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, tmf.getTrustManagers(),
                new SecureRandom());

        return HttpClient.newBuilder()
                .sslContext(context)
                .connectTimeout(Duration.ofSeconds(2))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }
}
~~~

**Security highlights of this example:**

- `trustStoreFile` contains only **verified trusted CA certificate entries**; it does not require the server's private key.
- `trustStorePassword` comes from a controlled secret provider/runtime, not hard-coded in source, committed YAML, or command-line arguments.
- `TrustManagerFactory("PKIX")` builds trust managers performing PKIX certificate validation.
- `SSLContext("TLS")` negotiates TLS versions according to JDK/security policy; it does not force legacy SSL.
- `HttpClient` is built once and reused within the Inventory scope, not created per request.
- **Hostname verification must remain enabled**; never replace the trust manager with an implementation that accepts every certificate.

**System note:** a context built from this store may **replace** default public roots. If the same client also needs to call public HTTPS endpoints, they may not be trusted. It is better to create **separate HTTP clients** per dependency and trust boundary rather than mixing all roots into the JVM global truststore. If combining trust anchors is required, design the policy, issuance/revocation mechanisms, and cross-signing tests explicitly.

### 11.3. Truststore Lifecycle and Rotation

When a certificate or root CA is rotated:

- If only the leaf certificate changes while still signed by an already-trusted intermediate/root and the SAN stays the same, clients normally do not need a truststore update.
- If a **new root CA** begins to be used, distribute the new root into clients' trust material **before** the server switches chains.
- If rotating a cross-signed intermediate, test the chain from leaf to existing trust anchors across all runtimes.
- Replacing the truststore file on disk does **not necessarily reload** already-created `SSLContext`s or connection pools. Plan a controlled client refresh/recreation and **drain** old connections.
- If a key or CA is compromised, revoke trust material per incident procedures; do not keep trusting a CA just because its certificate has not expired.

### 11.4. SSLParameters Without Losing Hostname Verification

`HttpClient.Builder.sslParameters(SSLParameters)` lets you tune part of the TLS policy, but a custom object should never be used to drop endpoint identification; the Java HTTP client has its own HTTPS identity mechanisms. When using raw JSSE `SSLSocket`/`SSLEngine`, ensure endpoint identification is actually enabled. Available options, TLS versions, and handshake behavior may differ across JDKs/vendors; test TLS negative cases on the exact packaged runtime.

Do not rely on a no-op hostname verifier to "get past localhost" in tests. Test servers must have test CA certificates with proper SANs for `localhost`/`127.0.0.1` matching the address used.

## 12. Spring RestClient: HTTPS Follows ClientHttpRequestFactory

`RestClient` is Spring's synchronous HTTP client; actual TLS behavior is determined by the transport configured in `ClientHttpRequestFactory`. Without an explicit request factory, the underlying implementation can change as classpath dependencies or Boot auto-configuration change.

### 12.1. Reusing a Truststore-Configured JDK HttpClient

~~~java
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient inventoryHttpClient =
        InventoryTlsClients.withPrivateTrustStore(
                trustStorePath, trustStorePassword);

JdkClientHttpRequestFactory requestFactory =
        new JdkClientHttpRequestFactory(inventoryHttpClient);
requestFactory.setReadTimeout(Duration.ofSeconds(3));

RestClient inventory = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(requestFactory)
        .build();
~~~

`trustStorePath` and `trustStorePassword` are supplied by the application secret/config provider; the `InventoryTlsClients` helper is defined in section 11. Exceptions must be handled where the Spring bean is initialized. A fixed base URL and origin validation should be applied when callers can pass absolute URIs.

### 12.2. Calling the API After HTTPS Verification

~~~java
record StockDto(String sku, int available) {}

StockDto stock = inventory.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .body(StockDto.class);

if (stock == null) {
    throw new IllegalStateException(
            "Inventory returned no stock body");
}
~~~

`retrieve()` and message converters can process an HTTP response only after the transport establishes TLS and receives a response. If the certificate chain is invalid, Spring typically wraps the error in `ResourceAccessException` with the JSSE/certificate exception as its `cause`—**not** an `HttpClientErrorException.Unauthorized`. Do not map every TLS error to HTTP 401/403 or a stock quantity of 0.

### 12.3. Apache HC5 Underneath Spring RestClient

When an application chooses Apache HttpClient 5, it should:

- Configure the TLS strategy/`SSLContext` and hostname verifier matching the HC5 version.
- Provide trust anchors per dependency; never disable verification.
- Set connection pool size, lease timeout, connect/response timeouts, and lifecycle management.
- Distinguish **TLS handshake failure** from **pool acquire timeout**.
- Close responses/bodies on 2xx/4xx/5xx if using raw HC5 APIs; with `RestClient.retrieve().body(Dto.class)`, Spring manages response scope.

Do not copy constructor snippets from HC 4.x into HC 5.x verbatim; packages, managers, and TLS builders changed. If using a TLS proxy or mTLS, test the actual running transport rather than configuring an unused JDK `SSLContext`.

## 13. Spring WebClient and Reactor Netty: Custom CA While Keeping Hostname Verification

Running reactive `WebClient` does not give you a different trust policy just because I/O is non-blocking. With Reactor Netty, TLS can be implemented by the Netty/JDK SSL provider or native OpenSSL. A common pitfall is that **overloads configuring `secure(...)` have different hostname verification behaviors**.

### 13.1. Using Securely Configured Defaults

~~~java
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

HttpClient netty = HttpClient.create().secure();

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
~~~

According to Reactor Netty's `HttpClient.secure()` Javadoc, **hostname verification is enabled** when using the default HTTP client TLS configuration, and likewise for `secure(Consumer<SslProvider.SslContextSpec>)`. However, the **`secure(SslProvider)`** overload accepting a preconfigured provider warns that hostname verification is **not automatically enabled** unless the caller adds `HttpClientSecurityUtils.HOSTNAME_VERIFICATION_CONFIGURER`.

### 13.2. Custom CA from PEM via SslContextBuilder

~~~java
import java.io.File;
import java.time.Duration;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

File trustedCaPem = new File(
        "/secure/trust/inventory-private-root.pem");

SslContext nettyTlsContext = SslContextBuilder.forClient()
        .trustManager(trustedCaPem)
        .build();

HttpClient netty = HttpClient.create()
        .secure(spec -> spec
                .sslContext(nettyTlsContext)
                .handshakeTimeout(Duration.ofSeconds(3)))
        .responseTimeout(Duration.ofSeconds(4));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(netty))
        .build();
~~~

**Meaning:** Netty trusts the source-verified public CA certificate in the PEM file; that is **changing trust anchors**, not skipping certificate verification. Use the **HTTP client's** `secure(spec -> ...)` overload to preserve Reactor Netty's documented hostname verification policy; if passing a prebuilt `SslProvider`, enable the corresponding hostname verification and verify with a SAN mismatch test.

The snippets above are application configuration skeletons and may require `@Bean`, `throws SSLException`, or initialization error wrapping. Do not pass a server private key to `trustManager`. If the client also needs mTLS, add the client certificate/private key via `keyManager` within a separate trust boundary—that is **client identity**, not a trust anchor.

### 13.3. TLS Timeout and the Event Loop

`handshakeTimeout(Duration.ofSeconds(3))` bounds the TLS handshake at the Reactor Netty level per its API; it does not replace:

- Waiting for a connection from `ConnectionProvider`/pending acquire.
- TCP connect timeout and DNS lookup.
- HTTP response/read timeout.
- Total deadline of the logical operation including retry/backoff.
- Waiting on a credential/secret provider if custom code blocks the scheduler.

Never call `block()` on a Reactor event loop to "wait for the handshake." A WebClient Publisher manages I/O and cancellation via subscription lifecycle; if the caller times out, cancellation is **best effort** and does not prove the server rolled back a POST.

### 13.4. SNI and ALPN Through Netty

Reactor Netty sends the SNI hostname from the remote host by default per reference docs; with reverse proxies/multiple virtual hosts, SNI can determine which chain the server presents. Never arbitrarily force `SNI=inventory.example` while calling `https://different.example` and bypassing hostname mismatch; maintain one consistent identity model end-to-end.

HTTP/2 over HTTPS normally uses ALPN to negotiate `h2`, yet **TLS chain/SAN verification remains mandatory**. Never treat negotiated HTTP/2 as proof that the server certificate is trusted.

## 14. HTTPS Through Forward Proxies, Reverse Proxies, and TLS Termination

From the HTTP client's perspective, the critical question is not just "does the URL use HTTPS?" but **"where does TLS actually terminate and which hops can read Authorization/headers/body?"**.

### 14.1. Forward Proxy via HTTP CONNECT Tunnel

With a standard HTTP forward proxy, the client can send:

~~~http
CONNECT inventory.example:443 HTTP/1.1
Host: inventory.example:443
~~~

If the proxy permits it:

~~~http
HTTP/1.1 200 Connection Established
~~~

The client then establishes **TLS to Inventory inside the tunnel**. When the proxy only forwards TCP bytes and does **not perform TLS interception**, the proxy can see the CONNECT hostname/port, but cannot read the HTTP `Authorization` header or body inside the TLS tunnel.

~~~mermaid
sequenceDiagram
    participant C as Orders HTTP client
    participant P as Forward proxy
    participant I as Inventory HTTPS server
    C->>P: CONNECT inventory.example:443
    P-->>C: 200 Connection Established
    C->>I: TLS ClientHello (through tunnel)
    I-->>C: Certificate / handshake
    Note over C: PKIX + SAN inventory.example
    C->>I: HTTPS GET + Authorization (encrypted)
    I-->>C: HTTPS 200 (encrypted)
~~~

If the proxy requires authentication, the client handles `407 Proxy Authentication Required` via `Proxy-Authorization`, **not** Inventory's `Authorization` credentials. The **client → proxy** link may need separate protection if proxy credentials travel over plain HTTP; the TLS tunnel to Inventory does not encrypt the proxy auth step prior to CONNECT.

### 14.2. TLS Inspection / Intercepting Proxy

An organizational proxy may **decrypt TLS**, inspect the traffic, and open a **new TLS connection to the origin**:

~~~mermaid
flowchart LR
    A["Orders client"]
    P["Corporate TLS inspection proxy\npresents inventory.example cert\nsigned by corporate CA"]
    I["Inventory TLS server\npublic/private CA cert"]
    A -->|"TLS session #1"| P
    P -->|"TLS session #2"| I
~~~

In this model:

- The HTTP client sees a certificate for `inventory.example`, but the **issuer is the corporate CA**, not the origin server's CA.
- For the client to accept that chain, the **corporate root CA** must be in an approved truststore.
- The proxy can read Basic credentials, bearer tokens, and request/response bodies; this requires authorization, log redaction, and auditing.
- The proxy → origin hop has its **own** certificate chain, hostname, and TLS policy, which the proxy must verify.

This can be valid in an organization with an approved TLS inspection policy, but it is no longer end-to-end TLS to the origin for confidentiality. If policy forbids secrets from passing through TLS interception, use a managed bypass mechanism or a different end-to-end connection rather than blindly importing a corporate CA.

### 14.3. Reverse Proxy / Ingress TLS Termination

~~~text
Orders -- TLS A --> API Gateway / Ingress -- TLS B or mTLS --> Inventory
~~~

You cannot draw a single line and infer end-to-end TLS: **TLS A and TLS B are two independent channels**. The gateway is permitted to see plaintext HTTP after decrypting TLS A. If the backend hop lacks TLS, headers/body travel unprotected even though the client used HTTPS.

| Hop | Who verifies the certificate? | Who can see plaintext? |
| --- | --- | --- |
| Orders → Ingress (TLS A) | Orders verifies ingress cert for URI hostname | Ingress |
| Ingress → Inventory (TLS B) | Ingress verifies Inventory/backend cert | Inventory and ingress |
| Ingress → Inventory (HTTP) | No TLS certificate on this hop | Infrastructure with visibility into the hop |

The backend may trust `Forwarded`/`X-Forwarded-Proto` only from **trusted proxies** in a controlled topology; never accept spoofed client headers as proof that an external Internet request arrived over HTTPS.

### 14.4. Kubernetes/Service Mesh Does Not Make TLS Invisible

In a mesh, sidecars may perform mTLS **between proxies**, while the Java app sends plain HTTP to a local sidecar or uses HTTPS itself. Determine:

1. **Whose** certificate is the Java process verifying?
2. How does the sidecar verify peer identity (service account/SPIFFE ID/SAN)?
3. Does secret traffic cross local loopback/Unix sockets or a shared network namespace?
4. Do outbound connections leaving the cluster pass through an egress proxy with TLS inspection?
5. What policies prevent direct-to-upstream bypass?

A team saying "the mesh has mTLS enabled" is not enough to conclude Java `RestClient` is verifying the `inventory.example` SAN: it may simply be calling an HTTP local sidecar while the sidecar handles TLS at another boundary. Map the **end-to-end trust model** accurately before choosing Java settings.

## 15. Mutual TLS (mTLS): Adding Client-Side Authentication

HTTPS normally authenticates the **server** to the HTTP client. With mTLS, the server also requests a **client certificate** to verify the client's identity at the TLS layer.

~~~mermaid
sequenceDiagram
    participant C as Orders mTLS client
    participant S as Inventory mTLS server
    C->>S: TLS ClientHello
    S-->>C: Server certificate + request client certificate
    Note over C: Verify server chain + SAN
    C->>S: Client certificate + proof of private key
    Note over S: Verify client chain + client identity/policy
    C->>S: Encrypted HTTP request
    S-->>C: HTTP response
~~~

**Two distinct trust directions:**

| Role | Truststore | Keystore/private key |
| --- | --- | --- |
| Orders client | CA/cert trusted to verify Inventory server | Orders client private key and client cert chain |
| Inventory server | CA/cert trusted to verify Orders client | Inventory server private key and server cert chain |

Never put a server private key into a client truststore, and do not assume sending a client certificate makes server identity verification unnecessary.

### 15.1. JDK SSLContext with Client Certificate and Server Trust

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.GeneralSecurityException;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.KeyManagerFactory;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

public final class MutualTls {
    private MutualTls() {}

    public static SSLContext create(
            Path clientKeyStorePath,
            char[] clientKeyStorePassword,
            Path serverTrustStorePath,
            char[] serverTrustStorePassword)
            throws IOException, GeneralSecurityException {

        KeyStore clientStore = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                     Files.newInputStream(clientKeyStorePath)) {
            clientStore.load(in, clientKeyStorePassword);
        }
        KeyManagerFactory kmf =
                KeyManagerFactory.getInstance(
                        KeyManagerFactory.getDefaultAlgorithm());
        kmf.init(clientStore, clientKeyStorePassword);

        KeyStore trustStore = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                     Files.newInputStream(serverTrustStorePath)) {
            trustStore.load(in, serverTrustStorePassword);
        }
        TrustManagerFactory tmf =
                TrustManagerFactory.getInstance("PKIX");
        tmf.init(trustStore);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(kmf.getKeyManagers(),
                tmf.getTrustManagers(),
                new SecureRandom());
        return context;
    }
}
~~~

`KeyManagerFactory` selects the client identity from the keystore; `TrustManagerFactory` validates the server's certificate. The server must be configured to request and verify the client certificate. The sample code assumes the same password loads the PKCS#12 file and unlocks the private-key entry; some environments use a distinct key password, HSM/PKCS#11, or dedicated client key provider. Never put secrets in shell arguments or process logs.

Usage:

~~~java
SSLContext tls = MutualTls.create(
        clientKeyStorePath,
        clientKeyStorePassword,
        inventoryTrustStorePath,
        inventoryTrustStorePassword);

HttpClient inventoryHttp = HttpClient.newBuilder()
        .sslContext(tls)
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

Paths and passwords come from valid configuration/secret providers. You must still call `https://inventory.example` and verify the SAN hostname. If using WebClient/HC5, attach the key manager and trust manager to the actual SSL engine in use instead of building an unused JDK `SSLContext`.

### 15.2. mTLS Does Not Replace HTTP Authorization

A client certificate proves a workload/service identity, but the server still must decide **what that workload is allowed to do**:

- Authorize `inventory:read` or `inventory:reserve` by service principal.
- Map identity via SAN URI/SPIFFE or certificate fields per contract rather than vaguely parsing CN.
- Restrict permissions by tenant/route/resource when required by business rules.
- When user delegation is involved, still require appropriate app-level tokens/claims; Orders' client cert does not prove which end user delegated access.
- Client certificates also require rotation, revocation, and private key protection.

### 15.3. mTLS Through a Gateway and Client Certificate Forwarding

If a gateway terminates mTLS, the backend typically **does not see the TLS client certificate directly**. A proxy may forward identity info in a controlled header, but the backend must trust that header only from trusted gateways across a strict network/authentication boundary. Never allow Internet clients to supply an equivalent identity header and have the backend treat it as "mTLS-authenticated."

## 16. TLS Timeouts, Connection Pooling, and Retries

TLS is one phase in the lifecycle of an HTTP connection, not the sole deadline for a logical request.

~~~text
DNS resolution
  -> TCP connect
  -> (proxy CONNECT if applicable)
  -> TLS handshake / certificate chain + hostname
  -> connection ready for HTTP
  -> request headers/body
  -> response headers/body/decoder
  -> reuse or close connection
~~~

### 16.1. Time Limits to Distinguish

| Timeout / budget | Protects phase | Does not guarantee |
| --- | --- | --- |
| Connect timeout | TCP connect per transport | Does not cover all DNS/proxy/TLS/read phases |
| TLS handshake timeout | Waiting for TLS handshake completion | Does not cover response body |
| Pool acquire timeout | Waiting to borrow a connection from pool | Does not replace TLS timeout when opening a new socket |
| Response/read timeout | Waiting for HTTP response I/O | Not necessarily the full exchange deadline across all APIs |
| Per-attempt deadline | Single HTTP request/response attempt | Multiple retry/backoff attempts can take longer |
| Logical operation deadline | Sum of all attempts and steps | Does not roll back POST or external side effects |

With pooling/keep-alive, **not every HTTP request performs a new TLS handshake**. HTTP/1.1 connection reuse and HTTP/2 multiplexing reuse an authenticated session; therefore, **TLS handshake metrics** will not necessarily record one sample per HTTP request.

### 16.2. Which Errors Can Be Retried?

| Scenario | Does retrying help? | Action |
| --- | --- | --- |
| Connect reset from temporary outage | Possibly, if policy allows | Backoff, max attempts, deadline |
| Proxy timeout/intermittent network loss | Possibly | Identify failing hop, bound attempts |
| Expired certificate | **No**, until cert is replaced | Restore valid certificate on the right TLS endpoint |
| Hostname SAN mismatch | **No** | Fix hostname/cert/SNI; do not skip verification |
| Unknown CA/PKIX path failure | **No** until trust is fixed | Check server chain/truststore/client runtime |
| Revoked certificate | **No** | Revoke/replace cert and handle incident |
| TLS version mismatch | **No** | Align policies on both sides; do not enable weak protocols |
| HTTP 429/503 after TLS succeeds | Depends on contract | Bounded retry, `Retry-After`, rate limit |
| POST committed then response lost | Retry may cause duplicates | Idempotency key + server contract/reconciliation |

A TLS validation failure is a **security decision**, not mere network latency. If every subsequent attempt hits the same invalid cert, retrying only wastes resources and generates log noise; never automatically "fall back to HTTP" or "temporarily trust-all" on error.

### 16.3. Connections Opened Before a CA Is Revoked

If trust/CA policy changes while an HTTP client holds long-lived TLS connections, do not assume every socket reuse **revalidates the entire certificate path**. In a CA revocation/key compromise incident, plan to **close/drain existing connections, create fresh TLS contexts, and force new handshakes** per policy. With HTTP/2, a single connection can carry many streams, so cutting it immediately affects in-flight operations.

Never swap the truststore file and assume all pooled connections automatically switch to verifying against the new policy.

## 17. Zero-Downtime Certificate Deployment and Rotation

### 17.1. A Controlled Certificate Replacement Schedule

~~~text
T-30d: Monitoring detects cert approaching expiration
T-21d: CA issues new leaf with the right DNS SAN
T-14d: Test new chain from all relevant JDKs/containers/truststores
T-07d: Test on staging/canary/proxy endpoints
T-01d: Deploy new server/ingress chain, retain rollback
T0:    Monitor handshake success, errors, h2, p95/p99, TLS version
T+01d: Verify all routes and replicas, remove old chain/cert
~~~

This is an **illustrative** schedule, not a mandatory SLO. For short-lived certs, automated renewal and canary checks must be more proactive; for a private-key compromise incident, replace immediately per incident response rather than waiting for the schedule.

### 17.2. Root Rotation and Cross-Signing

Root CA rotation is harder than leaf rotation because **trust anchors reside on clients**:

1. Verify the new root, issuance policy, fingerprint, and distribution source through an authenticated channel.
2. Add the new trust anchor to client truststores while keeping the old root for an approved transition window.
3. Select a server chain compatible with running clients; consider cross-signing if supported by PKI.
4. Test legacy runtimes/containers/sidecars that have not yet received updates.
5. Deploy leaf/intermediate certs signed under the new trust path.
6. Once no clients depend on the old root, remove the old root in a controlled manner.

Do not delete the old trust anchor immediately upon issuing a new root if un-updated clients remain; however, **never retain a compromised CA** solely to avoid an outage. On compromise, prioritize containment and coordinated safe recovery.

### 17.3. Rollout Across Multiple TLS Endpoints

A single logical upstream may have:

- Public ingress and regional load balancers.
- Origin service instances across multiple Availability Zones.
- Egress/forward proxies.
- Mesh gateways/sidecars.
- CDNs or WAFs authorized to terminate TLS.

A certificate may be right in zone A yet missing an intermediate in zone B, causing **intermittent PKIX failures**. Before and after rollout, test **all routable endpoints** and ensure SNI matches the proper hostname. Do not test a single IP or replica and declare the entire cluster updated.

### 17.4. Private Key Lifecycle

A TLS server's private key must:

- Be generated and stored in a vault/HSM or least-privilege volume.
- Never appear in Git, container images, email, debug logs, or support tickets.
- Have mechanisms for rotation/replacement and revocation on suspected compromise.
- Never be sent to the client to "solve PKIX."
- Be separated by service/tenant risk profile where needed, avoiding an overly broad wildcard key.

The PKCS#12 password protects the container at rest/in transit; once the JVM/TLS terminator loads the private key, it must still guard memory, process permissions, and logs.

## 18. Observability: Detecting Broken Chains Without Logging Secrets

TLS error telemetry must be granular enough to identify the **phase**:

| Signal | Useful metadata labels | Goal |
| --- | --- | --- |
| TLS handshake success/failure | dependency, origin alias, protocol | Detect cert/algorithm/proxy failures |
| PKIX path build failure | dependency, truststore version, error category | Root/intermediate mismatch |
| Hostname mismatch | hostname alias, route, error category | Wrong SAN/service identity |
| Cert expiration warning | cert alias, days remaining, endpoint group | Renew proactively before deadline |
| TLS protocol/cipher negotiated | service, TLS version, ALPN | Verify policy and compatibility |
| Proxy CONNECT/407 failures | proxy alias, outcome | Separate proxy from origin |
| Pending pool acquire | dependency, wait duration | Avoid confusing pool saturation with TLS |
| Connect/handshake/response latency | phase, dependency | Pinpoint latency |
| Retry count by error class | dependency, attempt index | Detect pointless retries on security errors |
| Certificate rotation status | root/leaf alias, deployment cohort | Catch canary/regional mismatch |

### 18.1. Safe Logging

~~~json
{
  "event": "outbound_tls_validation_failure",
  "dependency": "inventory",
  "targetAlias": "inventory-prod",
  "errorCategory": "HOSTNAME_MISMATCH",
  "trustMaterialVersion": "inventory-ca-v3",
  "tlsEndpoint": "egress-gateway",
  "attempt": 1,
  "traceId": "trace-example-682"
}
~~~

This is an example of **metadata**. Never log private keys, keystore passwords, Basic/Bearer authorization headers, full signed URLs, certificate bundles containing sensitive internal data, or all HTTP headers. Raw **public** certificates are not necessarily secrets, but SANs/issuers/subjects can expose internal topology; share logs and metrics according to policy.

### 18.2. Do Not Treat All SSLHandshakeExceptions the Same

`SSLHandshakeException` is a broad exception class. Classify based on the cause chain, TLS provider, and bounded logging:

- `PKIX path building failed` → trust/chain construction.
- `CertificateExpiredException` → validity period.
- `No subject alternative DNS name matching` → service identity/SAN.
- `bad_certificate`, `unknown_ca` → TLS alerts possibly sent by the peer; not enough on their own to tell which hop/direction failed.
- `handshake_failure` → may be protocol/cipher/client-auth, not necessarily root CA.
- `SSLProtocolException` → protocol/record-level errors.

Never see the word "SSL" in an exception message and immediately import a new root. With proxies/meshes, the error may originate **at the gateway rather than the JVM**, so inspect the right hop.

## 19. Real HTTPS Testing: Don't Just Mock HTTP Status

A unit test mocking `RestClient`/`InventoryGateway` can prove DTO mapping, yet **cannot prove** that the client actually verifies certificate chains, SANs, TLS versions, SNI, and proxy routing. You need integration tests over TLS sockets with test certificates validly issued for a simulated hostname.

### 19.1. Test Layering

| Test type | Tool | What it proves |
| --- | --- | --- |
| URI policy unit test | JUnit/mock URI builder | No calls to non-allowlisted schemes/hosts/ports |
| Error mapping unit test | MockRestServiceServer/Mockito | HTTP 401/403/503 mapped distinctly from business errors |
| TLS integration test | MockWebServer HTTPS / Jetty / WireMock | Certificate chain, hostname, truststore, handshake |
| Proxy CONNECT test | Mock proxy with real socket | Host/port tunnel, 407, TLS through tunnel |
| TLS interception test | Test proxy issuing corporate-CA cert | Trust boundary and dedicated CA |
| mTLS integration test | Server requiring client cert | Correct client identity/chain enforced |
| Rotation test | Swap leaf/intermediate/root mid-test | Context reload and pool lifecycle |
| Network fault test | Toxiproxy/netem or isolated network test | TCP reset/handshake timeout/packet loss |
| Load test | Latency-controlled server + metrics | TLS handshake/connection reuse/queue under load |

### 19.2. A JDK HttpClient Integration Test Using a Test Certificate

The example below uses **OkHttp MockWebServer 4.x + okhttp-tls 4.x**, JUnit 5, and Java 17+. Keep the certificate **only in test memory** and add it as a test trust anchor without bypassing verification:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.security.KeyStore;
import java.security.SecureRandom;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.tls.HandshakeCertificates;
import okhttp3.tls.HeldCertificate;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;

class InventoryHttpsTest {

    @Test
    void trustedCertificateWithMatchingSanWorks() throws Exception {
        HeldCertificate leaf = new HeldCertificate.Builder()
                .commonName("localhost")
                .addSubjectAlternativeName("localhost")
                .build();

        HandshakeCertificates serverTls =
                new HandshakeCertificates.Builder()
                        .heldCertificate(leaf)
                        .build();

        MockWebServer server = new MockWebServer();
        server.useHttps(serverTls.sslSocketFactory(), false);
        server.start();
        try {
            server.enqueue(new MockResponse()
                    .setResponseCode(200)
                    .addHeader("Content-Type", "application/json")
                    .setBody("{\"sku\":\"SKU-42\",\"available\":7}"));

            // Test only: trust the exact public certificate of the test server.
            KeyStore trust = KeyStore.getInstance("PKCS12");
            trust.load(null, null);
            trust.setCertificateEntry(
                    "inventory-test", leaf.certificate());

            TrustManagerFactory tmf =
                    TrustManagerFactory.getInstance("PKIX");
            tmf.init(trust);

            SSLContext tls = SSLContext.getInstance("TLS");
            tls.init(null, tmf.getTrustManagers(), new SecureRandom());

            HttpClient client = HttpClient.newBuilder()
                    .sslContext(tls)
                    .followRedirects(HttpClient.Redirect.NEVER)
                    .build();

            URI url = URI.create(
                    server.url("/api/stocks/SKU-42").toString());
            HttpRequest request = HttpRequest.newBuilder(url)
                    .GET()
                    .build();

            HttpResponse<String> response = client.send(
                    request, HttpResponse.BodyHandlers.ofString());

            assertEquals(200, response.statusCode());
        } finally {
            server.shutdown();
        }
    }
}
~~~

**Test limitations:**

- The self-signed `HeldCertificate` is generated in the test and imported as a trust anchor on the test client. This is **not** a public PKI deployment model; add dedicated root/intermediate/leaf chain tests to prove path building.
- `localhost` in the SAN must match the URL hostname generated by MockWebServer. If switching to `127.0.0.1`, add the corresponding IP SAN instead of disabling the hostname check.
- This test proves HTTP status after a **properly configured handshake**; it does not verify revocation, OCSP, root rotation, or proxy trust boundaries.
- The client SSLContext exists only in the test; never copy this self-signed cert into a production truststore.

### 19.3. Negative Test for Hostname Mismatch

Keep the client **trusting the mock server's public certificate**, but generate a leaf with:

~~~text
Subject: CN=wrong.example
SubjectAlternativeName: DNS:wrong.example
~~~

Then call `https://localhost:<port>/api/stocks` using the truststore containing that certificate. Expect **TLS hostname validation to reject before the application receives HTTP 200**, even though the public key/certificate itself is trusted. Do not merely mock an exception:

~~~java
// Pseudocode assertion after setting up TLS test server with SAN wrong.example
assertThrows(java.io.IOException.class, () ->
        client.send(request, HttpResponse.BodyHandlers.ofString()));
~~~

In a concrete test, assert that the cause indicates a hostname mismatch per JSSE provider/version while avoiding brittle exact exception string comparisons; `IOException` may wrap `SSLHandshakeException`. If the test connects by IP rather than `localhost`, use an incorrect IP SAN for the corresponding negative case.

### 19.4. Testing Wrong CA, Missing Intermediate, and Expiration

| Fault | Setup | What to prove |
| --- | --- | --- |
| Untrusted root | Server signed by TestCA-B, client trusts only TestCA-A | TLS fails; no HTTP data returned |
| Missing intermediate | Server sends leaf but omits issuing intermediate | Client cannot build path without issuer in trust/cache/AIA |
| Invalid CA constraints | Intermediate with `CA:FALSE` signs leaf | Path validation rejects |
| Wrong EKU | Leaf invalid for `serverAuth` | TLS/server auth rejects per policy |
| Expired leaf | `NotAfter` before test date | TLS fails due to validity |
| Not-yet-valid leaf | `NotBefore` after test date | TLS fails due to validity |
| Wrong SAN | Server cert signed by right root but only other DNS | Hostname mismatch |
| Bad signature/chain | Insert intermediate that did not sign leaf | PKIX validation fails |
| Unsupported protocol | Mock TLS server and client share no version | Handshake fails |
| Trusted corporate proxy CA | Proxy issues dynamic cert for hostname | Client traverses test proxy under correct trust policy |
| Wrong proxy cert | Proxy presents cert with foreign hostname | Client rejects; does not skip verify |

**Avoid tests depending on the public Internet or the real issuance clock.** With a custom TestCA, certificate generation/tooling should deliberately set validity/SAN/EKU; isolate tests to avoid polluting production truststores. If the JDK/OS fetches intermediates via AIA automatically, missing-intermediate tests must control cache/network to stay deterministic.

### 19.5. Testing That Credentials Never Leave the Trusted Channel

Set up two fake endpoints:

~~~text
HTTPS Server A: inventory.example (allowlisted by client)
HTTPS Server B: unknown.example (not allowlisted)
Server A returns Location: https://unknown.example/collect
~~~

The client holds Bearer/Basic authentication for Inventory. Test:

1. Client calls A over TLS successfully.
2. A returns a redirect to B.
3. Client **does not follow**, or revalidates every hop per policy.
4. B receives no request containing `Authorization`; when redirects are forbidden, B receives no request at all.
5. A redirect from HTTPS to `http://` is also rejected without sending headers.

`assertThrows(...)` alone is insufficient if credentials were sent to B **before the exception was thrown**. Measure actual request capture on B, using network fixtures that avoid DNS/URL injection.

### 19.6. mTLS Negative Tests

If Inventory requires a client certificate:

- Client has no certificate ⇒ handshake/authorization per TLS server policy must fail.
- Client has a certificate signed by another CA ⇒ fails.
- Client has a certificate from the right CA without sufficient service identity/authority ⇒ rejected by server auth policy.
- Client has an expired/revoked certificate ⇒ fails per policy.
- Client has a valid certificate ⇒ TLS succeeds, yet the API must still enforce HTTP authorization.

Distinguish a **TLS client certificate failure** (possibly with no HTTP response) from an **HTTP 403** where the application denies permissions after mTLS succeeded.

## 20. Hands-On Lab: InventoryGateway Verifies Chain and SAN

**Problem:** Implement an Orders HTTP client calling `GET /api/stocks/{sku}` on Inventory over HTTPS. Inventory uses an internal root CA issuing an intermediate CA, and the intermediate signs the leaf for `inventory.example`. The client may use only Inventory's dedicated truststore; any invalid certificate must be rejected without leaking credentials.

### 20.1. Lab Architecture

~~~mermaid
flowchart TD
    O["Orders application / InventoryGateway"]
    TS["Inventory-scoped truststore\nprivate root CA"]
    P["Optional forward proxy"]
    G["Inventory ingress TLS endpoint\nSAN:inventory.example"]
    BE["Inventory backend"]
    OBS["Metrics + structured logs"]
    TS --> O
    O -->|"HTTPS GET"| P
    P -->|"CONNECT or TLS per lab"| G
    G -->|"TLS/mTLS per design"| BE
    O --> OBS
~~~

If the lab has no forward proxy, Orders connects directly to Inventory ingress. If a proxy is present, document exactly where TLS terminates, which CA is trusted at each hop, and who can read `Authorization`.

### 20.2. Phase A — Issuing Test Certificates

In an **isolated test environment**, generate:

- `TestRootCA`: root CA with `CA:TRUE` and CA signing permissions.
- `TestIntermediateCA`: signed by root, `CA:TRUE` and key usage for cert signing.
- `inventory-leaf`: signed by intermediate, `CA:FALSE`, `EKU=serverAuth`, `SAN=DNS:inventory.example`.
- Leaf private key mounted only on the test TLS terminator; **never** copied to the client.
- PKCS#12 client truststore containing only the **public TestRootCA certificate** under the lab's password policy.

Run `openssl x509 -noout -text` or `keytool -list -v` to verify extensions and expiry without printing private keys to terminal logs. Ensure CA certificates have proper key usages/basic constraints; a chain with matching signatures where the intermediate has `CA:FALSE` is still invalid.

### 20.3. Phase B — Client Configuration

Choose one of two approaches:

1. JDK `HttpClient` + `SSLContext`/`TrustManagerFactory("PKIX")` + `Redirect.NEVER` (section 11).
2. Spring `WebClient` + Reactor Netty `SslContextBuilder.forClient().trustManager(...)` + `secure(spec -> ...)` (section 13).

Configure:

- Base URL `https://inventory.example` with **controlled** DNS/host mapping in test.
- Do not let callers supply arbitrary hosts/ports; only the SKU parameter in the path.
- Both TLS chain validation **and** hostname SAN verification.
- Separate connect, TLS handshake, response, and end-to-end timeouts per transport.
- A reusable HTTP client/pool tied to the application lifecycle.
- No logging of `Authorization`, truststore passwords, keystore private keys, or raw user data.

If using a mock HTTPS server on `localhost`, **issue a SAN matching localhost** instead of sending `https://inventory.example` to an uncontrolled real endpoint. Do not change the `Host` header expecting TLS hostname verification to adapt automatically.

### 20.4. Phase C — Positive and Negative Testing

| # | Scenario | Expected |
| --- | --- | --- |
| 1 | Valid CA chain, SAN, validity dates | HTTPS GET 200 and valid DTO |
| 2 | Leaf signed by another root | TLS fails, no HTTP 200 |
| 3 | Leaf with right CA but SAN for another host | Hostname mismatch, no HTTP request to spoofed host |
| 4 | Expired leaf | TLS fails |
| 5 | Empty root truststore | PKIX path validation fails |
| 6 | Intermediate missing from server | Client cannot find issuer per lab policy |
| 7 | Intermediate with `CA:FALSE` | Path validation fails |
| 8 | URI `http://inventory.example` | Application policy rejects before sending credentials |
| 9 | HTTPS redirect to foreign host | Blocked or allowlist-checked; no Authorization forwarding |
| 10 | HTTPS downgrade redirect to HTTP | Blocked |
| 11 | Valid proxy CONNECT | TLS to origin still verifies SAN/CA |
| 12 | Proxy TLS inspection with approved corporate CA | Proper trust boundary, explicit policy, no secrets in logs |
| 13 | Proxy TLS interception with untrusted CA | TLS fails |
| 14 | Server requires mTLS, client lacks cert | Rejected |
| 15 | Server requires mTLS, client has valid cert | TLS succeeds, then API authorization applies |
| 16 | Rotate leaf under same root | Clients keep working with valid chain/SAN |
| 17 | Rotate root before client updates truststore | Clear failure detected; no fail-open |
| 18 | Rotate truststore and recreate pool/client | New handshake uses updated trust policy |
| 19 | 100 HTTPS GETs with keep-alive | Pool works; no handshake required per request |
| 20 | Stalled TLS handshake | TLS timeout + resource cleanup per engine |

In every negative test, verify **no valid HTTP request was processed by the server when the handshake failed** within the test topology. With proxy TLS interception, inspect each hop; an HTTP app log on the gateway does not mean the backend received the request.

### 20.5. Phase D — Operating Certificate Rotation

Perform a canary rollout:

1. Keep `TestRootCA-A` and leaf A serving.
2. Issue leaf B still signed by CA A with proper SAN; deploy to 1/3 of server instances.
3. Send multiple requests through the load balancer and verify zero per-instance errors.
4. Simulate leaf B missing its intermediate and detect the error on the right node.
5. Add `TestRootCA-B` to **client truststores first**, then perform a controlled restart/reload of SSL contexts.
6. Switch the server chain to CA B and test both old and new clients in stages.
7. After verifying all clients, retire CA A per procedure.

Never delete CA A or pull old certificates prematurely while traffic has not been drained. When testing a new root, do not import CA B into the development machine's global JDK `cacerts` if you can create a dedicated truststore for the lab.

### 20.6. Report Template and Measurements

| Report item | Details to record |
| --- | --- |
| Java/JDK vendor and version | *(fill in)* |
| HTTP engine | JDK / Apache HC5 / Reactor Netty (version) |
| Leaf certificate SAN and EKU | *(record metadata)* |
| Chain issuer/root | *(record alias, no private key)* |
| Client truststore version | *(fill in)* |
| Negotiated TLS version/ALPN | *(measure)* |
| Verified SNI and origin | *(fill in)* |
| Proxy/ingress TLS boundaries | *(draw diagram)* |
| Handshake latency p50/p95/p99 | *(measure)* |
| Connect/pool acquire/response timeouts | *(fill in)* |
| Handshake failure rate by cause | *(measure)* |
| SAN mismatch test | PASS/FAIL |
| Untrusted CA test | PASS/FAIL |
| Expired cert test | PASS/FAIL |
| mTLS client-auth test | PASS/FAIL/not applicable |
| Redirect does not leak credentials | PASS/FAIL |
| Root/leaf rotation canary | PASS/FAIL |
| Remaining gaps / remediation plan | *(specify clearly)* |

### 20.7. Acceptance Criteria

An implementation passes acceptance when:

- There is evidence the HTTPS client genuinely checks **PKIX chain + SAN identity** in the exact engine/version.
- Root/intermediate/leaf are distinguished and installed in the **right places** (client truststore vs. server keystore).
- There are no "trust-all" or "disable hostname verification" code paths bypassing security.
- TLS errors are never disguised as HTTP 401, "out of stock," or infinite retries.
- Private keys and truststore passwords are protected and absent from logs/repos.
- Proxy/gateway/mTLS boundaries are clearly diagrammed, with redirect and TLS inspection tested.
- Connection pooling, timeouts, cancellation, and certificate rotation have negative tests.
- The report contains real metrics and failure scenarios, not just "GET 200 worked."

## 21. Common Anti-Patterns and Fixes

| Anti-pattern | Consequence | Proper fix |
| --- | --- | --- |
| Using `https://` while disabling certificate validation | Spoofed server can receive headers/tokens/data | Enable PKIX chain validation with controlled trust anchors |
| Using an always-true hostname verifier | Certificate for another host is accepted | RFC-compliant SAN/hostname verification |
| Trusting any self-signed cert received over the network | Extends trust to an attacker | Verify CA via trusted channel; isolate truststore per service |
| Sending the server private key to the HTTP client | Key leak allows server impersonation | Provision only CA/public certs to client truststore |
| Putting intermediate in keystore without sending during handshake | Client lacks issuer to build path | Configure fullchain properly on TLS terminator |
| Importing leaf into JVM global `cacerts` as a fix | Loses scope control; outages on leaf rotation | Fix server chain or trust root CA per policy |
| Checking only `CN` and ignoring `subjectAltName` | Violates modern service identity | Verify SAN DNS/IP per RFC 9525 |
| URL uses IP while cert has only DNS SAN | Hostname/IP mismatch | Call proper DNS hostname or issue IP SAN |
| Forcing SNI to pick a cert then disabling hostname check | Channel fails to verify URI identity | Keep SNI and URI identity consistent |
| Treating browser success as proof of JVM trust | Browsers and JVMs may use different CA stores | Test on actual runtime/truststore of HTTP engine |
| Skipping Java tests because `openssl -showcerts` passed | OpenSSL CA store/policy differs | Test on actual JDK/client with CA + hostname |
| Using a private-CA-only truststore for all public APIs | Drops default public roots and causes outages | Separate clients/truststores or use an explicit merge policy |
| Using global `javax.net.ssl.trustStore` without checking other dependencies | Alters trust scope for the entire JVM | Use client-specific SSLContext |
| Using Netty `secure(SslProvider)` without hostname config | Some overloads do not enable verification by default | Enable configurer and test SAN mismatch |
| Terminating TLS at ingress then sending Basic over unassessed HTTP | Backend hop can leak secrets | Protect backend hop per trust model |
| Trusting `X-Forwarded-Proto: https` from any client | Header spoofing | Trust only authenticated proxies |
| Using mTLS client cert in place of authorization | Service identity granted overly broad access | RBAC/ABAC by principal/tenant/resource |
| Proxy TLS inspection with unreviewed CA | Proxy can view tokens/data | Clear policy, secure root distribution, audit |
| Putting `Proxy-Authorization` in origin auth or vice versa | Credentials leaked to wrong host | Separate proxy authentication and origin authentication |
| Disabling TLS 1.3/1.2 to enable TLS 1.0 | Downgrades security | Align server/proxy to current baseline |
| Retrying all `SSLHandshakeException` indefinitely | Wastes resources without fixing chain | Classify and fail closed on security errors |
| Replacing truststore file expecting pooled TLS sockets to reverify | New trust policy not applied to existing connections | Recreate/drain HTTP clients/connections |
| Waiting for cert expiration to rotate | Outage when NotAfter arrives | Monitoring, automated issuance, canary rotation |
| Storing truststore password in Git or logs | Secret leak and operational risk | Secret manager / permissions / rotation |
| Logging full TLS debug on every production request | Metadata leak, log explosion, CPU overhead | Time-bounded, redacted, authorized logging |

### 21.1. Code Review Checklist

- [ ] Does the base URI always use HTTPS with allowlisted host/port and no userinfo?
- [ ] Has the actual JDK/Spring/HC5/Netty transport been identified?
- [ ] Is the leaf/intermediate/root chain properly configured on the server?
- [ ] Do trust anchors come from an authenticated source, scoped per dependency?
- [ ] Does the DNS/IP SAN match the URI, without relying on CN or skipping hostname verification?
- [ ] Are algorithms, EKU/KeyUsage, validity, and revocation policy checked?
- [ ] Are HTTPS → HTTP redirects and redirects to foreign hosts blocked/re-evaluated?
- [ ] Are TLS endpoints before/after proxies/ingress accurately documented?
- [ ] Does mTLS have client keystore and server truststore in the right directions, with server-side authorization still enforced?
- [ ] Do TLS handshake/pool/connect/read/deadline stages have separate timeouts and metrics?
- [ ] Does cert/root rotation include distributing trust beforehand, canarying, and draining connections?
- [ ] Are there negative tests for untrusted CA, wrong SAN, expired certificate, and proxy/mTLS?
- [ ] Are raw private keys, passwords, and `Authorization` headers excluded from logs?

## 22. Advanced: Certificate Pinning, Transparency, and TLS 1.3 Early Data

These three topics frequently arise when teams aim to "harden HTTPS" or "reduce TLS latency," though they must be distinguished from **basic trust chain construction**.

### 22.1. Certificate/Public-Key Pinning as an Additional Policy

Pinning means the client accepts only a specific set of identified public keys or certificates in addition to (or alongside) CA trust policy. For example, an application may pin the **SubjectPublicKeyInfo hash** of a service key, not merely the root CA name.

**Benefit:** limits risk if a broadly trusted CA misissues a certificate for the hostname. **Drawback:** when a service rotates its public key or authorized proxy interception occurs, un-updated pins cause outages.

| Approach | When to consider | Risk |
| --- | --- | --- |
| PKIX + SAN + CA trust policy only | Most public HTTPS and managed private PKI | Depends on trust anchor set and CA issuance practices |
| Service-scoped private CA | Internal services needing restricted issuers | CA/key rotation must synchronize with clients |
| Public key pinning with backup pins | Specialized threat model, tightly controlled client/app | Complex rotation/emergency rollback |
| Pinning exact leaf certificate bytes | Very fragile across renewals | Outage on every cert reissue |
| Disabling PKIX to check only a custom hash | **Avoid** | Easily bypasses SAN, expiry, EKU, revocation/algorithm policy |

If the business requires pinning, maintain **backup keys/pins**, plan rollouts before rotation, test expiry/emergency procedures, and assign clear ownership. Pinning does not replace hostname matching, TLS protocol validation, or private key protection. [RFC 9525 §6.6](https://www.rfc-editor.org/rfc/rfc9525#section-6.6) discusses the difference between reference identity matching and pinning.

### 22.2. Certificate Transparency (CT)

In the public CA ecosystem, **Certificate Transparency logs** help parties monitor issued certificates, detect anomalous issuance, and support root program policies. However, CT does not mean:

- A logged certificate is automatically trustworthy for Inventory.
- The JVM `HttpClient` always enforces full CT policy across every runtime.
- Root/internal private PKI must follow the same CT policy as the public web.
- CT replaces PKIX path validation or SAN hostname matching.

For public-facing services, operations should monitor CT/issuance for organizational domains and respond to unexpected certs. For Java clients, determine whether CT enforcement happens at the browser, gateway, or managed security layer rather than assuming it is built in.

### 22.3. TLS 1.3 Session Resumption and 0-RTT

TLS 1.3 supports resumption and may support **0-RTT early data** in suitable configurations. 0-RTT lets some application data be sent earlier, but introduces **replay risks**. [RFC 8446 §8](https://www.rfc-editor.org/rfc/rfc8446#section-8) describes 0-RTT replay issues.

For HTTP clients:

- Do not assume Java/Spring WebClient uses 0-RTT simply because TLS 1.3 is negotiated.
- Be especially cautious with side-effecting `POST`/`PATCH` requests; do not permit unsafe operations over early data without appropriate server replay protection policies.
- For APIs with side effects, apply idempotency keys and server contracts, yet **do not assume a single key replaces all replay limits of the TLS/HTTP stack**.
- Never enable 0-RTT to fix latency before measuring connection reuse, handshake cost, pool capacity, and HTTP/2 streams.

### 22.4. HSTS Is Not Guaranteed by Every Java HTTP Client

`Strict-Transport-Security` can instruct **HSTS-capable browsers** to prefer HTTPS per policy, but JDK `HttpClient`, Apache HC5, and Netty are not required to enforce HSTS like browsers. In service-to-service integrations, the application itself must **require HTTPS** and reject insecure downgrades/redirects; never rely on server HSTS to "fix" an `http://` URL in config.

### 22.5. Errors That Look Like HTTPS Issues but Are Outside PKI

| Symptom | What might it be? | Diagnostic path |
| --- | --- | --- |
| Right host, valid certificate, yet HTTP 404 | Route/path/service response | Verify URI, path, API contract |
| TLS succeeds, returns 401 | Missing/invalid Basic/Bearer credentials | Fix authentication; do not touch truststore |
| TLS succeeds, returns 403 | Principal lacks permissions | Authorization/tenant rules; do not change server cert |
| HTTP 503 after TLS | Overloaded upstream/gateway | Timeouts, retries, bulkhead, health |
| Fast TLS handshake, slow request | Connection pool, server processing, body stream | Analyze pending acquire and response latency |
| `SSLHandshakeException` in one zone only | Chain/cert/SNI differs per instance | Test each TLS endpoint/route |
| `SSLHandshakeException` through proxy | Corporate CA/proxy TLS interception or SNI | Verify proxy policy and actual peer cert |
| HTTP/2 negotiation fails though TLS is valid | ALPN/HTTP protocol mismatch | Inspect HTTP versions/transport |

The goal is **not fixing the wrong layer**: CA trust does not solve HTTP 403, raising read timeout does not solve SAN mismatch, and adding pool connections does not fix an expired certificate.

## 23. Self-Check Questions

1. Is an `https://` URL enough to guarantee the client is talking to the right server? Why or why not?
2. Does the TLS handshake happen before or after the application receives HTTP 200/401/503 from the origin?
3. How do TLS's confidentiality, integrity, and server authentication differ from HTTP Basic/Bearer Authentication?
4. What is SNI used for, and why doesn't SNI replace hostname verification?
5. How does ALPN relate to HTTP/2?
6. What do `Certificate` and `CertificateVerify` prove in a TLS 1.3 handshake?
7. Does the server need to send its private key to the HTTP client so the client can verify the chain?
8. Which fields in an X.509 leaf certificate help the client verify the right server?
9. How do a root CA, intermediate CA, and leaf certificate differ?
10. Must the root CA appear in the certificate chain sent by the server?
11. How can a cross-signed intermediate cause two runtimes to build different chains?
12. Why does a self-signed certificate not automatically become a trust anchor?
13. What roles do `BasicConstraints CA:TRUE` and `KeyUsage keyCertSign` play on an intermediate CA?
14. What does `EKU serverAuth` mean when verifying a server certificate?
15. Why does a certificate with `CN=inventory.example` but no DNS SAN fail modern hostname matching rules under RFC 9525?
16. Does a `*.example` wildcard match `a.b.example` or `example`?
17. If the URL uses an IP address while the certificate only has a DNS SAN, what should the outcome be?
18. Why does changing the HTTP `Host` header not automatically fix a TLS identity mismatch?
19. How does a truststore differ operationally from a keystore even though Java uses the `KeyStore` API for both?
20. Does it make sense to import a server private key into a client truststore?
21. How can creating a custom `SSLContext` that trusts only a corporate root affect public HTTPS sites?
22. Why might a browser succeed while a Java `HttpClient` still gets a PKIX error?
23. Can AIA help retrieve intermediate certificates, and can you assume every JDK fetches it automatically?
24. Is revocation via CRL/OCSP automatically and fully enabled in every Java client using HTTPS?
25. Should an unexpired certificate with a wrong SAN be accepted?
26. Under CA/Browser Forum BR effective December 2026, what is the maximum validity period in days for public TLS subscriber certificates issued from 2026-03-15? Does this apply directly to every private PKI?
27. What does `openssl s_client -showcerts` tell you, and why does it not prove the JVM will trust it?
28. How do OpenSSL's `-servername` and `-verify_hostname` parameters serve different purposes?
29. What logging risks does `-Djavax.net.debug=ssl,handshake,trustmanager` carry?
30. How does `HttpClient.Builder.sslContext(...)` affect trust policy, and what remains true about hostname checks?
31. In Reactor Netty, what hostname verification caveat does `secure(SslProvider)` have compared to `secure()`?
32. Why is Netty custom CA via `SslContextBuilder.trustManager(...)` different from disabling TLS verification?
33. What metadata can a forward proxy CONNECT tunnel see when not performing TLS interception?
34. When a TLS inspection proxy is authorized, whose certificate issuer will the client see?
35. Does terminating TLS at ingress automatically protect the ingress → backend hop?
36. In a service mesh, who might be the Java process's actual TLS peer?
37. Which direction of authentication does mTLS add compared to standard server-auth TLS?
38. Does an mTLS client need both a truststore and a keystore/private key? What is each used for?
39. If mTLS succeeds, does the server still need authorization by service/tenant/resource?
40. If a proxy forwards a client identity header, what trust constraints does the backend need?
41. Why are TCP connect timeout, TLS handshake timeout, and HTTP read timeout not synonymous?
42. Does connection pool reuse trigger a new TLS handshake on every request?
43. When a root CA is revoked, why might replacing the truststore on disk be insufficient for pooled connections?
44. How does rotating a leaf under the same root compare to rotating a root CA in terms of client impact?
45. Why should negative cases like SAN mismatch, untrusted CA, and expired certificate be tested instead of only testing GET 200?
46. Is asserting an exception in a test enough to prove credentials were not forwarded to a foreign host? What must be measured?
47. What risks does certificate pinning pose during key renewal/rotation?
48. Does Certificate Transparency replace PKIX + SAN hostname verification?
49. What risk does TLS 1.3 0-RTT pose for side-effecting POST requests?
50. Why can't you rely on server HSTS to make every Java HTTP client automatically upgrade HTTP to HTTPS?

## 24. Official References

- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS 1.3 handshake, CertificateVerify, key schedule, and 0-RTT replay.
- [RFC 5246 — TLS 1.2](https://www.rfc-editor.org/rfc/rfc5246): TLS 1.2 baseline for systems still supporting compatibility.
- [RFC 5280 — Internet X.509 PKI Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): X.509 certificates, CA constraints, PKIX path validation, and CRLs.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): proper DNS/IP/URI SAN usage, wildcards, and deprecating CN-ID fallback.
- [CA/Browser Forum — TLS Baseline Requirements](https://cabforum.org/working-groups/server/baseline-requirements/requirements/): rules for public TLS server certificates, as of v2.3.2 dated 2026-12-03.
- [Java 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): TLS/SSLContext, redirects, timeouts, and HTTP client lifecycle.
- [Java 21 — TrustManagerFactory](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/TrustManagerFactory.html): initializing trust managers from trust material/PKIX.
- [Java 21 — SSLContext](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/net/ssl/SSLContext.html): JSSE TLS context, key managers, and trust managers.
- [Java 21 — KeyStore](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/security/KeyStore.html): trusted certificate/private key entries and PKCS#12/JKS.
- [Java 21 — JSSE Reference Guide](https://docs.oracle.com/en/java/javase/21/security/java-secure-socket-extension-jsse-reference-guide.html): TLS trust, keystores, debug, algorithms, and endpoint identification.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): RestClient and HTTP request factories.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive HTTP client, connectors, and response handling.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): SSL/TLS, handshake timeout, SNI, ALPN, proxies, and connection pooling.
- [Reactor Netty — HttpClient Javadoc](https://projectreactor.io/docs/netty/release/api/reactor/netty/http/client/HttpClient.html): `secure()` and overloads with hostname verification policies.
- [OpenSSL — s_client manual](https://docs.openssl.org/master/man1/openssl-s_client/): inspecting chain/handshake, hostname verify, and CA options.
- [OpenSSL — x509 manual](https://docs.openssl.org/master/man1/openssl-x509/): inspecting certificate subject/issuer/SAN/validity.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS versions, certificates, secure channels, and server-side configuration.
- [OWASP — TLS Cipher String Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/TLS_Cipher_String_Cheat_Sheet.html): deployment-appropriate TLS cipher policies.

**Conclusion:** A reliable HTTP client does not merely connect to an `https://` URL; it verifies the **X.509 chain from leaf through intermediates to an appropriate trust anchor, checks SAN against hostname/IP, validity, key usages, and TLS policy**. Root CAs belong in the client truststore; server private keys stay in the server keystore and are never mixed up. With proxies, ingress, and mTLS, always explicitly identify the **TLS peer** and the hops capable of reading headers/credentials. Configuring JDK HttpClient, Spring RestClient, or WebClient must preserve certificate and hostname verification; every CA/certificate change requires rollout, negative tests, and monitoring. **When TLS validation fails, fix the certificate, chain, or trust boundary—never "fix" it by disabling security.**
