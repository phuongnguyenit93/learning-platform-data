# Subject Alternative Name for Hostnames: Verifying Service Identity Through Digital Certificates

## 1. What Problem Does SAN Solve?

When an application connects to `api.lab.example.test` over HTTPS, it needs not only **data encryption** but also certainty that the remote server **is truly the service bearing that name**. Without identity verification, a rogue Wi-Fi access point, manipulated DNS, or unintended proxy could steer the application to a different endpoint and establish an encrypted channel with **that imposter endpoint**.

**Subject Alternative Name (SAN)** is an **X.509 digital certificate extension** used to declare the **identities for which the certificate was issued**, such as DNS names (`dNSName`) or IP addresses (`iPAddress`). In server-authenticated TLS, the application matches the target service identity it intends to reach against the appropriate SAN entries while also validating the trust chain, validity period, and other security conditions.

For example, a certificate with these SANs:

~~~text
X509v3 Subject Alternative Name:
    DNS:api.lab.example.test
    DNS:admin.lab.example.test
~~~

An application connecting to `https://api.lab.example.test/` finds a matching DNS-ID. Yet when accessing `https://files.lab.example.test/`, that same certificate **fails hostname matching**, even if both names resolve to the same IP and even if the certificate is unexpired and issued by a trusted CA.

**Learning objectives:**

1. Understand what SAN is and why hostnames are checked against SAN rather than relying solely on Common Name (CN).
2. Distinguish `dNSName`, `iPAddress`, and other SAN types, along with each type's scope.
3. Explain DNS hostname matching rules, wildcards, aliases/CNAMEs, and internationalized domain names (IDNs).
4. Separate **SAN validation**, **certificate chain validation**, **TLS SNI**, **DNS lookup**, and **HTTP Host**.
5. Design a SAN inventory across CDNs, reverse proxies, load balancers, APIs, multiple virtual hosts, and mTLS.
6. Inspect certificates, CSRs, and hostnames using OpenSSL/cURL in an authorized lab; build positive/negative test matrices.
7. Establish workflows for issuing, renewing, changing SANs, and responding to misissued certificates.

This topic belongs to the **PKI and Certificates for Networks** chapter in **SECURITY_NETWORK_SECURITY**. It connects directly to TLS, DNS security, firewalls, VPNs, Wi-Fi, IDS/IPS, and cloud architecture: routing or DNS brings packets to a destination address, while **verifying the hostname identity presented in the certificate** determines whether the application should trust that endpoint.

