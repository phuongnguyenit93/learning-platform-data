# Inspecting TLS and Certificates Within the Assigned Application Scope

## 1. Objectives and Position in DevSecOps

**TLS (Transport Layer Security)** protects data in transit between two connection endpoints through appropriate endpoint authentication, key exchange, and encryption mechanisms. For web applications, users typically see TLS through **HTTPS**, but a system can have multiple different TLS connections: browser to CDN, CDN to gateway, gateway to application, application to database or partner APIs. A padlock icon in the browser **does not prove that all hops use secure configurations**.

An **X.509 digital certificate** presented by the server helps the client verify the endpoint's identity according to domain name, trust chain, validity period, and application policy. The fact that a certificate is "readable" or a connection is "encrypted" does not mean the certificate has been properly verified. Conversely, a valid certificate **does not automatically fix authorization flaws, XSS, SQL injection, or other application misconfigurations**.

This lesson belongs to the **Application Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. This module helps distinguish **SAST** from **DAST**, select appropriate tools, and integrate security checks into **CI/CD**. For TLS:

- **DAST/runtime configuration testing** observes protocol versions, presented certificates, HTTPS redirects, and client behavior upon connection.
- **SAST** using **Semgrep/CodeQL** helps detect code that bypasses certificate verification, disables hostname verification, or configures insecure trust managers or HTTP clients.
- **OWASP ZAP** is useful for inspecting web traffic and certain HTTP configurations, but **does not replace direct TLS/certificate measurements** of each endpoint.

After this lesson, readers will be able to:

1. Accurately identify the **hostname, port, protocol, environment, TLS termination point, and owner** authorized for testing.
2. Distinguish **TLS handshake, server certificate, SNI, ALPN, mTLS, HTTP redirect, HSTS, and mixed content**.
3. Read a certificate by **SAN/hostname, issuer, intermediate chain, validity period, key usage/purpose, trust store, and revocation policy**.
4. Inspect the **negotiated** TLS version/cipher and explain the limitations of a single connection.
5. Perform low-level checks using **OpenSSL** and **curl** on an authorized lab host, without assuming a ZAP proxy reflects the origin certificate.
6. Verify HTTP → HTTPS, HSTS, **Secure** cookies, unintended HTTP links, and TLS on hops behind a reverse proxy.
7. Interpret **SAST/DAST** results based on evidence, avoid false positives, assess scope, and set up **regression/CI gates**.

**Scope rule:** test only **the exact application endpoints assigned by the system owner**. Authorization to test a website does not automatically permit scanning every subdomain, shared CDN IP, third-party IdP, payment service, database, or every port on the same host.

## 2. Starting from Scope and Test Agreement

Before connecting, the team must create a **target inventory**:

| Field | Illustrative Example | Why Is It Needed? |
| --- | --- | --- |
| Environment | isolated-staging | Distinguish from production |
| Hostname | app.staging.example.test | Basis for SAN/hostname verification |
| Port/protocol | TCP 443 / HTTPS | Avoid scanning unauthorized ports |
| Entry point | Designated CDN/ingress | Know which entity presents the certificate |
| IP/IPv6 | Per in-scope DNS | Results may differ across edges or address families |
| SNI | app.staging.example.test | Select virtual host/certificate on the TLS server |
| Expected ALPN | h2 or http/1.1 | Know the negotiated application protocol |
| Owner | App team, Platform/Ingress, PKI team | Assign remediation to the right owner |
| Test trust store | Dedicated OS/container/client store | Verify against the appropriate trust source |
| Internal endpoints | List only if authorized | Do not expand into databases or internal networks |
| Impact constraints | Low frequency, no heavy load | Avoid overloading TLS handshakes |
| Stop conditions | Wrong host, unexpected certificate, access blocked | Stop and verify scope |

### 2.1. Examples of In-Scope and Out-of-Scope Targets

~~~text
Assigned:
  https://app.staging.example.test:443/
  Owner approved lightweight handshake checks and GET /health/ready.

Not assigned:
  https://idp.example.test/
  https://payments.partner.example/
  Any IP in the CDN range
  Ports 8443, 9443, or internal databases
  Backend origin accessed directly bypassing the gateway
~~~

The domain **example.test** is strictly an illustrative name for test environments; practical exercises must use a real lab endpoint owned by the team. If **DNS, redirect, or handshake** results lead to an out-of-scope hostname/IP, do not proceed automatically with scanning tools.

### 2.2. TLS Handshakes Can Send Many Requests Even Without Business Actions

A lightweight check may open multiple TLS connections, probe protocol versions, or fetch certificate chains. Even without updating a database, it still consumes **CPU, connections, rate limits, and WAF quota**. Therefore, you must limit **attempts, concurrency, and time windows**, especially on shared infrastructure or sensitive environments.

Do not use TLS testing as a pretext for running **broad port scans, TLS renegotiation stress tests, fake certificates on production, or unbounded handshake fuzzing**.

## 3. What Does TLS Protect, and What Does It Not Protect?

At a conceptual level, an HTTPS connection works as follows:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client / browser
    participant S as Assigned TLS server
    C->>S: ClientHello: TLS versions, cipher suites, SNI, ALPN
    S-->>C: ServerHello: selected parameters
    S-->>C: Certificate / server authentication proof
    C->>C: Verify hostname, trust, validity, policies
    C-->>S: Complete key exchange and handshake
    C->>S: TLS-protected HTTP request
    S-->>C: TLS-protected HTTP response
~~~

The diagram omits differences between TLS 1.2 and TLS 1.3; in TLS 1.3, several handshake messages after ServerHello are encrypted using handshake keys. The actual sequence depends on **TLS version, resumption, mTLS, and client configuration**.

| Property | What TLS Can Provide | What TLS Does Not Automatically Provide |
| --- | --- | --- |
| **Transit confidentiality** | Protects request/response contents over the encrypted connection | Does not encrypt data already decrypted at a proxy/application or in logs |
| **Integrity** | Detects tampering with data in transit over the channel | Does not verify data logic or API correctness |
| **Server authentication** | Certificate/key verified by the client according to policy | Does not prove the endpoint is free of XSS, BOLA, or SQLi |
| **Forward secrecy** | Achievable with an appropriate key exchange, especially in modern TLS | Does not prevent token theft via JS, logs, or compromised devices |
| **Client authentication** | Can use mTLS with client certificates | Does not replace authorization checks on user, tenant, and object |

### 3.1. End-to-End HTTPS Must Be Defined Hop by Hop

A common deployment:

~~~mermaid
flowchart LR
    A["Browser"] -->|"TLS #1"| B["CDN / edge"]
    B -->|"TLS #2 or HTTP per configuration"| C["Ingress / gateway"]
    C -->|"TLS #3 or HTTP per configuration"| D["Application"]
    D -->|"TLS #4 if configured"| E["DB / internal API"]
~~~

Do not conclude "end-to-end encrypted" solely because browser → CDN uses HTTPS. At each **TLS termination** point, data is decrypted for proxy processing and may be re-encrypted on the next hop. Subsequent hops must be evaluated under **their own architecture and separate testing authorization**.

**Do not probe backends, IdPs, or databases without authorization** just to prove a discrepancy; if an internal hop is not authorized, explicitly mark it as **out of scope** and request appropriate configuration/testing evidence from the owner.

## 4. Server Digital Certificates: Fields to Inspect

### 4.1. A Certificate Is Not Simply a File Ending in .crt

An X.509 certificate typically provides:

