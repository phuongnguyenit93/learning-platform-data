# Configuring Proxies Across Multiple Intermediate Layers: Trust Boundaries, Routing, and Security

## 1. Why Is a Multi-Proxy Chain Harder Than a Single Reverse Proxy?

An enterprise website rarely consists simply of **client → application server**. An actual request path might look like:

```text
Browser / Mobile App
    ↓ Internet
CDN / DDoS protection
    ↓
WAF / API gateway
    ↓
Public load balancer
    ↓
Internal ingress / reverse proxy
    ↓
Service mesh / sidecar
    ↓
Backend application
    ↓
Database / internal service
```

Each component can **forward traffic, terminate TLS, alter the source address, translate HTTP versions, add or remove headers, load-balance, and enforce security policies**. If layers disagree on how to interpret a request, the system can suffer both **operational failures** and **security vulnerabilities**.

For example: the CDN records the customer's IP in `X-Forwarded-For`; ingress trusts a header value injected by the client; the application relies on that "client IP" to skip MFA for an admin group. Even though the link has TLS and a WAF, the **identity decision at the application remains wrong**.

Within the **SECURITY_NETWORK_SECURITY** module, this topic ties directly to **firewalls, network segmentation, TLS/mTLS, VPNs, IDS/IPS, DNS, intrusion monitoring, threat modeling, and defense-in-depth architectures**. Understanding proxy chains helps organizations know **which information is trustworthy, which hops are authenticated, and which layer is responsible for enforcement**.

### Learning Objectives

After this lesson, learners will be able to:

1. Accurately diagram **hops**, protocols, and **trust boundaries** across client, CDN, WAF, load balancer, ingress, mesh, and application.
2. Configure and explain **`X-Forwarded-For`, `Forwarded`, `X-Forwarded-Proto`, `Host`, SNI, and PROXY protocol** according to trusted sources.
3. Design **per-hop TLS/mTLS**, prevent direct-origin bypass, and enforce authentication and authorization in the proper locations.
4. Avoid **HTTP request desynchronization, header spoofing, incorrect redirects/cookies, cache poisoning**, and policy drift between proxies.
5. Establish verifiable **timeouts, retries, health checks, connection pooling, observability**, and rollout procedures.

## 2. Distinguishing Forward Proxy, Reverse Proxy, Gateway, and Load Balancer

| Component | Who Typically Uses It Actively? | Common Responsibilities | Security Perspective |
|---|---|---|---|
| **Forward proxy** | client or enterprise configuring outbound paths | egress control, caching, filtering, access logs | authenticate proxy users, prevent unauthorized destination access, protect metadata |
| **Reverse proxy** | client accessing a service hostname; proxy sits in front of backends | routing, TLS termination, header normalization, caching | protect origin and enforce trust policy |
| **L4 load balancer** | client connecting to a service address | distribute TCP/UDP flows across backends | often lacks full HTTP awareness; may use PROXY protocol |
| **L7 load balancer** | client sending HTTP/gRPC requests | host/path/header routing, retries, TLS termination | requires strict parsing, anti-spoofing, and semantic preservation |
| **CDN/edge** | Internet users reaching the nearest edge | caching, TLS, DDoS/bot mitigation, HTTP/3 | edge is the public trust boundary; do not assume the origin is hidden |
| **WAF/API gateway** | HTTP/API traffic | request inspection, policy, authentication/rate limiting if supported | effectiveness depends on **termination hop and parser** |
| **Ingress controller** | routing traffic into a cluster | mapping host/path to services/pods | depends on Kubernetes RBAC, ingress policies, and network segmentation |
| **Service mesh sidecar/gateway** | workload-to-workload | mTLS, service identity, traffic policies, and telemetry | workload identity and authorization require explicit configuration |

**Labels describe functions, not necessarily separate boxes.** A single product can act as CDN, WAF, and load balancer simultaneously. An L4 LB can preserve end-to-end TLS; an L7 proxy typically terminates and opens a separate HTTP/TLS connection. When auditing, inspect the **actual deployed state**, never infer from component names.

### 2.1. One Request Spans Multiple Connection Sessions

Hypothetical example:

```mermaid
flowchart LR
    U["Client<br/>192.0.2.30"] -->|"HTTPS / h3"| CDN["CDN / WAF"]
    CDN -->|"HTTPS / h2"| LB["L7 load balancer"]
    LB -->|"HTTPS / h2"| IN["Internal ingress"]
    IN -->|"mTLS / h2"| APP["Application"]
    APP -->|"mTLS"| DB[("Internal service / DB")]
```

The IP `192.0.2.30` belongs to the RFC 5737 documentation range, **not a real user address**. Each arrow represents a **separate hop**, potentially using a different protocol or certificate. If the CDN→LB leg opens a new TLS connection, the browser's TLS session **terminated at the CDN**; these hops cannot be called a single end-to-end TLS session.

## 3. Map Trust Boundaries Before Editing Configurations

A **trust boundary** is where information or a request transitions from one trust level to another. Across a proxy chain, clearly document:

- **Who connects directly (socket peer)?** Internet client, CDN egress, internal LB, or pod?
- **Who can alter HTTP headers?** Clients can self-send almost any header; a trusted edge can **strip and regenerate** them.
- **Who authenticates the connection?** TLS server auth, mTLS, network allowlists, or service identity?
- **Who decides routing?** DNS, SNI, HTTP `Host`/`:authority`, path, ingress rules, or service discovery?
- **Who authenticates users and grants permissions?** IdP, WAF/API gateway, application, or workload policy?
- **Which hop logs and tracks sessions?** CDN, LB, ingress, sidecar, app, or IDS/IPS?

### 3.1. Per-Hop Contract Table

| Hop | Transport & TLS | Trusted Information | Responsibilities |
|---|---|---|---|
| Client → CDN | HTTPS/TLS or QUIC/TLS | only **self-verified** info from client; inbound headers untrusted | basic request validation, header sanitization, bot/DDoS protection |
| CDN → WAF/LB | TLS/mTLS per design | peer is CDN **if authenticated**, CDN-generated headers per contract | protect origin, establish client IP |
| LB → ingress | private network + TLS/mTLS when required | peer is controlled LB | virtual host selection, routing, metadata normalization |
| Ingress → backend | TLS/mTLS or mesh transport | service identity/route proven by ingress/mesh | service access policy, accurate forwarding |
| Backend → DB | TLS/mTLS, database auth | service identity and application principal | data-level authorization |

**"Trusting an internal subnet" does not automatically mean trusting all headers.** A compromised host on the same subnet can craft arbitrary `X-Forwarded-For`, `X-Forwarded-Proto`, or `X-Forwarded-Host` values. Trust must be bound to the **exact peer, connection path, and protected control plane**.

### 3.2. Sources of Truth

- **TLS endpoint:** authoritative for certificate, TLS version, ALPN, and peer identity on that hop.
- **Receiving gateway:** authoritative for the socket peer and parsed request.
- **Trusted edge:** authoritative for client metadata observed at the Internet boundary.
- **IdP/application:** authoritative for user/service principal authentication and action authorization.
- **IPAM/DHCP/NAT/VPN logs:** authoritative for binding an IP to a session at a specific **timestamp and network scope**.

Never collapse all sources into a single `client_ip` string and treat it as an immutable user ID.

## 4. Which IP Address Is the "Client IP" Through Multiple Proxies?

Suppose:

```text
Client:           192.0.2.30
CDN egress:       198.51.100.20
Internal LB:      10.20.0.11
Ingress:          10.20.0.12
Application:      10.20.1.8
```

These are **example addresses**; `192.0.2.0/24` and `198.51.100.0/24` are reserved for documentation. At the backend application, the **TCP source IP** may be `10.20.0.12` (ingress), **not** `192.0.2.30`.

If the application needs the original Internet source for abuse analysis or rate limiting, the proxy chain requires a protected **address-forwarding contract**:

1. The **first public boundary** identifies the true peer it observes.
2. The edge **strips or normalizes** all untrusted inbound client IP headers.
3. Downstream proxies accept metadata only from **authenticated, trusted-configured hops**.
4. The backend uses the normalized client IP for appropriate purposes; **never treat it as user identity**.

### 4.1. An IP May Just Be an Upstream Proxy

If a user connects through a VPN, forward proxy, mobile CGNAT, or corporate proxy, the address seen by the CDN is that system's **egress IP**, not uniquely identifying a device or individual. Attribution requires **timestamps, ports, session IDs, and authoritative logs** from the network operator.

**The client IP observed at the edge is a connection attribute**, not forensic proof or personal authentication.

