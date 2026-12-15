# HTTP and HTTPS: Web Communication and Protecting Network Data

HTTP (Hypertext Transfer Protocol) is the application protocol used to exchange requests and responses between clients (browsers, mobile apps, API callers) and servers. HTTPS is HTTP transmitted over a connection secured by TLS (Transport Layer Security). Both protocols appear in nearly every Web, API, login, and system administration workflow. For **network security**, understanding HTTP/HTTPS helps analyze traffic, spot eavesdropping or server-spoofing risks, design TLS termination points, and configure appropriate defensive layers.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Place HTTP, HTTPS, TLS, TCP, UDP, QUIC, and IP accurately in the OSI model and TCP/IP stack.
2. Read an HTTP request/response and explain method, URL, headers, body, and status codes.
3. Describe HTTPS connection steps, how digital certificates authenticate servers, and the protection scope of TLS.
4. Distinguish HTTP/1.1, HTTP/2, and HTTP/3, especially their underlying transport protocols.
5. Select protections for cookies, sessions, HTTP headers, reverse proxies, and traffic inspection during troubleshooting.

## 2. Where Does HTTP Sit in the OSI Model?

HTTP is an **Application Layer (Layer 7)** protocol in the OSI model. In the TCP/IP stack, HTTP belongs to the application layer, supported underneath by transport and network components.

| Component | Role | Relationship to HTTP/HTTPS |
| --- | --- | --- |
| OSI / TCP/IP Application Layer | Rules for program-to-program data exchange | HTTP defines requests, responses, methods, headers, statuses, and resource semantics |
| TLS | Encryption, integrity, and endpoint authentication | HTTPS uses TLS to protect HTTP data; TLS does not map rigidly to a single OSI layer |
| TCP (Transport Layer) | Reliable, ordered byte delivery | Common HTTP/1.1 and HTTP/2 run over TCP |
| QUIC over UDP (Transport Layer) | Secure connection and independent multiplexed streams | HTTP/3 uses QUIC; TLS 1.3 is integrated into QUIC connection setup |
| IP (Network Layer) | Packet addressing and routing | Delivers packets across clients, routers, firewalls, and servers |
| Ethernet/Wi-Fi (Data Link Layer) | Frame delivery on local links | Carries IP packets over wired or wireless networks |

Illustrating common stacks:

~~~text
HTTP/1.1 and HTTP/2                 HTTP/3
┌─────────────────────┐             ┌─────────────────────┐
│ HTTP                │             │ HTTP                │
├─────────────────────┤             ├─────────────────────┤
│ TLS (when HTTPS)    │             │ QUIC + TLS 1.3      │
├─────────────────────┤             ├─────────────────────┤
│ TCP                 │             │ UDP                 │
├─────────────────────┤             ├─────────────────────┤
│ IP                  │             │ IP                  │
└─────────────────────┘             └─────────────────────┘
~~~

**Distinction from DNS:** DNS resolves domain names to IP addresses prior to connection, but DNS is a separate protocol from HTTP. Traditional DNS queries can leak domain names; DNS over HTTPS (DoH) or DNS over TLS (DoT) are separate protection mechanisms.

## 3. How Does HTTP Work?

### 3.1. Request–Response Model

A client builds a request specifying the action to perform on a resource—such as listing products, fetching an image, or submitting a form. The server processes it and returns a response with a status code and optional body.

Text-based **HTTP/1.1** example:

~~~http
GET /api/products?page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json
User-Agent: LearningClient/1.0

~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Cache-Control: public, max-age=60

{"items":[{"id":101,"name":"Router"}],"page":2}
~~~

In this example:

- **Method GET** requests a representation of the resource.
- **Path /api/products** identifies the server resource; **query page=2** supplies parameters.
- **Host** specifies the target server hostname, vital when multiple websites share one IP address.
- **Accept** indicates preferred response formats; **Content-Type** describes the response body format.
- **200 OK** signals success; **Cache-Control** guides caching behavior.
- A blank line separates headers from the body. HTTP can transfer text, JSON, images, video, and binary data—not only HTML.

The examples above show HTTP/1.1 text syntax for readability. HTTP/2 and HTTP/3 exchange equivalent information using **binary frames**, rather than transmitting plain-text start lines like HTTP/1.1.

### 3.2. URLs, Methods, and Operation Properties

A URL like **https://shop.example.test:443/api/products?page=2** contains scheme (`https`), hostname, optional port, path, and query. Any fragment after `#` is handled client-side and not sent in standard HTTP requests. With HTTPS, path, query, headers, and body are encrypted in transit; however, the hostname may still be inferred from DNS, IP addresses, or TLS handshake metadata.

