# HTTPS Transport Protection and Practical Security Boundaries

## Learning Objectives

After this lesson, you will be able to:

1. Explain that **HTTPS is HTTP transmitted over a connection protected by TLS** and clearly distinguish HTTP semantics from transport-layer security.
2. Describe the three key properties when using HTTPS properly: **confidentiality**, **integrity**, and **server identity authentication**.
3. Trace the journey URL → DNS → connection → TLS handshake → HTTP request/response to identify **which data is encrypted** and **which metadata may still be exposed**.
4. Understand X.509 certificates, certificate chains, trusted CAs, hostnames in SAN, expiration checks, and the consequences of disabling certificate/hostname verification.
5. Explain the boundaries of TLS in the presence of **CDNs, load balancers, API gateways, reverse proxies, service meshes, TLS termination, and intermediary proxies**.
6. Distinguish HTTPS from **authentication, authorization, XSS/CSRF/injection protection, phishing prevention, and encryption at rest**.
7. Properly use HSTS, `Secure`/`HttpOnly`/`SameSite` cookies, redirects, mixed content controls, and policies for handling sensitive data in URLs.
8. Understand why HTTP/2, HTTP/3, TLS 1.3, session resumption, and 0-RTT **do not eliminate** the need to evaluate replay/idempotency.
9. Practice using Java `HttpClient` and HTTPS inspection tools **without disabling certificate verification**.
10. Build a threat model and test suite proving **each hop** in an architecture has appropriate protection policies.

This lesson belongs to the **HTTP Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module helps you understand the HTTP request–response lifecycle through URLs, methods, status codes, headers, bodies, protocol versions, and connections; from there, you analyze caching, redirects, content negotiation, and transport errors semantically. Within this scope, HTTPS must be viewed accurately: it protects the **communication connection** between two TLS endpoints, and does not automatically guarantee that every component processing the data is trustworthy or that every business operation is safe.

> **Core Principle:** HTTPS is an essential foundation for secure HTTP communication, but **"having the HTTPS padlock" does not mean "everything is secure."** Always identify **who is terminating TLS**, **where data exists in plaintext**, **which party is authenticated**, and **what layers of protection beyond TLS are still missing**.

---

## 1. The Problem: What Can Be Read on a Plain HTTP Connection?

Suppose an application sends login data over HTTP without TLS:

```http
POST /sessions HTTP/1.1
Host: api.example.test
Content-Type: application/json
Accept: application/json

{"username":"learner@example.test","password":"example-password"}
```

This is an HTTP/1.1 format example; **do not use real passwords**. If communication actually goes over cleartext HTTP, an actor observing the wire at an appropriate vantage point can read or tamper with:

- The `POST` method and the `/sessions` path.
- `Content-Type`, `Cookie`, or `Authorization` headers if present.
- The request body containing the username/password.
- The response status and returned body.
- Content modified between client and server if the attacker controls the network path.

Not every device on the Internet sees every byte of your HTTP traffic; observability depends on network topology. However, **cleartext HTTP provides no transport-layer encryption or server authentication mechanism**.

### An Attack Can Also Target Integrity

Not only can an attacker read information, an attacker in an appropriate position can attempt to:

```text
Client sends:
POST /transfer
{"to":"account-A","amount":1000}

Attacker modifies on the cleartext HTTP hop:
{"to":"account-B","amount":1000}
```

A server receiving the modified body may not know that the content has been tampered with **if there is no additional protection mechanism**.

HTTPS/TLS is designed to prevent eavesdropping and unauthorized modification of **the HTTP bytes protected on the TLS hop**. However, you must understand its boundaries.

## 2. What Is HTTPS?

**HTTPS** is the use of the HTTP protocol over a communication channel protected by **Transport Layer Security (TLS)**.

A URL:

```text
https://api.example.test:443/lessons/42?lang=vi
```

has the following components:

| Component | Value | Meaning |
| --- | --- | --- |
| Scheme | `https` | Requests HTTPS communication |
| Host | `api.example.test` | Target identity to authenticate by host |
| Port | `443` | Typical default port for HTTPS |
| Path | `/lessons/42` | HTTP resource identifier |
| Query | `lang=vi` | HTTP query parameter |

Port 443 is the **default**, not a mandatory requirement: `https://api.example.test:8443/...` is still an HTTPS URL if the server deploys TLS on that port.

### HTTPS Is Not "A Special HTTP Method"

`GET`, `POST`, `PUT`, `DELETE`, `PATCH`, `HEAD`, `OPTIONS`, status codes `200`/`404`/`503`, headers such as `Content-Type`, `Accept`, `Cache-Control`, and bodies all retain their **HTTP semantics**.

HTTPS adds transport protection; it does not change the meaning of methods:

```http
POST /orders HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"sku":"BOOK-42","quantity":1}
```

Sending this request over HTTPS **does not automatically make `POST` idempotent**. If the client sends it twice, the server may still create two orders if the API lacks deduplication.

## 3. Three Core Properties of TLS When Configured and Verified Properly

| Property | What does TLS support? | Limitations to remember |
| --- | --- | --- |
| **Confidentiality** | Outsiders without the appropriate keys cannot easily read encrypted HTTP payloads | TLS endpoints can still read them; network metadata may still leak |
| **Integrity** | Detects unauthorized modification of protected data on the connection | Does not prevent a legitimate application or endpoint from modifying data itself |
| **Peer authentication** | Typically the client authenticates the **server** via certificate/hostname | Does not automatically authenticate the **user**; mTLS can authenticate the client at the TLS layer |

### The Phrase "When Configured Properly" Is Crucial

If an application:

- Disables certificate verification.
- Accepts any hostname.
- Mistakenly trusts a malicious CA.
- Has an unwanted root certificate installed.
- Connects through a TLS-terminating proxy unknowingly.

then the conditions of peer authentication can change significantly.

**Encryption without proper peer authentication is still vulnerable to man-in-the-middle attacks:** the client can establish a securely encrypted TLS channel... with an **impersonating server**.

## 4. HTTPS Protects the Connection, Not End-to-End Application Data by Default

A minimal diagram:

```mermaid
flowchart LR
    C[Client] -- "HTTPS/TLS" --> S[Origin server]
```

If the client directly establishes TLS with the intended origin server, HTTP bytes are protected between **those two TLS endpoints**.

However, many real systems include proxies:

```mermaid
flowchart LR
    C[Client] -- "TLS A" --> E[CDN or gateway]
    E -- "TLS B or internal HTTP" --> O[Origin]
    O --> D[(Database)]
```

At the gateway, **TLS A has terminated**. The gateway can read the plaintext URL path, headers, and body in order to:

- Route the request.
- Validate tokens.
- Apply rate limiting.
- Write logs.
- Cache responses.
- Transform headers.
- Forward the request to the origin.

If the hop from the gateway to the origin is cleartext HTTP, **that hop is not protected by TLS A**. If TLS B is used, it is **a new TLS connection**, with its own peer authentication and trust boundary.

> **Do not conclude "The client sees HTTPS, so data is always encrypted all the way to the database."** You must describe **each hop** and where plaintext processing occurs.

## 5. The Journey of an HTTPS Request

Example:

```text
https://api.example.test/lessons/42?lang=vi
```

A typical journey includes:

1. The client parses the URL into scheme `https`, host, port, path, and query.
2. The client determines the destination address: usually via DNS, though possibly from cache, proxy configuration, or another resolution mechanism.
3. Establishes the appropriate connection: TCP/TLS for HTTPS commonly used with HTTP/1.1 or HTTP/2, or QUIC with TLS 1.3 for HTTP/3.
4. Performs the TLS handshake: negotiates parameters, authenticates the peer per policy, and establishes session keys.
5. Negotiates the application protocol via ALPN if applicable, such as `http/1.1`, `h2`, or `h3`.
6. Sends the protected HTTP request over the connection.
7. The server/terminating proxy decrypts at the TLS endpoint and processes HTTP.
8. The HTTP response is protected when transmitted back over the TLS hop.
9. The client verifies the TLS data, decrypts, and processes the response according to HTTP semantics.

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant R as DNS resolver
    participant S as TLS endpoint
    C->>R: Lookup api.example.test
    R-->>C: Destination address
    C->>S: Establish transport
    C->>S: TLS ClientHello and handshake
    S-->>C: Certificate/handshake per protocol
    Note over C,S: Peer authentication and session key establishment
    C->>S: TLS-protected HTTP GET
    S-->>C: TLS-protected HTTP 200 and JSON
```

### Not All Steps Are Identical Across All Versions

- HTTP/1.1 and HTTP/2 typically use HTTPS over TCP/TLS.
- HTTP/3 runs over QUIC and integrates TLS 1.3 according to QUIC's mechanism; it is not simply "TCP then TLS then HTTP/3."
- Connections can be reused, resumption can shorten handshakes, and proxies can alter the number of hops.

The diagram illustrates only the **conceptual flow**, not a complete packet capture of TLS 1.3.

## 6. What Does the TLS Handshake Achieve?

The TLS handshake allows both endpoints to agree on:

- Supported TLS version and cipher suites.
- Session keys to protect data.
- Server authentication via certificate and trust policy.
- Protocol parameters, potentially including ALPN.
- Resumption/early data mechanisms when supported.

### The Focus Is Not "Sending a Secret Key Over the Internet"

In modern TLS, the two sides can perform key exchange with forward secrecy properties, deriving shared secrets/traffic secrets **without sending a plaintext session key** over the network.

TLS 1.3 has a different handshake design from TLS 1.2; you should not use the historical "RSA encrypts the session key" diagram to explain all modern HTTPS.

### TLS Records Protect Application Data

After the handshake, HTTP messages travel through authenticated encryption mechanisms of TLS or QUIC. An outside observer cannot simply inspect packets to directly read:

```http
Authorization: Bearer ...
Cookie: session=...
Content-Type: application/json