## 5. `X-Forwarded-For` (XFF): Address Chains and Spoofing Risks

`X-Forwarded-For` is used by many proxies to pass client and intermediate proxy addresses. Example chain:

```http
X-Forwarded-For: 192.0.2.30, 198.51.100.20, 10.20.0.11
```

In many deployments, addresses on the **left** are closer to the client, while proxies append the peer they received on the **right**. However, this chain is **not natively authenticated by TLS**, and **no central authority guarantees** every hop follows identical rules.

### 5.1. Why Taking the Leftmost Address Is Wrong

An Internet client can send:

```http
X-Forwarded-For: 10.0.0.9
```

If the edge merely appends the IP it sees, the backend receives a chain containing a **client-forged value**. If the application always picks the "first address," it maps the client to `10.0.0.9`, corrupting:

- IP-based rate limiting or abuse detection.
- Auditing and forensics.
- Geo-risk assessment.
- Header-based network allowlists.
- Step-up MFA triggers if poorly designed.

**Never use raw `X-Forwarded-For` to bypass authentication or grant privileges.**

### 5.2. Two Models to Consider

**Model A — Edge normalization:** at the public trust boundary, the edge **deletes client-sent XFF values** and creates a fresh header containing only the peer IP observed by the edge. Subsequent proxies either append their own hop info per contract or forward a dedicated, protected **canonical client IP** field.

**Model B — Trusted proxy chain:** if the edge must preserve a multi-hop appended chain, each proxy **trusts only addresses arriving from a list of trusted peers**; parsing typically walks **right-to-left** and stops at the first address outside the trusted proxy set. Exact semantics depend on the product, topology, NAT, and whether each hop appends or resets.

**Do not substitute an illustrative algorithm for your framework/proxy's native configuration.** Misjudging trusted hop counts, subnet ranges, alternate non-CDN paths, or IPv6 handling will yield wrong client addresses.

### 5.3. Implementation Rules

- Verify the **actual connection source IP** before trusting headers.
- Keep trusted proxy lists **minimal and aligned with real network paths**; never mark all RFC1918 space or `0.0.0.0/0` as trusted.
- If the public edge **overwrites** the header, ensure the application has zero **direct-origin bypass** paths.
- Never rely on stale CDN IP lists; automate sync when providers publish changes, paired with review.
- When an address cannot be verified, record **unknown/untrusted** rather than fabricating a seemingly precise client IP.

## 6. Standardized `Forwarded` Header Under RFC 7239

**RFC 7239** defines the `Forwarded` header with parameters such as `for`, `by`, `host`, and `proto`. Example:

```http
Forwarded: for=192.0.2.30;proto=https;host=app.example.com
```

Across multiple proxies, comma-separated **forwarded-elements** can appear:

```http
Forwarded: for=192.0.2.30;proto=https, for=198.51.100.20;proto=https
```

For IPv6, values must follow **correct RFC syntax**, typically requiring quotes and brackets:

```http
Forwarded: for="[2001:db8::1234]";proto=https
```

`2001:db8::/32` is reserved for documentation. `Forwarded` may also carry **obfuscated identifiers** or `unknown`; not every `for` value is a parseable IP address.

### 6.1. Is `Forwarded` Inherently More Trustworthy Than XFF?

**No.** Its syntax is better standardized, yet it remains **HTTP metadata that any client can supply**. Trust it only when **created or normalized** by an authoritative proxy over a controlled hop. Any system receiving both `Forwarded` and `X-Forwarded-*` must enforce a **single precedence rule**, preventing different components from picking conflicting sources.

### 6.2. Parser Requirements

- Correctly parse multiple elements, quotes, escapes, IPv4/IPv6, and `unknown` tokens.
- Cap length and element counts to prevent log flooding or resource exhaustion.
- Never infer a client IP from an unparseable string.
- Never trust `host` or `proto` from unauthenticated sources.
- Store **raw values** when needed for investigation alongside a **normalized value** carrying an explicit trust status, while protecting sensitive data.

## 7. `X-Real-IP`, Vendor Headers, and Canonical Client IP

Beyond XFF and `Forwarded`, some proxies emit `X-Real-IP` or proprietary headers conveying the observed client IP. No universal rule guarantees `X-Real-IP` is more accurate than `X-Forwarded-For`.

To minimize drift:

1. Select **one canonical client-IP field** at the entry to your trusted zone.
2. Populate it only after verifying the **source peer** and normalizing prior-hop metadata.
3. **Overwrite** untrusted headers at the public edge.
4. Never allow applications to pick opportunistically among three headers depending on whichever is non-empty first.
5. Log the canonical field's provenance and **proxy chain version** if available.
6. Where IP rate limiting is needed, enforce it at the **edge**, where peer observation is most reliable, while still accounting for NAT/CGNAT.

### 7.1. Many Applications Feature a "Trust Proxy" Switch

Frameworks commonly provide options equivalent to "trust proxies," "forwarded headers," "known proxies," or "forward limit." Naming and semantics differ across ASP.NET Core, Spring/Tomcat, Express, Django, Rails, and ingress controllers.

Enabling **"trust all proxies"** on an Internet-facing service lets clients forge scheme, host, and IP. Instead, explicitly configure **trusted hop addresses, header sources, and connection scopes** matching the real architecture, then run negative tests with spoofed headers.

## 8. Connection-Layer PROXY Protocol: Different from HTTP Headers

**PROXY protocol** allows a proxy/load balancer to prepend source/destination connection metadata to the backend at the **start of a connection** using an agreed format (text or binary versions). It is typically used when an **L4 load balancer** forwards TCP connections and the backend requires source metadata.

Differences from HTTP `X-Forwarded-For`:

| Property | X-Forwarded-For / Forwarded | PROXY Protocol |
|---|---|---|
| Layer | metadata inside HTTP request headers | metadata preamble at connection start before app payload |
| Used by | HTTP proxies/ingress/backends | L4 load balancers, supporting listeners |
| Present on all connections? | only when HTTP components insert/read it | **sender and receiver configurations must match** |
| Self-authenticates peer? | no | **no**; requires trusted transport/peer |
| If client sends forged data | header can be spoofed | public listener accepting PROXY protocol from any peer risks spoofing |
| Directly conveys HTTP Host/URL? | can carry extra metadata | connection-focused; does not replace Host, TLS, or app identity |

**Never open a PROXY-protocol listener to untrusted Internet clients.** Enable it exclusively on connections from **controlled load balancers**, backed by firewalls/ACLs/mTLS or appropriate path authentication.

### 8.1. Common Pitfalls

- Load balancer sends PROXY v2 while backend expects plain TCP/TLS → handshake fails.
- Backend expects PROXY headers, but health checks omit them → false-negative health failures.
- An L7 proxy forwards parsed HTTP while the backend parses it as PROXY protocol → layer mismatch.
- Internal tests succeed, yet an alternate path **bypasses the LB**, feeding untrusted metadata.

**PROXY protocol does not replace application authentication or certificate verification**; it merely relays metadata from a **proxy you have chosen to trust**.

## 9. Scheme and Host: `X-Forwarded-Proto`, `X-Forwarded-Host`, `Host`

An application behind TLS termination may receive **plain HTTP** or a distinct TLS leg from the reverse proxy. Inspecting only the local socket can mislead frameworks into thinking the original client used `http://` instead of `https://`.

Common fields:

- `X-Forwarded-Proto: https` — external scheme observed by the trusted proxy at the defined boundary.
- `X-Forwarded-Host: app.example.com` — original hostname if the proxy is designed to preserve it.
- `Forwarded: proto=https;host=app.example.com` — standardized syntax.
- HTTP/1.1 `Host` or HTTP/2/3 `:authority` — request authority.

### 9.1. Failures Caused by Misplaced Trust

| Faulty Attribute | Symptom | Risk |
|---|---|---|
| Scheme misread as `http` | HTTP/HTTPS redirect loop | availability loss, mixed content |
| Spoofed `X-Forwarded-Proto` | app misjudges whether request is secure | broken `Secure` cookies, redirects, OAuth URLs |
| Unchecked `Host` | app uses client-supplied hostname in links | **Host-header poisoning**, malformed password-reset emails |
| Unconditionally trusted `X-Forwarded-Host` | callbacks or absolute URLs point to external domains | phishing, cache poisoning, token leakage depending on app |
| Altered origin host/port | SSO redirect URI mismatch | login failures or invalid redirect paths |

**TLS on one hop does not guarantee a client-supplied `X-Forwarded-Proto` is truthful.** Only trusted gateways are responsible for setting it based on the **actual connection leg at the designated public boundary**.