- **Subject**: subject identity information; you should not rely solely on **Common Name (CN)** for hostname matching.
- **Subject Alternative Name (SAN)**: the set of DNS names/IPs certified by the certificate; modern clients generally use SAN for hostname validation.
- **Issuer**: the certificate signing entity.
- **Validity**: **notBefore**, **notAfter**.
- **Public key** and signature algorithm; quality requirements follow the applicable PKI policy.
- **Key Usage / Extended Key Usage (EKU)**: key/certificate usage purposes, which may include **TLS Web Server Authentication**.
- **Basic Constraints**: distinguishes CA certificates from end-entity certificates in the chain.
- **Authority Information Access, CRL Distribution Points** if present: metadata supporting CA retrieval/revocation status, which does not guarantee that the client checks revocation.

**The private key is not inside the public certificate.** However, bundle/keystore files can contain both private keys and secrets: do not upload or copy them into scan artifacts. Most remote checks only require the **public certificate presented by the server**.

### 4.2. Hostname Verification via SAN

Suppose a client accesses:

~~~text
https://api.staging.example.test/
~~~

An illustrative certificate has:

~~~text
Subject: CN=app.staging.example.test
SAN: DNS:app.staging.example.test, DNS:api.staging.example.test
~~~

The hostname **api.staging.example.test** matches the SAN under DNS name matching policy. If the SAN only contains **app.staging.example.test**, the fact that CN happens to contain the string "api" does not make the hostname automatically valid.

For a wildcard:

~~~text
DNS:*.staging.example.test
~~~

A wildcard in the leftmost label usually matches **a single sub-label** such as **app.staging.example.test**, and does not automatically cover **a.b.staging.example.test**. Hostname matching must follow applicable standards and client libraries; avoid writing custom substring/endsWith logic without verifying label boundaries.

When connecting by **IP address**, the certificate usually must contain a matching **IP Address SAN**; do not assume a DNS SAN containing an IP string will be treated as a valid IP SAN.

### 4.3. Trust Chain

Simplified diagram:

~~~mermaid
flowchart TD
    R["Root CA in client trust store"] --> I["Intermediate CA"]
    I --> L["Leaf/server certificate"]
    L --> H["Server name to verify"]
~~~

The client builds and verifies a **certification path** to an accepted trust anchor, checking CA attributes, signatures, validity period, name/purpose/policy depending on the library. The server typically sends the **leaf and required intermediates**; the root CA may already reside in the trust store and does not need to be sent by the server.

| Scenario | What to Verify | Common Misconception |
| --- | --- | --- |
| Missing intermediate | Client fails to build the chain in some environments | Browser A succeeds so every client succeeds |
| Internal Root CA | Client is configured to trust the root per organizational policy | Installing a private CA in a test browser and claiming public trust |
| Self-signed leaf | Is it managed by the owner and explicitly trusted by the client? | Self-signed is always considered wrong in every environment |
| Expired leaf | notAfter has passed according to a valid test clock | Application still serves HTTP so HTTPS is valid |
| Not-yet-valid certificate | notBefore is in the future | Changing the client clock to mask the error instead of fixing the cert |
| Wrong SAN | Connected hostname does not match SAN | Renaming the host or disabling hostname verification |
| Inappropriate EKU | Is the cert valid as a TLS server cert? | Looking only at the CA signature and ignoring key purpose |

**There is no single trust store shared by all clients.** Browsers/OSes, Java runtimes, container images, legacy devices, and custom clients may use different CA sets or algorithm policies. Evidence must state the exact **client and trust store** used.

### 4.4. Validity Period and Monitoring

Certificates may be renewed automatically via ACME or internal PKI systems. Risks go beyond **notAfter**:

1. Does the renewal job actually run?
2. Is the new certificate **deployed to the right SNI/vhost and all edges**?
3. Is the private key kept secure with appropriate access permissions?
4. Is the new chain compatible with the supported client set?
5. Are alerts triggered when too little time remains before expiry?
6. Is there rollback/renewal retry without leaking key files into logs?

Alert thresholds, maximum issuance lifetimes, algorithms, and trust policies should come from the organization/CA's **current policy**, rather than hardcoding one value assumed to apply to all PKIs.

## 5. TLS Versions and Cipher Suites: Negotiated, Not Just Configured

### 5.1. TLS Versions

**TLS 1.3** and **TLS 1.2** are the modern versions commonly encountered when testing web applications. **SSLv2/SSLv3, TLS 1.0, and TLS 1.1** are deprecated and generally should not be enabled on modern web endpoints. However, the exact acceptance criteria for a system must come from **security/compliance policy and the list of supported clients**.

| Version | Evaluation Guidance | Notes |
| --- | --- | --- |
| SSLv2 / SSLv3 | Do not use | Legacy protocols unsuitable for modern security |
| TLS 1.0 / 1.1 | Must be treated as legacy configuration to be removed under modern policy | May be disabled in the library/client before reaching the server |
| TLS 1.2 | Acceptable when configured with strong ciphers/key exchange and appropriate settings | Offers many cipher choices; not all choices are equivalent |
| TLS 1.3 | Preferred if supported by platform and clients | Cipher suite and key exchange mechanisms differ from TLS 1.2 |

Do not conclude that the server **does not support TLS 1.0** solely because a modern client refuses to initiate TLS 1.0. To prove negative version support, the tool must **actually be capable of offering that version**; if the library has removed it, record **cannot test/unsupported client**.

### 5.2. Cipher Suites and Key Exchange

A TLS 1.2 connection may select a suite based on:

- Key exchange algorithm and **forward secrecy** capability (e.g., ECDHE).
- Authentication/signature algorithm compatible with the certificate.
- Encryption and integrity protection, preferring modern choices such as **AEAD**.
- Server/client policy, group configuration, and compatibility constraints.

In **TLS 1.3**, the cipher suite primarily specifies the record protection algorithm (such as AEAD and the associated hash); **key exchange groups and signature algorithms** are negotiated via separate extensions. Therefore, you cannot apply TLS 1.2 cipher suite naming logic directly to deduce all properties of TLS 1.3.

Legacy suites containing **RC4, 3DES, NULL/EXPORT** or key exchanges that fail modern policy should not be accepted on new endpoints; actual negotiability must be verified rather than merely checking undeployed config files.

### 5.3. Inspecting Handshakes and Drawing Conclusions

~~~text
Observed:
  Lab client successfully negotiated TLS 1.3 with server SNI app.staging.example.test.

Supported inference:
  This endpoint supports TLS 1.3 under the tested client, IP, port, and timestamp conditions.

Not proven:
  All legacy versions have been disabled.
  All edge/CDN nodes behave identically.
  All backend hops use TLS.
  The certificate is valid for every trust store.
~~~

A TLS measurement is a **snapshot of a specific connection path**, not a certification of the entire system.

## 6. SNI, DNS, ALPN, and Multiple Endpoints

### 6.1. Server Name Indication (SNI)

**SNI** allows the client to indicate the desired hostname during the handshake so the server selects the appropriate virtual host and matching certificate. When two hostnames share an IP, a connection **without SNI** may receive a different **default certificate**.

Example:

~~~text
app.staging.example.test  -> 198.51.100.15
api.staging.example.test  -> 198.51.100.15

Same IP, yet possibly:
  SNI=app.staging.example.test -> cert SAN for app
  SNI=api.staging.example.test -> cert SAN for api
  No SNI -> different default cert
~~~

The IP **198.51.100.15** belongs to an illustrative documentation range; it is not a scan directive. Actual DNS, SNI, HTTP host, and endpoint data may differ. When testing an assigned hostname, **send the correct SNI** and verify the **correct hostname**; do not scan other vhosts simply because they share the same IP.

### 6.2. ALPN and HTTP/2

**ALPN (Application-Layer Protocol Negotiation)** enables client and server to select an application protocol such as **h2** or **http/1.1** over TLS. An endpoint may use TLS 1.3 + HTTP/1.1, or TLS 1.2 + HTTP/2 depending on configuration and policy.