> **Lab safety:** examples use names under `example.test` and documentation IP blocks (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32`). They do not automatically exist or carry trusted CAs. Inspect only endpoints you manage/are authorized to access; never export private keys or disable certificate validation to complete exercises.

## 2. Where Does SAN Reside in an X.509 Certificate?

An X.509 certificate is a data structure containing a **public key, subject/identity details, validity dates, issuer, CA signature, and extensions**. SAN is typically a critical extension for TLS server identity checking. Keep component roles distinct:

| Component | Role | What Not to Infer |
|---|---|---|
| **Subject** | Information about the certified entity | Does not prove hostname just because Subject contains a readable name |
| **Common Name (CN)** | A Subject attribute historically used for hostnames | Does not replace SAN DNS-ID under modern service-identity verification |
| **SAN: dNSName** | Declares DNS names the certificate may represent | Does not prove ownership of each name if the CA misissued |
| **SAN: iPAddress** | Declares IP addresses matched when connecting by IP literal | Not equivalent to a string like `DNS:192.0.2.20` |
| **Public key / signature algorithm** | Binds public key to certificate and protects CA-signed fields | Does not prove the server currently holds the private key without protocol proof |
| **Issuer / certificate chain** | Leads to a client-trusted anchor/CA per policy | Insufficient if SAN fails to match hostname |
| **Validity** | Time interval the certificate is valid for | An unexpired certificate does not prove the right hostname |
| **Key Usage / Extended Key Usage** | Constrains key/certificate usage, e.g., `serverAuth` | Grants no API permissions to users |
| **Basic Constraints / CA flag** | Distinguishes CA from end-entity in PKI | Server certificates should not act as CAs |

### 2.1. SAN Extension Structure

In RFC 5280, the extension has Object Identifier **2.5.29.17**, commonly shown as `X509v3 Subject Alternative Name`. It contains multiple `GeneralName` entries, each pairing an **identity type** with its value.

~~~text
X.509 Certificate
├── Subject: CN=api.lab.example.test
├── Issuer: CN=Lab Issuing CA
├── Validity: notBefore / notAfter
├── Subject Public Key Info: ...
├── Extensions
│   ├── Key Usage: Digital Signature
│   ├── Extended Key Usage: TLS Web Server Authentication
│   ├── Basic Constraints: CA:FALSE
│   └── Subject Alternative Name (OID 2.5.29.17)
│       ├── dNSName: api.lab.example.test
│       ├── dNSName: admin.lab.example.test
│       └── iPAddress: 192.0.2.20
└── Signature by issuing CA
~~~

**This is an illustrative certificate**, not output captured from a real server. Having a `Subject CN` match a SAN entry can aid human readability, yet **gives a client no reason to skip SAN verification**.

### 2.2. What Identity Types Can SAN Contain?

| GeneralName | Usage Context | Note |
|---|---|---|
| **dNSName** | Authenticating a server by DNS name in compatible service protocols | Used as DNS-ID to match the requested name |
| **iPAddress** | Accessing a service by IP literal | Checked as IP-ID; never compare IP string against `dNSName` |
| **uniformResourceIdentifier** | URI-based identity in app profiles/policies | Does not automatically replace HTTPS DNS-ID |
| **rfc822Name** | Email address in matching certificate profiles | Not a web hostname field |
| **otherName** | Specialized OID/profile identities, such as certain principals | Requires dedicated validation logic |
| **directoryName** | X.500 structured name in some PKIs | Not equivalent to a DNS hostname |

Remember that **merely “having a SAN” is not enough**: the application must match **the right identity type** against the expected identity in the connection context. For a web service accessed by DNS name, a SAN containing only email or URI does not satisfy DNS hostname checks.

## 3. Hostname Validation Workflow: Multiple Checks, One Decision

### 3.1. Four Independent Conditions

In a server-authenticated HTTPS connection, the client generally must verify:

1. **Right service identity:** the name the app intends to reach matches an appropriate SAN entry.
2. **Right trust chain:** the certificate is signed by a CA/trust anchor trusted by client policy, with a valid intermediate chain.
3. **Valid certificate conditions:** within validity period, matching key usage/EKU, compliant algorithms, and status/revocation checks per policy.
4. **Key possession proof in handshake:** the server proves capability to use the corresponding private key and the TLS handshake integrity checks pass.

~~~mermaid
flowchart TD
    U["App requests api.lab.example.test"] --> C["Receives X.509 certificate over TLS"]
    C --> T{"Chain / CA / validity / usage valid?"}
    T -- "No" --> R["REJECT connection"]
    T -- "Yes" --> N{"SAN matches target service name?"}
    N -- "No" --> R
    N -- "Yes" --> K{"TLS handshake proves key and integrity?"}
    K -- "No" --> R
    K -- "Yes" --> A["Proceed with TLS; app authorization checked separately"]
~~~

This diagram is conceptual; checks may run in varying order across TLS libraries. **All applicable checks must pass** for the session to be trusted. A certificate whose SAN matches the hostname must still be rejected if the CA is untrusted or the certificate is expired.

### 3.2. Where Must the Reference Identity Come From?

Suppose code calls `https://api.lab.example.test/v1/orders`. The **reference identity** for DNS hostname matching comes from **the service name the application intends to contact**—here `api.lab.example.test`—and never from:

- A name pre-filled by a CA inside the received certificate.
- An arbitrary name picked from `Subject CN`.
- The target name a DNS CNAME resolved to during lookup.
- An HTTP `Host` header altered by an untrusted proxy.
- An attacker-supplied hostname from an unapproved redirect.

Exact identity-verification rules belong to protocol profiles and client libraries; for TLS DNS-IDs, **RFC 9525** is the modern baseline standard. Certain applications verify service identity via **URI-ID or SRV-ID** when defined by their profiles; never interchange SAN types arbitrarily.

### 3.3. Common Name Is No Longer the Primary Source for Name Matching

Legacy systems sometimes fell back to `Subject CN=www.example.com` for hostname checks. However, modern service-identity validation under **RFC 9525 requires not using CN-ID in place of appropriate SAN identifiers**. Some legacy software still falls back to CN, but never rely on that when issuing new certificates.

Example:

~~~text
Requested hostname: payments.lab.example.test

Certificate:
  Subject: CN=payments.lab.example.test
  SAN: DNS=api.lab.example.test

Expected with modern DNS-ID verification:
  FAIL: SAN does not contain payments.lab.example.test
~~~

A certificate with a “pretty” CN that **lacks the required DNS-ID** still fails hostname authentication.

## 4. `dNSName` SAN Rules: Exact Match and Wildcards

### 4.1. Standard Hostname Matching

For `https://api.lab.example.test/`, a certificate containing `DNS:api.lab.example.test` is **an identity-matching candidate**. That it resolves to the same IP as `www.lab.example.test` does not make `www` match if no matching SAN exists.

DNS name matching is normally **case-insensitive** per DNS and application profile rules. Still, do not ignore **domain normalization, IDNs, or profile rules**. Trailing FQDN dots, URL strings, and parser edge cases must be handled cleanly; always use maintained TLS/HTTP libraries rather than ad-hoc matchers.

### 4.2. What Names Does a Wildcard SAN Represent?

A wildcard `dNSName` such as `DNS:*.lab.example.test` typically matches **a single leftmost label** of `lab.example.test`. Under common strict matching rules:

| SAN in Certificate | Requested Hostname | Name Result |
|---|---|---|
| `DNS:api.lab.example.test` | `api.lab.example.test` | **MATCH** |
| `DNS:api.lab.example.test` | `admin.lab.example.test` | **NO MATCH** |
| `DNS:*.lab.example.test` | `api.lab.example.test` | **MATCH** |
| `DNS:*.lab.example.test` | `a.lab.example.test` | **MATCH** |
| `DNS:*.lab.example.test` | `lab.example.test` | **NO MATCH** |
| `DNS:*.lab.example.test` | `v1.api.lab.example.test` | **NO MATCH** |
| `DNS:*.lab.example.test` | `api.other.example.test` | **NO MATCH** |
| `DNS:api.lab.example.test` | `API.LAB.EXAMPLE.TEST` | **MATCH**, per normal DNS matching |

**Note:** a wildcard never matches an arbitrary number of labels. Under RFC 9525, wildcards apply to an **entire leftmost label**, prohibiting partial wildcards such as `f*.example.com`. Public CAs also enforce issuance and domain-ownership policies; never seek wildcards for public suffixes or domains outside your authority.

### 4.3. How to Cover Both Apex and Subdomains?

~~~text
Service expects:
  https://lab.example.test
  https://www.lab.example.test
  https://api.lab.example.test

Possible SAN inventory:
  DNS:lab.example.test
  DNS:*.lab.example.test

Or explicit SAN list:
  DNS:lab.example.test
  DNS:www.lab.example.test
  DNS:api.lab.example.test
~~~

**`*.lab.example.test` does not cover `lab.example.test`**. When only a few names exist, explicit SAN listing keeps scope tight. Wildcards are convenient for many single-level subdomains but expand private-key compromise impact and require careful issuance/revocation governance.

### 4.4. URL Scheme, Path, and Port Are Not DNS-IDs

The `api.lab.example.test` entry in SAN excludes `https://`, `/v1/orders`, and `:8443`. A TLS DNS hostname identity differs from **HTTP paths, TCP ports, or routing rules**. A server at `https://api.lab.example.test:8443/` still validates DNS-ID against `api.lab.example.test`; port 8443 is transport info, not part of `dNSName`.

## 5. Connecting by IP: Needs `iPAddress` SAN, Not a DNS Entry Holding an IP String

When a client connects directly to `https://192.0.2.20/`, the reference identity is an **IP address**. Where the TLS/application profile supports IP literals, the certificate needs an **`iPAddress`** SAN with that IP value. RFC 5280 encodes `iPAddress` as **octets**, not a text string resembling an IP address.

~~~text
Case A:
  URL: https://192.0.2.20/
  SAN: IP Address:192.0.2.20
  => May MATCH IP-ID if other checks pass

Case B:
  URL: https://192.0.2.20/
  SAN: DNS:192.0.2.20
  => NOT a valid iPAddress SAN type for an IP literal

Case C:
  URL: https://api.lab.example.test/
  DNS resolves to: 192.0.2.20
  SAN: DNS:api.lab.example.test
  => May MATCH DNS-ID; IP is the transport address
~~~

A certificate containing both `DNS:api.lab.example.test` and `IP Address:192.0.2.20` can serve both access methods if CA/policy permits and clients check the right identity type. **Do not arbitrarily place internal IPs into public certificates**: consider CA policy, metadata exposure, and IP lifecycle churn.

**IPv6** also uses `iPAddress` SANs in proper binary representation. When calling `https://[2001:db8::20]/`, validate the corresponding IPv6 address identity rather than feeding URL bracket syntax into DNS-ID.

## 6. DNS, CNAME, SNI, and HTTP Host: Four Distinct Concepts

### 6.1. A Request Traversing Layers

~~~mermaid
flowchart TD
    U["URL: https://shop.lab.example.test/"] --> D["DNS resolution"]
    D --> C["CNAME: shop → edge.cdn.lab.example.test"]
    C --> I["A/AAAA: Edge address"]
    I --> T["TLS ClientHello may carry SNI shop.lab.example.test"]
    T --> P["Edge selects certificate per SNI/config"]
    P --> V["Client verifies SAN for shop.lab.example.test"]
    V --> H["HTTP Host / :authority routes the request"]
~~~

A **DNS CNAME** is a resolution alias. It does not change the identity the HTTPS client originally intended to authenticate into the CNAME target name. If the client calls `shop.lab.example.test` and DNS CNAMEs to `edge.cdn.lab.example.test`, the certificate presented by the edge must **match `shop.lab.example.test`**, not merely the CDN's internal name.

### 6.2. SNI Selects the Certificate; SAN Authenticates Identity

**Server Name Indication (SNI)** is sent by many TLS clients in ClientHello so the server knows **which service name the client wants**, enabling virtual-host and certificate selection. SNI and SAN usually relate to the same hostname yet serve **different roles**:

| Component | Source/Primary Function | Proves Identity? |
|---|---|---|
| **DNS A/AAAA/CNAME** | Locates routable address/alias | Does not replace certificate verification |
| **TLS SNI** | Hints name to server for cert/context selection | **No**, SNI itself does not authenticate the server |
| **Certificate SAN** | Supplies identity for client to match against reference identity | Meaningful when paired with chain, key, and validation policy |
| **HTTP Host / HTTP/2 `:authority`** | Identifies resource/virtual host at HTTP layer | Does not replace TLS identity validation |
| **TLS ALPN** | Negotiates application protocol, e.g., HTTP/1.1 or HTTP/2 | Does not confirm hostname |

If a server picks the wrong certificate due to misconfigured SNI/virtual-host mapping, a compliant client must raise **hostname mismatch** or a corresponding cert error. Never instruct users to click “continue anyway” to bypass misconfigurations.

### 6.3. Aliasing to a CDN, Ingress, or Service Mesh

With a CDN, the external hostname (e.g., `shop.lab.example.test`) and technical origin hostname (`origin-23.internal.example.test`) are **two identities on two different TLS hops**:

- Browser → CDN: edge certificate must match `shop.lab.example.test`.
- CDN → origin: CDN must verify the hostname/service identity configured for the **origin TLS connection**, not default to the CDN's public DNS name.
- Ingress → microservice: if separate TLS/mTLS is used, the backend certificate must carry a SAN matching the **policy-trusted backend identity**.

A valid SAN at the frontend **does not prove** backend hops are encrypted or properly authenticated.

## 7. IDNs, Case Sensitivity, and Safe Hostname Handling

Internationalized Domain Names (**IDNs**) have a user-facing **Unicode/U-label** form and an **ASCII-compatible A-label (Punycode)** form for DNS/TLS contexts. `dNSName` in X.509 uses `IA5String`, so systems must apply proper IDNA normalization rather than stuffing raw Unicode directly into `dNSName`.

**Operational guidance:**

1. Derive the **reference identity** from the trusted URL or application configuration.
2. Normalize names per the applicable IDNA/DNS profile before comparison.
3. Call the official hostname-verification API of your TLS library; never write ad-hoc lowercase/string-replace helpers.
4. Never treat visually similar Unicode names as cryptographically identical: characters from different scripts can create **homographs**.
5. Never trust a SAN/hostname taken from an intermediary HTTP header or resulting from an unverified DNS redirect.

For instance, `paymеnt.example.test` (potentially containing a Cyrillic lookalike `е`) is **not the same hostname** as `payment.example.test`. Rely on canonical URLs, accurate identities, certificate checks, and anti-phishing controls; the TLS padlock icon **does not prove a site is not phishing**.

## 8. Building a SAN Inventory for Multi-Hostname Services

In network operations, a service may be reached via multiple names: public domain, mobile-app alias, internal FQDN, ingress name, or staging hostname. Identify **which exact name clients connect to on each TLS hop**, then craft minimal SAN lists.

### 8.1. Inventory Example

| TLS Termination Point | Actual Name Used by Clients | Appropriate SAN Type | Notes |
|---|---|---|---|
| Public edge / CDN | `shop.lab.example.test` | `dNSName=shop.lab.example.test` | Client verifies public URL name |
| Public API gateway | `api.lab.example.test` | `dNSName=api.lab.example.test` | Mobile apps and browsers |
| Internal ingress | `api.int.lab.example.test` | `dNSName=api.int.lab.example.test` | Private PKI cert where appropriate |
| Backend origin | `origin-1.internal.lab.example.test` | `dNSName=origin-1.internal.lab.example.test` | Proxy verifies origin name per policy |
| API called directly by IP | `192.0.2.20` | `iPAddress=192.0.2.20` | Only if app truly connects by IP and CA permits |
| Service mesh | Service/URI identity per profile | URI SAN or mesh identity type | Do not assume `dNSName` is always the workload identity |

All names are **hypothetical**. Do not bundle everything into a single giant certificate: smaller certificates partitioned by trust boundary, owner, and renewal cycle are often safer and easier to run than a massive multi-SAN certificate.

### 8.2. Explicit SAN vs. Wildcard

**Explicit SANs** (`DNS:api.lab.example.test`, `DNS:admin.lab.example.test`) suit finite hostname lists, separate security boundaries, or per-service ownership. **Wildcard SANs** (`DNS:*.lab.example.test`) suit numerous single-label subdomains sharing the same trust boundary.

| Criterion | Explicit SAN | Wildcard SAN |
|---|---|---|
| Identity scope | Explicitly listed names | Covers single-label names in that subtree |
| Adding a new hostname | Usually requires issuing/updating cert | May not need reissuance if matched by wildcard |
| Private key compromise | Impacts names on that certificate | Can impact every matching hostname |
| Ownership boundaries | Easy to tie to individual services | Demands tight control over who uses the wildcard key |
| Certificate inventory tracking | More certificates to renew | Fewer certificates, broader privilege |
| Apex (`lab.example.test`) | Covered if explicitly listed | `*.lab.example.test` **does not** cover apex |

**Least-privilege design:** never share a wildcard certificate and private key across teams/tenants with distinct trust boundaries just to save issuance effort. Split certificates by application responsibility, CA policy, key isolation, and issuance scope.

### 8.3. One Name Served Across Multiple IPs or Regions

A single hostname can resolve to multiple A/AAAA records, CDN edges, load balancers, or active–active regions. **SAN binds to the service name**, not whichever IP DNS returns today. Each TLS endpoint can serve the same certificate or distinct certificates, provided whichever certificate a client receives **validates properly for the requested hostname**.

During failover testing, verify certificates across **all standby targets**, including SNI routing, SAN, chain, validity, keys, and upstream verification config. A low DNS TTL cannot fix a missing SAN in a standby region.

## 9. Requesting a Certificate: CSR Proposes SAN, Issuing CA Decides

### 9.1. Chain of Responsibility

~~~mermaid
flowchart LR
    O["Service owner: approved hostname list"] --> P["PKI policy / domain control"]
    P --> K["Generate private key securely"]
    K --> Q["CSR proposes SANs"]
    Q --> CA["CA checks authority and issues certificate"]
    CA --> D["Certificate carries CA-issued SANs"]
    D --> E["Deploy to TLS endpoint"]
    E --> V["Client validates SAN, chain, key"]
    V -. "Audit / renewal" .-> O
~~~

A **CSR (Certificate Signing Request)** contains the public key, Subject, and **requested** extensions, potentially including SANs. The CA must enforce issuance policies and verify authority over those identities. **A SAN inside a CSR does not mean it appears in the signed certificate**; the CA can reject, alter, or ignore requests per policy.

### 9.2. Lab OpenSSL CSR Config Example

Illustrative config file `san-request.cnf`, used when the owner already manages a valid protected private key:

~~~ini
[ req ]
prompt = no
distinguished_name = dn
req_extensions = req_ext

[ dn ]
CN = api.lab.example.test
O = Example Lab

[ req_ext ]
subjectAltName = @san_entries

[ san_entries ]
DNS.1 = api.lab.example.test
DNS.2 = api-alt.lab.example.test
IP.1 = 192.0.2.20
~~~

With an **existing protected private key** in the lab, generating the CSR proposal:

~~~bash
# Lab/authorized PKI action only; do not run arbitrarily in production.
# lab-server.key must be managed with proper access controls.
openssl req -new \
  -key lab-server.key \
  -out lab-server.csr \
  -config san-request.cnf

# Read-only inspection: confirms SAN is in the request, not yet an issued cert.
openssl req -in lab-server.csr -noout -text
~~~

**Do not use this example to embed corporate internal IP addresses into public certificates.** Include `IP.1` only when literal IP verification is truly needed, CA/profile allows it, and a clear IP lifecycle policy exists. In real deployments, generate/hold private keys in key stores, TPMs/HSMs, or secret managers commensurate with assurance needs; never paste keys into tickets or repos.

### 9.3. Verifying the Certificate After CA Issuance

Workflow does not end at the CSR:

1. Confirm the CA issued the **right names and right SAN types** (`dNSName` or `iPAddress`).
2. Check Subject, issuer, chain/intermediate, `serverAuth` EKU, Key Usage, and validity.
3. Confirm the certificate **matches the private key used by the TLS server**.
4. Verify SNI virtual host/default certificate behavior, TLS versions, and policy ciphers.
5. Run **positive and negative hostname validation tests** from representative clients.
6. Record inventory: certificate fingerprint/serial, SAN set, owner, CA, expiry date, deployment endpoints, and renewal schedule.

If the certificate has missing or wrong SANs, **correct the request/CA conditions and reissue**. Never attempt to add hostnames by editing display Subject fields on the server; SAN is covered by the CA's cryptographic signature.

## 10. ACME, DNS Challenges, and Certificate Transparency

### 10.1. What Does ACME Handle?

**ACME** (Automated Certificate Management Environment, RFC 8555) automates **requesting, proving identifier control, and issuing/renewing certificates** with supporting CAs. Common validation challenges include **HTTP-01** and **DNS-01**, depending on capabilities and policy.

Simplified flow:

~~~mermaid
sequenceDiagram
    participant O as ACME Client / Service Owner
    participant C as ACME CA
    participant D as DNS or HTTP validation endpoint
    O->>C: Request certificate for identifier list
    C-->>O: Supported challenges
    O->>D: Provision proof of control per challenge
    C->>D: Verify identifier control
    D-->>C: Proof accepted / rejected
    C-->>O: Certificate or policy error
    O->>O: Deploy, verify SAN, schedule renewal
~~~

**HTTP-01** fits names served over HTTP per challenge rules; **DNS-01** uses DNS records to prove domain control and is commonly required for wildcards when supported by the CA. Exact issuance rules depend on CA, profile, and identifier. Putting a SAN in a CSR never forces a CA to sign it.

### 10.2. Who May Modify DNS to Request Certificates?

Permission to update DNS validation records is sensitive because it enables proving control of a hostname. When using ACME DNS-01:

- Scope **DNS API tokens** strictly to required zones/records/actions.
- Never place tokens in source code, CI logs, or pipeline artifacts.
- Use a vault/secret manager and rotate credentials.
- Separate permission to **request certificates** from permission to **deploy certificates onto sensitive endpoints** where architecture dictates.
- Audit validation records, requested SAN lists, and failed renewals.

### 10.3. Certificate Transparency (CT) and Domain Privacy

Public certificates from publicly trusted CAs generally fall under **Certificate Transparency** rules, exposing certificate metadata and SAN lists in public logs per profile. Consequently, never treat hostnames inside public certificates as **topology secrets**.

For example, `admin.lab.example.test` or `origin-internal.lab.example.test` on a public certificate reveals naming schemes you might prefer not to publish. Consider **private PKI** for internal names where appropriate, and never rely on “hidden hostnames” as a primary security control.

CT helps spot unintended issuance, yet **does not block all misissuance or replace client-side validation or private key protection**.

### 10.4. Lifecycle and Renewal

An expired certificate causes outages even with valid SANs. Conversely, an unexpired certificate **lacking a newly added hostname** fails for affected clients. Renewal workflows should:

1. Detect upcoming expirations with clear owners and early alerts.
2. Reconcile **actually used SANs** against proposed renewal SANs.
3. Issue/renew and inspect full chain, SANs, policy, and private key.
4. Roll out **in stages** across TLS endpoints, including backup regions and IPv4/IPv6.
5. Run hostname positive/negative tests from clients across different trust boundaries.
6. Monitor handshake errors, cert mismatches, SNI default certificates, and retain rollback readiness.

## 11. Hands-On: Reading Certificates and SANs with OpenSSL

Run these commands only in an authorized lab. Assume `lab-server.pem` is an **already-obtained public certificate** and `lab-root-ca.pem` is the lab's trusted CA. Private keys are neither needed nor appropriate for inspecting SANs.

### 11.1. Reading SAN, Subject, and Validity from a Certificate

~~~bash
# Read basic certificate metadata (no private key needed).
openssl x509 -in lab-server.pem \
  -noout -subject -issuer -serial -dates

# Read only the SAN extension.
openssl x509 -in lab-server.pem \
  -noout -ext subjectAltName

# Read extended key usage if supported by your OpenSSL version.
openssl x509 -in lab-server.pem \
  -noout -ext extendedKeyUsage
~~~

Illustrative example output:

~~~text
X509v3 Subject Alternative Name:
    DNS:api.lab.example.test, DNS:api-alt.lab.example.test,
    IP Address:192.0.2.20
~~~

**This data is synthetic.** Inspecting a static certificate reveals its SANs, yet **does not prove a live server actually serves that certificate**. Verify active state via a live TLS handshake with proper hostname/SNI.

### 11.2. Testing an HTTPS Server by DNS Hostname

~~~bash
# Test lab TLS server at 192.0.2.20.
# SNI selects the virtual host; verify_hostname checks reference identity.
# CAfile is the approved lab CA, not an arbitrary CA.
openssl s_client \
  -connect 192.0.2.20:443 \
  -servername api.lab.example.test \
  -verify_hostname api.lab.example.test \
  -CAfile lab-root-ca.pem \
  -verify_return_error \
  -brief < /dev/null
~~~

**Inspect:** certificate chain verification, hostname verification, negotiated TLS protocol/cipher, and handshake completion. Seeing “CONNECTED” merely indicates TCP or an early handshake stage succeeded; it **is not an authentication PASS**. Always check exit codes and actual error messages.

### 11.3. Matching the Requested Name Using an HTTP Client

~~~bash
# Single HTTP HEAD request over TLS; adjust IP to your lab server.
# --resolve overrides DNS for testing while preserving URL hostname for SAN verification.
curl --head --verbose \
  --connect-timeout 3 --max-time 10 \
  --cacert lab-root-ca.pem \
  --resolve api.lab.example.test:443:192.0.2.20 \
  https://api.lab.example.test/health
~~~

`--resolve` **does not bypass certificate validation**: the client still connects intending `api.lab.example.test` and validates TLS against that hostname per policy. If the server at that IP presents only `DNS:other.lab.example.test`, the client must fail with **hostname mismatch** when verification is enabled.

### 11.4. Verifying When the URL Uses an IP Literal

~~~bash
# IP literal access is a distinct identity case.
# The lab server cert must have SAN IP Address:192.0.2.20.
openssl s_client \
  -connect 192.0.2.20:443 \
  -verify_ip 192.0.2.20 \
  -CAfile lab-root-ca.pem \
  -verify_return_error \
  -brief < /dev/null
~~~

`-verify_ip` checks **IP-ID**, distinct from `-verify_hostname` for DNS names. If a server selects certificates using virtual-host SNI, an IP literal connection may hit a default certificate lacking the IP SAN and fail. That **does not automatically imply a CA bug**; the app policy may simply disallow IP access.

### 11.5. Verifying Whether the Issued Certificate Matches Requested SANs

~~~bash
# Compare CSR (request) and certificate (issued by CA) in lab.
openssl req -in lab-server.csr -noout -text
openssl x509 -in lab-server.pem -noout -ext subjectAltName

# Verify certificate against DNS hostname with trusted CA.
# Multi-tier chains may require supplying intermediates.
openssl verify \
  -CAfile lab-root-ca.pem \
  -verify_hostname api.lab.example.test \
  lab-server.pem
~~~

`openssl verify` may fail if required intermediates/chain are omitted, the CA differs, or the certificate's purpose does not fit. **Do not interpret every verify error as a SAN mismatch**; read the exact error code/message and isolate the failing field.

## 12. Designing Hostname Mismatch Tests with a Positive Control

A trustworthy negative test proves the same environment **connects when the certificate is right**, failing solely when the **identity is wrong**:

| Test | Client Calls | SAN on Lab Server Cert | Expectation |
|---|---|---|---|
| Positive control | `https://api.lab.example.test` | `DNS:api.lab.example.test` | **PASS** if chain, key, and policy are valid |
| Wrong DNS name | `https://admin.lab.example.test` | `DNS:api.lab.example.test` | **FAIL** hostname mismatch |
| CN-only attempt | `https://admin.lab.example.test` | `CN=admin.lab.example.test`, SAN has only `DNS:api.lab.example.test` | **FAIL** per modern DNS-ID verification |
| Wildcard one label | `https://a.lab.example.test` | `DNS:*.lab.example.test` | **PASS** if other checks valid |
| Wildcard apex | `https://lab.example.test` | `DNS:*.lab.example.test` | **FAIL** name mismatch |
| Wildcard deeper | `https://v1.a.lab.example.test` | `DNS:*.lab.example.test` | **FAIL** name mismatch |
| IP literal | `https://192.0.2.20` | `IP Address:192.0.2.20` | **PASS** if IP-ID and chain valid |
| IP type confusion | `https://192.0.2.20` | `DNS:192.0.2.20` | **FAIL** on identity type |
| Wrong CA | `https://api.lab.example.test` | Valid SAN, CA untrusted by client | **FAIL** on chain/trust |
| Expired certificate | `https://api.lab.example.test` | Valid SAN, expired certificate | **FAIL** on validity |

The **PASS/FAIL outcomes in the table are theoretical expectations**, not executed test results. If a certificate is misprovisioned or the server is down, a negative test may hit a TCP timeout rather than a SAN error; mark it **INCONCLUSIVE**, not PASS.

### 12.1. Why Not Use cURL `--insecure` to Fix Errors?

`curl -k` or `--insecure` disables certificate checks that cURL normally enforces. This strips proof that **the client sends data only to an authenticated endpoint**. Enabled in production, an on-path attacker or rogue proxy can easily present an untrusted certificate while the app keeps talking.

When diagnosing, inspect hostname, SNI, CA chain, SAN, system clock, validity, proxies, and backends first. To connect without a public CA in a lab, configure the **explicit lab trust anchor via `--cacert` or the right trust store**, never by turning off validation.

## 13. SAN in mTLS and Machine/Application Identity

In **server-authenticated TLS**, the client validates a server identity matching the requested service. In **mutual TLS (mTLS)**, the server also requests a client certificate and must check client identity per **application/PKI policy**. You cannot blindly apply “URL hostname must be in client SAN” across all systems.

### 13.1. Client Identity Differs from Server Hostname

| Context | Typical Identity Verified | Possible SAN Type |
|---|---|---|
| Browser → HTTPS `api.lab.example.test` | Server serving the called hostname | DNS-ID (`dNSName`) |
| Client connecting by IP literal | Server at called IP | IP-ID (`iPAddress`) |
| Service A → Service B via mTLS | Server B per DNS/service profile; Client A per workload identity policy | DNS-ID, URI-ID, `otherName`, or profile-permitted identity |
| Admin machine → network device via mTLS | Device/server and client identity per ops PKI | Depends on certificate profile and authorization |

A service mesh can assign client identity via a **URI SAN**, such as `spiffe://trust-domain/ns/namespace/sa/service-account` when adhering to SPIFFE and properly configured. That is **not** a DNS hostname to validate with a standard hostname matcher.

Example mTLS policy:

~~~text
Incoming connection to: payments.internal.lab.example.test
Expected server DNS-ID: payments.internal.lab.example.test
Client certificate identity: approved-workload-id

TLS:
  Verify server certificate chain + DNS-ID
  Verify client certificate chain + configured identity type

Authorization:
  Only approved-workload-id may call POST /payments/settle
~~~

**mTLS authentication does not perform authorization.** A client holding a valid certificate still needs assigned roles/privileges. If an application checks only “valid certificate chain” without checking exact identity or permissions, any client under a broad CA can gain excessive access.

### 13.2. Private PKI and Name Constraints

Private PKIs manage internal names, short-lived certificates, workload identities, and automated key lifecycles. With multiple subordinate CAs, **name constraints** under a PKI profile can help limit which identities a CA may issue, provided verification software properly supports them.

Never treat name constraints as a substitute for **issuance controls, SAN approvals, CA access control, private key protection, and auditing**. Adding an overly broad internal CA to trust stores can cause clients to accept certificates outside the intended scope.

## 14. Multi-Layer TLS: SANs Across Hops Need Not Match

### 14.1. Multi-Termination Scenario

~~~mermaid
flowchart LR
    B["Browser: shop.lab.example.test"] <-->|"TLS #1: DNS-ID shop.lab.example.test"| C["CDN edge"]
    C <-->|"TLS #2: DNS-ID origin-1.internal.lab.example.test"| L["Origin Load Balancer"]
    L <-->|"TLS #3: DNS-ID catalog.service.lab.example.test"| A["API service"]
    A <-->|"mTLS or TLS with separate identity"| D["Database"]
~~~

In this diagram:

1. The browser **does not** check the SAN of `origin-1.internal.lab.example.test`, as it authenticates the **CDN endpoint** certificate.
2. The CDN must validate the backend certificate against the **configured trusted origin name**; backend DNS lookup does not pick the verified identity automatically.
3. The LB or proxy calling the API may use another service DNS-ID aligned with service discovery.
4. Each hop has its own certificate, CA, SNI, reference identity, cipher, and logs.

Do not share a single wildcard certificate and private key across **browser-facing edge, internal ingress, and database**. Those hops may span distinct teams, CAs, and trust boundaries; scoping keys and certificates limits blast radius.

### 14.2. Default Certificates and SNI Routing

Servers hosting multiple HTTPS virtual hosts on one IP select certificates via **SNI**. If a new hostname is unmapped or SNI misses the right server block, the endpoint may return a **default certificate** for a different name. TCP and part of TLS may proceed, yet the client must catch the SAN mismatch.

In proxied deployments, check:

- Hostname in the client URL.
- Actual SNI sent on **each TLS hop**.
- Certificate chain **actually received** by the client at each hop.
- Upstream hostname verification settings.
- HTTP `Host` / `:authority` forwarded to select the app.
- IPv4/IPv6 configs, alternate ports, and backup paths.

**SNI is not proof of server authentication.** It guides server certificate selection; only **client-side SAN/chain/handshake validation** establishes identity.

### 14.3. Certificates Varying by Geography or DNS Load Balancing

Multiple regions may serve the same hostname with different certificates. The security invariant is that **every certificate an endpoint can present satisfies the hostname policy**, not that every region shares identical serials/fingerprints. Monitor consistency of **identity and trust** rather than comparing certificate bytes alone.

## 15. Security Risks Related to SANs

### 15.1. Hostname Confusion

An application may derive the wrong reference identity, such as reading a hostname from an **untrusted redirect URL or externally controlled `Host` header** to decide upstream TLS identity. This can connect to the wrong endpoint or accept a certificate valid **for another name** rather than the intended service.

Defense: configure **target destinations and expected identities** from trusted policy, validate URLs and origins, restrict redirects, and never grant trust solely because a certificate comes from a public CA.

### 15.2. Wildcard Scope and Private Key Compromise

A private key for `*.lab.example.test` can prove identity for **many matching hostnames** within the trust scope. If leaked, an attacker can attempt to impersonate multiple services in that domain group. Mitigations:

- Use **explicit SANs or wildcards scoped to domain/trust boundary**.
- Avoid spreading one private key across too many hosts or ops teams.
- Use key management, HSMs/secret managers, and rotation where appropriate.
- Maintain revocation/reissuance procedures for suspected key compromise.
- Monitor anomalous certificate issuance and new endpoints.

### 15.3. CA Misissuance and Trust Stores

A certificate with a matching SAN that was **issued without proper authority** poses severe risk if clients trust that CA. SAN checking answers **“does the name match?”**, whereas issuance governance and trust stores answer **“who is authorized to vouch for that identity?”**

Manage trusted CAs, secure DNS/ACME/API tokens, audit issuance, and watch CT where relevant. Never install root CAs arbitrarily on all laptops just to “fix” a single service error.

### 15.4. SAN Enumeration, Public Exposure, and Privacy

Many SANs on a public certificate expose related hostnames. **Never treat internal hostnames as long-term secrets**, yet avoid listing management interfaces, test environments, or sensitive system names in public certificates unnecessarily. Separate public and private PKI and follow sensible naming policies.

### 15.5. Valid SAN Yet Expired or Wrong EKU

SAN matching is only one check:

- Expired certificate: client must reject per policy.
- Missing/wrong intermediate CA: chain cannot reach a trust anchor.
- EKU/key usage unsuitable for `serverAuth`: certificate invalid for TLS server context.
- Server has the right name cert yet **mismatched private key**: handshake fails key-possession proof.
- Revoked certificate or distrusted CA: client handles according to status mechanism and actual policy.

Hence an “HTTPS error” must be diagnosed precisely before blaming a **missing SAN**.

## 16. Diagnosing Common SAN and Hostname Errors

| Symptom | Possible Cause | Diagnostic Direction |
|---|---|---|
| `hostname mismatch` | SAN lacks URL name | Read SAN on live cert; compare hostname requested by client |
| CN matches yet client rejects | SAN lacks matching DNS-ID; client does not fall back to CN | Inspect certificate SAN extension and verifier policy |
| Cert has `*.example.test` yet apex fails | Wildcard does not match `example.test` | Add explicit apex SAN or separate certificate |
| Wildcard cert fails `a.b.example.test` | Wildcard matches only one label | Design SAN for the exact subdomain depth |
| CNAME points to CDN yet TLS fails | CDN certificate lacks the public alias name | Verify edge SAN against the initial URL hostname |
| Only one region/address fails | Certificate missing on backup/IPv6 node | Check every endpoint, SNI, and chain per node |
| `s_client` shows different cert than cURL | SNI, default vhost, different IP/backend | Compare `-servername`, URL, `--resolve`, versions, and proxy |
| Using IP URL yet cert has DNS IP string | Type mismatch (`dNSName` vs `iPAddress`) | Inspect extension and test with `-verify_ip` |
| `unable to get local issuer certificate` | Missing CA/intermediate or different trust store | Check chain, issuer, CA bundle |
| `certificate has expired` | Expired, failed rotation, clock drift | Check `notAfter`, system time, deploy history |
| Chain valid yet `serverAuth` fails | EKU/key usage mismatch | Inspect EKU, certificate profile, and validator |
| mTLS handshake works yet API 403 | Client identity authenticated but unauthorized | Check SAN identity, RBAC/authorization, logs |
| Reverse proxy calling HTTPS backend faces MITM risk | Upstream certificate verification disabled or wrong hostname | Inspect upstream CA and `verify name` config |
| Certificate renewed yet some clients fail | Endpoint still serves old cert, LB not reloaded, cached/reused connection | Compare serial, fingerprint, and chain per path |
| SAN shows unexpected IDN form | IDNA/A-label normalization or confusable characters | Compare normalized reference identity and actual `dNSName` |
| Certificate valid yet HTTP 404/401 | TLS succeeded; app/Host/authorization failed | Separate TLS logs from HTTP responses |

### 16.1. Order of Analysis for a Hostname Error

1. **Record the exact hostname** from client URL/config, port, UTC timestamp, and route.
2. **Check DNS** A/AAAA/CNAME and the IP address the client actually connects to.
3. **Check SNI** and the certificate returned by the live server, ruling out a default vhost.
4. Read **SAN `dNSName`/`iPAddress`** and match the exact type against the reference identity.
5. If names match, inspect **chain, CA, validity, EKU, revocation policy, and handshake**.
6. With proxies/CDNs, repeat the check on **each TLS hop**, not just the public edge.
7. If TLS PASSES yet transactions fail, investigate **Host routing, firewalls, DNS, authentication/authorization, and backend**.

### 16.2. Pitfall When Using Hostnames in the `hosts` File

During debugging, an engineer may temporarily map `api.lab.example.test` → `192.0.2.20` in the `hosts` file or use `curl --resolve`. This alters only **destination address selection**, leaving unchanged the URL identity the TLS client validates. That is helpful for testing a standby region's certificate **before updating DNS**.

Conversely, changing the URL to `https://192.0.2.20` no longer tests the DNS-ID `api.lab.example.test`: it tests an **IP literal** with different identity requirements. Do not treat the two tests as equivalent.

## 17. Controlled Process for Rolling Out SAN Changes

### Step 1 — Gather Hostnames and TLS Endpoints

Inventory user-called URLs, host aliases, internal service DNS names, SNIs, and TLS termination points; group by environment (prod/staging), owning team, CA, and trust boundary. Account for IPv4/IPv6, CDNs, backup regions, and mesh services.

### Step 2 — Classify Identity Types

Separate **DNS hostnames (`dNSName`)**, **IP literals (`iPAddress`)**, and URI/service identities for specific app profiles. Never put IP strings in `dNSName` or apply hostname verification to mismatched URI-IDs.

### Step 3 — Minimize SAN Scope

Choose explicit SANs, wildcards, or separate certificates according to **privilege, sensitivity, and churn frequency**. Review who is authorized to issue certs for each hostname, avoiding mixing public names with sensitive internal admin names needlessly.

### Step 4 — Request and Verify

Create the CSR/ACME request via approved workflows, prove domain control, receive the certificate, and verify SAN/chain/EKU/validity against the request. Protect the private key throughout.

### Step 5 — Pilot / Canary Deployment

Deploy the certificate to a pilot endpoint and verify with `openssl s_client` using exact SNI and hostname. Run both **positive controls and negative controls**; inspect app health, proxy logs, and client TLS errors.

### Step 6 — Monitored Production Rollout

Deploy in waves, verifying **edge, origin, nodes/regions, and IPv4/IPv6**, performing safe server reloads/restarts. Measure handshake failures, certificate mismatches, client success rates, and served serials/fingerprints.

### Step 7 — Retire and Update Inventory

Once all endpoints have migrated cleanly, revoke/remove old certificates/keys per policy, and update owners and renewal schedules. If key compromise is suspected, switch to incident response and appropriate reissuance/revocation.

~~~mermaid
flowchart TD
    A["Hostname list / reference identities"] --> B["Group trust boundaries and cert owners"]
    B --> C["Choose SAN + CA profile"]
    C --> D["CSR / ACME authorization"]
    D --> E["CA issues certificate"]
    E --> F["Inspect SAN, chain, EKU, validity"]
    F --> G{"Meets requirements?"}
    G -- "No" --> C
    G -- "Yes" --> H["Canary on TLS endpoints"]
    H --> I["Test valid/invalid hostname, SNI, IP, and app"]
    I --> J{"Passes policy and SLO?"}
    J -- "No" --> K["Rollback / fix cert or mapping"]
    J -- "Yes" --> L["Rollout / audit / renewal monitoring"]
~~~

## 18. Case Study: DNS Failover Succeeds Yet HTTPS Fails

### 18.1. Hypothetical Context

An organization operates:

- Public service: `billing.lab.example.test`.
- Primary region A: `192.0.2.20`, holding a certificate with `DNS:billing.lab.example.test`.
- Standby region B: `198.51.100.20`, running a reverse proxy with a certificate **containing only `DNS:standby.lab.example.test`**.
- DNS health-based failover updates the A record when region A becomes unhealthy.
- Browsers and API clients enforce **full certificate validation**.

When region A goes offline, authoritative DNS and resolvers shift to B. Network monitoring confirms TCP/443 on B is open, yet users receive **TLS hostname mismatch** when visiting `https://billing.lab.example.test`.

~~~mermaid
flowchart LR
    C["Client calls billing.lab.example.test"] --> R["DNS / failover policy"]
    R -- "Primary healthy" --> A["Region A: cert SAN billing.lab.example.test"]
    R -- "Primary failed" --> B["Region B: cert SAN standby.lab.example.test"]
    B -. "Client target name absent from SAN" .-> X["TLS hostname verification FAIL"]
~~~

### 18.2. Layered Investigation

| Observation | Meaning | Action |
|---|---|---|
| DNS returns B properly | DNS failover changed destination | Do not conclude end-to-end recovery |
| TCP/443 open on B | Service port accepts TCP | Does not prove TLS identity is right |
| Client SNI is `billing.lab.example.test` | Client wants the public service | Check B's virtual host/cert mapping |
| B certificate SAN lists only `standby.lab.example.test` | Misses public hostname | Issue/deploy cert with the right SAN |
| Clients reject HTTPS | Authentication prevents trusting wrong endpoint | Never “fix” by disabling cert validation |

### 18.3. Remediation Plan

1. **Before failover:** test standby regions via `curl --resolve billing.lab.example.test:443:198.51.100.20` to **keep the hostname intact** while forcing connections to the standby IP.
2. Issue or deploy a certificate carrying the public hostname SAN to region B; verify chain, SNI, expiry, Key Usage/EKU, and key access.
3. Synchronize TLS configuration and health checks. A health endpoint returning HTTP 200 under an internal name **does not prove** public hostname TLS works.
4. Test across diverse clients/trust stores; verify browsers and API clients complete verified requests.
5. Make **TLS hostname verification** a standby readiness gate alongside database, firewall, routing, and dependency checks.

### 18.4. Expected Exercise Outcome (Hypothetical)

~~~text
Test: FAILOVER-SAN-LAB-01
Source URL: https://billing.lab.example.test/health
Standby IP: 198.51.100.20

Before fix:
  DNS answer: standby
  TCP/443: reachable
  Presented certificate SAN: standby.lab.example.test
  TLS hostname validation: FAIL

After planned fix:
  Presented certificate SAN includes: billing.lab.example.test
  TLS chain validation: PASS (if CA/trust/expiry correct)
  TLS hostname validation: PASS
  Application health: PASS if backend healthy

Status: illustrative scenario; actual test not executed
~~~

**Lesson:** **routing/DNS failover and TLS hostname verification are independent layers that jointly determine availability**. Never weaken TLS authentication to mask a SAN operational mistake.

## 19. SAN, Hostname, and Trust Chain Testing Matrix

| Test ID | Objective | Verification Method | PASS Criterion |
|---|---|---|---|
| **SAN-01** | Public certificate has inventoried DNS SANs | Read SAN on live cert and compare approved allowlist | All required names appear with right type; no unauthorized SANs |
| **SAN-02** | Exact DNS hostname accepted | OpenSSL/cURL with matching URL, SNI, and CA | Chain, hostname, handshake, and request all pass |
| **SAN-03** | Wrong DNS hostname rejected | Lab endpoint with valid cert for another name | Clear hostname verification error; positive control succeeds |
| **SAN-04** | CN cannot bypass SAN | Test cert with matching CN yet mismatched SAN DNS-ID | Client rejects per modern policy |
| **SAN-05** | Wildcard matches single label | Test `a.lab.example.test` against `*.lab.example.test` | Matches when other checks valid |
| **SAN-06** | Wildcard rejects apex or two labels | Test `lab.example.test`, `v1.a.lab.example.test` | Rejects out-of-scope wildcard match |
| **SAN-07** | IP literal uses proper type | OpenSSL `-verify_ip` with IP SAN | IP-ID matches; not confused with string in `dNSName` |
| **SAN-08** | DNS alias/CNAME preserves reference identity | Use `curl --resolve` keeping original hostname to edge | Edge presents cert matching client-requested URL name |
| **SNI-01** | Correct virtual host on every TLS endpoint | Query with each service's SNI; compare serial/SAN | Never receives wrong default cert |
| **CHAIN-01** | Trusted certificate chain | Verify trust anchor, intermediate, signature, validity | No chain, expiry, or trust errors |
| **EKU-01** | Certificate fits TLS server purpose | Inspect EKU, Key Usage, and server policy | No mispurposed certificate used |
| **MTLS-01** | Client certificate identity checked properly | Test valid client and wrong-identity client in lab | Only clients with exact identity/role accepted |
| **REGION-01** | Backup region has required service SAN | Force connection to standby IP keeping URL unchanged | DNS hostname verifies across all regions |
| **IPV6-01** | IPv4/IPv6 serve matching certificates | Test over both A and AAAA when dual-stack | Neither stack serves wrong or expired cert |
| **ACME-01** | CA issues exact requested SAN | Compare CSR/ACME identifiers with issued cert | Names and identifier types match policy without scope creep |
| **ROT-01** | Renewal preserves required SANs | Compare pre/post cert, canary, and client telemetry | No active hostname dropped or stale cert left behind |
| **LOG-01** | No key leakage in evidence | Review logs/test artifacts | No private keys, access tokens, or session secrets |
| **FAIL-01** | DNS failover causes no TLS mismatch | Simulate failover in authorized lab | Standby endpoint serves public-name cert and app works |

### 19.1. Verdict Rules

- **PASS:** sufficient evidence meets criteria—e.g., lab server serves a valid cert for the required SAN, client verifies cleanly, and wrong-hostname test fails with a verification error.
- **FAIL:** evidence contradicts the goal—e.g., backup origin lacks public SAN, client accepts a hostname absent from SAN, or an untrusted CA cert passes.
- **INCONCLUSIVE:** unable to conclude—e.g., server port closed, test CA unconfigured, DNS failed, route hits unintended endpoint, or logs lack hostname verification results.

Never count **“handshake failed”** alone as proof SAN controls work. Any network/firewall failure can break a handshake. Separate **network results, chain results, identity results, and application results**.

### 19.2. Sample Evidence Record

~~~yaml
exercise_id: TLS-SAN-LAB-001
environment: isolated-authorized-lab
requested_hostname: api.lab.example.test
requested_scheme: https
tls_endpoint_ip: 192.0.2.20
reference_identity_type: dNSName
expected_certificate_san:
  - api.lab.example.test
expected_checks:
  ca_chain: valid
  certificate_validity: valid
  server_hostname_match: true
  handshake: completed
  http_health: success
evidence:
  - observed-certificate-san
  - observed-issuer-validity-and-serial
  - openssl-verify-result
  - curl-hostname-validation-result
  - timestamp-and-endpoint-route
result: pending-execution
~~~

All values in this template are **exercises only** and do not reflect an executed run on a real server. When archiving evidence, omit private keys and confidential data.

## 20. Misconceptions to Avoid

| Misconception | Accurate Truth to Remember |
|---|---|
| “A matching CN is enough; SAN is optional.” | Modern clients need matching DNS-ID SANs; RFC 9525 disallows CN-ID fallback. |
| “Having a SAN means the certificate is trusted.” | Must still verify CA/chain, validity, purpose, algorithms, handshake, and permissions. |
| “CNAME points to CDN so cert only needs CDN's name.” | Browsers validate the **initial URL hostname**, not the CNAME target. |
| “SNI is an identity authentication mechanism.” | SNI is a virtual-host/certificate selection hint; clients must still verify SAN. |
| “Wildcards cover the apex and all sub-levels.” | Standard wildcards match one leftmost label; apex must be listed explicitly. |
| “`DNS:192.0.2.20` equals `IP Address:192.0.2.20`.” | These are two distinct `GeneralName` types and not interchangeable in IP-ID validation. |
| “Changing IPs doesn't require checking certs.” | Every endpoint/region must serve a certificate matching the hostname. |
| “HTTPS at the CDN means the origin is secure.” | The backend is a separate TLS hop requiring its own identity validation per policy. |
| “`curl --resolve` bypasses certificate verification.” | It only overrides the target IP; URL hostname is still verified unless validation is disabled. |
| “`-k` fixes hostname mismatches.” | `-k` disables checks and drops identity protection; fix SAN/SNI/chain instead. |
| “Whatever SAN is in the CSR will appear in the cert.” | The CA determines issued content after verifying authorization and policy. |
| “One wildcard key should be shared across all services for ease.” | Expands blast radius and complicates access control/trust boundaries. |
| “With a public CA, certificate names stay secret.” | Many public certs expose SAN lists in CT logs. |
| “An mTLS client cert with a DNS SAN can call any API.” | Authenticated identity does not grant access; authorization is required. |
| “TLS OK proves DNS routing, WAF, and app are right.” | TLS is one layer; business logic and access policies still need testing. |

## 21. Applied Exercises

### Exercise 1 — Hostname and SAN

A client calls `https://api.lab.example.test` while the certificate carries `DNS:www.lab.example.test` and `Subject CN=api.lab.example.test`. What happens under modern DNS-ID verification?

*Suggested answer:* hostname mismatch because SAN lacks `api.lab.example.test`; no fallback to CN.

### Exercise 2 — Wildcards

A certificate carries only `DNS:*.shop.lab.example.test`. Classify matching outcomes for: `web.shop.lab.example.test`, `shop.lab.example.test`, and `v2.web.shop.lab.example.test`.

*Suggested answer:* only the first name matches under single-label wildcard rules.

### Exercise 3 — CNAME

`shop.lab.example.test` is a CNAME to `edge.cdn.lab.example.test`. The edge presents a certificate containing only a SAN for `edge.cdn.lab.example.test`. Can a browser visiting the original URL validate successfully?

*Suggested answer:* no, because the certificate lacks `shop.lab.example.test`, even though DNS alias resolution worked.

### Exercise 4 — SNI

Two websites A and B share one IP:443. When a client receives certificate B while visiting A, what must be checked?

*Hint:* URL host, SNI, virtual-host mapping, default certificate, CA chain, and SAN of the actual certificate. Never disable verification.

### Exercise 5 — IP Literal

A client connects to `https://192.0.2.20/`; the certificate has `DNS:api.lab.example.test` but no IP SAN. How can you test the exact endpoint while keeping hostname security intact when the app truly uses the DNS name?

*Hint:* use URL `https://api.lab.example.test/` with `curl --resolve api.lab.example.test:443:192.0.2.20` to keep reference identity unchanged; do not change the URL to an IP.

### Exercise 6 — Unexpired Certificate

A certificate has the right SAN yet was issued by a CA missing from the client's trust store. How should the client behave?

*Suggested answer:* reject per policy. For private PKI, deploy the trusted CA via official managed channels rather than trusting arbitrary CAs.

### Exercise 7 — mTLS

Service A's certificate carries a valid URI identity. Should the server use the API URL name as a DNS-ID to verify client A's certificate?

*Suggested answer:* not automatically. The server must verify **the exact client identity type** defined by the mTLS profile and enforce application authorization separately.

### Exercise 8 — CT and Privacy

A team wants a public certificate with SAN `db-admin.prod.lab.example.test`. What risks and alternatives should be considered?

*Hint:* SANs may appear in CT; consider public CA necessity, private PKI, public vs. internal naming, and real access controls rather than treating hostnames as secrets.

### Exercise 9 — Failover

DNS returns the backup IP and TCP/443 opens, yet browsers report hostname mismatch. Which two layers produce conflicting results?

*Hint:* DNS/routing reachability switched destinations, while the backup endpoint's TLS certificate identity lacks the public hostname. Inspect backup SAN/SNI/CA.

### Exercise 10 — CSR

The CSR contained `DNS:api.lab.example.test`, yet the signed certificate omitted it. Should you edit the certificate file on disk directly to add the SAN?

*Suggested answer:* no. SAN is covered by the CA's signature, so the CA must reissue a corrected certificate after checking request and authorization.

### Exercise 11 — When One Negative Test Is Not Enough

A request to a server with a wrong-name certificate times out. Can you conclude the client rejected it for hostname mismatch?

*Suggested answer:* not yet. A network/service fault may be responsible. You need a positive control, TLS logs, and explicit verification errors; otherwise mark INCONCLUSIVE.

### Exercise 12 — Different Certificates Across Regions

Two regions use certificates with different serial numbers, yet both are issued by the right CA, carry `DNS:api.lab.example.test`, and are unexpired. Must they be replaced to use the identical certificate?

*Hint:* not required. What matters is that each region meets identity verification, trust, and lifecycle policies; separate keys can even improve risk containment.

## 22. SAN Design, Issuance, and Operations Checklist

- [ ] Determine **reference hostnames** from each client's trusted URL/config and each TLS hop.
- [ ] Maintain an inventory of **DNS aliases, A/AAAA, CDNs, ingress, origins, multi-region**, and owners.
- [ ] Issue `dNSName` SANs for **exact FQDNs**; never substitute `Subject CN`.
- [ ] Allow IP-literal access only when certificates carry valid **`iPAddress`** SANs and policy approves.
- [ ] Verify wildcards match **strictly one label**, add explicit apex SANs where needed, and restrict access to wildcard keys.
- [ ] Validate **CA chain, hostname, validity, EKU/key usage, and TLS handshake** per profile.
- [ ] Inspect **SNI and actual served certificates** across all virtual hosts and default servers.
- [ ] With CNAMEs/CDNs, verify TLS clients check the **intended URL name**, not the CNAME target.
- [ ] For backend TLS/mTLS, ensure each hop has its own **identity, trust store, and access controls**.
- [ ] Never use `--insecure`, skip CA verification, loosen match rules arbitrarily, or downgrade TLS to work around SAN errors.
- [ ] Ensure CSR/ACME requests undergo **CA authorization checks**, and re-verify SANs on issued certificates.
- [ ] Manage private keys and DNS/ACME update credentials under **least privilege**, auditing, and rotation.
- [ ] Avoid exposing sensitive internal SANs in public certificates where PKI separation is suitable.
- [ ] Run **positive/negative tests** for matching/mismatched hostnames, wildcards, IP literals, CAs, expiry, SNI, and backup regions.
- [ ] Maintain **certificate expiry** alerts, per-hostname coverage, canary/rollback plans, and post-renewal checks.
- [ ] Never treat a successful TLS connection as proof of authorization, segmentation, or application security.

**Takeaway:** SAN is not just a decorative list of names. SAN **binds a certificate to the service identity expected by the client**, working alongside the certificate chain and TLS handshake to defeat endpoint spoofing. Comprehensive transport security requires controlling **how hostnames are determined, certificate issuance privileges, key management, per-hop SNI/TLS configuration, and real client verification evidence**.

### References

- [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280): certificate structure and Subject Alternative Name extension.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): service identity verification, DNS-ID, wildcards, and deprecating CN-ID fallback.
- [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446): handshake and certificate-based authentication in TLS 1.3.
- [RFC 8555 — Automatic Certificate Management Environment (ACME)](https://www.rfc-editor.org/rfc/rfc8555): automated certificate request and renewal workflow.
- [RFC 5890 — Internationalized Domain Names for Applications (IDNA): Definitions and Document Framework](https://www.rfc-editor.org/rfc/rfc5890): A-labels, U-labels, and IDNs.
- [RFC 5891 — Internationalized Domain Names in Applications (IDNA): Protocol](https://www.rfc-editor.org/rfc/rfc5891): internationalized domain handling.
- [RFC 6066 — Transport Layer Security Extensions](https://www.rfc-editor.org/rfc/rfc6066): Server Name Indication (SNI).
- [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325): secure TLS operation and certificate usage.
- [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final): building TLS policies.
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): configuring and testing TLS in applications.
- [CA/Browser Forum — TLS Baseline Requirements](https://cabforum.org/working-groups/server/baseline-requirements/): public TLS certificate issuance policies.