### 9.2. Canonical Public URLs Should Be Config-Driven

For sensitive workflows, rather than generating password-reset links from an untrusted `Host` header, configure an explicit **canonical external origin**:

```yaml
# Conceptual example, not a real application config file
service: customer-portal
external_origin: "https://app.example.com"
allowed_hosts:
  - app.example.com
trusted_ingress:
  - internal-ingress-service-identity
require_https_external: true
```

The rule is **hostname allowlist + controlled ingress path + approved canonical origin**. Headers provide supplementary context, not client authority to dictate site naming.

## 10. SNI, TLS Certificates, and ALPN per Hop

Each reverse proxy can operate via:

1. **TLS pass-through**: forwards TCP without terminating TLS, per L4/SNI routing design.
2. **TLS termination**: verifies/decrypts requests at the proxy.
3. **TLS re-encryption**: opens a **fresh TLS connection** to upstream.
4. **mTLS**: mutually authenticates both peers over a controlled leg.

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as CDN / WAF
    participant I as Internal ingress
    participant A as Backend application
    C->>E: TLS/QUIC, SNI app.example.com, ALPN h3
    Note over C,E: Browser verifies edge certificate
    E->>I: TLS/TCP, SNI ingress.internal.example.com, ALPN h2
    Note over E,I: Edge verifies ingress certificate
    I->>A: mTLS/TCP, ALPN h2 or http/1.1
    Note over I,A: Ingress verifies backend service identity
```

**Client TLS does not pass transparently across terminating hops.** Therefore:

- The edge certificate must be valid for user-facing hostnames.
- When acting as TLS client to the origin, the edge must verify the origin's **issuer, SAN, hostname, validity, and policy**.
- When ingress connects over TLS to backends, it must validate **backend identity**, not merely turn on encryption.
- Under mTLS, servers must verify the **permitted client identity**; being signed by any CA in the trust bundle does not suffice for authorization.
- **ALPN is negotiated independently per connection**: clients may speak `h3`, while origin speaks `h2`.

### 10.1. Is a Plaintext Hop Ever Acceptable?

Evaluate against your threat model, network isolation, compliance, and policy enforcement capability. Internal plaintext is not automatically safe; sidecars, hypervisors, shared clusters, or multi-zone transit can expose sensitive payloads.

**Never disable upstream certificate verification** simply to bypass PKI errors. Fix the trust store, SNI, SAN/chain, and actual listener; options equivalent to `insecureSkipVerify` or `proxy_ssl_verify off` are not sustainable production fixes.

## 11. Protecting the Origin from CDN/WAF Bypass

A frequent architectural flaw: users normally traverse the CDN/WAF, yet the **origin IP or hostname remains publicly reachable**, allowing direct connections that bypass all edge controls.

```text
Intended path:
Internet → CDN/WAF → Origin firewall → Internal LB → Application

Unintended path:
Internet ────────────────────────→ Origin public listener
                                     (bypasses CDN/WAF)
```

### 11.1. Defense Layers

- **Origin network ACLs/security groups** permit traffic exclusively from approved **CDN, private tunnel, or upstream** addresses/paths.
- Where supported, enforce **authenticated origin pulls/mTLS** or strong origin authentication proving the caller is the authorized edge.
- Origin services expose zero unintended management hostnames/ports; maintain an **inventory** covering alternate hostnames and IPv6.
- Verify **WAF/bot/rate-limit policy parity** across every access path to the app, not only the primary hostname.
- Manage CDN provider IP ranges and certificates/credentials through an audited lifecycle.
- Audit staging/DR/alternate regions so they do not create **secondary bypass paths**.

### 11.2. Is an IP Allowlist Sufficient?

IP allowlists narrow the allowed source network range, yet fail to provide **per-tenant, per-app, or per-request** authentication on multi-tenant provider infrastructure. If the threat model warrants it, pair them with **protected mTLS/secret-based origin auth, signed requests, or private connectivity**. Never rely on easily forged HTTP headers like `X-Origin-Trusted: yes` as proof of CDN origin authentication.

**DNS is not an access control.** Hiding an origin IP from DNS does not stop direct connections if that IP remains publicly reachable.

## 12. Normalizing Headers at the Internet Boundary

Client headers are **not trustworthy merely because they start with `X-Forwarded`**. The public edge should enforce clear rules:

1. **Strip/overwrite** fields the edge is authoritative for initializing: client IP, external scheme/host, and request ID where needed.
2. **Validate `Host`/`:authority`** against served hostnames; reject anomalous values per policy.
3. Normalize or reject **syntactically invalid** requests before forwarding upstream.
4. Cap **header counts/sizes, URI lengths, bodies**, and read timeouts commensurate with legitimate clients.
5. Avoid forwarding wrong-layer **hop-by-hop headers**.
6. Prevent trusted metadata from retaining untrusted client input merely because an upstream proxy appended to the tail.
7. Log **normalized values and trust provenance** without leaking tokens/cookies.

### 12.1. Fields Requiring Explicit Policy

| Field | Risk Without Normalization |
|---|---|
| `X-Forwarded-For` / `Forwarded` | IP spoofing, rate-limit/log deception |
| `X-Forwarded-Proto` | redirect loops, broken Secure cookies, callbacks |
| `X-Forwarded-Host` / `Host` | host-header poisoning, cache confusion, forged links |
| `X-Request-ID` | oversized/malformed injection, correlation confusion |
| `X-Forwarded-Prefix` | broken paths, redirects, routing |
| `Authorization` | bearer token leakage into logs or unauthorized services |
| `Cookie` / `Set-Cookie` | scope/session confusion, data leakage |
| `Traceparent` / `Tracestate` | untrusted trace context, telemetry noise |
| `Content-Length` / `Transfer-Encoding` | framing ambiguity across differing parsers |
| `Connection` / `Upgrade` | hop-by-hop semantic errors or WebSocket issues |

Each header has a distinct **source, owner, consumer, and control**; do not invent a single generic "global sanitize" and assume it suffices.

## 13. Hop-by-Hop vs. End-to-End Headers During HTTP Version Translation

Certain HTTP fields apply **only to a single connection/hop** and must not be forwarded as end-to-end metadata. Key fields include `Connection` and any header names it lists; in HTTP/1.x, common hop-by-hop headers include `Keep-Alive`, `Proxy-Authenticate`, `Proxy-Authorization`, `TE`, `Trailer`, `Transfer-Encoding`, and `Upgrade`.

**Exact lists and handling depend on standards context and HTTP version**: avoid blind rules like "delete every header named X" without honoring protocol exceptions such as compliant `TE: trailers` in HTTP/2. Proxies must **parse and obey HTTP/1.1, HTTP/2, and HTTP/3 semantics** per hop.

### 13.1. HTTP/2 and HTTP/3 Differ on the Wire from HTTP/1.1

- HTTP/2 uses **binary frames, multiplexing, and HPACK**.
- HTTP/3 uses **QUIC streams and QPACK**, typically over UDP/443.
- Pseudo-headers such as `:method`, `:scheme`, `:authority`, and `:path` follow different rules than HTTP/1.1 request lines.
- A proxy translating **h3 → h2 → h1** must construct a valid representation for each hop.

**Never blindly copy raw HTTP/1.1 bytes into an HTTP/2 stream** or expect `Transfer-Encoding: chunked` to traverse all versions verbatim. Proper translation belongs to a well-implemented, tested HTTP proxy stack.

### 13.2. HTTP Request Smuggling / Desynchronization

If two proxy layers **disagree on request boundaries**, or handle duplicate/malformed headers differently, a single byte stream can be interpreted inconsistently between frontend and backend. Depending on conditions, consequences can include policy bypass, cache poisoning, misrouting, or cross-session impact.

Defenses:

1. Keep **HTTP parsers** patched across WAF, gateway, ingress, and applications.
2. Reject malformed or **framing-ambiguous** requests instead of trying to "guess intent."
3. Ensure frontend and backend agree strictly on `Content-Length`, `Transfer-Encoding`, and duplicate headers.
4. Normalize `Host`/`:authority`, paths, and encodings prior to routing/access decisions.
5. Test protocol translation across real h2/h3 frontends paired with h1 backends.
6. Compare WAF/rate-limit enforcement for **identical request semantics** across HTTP versions.

You do not need to send malicious smuggling traffic to third parties to learn this topic; use **approved test suites in a lab environment** and controlled parser negative tests.

## 14. Paths, Prefixes, and URL Rewrites Across Proxy Layers

When a reverse proxy mounts an app under a prefix like `https://app.example.com/reports/` while the backend serves `/`, the proxy may rewrite:

```text
Public URL:   /reports/dashboard
Ingress path: /reports/dashboard
Backend path: /dashboard
```

Bugs arise when the **WAF, ingress, application, authorization middleware, and cache** disagree on whether pre-rewrite or post-rewrite paths are authoritative.

### 14.1. Configuration Rules

- Explicitly document **original path**, normalized path, rewritten path, and which component applies rewrites.
- Trust `X-Forwarded-Prefix` only from authenticated proxies; never let clients dictate mount points.
- Specify handling for **trailing slashes, URL encoding, percent decoding, case sensitivity, and path segments**.
- Enforce routing and authorization against the **exact same canonical normalized path**.
- Verify absolute redirects, relative links, static assets, API URLs, and cookie paths post-rewrite.
- Enforce explicit policies on admin routes instead of relying on "obscure paths" as protection.

### 14.2. A Common Logic Flaw

The WAF checks `/admin` on the external URL while ingress rewrites `/internal/admin` to `/admin` on the backend. Without a canonical path model, the two layers evaluate **two different resources**.

**Never assume every tier sees the same URL.** Include **routing tables and rewrite rules** in security testing, not just functional tests.

## 15. Redirects, HSTS, Cookies, and SSO Through Proxy Chains

### 15.1. HTTPS Redirects and Scheme

If TLS terminates at the edge and the backend receives HTTP from ingress, frameworks may emit `Location: http://...` based on the local socket scheme, pushing clients back to HTTP or triggering an `http↔https` loop.

Requirements:

- An explicit, controlled **canonical external origin**.
- Derive external scheme solely from **trusted forwarded metadata** or a fixed HTTPS origin setting.
- Enforce HTTP→HTTPS redirects at the appropriate public endpoint.
- Test `Location` headers across alternate entry points, proxies, and regions.

**HSTS** instructs browsers to enforce HTTPS for the designated hostname/scope, but requires impact assessment; `includeSubDomains` and `preload` carry broad subdomain and rollback consequences. HSTS does not compensate for **unverified upstream TLS**.

### 15.2. Cookies

Cookies carry `Secure`, `HttpOnly`, `SameSite`, `Domain`, and `Path`. These attributes are emitted in HTTP responses by the app and enforced by browsers; proxies should not arbitrarily alter cookie scopes without understanding app behavior.

Risk examples:

- Backend perceives external requests as HTTP and omits `Secure` on session cookies.
- Proxy rewrites paths while cookie `Path` stops matching, causing login loops.
- Separate applications share an overly broad `Domain`, expanding cross-app exposure.
- SameSite/cross-site callbacks fail because HTTPS and origin state were constructed wrongly.

**Reverse proxies do not replace browsers in enforcing cookie policies**, yet feeding inconsistent or untrusted scheme/host headers causes apps to emit broken cookie responses.

### 15.3. OAuth/OIDC and SAML Callbacks

SSO workflows rely on pre-registered **redirect URIs / ACS URLs**. If the backend builds callback URLs from spoofed `X-Forwarded-Host` or wrong schemes, outcomes include:

- Redirect URI mismatches and login failures.
- Open redirects when application validation is flawed.
- Authorization code/token leakage to unintended domains if redirect checks fail.
- Authentication loops between the LB and IdP.

Strong policy enforces **exact allowlists for external callback origins**, protects `state`/`nonce`, validates tokens per spec, and refuses to let client headers dictate redirect URIs.

## 16. Caching, CDNs, and Cache Key Mismatches

CDN/reverse proxy caches differentiate requests by **hostname, path, query, headers, cookies, encoding, or `Vary`** per configuration. When tiers compute keys differently, responses can be served to the wrong user or tenant.

### 16.1. Conditions Causing Mismatches

- CDN normalizes and caches a path differently than the backend interprets it.
- Proxy folds an untrusted `Host` into the cache key or redirect response.
- App generates session-specific responses while the edge caches them publicly.
- `Vary` headers are ignored or misconfigured.
- Differing query parameter encoding/ordering hits distinct keys at cache vs. identical handler at backend (or vice versa).
- A tier strips `Authorization`/`Cookie` prior to evaluating cacheability.

### 16.2. Recommended Policy

1. Classify responses explicitly as **public, private, or no-store** per data sensitivity and application semantics.
2. Never cache personalized/sensitive responses unless the cache is proven to isolate per principal/tenant strictly.
3. Use canonical hostnames and routing prior to cache key construction.
4. Honor `Cache-Control`, `Vary`, cookies, and authorization headers per HTTP semantics.
5. Maintain audited cache purge workflows verified across every PoP/node.
6. Test equivalent requests across h1/h2/h3 and cache hit/miss paths.

**Whether the WAF sits in front of or behind the cache** alters which requests and responses are inspected. Know the enforcement order—do not assume the CDN inspects every request served out of cache.

## 17. Authentication, Authorization, and Identity Across Layers

A single request traversing WAF, API gateway, and service mesh can trigger **multiple security decisions**:

- Edge: bot/rate limiting, initial authentication or abuse checks.
- Gateway: OIDC/JWT validation, API keys, mTLS client identity, or route policies.
- Ingress/mesh: workload/peer authentication and network/service authorization.
- Application: business logic, user/tenant/object-level authorization.

### 17.1. Never Turn a Plain "user=admin" Header into Identity

In some architectures, the gateway authenticates users and forwards verified claims to backends. If clients can also supply `X-User`/`X-Roles` and the backend fails to verify **who originated the header**, attackers can impersonate principals.

Controls:

1. The gateway **strips client-supplied identity headers** before authentication.
2. The gateway attaches claims only after validating credentials/tokens/SSO/mTLS.
3. Use an **authenticated gateway-to-backend channel** or cryptographically signed/asserted identities per architecture.
4. The backend accepts claims only from the **authenticated gateway identity** and verifies scopes/audience/freshness.
5. The backend still enforces **per-action and per-object authorization**.

**Seeing a JWT in a header does not prove it was verified.** Verifiers must validate signature, issuer, audience, expiration, purpose, and allowed algorithms per policy—never base64-decode and blindly trust claims.

### 17.2. Authentication Once Does Not Propagate Automatically

Authenticating at the edge does not automatically inform backends **which principal** is calling and **which actions** are allowed. Forwarding only an opaque cookie leaves backends unable to validate it independently. Choose a **session/token handoff** design with explicit trust and revocation semantics, or authenticate directly at the app.

### 17.3. Health Checks and Admin Bypass Paths

Health or actuator endpoints must never act as **unauthenticated admin backdoors**. Internal admin/debug routes require network and identity controls, not obscurity beneath uncommon path prefixes.

## 18. Forward Proxies and Egress: The Other Side of the Chain

Not all proxies sit inbound before applications. Workloads reach the Internet through **forward proxies**, egress gateways, or secure web gateways:

```text
Application service
  → outbound HTTP proxy / egress gateway
  → DNS / Internet / third-party API
```

Distinct risks:

- The proxy observes destination URLs/hosts depending on protocol and config; protect log privacy.
- `HTTP CONNECT` opens tunnels; proxies must restrict allowed **destinations, ports, and caller identities** as required.
- If apps misconfigure egress proxies, traffic may bypass directly to the Internet, evading DLP/DNS/IDS.
- Proxies fetching user-controlled URLs risk **SSRF** reaching internal resources or metadata endpoints.
- TLS interception requires explicit **authorization and policy**; private interception root CAs must be tightly guarded against misuse.

### 18.1. Egress Allowlists Must Not Rely Solely on Hostname Strings

DNS rebinding, redirects, CNAMEs, IP literals, and host normalization tricks can defeat naive URL string comparisons. Egress policies should evaluate **resolved destinations, redirect chains, private/link-local blocks, and approved exceptions** appropriate to the technology stack.

Do not blindly block every private IP on a proxy meant for legitimate internal business traffic; separate **Internet egress proxies** from **internal service proxies** with distinct trust rules.

## 19. Nginx Configuration Pattern at the Public Edge: First-Hop Normalization

The snippet below is an **academic example**, assuming the edge **terminates client TLS directly** and initiates a fresh TLS connection to ingress. It is **not a complete production config**: it omits certificate lifecycle management, a default server rejecting unknown hosts, timeouts/rate limits/WAF, DNS/upstream HA, and dedicated logging policies.