| Method | Common Purpose | Safe? | Idempotent? |
| --- | --- | --- | --- |
| GET | Read a resource | Yes | Yes |
| HEAD | Fetch metadata/headers like GET without a response body | Yes | Yes |
| OPTIONS | Query communication capabilities/options | Yes | Yes |
| POST | Submit data for processing, often creating actions or resources | No | Not guaranteed |
| PUT | Create or replace resource state at a specific URI | No | Yes |
| PATCH | Partially modify a resource | No | Not guaranteed |
| DELETE | Request resource deletion | No | Yes |

**Safe** means method semantics do not call for altering application state; **idempotent** means repeating the identical request has the same *intended effect* on server state as executing it once. Idempotent does not mean repeated responses always return the same status code: the first DELETE may return 204, the next 404. Server implementations must still honor these semantics; a poorly written API can mutate data on GET.

### 3.3. HTTP Status Code Groups

| Group / Code | Interpretation | Key Considerations |
| --- | --- | --- |
| 1xx | Informational | E.g., 100 Continue |
| 200, 201, 204 | Success, created, success with no response body | 204 carries no response body |
| 301, 302, 307, 308 | Redirect | 307/308 preserve method on redirect; 301/302 may see clients change POST to GET |
| 304 | Cached content remains valid | Often paired with ETag/If-None-Match or Last-Modified/If-Modified-Since |
| 400, 401, 403, 404, 405 | Bad request, auth needed, forbidden, not found, method not allowed | 401 differs from 403; do not substitute 403 for proper access checks |
| 408, 429 | Request timeout, too many requests | 429 usually accompanies rate-limiting policies |
| 500, 502, 503, 504 | Server error, bad gateway/upstream, unavailable, gateway timeout | Helpful when investigating proxies, load balancers, and apps |

Do not treat status 200 as proof of a secure transaction. An endpoint can return 200 while leaking data due to flawed authorization checks.

### 3.4. Is HTTP Stateful or Stateless?

Fundamentally, HTTP is **stateless**: each request can be understood independently. Applications still build login sessions using cookies, session IDs, tokens, or server-side state stores. This distinction matters for security design: using HTTPS does not guarantee sessions are managed safely.

## 4. What Does HTTPS Add?

On a valid HTTPS connection, TLS provides three main properties:

1. **Confidentiality:** eavesdroppers on the wire cannot directly read HTTP contents.
2. **Integrity:** tampering with protected data in transit is detected.
3. **Server authentication:** the client validates a certificate to verify the peer is authorized for the requested domain under a trusted CA (Certificate Authority) chain.

HTTPS typically uses port **443**; unencrypted HTTP typically uses port **80**. These are defaults, not strict rules—HTTPS can run on port 8443, for instance.