{"secret":"..."}
```

However, **lengths, transmission timing, and certain network-layer metadata** may still be exposed.

## 7. Server Certificates and the Chain of Trust

When a client connects to:

```text
https://api.example.test
```

it needs to verify that the server exchanging TLS keys actually has authority to represent that hostname according to **the client's trust model**.

A typical certificate chain:

```text
Trust anchor / Root CA trusted by the client
        |
        v
Intermediate CA
        |
        v
Leaf/server certificate for api.example.test
```

The client checks factors such as:

- The certificate chain verifies up to an authorized trust anchor.
- Signatures and algorithms conform to policy.
- The server certificate is currently within its validity period.
- The certificate has appropriate purposes/constraints.
- The requested host identity matches the name information in the certificate.
- Revocation status/platform policy checks if applied.

**Just because a server sends "a certificate" does not mean the client must trust it.** Trust stems from the trust store and proper validation of the chain and host.

### Where Do Trusted CAs Reside?

Depending on the platform, an application may use:

- The operating system trust store.
- The runtime trust store (e.g., Java).
- An application- or organization-specific trust store.
- Controlled private certificates/CAs installed explicitly.

This explains why an endpoint might be trusted by a browser while an older Java runtime or differently configured container reports a certificate path error.

## 8. Hostname Verification: A Valid CA Is Not Enough

For example, the client wants:

```text
https://api.example.test
```

But the server returns a certificate containing only the name:

```text
www.other.example.test
```

Even if the certificate is signed by a trusted CA, **the hostname does not match** the target the client intends to connect to. A compliant client must reject it according to host validation policy.

In modern practice, the list of valid hostnames/IPs is expressed via the **Subject Alternative Name (SAN)** extension. Do not rely on an arbitrary Common Name as a guarantee of compatibility with modern clients.

### Common Errors

| Situation | Meaning | Proper Resolution |
| --- | --- | --- |
| Expired certificate | Validity period not met | Renew/deploy a valid certificate |
| Hostname mismatch | Possibly connected to wrong host or misconfigured | Fix endpoint/SAN/routing |
| Untrusted CA | No authorized trust path | Configure valid trust store/CA |
| Missing intermediate | Server did not send full chain for client path building | Fix chain configuration |
| Different server name due to CDN/proxy | TLS endpoint does not match expected identity | Check host, SNI, and certificate |
| Incorrect client clock | Validity check may fail | Fix system clock |
| Modified trust store | Trust model was altered | Investigate administration/security |

### Do Not "Quick-Fix" by Trusting Everything

An anti-pattern:

```java
// DANGEROUS PSEUDOCODE — DO NOT USE.
// trustAllCertificates();
// disableHostnameVerification();
// sendSensitiveRequest();
```

Disabling validation can strip HTTPS of its ability to distinguish a real server from an impersonator. A connection may still appear to use TLS, but **identity authentication is no longer guaranteed**.

The right solution is issuing an appropriate certificate, configuring a trusted private CA, or fixing DNS/host/trust store via a secure process.

## 9. TLS 1.2, TLS 1.3, and Configuration Policy

In the modern ecosystem, TLS 1.3 is generally the preferred choice; TLS 1.2 is maintained in many places when configured with appropriate secure cipher suites. Legacy SSL/TLS versions have known vulnerabilities and should not be used for modern production connections.

### Key Concepts to Know

- **TLS version:** security protocol version.
- **Cipher suite:** selection of encryption and authentication algorithms per the version's semantics.
- **Key exchange:** process of establishing keys for the connection.
- **Forward secrecy:** property that limits the impact if a long-term key is compromised in the future, depending on the handshake.
- **Session resumption:** reusing prior security state to reduce the cost of new connections.

**Do not automatically infer that "TLS 1.3" means the application cannot be attacked.** TLS protects the connection; authorization configuration, input validation, server-side code execution, and stored data remain separate boundaries.

### Do Not Hardcode Legacy Ciphers for "Compatibility"

In real products, use platform-supported TLS configurations, keep runtimes/OS/proxies updated, and verify against organizational security policy requirements. Do not alter configuration just to let an old client connect by enabling obsolete protocols without risk assessment.

## 10. Which Parts of an HTTP Message Does HTTPS Protect?

Here is an HTTP/1.1 request **in decrypted form at the endpoint**:

```http
POST /profiles/42?mode=update HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
Cookie: session=<redacted>
Content-Type: application/json
Accept: application/json

{"displayName":"Minh"}
```

When the request travels properly over TLS, **the request line or HTTP/2/3 pseudo-headers, HTTP headers, and content body** are all **application data protected** on the connection.

| Data | Protected by TLS on an HTTPS hop? | Notes |
| --- | --- | --- |
| HTTP method (`POST`) | Yes, within the HTTP message | Endpoint/proxy can read it after decryption |
| HTTP path (`/profiles/42`) | Yes | Can still appear in server logs |
| Query (`mode=update`) | Yes | Can leak via history, logs, Referer, analytics |
| `Authorization` | Yes while transmitted in TLS | Endpoint can still log or leak the token |
| `Cookie` | Yes while transmitted in TLS | Cookies need appropriate Secure/HttpOnly/SameSite policies |
| `Content-Type`/`Accept` | Yes | Proxies can read/modify after termination |
| Request body | Yes | Server and CDN/gateway TLS endpoints see plaintext |
| Response status/headers/body | Yes | Caches and legitimate endpoints can see them |
| Destination IP and port | **Not completely hidden by TLS** | Needed to route packets |
| Plain DNS lookup | **Not automatically encrypted by HTTPS** | Depends on separate DNS transport |
| Domain name in TLS SNI | Can be exposed without ECH | Cannot claim it is always hidden |
| Traffic timing/size | Partially observable | Traffic analysis can still occur |

**"Protected" here means the data is inside the TLS channel**, not that it never exists in plaintext in memory, cache, telemetry, or storage.

## 11. URL Path and Query Are Encrypted in Transit — But Can Leak Elsewhere

A common misconception:

> "HTTPS does not encrypt the URL part after the domain name."

On a standard HTTPS request, **the path and query belong to the HTTP message protected within TLS**. An outside observer inspecting only TLS packets **cannot directly read** `/search?q=secret` from the HTTP payload alone.

However, the query is still an **inappropriate place for secrets**.

### Why Not Put Tokens/Passwords in the Query?

Example to avoid:

```text
https://api.example.test/reset-password?token=SECRET-TOKEN
```

This URL can appear in:

- Browser history.
- Reverse proxy, server, and API gateway logs.
- Analytics/monitoring tools.
- Bookmarks or screenshots.
- Certain `Referer` contexts during navigation depending on referrer policy.
- Support/debug ticket systems if the user copies the URL.

### Better Practices

- Pass credentials using appropriate authentication mechanisms.
- Do not put passwords/API keys in the query.
- Use **short-lived, single-use** password reset tokens, minimize scope, and avoid logging them.
- Apply an appropriate `Referrer-Policy` for sensitive pages.
- Redact query secrets and sensitive headers in logging.

**HTTPS does not erase a sensitive URL from all systems that have processed that URL.**

## 12. IP, DNS, and Domain Name: Which Metadata Remains Visible?

When accessing:

```text
https://video.example.test/watch/123
```

a network observer can see:

- Destination IP.
- Port and transport protocol (TCP/UDP).
- Timing, packet counts, sizes, and transfer volume.
- Certain unprotected handshake information.
- DNS queries if the client uses standard cleartext DNS.
- The hostname in SNI if not protected by ECH.

### What Is SNI?

**Server Name Indication (SNI)** helps the client indicate which server name it wants to connect to when multiple hosts share an IP/TLS endpoint. In TLS deployments without **Encrypted ClientHello (ECH)**, the name in SNI is often observable.

### ECH Does Not Mean All Metadata Disappears

ECH is designed to protect part of the ClientHello, especially the inner server name, when both client and infrastructure support proper deployment. However:

- Not all clients/servers/networks support ECH.
- Destination IP, timing, and traffic size remain observable.
- DNS can leak if a protected DNS transport is not used.
- The proxy/final endpoint still knows the destination it serves.

### HTTPS Does Not Automatically Turn DNS into DoH

DNS over HTTPS (DoH) or DNS over TLS (DoT) are mechanisms that protect **DNS queries**, distinct from HTTPS used to load pages/APIs. An application can access HTTPS while still resolving DNS in the traditional way.

Do not promise users "HTTPS hides every site you visit" without evaluating **DNS, SNI/ECH, IP, and traffic analysis**.

## 13. Public Wi-Fi and Man-in-the-Middle

On an untrusted Wi-Fi network, an attacker may attempt to:

- Observe traffic.
- Redirect DNS.
- Create a fake captive portal.
- Inject fake HTTP responses on cleartext connections.
- Route the client to an impersonating server.

With properly authenticated HTTPS, an attacker **cannot simply modify the HTTP body inside the TLS channel without the client detecting it**.

### However, an Attacker Can Still Disrupt the Connection

TLS does not prevent:

- Dropping packets or terminating connections.
- Slowing down the network and increasing latency.
- Using DNS poisoning to point to a wrong IP; TLS hostname verification must then help the client reject the connection if the certificate is invalid.
- Tricking the user into visiting a **different** domain that has a valid certificate for that fake domain itself.

### Comparing Three Scenarios

| Scenario | How does TLS help? | What else is needed? |
| --- | --- | --- |
| Attacker reads packets on Wi-Fi | Protects HTTP content from eavesdropping | Protect endpoints and metadata |
| DNS points real hostname to fake server | Hostname/certificate validation detects server lacking a valid certificate | Do not disable validation; protect DNS |
| Phishing link leads to `login-company.example.fake` | TLS only proves the site has a certificate for that fake domain | Domain verification, anti-phishing, user education |

**The HTTPS padlock does not prove a website is legitimate or trustworthy.** A phishing site can also hold a valid TLS certificate for the attacker's domain.

## 14. TLS Termination: Where Does "HTTPS in the Browser" End?

A common architecture:

```mermaid
flowchart LR
    U[User Browser] -- "HTTPS, TLS #1" --> C[CDN]
    C -- "HTTPS, TLS #2" --> G[API Gateway]
    G -- "HTTP or HTTPS #3" --> A[Application]
    A --> DB[(Database)]
