# Certificate Chains, Hostnames, and Endpoint Identity Verification

## Learning Objectives

After completing this lesson, you will be able to:

1. Explain why **encrypted HTTPS lacking proper server authentication** remains vulnerable to endpoint impersonation attacks.
2. Distinguish **certificate**, **public/private key**, **certificate authority (CA)**, **trust anchor**, **leaf certificate**, **intermediate CA**, and **certificate chain**.
3. Describe how a client builds a certificate path to an **authorized trust anchor**, checking signatures, validity periods, CA constraints, key usage purposes, and service identity.
4. Validate a **hostname** against the URL name and **Subject Alternative Name (SAN)**; distinguish DNS names from IP literals, wildcards, and Common Names.
5. Distinguish the roles of **DNS resolution**, **TLS SNI**, **certificate hostname validation**, **HTTP Host / :authority**, and **service routing**.
6. Understand why a server presenting a valid certificate for **another domain** is not the server the client intended to call.
7. Diagnose common errors: expired certificates, missing intermediates, untrusted roots, hostname mismatches, proxy/CDN misconfigurations, clock skew, key/certificate mismatches, or unmet certificate policies.
8. Understand peer authentication boundaries with **TLS termination**, proxy inspection, private CAs, service meshes, and **mTLS**.
9. Use Java `HttpClient`, `curl`, and OpenSSL to inspect HTTPS connections **without disabling certificate verification**.
10. Design a certificate issuance/rotation checklist and test matrix for HTTP APIs handling sensitive data.

This lesson belongs to the **HTTP Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module covers the entire HTTP request–response path via URLs, methods, status codes, headers, bodies, protocol versions, and connections; while practicing caching, redirects, content negotiation, and transport errors semantically. In this lesson, the primary subject is **the identity of the TLS endpoint to which an HTTP client connects**, specifically via **certificate chains and hostnames**.

> **Principle:** Encryption prevents outsiders from reading/modifying payloads on the TLS hop; **identity authentication** tells the client that the encrypted channel terminates at **the intended service**. Without validating both the certificate chain **and** the hostname, a connection cannot be considered fully server-authenticated.

---

## 1. Opening Scenario: Encrypting to the Wrong Party

An application wants to send a token to:

```text
https://api.learning.example.test/users/me
```

An attacker hijacks DNS or the network path and directs the client to a different machine. That machine also supports TLS and presents a certificate issued for:

```text
malicious.example.test
```

If the client **accepts all certificates** or **skips hostname verification**, the exchange can unfold as follows:

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant A as Impersonating Machine
    participant S as Real API
    Note over C: Wants to call api.learning.example.test
    C->>A: Connects to redirected address
    A-->>C: Certificate for malicious.example.test
    Note over C: If hostname verification is skipped...
    C->>A: Sends Authorization over TLS to A
    Note over A: Impersonator reads token after decryption
    Note over S: Real API never receives the request
```

**Encryption cannot save this scenario** if the client picked the wrong peer and failed to verify that the peer is authorized to represent the target hostname.

### Two Distinct Checks

- **Certificate path validation:** Was the server certificate validly issued and constrained under an authorized trust anchor?
- **Service identity / hostname validation:** Does that certificate confirm **the exact service name the client intends to access**?

A valid CA-signed certificate for `malicious.example.test` is still **invalid** as proof of identity for `api.learning.example.test`.

## 2. Distinguishing Four Concepts: Address, Identity, Connection, and Permission

| Concept | Answers the Question | Example |
| --- | --- | --- |
| **Network address** | Where to send packets? | IP `192.0.2.10` |
| **Service identity** | Who do I actually want to talk to? | `api.learning.example.test` |
| **TLS peer authentication** | Did the peer prove authority to use the expected identity? | Certificate chain + SAN + handshake |
| **HTTP/application authorization** | What is the caller allowed to do after connecting? | GET lesson, update account |

### Do Not Substitute One Layer for Another

- DNS returning an IP **does not prove** the machine at that IP is the intended API.
- A server returning a valid TLS certificate for **another name** does not prove the right identity.
- A valid certificate **does not prove** the user is permitted to read every resource.
- An HTTP status `200` **does not prove** the app is secure if the client connected to a fake peer.
- TLS protecting the body **does not make `POST` idempotent** when retrying after a timeout.

These are independent boundaries that must be properly understood in HTTP communication.

## 3. From URL to TLS Endpoint: Where Does Each Name Appear?

Given the URI:

```text
https://api.learning.example.test:8443/lessons/42?lang=vi
```

the client processes several distinct pieces of information:

```text
Scheme:          https
URL host:        api.learning.example.test
Port:            8443
Path:            /lessons/42
Query:           lang=vi

DNS resolution:  api.learning.example.test -> destination IP
TLS SNI:         usually states api.learning.example.test
Cert SAN:        must match expected identity
HTTP authority:  api.learning.example.test:8443
```

### A Boundary Diagram

```mermaid
flowchart TD
    A[URI the user/app intends to call] --> B[Parse scheme, host, port]
    B --> C[DNS or address resolution]
    C --> D[Establish TCP/TLS or QUIC/TLS]
    B --> E[Expected service name]
    D --> F[Receive certificate and handshake]
    F --> G[Validate chain/policy]
    E --> H[Validate SAN/hostname]
    G --> I{Both pass?}
    H --> I
    I -- No --> J[FAIL CLOSED, do not send secrets]
    I -- Yes --> K[Send HTTP request over authenticated TLS channel]
```

**The source of truth for the hostname to verify is usually the target name in the URI chosen by the application**, not a name returned by a server/proxy after network-level redirection.

## 4. What Does an X.509 Certificate Contain?

An X.509 certificate used for a TLS server contains CA-signed data, including important fields:

| Field/Extension | Meaning |
| --- | --- |
| **Subject** | Subject information per certificate structure |
| **Issuer** | Name of the entity issuing the certificate |
| **Serial number** | Serial number within the issuer's scope |
| **Validity** | `notBefore` / `notAfter` |
| **Subject Public Key Info** | Subject's public key and algorithm |
| **Signature Algorithm/Value** | Issuer's signature over the certificate |
| **Subject Alternative Name (SAN)** | Identities such as DNS names or IP addresses |
| **Basic Constraints** | Whether the certificate is a CA, depth constraints |
| **Key Usage** | Cryptographic operations appropriate for the key |
| **Extended Key Usage (EKU)** | Extended purposes, e.g., `serverAuth` |
| **Name Constraints** | Namespace constraints enforceable on a CA |
| **Authority/Subject Key Identifier** | Aids key identification and chain building |
| **AIA / CRL Distribution Points** | Metadata usable for locating intermediates/revocation status |

Not every field/extension appears in every certificate, and how a client enforces policy depends on the TLS stack/trust policy.

### A Certificate Is Signed Proof, Not a Secret

A **public certificate** can generally be sent openly to clients. The corresponding **private key must be kept secret** on the authorized endpoint.

If you download a `.crt` or `.pem` file containing a public certificate, that does not mean you possess the private key.

## 5. Private Key, Public Key, and Proof of Possession

The server certificate contains the **public key**. The TLS endpoint must prove it is authorized to use the **corresponding private key** during handshake authentication.

In TLS 1.3, the `CertificateVerify` message is part of the server signing the handshake transcript with the appropriate key; other TLS versions/mechanisms have different procedures.

### Why Are Both Certificate and Proof of Possession Needed?

An attacker can download the public certificate of `api.learning.example.test` from the Internet. If simply resending that certificate were enough to be trusted, an attacker could easily impersonate the server.

TLS does not stop at inspecting the certificate file; the handshake must establish keys and authenticate per protocol algorithms. An attacker with only the public certificate **does not automatically possess a valid private key** to complete authentication.

### What If a Private Key Is Compromised?

When a server private key is genuinely compromised, severity depends on the key, protocol, and attacker capabilities, requiring an incident response process:

1. Stop using/rotate the compromised key.
2. Issue a new certificate and key.
3. Deploy securely to TLS endpoints.
4. Execute revocation/notification policies per the applicable ecosystem.
5. Audit logs and scope of compromise.
6. Review secret/key storage and access permissions.

**Merely extending the expiration date while keeping a compromised private key does not solve the core problem.**

## 6. Leaf, Intermediate, and Root: Distinct Roles

A chain is typically visualized as:

```text
Root CA — trust anchor already in client
      |
      | issues / signs subordinate CA cert
      v