| Criterion | Plain HTTP (usually http://) | HTTPS (https://) |
| --- | --- | --- |
| Network payload content | Readable or modifiable by intermediaries | Encrypted and integrity-checked by TLS |
| Server identity check via certificates | Absent in plain HTTP | Present when the client properly validates certificates |
| Password/cookie sniffing risk | High when sending sensitive data | Greatly reduced in transit |
| Protects against XSS, SQL injection, CSRF, authz bugs | No | Also no; requires separate application-layer defenses |
| Default port | 80 | 443 |

**HTTPS limitations:** TLS protects connections between TLS termination points. It does not guarantee a site's content is benign, completely hide the destination (IP address, sometimes DNS/SNI), stop malware on endpoints, or prevent app-level data leaks after decryption.

### 4.1. Sequence of Visiting an HTTPS Website

Example client accessing `https://portal.example.test`:

~~~mermaid
sequenceDiagram
    participant C as Browser
    participant D as DNS
    participant S as Server / Reverse proxy
    C->>D: Query portal.example.test
    D-->>C: Return IP address
    Note over C,S: HTTP/1.1 or 2: TCP connection
    Note over C,S: HTTP/3: QUIC over UDP
    C->>S: Initiate TLS and propose protocols
    S-->>C: Certificate, security parameters
    Note over C: Verify hostname, CA chain, cert validity
    C->>S: HTTP request inside protected channel
    S-->>C: HTTP response inside protected channel
~~~

Key steps:

1. The client resolves the domain name to a target address (possibly via DNS cache).
2. The client establishes transport connectivity: TCP for standard HTTP/1.1 or HTTP/2; QUIC over UDP for HTTP/3.
3. TLS negotiates algorithms and session keys while presenting the server certificate. The client checks the trusted CA chain, validity period, domain in **Subject Alternative Name (SAN)**, and related validation rules.
4. The client should send sensitive data only after verification succeeds. In HTTP/2 over TLS, protocol selection typically uses **ALPN** (e.g., `h2`); HTTP/3 uses QUIC with ALPN `h3`.
5. HTTP messages traverse the protected channel. In TLS 1.3, session keys derive from key agreement; certificates provide authentication rather than encrypting every HTTP byte with the public key.

If a certificate is expired, mismatches the hostname, or lacks a trusted chain, browsers warn or block access. Bypassing certificate warnings on real systems disables a critical anti-spoofing safeguard.

### 4.2. TLS 1.2, TLS 1.3, and Certificates

- **TLS 1.3** is preferred for modern connections; TLS 1.2 may still be needed for compatibility when hardened securely.
- Legacy SSL, TLS 1.0, and TLS 1.1 should not be enabled on modern public services.
- Certificates require accurate hostnames, valid lifetimes, protected private keys, complete CA chains, and renewal/expiry monitoring.
- **mTLS (mutual TLS)** can be used when *both client and server* verify certificates; this suits certain internal links or partner APIs rather than standard public HTTPS.
- After a reverse proxy or load balancer terminates TLS, the proxy-to-backend link is a **separate hop**: assess and protect that hop, especially across networks or trust boundaries.

## 5. How Do HTTP/1.1, HTTP/2, and HTTP/3 Differ?

| Version | Typical Transport | Key Features | Security / Operational Notes |
| --- | --- | --- | --- |
| HTTP/1.1 | TCP; plus TLS for HTTPS | Text messages, persistent connections, sequential per-connection handling; may open multiple connections | Plain-text requests easy to read when unencrypted |
| HTTP/2 | TCP + TLS in common browsers | Binary frames; multiple streams per connection; HPACK header compression | Multiple streams share one TCP connection, so TCP packet loss can stall streams |
| HTTP/3 | QUIC over UDP with built-in TLS 1.3 | Independent QUIC streams; reduces cross-stream loss impact | Requires firewall/monitoring rules for UDP; tools watching only TCP/443 may miss traffic |

Notes:

- HTTP/2 has an unencrypted **h2c** mode in certain environments, but standard browsers use HTTP/2 over HTTPS.
- HTTP/3 builds on QUIC and mandates corresponding cryptographic protection; it is not merely HTTP/2 moved to UDP.
- HTTP/3 can be advertised via **Alt-Svc** or compatible discovery; clients can fall back to HTTP/2 or HTTP/1.1 when HTTP/3 is unavailable.
- HTTP version does not enforce access rights or application logic security; authorization, logging, and rate limiting remain mandatory.

## 6. Common Security Headers and Mechanisms

### 6.1. Cookies and Login Sessions

A server may return:

~~~http
Set-Cookie: session_id=<opaque_value>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

| Attribute | Meaning | Limitations |
| --- | --- | --- |
| Secure | Browser sends cookie only over secure connections (with some local exceptions) | Does not encrypt the cookie in storage or at the server |
| HttpOnly | Page JavaScript cannot directly read the cookie | XSS can still trigger requests on the user's behalf |
| SameSite=Lax/Strict | Restricts certain cross-site cookie transmissions | Does not fully replace CSRF defenses |
| Path and Domain | Controls scope where cookie is sent | Must be tightly scoped to avoid unintended session sharing |
| Max-Age / Expires | Sets cookie lifetime | Server-side sessions still need expiration and revocation |

Never pass session IDs, access tokens, or passwords in URL query strings, as URLs appear in browser history, proxy logs, monitoring tools, and shared links. Use appropriate token lifetimes, rotate/revoke as needed, and verify authorization **on every request**.

### 6.2. HSTS and HTTP-to-HTTPS Redirects

Websites often redirect `http://` to `https://`. However, the initial HTTP request can still be tampered with by an intermediary. **HTTP Strict Transport Security (HSTS)** instructs browsers to prefer HTTPS on subsequent visits after receiving a valid policy over HTTPS.

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

This example enforces the policy for one year across subdomains. Enable **includeSubDomains** only after verifying all relevant subdomains support HTTPS; evaluate carefully before submitting to **HSTS preload** lists. An HSTS header sent over plain HTTP cannot establish a trusted HSTS policy; preloading can protect even the very first visit in supporting browsers.

### 6.3. Other Security Headers

| Header | Purpose | Misconceptions to Avoid |
| --- | --- | --- |
| Content-Security-Policy | Restricts allowed script, style, and resource origins; helps mitigate XSS impact | Does not replace input validation and output encoding |
| X-Content-Type-Options: nosniff | Curbs browser MIME-type sniffing | Not a malware scanner |
| Cache-Control: no-store | Instructs caches not to store responses, useful for sensitive data | Does not purge copies already written to logs or apps |
| Referrer-Policy | Controls how much Referer info is sent across navigations | Does not replace keeping secrets out of URLs |
| Access-Control-Allow-Origin | Declares origins permitted by browser CORS to read responses | **CORS is not** an API authentication or authorization mechanism |

Example response containing personal data:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
X-Content-Type-Options: nosniff

{"userId":42,"displayName":"Example User"}
~~~

For browser-called APIs, combine allowlisted CORS origins, CSRF protections when using cookie auth, and independent backend authentication/authorization.

## 7. Threat Analysis: What Does HTTPS Solve?

| Scenario | Risk | Mitigations and Scope |
| --- | --- | --- |
| Stranger sniffing on Wi-Fi | Reads passwords, sessions, or payloads over plain HTTP | Valid HTTPS/TLS hides payload contents and detects tampering in transit |
| Attacker spoofs server or injects responses | Credential theft, page tampering | Verify certificates, hostnames, and HSTS; never ignore TLS warnings |
| Connection downgraded to HTTP | Exposes requests prior to HTTPS upgrade | HSTS, preload where suitable, always use HTTPS URLs for sensitive paths |
| Session cookie abused | Account takeover if cookie leaks or is stolen | Secure, HttpOnly, SameSite, timeouts, CSRF protection, session revocation |
| XSS, SQL injection, broken authorization | Data loss inside the app despite proper TLS | Output encoding, parameterized queries, server-side authz checks, CSP |
| TLS ends at load balancer, plain HTTP to backend | Data exposed on proxy–backend hop | Protect internal networks, segment, harden proxies, use TLS/mTLS across hops when needed |
| Firewall inspects only TCP/443 | Blind to HTTP/3 over UDP/443 | Add policy and monitoring for QUIC/UDP aligned with security goals |
| Logs store URLs, cookies, Authorization headers | Secrets leak via monitoring systems | Mask/redact sensitive data; restrict log access and retention |

A common point of confusion: HTTPS encrypts **exchanged content**, but does not guarantee hiding all traffic metadata. IP addresses, packet sizes, timing, and sometimes domains via DNS/SNI remain observable. Mechanisms like DoH/DoT or Encrypted ClientHello (ECH) reduce some exposure where supported, without providing complete anonymity.

## 8. Role of HTTP/HTTPS in Network Defense Architecture

A real system often includes users, firewalls, WAFs, reverse proxies, and multiple backends:

~~~mermaid
flowchart LR
    C[Browser or App] -->|HTTPS| F[Firewall / WAF]
    F -->|HTTPS| P[Reverse proxy / Load balancer]
    P -->|Internal HTTP or HTTPS| A[Application API]
    A --> D[(Database)]
~~~

In this diagram, a network firewall filters by IP/port without decrypting HTTP. A WAF can only inspect HTTP contents when placed at a TLS termination point or authorized to decrypt. If the WAF terminates TLS and re-encrypts to the reverse proxy, the WAF–proxy link is a separate TLS hop to configure and monitor.

In such architectures, explicitly answer:

1. **Where does TLS terminate?** If at the reverse proxy, the segment behind the proxy needs protections commensurate with network segmentation and data sensitivity.
2. **Who authenticates and authorizes?** Firewalls/WAFs filter traffic, yet the application remains responsible for deciding which user can access which resource.
3. **Which headers are trusted?** Forwarding headers like `X-Forwarded-For` and `X-Forwarded-Proto` should only be trusted when controlled by trusted proxies; never trust values supplied directly by clients.
4. **Where is monitoring placed?** With end-to-end encryption, intermediate network appliances mostly see metadata. Reading HTTP logs requires telemetry at TLS termination points or inside authorized applications.
5. **Where are trust boundaries?** Segment public systems, internal APIs, administration, and data; apply least privilege, rate limiting, and anomaly detection.

HTTPS is a vital transport protection layer, but must work alongside firewalls, IDS/IPS, WAFs, identity management, DNS protection, and secure network design to form defense in depth.

## 9. Hands-on Connection Inspection Practice

The commands below use public website **example.org** for illustration. Output varies with server, network, and tool versions; do not assume exact status codes or negotiated versions beforehand.

### Lab A: Inspecting Headers and Redirects

~~~bash
curl -I http://example.org
curl -I https://example.org
curl -IL http://example.org
~~~

Observe:

- Is the response status line 2xx, 3xx, or 4xx?
- If redirected, which URL scheme does the **Location** header point to?
- Are **Strict-Transport-Security**, **Cache-Control**, or other security headers present?
- **-I** sends a HEAD request; **-L** follows redirects. Not all servers configure identical redirects or HSTS headers.

### Lab B: Checking TLS and HTTP Version

~~~bash
curl -vI https://example.org
curl --http1.1 -I https://example.org
curl --http2 -I https://example.org
~~~

Read verbose output to check certificate verification, TLS version, and HTTP protocol negotiated if shown. Depending on build, `curl` may lack HTTP/2 or HTTP/3 support; client-side lack of support does not prove a server fault. Avoid sharing verbose logs containing cookies, tokens, or internal details.

### Lab C: Reading Traffic in Wireshark

On traffic you generated or are authorized to inspect, try display filters:

~~~text
http
tls
tcp.port == 443
udp.port == 443
quic
~~~

Compare three cases:

1. Unencrypted HTTP/1.1: request lines and many headers are visible unless protected at another layer.
2. HTTPS over TCP: TCP connections and partial TLS handshake details are visible, while URL paths, cookies, and bodies inside TLS are unreadable.
3. HTTP/3: UDP/QUIC appears; filtering only TCP/443 misses part of modern HTTPS traffic.

In browser Developer Tools, the endpoint user can still inspect decrypted methods, statuses, headers, and response bodies received by the browser. This does not contradict the fact that passive network eavesdroppers cannot read TLS-encrypted traffic.

## 10. Troubleshooting Scenarios

**Scenario 1 — Browser warns certificate does not match domain name.** Compare the visited hostname with certificate SANs, virtual host settings, and reverse proxy configs. Never tell users to click past warnings to log in.

**Scenario 2 — HTTPS page loads partially.** Check for *mixed content*: an HTTPS page loading scripts, images, or assets over HTTP. Upgrade asset URLs to HTTPS and review CSP; browsers may block mixed active content.

**Scenario 3 — 502 or 504 errors behind a reverse proxy.** Inspect upstreams, internal DNS, ports, response latency, firewalls, and inter-hop TLS. These usually reflect proxy–backend communication issues, not proof of a client-side certificate error.

**Scenario 4 — HTTP/2 works while HTTP/3 fails.** Check client/server QUIC support, UDP/443 policies, firewalls, and protocol advertisement. Clients may fall back automatically to HTTP/2 or HTTP/1.1.

**Scenario 5 — API uses HTTPS, yet users can view others' data.** Audit authorization across every API and data object. This is an application-layer authorization flaw; TLS only protects transport to the API.

## 11. Knowledge Check and Application

**Question 1.** Does HTTPS mean all data between the browser and database is encrypted?

*Hint:* Not necessarily. HTTPS protects hops using TLS. Check where TLS terminates and how the application connects to backends and databases.

**Question 2.** Why is GET generally considered idempotent while POST is not guaranteed idempotent?

*Hint:* Reading the same resource repeatedly creates no additional intended side effect; POST can create another order or transaction each time. An API can add idempotency keys to POST, which is an application-level mechanism.

**Question 3.** If you capture UDP/443 packets, can you conclude they are HTTP/3?

*Hint:* No. Port numbers are merely hints; you need QUIC identification and, where available, application-negotiation context.

**Question 4.** Why are Secure and HttpOnly flags on cookies insufficient to stop session hijacking?

*Hint:* Risks remain from CSRF, XSS executing actions on the user's behalf, server-side session leaks, non-expiring tokens, or authorization flaws; coordinated defenses are needed.

**Design exercise.** An enterprise runs a public website, an order-processing API, and an internal data service. Diagram the hops from browser through reverse proxy to API; mark TLS termination points, authentication/authorization enforcement, firewall/WAF placement, and log collection points. Propose how to detect certificate errors, bad redirects, anomalous access, and 5xx API errors while keeping secrets out of logs.

## 12. Key Takeaways

- **HTTP** defines application-layer request–response semantics; **HTTPS** uses TLS to protect HTTP messages in transit.
- **HTTP/1.1 and HTTP/2** typically run over TCP; **HTTP/3** runs over QUIC/UDP using TLS 1.3.
- HTTPS provides confidentiality, integrity, and server authentication when certificates are validated; it does not replace authorization, XSS/CSRF defenses, session management, or backend security.
- HSTS, Secure/HttpOnly/SameSite cookies, CSP, and hardened TLS configurations are complementary layers addressing distinct threat classes.
- When investigating traffic, determine **HTTP version, TLS termination hops, transport ports/protocols, trust boundaries, and app logs** before concluding root causes.