Do not confuse "HTTP/2 enabled" with "TLS is completely secure", nor infer that "TLS 1.3" implies h2. For **HTTP/3/QUIC**, the transport model differs from standard TCP/TLS and requires appropriate tools/authorization; **OpenSSL s_client on TCP 443 does not automatically provide full testing for QUIC/HTTP/3 endpoints**.

### 6.3. Multiple Edges or Multiple Addresses

DNS may return multiple **IPv4/IPv6** addresses, load balancers/CDNs have multiple edges, and certificates are rolled out in waves. If policy permits checking multiple addresses of **the same hostname**, keep the SNI/HTTP hostname accurate, probe lightly, and record:

- **Authorized hostname and port**, timestamp.
- **IP/address family** used; do not assume which addresses belong to the owner.
- **Certificate fingerprint/serial**, SAN, notAfter, issuer/chain.
- Negotiated **TLS version/cipher/ALPN**.
- **Client/tool/trust store**, whether a proxy was used.
- **Consistency or discrepancies across edges**.

Do not write a loop scanning an entire CIDR block or running "vhost brute force" to discover other certificates.

## 7. HTTPS Redirects, HSTS, Cookies, and Mixed Content

### 7.1. Redirecting HTTP to HTTPS

An application may respond with:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://app.staging.example.test/account
~~~

This is an example of redirecting HTTP to HTTPS on a lab URL configured with that policy. Evaluation should check:

1. Does the initial HTTP request **redirect to the right scheme/host/path**?
2. Does the application **return sensitive data, set session cookies, or process actions** before redirecting?
3. Do API/callback endpoints or host aliases behave consistently?
4. Does a gateway constructing absolute URLs from **Host/Forwarded/X-Forwarded-Proto** enforce trusted proxy controls?
5. Could misconfiguration cause redirect loops or send traffic to out-of-scope hosts?

**Do not assume every HTTP endpoint must return the exact same status.** Some systems simply close the HTTP port, some redirect, and some use HTTPS-only hosts; criteria must follow published policy. For state-changing requests, do not send real POST requests just to check 307/308 because those status codes preserve method/body when clients follow redirects.

### 7.2. HSTS Does Not Replace Valid TLS

**HTTP Strict Transport Security (HSTS)** is signaled via a response header over a trusted HTTPS connection, for example:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

Components to understand:

- **max-age**: duration for which the browser remembers the policy.
- **includeSubDomains**: extends policy scope to subdomains under HSTS semantics.
- **preload**: a directive/request related to browser preload mechanisms; **it does not mean the host is automatically included in the preload list**.

Choosing HSTS duration and scope must be approved by the **domain owner**. Enabling **includeSubDomains** without verification can make subdomains that still use HTTP or lack valid certificates inaccessible. HSTS **does not fix an expired or mismatched-SAN certificate**, and a scanner must not alter domain-wide policy during a test.

**Note:** HSTS sent over plain HTTP does not establish the same trust guarantee as the header over HTTPS; browsers follow specific processing and preload rules. Test in a lab browser/profile if behavioral verification is needed.

### 7.3. Secure Cookies and Session Data

Example:

~~~http
Set-Cookie: session=<redacted>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

- **Secure** instructs user agents to send the cookie over a secure channel per applicable rules; it does not encrypt cookie contents at rest.
- **HttpOnly** restricts access via JavaScript in compliant browsers; it does not prevent all XSS variants or server-side leaks.
- **SameSite** controls certain scenarios where cookies are sent in cross-site contexts; it does not replace full CSRF protection.
- **Domain/Path/Expires/Max-Age** should be reviewed alongside scope, session rotation, and logout.

Do not conclude "sessions are secure" solely from cookie flags: you must also evaluate TLS, session validation, CSRF, authn/authz, and risks of tokens being logged in URLs/logs.

### 7.4. Mixed Content

An HTTPS page may load data, scripts, CSS, images, iframes, or make API calls to an HTTP URL. Modern browsers have rules to **block or upgrade** certain types of mixed content, though behavior varies by resource and client. To inspect:

1. Observe **Network/Console** in a lab browser.
2. Identify the resource URL, resource type, and what generated the URL.
3. Distinguish **an HTTP link merely displayed in text** from **a resource actually loaded**.
4. Verify **critical resources do not traverse an unencrypted channel**, per policy.
5. Do not send credentials or follow redirects to unauthorized hosts.

**CSP upgrade-insecure-requests** can help browsers upgrade certain URLs, but **does not fix backend configuration** or guarantee the destination URL has a valid certificate. Avoid using it to mask HTTP asset flaws without a remediation plan.

## 8. mTLS: Mutual Authentication Differs from Standard HTTPS

With **mutual TLS (mTLS)**, the server does not only present its own certificate; it also requests/verifies a **client certificate** against trust/purpose/policy. mTLS is commonly used for **service-to-service, administrative, or API endpoints requiring strong client authentication**.

~~~mermaid
sequenceDiagram
    participant C as Lab service client
    participant S as Lab mTLS API
    C->>S: ClientHello/SNI
    S-->>C: Server certificate + CertificateRequest
    C->>C: Verify server cert/hostname
    C->>S: Client certificate + proof of possession
    S->>S: Verify client cert, chain, identity mapping
    S-->>C: TLS established
    C->>S: API request
    S->>S: Authorization by action/object
    S-->>C: Response per policy
~~~

### 8.1. mTLS Test Matrix in the Lab

| Case | Client Certificate | Expected Behavior |
| --- | --- | --- |
| M1 | Valid test certificate, correct client identity | Handshake succeeds; API still enforces authorization |
| M2 | Missing cert when server requires mTLS | TLS handshake or request rejected per architecture |
| M3 | Cert issued by untrusted test CA | Rejected during client certificate validation |
| M4 | Expired cert | Rejected per policy |
| M5 | Valid cert, but client lacks permission for the operation | Action is not permitted |
| M6 | Cert revoked under the deployed mechanism | Behavior aligns with revocation policy and convergence window |

**An mTLS certificate does not automatically grant administrative privileges.** The server may use identity from the certificate to map a workload, yet still requires **authorization** at the API layer; do not trust caller-supplied **X-Client-Cert** headers unless the proxy guarantees the header's origin and integrity.

Do not share **client private keys** via reports, chat, code repositories, or artifacts. When testing mTLS, use **vault-managed test client certificates/keys** approved by the owner, never production certs.

## 9. Certificate Revocation, OCSP/CRL, and Remote Measurement Limits

A certificate may not be expired yet still be **revoked**. Verification mechanisms and models include **CRL**, **OCSP**, or **OCSP stapling** depending on the ecosystem and policy. However:

- Not all clients share the same **revocation checking policy**, online/offline behavior, or fail-open/fail-closed behavior.
- Whether a server **sends or omits a stapled OCSP response** in one handshake does not prove all clients will accept or reject the cert identically.
- **Certificate Transparency (CT)** and SCTs serve specific roles in public web PKI environments; they do not replace signature/hostname/chain validation.
- Private PKI certificates may use governance mechanisms different from public CAs.

An accurate measurement must record the **client's revocation policy** and observation limits. Do not label an endpoint "revocation bypass" just because a test command showed no OCSP stapling, or "revocation is working" simply because the leaf has not expired.

## 10. Direct TLS Measurement with OpenSSL

### 10.1. Preconditions and Safety

The commands below are **examples for a staging hostname owned by the team**. Run them only after replacing the hostname with an **authorized target**, verifying that DNS/port are in scope, and confirming your OpenSSL build supports the options. OpenSSL versions may differ in error output, supported TLS defaults, and trust stores.