Intermediate CA
      |
      | signs server certificate
      v
Leaf certificate
      |
      v
api.learning.example.test
```

### Leaf Certificate

- Represents the server/TLS endpoint.
- Contains the server's public key.
- Contains authorized hostnames/IPs in SAN.
- Has appropriate validity and constraints.
- Typically **has no authority to issue CA certificates**.

### Intermediate CA

- A CA subordinate to a root or another CA.
- Signed by an authoritative CA.
- Has `BasicConstraints: CA:TRUE` and appropriate constraints.
- Can issue server certificates within permitted policy scope.

### Root CA / Trust Anchor

- The trust anchor pre-authorized in the client's trust store.
- May be a pre-installed self-signed root.
- The root **does not necessarily have to be sent by the server** in the TLS handshake.
- Trust anchors are a client/organization decision, not "any root on the Internet."

**Trust does not start from the leaf certificate sent over the network.** It starts from the set of trust anchors the client proactively accepts.

## 7. How Signature Chains Are Validated

Example:

```text
Leaf L is signed by Intermediate I.
Intermediate I is signed by Root R.
Client already trusts Root R.
```

A conceptual validation process:

1. Read the leaf sent by the TLS server.
2. Build a path from the leaf through one or more CA certificates.
3. Verify signatures and algorithms along the path.
4. Verify CA certificates are authorized to sign CAs/leaves per policy.
5. Check validity periods and relevant constraints.
6. Terminate the path at an authorized trust anchor.
7. Verify the leaf suits the **TLS server authentication** purpose.
8. **Separately:** verify the host identity requested by the application.

```mermaid
flowchart TD
    L[Leaf certificate] --> I{Valid signature and issuer?}
    I -- No --> F[FAIL]
    I -- Yes --> C[Intermediate CA]
    C --> B{BasicConstraints, KeyUsage, and policy pass?}
    B -- No --> F
    B -- Yes --> R{Builds to an authorized trust anchor?}
    R -- No --> F
    R -- Yes --> V{Validity/policy pass?}
    V -- No --> F
    V -- Yes --> H{Hostname matches SAN?}
    H -- No --> F
    H -- Yes --> OK[Peer identity validated]
```

This diagram is a **conceptual model**, not a complete definition of all RFC 5280 PKIX algorithm steps.

## 8. Matching Issuer and Subject Names Is Not Enough

An incorrect oversimplified check:

```text
if leaf.issuer == intermediate.subject:
    trust leaf
```

Issuer/subject names are merely identifying metadata in the certificate. The client must also verify **the cryptographic signature with the proper public key** and all constraints.

Similarly:

```text
if root.subject == "Trusted Root":
    trust it
```

is wrong. An attacker can generate a self-signed certificate and set Subject to a famous root's name. A trust anchor must be identified by **the actual key/certificate managed by the client**, not just a name string.

### A Memorable Rule

**A CA name is not a password**, and **a hostname in Subject is not self-proving**. Security comes from **signatures and the trust chain** combined with **validating the intended target identity**.

## 9. Why Servers Usually Send Intermediates But Don't Need to Send the Root

A TLS server usually sends:

```text
Leaf certificate
Intermediate certificate(s)
```

The client already has the **root trust anchor** in its trust store. Sending a self-signed root does not make it more trustworthy; the client must still rely on its own trust store.

### When an Intermediate Is Missing

The client may report errors like:

```text
unable to get local issuer certificate
certificate path building failed
unknown_ca
```

Some clients can fetch intermediates via supplementary mechanisms like AIA fetching; others do not or are blocked by network policy.

**Do not rely on a browser auto-fetching intermediates to conclude the server chain is configured properly for all clients.** Configure the server to present the proper chain.

### When the Server Sends the Root

Not necessarily a critical security flaw in every context, though generally **unnecessary**. What matters is that the server sends the right leaf/intermediates and the client can build a valid path to a trust anchor.

## 10. Certificate Paths May Not Be Unique

A CA may have an **intermediate that is cross-signed**, creating multiple valid or near-valid paths. Clients may choose a path fitting their trust anchors and policies.

```text
             Root A
                |
              Inter X
                |
               Leaf

             Root B
                |
          Inter X (cross-signed)
                |
               Leaf
```

An older client trusting Root A but not Root B may get a different result from a newer client, even when connecting to the same hostname.

### What to Understand When Diagnosing

- Clients do not necessarily use the exact chain another browser chose.
- JVM/container and OS root stores may differ.
- SHA/signature algorithm policies may differ across versions.
- Improperly presented intermediates can create hard-to-build paths.
- Path building can be affected by available intermediates or constraints.

**Do not solve this by accepting all certificates.** Inspect the trust anchors, chain, and policy of the actual client.

## 11. Basic Constraints and Key Usage Prevent Certificate "Privilege Escalation"

A leaf certificate issued for a TLS server must not by default possess authority to issue certificates for other hostnames.

Extensions that enforce constraints:

| Extension | Example Meaning |
| --- | --- |
| `BasicConstraints CA:TRUE` | Certificate can act as a CA, if other conditions are met |
| `BasicConstraints CA:FALSE` | Leaf cannot be used as a CA |
| `pathLenConstraint` | Limits intermediate CA levels per PKIX rules |
| `KeyUsage keyCertSign` | Key is permitted to sign certificates when the certificate is a CA |
| `KeyUsage digitalSignature` | Supports signature usage in applicable TLS cases |
| `ExtendedKeyUsage serverAuth` | Certificate is suitable for server authentication per policy |
| `NameConstraints` | Restricts the namespace a CA may issue for |

### Mistake

```text
Intermediate certificate has a valid signature
=> surely permitted to sign any DNS hostname.
```

Not sufficient. It may be restricted by name constraints, policies, and key usage permissions.

### Note on EKU

Not every certificate presents EKU identically; TLS stacks enforce rules aligned with their profiles and policies. Do not simply grep for `serverAuth` and ignore other PKIX steps.

## 12. SAN Is Where Clients Verify the Server Name

**Subject Alternative Name (SAN)** is the extension containing identities certified by the certificate.

A certificate might contain:

```text
X509v3 Subject Alternative Name:
    DNS:api.learning.example.test
    DNS:api-backup.learning.example.test
```

When a client wants to call:

```text
https://api.learning.example.test
```

it checks the target hostname against the names authorized by the certificate per the HTTPS profile and appropriate matching algorithm.

### SAN Supports Multiple Name Types

| SAN name type | Example | Purpose |
| --- | --- | --- |
| `dNSName` | `api.learning.example.test` | DNS name |
| `iPAddress` | `192.0.2.10` | IP address |
| `uniformResourceIdentifier` | A profile-appropriate URI | Used in specific applications/profiles |
| `rfc822Name` | Email address | Not automatically an HTTPS hostname |

**For HTTPS to a DNS hostname, the focus is the certified DNS name.** Do not substitute arbitrary email/URI entries for a SAN DNS-ID when the client needs DNS hostname validation.

## 13. Common Name (CN) Is No Longer a Reliable Way to Name HTTPS Hosts

Older certificates may contain:

```text
Subject: CN=api.learning.example.test
```

In modern deployments, **do not expect CN fallback** when a certificate lacks SAN. Modern service identity verification specifications emphasize identities declared via the appropriate **SAN**.

### A Scenario

```text
URL host:
  api.learning.example.test

Certificate:
  Subject CN = api.learning.example.test
  SAN: none