```nginx
# Edge proxy: illustrates only the permitted server block.
server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/nginx/tls/edge-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/edge-key.pem;

    location / {
        # Host on the internal hop matches the vhost actually served by ingress.
        # The public name is preserved separately in edge-set X-Forwarded-Host.
        proxy_set_header Host ingress.internal.example.com;

        # Edge is the public trust boundary: DO NOT preserve client-sent XFF.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header Forwarded "";
        proxy_set_header X-Request-ID $request_id;

        # Authenticate upstream TLS; do not rely on unverified encryption.
        proxy_ssl_server_name on;
        proxy_ssl_name ingress.internal.example.com;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;
        proxy_ssl_verify_depth 3;

        proxy_pass https://ingress.internal.example.com:8443;
    }
}
```

**Critical assumptions:**

- The edge sits at the **front of the trust chain**. If a CDN precedes it, `$remote_addr` is the **CDN IP**, not necessarily the end-user IP, requiring an explicit upstream trust contract.
- `Host` matches **ingress's internal virtual host** (`ingress.internal.example.com`), while `X-Forwarded-Host` carries the **canonical public origin** (`app.example.com`) stamped by the edge. Ingress must trust that header only from the verified edge; multi-vhost deployments need dedicated host policies and a default server denying unknown hosts.
- `proxy_set_header Forwarded "";` strips inbound `Forwarded` values rather than forwarding untrusted data.
- `proxy_ssl_verify on` relies on an internal trust store and matching `proxy_ssl_name`; internal PKI must be provisioned beforehand.
- `X-Forwarded-Proto=https` is set solely because this listener accepts TLS; HTTP listeners require distinct policies.
- **Block direct external access to ingress.** If public clients can connect straight to ingress, none of this forwarded metadata can be trusted.
- Without explicit `proxy_http_version`, upstream protocol behavior follows your Nginx version/defaults; **never infer h2 or h3** simply because the client used them.

### 19.1. Why Avoid `$proxy_add_x_forwarded_for` at the Public Boundary?

In many Nginx setups, that variable **appends** the current peer IP onto any existing `X-Forwarded-For`. When clients can submit arbitrary headers, preserving an untrusted prefix leads downstream apps to select the forged value as the client IP.

At an edge receiving untrusted traffic directly, overwriting with `X-Forwarded-For $remote_addr` is cleaner and safer **under this single-edge assumption**. If a trusted CDN sits ahead of the edge, configure proper **real-IP/trust-chain parsing** prior to normalization.

## 20. Ingress Pattern Behind the Edge: Trust Metadata Only from Verified Peers

Assume the edge connects from true source IP `10.20.0.11` to ingress, and ingress accepts traffic exclusively from that edge (enforced by firewall, TLS, and platform controls). Nginx example:

```nginx
# Internal ingress: illustrative excerpt only.
# Do not deploy unless 10.20.0.11 is strictly an authenticated peer.
set_real_ip_from 10.20.0.11;
real_ip_header X-Forwarded-For;
real_ip_recursive on;

server {
    listen 8443 ssl;
    server_name ingress.internal.example.com;

    ssl_certificate     /etc/nginx/tls/ingress-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/ingress-key.pem;

    location / {
        proxy_set_header Host app.example.com;

        # $remote_addr now represents the verified client IP from the trusted edge.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host app.example.com;
        proxy_set_header Forwarded "";

        # Forward request ID from edge only because edge overwrote it
        # and ingress accepts zero untrusted client paths.
        proxy_set_header X-Request-ID $http_x_request_id;

        proxy_ssl_server_name on;
        proxy_ssl_name api.internal.example.com;
        proxy_ssl_verify on;
        proxy_ssl_trusted_certificate /etc/nginx/trust/internal-ca.pem;
        proxy_ssl_verify_depth 3;
        proxy_pass https://api.internal.example.com:8443;
    }
}
```

**This is a simplified two-hop model**, not a copy-paste recipe for multi-CDN fleets. `set_real_ip_from` is safe only if the **connecting peer** genuinely matches expectations and untrusted peers cannot impersonate the edge. Because Nginx `real_ip_module` rewrites `$remote_addr`, logs should also retain the true socket peer (e.g., `$realip_remote_addr`) for forensic investigations.

If an **L4 LB/SNAT sits between edge and ingress**, ingress observes the LB's IP rather than `10.20.0.11`, requiring explicit design for trusted peers, XFF contracts, or PROXY protocol. **Never "fix" this by trusting the entire private network.**

### 20.1. Separating Security Examples from Complete Operational Configs

Before deploying real Nginx instances, also address:

- A default virtual server rejecting out-of-scope hostnames; accurate SNI/Host config.
- TLS versions, ciphers, key custody, certificate rotation, and mTLS if required.
- Upstream discovery, readiness/health checks, timeouts, and retries.
- Request size/header limits, buffering, caching, compression, and WebSocket/gRPC policies.
- Logging and redaction, rate limits/WAF, and IPv4/IPv6 policies.
- Network ACLs, security groups, container networking, and secured management access.

Never treat an educational snippet as proof of production hardening.

## 21. Sticky Sessions, Load Balancing, and Session State

Load balancers distribute traffic via round-robin, least connections, consistent hashing, or other algorithms. Stateful applications tied to a node rely on **session affinity / sticky sessions**:

- LB-issued and managed cookie-based affinity.
- Source-IP hashing (severely constrained behind NAT/CGNAT).
- Request/path/tenant-based routing when supported by app architecture.

### 21.1. Risks of Source-IP Affinity

When hundreds of employees sit behind one public NAT IP, IP-based distribution pins all of them onto the **same backend**. Conversely, a mobile user switching VPN/ISP shifts backends mid-session.

**Source IP is not session identity.** Applications with sensitive state should prefer explicit session management, shared stores, or policy-backed stateless tokens rather than relying on affinity to keep users separated.

### 21.2. Sticky Cookies Are Not Admin Credentials

An LB affinity cookie **neither replaces application authentication cookies nor grants privileges**. Protect it against unwanted tampering as designed, and avoid overloading the same token as both routing key and authentication secret absent a secure cryptographic model.

### 21.3. Multi-Layer Load Balancing

When CDN, L7 LB, and service mesh each retry or rebalance, a single logical request can hit multiple backends across attempts. Investigating accurately requires **request ID, upstream selection, retry counts, and per-hop spans/traces**.

## 22. Timeouts, Retries, Circuit Breakers, and Cascading Failures Across Proxies

Suppose the client gives up after **4 seconds**, while three proxy tiers each allow a **10-second timeout** and three retries—the system can keep churning out **waves of internal requests** long after the user aborted.

### 22.1. End-to-End Timeout Budget

```text
Client overall request budget: 4.0 s
  ├─ DNS + connect/TLS:        0.6 s
  ├─ CDN/WAF/network:         0.4 s
  ├─ LB/ingress/mesh:         0.5 s
  ├─ Application processing:  2.0 s
  └─ Buffer/response:         0.5 s
```

These numbers are **illustrative**, not universal defaults. What matters is assigning an **end-to-end deadline** aligned with your SLO rather than letting each layer wait blindly.

### 22.2. Retry Amplification

If three layers each retry up to **2 extra times** beyond the initial attempt, in a worst case a single request can trigger **3 × 3 × 3 = 27 attempts** downstream without coordinated policy. This is a mathematical illustration of **multiplicative attempts**, not a claim that every proxy always emits 27 requests.

Risk controls:

1. Designate **which layer owns retries** for each failure/request class.
2. Enforce **retry budgets**, attempt caps, and jittered backoff.
3. Never auto-replay **side-effecting POST/transactions** without idempotency controls.
4. Propagate deadlines/cancellation where protocols support it.
5. Configure circuit breakers, overload shedding, queue caps, and backpressure.
6. Monitor **upstream request attempts**, not solely client-facing request rates.

### 22.3. `502`, `503`, and `504` Have Multiple Causes

| HTTP Status | Typical Proxy Meaning | What to Check |
|---|---|---|
| **502 Bad Gateway** | proxy saw invalid upstream response/connection | TLS handshake, protocol mismatch, backend reset, parser error |
| **503 Service Unavailable** | no healthy backends, overload, or maintenance | LB health, capacity, autoscaling, readiness |
| **504 Gateway Timeout** | proxy received no timely upstream response | timeout budget, upstream latency, DNS/connect, retries |

Every hop can **originate status codes or relay codes from downstream**. Logs must distinguish **response source**, upstream status, and request ID so blame is not misassigned to the application.

## 23. Health Checks and Readiness Paths

Load balancers rely on checks to know when backends can serve traffic. Distinguish two levels:

- **Liveness:** is the process/service alive under basic conditions?
- **Readiness:** is the instance ready to handle live requests?