```

Each arrow is a **trust boundary** that must be evaluated.

### At the CDN

The CDN can:

- Decrypt the request and authenticate the client connection.
- Read paths, headers, and bodies.
- Return responses from cache if policy allows.
- Apply WAF/rate limiting.
- Establish a new connection to the origin.

### At the Gateway

The gateway can:

- Validate API keys.
- Pass tokens to services.
- Add request IDs.
- Write access logs.
- Forward or transform requests.

### At the Application

The application can:

- Parse JSON.
- Read personal data.
- Call databases.
- Write to logs or queues.

**TLS protects each hop only when that hop uses TLS**, and does not protect data once decrypted by a trusted endpoint. When handling sensitive data, a **security review of all parties authorized to decrypt** is also required.

## 15. "End-to-End Encrypted" and "HTTPS" Are Not Synonymous

**Transport encryption** with HTTPS protects information between two TLS endpoints.

Application **End-to-End Encryption (E2EE)** typically refers to content encrypted in such a way that **intermediary transport servers do not hold the keys to read the content**; keys may be held only by the application endpoints.

| Model | Who can read the data? |
| --- | --- |
| Direct HTTPS browser → origin | Browser and origin TLS endpoint, plus authorized application components on the origin side |
| HTTPS browser → CDN → origin | The CDN TLS endpoint can read content; origin can read it if received in plaintext |
| TLS between all services | Each service acting as a TLS endpoint can still read the data it receives |
| True application-layer E2EE | Only the application endpoints holding decryption keys, per E2EE design |

### Re-encrypting Across Hops Does Not Create E2EE

```text
Browser --TLS--> Gateway --TLS--> Service
```

The gateway sees plaintext between the two connections; that is **hop-by-hop transport encryption**, not content E2EE across the gateway.

Do not describe a system as E2EE if the backend must read all user content to process it without a dedicated application-level encryption mechanism.

## 16. Reverse Proxies and Connections to the Origin

A deployment may be described as:

```text
Public Internet:
Client --HTTPS--> Reverse Proxy

Private network:
Reverse Proxy --HTTP--> Application
```

This pattern has been common for centralized TLS termination. However:

- Internal HTTP can be read/modified if an adversary has a foothold on the network/host/container.
- A private network does not automatically mean every participant is trustworthy.
- Logging and service discovery can introduce additional risk points.
- If regulations or the threat model require internal encryption, **TLS/mTLS is needed for that hop**.

### An Option for Hop-by-Hop Protection

```text
Client --HTTPS--> Gateway --TLS/mTLS--> Application
```

Here there are **two separate TLS sessions**. The gateway still decrypts the request to forward it, but the gateway → app hop has transport protection and can have peer authentication.

### When Is Inter-Service TLS Needed?

Consider:

- Is the network multi-tenant, cross-zone, or cross-datacenter?
- Are there untrusted components on the same network?
- How sensitive is the data?
- Are there compliance/zero-trust requirements?
- Are service identity, certificate rotation, and trust distribution sufficient?
- Is there a properly managed service mesh providing mTLS?

Do not apply a blanket rule like "internal HTTP is always safe" or "internal TLS solves every risk."

## 17. CONNECT Proxies and TLS-Intercepting Proxies Differ

When a client needs to go through an HTTP proxy to reach an HTTPS server, there are typically two distinct behaviors.

### Tunneling Proxy

```text
Client -- CONNECT tunnel via proxy --> Origin TLS endpoint
          \________________________/
             Proxy forwards bytes
```

In a standard tunnel model, the proxy forwards TLS bytes; **the TLS handshake and HTTP payload decryption occur between the client and origin**, not at the proxy.

### TLS-Interception Proxy

A managed proxy can terminate TLS from the client and open a separate TLS connection to the origin, provided the client trusts the proxy's certificate/CA:

```text
Client --TLS 1--> Inspection Proxy --TLS 2--> Origin
```

In this case, the proxy can read plaintext HTTP. This may be a legitimate policy in a managed environment, but it **changes the trust boundary and privacy model**.

### Inspect Instead of Guessing

- Who issued the server certificate that the client sees?
- Is an organizational root CA installed on the machine?
- Is the proxy tunneling or terminating?
- Is mTLS/authorization required to enter the system?
- What data is logged at the proxy?
- Is the client using a trust store aligned with policy?

**Not every proxy can read the HTTPS body.** You must distinguish tunneling from TLS interception.

## 18. mTLS: Authenticating Both Sides at the TLS Layer

Standard HTTPS is typically:

```text
Client authenticates server via certificate.
Server authenticates user via token, cookie, or application mechanism.
```

With **mutual TLS (mTLS)**:

```text
Client authenticates server certificate.
Server requests and authenticates client certificate.
```

mTLS is commonly used between:

- Internal services in a system.
- Service meshes.
- Enterprise devices with machine identities.
- B2B APIs with certificate governance.

### What Does mTLS Help With?

- Authenticates the **client workload/device** identity on a TLS hop.
- Reduces reliance on connections without peer authentication.
- Can support authorization policies based on service identity.

### What Does mTLS Not Solve on Its Own?

- Does not replace user/business-operation authorization.
- Does not stop a compromised service from using its own valid certificate.
- Does not inherently prevent XSS, SQL injection, or CSRF.
- Does not guarantee a payload won't be modified by a legitimate TLS endpoint.
- Does not guarantee keys/certificates are properly managed, rotated, and revoked.

**mTLS is peer authentication within a transport boundary**, not proof that every call from that peer is authorized to perform every business operation.

## 19. HTTPS Differs from Authentication and Authorization

Three independent questions:

| Question | Typical Mechanism |
| --- | --- |
| Is the channel to the server protected/authenticated? | HTTPS/TLS |
| Who is the user or calling service? | Session cookie, OAuth 2.0 token, OIDC, mTLS identity |
| Is that principal allowed to act on this resource? | Authorization policy, ownership/tenant checks |

### An Example

```http
GET /users/42/private-record HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted>
```

The request travels over HTTPS properly, but if the API does not check the token's permissions against user `42`, user `A` can access user `B`'s data.

**HTTPS does not block Broken Object Level Authorization (BOLA/IDOR)** if the application accepts an unauthorized request.

### Do Not Trust "Connected via HTTPS" Alone

A public HTTPS endpoint must still:

1. Authenticate when the resource requires it.
2. Authorize per resource/tenant.
3. Validate input.
4. Enforce request/rate limits.
5. Avoid leaking information via error bodies.
6. Write appropriate audit logs for sensitive operations.

## 20. The `Authorization` Header Is Encrypted in Transit, But Needs Full-Lifecycle Protection

A request:

```http
GET /account HTTP/1.1
Host: api.example.test
Authorization: Bearer <redacted-token>
```

Over proper HTTPS, the header is protected on the TLS hop. However, the token can leak if:

- Raw HTTP headers are logged at the gateway or app.
- It is copied into a URL/query.
- It is written into a crash dump.
- It is stored in an insecure client location.
- It is read by malicious JavaScript if stored where scripts can access it.
- It is forwarded to an untrusted host via redirect.
- It is stolen from a compromised endpoint.

### An Implementation Principle

**Transport protection + secret handling + token scope + expiration + authorization** must go together. TLS only addresses communication risks on the protected hop.

### Do Not Send Bearer Tokens Over HTTP

If a token is transmitted in cleartext, an eavesdropper in an appropriate position can hijack privileges. API clients should **fail closed** on `http://` URLs when sending credentials and sensitive data.

## 21. Cookies: `Secure`, `HttpOnly`, and `SameSite` Address Different Risks

A response can set a session cookie:

```http
HTTP/1.1 200 OK
Set-Cookie: session=<opaque>; Path=/; Secure; HttpOnly; SameSite=Lax
Content-Type: application/json

{"signedIn":true}
```