```

Some legacy clients/versions might have accepted this; modern clients or strict policies may reject it.

**Proper fix:** issue a certificate with `subjectAltName = DNS:api.learning.example.test`. Do not disable hostname verification or force clients to use CN fallback to work around misconfiguration.

## 14. DNS Hostnames Differ from IP Literals

These two URIs do not share the same target identity:

```text
https://api.learning.example.test/status
https://192.0.2.10/status
```

The first URI has a **DNS hostname**; the second has an **IP literal**.

### When Calling by DNS Hostname

The client requires a certificate with a matching SAN DNS name:

```text
DNS:api.learning.example.test
```

### When Calling by IP Literal

The client requires a certificate containing a matching IP address SAN:

```text
IP Address:192.0.2.10
```

A SAN of:

```text
DNS:192.0.2.10
```

is not a guaranteed equivalent for validating an IP literal under modern profiles.

### Example IP Address

`192.0.2.10` belongs to a documentation example range. Do not assume this endpoint hosts a real HTTPS server.

### What If a Service Only Has a DNS Certificate But You Need to Connect to a Test IP?

One testing method is to **keep the DNS name in the URL** and override the connection address with a tool like `curl --resolve`. TLS SNI and hostname verification then continue using the meaningful DNS name from the URL.

## 15. Hostname and Certificate Comparison Table

| URL Client Wants to Access | SAN on Leaf | Hostname Evaluation |
| --- | --- | --- |
| `https://api.learning.example.test` | `DNS:api.learning.example.test` | Match |
| `https://api.learning.example.test` | `DNS:other.example.test` | Mismatch |
| `https://api.learning.example.test` | `DNS:learning.example.test` | Mismatch |
| `https://learning.example.test` | `DNS:*.learning.example.test` | Wildcard does not match apex |
| `https://api.learning.example.test` | `DNS:*.learning.example.test` | Can match per applicable wildcard rules |
| `https://a.b.learning.example.test` | `DNS:*.learning.example.test` | Does not match two label levels |
| `https://192.0.2.10` | `IP:192.0.2.10` | Matches IP SAN |
| `https://192.0.2.10` | `DNS:api.learning.example.test` | Does not match IP literal |
| `https://api.learning.example.test` | Matching CN, different DNS SAN | Do not override SAN with CN |
| `https://api.learning.example.test:8443` | `DNS:api.learning.example.test` | Name can match; port checked separately |

These examples assume the chain and all other certificate checks pass. **Hostname match is only one condition**, not a complete trust conclusion.

## 16. Wildcard Certificates: Match Specific Scope, Not Unlimited

A certificate with SAN:

```text
DNS:*.learning.example.test
```

is typically used to serve a single subdomain level such as:

```text
api.learning.example.test
media.learning.example.test
```

But it does not match by default:

```text
learning.example.test
v2.api.learning.example.test
```

### Caveats

- A wildcard does not represent every name across the entire DNS tree.
- Exact matching rules depend on profile, TLS client, and modern standards.
- Do not rely on multi-position or partial wildcards like `a*.example.test` or `*.*.example.test` as universally supported across clients.
- A wildcard certificate may be shared across multiple services, increasing blast radius if the **shared private key** leaks.
- Distributing wildcard private keys across multiple machines/services requires strict key management.

### Practical Design

If services have different trust boundaries, consider **separate certificates/keys per service** rather than sharing one wildcard key across an entire environment.

## 17. Case Sensitivity, IDNA, and Unicode Names

DNS names have canonicalization rules prior to certificate comparison.

### Case-Insensitive Standard DNS

`API.LEARNING.EXAMPLE.TEST` and `api.learning.example.test` represent equivalent DNS names under DNS rules. HTTPS clients must use the matching algorithm defined for DNS names, not raw byte comparisons of user-entered strings.

### Internationalized Domain Names

A domain containing Unicode characters can be represented in **A-label (Punycode)** form like `xn--...` after appropriate IDNA processing.

Do not write your own:

```text
urlHost.toLowerCase() == certificateSan.toLowerCase()
```

and conclude host validation is complete, because IDNA, wildcards, and canonicalization rules still apply.

### Unicode Confusables and Phishing

Two visually similar domain names can be two distinct DNS identities. An attacker can register a domain resembling a brand name and obtain a valid CA-issued certificate for **the fake domain**.

TLS validates **the name accessed**, not whether that name deceives users with lookalike characters. Additional protections in UX and domain monitoring are required.

## 18. Trailing Dots, CNAMEs, and Name Resolution

### Trailing Dots

A fully qualified DNS name may be written with a trailing dot:

```text
api.learning.example.test.
```

Clients may normalize/match per applicable rules; do not assume every library handles trailing dots identically. Operationally, use consistent hostnames and test supported clients.

### CNAME

DNS may return:

```text
api.learning.example.test
    CNAME edge.vendor-cdn.example.test
    A     192.0.2.10
```

This **does not automatically change** the name the client wants to verify.

If a user calls `https://api.learning.example.test`, the certificate presented at the TLS endpoint must be valid for **api.learning.example.test** per policy. Having only a SAN for `edge.vendor-cdn.example.test` is typically **insufficient**.

### Why

DNS routing and TLS service identity answer two different questions:

- CNAME/address: finding the path to the endpoint.
- SAN and trust: is the endpoint authorized to represent the intended service name?

Do not treat resolved DNS records as a "permission to rename" the certificate without verification.

## 19. SNI Helps the Server Pick a Certificate, But Is Not Proof of Identity

**Server Name Indication (SNI)** is a TLS extension that typically lets the client specify the desired DNS name so the server/CDN picks the right certificate when one IP serves multiple hosts.

```text
Client connects to 192.0.2.10:443
  TLS ClientHello SNI = api.learning.example.test
  Server chooses certificate for api.learning.example.test
```

### Two Steps Not to Confuse

1. **SNI:** the client tells the server which name it wants served.
2. **Certificate/hostname validation:** the client verifies the server **actually** proves that identity.

If the client sends the right SNI but the server returns the wrong certificate, **it must be rejected**.

### SNI May Not Be Fully Encrypted

In many TLS deployments without ECH, SNI information is observable on the network. ECH is designed to protect part of ClientHello when supported, but **it does not change the requirement to verify the certificate matches the service identity**.

### When SNI Is Absent

The server may choose a default certificate, causing a hostname mismatch. Causes include very old clients, IP literal connections, TLS settings, or proxies. Do not fix this by disabling hostname verification.

## 20. `Host`, `:authority`, and SNI: Three Places Carrying Names, Three Roles

In HTTP/1.1, a request may contain:

```http
GET /lessons/42 HTTP/1.1
Host: api.learning.example.test
Accept: application/json
```

In HTTP/2 or HTTP/3, authority is typically expressed via the `:authority` pseudo-header per protocol rules.

TLS SNI belongs to the **handshake**, before the HTTP payload is sent.

| Name | Protocol Layer | Role |
| --- | --- | --- |
| URL host | URI called by client | Expected target identity/authority |
| SNI | TLS ClientHello | Assists server in choosing certificate/virtual host |
| Cert SAN | X.509 | Identities certified by the certificate |
| `Host` / `:authority` | HTTP | Request authority/routing identifier |
| DNS IP | Networking | Address for sending packets |
| Proxy upstream target | Infrastructure | Next backend selected by proxy |

### Risks When They Are Inconsistent

- Server picks host A's certificate while the HTTP router handles host B.
- Gateway routes to another tenant.
- Host-header injection generates fake absolute URLs.
- Redirects or password reset links point to unintended domains.
- Cache keys partition improperly by authority.
- Client sends credentials to an endpoint outside the trust boundary.

### Practical Rule

Do not treat an arbitrary client-supplied `Host` header as **proof** that the certificate matches the URL name. Services and reverse proxies must validate authority/routing against their own policies.

## 21. When DNS Is Tampered With, How Does Hostname Verification Still Work?

Suppose:

```text
Client wants:
  https://api.learning.example.test

Malicious DNS returns:
  203.0.113.20 (attacker's server)
```

If the attacker only has a certificate for `attacker.example.test`, a compliant TLS client will detect the mismatch and reject it.

### However, This Is Not Absolute Immunity Against All Attacks

A system remains at risk if:

- A CA/trust anchor is abused to issue a certificate for the real name.
- The real certificate's private key is compromised.
- An unwanted root CA was installed on the client.
- Users are directed to a **different domain** holding an attacker's valid certificate.
- The client ignores certificate errors just to make requests "work."
- DNS/IP resolves to an organization-trusted TLS proxy authorized to terminate.

**Hostname validation is a critical barrier**, but must be combined with CA governance, key management, DNS security, endpoint security, and anti-phishing per the threat model.

## 22. Validity: `notBefore` and `notAfter`

Every certificate typically has a validity window:

```text
Not Before: start timestamp
Not After:  end timestamp
```

The client checks against its clock and policy.

### Common Errors

- Certificate has expired.
- Certificate has not yet reached `notBefore` (early deployment or wrong clock).
- Container/VM clock drift.
- New certificate issued, but edge still serves old certificate.
- An intermediate certificate in the chain expired even though the leaf is still valid.

### Why Not Use Short-Term Retries to "Fix" an Expired Certificate?

If a certificate is genuinely expired, retrying after 200ms, 400ms, and 800ms will likely keep failing and amplify error traffic. It is a **configuration/trust error**, not a transient failure suitable for default retries.