Product terminology varies, yet separating the two prevents routing live traffic into warming or degraded nodes.

### 23.1. Common Mistakes

- Health check confirms only an open TCP port while the app cannot process HTTP requests.
- Health check skips TLS verification or omits the expected hostname; real traffic fails.
- Gateway health checks bypass the Host/SNI/route path used by actual clients.
- Public `/health` endpoint leaks version info, credentials, or detailed infrastructure status.
- Proxy marks a backend healthy even when its downstream DB is down, causing mass 5xx errors.
- WAF or rate limits block health probes lacking narrowly scoped policy exemptions.

### 23.2. Design Principles

1. Define **what "healthy" means** for each LB hop.
2. Match client-path Host/SNI and TLS/mTLS requirements where clients connect over TLS.
3. Limit response payloads; health endpoints are not admin debug consoles.
4. Tune probe overhead, cadence, and thresholds to avoid flapping.
5. Distinguish a **single failed backend** from a **shared dependency outage** before autoscaling or evicting instances.
6. Retest health checks after changing certificates, DNS, ingress routes, or WAF rules.

## 24. HTTP/2, HTTP/3, WebSockets, and gRPC Across Multiple Tiers

### 24.1. Per-Hop HTTP/2 and HTTP/3

Browsers may connect to the CDN via **HTTP/3 over QUIC/UDP**, while the CDN terminates QUIC and speaks **HTTP/2/TCP/TLS** to the origin. This is completely normal. ALPN governs **each individual connection**, never forcing uniform HTTP versions across all hops.

### 24.2. WebSockets

Over HTTP/1.1, WebSockets rely on HTTP **Upgrade**; over HTTP/2 and HTTP/3, they use **extended CONNECT** semantics where supported by client and proxy. Verify:

- Which proxies terminate TLS and support the respective WebSocket framing?
- Are `Upgrade`/`CONNECT` handled accurately **per hop**?
- Do idle timeouts, keepalives, connection draining, or buffering prematurely break long-lived streams?
- Do authentication/authorization policies apply at handshake and throughout ongoing operations?

**A successful GET request does not prove WebSocket streaming works.**

### 24.3. gRPC

Standard gRPC depends on **HTTP/2** metadata and trailers; many proxies require explicit gRPC upstream configs. If a frontend speaks h3 while backend gRPC requires h2, the proxy must **translate/bridge appropriately**—do not assume plain HTTP/1.1 `proxy_pass` semantics work for gRPC.

Validate **deadlines, streaming, status/trailers, mTLS service identities, and flow control**. Fixing gRPC timeouts does not mean setting infinite HTTP read timeouts.

### 24.4. QUIC/UDP Paths and Firewalls

Supporting HTTP/3 at the edge requires permitting **UDP/443**, whereas an h2/TLS origin still uses TCP/443. Never open UDP/443 across all internal backends "just to support HTTP/3"; apply UDP rules strictly on listeners that **actually terminate QUIC**.

## 25. Client IP and Multi-Layer Rate Limiting

IP-based rate limits help mitigate abuse, yet **one IP does not equal one user**:

- NAT/CGNAT aggregates thousands of subscribers behind a shared address.
- IPv6 temporary privacy addresses rotate over time.
- Proxy/VPN egress pools reassign addresses dynamically.
- Client IP headers can be forged if the trust chain breaks.

### 25.1. Where Should Rate Limits Live?

| Enforcement Point | Appropriate Signals | Limitations |
|---|---|---|
| CDN/WAF public edge | peer IP, bot signals, path, verified tokens if present | shared NAT and false positives |
| API gateway | authenticated principal, API key identity, normalized client IP | must verify tokens/claims; never trust unverified bearer strings |
| Ingress/mesh | service/workload identity, route, concurrency | hard to infer end users when many share one service |
| Application | user/tenant/action, idempotency, and business quotas | requires business context and consumes app capacity |

Combine **IP + principal + route/tenant + concurrency** controls per tier capabilities. Never concentrate every control at a single proxy driven by raw `X-Forwarded-For`.

### 25.2. Avoiding Unintended Double Rate Limiting

If both the CDN and gateway enforce 100 requests/minute while counting **different units** (raw requests, retries, cached hits), legitimate clients hit `429` prematurely.

Documentation must clarify **windows, keys, enforcement points, burst rules, `Retry-After` handling, and retry/cache accounting**—critical for NATted customers and polling apps.

## 26. Observability: Maintaining Correlation Across Proxies

### 26.1. A Request Must Be Traceable Across Every Tier

```mermaid
flowchart LR
    REQ["Incoming request"]
    EDGE["Edge: edge_request_id, canonical_client_ip"]
    LB["LB: upstream target, selected protocol"]
    IN["Ingress: route, rewrite, trusted_peer"]
    MESH["Mesh: workload identity, retries"]
    APP["Application: principal, action, status"]
    REQ --> EDGE --> LB --> IN --> MESH --> APP
```

Conceptual log schema:

```json
{
  "timestamp_utc": "2026-11-28T08:15:30Z",
  "request_id": "req-example-001",
  "trace_id": "trace-placeholder",
  "public_host": "app.example.com",
  "external_scheme": "https",
  "edge_client_ip": "192.0.2.30",
  "client_ip_provenance": "edge-socket-peer",
  "immediate_peer_ip": "10.20.0.11",
  "ingress_id": "ingress-a",
  "route_id": "customer-api",
  "client_alpn": "h3",
  "origin_alpn": "h2",
  "tls_verified_upstream": true,
  "user_principal": "subject-123",
  "http_method": "GET",
  "http_path_template": "/orders/{id}",
  "waf_action": "allow",
  "upstream_attempts": 1,
  "upstream_status": 200,
  "http_status": 200,
  "duration_ms": 84,
  "source": "illustrative-log-only"
}
```

All values above are **purely illustrative**. Real-world records may emit subsets of these fields; correlate across hops using **request IDs / trace IDs** while recording source provenance and trust bounds.

### 26.2. Where Should the Request ID Be Generated?

The **public edge** should generate or strictly sanitize a correlation ID rather than trusting unbounded or arbitrary client-sent IDs that risk spoofing or log injection. Downstream proxies pass through the vetted ID while optionally recording **per-hop local IDs**.

For **W3C Trace Context (`traceparent`/`tracestate`)**, define sampling, propagation, and trust boundaries. Clients can inject arbitrary trace headers; never allow them to drive authorization or trigger unbounded trace storage.

### 26.3. Log Both Directions

Valuable log fields include:

- **Accept/deny** decisions and policy versions at WAF/firewall.
- **Immediate peer** alongside **canonical client IP + provenance**.
- **Per-hop** TLS certificates/identities and ALPNs.
- Normalized host/path and selected route/backend.
- Upstream status, retry count, phase timings, and backend health.
- IdP/principal/app authorization audit events.
- VPN/NAT tunnel/session mappings where relevant.

Never log **passwords, bearer tokens, session cookies, private keys, sensitive bodies, or excessive PII**; apply redaction, RBAC, and bounded retention.

## 27. STRIDE Threat Modeling for Proxy Chains

### 27.1. Assets and Trust Boundaries

Core assets: **DNS/public hostnames, TLS keys, CDN/WAF policies, proxy trust lists, backend routing, client/user identities, auth tokens, data APIs, and logs**. Key boundaries include **Internet → edge**, **edge → origin**, **ingress → service**, **service → database**, and **management control plane → proxy configs**.

| STRIDE | Scenario | Enabling Condition | Appropriate Control |
|---|---|---|---|
| **Spoofing** | client sets XFF to an internal admin IP | backend trusts raw header | edge overwrite, trusted peers, app AuthN |
| **Spoofing** | adversary reaches origin directly | origin is public without edge authentication | origin ACL / private connectivity / mTLS |
| **Tampering** | altered Host/X-Forwarded-Proto corrupts redirects | app uses untrusted headers | canonical origin, sanitization, allowlist |
| **Tampering** | unauthorized ingress route or WAF edit | excessive control-plane rights | RBAC/MFA, IaC review, audit, drift detection |
| **Repudiation** | cannot link h3 edge request to h2 backend call | missing correlation ID | trace/request IDs, per-hop logs |
| **Information Disclosure** | cache serves another tenant's data | broken cache key/private response handling | `Cache-Control`, `Vary`, tenant isolation, tests |
| **Information Disclosure** | plaintext backend leg on untrusted network | TLS terminated without upstream verification | per-hop TLS/mTLS, certificate validation |
| **Denial of Service** | multi-tier retries amplify load | absent retry budget | deadlines, circuit breakers, overload protection |
| **Denial of Service** | misaligned drain/timeout settings | WebSocket/gRPC connections mass-dropped | streaming-aware timeouts and graceful draining |
| **Elevation of Privilege** | gateway forwards client-sent `X-User=admin` | backend trusts unauthenticated identity header | strip header, signed claims/mTLS, per-action AuthZ |
| **Elevation of Privilege** | WAF and backend parse HTTP framing differently | inconsistent normalization/framing rules | parser hardening, reject ambiguity, regression tests |