Do not run commands in a loop scanning unknown hosts. Avoid disabling server verification merely to obtain a response.

### 10.2. Inspecting the Handshake and Verifying the Hostname

~~~bash
openssl s_client \
  -connect app.staging.example.test:443 \
  -servername app.staging.example.test \
  -verify_hostname app.staging.example.test \
  -verify_return_error \
  -showcerts
~~~

**Fields to inspect in output** (field names may vary by OpenSSL version):

| Output | Meaning | Additional Details to Record |
| --- | --- | --- |
| Protocol = TLSv1.3 | This connection negotiated TLS 1.3 | Client build, IP, SNI, timestamp |
| Cipher = ... | Cipher suite of this handshake | Do not infer the full supported list |
| Peer certificate | Leaf presented by the server | Subject/SAN, issuer, validity |
| Certificate chain | Leaf/intermediates presented by server | Do not assume root must be sent |
| Verify return code: 0 (ok) | Chain/hostname verification passed under OpenSSL options and trust store | Does not mean every client/trust store passes |
| Verify error | Problem under test conditions | Distinguish missing CA, hostname mismatch, time, trust store |

**Important:** the command must include both **-servername** (SNI) and **-verify_hostname** when testing a domain name. A connection succeeding with only **-connect** may skip expected hostname verification. For an approved internal CA, you may need to configure a separate trust store/CA file **for the test client only**; never use options that bypass verification to declare a PASS.

The command above works in POSIX-style shells using the **\\** line continuation. On Windows PowerShell, enter the same command on **one line** or use PowerShell's line continuation syntax; exit interactive input when OpenSSL waits for stdin. Do not run the tool if the machine lacks an organization-approved OpenSSL installation.

### 10.3. Testing Specific TLS Versions

~~~bash
openssl s_client \
  -connect app.staging.example.test:443 \
  -servername app.staging.example.test \
  -verify_hostname app.staging.example.test \
  -verify_return_error \
  -tls1_3
~~~

~~~bash
openssl s_client \
  -connect app.staging.example.test:443 \
  -servername app.staging.example.test \
  -verify_hostname app.staging.example.test \
  -verify_return_error \
  -tls1_2
~~~

If the TLS 1.3 test succeeds, record "endpoint supports TLS 1.3" under the **tested conditions**. If testing a legacy version fails, distinguish:

- The client library no longer supports that version.
- Client cipher/security level blocks the handshake.
- The server genuinely rejects the version.
- Incorrect SNI/IP/host or network configuration.

A negative test **without verifying client capability** is insufficient to prove the server disabled legacy protocols. Never lower system-wide security policies on shared or production machines just to run a test.

### 10.4. Inspecting a PEM Certificate from the Test Environment

If the system owner provides a **copy of the public leaf certificate** (containing no private key):

~~~bash
openssl x509 -in lab-server-cert.pem -noout -subject -issuer -dates
openssl x509 -in lab-server-cert.pem -noout -ext subjectAltName
openssl x509 -in lab-server-cert.pem -noout -checkend 2592000
~~~

The **-checkend 2592000** flag checks whether the certificate expires within **30 days** of the host's current clock. **It only inspects the file's certificate and dates**, without verifying hostname, chain, revocation, or whether the live server actually deploys that certificate. Do not assume this threshold is mandatory for your organization; substitute the actual policy.

For a PEM file containing multiple certificates, make sure you know **which certificate** the command reads so you do not accidentally inspect an intermediate instead of the leaf.

## 11. Observing HTTPS with curl and Browsers

### 11.1. Inspecting HTTP Responses with curl

A read-only check on an endpoint **confirmed by the system owner to have no side effects**:

~~~bash
curl --verbose \
  --max-time 10 \
  --url "https://app.staging.example.test/health/ready"
~~~

**Do not add -k/--insecure** to "make the test pass": that option can skip TLS certificate verification and mask real errors. Also avoid enabling **--location/-L** without first checking the final redirect host and scope. Even if a URL is named "health", confirm with the owner that calling it is appropriate.

What to observe:

- Whether the TLS connection succeeds against the **curl build's trust store**.
- Whether hostname and certificate verification are performed.
- TLS version, cipher, and ALPN if the build/backend prints them in verbose mode.
- HTTP status and **Strict-Transport-Security**, **Location**, **Set-Cookie** headers if in scope.
- Whether redirects point to hosts outside the assigned list.
- Application outcome by role/session, so a 401 response is not mistaken for a TLS handshake error.

### 11.2. Record the Client TLS Backend

On Windows, **curl** may use **Schannel** or another backend depending on the build; on Linux it may use OpenSSL or another library. Two clients can use **different trust stores** and produce different results for internal certificates. When encountering "certificate verify failed", check:

1. Did the server present the right certificate and intermediates?
2. Does the client have the matching trust anchor?
3. Do hostname and SNI match?
4. Are the client clock and algorithm policy compliant?
5. Is a corporate intercepting proxy replacing the certificate?

**Do not automatically blame the server** if a single test runner lacks an approved internal CA. Conversely, a machine with a custom CA installed accepting a certificate does not prove public browsers trust it.

### 11.3. Pinning TLS Versions in Lab Tests

Some curl builds support:

~~~bash
curl --verbose \
  --tlsv1.2 --tls-max 1.2 \
  --max-time 10 \
  "https://app.staging.example.test/health/ready"
~~~

~~~bash
curl --verbose \
  --tlsv1.3 --tls-max 1.3 \
  --max-time 10 \
  "https://app.staging.example.test/health/ready"
~~~

**--tlsv1.2** specifies the minimum TLS version in many curl builds, so add **--tls-max 1.2** when you need to test only TLS 1.2. Option support depends on the **curl version and TLS backend**. If the client rejects the option as unsupported, do not record server FAIL; classify it as **test setup/unsupported client**.

### 11.4. Browsers as a Complementary Tool

In a lab browser with an isolated profile:

- Inspect the **Security panel** and certificate for the **current hostname**.
- Verify actual requests/responses, **HSTS**, mixed content, and redirect chains.
- Observe behavior when an HTTP resource is blocked/upgraded, strictly on authorized lab resources.
- Record browser version, trust store, proxy configuration, and whether a custom test CA is installed.
- Do not import **private keys** or unknown third-party root CAs to "fix" certificate errors.

A browser configured to route through a security proxy may see the **proxy's certificate** rather than the origin certificate directly. Distinguish these before finalizing a finding.

## 12. Common Pitfall: HTTPS Through OWASP ZAP

ZAP typically operates as an **HTTP(S) intercepting proxy** in DAST workflows. To inspect HTTPS contents, a test browser may be configured to **trust a ZAP-managed test CA**; the browser then establishes TLS to the proxy, and the proxy establishes a separate TLS connection to the website.

~~~mermaid
flowchart LR
    B["Lab browser"] -->|"TLS to ZAP: ZAP-generated cert"| Z["OWASP ZAP"]
    Z -->|"TLS to app origin"| O["Application / edge"]
    O --> A["HTTP app"]
~~~

**Key consequences:**

1. The certificate **seen by the browser through ZAP** may be a dynamically generated ZAP certificate, **not the leaf certificate presented by the origin**.
2. If the client already trusts ZAP's CA, a browser showing HTTPS as "okay" does not prove the origin certificate is valid under standard trust stores.
3. ZAP can capture **HTTPS headers, HSTS, cookies, redirects, mixed content, and API behavior**, but browser-through-ZAP alone should not be used to assert **origin SAN/issuer/chain/ciphers**.
4. Results from **direct, non-intercepted OpenSSL/curl** runs must be correlated with DAST findings by build, hostname, and timestamp.
5. When an environment intentionally uses TLS interception, document the **proxy trust model**; never install the ZAP root CA on shared machines or production hosts.