| Attribute | Primary Purpose | Does Not Mean |
| --- | --- | --- |
| `Secure` | Browser only sends cookie over secure transport per browser rules | Does not guarantee all JavaScript on the page is benign |
| `HttpOnly` | Restricts JavaScript from reading the cookie via APIs like `document.cookie` | Does not stop malicious scripts from sending requests with the cookie |
| `SameSite` | Controls cookie sending across same-site/cross-site contexts | Does not replace full CSRF defense |
| `Path`/`Domain` | Limits cookie scope | Not user/resource-level authorization |
| `Max-Age`/`Expires` | Controls cookie lifetime | Does not encrypt the cookie |

### How Does HTTPS Help Cookies?

Cookies in the `Cookie` header are protected **over an HTTPS connection**. However, if a cookie lacks `Secure`, the browser may send it on matching HTTP requests, exposing the value on a cleartext hop.

### Useful Cookie Prefixes

Prefixes like `__Host-` or `__Secure-` enforce additional rules in supporting browsers, helping reduce cookie misconfiguration. For example, `__Host-` requires the cookie to be set over a secure origin, have `Secure`, `Path=/`, and no `Domain`.

**Do not assume prefixes replace session management and CSRF protections.**

## 22. HSTS: The Browser Remembers an HTTPS-Only Access Policy

**HTTP Strict Transport Security (HSTS)** allows a website, when accessed over valid HTTPS, to instruct the browser to **only use HTTPS for the host within the policy scope** for a specified duration.

Example:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Type: text/html; charset=utf-8

<!doctype html>
<title>Secure Page</title>
```

Where:

- `max-age=31536000`: duration in seconds to apply the policy.
- `includeSubDomains`: extends scope to subdomains per HSTS rules.
- `preload`: token used in the HSTS preload ecosystem; requires meeting preload program conditions and operational verification.

### What Does HSTS Help Protect Against?

Once a browser has recorded a valid HSTS policy, it proactively upgrades HTTP requests to that host to HTTPS, reducing downgrade/SSL-stripping risks on future visits.

### The "First-Time" Vulnerability

If a browser **has never received HSTS** and the user starts with an HTTP URL, receiving the HTTP → HTTPS redirect can be intercepted by an on-path attacker before HTTPS begins.

**HSTS preload** can mitigate first-visit risk for domains included in browsers' preload lists, but setting the header does not immediately preload every website across all browsers.

### Do Not Enable `includeSubDomains` Recklessly

If an old subdomain **does not support HTTPS yet**, a sweeping policy can render it inaccessible to clients. HSTS must be deployed with planning, auditing all subdomains and recovery procedures.

## 23. HTTPS Redirects: HTTP → HTTPS and Downgrade Risks

A server may return a redirect:

```http
HTTP/1.1 301 Moved Permanently
Location: https://api.example.test/lessons/42
```

The goal is to direct requests from HTTP to HTTPS. However, **the initial redirect response still travels over cleartext HTTP** if the user actually started with HTTP and has no HSTS/preload.

### Do Not Send Secrets on the First HTTP Hop

If the client sends:

```http
POST /login HTTP/1.1
Host: api.example.test
Authorization: Bearer SECRET

...
```

over HTTP and waits for the server to redirect, **the secret has already traversed an unprotected hop**. A subsequent redirect cannot undo the fact that the data was already exposed.

### Clients Should Choose HTTPS from the Start

- Use `https://` URLs in code/configuration.
- Fail closed when a sensitive resource uses a non-`https` scheme.
- Do not send credentials/sensitive bodies assuming "the server will redirect."
- Check redirect-following policies, especially **HTTPS → HTTP**.
- Do not automatically forward tokens to another hostname just because the server returned `Location`.

### `307` and `308` Preserve Method/Body

A `307 Temporary Redirect` or `308 Permanent Redirect` requires the client to preserve the method and body when following the redirect. If the request is a `POST` with a sensitive body, evaluate whether **the redirect target shares the same trust boundary** and whether the body is replayable.

## 24. Mixed Content: An HTTPS Page Embedding HTTP Resources

For example, a page is loaded over:

```text
https://app.example.test/dashboard
```

but the HTML embeds:

```html
<script src="http://cdn.example.test/widget.js"></script>
```

A script loaded over cleartext HTTP can be modified in transit if the browser allows it. This is a form of **mixed content**.

Modern browsers enforce mixed-content blocking/upgrading policies depending on resource type and context, but **you should not rely on fallback behavior** for secure design.

### Risks by Resource Type

| Resource | Risk |
| --- | --- |
| JavaScript over HTTP | If loaded and executed, modified code can run within the secure origin |
| CSS over HTTP | UI/content and related behaviors can be altered |
| Images/media over HTTP | Can be replaced, leak context, and cause display errors |
| XHR/fetch API from HTTPS page to HTTP | Restricted by mixed content/security policies; should not be designed this way |
| WebSocket `ws://` from secure context | Should not be used where secure transport is needed; use `wss://` per policy |

### Reducing Mixed Content

- Use `https://` URLs for scripts, styles, images, and APIs.
- Apply an appropriate Content Security Policy (CSP).
- Check libraries/CDNs and dynamically rendered URLs.
- Test with browser developer tools and console security warnings.
- Do not disable browser security controls to "make errors go away."

## 25. CSP Can Help, But Does Not Replace TLS

**Content Security Policy (CSP)** is a browser policy mechanism that helps control which sources of scripts, styles, images, and other content types may be loaded or executed.

Illustrative example:

```http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'
```

CSP can reduce certain content/script injection exploitation paths if properly designed. However:

- CSP **does not encrypt** connections.
- CSP **does not authenticate the TLS peer**.
- CSP **does not eliminate XSS on its own** if policies/sinks remain dangerous.
- An overly broad configuration like `script-src * 'unsafe-inline'` can diminish its benefit.
- An application with many dynamic scripts needs nonces/hashes and properly tested policies.

### Distinguishing Functions

```text
TLS:         protects the communication hop
CSP:         restricts content sources and certain browser execution forms
Authorization: controls which principal is allowed to access a resource
Input validation/encoding: reduces injection/XSS vulnerabilities
```

A good system uses **defense in depth**, rather than expecting a single header to solve every risk.

## 26. HTTPS Does Not Prevent XSS, CSRF, or SQL Injection

### XSS

An HTTPS page can render user data without safe escaping:

```html
<div id="comment">
  <!-- User data inserted unsafely here -->
</div>
```

If the application has XSS, a script running in the origin can manipulate the DOM, send requests with cookies per browser policy, or read data the script is allowed to access. HTTPS **does not make malicious code disappear**.

### CSRF

If the browser automatically attaches session cookies to state-changing requests, another site can attempt to trigger requests under certain conditions. Measures to consider:

- CSRF tokens or request-binding mechanisms.
- Appropriate `SameSite` cookie attributes.
- Checking `Origin`/`Referer` where appropriate.
- Using safe methods only for actions without side effects.
- Verifying authorization and user intent.

HTTPS protects the channel, **but does not prove the user actually intended to submit a POST**.

### SQL Injection

Input encrypted over TLS can still be malicious input. The server must use parameterized queries, validation, and appropriate database permissions.

### Distinguishing the Message

**"Data arrived securely" does not mean "data is safe or authorized."**

## 27. CORS and Same-Origin Policy Are Not TLS

Browsers have the **Same-Origin Policy** and **CORS** to control cross-origin interactions within a browser context.

An origin is defined by **scheme + host + port**. For example:

```text
https://app.example.test
https://api.example.test
http://app.example.test
```

are different origins based on their respective components.

### CORS Does Not Replace Authorization

Suppose an API returns:

```http
Access-Control-Allow-Origin: https://app.example.test
```

This helps the browser decide which origin's scripts can read the response in a CORS context. It **does not mean** only clients from that origin can send HTTP requests in all contexts.

A non-browser script or HTTP tool can send requests directly; the server still needs authentication and authorization.

### HTTPS Does Not Automatically Configure CORS

An HTTPS API can easily have a misconfigured CORS policy. And a proper CORS policy does not make a cleartext HTTP request secure.

## 28. HTTPS Does Not Block Phishing or Compromised Endpoints

A phishing site can use:

```text
https://login-example-secure.attacker.test
```

and possess a valid certificate for **that exact domain**. HTTPS only authenticates the connection to the domain the client chose; it does not verify that the domain belongs to the brand the user thinks it does.

### Compromised Endpoints

If the real server is compromised, an attacker can:

- Read data after TLS is decrypted.
- Read keys/tokens present on the server.
- Modify responses emitted by the server itself.
- Extract database data.
- Inject malicious content into the application.

TLS does not protect data from **the TLS endpoint itself** when that endpoint is compromised.

### Compromised Client Endpoints

Malware on a device can read data **before encryption** or **after decryption**, such as from browser memory, clipboard, or files. HTTPS only protects data **in transit between endpoints**.

## 29. HTTPS Does Not Replace Encryption at Rest and Log Controls

Data can travel over HTTPS and then be written to:

```text
Client --HTTPS--> API
                 |
                 +--> Access log
                 +--> Application log
                 +--> Database
                 +--> Message queue
                 +--> Object storage
                 +--> Analytics
```

If a logger records raw `Authorization`, session cookies, or sensitive request bodies, HTTPS does not prevent data leakage from logs.