### During Ongoing Rotation

Some backends may serve the new certificate while others still serve the old one. Retrying to another node might coincidentally succeed, but that **does not justify keeping misconfigured nodes** or skipping certificate verification. Fix deployment and health checks.

## 23. Clock Skew: Where Is Time Used?

In HTTP security, there are at least three types of time:

| Time | Purpose | Example |
| --- | --- | --- |
| Certificate validity | Confirm certificate is within its issued period | `notBefore`/`notAfter` |
| Token/session validity | Determine whether credentials are still valid | JWT `exp` or session TTL |
| HTTP retry timing | Determine deadlines/`Retry-After` | Monotonic elapsed, wall-clock HTTP-date |

### Do Not Mix Clocks

In Java:

- `Instant.now()` is wall clock time useful for real calendar dates/times.
- `System.nanoTime()` is a monotonic-style elapsed clock for intra-process deadlines.

Do not compare `System.nanoTime()` directly against `notAfter`, as it is not a calendar timestamp.

### Do Not "Fix" by Skipping Date Checks

If certificate validation fails due to an incorrect machine clock, fix **the system clock**. Do not disable validity checks or push fake certificates into the trust store.

## 24. Revocation: An Unexpired Certificate Can Still Be Revoked

A CA can revoke a certificate prior to `notAfter`, for example due to private key compromise or misissuance.

Related mechanisms may include:

- **CRL — Certificate Revocation List**.
- **OCSP — Online Certificate Status Protocol**.
- **OCSP stapling** when the server provides appropriate status.
- Browser/platform-specific revocation mechanisms and policies.

### Practical Limitations

- Not every client or trust profile mandates online revocation checking for every certificate.
- Status may be cached, missing, or OCSP/CRL endpoints may be unreachable.
- **Soft fail** vs. **hard fail** policies affect outcomes when checks are unavailable.
- CA revocation and browser CT/infrastructure policies are not the exact same mechanism.

**An unexpired certificate does not guarantee it has not been revoked.** At the same time, **do not promise that every TLS client immediately blocks revoked certificates**, as behavior depends on policy/implementation.

## 25. How Does Certificate Transparency (CT) Help?

In the public web certificate ecosystem, **Certificate Transparency** supports mechanisms for logging and monitoring issued certificates.

Purposes:

- Helps detect unexpected certificates issued for a domain.
- Supports monitoring CA operations.
- Increases issuance transparency.

### CT Does Not Replace

- Certificate signatures/chains.
- Hostname validation.
- Private-key security.
- Revocation policies.
- Application authorization.

A certificate logged in CT **does not mean** an application is authorized to access private resources or that the server is uncompromised.

### Operational Suggestion

For critical domains, organizations can set up alerts for unusual certificate issuance. However, having CT monitoring **does not allow trusting arbitrary certificates sent by servers**.

## 26. Trust Store: Who Decides Which Roots Are Trusted?

A client needs a set of trust anchors. That set can come from:

- The OS certificate store.
- The browser certificate store.
- Java Runtime `cacerts` or a JVM-configured trust store.
- An application-specific trust store.
- Organization-distributed private CAs under controlled management.

### Why Does a Browser Succeed While Java Reports an Error?

Several possibilities:

1. Browser and JVM use different trust stores.
2. Java runtime is too old or policy rejects the algorithm/CA.
3. Server omits an intermediate and the browser has a path-completion mechanism.
4. Java is routed through a different proxy.
5. Java client uses a different URL hostname than the browser.
6. Container lacks required CA configuration.
7. DNS/network policy routes clients to different TLS endpoints.

**Do not conclude "Java has an SSL bug" solely from this difference.** Compare URL names, observed certificate chains, proxy paths, and trust configuration.

## 27. Adding a Private CA Properly

An internal service may use certificates issued by a **private CA**.

Example:

```text
Internal Root CA (managed)
      |
      v
Internal Intermediate CA
      |
      v
service-a.internal.example.test
```

The client must trust the right CA per policy and still verify the leaf's SAN.

### Process

1. Verify the identity/fingerprint of the trusted root or intermediate from an official administrative source.
2. Select the trust store scoped appropriately to the application.
3. Add the CA certificate with minimum necessary privileges.
4. Never trust a CA received from an unfamiliar URL/email without verification.
5. Verify the leaf's hostname and EKU after importing.
6. Define a rotation/revocation lifecycle.
7. Document ownership and test/production environments.

### Do Not Arbitrarily Add Leaf Certificates Instead of CAs Without Understanding Trust Semantics

Pinning/adding a leaf to a trust store may make connections work in some setups, but has different effects on rotation and policy; it must be intentional, not a workaround for missing intermediates.

### Do Not Enable Trust-All

A trust manager accepting any chain completely masks CA errors, expired certificates, and peer impersonation. That is never a valid production fix.

## 28. TLS Termination: When the Client Authenticates the Gateway Instead of the Origin

Common architecture:

```mermaid
flowchart LR
    C[Browser/Mobile] -- "TLS 1: authenticates edge.example.test" --> E[Edge/CDN]
    E -- "TLS 2: authenticates origin service" --> G[Gateway]
    G -- "TLS 3 / mTLS" --> S[Application]
```

External clients authenticate **the edge/CDN certificate** serving the public domain. That does not mean the client automatically authenticates the origin backend's certificate.

### Questions to Answer

- Where does **TLS 1** terminate?
- Is the edge authorized to decrypt request bodies/tokens?
- Does **TLS 2** actually verify the origin's SAN/chain, or just "turn on HTTPS" with verification disabled?
- Which DNS name/IP does the gateway use to call internal services?
- Is mTLS used for workload identity?
- How are secrets and access logs protected at each endpoint?

### An Upstream Connection Using HTTPS Without Verification

```text
Edge -- HTTPS with verify disabled --> Origin
```

may encrypt traffic, **but does not authenticate the real origin**, leaving it vulnerable to MITM within that boundary. TLS to the origin requires both **encryption** and **peer identity validation** per policy.

## 29. Proxy CONNECT and TLS Inspection

Two distinct proxy modes:

### Tunnel Proxy

```text
Client -- CONNECT tunnel --> Proxy --> TLS handshake to Origin
```

The proxy mainly forwards TLS bytes and cannot by default read the inner HTTP body without terminating TLS.

### TLS-Inspecting Proxy

```text
Client -- TLS A --> Inspection Proxy -- TLS B --> Origin
```

The proxy may present a certificate signed by an organizational CA configured as trusted on the client. It can read and inspect HTTP payloads.

### Impact on Hostname Diagnostics

- A client may see an enterprise CA issuer instead of a public CA.
- Users outside the corporate network may see a different chain.
- Apps using certificate pinning may fail behind TLS inspection.
- A trust store lacking the corporate CA may reject the connection per policy.
- Having a certificate matching the hostname does not prove **no intermediary exists** when the intermediary's CA is trusted by the client and authorized to terminate.

### Protection

Understand and **explicitly** govern TLS interception if present; never install unknown root CAs just to make an application connect.

## 30. mTLS: Both Sides Must Authenticate Certificates

Standard client → server HTTPS:

```text
Client authenticates server certificate.
Server authenticates user via token/cookie or other means.
```

**Mutual TLS (mTLS)**:

```text
Client authenticates server certificate.
Server requests and authenticates client certificate.
```

### Both Sides Have Their Own Trust Anchors

- Client needs server trust chain and hostname.
- Server needs trust chain and **client identity** per policy.
- Client certificate needs appropriate EKU/constraints for `clientAuth` if policy requires.
- Server must map certificate identity to an authorized workload/device.
- Possessing a valid client certificate alone does not grant access to every API endpoint.

### Distinguishing mTLS Service Identity from User Authorization

An `orders-service` with a valid certificate to connect to `payments-service` may still **not be authorized** to modify another tenant's payments.

**mTLS protects and authenticates the connection**, while authorization checks **actions/resources/tenants**.

## 31. Redirects Can Change the Target Identity