### 12.1. Assigning Checks to the Right Tools

| Task | Suitable Tool | Evidence |
| --- | --- | --- |
| Inspect origin certificate, chain, hostname | Direct OpenSSL/curl, appropriate client trust | Cert/SAN/verify result/SNI |
| Check HTTPS redirect/HSTS | Direct curl, lab browser, ZAP HTTP history | Location/HSTS headers and route |
| Inspect Secure, SameSite cookies | ZAP/proxy or browser DevTools | Redacted Set-Cookie |
| Find mixed content | Browser Network/Console, source review | Resource URL and behavior |
| Find clients disabling hostname verification | Semgrep/CodeQL/source review | Code path and config |
| Assess multiple edges | Authorized direct connections, IP/SNI inventory | Cross-edge config comparison |
| Verify TLS on ingress → backend | Config/telemetry from platform owner, separate test if authorized | Per-hop TLS mode and identity |
| Evaluate HSTS in browser | Controlled test browser profile | Effective policy and limitations |

**ZAP passive scan does not fully validate the origin certificate** simply because it observed an HTTPS response. **Active scan** focuses on application behavior and sends mutated requests; do not run an active scan to "test TLS" without a plan and scope.

## 13. Inspecting Internal System TLS: Responsibility Boundaries

### 13.1. CDN/Ingress and Origin

A website can have a valid HTTPS certificate at the **CDN** yet connect **CDN → origin** over plain HTTP, over TLS without hostname verification, or with an improperly configured private PKI certificate. Possible states:

| Hop | Questions | Typical Owner |
| --- | --- | --- |
| Browser → CDN | Public certificate, SAN, chain, TLS versions? | CDN/platform |
| CDN → origin | Is TLS enabled? Does CDN verify origin identity? | Platform/infra |
| Gateway → app | Is internal traffic encrypted per policy? | Platform/app |
| App → DB | Does JDBC/driver client use TLS and verify CA/host? | App/data |
| App → outbound API | Does HTTP client verify certs and restrict destinations? | App/integration |

Authorization to test a browser-facing endpoint **does not imply permission to access each origin hop**. For unassigned hops, request **config attestation/test reports** from the owner and mark them **not directly tested**; do not probe origin IPs or bypass the CDN.

### 13.2. Common Manifestations

- **TLS termination at ingress, app sees HTTP:** if the app directly trusts client-supplied X-Forwarded-Proto instead of a trusted proxy, it may construct incorrect links or cookies.
- **Plain HTTP backend despite HTTPS frontend:** acceptability depends on threat model and network boundaries; do not assign severity without knowing the policy.
- **Upstream TLS with verification disabled:** protection against passive eavesdropping may exist at the encryption layer, but **server authentication is weakened**.
- **Proxy re-encryption:** each hop has its own handshake and certificate; frontend checks cannot measure upstream certificates.
- **SNI mismatch with origin hostname:** proxy connects via IP/alias, causing certificate verification to fail or get disabled.
- **Internal Private CA:** valid when properly governed, but requires dedicated trust stores on valid clients rather than disabling verification.

### 13.3. Configuration Description Example, Not Deployment Commands

~~~yaml
# Conceptual inventory; NOT an executable Kubernetes/CDN configuration.
edge:
  public_hostname: app.staging.example.test
  tls_termination: enabled
  hsts_policy_owner: web-platform-team
upstream:
  scheme: https
  expected_server_name: app-origin.staging.example.test
  certificate_trust: approved-private-ca
  verify_hostname: true
database:
  tls_policy: required-by-application-owner
  trust_bundle: approved-internal-trust
network:
  allow_test_access_only_to_assigned_endpoints: true
~~~

A policy description file does not automatically enable verification. You must check **deployed config, actual behavior, and secret/cert provenance**.

## 14. Application Code: Do Not Disable TLS Verification for Convenience

### 14.1. Python HTTP Clients

Example configuration requiring review:

~~~python
import requests

# Illustrative INSECURE code: disables certificate verification.
response = requests.get(
    "https://api.staging.example.test/health/ready",
    verify=False,
    timeout=5,
)
~~~

In requests, **verify=False** disables server certificate verification; this is not the proper way to handle private CAs or certificate errors. A better approach in a lab test with an approved CA:

~~~python
import requests

response = requests.get(
    "https://api.staging.example.test/health/ready",
    verify="/path/to/approved-lab-ca-bundle.pem",
    timeout=5,
    allow_redirects=False,
)
response.raise_for_status()
~~~

**Note:** the trust bundle path is only an example; the system must ensure the CA file resides in a trusted location with appropriate permissions. Do not download a CA file from an unverified URL in a pipeline just to make errors go away. Only execute sample code against an authorized, existing host/endpoint.

### 14.2. Java/Spring and HTTP Libraries

Configurations requiring review:

- **TrustManager** that accepts every certificate or skips chain validation.
- **HostnameVerifier** that always returns true.
- HTTP clients configured with **NoopHostnameVerifier** or an SSL context trusting all sources.
- Keystores/truststores loaded from untrusted paths or secrets.
- Test profile configurations containing **insecure TLS options** accidentally reaching production.
- **server.ssl.enabled**, keystore, and forwarded header parameters in Spring/ingress; verification requires inspecting the actual hop.
- JDBC, Kafka, gRPC, or WebClient/RestTemplate HTTP clients having inconsistent trust policies.

**Certificate pinning** or a custom trust store requires a **key rotation** strategy; improper or unmaintained pinning can cause outages. Do not blindly enforce pinning across all applications without an architecture design and owner.

### 14.3. CORS/CSP and HSTS Are Not the Same Layer

Do not confuse:

- **TLS certificate validation** authenticates the communication endpoint per trust policy.
- **CORS** controls whether a browser can read cross-origin responses under policy.
- **CSP** restricts which origins/scripts/resources a browser can load/execute.
- **HSTS** instructs browsers to prefer HTTPS for covered hosts.
- **Authorization** determines whether a user/client may access an API or data.

None of these items replaces all the others.

## 15. Semgrep and CodeQL for Detecting TLS Anti-Patterns

### 15.1. Illustrative Semgrep Rule for Python requests

~~~yaml
rules:
  - id: training.python.requests-verify-disabled
    languages: [python]
    severity: WARNING
    message: "Review requests with disabled TLS certificate verification"
    pattern-either:
      - pattern: requests.get(..., verify=False, ...)
      - pattern: requests.post(..., verify=False, ...)
      - pattern: requests.request(..., verify=False, ...)
~~~

This is a **simplified review rule**; it can miss aliases, session objects, wrappers, other request methods, or verify parameters passed indirectly, and it may fire on isolated mock test code. Before enforcing it as a gate, verify **Semgrep version, pattern syntax, positive/negative fixtures, skipped files, and scope**.

A rule matching only literal **verify=False** will not catch a **custom TrustManager** in Java or a **client wrapper** disabling verification via a config variable. Supplement with stack-appropriate rules/code review covering production execution paths.

### 15.2. CodeQL and Security Configuration

CodeQL can detect certain forms of **disabled certificate validation, permissive hostname verification, or insecure TLS usage** depending on language, query pack, and version. For each finding:

1. Open the exact **source line/call path** flagged.
2. Check whether the code runs in **production/staging builds** or only in test mocks.
3. Identify which **HTTPS, JDBC, gRPC, Kafka, or outbound API** client uses it.
4. Check whether **conditions/feature flags** can enable the insecure path at runtime.
5. Inspect the trust source: CA bundle, truststore, issuer/certificate policy.
6. Verify behavior with integration tests against a **valid test server** and a **test server with an invalid certificate**, strictly in the lab.
7. Classify as **confirmed/needs verification/false positive** based on context, not solely default severity.