### Subsequent Protection Boundaries

- Encryption at rest per threat model.
- Key and secret management.
- Role-based/attribute-based access controls.
- Log and telemetry redaction/masking.
- Data retention and deletion.
- Backup security.
- Auditing sensitive access operations.
- Protecting messages in queues and event buses.
- Access controls for analytics/support systems.

**End-to-end data protection is an architectural problem**, not just configuring `https://`.

## 30. Caches and CDNs: HTTPS Responses Can Still Be Stored

An HTTP response over HTTPS can still be stored by browsers or authorized caches according to HTTP caching rules and specific policies.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"accountBalance":"..."}
```

In this example, `no-store` instructs compliant caches not to store the response per caching semantics; `private` specifies cache scope. Depending on actual needs, not every response requires both directives.

### Points to Distinguish

- **HTTPS does not mean "uncacheable."**
- `Cache-Control` governs cache behavior, not TLS ciphers.
- A CDN TLS endpoint can see the plaintext response and may cache it if policy permits.
- Personalized/credentialed responses require appropriate cache policies.
- `Vary` can affect the cache key when responses vary by request headers.
- Data may remain in browser cache/service worker/storage after the response finishes.

Do not assume an HTTPS connection prevents **data leakage via cache keys, shared caches, or logs**.

## 31. HTTP Content Modified After TLS Termination: Who Is Responsible?

A legitimate gateway may:

- Add `X-Request-ID`.
- Modify `Host`/forwarded headers during routing.
- Compress/decompress representations.
- Add security headers.
- Serve responses from cache.
- Translate statuses or error bodies per policy.

### TLS Integrity Has a Defined Scope

TLS ensures a transport channel **cannot be tampered with by an outside party** without detection. It **does not prevent** a legitimate proxy from transforming an HTTP message after decryption.

If an application needs proof that **a payload from creator to final consumer was not altered by intermediaries**, message/application-layer signatures, canonicalization, and key management may be required in addition to TLS.

### Avoid Absolute Statements

Incorrect:

```text
HTTPS guarantees data always remains intact from browser to database.
```

More accurate:

```text
HTTPS protects data on each authenticated TLS hop,
while endpoints/intermediaries authorized to decrypt and process
are separate trust boundaries requiring governance.
```

## 32. `Forwarded` and `X-Forwarded-Proto` Headers: Risk of Trusting the Wrong Client

When TLS terminates at a reverse proxy, the application may receive an internal HTTP connection and need to know whether the external request was originally HTTPS.

The proxy may add:

```http
Forwarded: for=192.0.2.10;proto=https;host=api.example.test
X-Forwarded-Proto: https
```

`Forwarded` is the standardized header; `X-Forwarded-Proto` is a common deployment convention.

### The Risk

If an application **trusts any `X-Forwarded-Proto` header sent by external clients**, an attacker can set:

```http
X-Forwarded-Proto: https
```

on an unprotected HTTP request, tricking the app into thinking the request arrived over HTTPS.

This can affect:

- HTTP-to-HTTPS redirect logic.
- Absolute URL construction.
- `Secure` cookie or scheme-sensitive behavior.
- Security policy checks.
- Request origin auditing/logging.

### Proper Design

1. Only trust forwarded headers from **designated and authenticated proxies**.
2. At the entry point, strip/overwrite forwarded headers set by untrusted clients.
3. Configure the framework to know the exact trusted proxy hops.
4. Do not infer trust solely from the string `X-Forwarded-Proto: https`.
5. Test behavior when requests bypass the proxy or arrive via another internal path.

**Trusted proxy configuration** is a critical security concern after TLS termination.

## 33. Host, Authority, and SNI May Differ

HTTP/1.1 requests have `Host`; HTTP/2/3 have the `:authority` pseudo-header. TLS has SNI when applicable.

These are **related pieces of information, not always handled as a single identical string**:

- URL host: target the client wants to access.
- DNS answer: network address to connect to.
- TLS SNI: name used during TLS for routing/certificate selection.
- HTTP authority/Host: host name of the HTTP request.
- Reverse proxy upstream target: internal host/service.

### Why Is Consistency Needed?

Uncontrolled discrepancies can lead to:

- Connecting to the wrong origin.
- Checking a certificate that doesn't correspond to the intended URI.
- Host-header injection.
- Cache poisoning or misrouting.
- Incorrect host in redirects or generated URLs.
- Sending credentials to an inappropriate destination.

Clients should rely on valid URIs and server validation policies, never skipping hostname verification just because they connected to the "right IP."

### What About APIs Using IP Literals?

An HTTPS URL using an IP can be valid, but the certificate must match the **IP address** via the appropriate name verification mechanism, typically an IP SAN. A certificate with only a DNS name is not automatically valid for a request to an IP literal.

## 34. HSTS, Certificate Pinning, and Managed CAs: Do Not Choose Emotionally

Three tools with different effects:

| Mechanism | Role | Risk When Misused |
| --- | --- | --- |
| **HSTS** | Browser only uses HTTPS for the host during the policy duration | Can lock out subdomains not yet ready |
| **Certificate/public-key pinning** | Binds the peer to an expected certificate/key by design | Rotation/incidents can break app connectivity; requires backup/recovery strategy |
| **Private CA/trust store** | Defines trusted certificate sources in a managed environment | Abused CA or misdistributed trust can enable MITM |

### Pinning Is Not Mandatory by Default for Every App

Pinning can be useful in a tightly managed threat model, but also introduces:

- Outage risk when certificates/keys change.
- Difficult rotation without backup pins.
- Operational friction when a CDN rotates certificates.
- Compatibility errors when legitimate organizational TLS inspection is present.

For web browsers, historical pinning via the HPKP header has been removed from major browsers; do not deploy HPKP as a modern default solution.

More importantly: **do not disable standard CA/hostname validation in order to write a simple custom pinning check**.

## 35. 0-RTT, Session Resumption, and Replay Risk

TLS 1.3 and QUIC support mechanisms to reduce connection setup latency. **0-RTT early data** allows a client in some cases to send application data early when resuming a prior session.

### The Replay Problem

Some early data can be **replayed** at the protocol/implementation level if not properly defended against. Therefore, 0-RTT does not carry the full anti-replay guarantees many expect from a completed handshake.

### Which HTTP Methods Require Caution?

- `GET` and `HEAD` with proper semantics are generally safer to repeat.
- `POST` creating payments, orders, or messages **is not safe by default** to send in early data.
- A `GET` improperly implemented by the server with side effects still needs its application semantics fixed.
- `PUT`/`DELETE` are idempotent per HTTP, but require evaluating body replay and business conditions.

### `425 Too Early`

HTTP has status `425 Too Early` for servers to indicate unwillingness to process a request that risks being replayed in early data. The client may resend the request **after an appropriate handshake**, without using early data, per protocol conditions.

```http
HTTP/1.1 425 Too Early
```

**Do not turn `425` into an infinite retry loop** and do not treat it as `503`. Classify it separately, respecting handshake state, method, and attempt budgets.

### Connection to Idempotency

An encrypted TLS channel **does not prevent all forms of application-layer replay**. Critical transactions require `Idempotency-Key`, deduplication, transaction references, and replay-aware design.

## 36. HTTP/1.1, HTTP/2, and HTTP/3 Can All Use HTTPS Semantics

| Protocol | Common Transport When Using HTTPS | Notes |
| --- | --- | --- |
| HTTP/1.1 | TCP + TLS | HTTP/1.1 request/response lines inside TLS |
| HTTP/2 (`h2`) | Usually TCP + TLS, negotiated via ALPN | Multiplexed streams/frames; HTTP semantics preserved |
| HTTP/3 (`h3`) | QUIC with integrated TLS 1.3 | UDP transport/QUIC, not TCP |
| HTTP/2 cleartext (`h2c`) | Exists in some environments | **Not HTTPS** just because the HTTP version is 2 |

### Misconceptions to Avoid

- "HTTP/2 is always secure": not all HTTP/2 traffic goes over TLS.
- "HTTP/3 dropped TLS": false; HTTP/3 uses QUIC protected by TLS 1.3.
- "Switching HTTP/1.1 to HTTP/2 fixes authorization": false.
- "HTTP/3 hides all IPs/metadata": false.
- "Over a proper HTTPS connection, retrying `POST` won't create duplicates": false.

The HTTP version primarily changes **framing, multiplexing, and transport behavior**, not the principles of server authentication and application authorization.

## 37. Java `HttpClient`: Calling HTTPS While Preserving Certificate Validation

The following Java 11+ example:

- Only accepts `https://`.
- Uses the Java runtime's default trust store/TLS validation.
- Does not disable hostname verification.
- Does not automatically follow redirects to avoid unexpectedly sending credentials to another host.
- Sets bounded connect/request timeouts.
- Checks status and avoids logging response bodies containing sensitive data.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class SafeHttpsClient {
    static HttpResponse<String> fetchLesson(
            URI uri, String bearerToken)
            throws IOException, InterruptedException {

        if (!"https".equalsIgnoreCase(uri.getScheme())) {
            throw new IllegalArgumentException(
                "Only HTTPS endpoints are allowed");
        }
        if (uri.getHost() == null) {
            throw new IllegalArgumentException(
                "URL must have a valid host");
        }
        if (uri.getRawUserInfo() != null) {
            throw new IllegalArgumentException(
                "Do not put credentials in URI userinfo");
        }

        HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .version(HttpClient.Version.HTTP_2)
            .build();

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .header("Authorization", "Bearer " + bearerToken)
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();

        if (status >= 300 && status < 400) {
            // Redirect policy must evaluate Location, scheme,
            // host, token, and authorization before following.
            throw new IOException(
                "Redirect requires explicit security review: " + status);
        }

        return response;
    }

    public static void main(String[] args) throws Exception {
        // api.example.test is an illustrative hostname;
        // replace with a real HTTPS endpoint in your test environment.
        URI endpoint = URI.create(
            "https://api.example.test/lessons/42");

        String token = System.getenv("DEMO_API_TOKEN");
        if (token == null || token.isBlank()) {
            System.out.println(
                "Set DEMO_API_TOKEN for an authorized test endpoint");
            return;
        }

        HttpResponse<String> result = fetchLesson(endpoint, token);
        System.out.println("HTTP status: " + result.statusCode());

        // Do not print sensitive response body/token to logs.
    }
}
```

### Key Takeaways

1. `HttpClient` uses the JVM's TLS validation mechanism unless configured otherwise. **There is no trust-all certificate code.**
2. `HttpClient.Version.HTTP_2` is the **preferred version**, not a guarantee the server will pick HTTP/2; it can fall back during negotiation.
3. The URI must have `https` from the start; do not send credentials over HTTP waiting for a redirect.
4. `Redirect.NEVER` puts host/scheme transitions under application control. If choosing automatic redirect following, understand how `Authorization` propagation and target restrictions work in the specific client/SDK.
5. Timeouts protect resources/wait times; they **do not confirm the server hasn't processed** a request with side effects.
6. The snippet does not implement full auth lifecycles, schema validation, retry budgets, pinning, or mTLS; follow your API contract.

### Do Not Use the Above Code to Prove a Real Endpoint Is Safe

This sample **was not executed against a live endpoint in this lesson** and only uses an illustrative hostname. Verifying TLS/certificates still depends on the runtime, trust store, and server configuration.

## 38. Java: Configuring Trust Properly for a Private CA

An internal environment may use a private CA. When Java does not trust that CA, a certificate path error may be **working as intended by security policy**, not a bug to bypass.

### Safe Resolution Path

1. Verify the source certificate/CA from the administrative team.
2. Identify the JVM/container trust store authorized for updates.
3. Import the right trust anchor following the management process.
4. Do not arbitrarily import a root certificate received via an unfamiliar email/link.
5. Verify SAN, EKU, validity period, and trust chain after updating.
6. Plan for rotation/revocation and trust store usage scope.

### Example JVM Configuration with a Managed Trust Store

```bash
java \
  -Djavax.net.ssl.trustStore=/secure/config/client-truststore.p12 \
  -Djavax.net.ssl.trustStoreType=PKCS12 \
  -jar app.jar