An API returns:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api-alt.learning.example.test/lessons/42
```

If the client follows the redirect, it connects to a **new hostname**. It must:

1. Verify the new target's certificate/hostname.
2. Check whether the target is in the allowed list.
3. Check whether method/body may be resent per status rules.
4. Not forward `Authorization`, cookies, or secrets to an untrusted host.
5. Disallow HTTPS → HTTP downgrades for sensitive data.
6. Enforce deadlines and redirect limits to avoid loops.

### Mistake

```text
Initial certificate is valid
=> every Location returned by the server is a safe target.
```

The initial certificate authenticates **the initial server**, not arbitrary hostnames in `Location`.

### `307`/`308` Are Especially Important

They preserve method and body when followed. For write `POST`s or single-read body streams, verify replayability and business safety; a valid certificate at the target **does not solve idempotency**.

## 32. Reused TLS Connections and HTTP/2 Connection Coalescing

An HTTP client can reuse a TCP/TLS connection for multiple HTTP requests to the same origin when policy permits.

With HTTP/2, some clients may apply **connection coalescing** to use one connection for multiple origins under appropriate security/routing conditions.

### Do Not Oversimplify

```text
Certificate has SAN for host A and host B
=> a connection to A can always send requests for B.
```

That is **insufficient**. The client must also enforce origin authority rules, connection state, IP/routing, server support, and protocol/implementation security policies.

### Why Does It Matter?

- A wildcard/multi-SAN certificate can cover multiple hosts.
- An HTTP/2 connection can carry multiple concurrent streams.
- HTTP `:authority` still identifies each request's target.
- Proxies/servers must avoid misrouting tenants/origins.
- Misconfiguration can trigger `421 Misdirected Request` when the server is not authoritative for the target.

### `421` Does Not Mean "Disable Cert Checks and Retry"

If the server returns `421 Misdirected Request`, the client may need to connect to the proper origin and retry per HTTP rules, **never disabling hostname validation** to force a request over the wrong connection.

## 33. A Certificate for One IP Does Not Apply to Every Host Sharing That IP

One IP can serve multiple virtual hosts:

```text
192.0.2.10
  - api.learning.example.test
  - files.learning.example.test
  - public.learning.example.test
```

If you connect using URL `https://files.learning.example.test`, the certificate must match **files.learning.example.test** (or a valid wildcard), not merely be valid for `api.learning.example.test`.

### Why?

An IP is a **network address**, not proof that the server is authorized to serve every hostname resolving to it.

A CDN can use thousands of shared IPs; each domain still needs the right service identity per trust policy.

### Testing with an IP While Keeping the Hostname

The `curl --resolve` option lets you test a specific IP while keeping the URL as a hostname:

```bash
curl -v \
  --resolve api.learning.example.test:443:192.0.2.10 \
  https://api.learning.example.test/health
```

- The URL host remains `api.learning.example.test`.
- HTTP authority/SNI/hostname verification use the host appropriate to the request.
- TCP connects to the IP specified in the tool.
- The IP/hostname here are **illustrative data only**; no live server is assumed.

**Do not** use `https://192.0.2.10` and manually set `Host` to bypass an IP SAN mismatch. HTTP `Host` does not make a DNS-SAN certificate valid for an IP literal.

## 34. Certificate Pinning: Useful in Some Scenarios, Hard to Operate

An application may want to bind trust more tightly to a specific certificate/public key per its threat model.

### Potential Benefits

- Reduces the set of accepted CAs/trust anchors for an endpoint.
- Limits certain cases where another CA misissues a certificate.
- Creates a dedicated trust policy for managed apps.

### Risks

- When the certificate/key changes before the app updates, connections break.
- Requires proper backup pins/rotation/recovery.
- CDNs may rotate keys/certificates unpredictably.
- Legitimate corporate TLS inspection can conflict.
- Incorrectly implemented custom pinning can be weaker than standard PKIX verification.

### Distinguishing Pinning from Trust Stores

- **Trust store:** Selects allowed CAs/trust anchors.
- **Pinning:** Can further constrain target certificates/keys, depending on design.
- **Hostname verification:** Checks expected identity.
- **mTLS:** Two-way certificate authentication.

These mechanisms **should not replace one another haphazardly**.

**Note:** The historical `Public-Key-Pins` (HPKP) HTTP header is no longer a recommended deployment solution for the modern web; do not include HPKP in default checklists.

## 35. Zero-Downtime Certificate Rotation Process

A safe lifecycle:

1. Inventory domains/services, certificates, private keys, issuers, and TLS termination points.
2. Monitor `notAfter`, chains, and cipher/TLS policies.
3. Generate new keys compliant with policy and protect private keys.
4. Issue new certificates with appropriate SAN/EKU/constraints.
5. Stage/test with **the same client types** as production.
6. Ensure intermediates and root paths are trusted by clients.
7. Roll out updates across edges/regions/instances systematically.
8. Test endpoints from real networks/clients.
9. Monitor TLS/hostname/CA errors after rollout.
10. Retire old certificates/keys when safe; meet incident/revocation policies.

### Why Controlled Overlap Is Needed

During a distributed rollout, edge A may serve the new certificate while edge B still serves the old one. If both are valid and properly named, the transition has lower risk.

However, **do not let certificates expire** on one group of instances hoping retries will bounce to healthy nodes. Use health checks and rollout validation.

### The "Monday Morning Browser Works, Mobile Fails" Incident

Possible causes:

- Different trust stores/OS versions.
- Different intermediate cross-sign paths.
- Some CDN POPs not yet updated.
- Clients accessing an alias hostname missing from SAN.
- Apps holding old pins.
- Corporate proxies injecting their own certificates.

Inspect the exact **path the failing client traverses**, not just a single command from a developer's laptop.

## 36. Typical TLS Errors and Remediation Approaches

| Symptom | Possible Cause | How to Inspect/Fix |
| --- | --- | --- |
| Hostname mismatch | SAN lacks URL name | Fix SAN/URL/SNI/routing |
| Certificate expired | `notAfter` passed | Renew and deploy valid certificate |
| Certificate not yet valid | `notBefore` not reached, wrong clock | Check time/deployment |
| Unknown CA | Root not in trust store | Issue chain from allowed CA or add private CA properly |
| Path building failed | Missing intermediate/cross-sign/policy | Check presented chain and trust anchors |
| Invalid CA | Intermediate lacks constraints/signing rights | Fix CA issuance/deployment |
| Unsupported signature algorithm | Client policy disallows algorithm | Use accepted certificate/algorithm |
| Wrong EKU | Certificate unsuitable for `serverAuth` | Issue cert per server profile |
| Revoked | Certificate revoked per policy | Replace cert/key, investigate incident |
| Key mismatch | Private key doesn't match certificate | Fix keypair deployment |
| SNI/default cert issue | Client hit wrong vhost/cert | Check SNI and TLS virtual hosts |
| Proxy interception | Enterprise CA seen by client | Verify intentional policy/proxy/trust |
| HTTP 401 | App requires auth | Do not confuse with TLS certificate validation |
| HTTP 403 | App denies authorization | Do not "fix" by importing CAs |
| HTTP 421 | Request sent to inappropriate origin | Check coalescing/authority/connections |

### Be Careful When Classifying

A TLS handshake can fail **before any HTTP response exists**, so there is no `HTTP/1.1 4xx` for that error.

Conversely, `HTTP 401/403` are HTTP responses emitted by the server/gateway after communication progressed far enough to produce a response; they are not aliases for "untrusted certificate."

## 37. Do Not Retry Certificate Errors Indefinitely

An anti-pattern:

```text
catch any SSL exception:
    sleep(100ms)
    retry()
```

If the error stems from hostname mismatch, untrusted chain, or expired certificate, retrying can:

- Loop endlessly without success.
- Amplify network and log load.
- Mask misconfigurations.
- Tempt developers to enable `trustAll` mode to "make it run."

### Defensive Policy

```text
on TLS peer validation failure:
    fail closed
    record sanitized diagnostic
    do not send credentials/body to unverified peer
    trigger configuration/rotation investigation
```

Network errors such as connect timeouts may have bounded retries per policy; however, **do not lump every `IOException` or `SSLException` into transient failures**.

### Do Not "Fall Back" to Cleartext HTTP

```text
HTTPS handshake failed
    -> retry via http://
```

is a dangerous downgrade if the request contains tokens, cookies, or sensitive data.

## 38. Practicing `curl`: Verifying Certificates and Hostnames

Commands use `api.learning.example.test` and documentation addresses as examples. **Replace them with real, authorized test endpoints** before running.

### 38.1. Standard HTTPS Check

```bash
curl -v \
  --connect-timeout 3 \
  --max-time 10 \
  https://api.learning.example.test/health
```

Observe:

- The `https` URI scheme.
- The host being authenticated.
- Certificate info and verify result printed by your curl/TLS backend version.
- Negotiated TLS/ALPN version if included in output.
- HTTP status if connection and TLS handshake succeed.

**Do not** conclude the certificate is valid solely because `Connected` appears; inspect the certificate/hostname verification output.

### 38.2. Testing Connection to a Specific IP While Keeping Hostname

```bash
curl -v \
  --resolve api.learning.example.test:443:192.0.2.10 \
  https://api.learning.example.test/health
```

`--resolve` specifies the IP for the hostname/port in testing while letting curl use **the URL's hostname** for TLS verification and the request.

### 38.3. Using a Managed CA

```bash
curl -v \
  --cacert /secure/config/approved-root.pem \
  https://internal-api.learning.example.test/health
```

Paths are illustrative only. Only trust a CA after verifying its source and scope. Depending on the TLS backend, trust options may behave differently; check your tool's documentation.

### 38.4. Testing Redirects Without Downgrade

```bash
curl -v \
  --location \
  --proto '=https' \
  --proto-redir '=https' \
  --max-redirs 3 \
  https://api.learning.example.test/health
```

This limits the **protocol**, not a complete hostname allowlist. If sending credentials, you still need a **host/redirect destination** policy and client forwarding controls.

### 38.5. Strictly Avoid Using `--insecure` as a Solution

```bash
# Do not use to "fix" certificate errors:
# curl --insecure https://api.learning.example.test/health
```

`--insecure` skips critical peer security checks. If ever used to debug an isolated environment, never treat output as proof of an authenticated peer and never send secrets; in this lesson, always prefer proper CA/hostname configuration.

## 39. Practicing OpenSSL: Inspecting Chains and SANs

### 39.1. Observing Which Certificates a TLS Server Sends

```bash
openssl s_client \
  -connect api.learning.example.test:443 \
  -servername api.learning.example.test \
  -verify_hostname api.learning.example.test \
  -verify_return_error \
  -showcerts
```

In OpenSSL versions supporting these options, you can see:

- The presented server certificate chain.
- Subject/Issuer and validity.
- Verification result.
- Negotiated cipher/protocol.
- Whether the certificate matches the right hostname.

**Do not confuse `-servername` and `-verify_hostname`:**

- `-servername` sends **SNI** so the server chooses a certificate.
- `-verify_hostname` enforces checking **the exact hostname** per supported OpenSSL functionality.

### 39.2. Inspecting SAN Info of a Certificate File

```bash
openssl x509 \
  -in leaf.pem \
  -noout \
  -text
```

Look for sections:

```text
Subject Alternative Name
Basic Constraints
Key Usage
Extended Key Usage
Validity
Issuer
Subject
```

### 39.3. Verifying a Chain Offline

Suppose you have test files:

```text
approved-root.pem
intermediates.pem
leaf.pem
```

You can run:

```bash
openssl verify \
  -CAfile approved-root.pem \
  -untrusted intermediates.pem \
  -purpose sslserver \
  -verify_hostname api.learning.example.test \
  leaf.pem
```

This command illustrates checking a chain against **a specified trust anchor** and hostname. Results depend on OpenSSL policy/version and real certificate data.

### Limitations of Using OpenSSL Tools

- The CLI tool may use different trust/config than browsers or Java runtimes.
- Success against one host/POP does not prove all CDN regions are configured properly.
- Seeing `CONNECTED` alone does not mean chain/hostname verification passed.
- Offline checks do not reproduce all handshake factors and application policies.
- Never read raw private keys or copy secrets into logs/chat.

## 40. Java `HttpClient`: Preserving Default Hostname Verification

This Java 11+ snippet demonstrates a GET to an HTTPS endpoint only, without auto-following redirects and without disabling TLS verification.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class VerifiedHttpsGet {
    static HttpResponse<String> get(URI uri)
            throws IOException, InterruptedException {

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                "HTTPS is required");
        }
        if (uri.getHost() == null) {
            throw new IllegalArgumentException(
                "Missing URL host");
        }
        if (uri.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Do not put credentials in URI");
        }

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_2)
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        return client.send(
            request, HttpResponse.BodyHandlers.ofString());
    }

    public static void main(String[] args) throws Exception {
        URI endpoint = URI.create(
            "https://api.learning.example.test/health");

        HttpResponse<String> response = get(endpoint);

        System.out.println(
            "HTTP status: " + response.statusCode());

        // Do not print sensitive body/tokens into logs.
    }
}
```

### Observations

- Java `HttpClient` performs TLS server authentication per JVM trust configuration.
- No `TrustManager` accepting all chains is included.
- No internal flags are set to disable hostname verification.
- `HTTP_2` is the preferred version; the server may negotiate HTTP/1.1.
- TLS handshake/certificate errors can arise before any HTTP status exists.
- `Redirect.NEVER` requires the application to evaluate any new target before following.
- This is illustrative code; `example.test` hosts do not imply live servers.

## 41. Java: Creating an `SSLContext` from an Approved Trust Store

For an internal private CA, an organization-issued `PKCS12` trust store can be used. Java 11+ sample:

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;

import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManagerFactory;

import java.net.http.HttpClient;
import java.time.Duration;

public class ApprovedTrustStoreClient {
    static SSLContext fromPkcs12(
            Path trustStorePath, char[] password)
            throws Exception {

        KeyStore store = KeyStore.getInstance("PKCS12");
        try (InputStream in =
                 Files.newInputStream(trustStorePath)) {
            store.load(in, password);
        }

        TrustManagerFactory factory =
            TrustManagerFactory.getInstance(
                TrustManagerFactory.getDefaultAlgorithm());

        factory.init(store);

        SSLContext context = SSLContext.getInstance("TLS");
        context.init(
            null,
            factory.getTrustManagers(),
            new SecureRandom());

        return context;
    }

    public static void main(String[] args) throws Exception {
        // File provided/verified by admin, do not load arbitrary CAs.
        Path path = Path.of(
            "/secure/config/approved-truststore.p12");

        String secret = System.getenv("TRUSTSTORE_PASSWORD");
        if (secret == null) {
            throw new IllegalStateException(
                "Missing managed truststore password");
        }

        char[] password = secret.toCharArray();
        SSLContext context;
        try {
            context = fromPkcs12(path, password);
        } finally {
            Arrays.fill(password, '\0');
        }

        HttpClient client = HttpClient.newBuilder()
            .sslContext(context)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        // Use client with an HTTPS URI matching a name in SAN.
        // No actual network connection is made in this example.
        System.out.println("Client ready: " + client.version());
    }
}
```

### Warnings to Know

1. A custom trust store **replaces** the default CA set when `TrustManagerFactory` is initialized this way. If both public and private CAs are needed, design a properly merged trust policy.
2. Java `HttpClient` still requires **hostname** checking beyond chain trust. Never configure options disabling endpoint identification.
3. Passing passwords via environment variables is only an **integration example**; organizations may require a secret manager/hardware-backed keystore and tighter exposure controls.
4. A `String secret` from the environment remains in memory for the JVM lifecycle; `Arrays.fill(password)` clears only the char array copy, not the original String.
5. The trust store file must have verified provenance and restricted read permissions.
6. **This code is not executed here**; it is a learning example and needs building/testing in your specific runtime.

### Do Not Configure "Trust All" to Use a Private CA

If loading the trust store fails, fix the file/path/password/CA/chain; **do not** fall back to a trust manager that bypasses validation.

## 42. A Practical Diagnostic Workflow

Suppose Java calls:

```text
https://api.learning.example.test
```

and reports a TLS error.

### Step 1 — Confirm URL and Expected Hostname

- Is the scheme `https`?
- Was the host turned into an IP literal?
- Are there trailing dots, IDNA, typos, or other aliases?
- Is the request going through a proxy?

### Step 2 — Confirm Where TLS Terminates

- Direct origin or CDN/gateway?
- Is corporate TLS inspection present?
- What name is sent in SNI?
- Are there multiple edge POPs/backend TLS endpoints?

### Step 3 — Inspect the Leaf and Chain Sent by the Server

- Does the leaf SAN contain the URL's hostname?
- Is validity satisfied?
- Are all intermediates present?
- Are Issuer/Basic Constraints/EKU suitable?

### Step 4 — Inspect the Client Trust Policy