**A SAST finding does not automatically prove the server's TLS is exposed on the network.** Conversely, a successful browser connection does not rule out an **outbound client with verification disabled** in application code.

### 15.3. Rule Testing Strategy

| Fixture | Expected Outcome |
| --- | --- |
| Python requests calling HTTPS with default verify | Not flagged for disabled verification by direct rule |
| Python requests with verify=False | Flagged by review rule |
| Custom wrapper accepting an insecure parameter | Requires dedicated rule/custom modeling |
| Java NoopHostnameVerifier | Requires corresponding Java rule/query |
| Undeployed test-only mock trust manager | Triaged by environment, not dismissed without evidence |

Do not use "turning off rules so the report looks clean" as remediation. Every **false positive** requires verifiable justification, an owner, and a formal suppression process.

## 16. DAST/TLS Matrix: Which Test Proves What?

| ID | Objective | Positive Control | Negative / Test Case | Valid Conclusion |
| --- | --- | --- | --- | --- |
| C1 | Hostname | Correct assigned SNI/hostname | Lab hostname absent from SAN, if test endpoint exists | Client rejects name mismatch per trust policy |
| C2 | Chain trust | Valid cert with trusted test CA | Test cert with untrusted chain | Client verifies chain properly |
| C3 | Validity | Current cert within validity | Expired or not-yet-valid lab cert | Client rejects per policy |
| T1 | TLS 1.3 | Successful TLS 1.3 handshake | No exploit needed | Endpoint supports TLS 1.3 under test conditions |
| T2 | TLS 1.2 | Handshake with strong config accepted | Legacy suite rejected if client can offer it | Support/limits per evidence |
| T3 | Legacy protocols | **Capable** test client offers legacy TLS | Endpoint rejects | Legacy protocol not negotiated in test |
| S1 | SNI vhost | Correct SNI receives matching cert | No SNI when owner authorizes test | Distinguishes default vhost from real hostname |
| H1 | HTTPS redirect | Test HTTP route redirects per policy | No sensitive data returned prior to redirect | HTTPS enforcement observed |
| H2 | HSTS | Proper header over HTTPS | Missing or mis-scoped includeSubDomains | Header complies/needs fix per policy |
| H3 | Secure Cookie | Proper Set-Cookie on session route | Session cookie missing Secure when required | Cookie flags verified |
| M1 | Mixed content | Page loads only secure resources | HTTP resource loaded outside policy | Browser behavior and source to fix |
| MT1 | mTLS | Valid lab client cert | Missing/invalid test cert | Server enforces mTLS per policy |
| U1 | Backend TLS | Next-hop config verifies CA/host | Invalid cert test on mock upstream | Upstream verification is not bypassed |

**Caution:** several negative tests (expired cert, wrong SAN, mTLS unknown CA) require a **dedicated test server owned by the team**, and cannot or should not be run against production endpoints. If infrastructure is unavailable, use an **integration fixture** and record **not tested live**.

### 16.1. Result Classifications

| Result | Meaning |
| --- | --- |
| **PASS** | Conditions and evidence for the tested case comply with policy |
| **FAIL** | Proves configuration/behavior violates a defined requirement |
| **NEEDS_TRIAGE** | Indicators exist, but root cause is isolated insufficiently or lacks controls |
| **BLOCKED** | Lacks authorization/trust store/test CA/host to run the check |
| **TEST_SETUP_FAIL** | Client machine, DNS, proxy, clock, or tool failure |
| **PARTIAL_COVERAGE** | Only a subset of hosts/edges/protocols/hops was tested |
| **OUT_OF_SCOPE** | Unauthorized to connect or outside target scope |

Do not turn **BLOCKED/TEST_SETUP_FAIL/PARTIAL** into **PASS** simply because a tool printed no security errors.

## 17. Triaging TLS Findings: Distinguishing Server, Client, and Proxy

### 17.1. Scenario: Certificate Verify Failed

Suppose:

~~~text
curl to https://app.staging.example.test/ fails verification.
Browser on machine A connects fine.
OpenSSL from runner B reports a missing intermediate.
~~~

Do not immediately declare one side right or wrong. Check:

1. **Same hostname, SNI, port, IP, and timestamp?**
2. Is the browser using a **TLS-intercepting proxy** or custom trust store?
3. Did the server send **complete intermediates**?
4. Are there differences across **IPv4 vs. IPv6**, CDN edges, or deployments?
5. Does client B have the right CAs and accurate system time?
6. Do clients enforce different algorithm/CA policies?
7. Is the error reproducible with the **defined standard client trust store**?

If all valid paths fail only on a runner missing the approved internal CA, it may be **test setup**. If the hostname is right yet the server sends the wrong leaf or omits an intermediate required by supported clients, it may be a **configuration finding**.

### 17.2. Scenario: Browser Through ZAP Shows No Error

If the browser has ZAP's CA installed, it can accept the TLS connection to **ZAP**, even if you have not verified the origin directly. Separate:

~~~text
Browser → ZAP:
  Proxy certificate, using the test browser's trust.

ZAP → Origin:
  A separate TLS connection governed by ZAP's config.

Direct client → Origin:
  The path checking origin SAN/chain/hostname and ciphers.
~~~

Do not submit a browser padlock screenshot taken through ZAP as sole proof that the "origin certificate is valid".

### 17.3. Scenario: Host Supports TLS 1.0

If a scanner flags an endpoint as allowing TLS 1.0:

- Verify the exact **IP/SNI/host/port**.
- Confirm the scanner **actually negotiated** that version rather than inferring from a banner.
- Compare against actual **CDN/ingress/load balancer** config, accounting for different builds or edges.
- Verify using an authorized test tool with matching capabilities.
- Document client impact and legacy TLS deprecation policy.
- After fixing, re-measure the exact endpoint; do not declare pass merely because the scanner errored out.

Do not use legacy TLS connections against out-of-scope hosts or run tests that cause excessive load.

## 18. Remediations Assigned to the Right Owner

| Finding | Typically Appropriate Remediation | Owner |
| --- | --- | --- |
| Leaf wrong SAN | Issue/deploy cert for right hostname, update ingress mapping | PKI/platform |
| Expired certificate | Fix renewal automation, monitoring, and rollout | PKI/platform |
| Missing intermediate | Fix chain bundle served by the server | Platform |
| TLS 1.0/1.1 still enabled | Update TLS/cipher policy, verify compatibility | Platform |
| TLS 1.2 weak suites | Configure policy-compliant ciphers/key exchange | Platform |
| CDN HTTPS but origin HTTP outside policy | Enable HTTPS and verify origin certificate | CDN/platform |
| Client verify=False or trust-all | Restore chain/hostname verification and proper CA trust | App team |
| Missing/mis-scoped HSTS | Fix header per domain owner decision | Web/platform |
| Session cookie missing Secure | Fix framework/cookie policy and verify forwarded scheme | App/platform |
| Mixed content | Switch asset/API URLs to valid HTTPS, fix templates | Frontend/app |
| mTLS not checking client cert | Fix trust/identity mapping and backend authorization | Platform/app |

**Never fix by disabling certificate verification.** When a valid private CA is not yet trusted, the fix is **approved trust store management** and proper certificate issuance, not adding "trust all" to bypass errors. Some fixes belong in the CDN or gateway rather than application controllers.

### 18.1. Post-Fix Regression Pattern

Example: replacing a wrong-SAN certificate:

1. System owner confirms required hostname and SAN list.
2. Issue certificate from a CA compliant with client trust policy.
3. Deploy to the right vhost/SNI; protect private keys and rollout procedures.
4. Run **direct OpenSSL/curl** with hostname verification.
5. Verify TLS version/cipher/ALPN if the deployment affects them.
6. Check HTTPS redirect, HSTS, and cookies if proxy configuration changed.
7. Verify across supported official clients/trust stores.
8. Monitor multiple edges and expiry alerts, not just a single snapshot.
9. Record build/config revision, evidence, and remediation owner.

## 19. Integrating TLS and Certificate Checks into CI/CD

### 19.1. Three Complementary Verification Layers

| Layer | Checks | Timing |
| --- | --- | --- |
| **SAST/config lint** | Detect disabled TLS verification, insecure trust managers, legacy config | Pull request |
| **Integration TLS fixtures** | Client rejects wrong CA/hostname/expired cert; mTLS if used | Pull request or nightly |
| **Runtime staging/edge verification** | Live certificate, hostname/SNI, TLS versions, HSTS, cookies, mixed content | Post-deploy, scheduled checks, or pre-release |

### 19.2. Gate Workflow

~~~mermaid
flowchart TD
    A["Commit / deploy / scheduled check"] --> B["Preflight scope and owner"]
    B --> C["SAST Semgrep/CodeQL + config review"]
    C --> D["Integration: trusted/untrusted cert fixtures"]
    D --> E{"Authorized staging target ready?"}
    E -->|No| F["BLOCKED / TEST_SETUP_FAIL"]
    E -->|Yes| G["Direct TLS/cert checks by hostname and SNI"]
    G --> H["HTTPS/HSTS/cookie/mixed-content checks"]
    H --> I["Compare against policy and edge inventory"]
    I --> J["Triage false positives, coverage"]
    J --> K["Redact artifacts, report, release gate"]
~~~

### 19.3. Illustrative Policy Configuration

~~~yaml
# Responsibility plan, NOT a directly executable CI/ZAP file.
tls_validation:
  target:
    hostname: app.staging.example.test
    port: 443
    environment: isolated-staging
    owner: web-platform-team
  client:
    use_approved_trust_store: true
    verify_hostname: true
    use_sni: true
    intercepting_proxy_for_certificate_validation: false
  checks:
    - certificate_chain_and_name
    - not_before_and_not_after
    - approved_protocol_versions
    - strong_negotiated_cipher
    - hsts_and_https_redirect
    - secure_session_cookies
    - review_mixed_content
  exclusions:
    - external_idp_without_permission
    - partner_payment_system
    - unassigned_backend_ports
  gate:
    fail_on_confirmed_certificate_policy_violation: true
    fail_on_required_check_not_run: true
    record_partial_edge_coverage: true
    protect_tls_client_secrets: true
~~~

**A descriptive config does not enforce policy on its own.** Actual jobs must use **supported tools, official trust stores, host allowlists, runner network policies, secret managers, owner permissions, and result parsers**. OpenSSL/curl/client capabilities differ by version; log **tool versions** and setup failures.

### 19.4. Limitations of Expiration-Only Certificate Checks

A pipeline checking only **notAfter** can miss:

- A cert valid in time yet **wrong in SAN**.
- A cert matching the hostname yet having an **untrusted chain**.
- A cert deployed on one edge while another edge serves an old cert.
- A valid cert while **legacy TLS 1.0/ciphers** are still accepted.
- A valid CDN cert while **upstream fails to verify the origin**.
- Proper HTTPS yet **non-Secure cookies/mixed content** in the browser.

Conversely, a "30 days until expiry" alert is not an outage at measurement time. It is an **operational risk to track**, categorized according to the organization's thresholds and renewal schedule.

## 20. Reporting TLS Findings and Protecting Sensitive Data

### 20.1. Evidence Template

| Field | Required Content |
| --- | --- |
| **Test ID** | TLS-CERT-001, TLS-VERSION-002… |
| **Scope** | Assigned hostname/SNI/port/IP, environment |
| **Client** | OpenSSL/curl/browser version, TLS backend, trust store |
| **Connection** | Direct or proxy, IPv4/IPv6, measurement timestamp |
| **Certificate** | Subject, SAN, issuer, public serial/fingerprint, validity |
| **Trust chain** | Intermediates and client verification outcome |
| **Protocol** | TLS version, negotiated cipher, and ALPN |
| **HTTP** | In-scope redirect/HSTS/Secure cookies/mixed content |
| **Expected policy** | Organization/client criteria and owner source |
| **Observed** | Actual result and reproducible error |
| **Limitations** | Untested edges, hops, trust stores, or protocols |
| **Triage** | Confirmed, FP, needs verification, setup failure |
| **Remediation** | Owner, changes, regression, and retest schedule |

### 20.2. Redaction

Public certificate data is usually non-secret, whereas **private keys, PKCS#12 passwords, CA signing keys, mTLS client private keys, Authorization headers, cookies, and user request bodies** must be protected.

When submitting reports:

- Do not attach **keys/keystores containing secrets**.
- Do not include verbose logs containing unredacted **Authorization** headers or session tokens.
- Share **public cert chains/fingerprints** only with proper justification and permission.
- Do not expose internal IP structures or network paths beyond the report's authorized audience.
- Record **direct/proxy path** and **client trust policy** so maintainers understand the findings.

### 20.3. Example Report with Calibrated Conclusions

~~~text
Observed:
  Host app.staging.example.test:443, matching SNI.
  Lab OpenSSL client verified matching leaf SAN and valid chain.
  TLS 1.3 handshake succeeded, ALPN h2.

Verified:
  Measured endpoint supports TLS 1.3 and presents a valid cert
  for the hostname under the tested client trust store.

Not verified:
  Did not test all IPv4/IPv6 edges, legacy TLS rejection,
  revocation behavior across all clients, or upstream TLS.

Conclusion:
  PASS for the executed measurement; PARTIAL_COVERAGE
  for the system as a whole.
~~~

This statement is far more accurate than "the entire application achieves secure TLS" based on a single successful handshake.

## 21. Lab Exercise on a Sample Application

### 21.1. Scenario

The team owns a hypothetical system:

~~~text
app.staging.example.test:443
  -> staging ingress
  -> web app /health/ready

api.staging.example.test:443
  -> staging API gateway
  -> lab orders API

origin backend:
  managed by platform owner; out of scope in this lab.
~~~

Both hostnames are **illustrative names only**. If the lab grants only one hostname, **do not test the other host**. Illustrative certificates are issued by a test CA, and the runner has an owner-configured trust store compliant with policy.

### 21.2. Steps

**Step 1 — Record scope.** Identify host, port, SNI, environment, owner, allowed IP/address family, stop conditions, and maximum handshakes.

**Step 2 — Direct cert check.** Use OpenSSL **-servername**, **-verify_hostname**, **-verify_return_error** to inspect leaf/chain/verification. Record SAN, validity, issuer, trust policy; never save private keys.

**Step 3 — Version checks.** Test TLS 1.3 and TLS 1.2 (if required); explain why one handshake does not prove the full cipher list. If testing legacy rejection, do so only when tool and scope allow.

**Step 4 — Redirect check.** For an owner-approved test HTTP route, read status/Location without automatically following to other hosts. Record proper HTTPS redirect and ensure no sensitive data precedes the redirect.

**Step 5 — Inspect headers.** Observe HSTS, Set-Cookie, and Secure/HttpOnly/SameSite attributes; do not capture or distribute real cookies.

**Step 6 — Browser inspection.** Check mixed content in Network/Console; if using ZAP, distinguish the ZAP-generated certificate from the origin certificate.