```

This command only **illustrates the concept**. Password/trust store management requires proper secret management mechanisms; do not hardcode secrets into scripts, command-line history, or repositories.

### Why Not Use a `TrustManager` That Accepts All Certificates?

Doing so may let tests "pass," but it destroys server authentication, creates habits hard to remove before production, and masks misconfigurations.

**Fixing certificate paths properly is part of security, not a nuisance to disable.**

## 39. Practicing `curl`: Inspecting HTTPS

Commands using `https://api.example.test` serve **as placeholders**. Replace them with an authorized test endpoint that has a valid certificate. Do not assume the illustrative hostname will connect successfully.

### 39.1. Observing Handshake and Certificate Verification

```bash
curl -v \
  --connect-timeout 3 \
  --max-time 8 \
  https://api.example.test/lessons/42
```

With `-v`, curl typically displays connection info, version/ALPN/certificate, and status depending on the TLS backend/version. It is not a full packet capture of the handshake.

### 39.2. Allow Only HTTPS for URLs and Redirects

```bash
curl -v \
  --proto '=https' \
  --proto-redir '=https' \
  --location \
  --max-redirs 3 \
  https://api.example.test/lessons/42
```

- `--proto '=https'` restricts the request's protocol set to HTTPS under this option.
- `--proto-redir '=https'` restricts protocols when following redirects.
- `--max-redirs 3` limits redirect count.
- If tokens are present, you still must inspect **redirects to unfamiliar hosts** and credential forwarding policies; restricting scheme alone is insufficient.

### 39.3. Using a Verified Private CA

```bash
curl -v \
  --cacert /secure/config/approved-ca.pem \
  https://internal-api.example.test/health
```

Only use a **verified and managed** CA file; do not download CAs from unknown sources to "fix SSL errors."

### 39.4. Do Not Use `-k` / `--insecure` as a Fix

```bash
# NOT recommended:
# curl --insecure https://api.example.test
```

Disabling certificate verification exposes the connection to MITM attacks. In this lesson, the requirement is to **fix trust/hostname errors**, not bypass them.

### 39.5. Checking HSTS Responses

```bash
curl -I \
  https://app.example.test/
```

Check whether `Strict-Transport-Security` is present and whether the policy value matches the plan. `curl -I` inspects **headers**; it does not prove browsers have stored the policy or that the domain is on a preload list.

### 39.6. Checking HTTP Redirects

```bash
curl -I \
  http://app.example.test/
```

In a test environment, you might observe `301`/`308` and `Location: https://...`. **Do not send tokens or passwords via this HTTP command.** A valid redirect also does not replace HSTS for first-visit risks.

## 40. `openssl s_client`: Reading Lower-Level TLS Information

An illustrative command:

```bash
openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_return_error
```

The command helps inspect:

- The certificate chain sent by the server.
- The server name used when sending SNI.
- Negotiated protocol/cipher per output.
- Certificate verification errors if any.

### Limitations of `s_client`

- The command does not replace full HTTP client hostname/SAN checks unless corresponding verification options are enabled/configured.
- Different OpenSSL versions have different options and defaults.
- Tool output **does not prove** Java/browser applications will use the same trust store or traverse the same proxy.
- Completing a TLS handshake does not confirm HTTP authorization or endpoint business logic is secure.

If you need explicit hostname verification with a compatible OpenSSL version, you can use `-verify_hostname api.example.test` where supported and check the verification result.

Do not conclude a certificate is valid just because you see a line like "CONNECTED"; inspect the **verification result** and actual client policy.

## 41. Securing HTTPS Behind Load Balancers: Deployment Example

A hypothetical system:

```text
Internet
   |
   | HTTPS
   v
Edge Load Balancer
   |
   | Internal TLS
   v
API Gateway
   |
   | mTLS
   v
Orders Service
   |
   | DB connection protected per policy
   v
Database
```

### Per-Hop Security Checklist

| Hop | Important Checks |
| --- | --- |
| Client → Edge | Valid DNS/host/certificate, TLS policy, HSTS for browsers |
| Edge → Gateway | TLS and appropriate peer authentication; no cleartext HTTP outside trust boundaries |
| Gateway → Orders | mTLS/service identity, authorization, deadlines, idempotency |
| Orders → DB | Connection encryption/trust, database auth, least privilege |
| Every TLS endpoint | Secrets, access logs, caching, memory, audit, and retention |

### An Incomplete Statement That Sounds Right

```text
"Every request uses HTTPS so the system is end-to-end secure."
```

A better statement:

```text
"Client-to-edge, edge-to-gateway, and gateway-to-service
are protected by independent TLS connections;
each endpoint is authenticated per policy,
with its own access controls, secret handling, and logging controls."
```

### Why Verify Upstream Certificates?

A gateway using HTTPS to call an origin **without verifying the origin's hostname/CA** can connect to a fake server. TLS is only effective when **the right peer is authenticated**.

## 42. Relationship with Timeouts, Retries, Redirects, and Content Negotiation

TLS security does not live in isolation from other HTTP topics.

### Timeouts and Retries

If an HTTPS `POST` request hits a read timeout:

- TLS may have already safely delivered the body to the server.
- The server may have processed and committed it.
- The client did not receive the final response.
- Retries require idempotency/business reference analysis.

**TLS does not confirm business transaction completion**; that is the responsibility of the HTTP/API application contract.

### Redirects

An HTTPS endpoint may return `307`/`308` or `301`/`302`/`303`. Clients must check `Location`, method/body, trust boundaries, and credential propagation. Do not turn HTTPS → HTTP into a cleartext secret leak.

### Content Negotiation

Headers like `Accept`, `Accept-Language`, `Accept-Encoding`, and `Content-Type` retain normal semantics, just transmitted inside TLS. A `406` or `415` response is not a TLS error.

### Cache

HTTPS responses remain subject to HTTP caching via `Cache-Control`, `ETag`, `Vary`, and related rules. TLS does not automatically apply `Cache-Control: private` or `no-store`.

### HTTP Status

A `401 Unauthorized` response can be sent over valid TLS; it simply indicates **application-layer authentication/authorization failed**. Do not conclude HTTPS failed.

## 43. TLS Certificate Errors: Classify Before Retrying

Certain certificate-related errors will not disappear just by waiting 200 ms:

| Error | Should you retry immediately multiple times? | Resolution |
| --- | --- | --- |
| Hostname mismatch | No | Fix host/certificate |
| Untrusted CA | No | Check trust store/private CA |
| Certificate expired | No | Renew certificate |
| Missing intermediate | Not like a typical transient network error | Fix chain |
| Unsupported TLS protocol/cipher | Do not retry indefinitely | Update client/server policy |
| Clock skew | No | Fix clock |
| Network connect timeout | Possibly, with limits | Classify network error, deadline |
| Connection reset after request | Possibly, but check business idempotency | Do not blindly retry POST |
| Policy-based TLS alert | Usually requires policy investigation | Do not disable security checks to "fix" it |

### Dangerous Mistake

```text
Catch SSLHandshakeException
    -> disable certificate verification
    -> retry immediately
```

This is **downgrading security to hide errors**, not retry resilience.

### Proper Approach

- Protect sensitive info by **failing closed** when the peer cannot be authenticated.
- Log the error code and normalized endpoint.
- Do not log tokens/passwords.
- Fix certificate/trust/hostname configuration properly.
- Only retry genuinely recoverable network errors within budgets/deadlines.

## 44. Sample Threat Model: A Learning Application Calling an API

Suppose a learner uses a web app to view lessons, submit assignments, and update profile information.

### Assets to Protect

- Session cookies and access tokens.
- Learner profile data.
- Assignment submission content.
- Learning results and grades.
- Permission to edit submissions.
- Logs containing user identifiers/context.

### Adversaries / Risk Locations

- Wi-Fi network eavesdropper.
- Misdeployed proxy/CDN/gateway.
- Client infected with malware/XSS.
- Other users attempting to access unauthorized resources.
- Backend injection or authorization bugs.
- Overly broad log-reading permissions.
- Phishing link senders.

### Corresponding Controls

| Threat | How does HTTPS help? | What else is needed? |
| --- | --- | --- |
| Wi-Fi eavesdropping | Encrypts HTTP payload in TLS | Proper certificate validation configuration |
| Response tampering in transit | TLS integrity prevents unauthorized tampering on the hop | CSP, endpoint integrity, secure deployment |
| Session cookie leaked over HTTP | HTTPS and `Secure` cookies | HttpOnly/SameSite, session policy |
| User A reads B's submission | Not directly | Authentication + object-level authorization |
| XSS on profile page | Not directly | Output encoding, CSP, and code review |
| SQL injection in API | Not directly | Parameterized queries/input validation |
| CDN mis-caches personal data | TLS does not prevent | Cache-Control, cache-key isolation |
| Logs contain access tokens | TLS does not prevent | Redaction and access controls |
| Phishing on fake domain | TLS does not prove brand identity | Domain verification/user protections |
| Duplicate payment/submission after timeout | TLS does not prevent duplicates | Idempotency keys, operation status |

**A proper threat model starts with assets and trust boundaries**, then selects appropriate controls—rather than enabling a header and declaring the system secure.

## 45. 40-Scenario Test Matrix

| Case | Scenario | Result to Verify |
| --- | --- | --- |
| T1 | `https://api.example.test` with valid certificate | Connection succeeds with server authentication |
| T2 | Expired certificate | Client rejects |
| T3 | Certificate SAN does not match host | Client rejects |
| T4 | Untrusted CA | Client rejects |
| T5 | Chain missing intermediate | Client reports trust path issue when unable to build chain |
| T6 | Client uses `http://` with bearer token | Blocked from sending token |
| T7 | HTTP → HTTPS redirect | No secret sent on initial HTTP hop |
| T8 | HTTPS → HTTP redirect | Does not auto-forward sensitive credentials/body |
| T9 | `307` redirect to new host | Review method/body/credential policy |
| T10 | HTTP status `401` over valid TLS | Distinguish application auth from TLS |
| T11 | HTTPS `POST` hits read timeout | Do not assume server didn't commit |
| T12 | API with Idempotency-Key | Key/payload stable and properly deduplicated |
| T13 | TLS termination at CDN | Recognize CDN has decryption authority |
| T14 | CDN → origin uses HTTP | Threat model reflects unencrypted hop |
| T15 | CDN → origin uses TLS | Verify origin certificate/host |
| T16 | Gateway → service uses mTLS | Server and client workloads authenticated |
| T17 | Proxy CONNECT tunnel | Do not conclude proxy reads body if purely tunneling |
| T18 | TLS-interception proxy | Client trusts authorized chain; control policy/logs |
| T19 | Spoofed `X-Forwarded-Proto` from Internet | Edge strips/overwrites; app ignores forged headers |
| T20 | Cookie missing `Secure` | Test risk of transmission over HTTP |
| T21 | Cookie has `HttpOnly` | JS cannot read cookie via `document.cookie` |
| T22 | Cookie has `SameSite` | Verify cross-site behavior; do not assume complete CSRF defense |
| T23 | HSTS sent over HTTPS | Browser applies policy properly upon receipt |
| T24 | Domain with `includeSubDomains` | All relevant subdomains are HTTPS-ready |
| T25 | Browser without HSTS on first visit | Evaluate first-use downgrade risk |
| T26 | HTTPS page uses HTTP script | Browser blocks/upgrades per policy; do not rely on insecure scripts |
| T27 | Overly broad CSP configuration | Check whether policy retains script-injection defense value |
| T28 | Token in query string | Do not log/store/expose secret outside controls |
| T29 | Cleartext DNS | Do not claim HTTPS encrypts DNS |
| T30 | SNI without ECH | Evaluate potentially exposed host metadata |
| T31 | ECH enabled in supported environment | Do not assume all IP/timing data is hidden |
| T32 | Personalized response | Cache policy prevents cross-user leaks |
| T33 | API BOLA/IDOR over HTTPS | Unauthorized users are still blocked |
| T34 | CSRF over HTTPS | CSRF defenses operate properly |
| T35 | XSS on HTTPS page | Proper output handling and CSP |
| T36 | HTTP/2 h2c | Do not confuse cleartext HTTP/2 with HTTPS |
| T37 | HTTP/3 over QUIC | Channel protected by TLS 1.3 |
| T38 | 0-RTT sends unsafe operation | Do not emit early data creating dangerous replay risks |
| T39 | `425 Too Early` | Retry per handshake rules, not infinitely |
| T40 | TLS handshake fails due to certificate | Do not disable verification to retry |

### Integration Tests Should Also Measure Boundaries After Decryption

- Does the proxy access log accidentally record `Authorization`?
- Does the backend trust store differ from the gateway/browser?
- Can forwarded headers be spoofed by clients?
- Is response caching mixed across two accounts?
- Are tokens forwarded across redirects to other hosts?
- Are TLS errors distinguished from HTTP `401`/`403`?
- Are any internal connections still cleartext against policy?
- Does certificate rotation cause downtime?
- Does the client continue after certificate validation fails?
- Does the API produce duplicate effects when HTTPS requests time out?

Test only in **authorized environments** using test credentials/data; never attempt to MITM someone else's system.

## 46. HTTPS Operational Checklist

### Client

- [ ] Sensitive URLs always start with `https://`.
- [ ] CA/hostname validation is never disabled.
- [ ] Trust stores and TLS runtimes are kept up to date.
- [ ] Bearer tokens/passwords are never sent over HTTP.
- [ ] Redirects are restricted by scheme/host and handle credentials carefully.
- [ ] TLS errors are classified separately from HTTP status codes.
- [ ] Timeouts/deadlines and safe retry policies are in place.
- [ ] Tokens, cookies, or sensitive bodies are not logged.
- [ ] TLS interception/managed proxies in organizational environments are accounted for.

### Edge/Gateway

- [ ] Certificate chain/SAN/expiry are valid.
- [ ] TLS versions and cipher policies are appropriate.
- [ ] HSTS is enabled systematically where appropriate for browsers.
- [ ] HTTP → HTTPS redirects exist, without relying on redirects to protect already-sent secrets.
- [ ] TLS to origin is authenticated if required by the threat model.
- [ ] Forwarded headers from untrusted clients are stripped/overwritten.
- [ ] Authentication/authorization/rate limiting are enforced properly.
- [ ] Cache keys and logs do not leak sensitive data.
- [ ] Certificate rotation and incident recovery are tested.

### Service/Application

- [ ] Every endpoint enforces its own access control.
- [ ] Input is validated; output is appropriately encoded.
- [ ] Cookies use `Secure`/`HttpOnly`/`SameSite` as needed.
- [ ] Application-layer CSRF/XSS/injection controls are in place.
- [ ] Stored data and secrets are protected per policy.
- [ ] Internal hops use TLS/mTLS where needed.
- [ ] Proxy headers are trusted only from trusted sources.
- [ ] Idempotency/reconciliation exists for critical write operations.
- [ ] Audits/retention/backups match data sensitivity.