- Which store do JVM/browser/curl use?
- Is the Root CA approved?
- Are there algorithm constraints or revocation policies?
- Is the private CA deployed within the proper scope?

### Step 5 — Verify Behavior After Remediation

- Does a client with the matching hostname connect successfully?
- Is a client with **wrong hostname** still rejected?
- Is a client with an **untrusted CA** still rejected?
- Are redirects to other domains controlled?
- Are there no fallbacks to HTTP or trust-all?

### Step 6 — Controlled Production Observability

- TLS handshake failures by region/instance.
- Certificate expiration warnings.
- Varying certificate chains across POPs.
- Error spikes after rotation.
- Never log credentials/URL query secrets while debugging.

**This is a trust-model-based inspection sequence**, not the only procedure for every TLS implementation.

## 43. Four-Scenario Analysis Exercise

### Scenario A — Trusted Root, Wrong Hostname

```text
URL:  https://orders.learning.example.test
Leaf SAN: DNS:catalog.learning.example.test
Chain: valid to a trusted root
```

**Conclusion:** The certificate does not authenticate the hostname `orders.learning.example.test`. Do not connect by disabling verification.

### Scenario B — Right Host, Untrusted CA

```text
URL:  https://api.internal.example.test
Leaf SAN: DNS:api.internal.example.test
Issuer: Internal-CA
Java trust store: lacks Internal-CA
```

**Conclusion:** The name matches, but the chain does not reach an authorized trust anchor. Verify and configure the internal CA properly.

### Scenario C — CNAME to CDN

```text
Client URL: https://media.learning.example.test
DNS: media.learning.example.test
     CNAME cdn.vendor.example.test
CDN leaf SAN: DNS:cdn.vendor.example.test
```

**Conclusion:** Having only a SAN for the canonical CDN hostname is insufficient to authenticate the customer's custom domain. A valid certificate for `media.learning.example.test` is needed at the TLS endpoint.

### Scenario D — Proxy Terminates TLS

```text
Client -- TLS A --> Enterprise Proxy -- TLS B --> API
```

**Conclusion:** The client authenticates the certificate presented by the proxy per its trust store/policy. The real API is the peer of TLS B, authenticated by the proxy. Both boundaries and plaintext data at the proxy must be governed.

## 44. 40-Scenario Test Matrix

| Case | Scenario | Result to Verify |
| --- | --- | --- |
| T1 | Leaf certificate has matching DNS SAN and valid chain | TLS client accepts per policy |
| T2 | Leaf SAN differs from URL host | Client rejects hostname mismatch |
| T3 | Only CN matches, no SAN | Do not rely on legacy CN fallback |
| T4 | SAN matches but issuer is untrusted | Client rejects chain |
| T5 | Intermediate is missing | Detect path build error on clients that don't auto-fetch intermediates |
| T6 | Intermediate signature invalid | Client rejects |
| T7 | Certificate with `CA:FALSE` used to sign leaf | Client rejects invalid CA path |
| T8 | CA lacks `keyCertSign` per policy | Client rejects |
| T9 | Leaf unsuitable for `serverAuth` | Client rejects per EKU/purpose policy |
| T10 | Leaf expired | Client rejects |
| T11 | Intermediate expired | Path validation fails if no other valid path exists |
| T12 | Leaf before `notBefore` | Client rejects |
| T13 | Client clock skewed | Detect clock/validity problem |
| T14 | Wildcard `*.learning.example.test` for `api.learning.example.test` | Can match per policy |
| T15 | Wildcard for apex `learning.example.test` | Does not match |
| T16 | Wildcard for `a.b.learning.example.test` | Does not match two levels |
| T17 | IP literal URL, DNS-only SAN | Reject if no matching IP SAN |
| T18 | IP literal URL, matching `iPAddress` SAN | Can match identity |
| T19 | HTTP hostname on CNAME differs from cert | Validate against URL hostname |
| T20 | `curl --resolve` to test IP | Keeps SNI/URL hostname verification |
| T21 | Matching SNI but wrong cert SAN | Must not accept |
| T22 | Server default cert due to missing SNI | Detect mismatch, fix client/server |
| T23 | HTTP Host differs from TLS identity | Do not use self-declared Host instead of certificate |
| T24 | Proxy CONNECT tunnel | Authenticates origin TLS through tunnel |
| T25 | TLS-interception proxy with managed CA | Identify termination point and govern trust |
| T26 | Gateway → origin uses TLS without verify | Flagged as policy flaw; must enable peer verification |
| T27 | Client trust store differs from browser | Diagnose specific CA/chain/path |
| T28 | Private CA properly installed | Chain passes and hostname must still match |
| T29 | Client receives fake private CA from unfamiliar link | Do not add unverified trust anchor |
| T30 | HTTPS redirect to another hostname | Verify new peer and credential policy |
| T31 | HTTPS → HTTP redirect | Do not send secrets over cleartext connection |
| T32 | `307` with one-shot body | Do not auto-replay missing or invalid body |
| T33 | HTTP/2 connection coalescing | Check origin authority/policy, not SAN alone |
| T34 | `421 Misdirected Request` | Do not disable hostname validation to retry |
| T35 | mTLS missing client certificate | Server rejects per policy |
| T36 | mTLS client cert valid but lacks tenant permission | Application authorization still blocks |
| T37 | Server key/certificate mismatch | Handshake fails authentication |
| T38 | Certificate revoked per policy | Client reacts per revocation mechanism |
| T39 | Rotation across multiple CDN POPs | Every POP presents valid chain/hostname |
| T40 | TLS certificate validation error | Do not retry infinitely or fall back to trust-all |

### Recommended Assertions

```text
failsWhenCertificateHostnameMismatches()
failsWhenChainDoesNotReachApprovedTrustAnchor()
failsWhenServerCertificateExpired()
doesNotAcceptIpAsDnsSan()
doesNotTreatSniAsProofOfIdentity()
doesNotForwardTokensToUnapprovedRedirects()
doesNotDisableVerificationAfterSslFailure()
validatesEveryUpstreamTlsHop()
rejectsUnauthorizedUserDespiteValidMtls()
```

These are **behavioral test descriptions**, not function names from a pre-existing library.

## 45. HTTPS Endpoint Configuration Review Checklist

### Certificate and Key

- [ ] Leaf certificate has SANs for **every hostname actually used**.
- [ ] Does not rely on CN fallback.
- [ ] Wildcards used within proper scope with private key controls.
- [ ] Issuer/chain valid up to expected trust anchor.
- [ ] Intermediate certificates presented sufficiently for supported clients.
- [ ] Basic Constraints/Key Usage/EKU conform to profile.
- [ ] `notBefore`/`notAfter` and clocks are accurate.
- [ ] Private keys do not appear in repositories/logs.
- [ ] Certificate and private key match.
- [ ] Expiry monitoring and rotation procedures exist.

### Client

- [ ] URLs start with `https://` for sensitive endpoints.
- [ ] Hostname verification is active.
- [ ] Certificate path validation is active.
- [ ] Trust store is properly scoped and from a managed source.
- [ ] Does not use `--insecure`, trust-all, or skip verification.
- [ ] Does not auto-downgrade to HTTP on TLS handshake failure.
- [ ] Redirects/new hostnames are controlled.
- [ ] SNI/authority match the target service name.
- [ ] DNS CNAME is not treated as permission to alter certificate identity.
- [ ] TLS errors are classified separately from HTTP status codes.

### Proxy/Gateway/Service

- [ ] Every TLS termination point is clearly identified.
- [ ] Every upstream TLS hop properly authenticates its peer.
- [ ] mTLS/service identity present if required by threat model.
- [ ] Uncontrolled Host/forwarded headers are not trusted.
- [ ] Certificates across all CDN POPs/regions are valid.
- [ ] Logs and caches protect decrypted credentials/bodies.
- [ ] HTTP/2 coalescing and route authority are verified.
- [ ] Certificate rotation supports safe rollback.
- [ ] Investigation plan exists for revoked/compromised keys.