### 27.2. Residual Risk

Even with sound headers, mTLS, and WAF rules:

- Valid authenticated principals can still suffer credential/session theft.
- Applications remain exposed to logic authorization flaws and SSRF.
- Underlying CDN/CA/DNS/IdP infrastructure can experience outages.
- Packet/network-layer DDoS can still target proxies.
- Configuration drift post-rollout can introduce new bypasses.

Maintain **layered defenses and continuous monitoring**, never relying on a single config snippet.

## 28. Safe Change Deployment Process

### Step 1 — Inventory and Actual Data-Flow Diagram

List public hostnames, DNS/CDNs, WAFs, LBs, ingresses, sidecars, backends, environments, and owners. For **each hop**, document peer IPs/networks, protocols, TLS termination, certificate validation, forwarded headers, rewrites, and authentication enforcement points.

### Step 2 — Define the Trust Contract

Specify explicitly:

- Which public edge **strips/overwrites client-supplied forwarding/identity headers**?
- Which downstream proxies are trusted, and via what proof (**narrow IP subnets, mTLS identity, private link, etc.**)?
- Where are canonical client IP, scheme, host, path, and request ID computed?
- If source verification fails, does the system **reject or tag as unknown** per policy?
- Do **DR/staging/direct-origin** paths enforce identical controls?

### Step 3 — Provision Certificates and Network ACLs

Verify TLS/mTLS and hostname validation at every hop; block direct origin access; enforce dual-stack IPv4/IPv6 firewalls; protect proxy admin planes via MFA/RBAC and change approvals.

### Step 4 — Test in an Equivalent Lab/Staging Environment

Run valid workflows alongside **safe negative tests** for forged XFF/Host/Proto, unknown hostnames, protocol translation, cookies/redirects, WebSocket/gRPC, caching, retries, and failover.

### Step 5 — Controlled Canary with Live Traffic

Shift a subset of traffic and monitor 4xx/5xx, 502/503/504, h3→h2 fallback, timeouts, retries, WAF actions, cache hit/miss, and error budgets. Halt canary immediately if data leaks or auth bypasses surface.

### Step 6 — Rollback and Post-Verification

Retain before/after configs ensuring rollback neither re-opens origin bypasses nor disables TLS verification. Audit logs, check for drift, and update runbooks/CMDB. A rollback is complete only when **verified end-to-end from client to app**, not merely because "config reload succeeded."

## 29. Acceptance Test Matrix

| Test Case | Expectation | Evidence |
|---|---|---|
| Client sends no XFF through valid edge | canonical client IP matches edge peer | edge + ingress logs |
| Client sends forged XFF | forged metadata stripped or ignored | normalized header/log + policy |
| Client sends `Forwarded: proto=http` | external scheme reflects real edge TLS | redirects/cookies + gateway logs |
| Request carries non-allowlisted Host | rejected or routed to safe default | vhost/routing logs |
| Direct origin access from Internet | fails to establish authorized app session | firewall/network + mTLS checks |
| CDN calls origin with valid cert | TLS verification succeeds | edge origin TLS logs |
| Invalid origin certificate | verification not bypassed; no data served | TLS failure + alert |
| Edge HTTP/3 → origin HTTP/2 | semantics and AuthZ preserved | request IDs, ALPN/route logs |
| Malformed HTTP framing in lab | consistently rejected | proxy/parser negative-test result |
| OAuth login/callback across rewrite | no open redirect; accurate callback origin | IdP/app test logs |
| Session cookie behind HTTPS termination | `Secure`/`SameSite`/`Path` conform to policy | response headers + browser behavior |
| Cached authenticated content | never served across tenants/sessions | cache tests and audits |
| Long-lived WebSocket/gRPC streams | timeouts/drain/trailers work cleanly | streaming tests, spans |
| Unhealthy backend | LB stops routing to failing instance | health telemetry + request results |
| Single proxy timeout | deadline/fallback meets SLO; no retry storm | `upstream_attempts` + latency |
| Shared NAT customer IP | rate limits avoid excessive false positives | controlled load test + metrics |
| Gateway failover | trust headers/TLS/ACLs stay strict | DR test, config hash/audit |
| IPv4 to IPv6 switch | identical trust/host policies, zero bypass | dual-stack routing/firewall logs |
| Client-injected request ID | edge enforces length/format; logs stay clean | trace/log tests |
| Service account with wrong mTLS identity | rejected per policy | TLS + authorization logs |

### 29.1. Testing Ethics and Boundaries

Test strictly against **authorized assets and accounts**; never launch smuggling payloads or DDoS loads against external third parties. Conduct proxy security tests in authorized lab/staging setups with synthetic data and approved negative test plans.

## 30. Case Study: CDN, WAF, and Ingress Misinterpreting Client IP

### 30.1. Context

An enterprise API traverses:

```text
Internet → CDN/WAF → Public LB → Ingress → Backend API
```

Operations wanted to restrict admin requests outside office IPs, so the app checked the **first IP in `X-Forwarded-For`**. Meanwhile, the CDN **appended** the IP it observed without stripping client-sent XFF entries. During authorized negative testing on staging, the backend saw an "office" client IP despite the request originating from an external test source.

### 30.2. Root Cause

- **Broken trust boundary:** backend trusted metadata writable by Internet clients.
- **Incomplete XFF policy:** edge preserved untrusted XFF prefixes.
- **Flawed app AuthZ:** treated an HTTP header IP as proof of "employee/admin."
- **Missing log provenance:** lacked paired `edge_observed_peer` and `normalized_client_ip` fields for verification.

### 30.3. Remediation

1. Immediately disable **IP-only privilege bypasses**; enforce genuine user authentication and authorization on admin APIs.
2. Configure the CDN/edge to **overwrite** forwarding metadata per policy; downstream proxies trust verified peers only.
3. Block **direct-origin** paths and audit alternate regions/DR profiles.
4. Separate canonical client IP (for rate limits/forensics) from **authenticated principal** (for authorization).
5. Add logging for edge peer, ingress peer, routing, user principal, and request ID.
6. Test spoofed headers, NAT/VPN clients, IPv6, and alternate regions; close the incident only after verifying enforcement.

### 30.4. Follow-On Issue

After fixing XFF, some users encountered a **redirect loop** because the app still received `X-Forwarded-Proto=http` from an internal proxy. Fix the **canonical external HTTPS scheme** and origin TLS termination—never disable cookie `Secure` flags or HTTPS redirects as a workaround.

### 30.5. Operational Takeaway

A proxy chain can consist of **individually well-configured products** yet still harbor **vulnerabilities at the seams between them**. Contracts covering identity, pathing, headers, and authorization must be **aligned end-to-end**.

## 31. Incident Playbook for Multi-Layer Proxy Chains

### A — Triage

1. Identify affected hostname, client cohort, timestamp, region, and request ID.
2. Trace the actual **CDN/WAF → LB → ingress → mesh → app** hop chain.
3. Inspect HTTP protocol/TLS/ALPN, Host/SNI, and external scheme at every hop.
4. Compare edge-observed peer against normalized client IP; check for direct-origin hits.
5. Isolate whether failure stems from **connect/TLS, parsing, routing, upstream health, timeouts, or app authorization**.
6. Review recent change windows, config drift, certificate rotations, and CDN/ISP incidents.

### B — Containment

- If **header spoofing impacts authentication**, remove flawed bypasses and enforce proper AuthN/AuthZ; do not merely tweak logs.
- If **origin bypass** exists, enforce network ACLs/private connectivity/mTLS and audit sibling routes.
- For **WAF/parser discrepancies**, restrict affected protocols/routes per policy, patch parsers, and test prior to re-enabling.
- For **retry storms**, cut retry budgets, apply backpressure/circuit breakers, and protect downstream tiers.
- For **TLS validation failures**, repair chains/hostnames/CAs; never disable verification.
- Preserve logs and config revisions per procedure without collecting unneeded secrets.

### C — Recovery