**Step 7 — Source inspection.** Use stack-appropriate Semgrep/CodeQL to find **verify=False, trust-all, no-op hostname verifier, insecure TLS configuration**. Trace deployment profiles to distinguish test code from live code.

**Step 8 — Architectural review.** Map Browser → CDN/Ingress → App → Backend. Mark directly tested hops, hops requiring platform owner confirmation, and stay within access boundaries.

**Step 9 — Triage.** Pick a simulated error: runner lacks the lab CA and reports untrusted cert. Build a control with the proper trust store and explain when it is **test setup fail** versus a server defect.

**Step 10 — Regression and CI.** Write checks for the authorized hostname list, expiry alerts, TLS version/hostname, and HSTS. Never pass when required verification fails or the tool does not run.

### 21.3. Sample Acceptance Table

| Item | Required Evidence |
| --- | --- |
| Scope | Host/SNI/port, owner, environment |
| Connection state | Direct or proxy, client/version |
| Certificate identity | SAN, issuer, chain, validity |
| TLS protocol | Version/cipher/ALPN from a concrete handshake |
| HTTP security | Redirect, HSTS, Secure cookies, mixed content |
| Proxy awareness | Explanation that ZAP-generated cert is not the origin |
| Backend hops | Tested or out-of-scope per authorization |
| SAST | Rules/findings, source and runtime config |
| Triage | CA/hostname controls, TP/FP/setup failure |
| CI gate | Clear PASS/FAIL/PARTIAL, no skipped verification |
| Safety | No unauthorized host scans, no leaked credentials/keys |

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "HTTPS and the padlock mean the whole system is securely encrypted." | It reflects only one connection under the client's trust policy; other hops remain. |
| "An unexpired certificate is valid." | SAN, chain, trust, EKU, policy, and other statuses also apply. |
| "Having the site name in CN is enough." | Modern clients match hostnames primarily via SAN. |
| "Connecting by IP is the same as connecting by hostname." | SNI and IP SAN/name matching behave differently. |
| "A padlock in a browser via ZAP means the origin cert is right." | The browser may trust ZAP's CA rather than measuring the origin directly. |
| "s_client connecting successfully means hostname verification passed." | You must supply hostname/trust verification options and inspect the verify result. |
| "One TLS 1.3 handshake proves TLS 1.0 is disabled." | A negative test with a capable client is required. |
| "Using curl -k solves the cert error." | -k disables verification, hiding configuration errors. |
| "Installing any root CA to make tests pass is fine." | Trust only CAs authorized by the owner/trust governance process. |
| "HSTS is a TLS certificate." | HSTS is a browser policy, not certificate issuance or validation. |
| "Secure cookies handle all CSRF/XSS." | Cookie flags are only one distinct layer of protection. |
| "TLS 1.3 implies HTTP/2." | TLS version and ALPN/HTTP protocol are separate concepts. |
| "Encryption from browser to CDN means encryption to the database." | TLS termination and re-encryption occur hop by hop. |
| "mTLS proves every request is authorized." | Client identity does not replace object/action authorization. |
| "A clean ZAP scan means TLS/certs are fully tested." | ZAP does not replace direct cert validation and multi-hop inventories. |
| "SAST reporting no verify=False means all clients are secure." | Custom wrappers, configs, and runtime scopes may be missed. |

## 23. Self-Assessment Questions

**Question 1.** Why does permission to scan **app.staging.example.test** not automatically allow scanning every host on the same CDN or domain?

**Question 2.** What roles do SAN and Common Name (CN) play when a client verifies a hostname?

**Question 3.** Why should **openssl s_client** include both **-servername** and **-verify_hostname**?

**Question 4.** A certificate is unexpired, yet the chain omits an intermediate. Can we say all clients trust it?

**Question 5.** If a connection successfully negotiates TLS 1.3, is it proven that TLS 1.0/1.1 are disabled?

**Question 6.** In a browser configured to proxy through ZAP, whose certificate does the browser typically see? Can it serve as sole evidence for the origin?

**Question 7.** How do HTTPS redirect and HSTS differ?

**Question 8.** A cookie has Secure, HttpOnly, and SameSite. Can we skip checking session, authorization, or CSRF?

**Question 9.** Why is **verify=False** in an HTTP client an issue even if the connection remains encrypted?

**Question 10.** When a CDN has valid TLS, what needs to be verified regarding CDN → origin?

**Question 11.** Does mTLS replace authorization on API objects/tenants?

**Question 12.** A runner reports certificate untrusted, while another browser succeeds. What causes must be ruled out before calling it a server defect?

**Question 13.** Why should you not lower OpenSSL's policy on a shared machine merely to test legacy TLS versions?

**Question 14.** A scanner lacking TLS 1.0 support reports a connection failure when testing TLS 1.0. Is that sufficient to conclude the server disabled TLS 1.0?

**Question 15.** Does the **absence of OCSP stapling** in a single handshake prove all clients ignore revocation?

**Question 16.** After renewing a certificate, why must you also check **SNI/edge rollout** rather than just inspecting the issued cert file?

**Question 17.** SAST finds a **NoopHostnameVerifier** in test code. Is it definitely a production defect?

**Question 18.** A CI job fails to run TLS checks due to a missing test CA yet reports "zero findings". What is the correct status?

### Answer Key

1. Authorization is scoped by hostname, port, and owner, not by shared IP addresses or infrastructure providers.
2. SAN holds the verified DNS/IP identities; CN should not be used in place of SAN in modern client policies.
3. **-servername** sends SNI so the server picks the right vhost/cert; **-verify_hostname** enforces validation of the target name.
4. No. Clients and trust stores build chains differently; testing must cover the supported client matrix.
5. Not yet. Rejection of legacy protocols must be tested using a tool capable of offering those versions.
6. Likely a ZAP-generated certificate for TLS to the proxy; the origin must be measured directly.
7. Redirect is an HTTP response redirecting requests, whereas HSTS is a policy telling browsers to remember to use HTTPS for the host.
8. No. They each cover specific protections and do not replace server-side authentication/authorization or CSRF controls where needed.
9. It skips server identity verification, leaving the client vulnerable to accepting untrusted endpoints despite encrypting traffic to that endpoint.
10. Whether TLS is enabled, whether the origin cert is verified, and whether SNI/hostname and trust stores match; inspect per authorization/hop.
11. No. mTLS authenticates the client/workload, while the API must still enforce action/object/tenant permissions.
12. Different SNI/IP, TLS interception proxy, trust store/CA, missing chain, clock skew, and client backend algorithm policies.
13. Lowering policy can affect other connections and leave insecure configurations behind; use an approved isolated test harness.
14. Not yet. The failure may lie in the client; verify that the client genuinely supports the legacy version and sends the handshake.
15. No. Revocation behavior depends on client/policy, OCSP/CRL, and related mechanisms.
16. The new cert must be deployed to the right place, vhost/SNI, all nodes/edges, and chain; a new file on disk does not prove live endpoints updated.
17. Not automatically. Inspect code paths, builds/profiles, and whether it can execute in production.
18. **TEST_SETUP_FAIL/BLOCKED** or **PARTIAL_COVERAGE**, never PASS.

**Key takeaway:** TLS and certificate inspection must adhere strictly to the **assigned application scope** and progress from **hostname/SNI/port → live TLS connection → cert SAN/chain/trust/expiry → version/cipher/ALPN → HTTPS/HSTS/cookies/mixed content → each authorized reverse proxy/backend hop**. **ZAP** helps observe web behavior, but TLS interception can cause browsers to see proxy certificates; use **direct OpenSSL/curl** when verifying the origin. **Semgrep/CodeQL** help detect code disabling certificate/hostname verification; **CI/CD** must accurately report scope, tool capabilities, setup errors, verified findings, and untested hops.