## 46. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "An encrypted connection means the right server." | Must validate certificate chain and service identity |
| "A certificate from a trusted CA matches any hostname." | Trusted CA does not replace hostname validation |
| "Having the right name in Subject/CN is enough." | Use SAN/modern profiles; do not rely on CN fallback |
| "Whatever IP DNS returns, its cert is automatically right." | IP routing does not prove authority over a hostname |
| "CNAME to CDN allows using a CDN-only cert name." | Custom hostnames still require matching SANs |
| "SNI authenticates the server itself." | SNI only helps select the virtual host/cert |
| "Host header proves the certificate is authorized for the host." | Host is HTTP routing input; does not replace TLS verification |
| "Setting DNS:192.0.2.10 suffices for an IP literal." | IP literals require `iPAddress` SAN per profile |
| "Wildcards match all sub-levels and root." | Usually match one level only, not the apex |
| "Servers must send root certificates to be trusted." | Roots normally live in the client trust store |
| "Issuer name matching root means valid signature." | Must verify cryptographic key/signature/path constraints |
| "An unexpired cert is definitely unrevoked." | Revocation is independent of validity window |
| "Every client checks revocation online immediately." | Depends on platform/policy/caching |
| "Certificate Transparency replaces hostname verification." | CT supports issuance transparency, not PKIX checks |
| "If browser works, Java surely works too." | Trust stores, policies, and proxy paths differ |
| "Adding any CA is a safe way to fix SSL." | Only add verified/approved trust anchors |
| "Any public Root CA can be imported arbitrarily." | Trust anchors expand the client's trust boundary |
| "A TLS proxy cannot see the body." | If the proxy terminates TLS, it can read plaintext |
| "Gateway uses HTTPS to origin so no verify needed." | Upstream peer identity must still be authenticated |
| "mTLS authenticates the user for all actions." | mTLS workload identity does not replace authorization |
| "Certificate pinning needs no rotation plan." | Pinning can cause outages when keys/certs change |
| "On SSL handshake error, retrying many times fixes it." | Many errors are fixed config/trust issues |
| "Skipping certificate verification is harmless debugging." | Can mask MITM and leak secrets |
| "A redirect is safe if it starts with HTTPS." | New targets have their own hostname/scheme/trust |
| "HTTP/2 coalescing only needs a SAN covering both hosts." | Also requires origin authority/routing/client policy |
| "`421` is fixed by disabling host checks." | Must connect to the proper origin |
| "A valid certificate means the site isn't phishing." | Certificates authenticate the domain, not legitimacy |
| "TLS server auth equals authorized API access." | Authorization is an application layer concern |
| "A TLS timeout proves POST didn't commit." | Timeouts can occur after business processing |

## 47. Self-Check Questions and Exercises

**Question 1.** Why can TLS with encryption but missing hostname verification still suffer MITM attacks?

**Question 2.** How do leaf, intermediate, and trust anchor differ in role?

**Question 3.** Does a server need to send a self-signed root certificate in every handshake?

**Question 4.** Why is string-comparing `Issuer == Subject` insufficient to verify a signature?

**Question 5.** The client trusts the certificate's CA, but the SAN holds a different host than the URL. What is the right outcome?

**Question 6.** Why are DNS SANs preferred over CN when verifying an HTTPS hostname?

**Question 7.** Does `*.learning.example.test` match `learning.example.test` or `a.b.learning.example.test`?

**Question 8.** What SAN type should an HTTPS URL called by IP literal have?

**Question 9.** How does SNI differ from `Host` / `:authority` and certificate SAN?

**Question 10.** Why does a DNS CNAME result not automatically alter the expected certificate hostname?

**Question 11.** How is `curl --resolve` useful when testing an IP while still authenticating by DNS name?

**Question 12.** Why should expired certificates generally not be retried continuously?

**Question 13.** How can a missing intermediate cause Java and browsers to produce different outcomes?

**Question 14.** How does revocation differ from validity time?

**Question 15.** What does CT monitoring help with, and which steps does it not replace?

**Question 16.** How does an enterprise TLS inspection proxy alter trust boundaries?

**Question 17.** Whom does mTLS authenticate? Does it automatically permit a service to read every tenant?

**Question 18.** When redirecting to a different hostname, what must the client do regarding TLS validation and `Authorization` tokens?

**Question 19.** Is a single certificate containing SANs for two hosts enough for HTTP/2 to always coalesce connections?

**Question 20.** Why should a Java app not use a trust-all `X509TrustManager` when encountering `PKIX path building failed`?

**Question 21.** When a CDN's IP is right but the leaf SAN only lists the CDN's default domain, will a custom domain work?

**Question 22.** Why must the server private key be protected even though the certificate is published openly?

**Question 23.** Name at least six conditions to check before calling an HTTPS endpoint "identity-verified."

**Question 24.** If TLS already authenticates the API server, why is HTTP authorization still needed for `GET /users/42`?

### Suggested Answers

1. The client may establish an encrypted channel with an **impersonating machine**; identity must be proven for the exact expected hostname.
2. Leaf represents the endpoint; intermediate holds scoped issuing authority; trust anchor is the pre-authorized root of trust on the client.
3. No. The root is normally already in the client's trust store; sending a root does not make it self-trustworthy.
4. Names are declarative metadata; cryptographic signatures and valid paths must be verified.
5. Reject as hostname mismatch despite a trusted CA.
6. SAN is the service identity mechanism in modern profiles; CN fallback is unreliable.
7. Matches neither the apex nor two levels deep; wildcards typically match a single corresponding label.
8. An `iPAddress` type SAN matching the URL IP.
9. SNI helps the server pick a certificate; `Host`/`:authority` identifies the HTTP target; SAN is used by the client to authenticate peer identity.
10. CNAME resolves routing/addressing, not authority to represent the original name.
11. Overrides connection IP while URL/SNI/hostname verification keep using the expected service name.
12. Fixed trust/validity errors are not solved by short waits; proper renewal/deployment is needed.
13. Browsers may fetch/cache missing intermediates, while a JVM might not; trust policies also differ.
14. An unexpired certificate can still be revoked early, and clients enforce revocation policies differently.
15. CT helps detect unexpected issuance; does not replace signatures, chains, hostnames, or key security.
16. The client authenticates the certificate presented by the proxy; the proxy decrypts HTTP and opens a new TLS session to the origin.
17. Server authenticates the client workload/device certificate; tenant permissions still require application authorization.
18. Verify the new target's peer, check scheme/host allowlists, and never send tokens to untrusted targets.
19. No; origin authority, client policy, routing, and server support also apply.
20. Trust-all destroys peer authentication and hides misconfigurations, exposing the connection to MITM.
21. Not as expected; the CDN must present a valid certificate for the custom hostname accessed by the client.
22. The private key proves authority to use the certificate; key compromise creates impersonation risk and requires rotation.
23. For example: HTTPS scheme, expected hostname, chain/trust anchor, matching SAN, validity, CA/KeyUsage/EKU, algorithm policy, revocation policy, proof of private key, proxy boundary.
24. TLS authenticates the server endpoint, whereas authorization determines which resources **the caller** may access.

## Key Takeaways

- **HTTPS server authentication encompasses both the trust chain and hostname identity.** A certificate signed by a trusted CA **is not automatically valid** for every DNS name.
- **Leaf → intermediate → trust anchor** is the PKI path model; servers usually send leaf/intermediates, while trust anchors live on the client.
- **SAN is the primary source for DNS/IP identities**; do not rely on CN fallback or naive hostname string matching.
- **DNS/IP finds the route; SNI picks the certificate; `Host`/`:authority` handles HTTP routing; SAN/PKIX authenticates the peer.** Do not conflate these layers.
- **Wildcards have limited scope**; a certificate for `*.example.test` does not automatically match the root `example.test` or deeper multi-label subdomains.
- **Even with a matching hostname, a valid certificate path is still required**: signatures, CA constraints, key usage, EKU, algorithms, validity, trust anchors, and revocation policy.
- **TLS termination creates a new verification boundary.** CDNs/gateways/proxies can decrypt HTTP; upstream connections require their own TLS peer verification when warranted.
- **mTLS additionally authenticates the client workload**, without replacing user/resource authorization.
- **Certificate errors must be fixed at trust/chain/hostname/config**, never by enabling trust-all, using `curl --insecure`, or falling back to HTTP.
- **Rotation, monitoring, and testing across every hostname/region/client** are part of certificate operations, not just day-one setup tasks.

When encountering an HTTPS connection, follow the chain: **What service name needs to be called? → Which endpoint do IP/SNI lead to? → What identities does the leaf certificate declare in SAN? → Does the CA chain lead to an authorized trust anchor? → Which TLS endpoint is actually authenticated? → What authorization must the application layer still enforce?** Fully answering this chain lets you distinguish an **encrypted connection** from a **connection to the right party**.