- Canary the patched config and verify client-to-backend behavior including sensitive endpoints.
- Compare 4xx/5xx rates, WAF decisions, IP provenance, cache hit patterns, and traces post-fix.
- Verify protocol fallbacks and IPv4/IPv6 routing.
- Update runbooks, trusted peer lists, change/review policies, and regression tests.
- Document evidence, impact scope, and residual risk; never declare "fixed" just because one URL loads.

## 32. Common Misconceptions

1. **"The first IP in XFF is the real client."** Clients can pre-populate it; a trusted chain is required.
2. **"RFC 7239 `Forwarded` is a standard, so it is automatically trustworthy."** Standard syntax does not authenticate the sender.
3. **"PROXY protocol cannot be forged."** Listeners must accept it only from trusted peers.
4. **"All private IPs are trusted proxies."** A compromised host on the same subnet can send forged headers.
5. **"Using a CDN guarantees the origin cannot be reached directly."** Verify origin ACLs and authentication.
6. **"With mTLS in place, all HTTP headers are safe."** mTLS authenticates peers, not header provenance or user claims.
7. **"Once TLS terminates at the edge, plaintext to origin is always fine."** Evaluate zone boundaries and per-hop security requirements.
8. **"SNI and Host always match."** They can differ; each serves a distinct layer's purpose.
9. **"Host/X-Forwarded-Host affects only routing."** It can corrupt password resets, redirects, and caches.
10. **"Client-sent `X-Forwarded-Proto=https` proves HTTPS was used."** Trust it only from verified proxies.
11. **"Logging in once at the gateway authorizes every backend action."** Enforce per-resource AuthZ.
12. **"An IP allowlist proves admin identity."** NAT/CGNAT/VPNs and IP reuse invalidate that assumption.
13. **"A WAF inspecting HTTP/2 automatically inspects HTTP/3."** Inspection requires protocol support where QUIC terminates.
14. **"CDN h3 implies backend h3."** Each hop negotiates its own protocol/ALPN.
15. **"Adding retries at every proxy makes the system more resilient."** Uncoordinated retries trigger retry amplification and overload.
16. **"A passing TCP health check proves the app is ready."** Readiness and downstream dependencies require testing.
17. **"IP-based sticky sessions keep users pinned reliably."** NAT and roaming change IPs constantly.
18. **"All GET requests with auth cookies are safe to cache."** Caching must strictly honor privacy and HTTP response semantics.
19. **"Prefix rewriting is purely cosmetic, unrelated to security."** WAF/AuthZ and backend may evaluate different paths.
20. **"Proxy-added CORS headers authenticate callers."** CORS is a browser policy, not API client authentication.
21. **"Client-supplied request IDs are reliable evidence."** They can be spoofed or crafted to pollute logs.
22. **"Debugging application logs alone is enough."** Failures frequently occur upstream at edge/TLS/routing layers.
23. **"A clean rollback removes all vulnerability exposure."** Re-verify policies across all paths, regions, and DR.
24. **"Having a WAF eliminates the need to patch HTTP parsers."** Parsers across all tiers must remain consistent and patched.

## 33. Self-Check Questions and Exercises

**Q1.** Diagram CDN → WAF → LB → ingress → service mesh → backend. At each hop, identify **where TLS terminates**, HTTP versions, and corresponding trust boundaries.

**Q2.** Why must `X-Forwarded-For` never be used directly to grant admin privileges? When is it genuinely useful for logging or rate limiting?

**Q3.** Compare RFC 7239 `Forwarded`, `X-Forwarded-For`, `X-Real-IP`, and PROXY protocol by protocol layer and trust model.

**Q4.** A client sends `X-Forwarded-Proto: https` over an unencrypted HTTP leg. Why must the app refuse to treat this as proof of TLS?

**Q5.** Why govern both SNI and HTTP Host? Explain the risk when either is forged and fed into password-reset URL generation.

**Q6.** Distinguish **TLS pass-through**, **TLS termination**, and **TLS re-encryption/mTLS**. On which hops must server certificates be verified?

**Q7.** A website sits behind a CDN/WAF while its public origin IP still accepts direct connections. Which controls block WAF bypass?

**Q8.** When frontend and backend proxies disagree on HTTP request framing, what risks emerge and what defensive principles apply?

**Q9.** An app is mounted at `/reports` while its backend routes `/`. How do you ensure WAF, caching, AuthZ, redirects, and cookie Paths align consistently?

**Q10.** Why does HTTP/3 at the CDN not prove the origin uses HTTP/3? Which logs confirm the true protocols?

**Q11.** How can three retrying proxy layers multiply request attempts? How should retry and deadline budgets be structured?

**Q12.** Why is HTTP 200 from a health endpoint insufficient to conclude a backend is ready for live traffic?

**Q13.** An API gateway injects `X-User` post-SSO. How does the backend distinguish verified gateway assertions from client-forged headers?

**Q14.** When numerous users share CGNAT IPs, what risks affect CDN IP rate limiting and what additional signals should be incorporated?

**Q15.** List at least eight log fields needed to stitch a request end-to-end from browser to database across multiple proxies.

**Exercise A — Diagram & header contract:** Create a 3-to-5-tier proxy diagram with documentation IPs, labeling **immediate peer, trusted client IP, Host, scheme, request ID, TLS identity, and where headers are overwritten** at each hop. Design negative tests for forged forwarding headers.

**Exercise B — TLS/origin protection:** Detail migrating an origin from public Internet exposure to accepting traffic solely from approved CDN/LB tiers using firewalls, mTLS, SNI/hostname verification, and monitoring. Verify direct-origin paths fail while legitimate paths succeed.

**Exercise C — API gateway/h2/h3:** Frontend uses HTTP/3 while backend APIs use HTTP/2 or HTTP/1.1. Build a test matrix covering headers, path rewrites, Host/authority, caching, body caps, WAF, and streaming without sending hazardous traffic to external systems.

**Exercise D — Timeouts/retries:** Set a 3-second API SLO; design end-to-end deadlines, retry ownership, and circuit breakers. Simulate slow/502/503/504 responses in a lab and measure attempt counts and elapsed latency.

**Exercise E — Forensic investigation:** Given CDN, LB, ingress, and app logs displaying conflicting client IPs, build a correlation joining **timestamp + request ID + trusted peer + principal**, flagging missing provenance without assigning user identity from a single IP.

**Exercise F — STRIDE threat modeling:** Pick a site with WAF, CDN, LB, ingress, and an authentication gateway. Identify **host-header poisoning, XFF spoofing, origin bypass, inconsistent HTTP parsing, cache mix-ups, and retry amplification**, alongside detection evidence, owners, and mitigations.

## 34. Summary

**Configuring proxies across multiple intermediate layers** is far more than picking backends or injecting headers. The core reality is that **every hop maintains its own connection, trusted metadata set, and security obligations**. Socket peer IPs, `X-Forwarded-For`, `Forwarded`, PROXY protocol, SNI, Host, external scheme, and identity claims must all be evaluated strictly by **verified provenance**, never blindly trusted merely because they appear in a request.

A sound architecture **sanitizes headers at the public boundary, trusts only verified proxies, shields origins against bypass, validates TLS/mTLS at appropriate hops, normalizes HTTP requests/URLs, and aligns authentication/authorization, caching, and cookies**, integrating **firewalls/segmentation, VPNs, DNS security, WAF, and IDS/IPS**. Operationally, proxy chains require **deadline/retry budgets, health checks, protocol awareness, request tracing, and verified failover/rollback testing**.

Effectiveness is proven not by "every proxy reporting healthy," but by **actual request outcomes, semantic consistency, enforced access controls, end-to-end traceability, and met user SLOs**. When troubleshooting incidents, locate the **first boundary where metadata or policy changed meaning**, rather than patching only the logs at the tail of the chain.

**Further reading:** RFC 9110 (*HTTP Semantics*); RFC 9112 (*HTTP/1.1*); RFC 9113 (*HTTP/2*); RFC 9114 (*HTTP/3*); RFC 7239 (*Forwarded HTTP Extension*); RFC 8446 (*TLS 1.3*); RFC 7301 (*ALPN*); RFC 9000/9001 (*QUIC / Using TLS to Secure QUIC*); RFC 9204 (*QPACK*); RFC 7234 and RFC 9111 (*HTTP Caching*); RFC 6265 (*HTTP State Management Mechanism*, along with relevant updates); W3C *Trace Context*; official docs for Nginx `real_ip_module`/`proxy_set_header`/`proxy_ssl_*`, HAProxy PROXY protocol, Envoy, Kubernetes Ingress/Gateway API, service meshes, and your deployed CDN/WAF; OWASP guidance on Host header injection, HTTP request smuggling, SSRF, and API authorization.