## 47. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "HTTPS encrypts all network information." | IP, timing, size, and DNS/SNI may leak depending on environment |
| "HTTPS does not encrypt URL paths/queries." | Path/query belong to HTTP messages protected by TLS on HTTPS hops |
| "With HTTPS, query tokens are safe." | URLs can still leak via logs, history, Referer/analytics |
| "A green padlock proves a website is trustworthy." | Only reflects connection/domain identity, not brand legitimacy |
| "Having a certificate guarantees the real server." | Must validate CA chain, hostname, validity, and policy |
| "Trusting any certificate is still safe HTTPS." | Loses server authentication, risking MITM |
| "TLS 1.3 prevents XSS/SQL injection." | TLS protects transport, not application code |
| "HTTPS handles user authorization." | Authentication/authorization are still needed |
| "HTTPS prevents CSRF." | CSRF defenses and cookie policies are still needed |
| "Cookies over HTTPS don't need Secure." | Secure prevents sending cookies over HTTP |
| "HttpOnly stops all XSS." | Only restricts JS from reading cookies; XSS can still cause harm |
| "SameSite replaces all CSRF tokens." | Depends on threat model and browser behavior |
| "HTTP → HTTPS redirect is safe enough for login." | The initial HTTP hop can still be intercepted |
| "HSTS works before the first visit on every domain." | Requires prior HSTS learning or preloading |
| "includeSubDomains is always risk-free." | Can break subdomains not yet supporting HTTPS |
| "CDN receives HTTPS, so origin definitely receives HTTPS." | The CDN → origin hop is a separate connection |
| "Hop-by-hop TLS equals E2EE." | Intermediaries terminating TLS still read plaintext |
| "Proxies can always read HTTPS payloads." | CONNECT tunnels differ from TLS-interception |
| "mTLS replaces user permissions." | Workload authentication does not cover business authorization |
| "After TLS ends, the body stays encrypted in the application." | At the TLS endpoint, HTTP payloads are decrypted |
| "HSTS encrypts DNS." | DNS is a separate mechanism |
| "DoH makes destination IPs disappear." | IP/traffic metadata can still be observed |
| "ECH is always used in HTTPS." | Depends on support/deployment; not universal |
| "HTTP/2 always uses TLS." | Cleartext `h2c` exists |
| "HTTP/3 doesn't need TLS." | QUIC integrates TLS 1.3 |
| "TLS 0-RTT has no replay risk." | Early data requires additional anti-replay measures |
| "425 means the server is temporarily overloaded." | `425 Too Early` relates to early-data replay risk |
| "An HTTPS timeout proves the server didn't commit." | Timeout is only an observation; the outcome may be ambiguous |
| "Caching doesn't work with HTTPS." | Valid caches can still store responses per policy |
| "CSP replaces TLS." | CSP and TLS address different risks |
| "CORS is server-side authorization." | CORS controls browser access, not data permissions |
| "X-Forwarded-Proto: https proves TLS." | The header can be forged by clients if unmanaged by a proxy |
| "On SSL error, disable verification and retry." | Fix certificates/trust/host configuration properly |
| "A valid certificate means the server isn't compromised." | Endpoints can still be attacked or leak data |

## 48. Self-Check Questions and Exercises

**Question 1.** What main guarantees does HTTPS add to an HTTP connection?

**Question 2.** A server presents a certificate signed by a trusted CA, but the hostname does not match the URL. What should the client do?

**Question 3.** Why is "HTTPS is encrypting" insufficient if the application disables hostname verification?

**Question 4.** For `https://api.example.test/search?q=secret`, are the path and query encrypted on the TLS hop? Why should secrets still not be placed in the query?

**Question 5.** Name four types of metadata that may still be observable even when the HTTP payload is protected.

**Question 6.** Does HTTPS automatically encrypt DNS queries?

**Question 7.** What information is ECH designed to help protect? Does it completely hide IPs and timing?

**Question 8.** A CDN terminates TLS and sends cleartext HTTP to the origin. Which hop has TLS and which does not?

**Question 9.** Why are TLS from browser to CDN and TLS from CDN to origin not E2EE?

**Question 10.** Distinguish a proxy CONNECT tunnel from a TLS-interception proxy.

**Question 11.** What authentication does mTLS typically add compared to standard HTTPS?

**Question 12.** Does HTTPS prevent user A from accessing user B's private records if the server lacks authorization?

**Question 13.** Which three risk groups do `Secure`, `HttpOnly`, and `SameSite` address?

**Question 14.** How does HSTS help, and why must "first visit" and `includeSubDomains` be carefully considered?

**Question 15.** Does an HTTP → HTTPS redirect eliminate risk if a password already traversed the HTTP hop?

**Question 16.** How is mixed content dangerous when an HTTPS page embeds an HTTP script?

**Question 17.** Does CSP replace TLS or output encoding against XSS?

**Question 18.** Why can a phishing site still have a valid HTTPS certificate?

**Question 19.** Where can a compromised server read an HTTPS request body?

**Question 20.** Can responses over HTTPS be cached? Which headers must be checked?

**Question 21.** Why should an application not trust `X-Forwarded-Proto: https` from arbitrary client requests?

**Question 22.** How do cleartext HTTP/2 and HTTP/3 over QUIC differ in TLS protection?

**Question 23.** What risk does TLS 1.3 0-RTT carry? How does `425 Too Early` relate?

**Question 24.** An HTTPS `POST` hits a read timeout. Can you conclude the server did not execute the transaction?

**Question 25.** When Java reports a certificate path error, what is a better fix than "trust all"?

**Question 26.** What does `curl --insecure` change in the authentication model?

**Question 27.** A gateway connects to its upstream over HTTPS without verifying the origin certificate. What risk remains?

**Question 28.** Name at least five application security issues that HTTPS **does not solve on its own**.

### Suggested Answers

1. Confidentiality, integrity, and peer authentication (typically server) on the TLS connection when validated properly.
2. Reject the connection, inspect URI/SAN/routing, and fix configuration.
3. An attacker can impersonate the TLS endpoint; encryption is insufficient without knowing the right peer.
4. Yes, within the HTTP message over TLS; queries can still leak via logs, history, Referer/analytics.
5. For example, IP, port, timing, traffic size, cleartext DNS, SNI without ECH.
6. No; DNS transport has separate mechanisms such as DoH/DoT.
7. Protects part of the ClientHello, especially the inner server name; IP/timing remain observable.
8. Browser → CDN has TLS; CDN → origin cleartext HTTP lacks TLS protection on that hop.
9. The CDN is a TLS endpoint between two sessions and can decrypt the HTTP payload.
10. A tunnel typically forwards TLS bytes to the origin; interception terminates TLS at the proxy and creates a new connection.
11. The server authenticates the client certificate/workload identity in TLS, in addition to the client authenticating the server.
12. No; the server must enforce authentication and resource-level authorization.
13. `Secure` restricts transmission over insecure transport; `HttpOnly` restricts JS reading cookies; `SameSite` governs cross-site cookie sending.
14. HSTS forces browsers to use HTTPS after recording the policy; first visits may be unprotected, and `includeSubDomains` requires all subdomains to be ready.
15. No; data sent in cleartext cannot be "retroactively encrypted."
16. If loaded/executed, the script can be tampered with over the unprotected channel and cause harm in the page.
17. No; CSP is a separate layer and does not replace secure code.
18. The certificate validates authority over the **fake domain**, not that it represents the legitimate brand.
19. After TLS is decrypted at the server/CDN/gateway TLS endpoint or in application memory/logs.
20. Yes; inspect `Cache-Control`, `Vary`, and cache-key/authorization policies.
21. Clients can spoof the header; only trust values provided by a trusted proxy that strips/overwrites external headers.
22. HTTP/2 can run in cleartext `h2c`; HTTP/3 runs over QUIC with integrated TLS 1.3.
23. Early data carries replay risks; `425` lets the server reject too-early requests so clients can retry after an appropriate handshake.
24. No; the server may have committed before the response was lost.
25. Verify CA/chain/SAN/expiry, and update the trust store and valid certificates through proper processes.
26. Skips critical peer/certificate checks, increasing MITM risk; not a safe fix.
27. It can connect to an impersonating upstream despite encrypted transport.
28. For example, authorization, XSS, CSRF, SQL injection, phishing, insecure storage, logging secrets, cache isolation, session lifecycle.

## Key Takeaways

- **HTTPS = HTTP protected by TLS on the connection.** HTTP methods, statuses, headers, bodies, and semantics remain the same.
- **TLS protects confidentiality, integrity, and peer authentication** on a properly established and verified hop; disabling certificate/hostname validation removes an essential security boundary.
- **Path, query, headers, and body are all TLS-protected on an HTTPS hop**, while IP, timing, DNS, and SNI may be exposed depending on configuration; queries can still appear in logs/history/Referer.
- **CDNs/gateways/reverse proxies can terminate TLS and read plaintext.** Each hop to an origin or internal service must be evaluated individually; hop-by-hop TLS is not E2EE by default.
- **HTTPS does not replace authentication, authorization, XSS/CSRF defenses, input validation, secure logging, or encryption at rest.**
- **HSTS, Secure/HttpOnly/SameSite cookies, CSP, redirects, and mixed content controls** are complementary protection layers with distinct goals.
- **HTTP/2 and HTTP/3 do not bypass HTTPS semantics**; HTTP/3 uses QUIC with TLS 1.3, and 0-RTT introduces replay risks requiring caution.
- **An HTTPS timeout does not prove a transaction wasn't processed.** Side-effecting `POST`s still need idempotency/reconciliation.
- **Verify security across the entire path and all trust boundaries**, from browser/client to edge, gateway, service, database, cache, logs, and storage.

Whenever you see an `https://` URL, ask four questions: **"Which exact server am I authenticating? Where does TLS terminate? Where does plaintext data appear? And what out-of-connection risks still require controls?"** Answering all four reveals **what HTTPS actually protects and where its boundaries lie**.
