# Forward Proxy and Reverse Proxy in Network Security

A **proxy** is an intermediary component positioned between two communicating parties that receives requests from one side and establishes connections or forwards traffic to the other side according to policy. Two common models are the **forward proxy** (a proxy acting on behalf of a client to access external services) and the **reverse proxy** (a proxy sitting in front of servers, receiving client connections and forwarding them to the appropriate backend). Both may run on the same software, yet their **roles, trust boundaries, identity context, and defensive controls** differ.

A forward proxy typically sits on the **egress** path of an enterprise network: employees or devices need to reach the Internet or partner services, and the proxy checks who can reach where and over which protocol. A reverse proxy is typically the **ingress** point of an application: users access a public hostname or API, and the proxy selects a backend, terminates or forwards TLS, applies WAF/rate limiting, and may perform load balancing.

Within the **SECURITY_NETWORK_SECURITY** module, this topic connects directly to **network segmentation, firewalls/NGFWs, VPNs, TLS/PKI, DNS, IDS/IPS, DDoS, WAF, Zero Trust, cloud governance, and traffic monitoring**. A properly configured proxy can reduce the attack surface and improve observability; a misconfigured proxy can turn into an **open proxy, a data exfiltration point, an SSRF gateway, a source of spoofed trust, or a service bottleneck**.

This lesson uses architectural examples, comparison tables, pseudo-policies, and **read-only** verification commands. All domain names, IP addresses, and figures are illustrative; do not treat them as production configurations ready to copy verbatim.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **forward proxy**, **reverse proxy**, **gateway**, **load balancer**, **NAT**, and **firewall** by their actual functions.
2. Diagram the **client → forward proxy → Internet** and **client → reverse proxy → backend** paths, identifying the trust boundaries of each path.
3. Explain **explicit proxy**, **intercepting/transparent proxy**, **HTTP CONNECT**, SOCKS, and limitations when traffic is encrypted.
4. Design an **egress policy** for a forward proxy by user/device/destination/protocol and restrict access from untrusted network zones.
5. Understand **virtual hosting, TLS termination/re-encryption, SNI, ALPN, upstream health, and L4/L7 load balancing** at a reverse proxy.
6. Safely handle **Forwarded, X-Forwarded-For, X-Forwarded-Proto, Host/:authority, PROXY protocol**, and identity assertions provided by trusted gateways.
7. Reduce the risk of **open proxy, SSRF, cache poisoning, header spoofing, HTTP request desynchronization, and origin bypass**.
8. Accurately observe **client IP, proxy IP, upstream IP, status codes, TLS state, latency, and trace identifiers**.
9. Distinguish **407, 403, 502, 503, 504** errors, DNS, routing, MTU, timeouts, authentication, and application failures.
10. Build a test suite validating **allowed paths, blocked paths, failover, and preservation of legitimate connections**.

## 2. What Problems Does a Proxy Solve?

An enterprise network typically includes many types of clients and backends. Not every client should freely connect to any IP/port; not every backend should be exposed directly to the Internet. A proxy creates a **policy enforcement intermediary point**.

| Objective | Forward proxy | Reverse proxy |
| --- | --- | --- |
| Traffic control | **Outbound/egress** from clients to external services | **Inbound/ingress** from clients to published services |
| Acts on behalf of | Client or group of users/devices | Backend service or application |
| Primary protected target | Endpoints, outbound data, internal network policy | Backend/origin, application, and serving capacity |
| Common policies | Destination allowlist, user auth, DNS/category filtering, DLP | Host/path routing, WAF, TLS, rate limiting, health checks |
| Core identity context | User/device/source zone and destination | Client identity, trusted source IP, and hostname/application |
| Characteristic risks | Open proxy, egress bypass, out-of-policy tunneling | Header spoofing, origin bypass, cache poisoning, SSRF to upstream |
| Typical underlying services | Explicit HTTP proxy, secure web gateway, SOCKS gateway | Web reverse proxy, API gateway, CDN edge, ingress controller |

**Not every proxy can inspect HTTPS payloads.** If a proxy only forwards an encrypted TCP tunnel, it may not see the HTTP headers/body inside. Inspection capability depends on the **decryption point, protocol, and granted authority**.

### 2.1. A Proxy Is Not Automatically a Firewall

A firewall/ACL generally decides whether a network flow may cross an enforcement point based on address, port, connection state, application identity, or additional features. A proxy can understand HTTP semantics and establish **two independent connections**. In practice, a single NGFW appliance may run both proxy and firewall engines, but the concepts are not synonymous.

A proxy configured to "only allow HTTPS to domain X" is insufficient if endpoints can **bypass the proxy and reach the Internet directly**. Conversely, a firewall opening TCP/443 for a proxy does not automatically govern which applications the proxy will serve.

## 3. Two-Direction Flow Diagram: In Front of Clients or Servers?

```mermaid
flowchart LR
    C["Enterprise client\nUser / Device"]
    FP["Forward Proxy\nEgress policy"]
    E["Internet / SaaS\nExternal server"]
    U["Internet client\nBrowser / API"]
    RP["Reverse Proxy\nIngress / WAF / LB"]
    B1["Backend A"]
    B2["Backend B"]
    C -->|"Policy-enforced request"| FP
    FP -->|"Connects on behalf of client"| E
    U -->|"Request to public hostname"| RP
    RP --> B1
    RP --> B2
```

Two identifying indicators:

- **Forward proxy:** the client knows about or is forced by network policy to use the proxy; the proxy connects to the **outbound destination** the client wants to reach.
- **Reverse proxy:** the client accesses a normal service hostname; DNS and routing direct it to the reverse proxy, and the proxy selects the **backend/upstream** behind it.

An organization can use **both**. For example, a user opens a SaaS application through the company's forward proxy; on the SaaS provider's side, the request arrives at their **reverse proxy/CDN** before reaching their backend.

### 3.1. "Direction" Is Determined by Responsibility, Not IP Address

A reverse proxy can reside on a private network, and a forward proxy can be hosted as a cloud service. Do not define "forward proxies always have private IPs, reverse proxies always have public IPs." **The role is defined by whom it represents and at which boundary it enforces policy**, not solely by appliance placement.

## 4. Forward Proxy: Architecture and Traffic Path

Consider an enterprise with three device types: employees, guest Wi-Fi, and IoT. Employees use a forward proxy to access approved web services; guest Wi-Fi exits to the Internet under a separate policy; IoT devices may only reach a few update endpoints.

```mermaid
flowchart TD
    Staff["Employee VLAN\nManaged clients"]
    Guest["Guest Wi-Fi"]
    IoT["IoT VLAN"]
    F["Egress Firewall / NAC\ncontrols path to proxy"]
    P["Forward Proxy / SWG\nAuthN + destination policy"]
    D["Trusted Resolver\nDNS filtering / logs"]
    SaaS["SaaS / Internet"]
    Staff --> F --> P
    IoT -->|"dedicated policy"| F
    Guest -->|"separate guest egress"| SaaS
    P -. "DNS lookup by design" .-> D
    P -->|"TLS/TCP to allowed destinations"| SaaS
```

A critical design point is **preventing clients from accessing the Internet directly outside policy** when traversal through the forward proxy is mandatory. This can be enforced using **firewall egress ACLs, endpoint management, proxy configuration, NAC, or a secure web gateway**, depending on the organization.

### 4.1. What Can a Forward Proxy Do?

- **Authenticate clients** or map identity via SSO/agent/certificate.
- **Allow/deny** by source, user/group, destination, domain/category, HTTP method, or protocol.
- **Log** allowed/blocked connections in accordance with privacy policy.
- **Cache** eligible resources.
- Perform content inspection, malware scanning, and DLP **when content access is authorized** and technically supported.
- Control **DNS resolution, egress IP, and sensitive destinations** at the network boundary.
- Limit **concurrency, bandwidth, or request rate** to protect shared resources.

A forward proxy **does not automatically perform all of these functions**; this list covers capabilities available in some products, not mandatory features of every proxy.

## 5. Explicit Proxy, Intercepting Proxy, and PAC/WPAD

### 5.1. Explicit Forward Proxy

An **explicit proxy** is a model where the client is configured to use a specific proxy, such as `proxy.example.net` on an allowed port. Configuration can be managed via MDM, group policy, operating system settings, application settings, or environment variables.

When using a standard HTTP proxy, the client may send requests in **absolute-form target** format to the proxy, conceptually:

```http
GET http://www.example.net/resource HTTP/1.1
Host: www.example.net
```

The proxy receives the request, identifies the destination, checks policy, and connects to the server. For HTTPS, the client typically uses **HTTP CONNECT** to establish a tunnel rather than sending plaintext HTTP requests like the example above to the forward proxy.

### 5.2. Intercepting / Transparent Proxy

An **intercepting proxy** receives traffic via routing/NAT or other network redirection mechanisms without requiring the client to configure an explicit proxy. Some documentation refers to this as a *transparent proxy*, though how "transparent" it is regarding protocol/identity depends on the product.

Risks to consider:

- TLS certificate validation may fail if interception attempts decryption without an appropriate trust design.
- Not all application protocols and QUIC/HTTP/3 behave like HTTP/1.1 over TCP.
- Clients may be unaware that traffic is being redirected, complicating diagnostics for DNS, timeouts, and certificate chains.
- Captive portals, VPN split tunneling, and IPv6 can create unintended bypass paths.
- Do not **redirect HTTPS and issue forged certificates** without administrative authorization, privacy review, and a clear trust model.

An **explicit proxy** typically provides clearer accountability and telemetry; an **intercepting proxy** can be convenient in certain networks but requires rigorous compatibility testing.

### 5.3. PAC and WPAD

**Proxy Auto-Configuration (PAC)** provides a script that determines when a client uses a proxy, which proxy to use, or whether to connect directly. **WPAD** is a mechanism for automatic proxy configuration discovery in certain environments.

Controls needed:

1. PAC/WPAD sources must be **approved sources**, with integrity and write-access protections.
2. PAC policies must not automatically fall back to **DIRECT** for sensitive services when the proxy fails if the organization prohibits direct egress.
3. Verify how PAC handles IPv4/IPv6, DNS, captive portals, VPNs, and multiple networks.
4. Confirm proxy authentication compatibility across browsers and applications.
5. Assess whether clients can be tricked into using an untrusted proxy when on untrusted networks.

**Do not assume WPAD is safe just because it is automatic.** Auto-discovery on external networks must be evaluated based on OS behavior and endpoint policy.

## 6. HTTP CONNECT: How Does a Forward Proxy Forward HTTPS?

When a client wants to reach an HTTPS server through an HTTP forward proxy, a common flow is **CONNECT**.

```mermaid
sequenceDiagram
    participant C as HTTPS Client
    participant P as Forward Proxy
    participant S as Destination Server
    C->>P: CONNECT api.example.net:443 HTTP/1.1
    Note over P: Authenticate client and validate destination/port
    alt Policy allows
        P->>S: Establish TCP connection to destination
        S-->>P: TCP established
        P-->>C: HTTP/1.1 200 Connection Established
        C->>S: TLS handshake through tunnel
        S-->>C: TLS handshake / certificate
        C->>S: HTTPS encrypted data through tunnel
    else Policy denies
        P-->>C: 403 or 407 depending on context
    end
```

The client–server arrows represent **logical flows passing through the proxy**, not a direct TCP connection between the two endpoints. The proxy sits in the middle and relays bytes after the tunnel is established.

### 6.1. What Does the Proxy See When Using CONNECT?

Without TLS interception, the proxy typically sees **client identity/source, the requested CONNECT destination host/port, timestamps, byte counts, and tunnel status**, but **cannot directly read HTTP bodies or cookies** inside the TLS channel.

The proxy may observe certain TLS metadata if implemented, though visibility changes when **TLS 1.3, ECH, or other protocols** are used. Do not assume from port 443 that all traffic is valid HTTPS or that the proxy knows the URL path.

### 6.2. CONNECT Must Be Restricted

An **open CONNECT proxy** can be abused to tunnel to arbitrary destinations/ports, turning the server into an unintended relay point.

Security policies should consider:

- **Who** may use the proxy: authentication, source zone, device posture.
- **Destinations** allowed: hostname/domain/service, IP ranges, DNS resolution results per policy.
- **Ports and protocols** permitted: disallow arbitrary tunneling to internal or management services.
- **Re-resolution and DNS changes**: prevent allowing by hostname and then connecting to an unauthorized IP outside policy.
- **Quotas/rate limits/timeouts** and logging to protect capacity.
- Handling of private IPs, loopback, link-local, and cloud metadata endpoints.

**Blocking a hostname list alone is insufficient** if clients have a direct bypass path or if the proxy allows out-of-scope IP literals.

## 7. Differences Between HTTP Proxy, SOCKS, and NAT

| Mechanism | Functional layer | Depth of destination/application visibility | Example |
| --- | --- | --- | --- |
| **HTTP forward proxy** | HTTP semantics, CONNECT tunneling | Understands HTTP requests; CONNECT visibility is limited when TLS is not decrypted | Secure web gateway |
| **SOCKS proxy** | Lower-layer connection intermediary via SOCKS protocol | Does not natively parse HTTP to enforce WAF rules | Applications needing a generic TCP proxy |
| **NAT/PAT** | Address/port translation during forwarding | Lacks built-in proxy user/app policy logic | Internet egress NAT gateway |
| **Reverse HTTP proxy** | Receives HTTP(S), selects backend by host/path/policy | Typically processes HTTP layer after TLS termination | Ingress/API gateway |
| **L4 load balancer** | Distributes connections/flows | May not decrypt or understand HTTP | TCP/UDP load distribution |
| **Firewall/NGFW** | Controls flows according to policy | Depends on L3–L7 features and inspection | Zone-based egress restriction |

SOCKS does not automatically provide "anonymity" or "data encryption"; those depend on the transport and application. NAT translates IP addresses without authenticating users or filtering URLs. Enterprises commonly combine **NAT + firewall + forward proxy**.

## 8. Forward Proxy and User Identity

An egress proxy may receive traffic from many hosts behind the same NAT IP. If policy relies solely on **source IP**, it may fail to identify the actual user.

Identity sources can include:

- Proxy authentication supported by applications/OS.
- IdP/SSO integration, group membership, and session lifecycle.
- Managed endpoint agent or certificate under an approved model.
- Mapping from NAC/VPN/MDM when backed by trusted data sources.
- Device identity, VLAN, role, or workload identity in internal networks.

### 8.1. 407 vs. 401

**HTTP 407 Proxy Authentication Required** relates to authentication with a **forward proxy**. **HTTP 401 Unauthorized** is typically returned by an origin/application requiring authentication (or by a reverse proxy acting as an application authentication gateway in another context).

Seeing **407** in a browser does not mean the SaaS application password is wrong; check **proxy credentials and policy** separately from website login.

### 8.2. Authentication Is Not Authorization

A user authenticated at the proxy may still receive **403 Forbidden** when accessing a disallowed destination. The proxy should restrict **user/group → service/domain → port/protocol** rather than granting every authenticated user unrestricted Internet access.

When a user leaves the organization, changes groups, or loses a device, there must be a process to **revoke sessions/certificates/agent policies** and verify the client can no longer use old privileges.

## 9. TLS Interception: Benefits, Risks, and Responsibilities

Some secure web gateways perform **TLS inspection**: the proxy acts as the TLS endpoint for the client and opens a separate TLS session to the destination, enabling inspection of HTTP content within an approved scope.

```mermaid
flowchart LR
    C["Managed Client"]
    P["Forward Proxy/TLS Inspection\nEnterprise Trust + Policy"]
    S["External HTTPS Server"]
    C <-->|"TLS Session A\nclient trusts proxy CA per policy"| P
    P <-->|"TLS Session B\nproxy verifies origin certificate"| S
```

**These are two independent TLS sessions**, not end-to-end TLS directly from client to origin.

### 9.1. Minimum Conditions If Deployed

- Appropriate **device management authority and legal/privacy policy basis**; clearly state the scope of inspected traffic.
- Distribute the CA/trust anchor via **MDM/trusted processes**, and protect the issuing CA private key.
- The proxy must **verify the origin certificate/hostname**, never disabling verification to work around compatibility errors.
- Do not apply interception indiscriminately to sensitive applications, client certificates, pinned certificates, or incompatible protocols.
- Decrypted data and logs must be **access-controlled, minimized, protected, and retained according to policy**.
- Accurately monitor handshake errors, browser trust, performance, and false positives.
- Maintain a safe rollback path if deployment breaks legitimate connections.

**Never instruct users to ignore certificate warnings** to "fix" TLS inspection. If the client does not trust the proxy CA or the proxy cannot verify upstream, fix the trust architecture and policy.

### 9.2. TLS 1.3, mTLS, Pinning, and QUIC

- TLS 1.3 encrypts much of the handshake metadata after ServerHello; passive inspection capabilities differ from TLS 1.2.
- **mTLS** requires mutual authentication of client/server certificates; interception may be incompatible without a purpose-built design.
- **Certificate pinning** in some applications can block connections through an inspecting proxy even when the internal CA is trusted by the OS.
- **QUIC/HTTP/3** typically runs over UDP; an HTTP forward proxy handling only TCP CONNECT will not automatically see or process QUIC like HTTPS/TCP.
- Blocking UDP/443 or forcing fallback should not be the default action without evaluating **service impact, privacy, load, and compatibility**.

## 10. Egress Control: Forward Proxies Must Coordinate with Firewalls and DNS

A forward proxy is only effective if the traffic requiring control **actually passes through it**.

A governance architecture may require:

1. Managed user VLANs can reach only **approved proxy endpoints** for web access.
2. Firewalls block **direct outbound** paths outside business requirements, across both IPv4 and IPv6.
3. Policy-aligned DNS resolution: clients use approved resolvers; the proxy uses a trusted resolver for destinations.
4. The proxy validates both the destination name and the final connected IP, especially against **private/link-local/loopback** and internal services.
5. Clear VPN/ZTNA/split-tunnel policies: must remote endpoint traffic traverse the proxy?
6. Approved exceptions for applications that do not support HTTP proxies, paired with compensating controls.
7. Event logs correlating user/device/source zone/destination and policy version.

### 10.1. SSRF and Egress Proxies

**Server-Side Request Forgery (SSRF)** occurs when an application/server is tricked into making requests to unauthorized resources. An egress proxy can help **restrict outbound destinations** from workloads, but it does not fix SSRF bugs in code by itself.

Applications still must:

- Never trust arbitrary URLs from untrusted input.
- Allowlist **destinations and protocols** according to business needs.
- Validate DNS resolution results and post-redirect targets where applicable.
- Block sensitive addresses such as loopback/link-local/metadata services unless required.
- Apply **network segmentation and egress firewalls** to limit blast radius.
- Protect both **IPv4 and IPv6**, not just hardcoded string patterns.

**A proxy must not become a shortcut for workloads** to reach databases, metadata services, or management endpoints. Just because a service can send HTTPS through a proxy does not mean it may call any URL.

## 11. Forward Proxy Caching: Saving Bandwidth Without Violating Access Controls

Caching can reduce load time and bandwidth when multiple clients query the same resource. However, **not every HTTP response can or should be cached**, especially personalized content or sensitive data.

### 11.1. Core Concepts

| Concept | Meaning |
| --- | --- |
| **Cache key** | Fields determining which requests a stored response may be reused for |
| **Cache-Control** | Directives controlling caching, public/private scope, max-age, or no-store depending on context |
| **Vary** | Signal that the response depends on one or more request headers |
| **ETag / Last-Modified** | Supports revalidation when content may have changed |
| **Shared cache** | Proxy serving multiple users, requiring protection of private content |
| **Cache invalidation** | Removing or marking stale data when no longer valid |

**Cache-Control: private** and **no-store** have different semantics; nor should one assume every request with an `Authorization` header may be stored in a shared cache. Apply HTTP caching semantics and product policies rigorously.

### 11.2. Caching Must Never Leak Personal Content

A shared proxy cache with an incorrect **cache key or response policy** could serve User A's account page to User B. Therefore:

- Do not cache responses containing tokens, session cookies, or PII without appropriate policies and safeguards.
- Respect HTTP caching conditions; account for **Vary, Authorization, Cookie**, and tenant partitioning.
- Never use URL path alone as the cache key for identity-dependent content.
- Test requests across two different users/roles, including after session logout.
- When cache poisoning/leakage is suspected, preserve evidence before purging data so investigation remains possible.

## 12. Reverse Proxy: Publishing Services While Shielding and Governing Origins

A **reverse proxy** sits in front of web servers or API backends. Clients access the service via a **public hostname** without needing to know which backend handles the request.

```mermaid
flowchart TD
    Users["Internet Clients"]
    DNS["Public DNS\napi.example.net"]
    Edge["Reverse Proxy / WAF / LB\nTLS + Routing + Security"]
    A["Backend A\n10.20.10.11:8080"]
    B["Backend B\n10.20.10.12:8080"]
    C["Backend C\n10.20.10.13:8080"]
    Sec["Firewall / Segmentation\nOrigin restricted"]
    Users --> DNS --> Edge
    Edge --> Sec
    Sec --> A
    Sec --> B
    Sec --> C
```

The **10.20.10.x** range is an illustrative private block. DNS may point to a CDN/edge or multi-IP load balancers. A reverse proxy **does not guarantee absolute hiding of origin IPs**, so **direct access paths must be restricted** when required by the security model.

### 12.1. Tasks a Reverse Proxy Can Perform

- Accept **TLS/HTTP(S)** connections from clients.
- Route based on **hostname, path, HTTP method, or headers** according to policy.
- Forward requests to backends over TCP, HTTP, HTTPS, or other suitable protocols.
- Enforce authentication/authorization at the gateway layer when designed to do so.
- Apply **WAF** and application-layer rate/bot/DDoS controls.
- Load balance across multiple backends and remove unhealthy nodes from rotation.
- Cache cacheable content; compress/decompress per policy.
- Manage **timeouts, retries, request buffering, and connection pooling**.
- Emit traces/logs/metrics with request identifiers across layers.

**Not every reverse proxy is a WAF or API gateway.** Path-based routing capability does not mean an appliance automatically inspects for SQLi/XSS or enforces user authentication policies.

## 13. Host, SNI, :authority, and Virtual Hosting

A single reverse proxy may serve multiple applications:

```text
api.example.net   -> upstream api-service
www.example.net   -> upstream web-service
admin.example.net -> upstream admin-service (restricted)
```

To select the right virtual host/certificate, understand:

- **TLS SNI**: hostname proposed by the client during the TLS handshake, typically used to choose the certificate.
- **HTTP/1.1 Host**: authority name in the HTTP request.
- **HTTP/2/HTTP/3 :authority**: pseudo-header representing authority per protocol mechanics.
- **URL path/method**: additional details used for routing under application policy.

**SNI and HTTP Host/:authority are not the same field.** Proxies should handle mismatches under an explicit policy to avoid forwarding requests to unintended backends.

### 13.1. The Default Virtual Host Must Be Safe

If a request uses an **unknown hostname**, it must not automatically fall through to an **admin backend** or sensitive origin just because that upstream was configured first. A sound design uses a default route returning **404/421 or denying per policy**, with appropriate logging.

Applications that construct absolute URLs, redirects, or password-reset links from **Host/forwarded host** must validate inputs. Using client-supplied hostnames without validation can enable **Host header injection**, improper redirects, or links pointing to unintended domains.

## 14. TLS at Reverse Proxies: Termination, Passthrough, and Re-encryption

Three deployment models must be distinguished:

| Model | Does proxy read HTTP? | Who holds certificate/key? | Key points to protect |
| --- | --- | --- | --- |
| **TLS termination** | Yes, after decryption | Reverse proxy/edge | Edge keys, internal HTTP hop, and plaintext access permissions |
| **TLS passthrough** | Usually does not read HTTP payload; may route via limited metadata | Backend or downstream TLS endpoint | Reduced L7 WAF capability; protocol-level traffic management |
| **TLS re-encryption** | Yes at proxy; opens new TLS session to upstream | Edge and backend with separate keys/trust | Backend certificate verification, hostname/SNI, and mTLS if required |

```mermaid
flowchart LR
    Client["Public Client"]
    Edge["Reverse Proxy\nTLS A terminate"]
    Backend["Backend\nTLS B terminate"]
    DB["Database / Queue"]
    Client <-->|"TLS session A"| Edge
    Edge <-->|"TLS session B if re-encrypt"| Backend
    Backend -->|"Policy-controlled separate channel"| DB
```

If Edge decrypts and sends plaintext HTTP to Backend, that segment **is no longer protected by TLS**. A private network is not automatically unconditionally trusted; security requirements depend on data classification and trust boundaries.

### 14.1. Upstream Certificates Are Not Optional Decoration

When re-encrypting, the reverse proxy must verify the **backend certificate chain, SAN/hostname, validity period, and trust anchor** per configuration. Enabling upstream encryption while **disabling certificate verification** can encrypt traffic to the wrong peer.

With edge–backend **mTLS**, the proxy also proves its client identity to the backend under an approved trust model. Proxy identity is not automatically end-user identity: if the backend requires user identity, use an appropriate **signed token, trusted auth gateway/headers, or application session** mechanism.

## 15. Client IP, X-Forwarded-For, Forwarded, and PROXY Protocol

When a reverse proxy opens a connection to a backend, the **source IP of the backend TCP connection is typically the proxy's IP**, not the Internet user's IP. Applications need the original client address for logging, rate limiting, and auditing, but must obtain it through trusted mechanisms.

### 15.1. Common Fields

| Field/Mechanism | Intended information | Risk |
| --- | --- | --- |
| **X-Forwarded-For** | Chain of client/proxy addresses across hops | Can be spoofed by the client if proxy/app lacks controls |
| **Forwarded** | Standardized HTTP header describing for/by/host/proto | Likewise: trusted only when source and handling are verified |
| **X-Forwarded-Proto** | Original scheme, usually http or https | Can distort secure redirects/cookie policies if arbitrary input is trusted |
| **X-Forwarded-Host** | Original hostname per some proxy conventions | Host header injection risk if used without validation |
| **PROXY protocol** | Passes connection metadata across supporting proxies/hops | Must restrict to **trusted senders**; never expose openly to Internet |
| **Remote socket IP** | IP directly connecting to backend | Often proxy/LB/NAT, not necessarily the originating client |

### 15.2. Trust Boundary Rules

If an **Internet client** can send a pre-populated `X-Forwarded-For` and the backend trusts the **first element unchecked**, the client can spoof the IP used for auditing or allowlists. Safe handling:

1. **Block direct access** to the backend when requests must traverse the edge.
2. Only **trust headers from verified trusted proxies/hops** via network policy and framework configuration.
3. At the untrusted ingress boundary, the proxy must **strip/overwrite/sanitize forged headers** by design rather than forwarding blindly.
4. Across multiple proxies, configure the **trusted proxy chain or trusted CIDRs** and tested client-IP selection ordering.
5. Never treat a standalone `X-Forwarded-For` value as proof of user authentication; use tokens/sessions/mTLS identities when needed.
6. Validate **Forwarded host/proto** before generating absolute URLs, cookie flags, or redirects.

**No single "always take the leftmost IP" rule fits all topologies.** Client IP selection depends on the trusted proxy path and how proxies append or rewrite headers.

### 15.3. Is PROXY Protocol Needed?

When an L4 load balancer does not parse HTTP, **PROXY protocol** can carry source/destination addresses to supporting backends. However, if a backend accepts PROXY protocol on a port reachable directly by Internet clients, untrusted clients can inject forged metadata. Restrict that port to **trusted LBs/endpoints only** and test compatibility.

## 16. Reverse Proxy and WAF/API Gateway Defenses

Reverse proxies often host a **Web Application Firewall (WAF)** or API gateway. Controls may include:

- Inspecting request semantics after **valid TLS decryption**.
- Enforcing **request size, header count, HTTP method, content type, and path normalization** aligned with the application.
- Analyzing SQLi/XSS patterns, bots, or scanning behavior via rule sets and engines.
- Enforcing **rate limits, quotas, and authentication prechecks** on sensitive routes.
- Blocking or restricting access to **admin/debug/internal endpoints**.
- Forwarding logs to a SIEM, distinguishing rule false positives from genuine incidents.
- Applying policies by **Host, route, tenant, or user identity** where supported.

### 16.1. WAF Does Not Replace Secure Coding

A WAF can block certain payload patterns or anomalous requests, but cannot fix:

- Broken Object Level Authorization (BOLA/IDOR).
- Business logic flaws or race conditions.
- SQL queries concatenated from input instead of prepared statements.
- SSRF when a server initiates requests to unauthorized destinations.
- Overly permissive scopes assigned to valid API accounts.

Applications still require **secure coding, service-level authorization checks, context-aware input validation, dependency patching, and security testing**. A WAF is a risk-reduction layer, not a license to skip root-cause fixes.

### 16.2. Origin Bypass

Placing a WAF in front of an application fails if the **origin server still has a public IP/port accepting direct Internet connections**. Requests can take the direct path and bypass the WAF.

Requirements:

- Allow only **trusted edge addresses/private links** to reach the origin per platform design.
- Protect secrets/certificates used for edge–origin source authentication.
- Review **IPv6, legacy DNS records, staging endpoints, management ports, and secondary cloud load balancers**.
- Enforce application authentication/authorization at the origin rather than relying solely on "hidden origin IPs."
- Test that **valid paths through the WAF work** and **direct paths are blocked** within authorized lab/asset scope.

## 17. HTTP Request Desynchronization and Parser Discrepancies

When multiple HTTP components process a request, they must **agree on message boundaries**. If a reverse proxy and backend interpret framing or headers differently, a class of vulnerabilities known as **HTTP request smuggling/desynchronization** can occur.

Potential sources of divergence:

- Inconsistent handling of **Content-Length** and **Transfer-Encoding** in HTTP/1.x.
- Duplicate or malformed headers, whitespace, or differing normalization rules.
- Protocol translation between **HTTP/2/HTTP/3 and HTTP/1.1** at the gateway.
- Reusing an upstream connection that is in an out-of-sync state.
- Differences in URL/path/authority parsing between the WAF/proxy and the application framework.

### 17.1. Defense Rather Than Payload Hunting

1. Keep **proxies, HTTP servers, and frameworks** patched.
2. Configure strict standards-compliant HTTP parsing/normalization, **rejecting ambiguous requests** where supported.
3. Verify header forwarding and h2→h1 translation behavior for the specific proxy.
4. Enforce request size/count limits without disabling validation to accommodate broken clients.
5. Run **regression tests** in a lab to confirm edge and backend parse identical request boundaries.
6. Correlate anomalous 4xx/5xx spikes, request-count mismatches, and upstream connection errors.

Do not test desynchronization payloads against unauthorized production systems; parser bugs can impact other users' requests.

## 18. Load Balancing: L4, L7, and the Role of Reverse Proxies

**Load balancing** distributes connections or requests across multiple instances to increase capacity and support maintenance/failover. Reverse proxies often perform **L7 load balancing**, while an L4 load balancer may sit in front of reverse proxies.

| Layer | Data typically used for distribution | Example capabilities |
| --- | --- | --- |
| **L4** | TCP/UDP flow, IP/port, connection state | Select TCP/UDP endpoint, passthrough, PROXY protocol |
| **L7** | Host/path/header, HTTP method, cookie, auth context when decrypted | Route API versions, canary, WAF, header transformation |
| **DNS-level distribution** | DNS answers and health policy | Region/site steering; subject to caching and TTL |
| **Service mesh / application routing** | Service identity, route metadata, and policy | Retries/circuit breakers/traffic splitting per workload |

**An L4 LB does not automatically read HTTPS payloads** unless configured with termination/inspection features. **An L7 LB typically needs to see HTTP** after termination to route by path; a TCP passthrough proxy is not automatically an L7 reverse proxy.

### 18.1. A Request May Traverse Multiple Layers

```mermaid
flowchart LR
    C["Client"]
    D["DNS/GSLB\nselects region"]
    LB["L4 LB\nselects edge"]
    RP["L7 Reverse Proxy/WAF\nHTTP route"]
    S1["Service 1"]
    S2["Service 2"]
    C --> D --> LB --> RP
    RP --> S1
    RP --> S2
```

Each layer introduces a **failure domain** with its own logs and health checks. If users see 503, determine whether the error comes from **DNS, L4, L7, or the application** rather than checking only the first LB dashboard.

## 19. Load Balancing Algorithms and Health Checks

| Algorithm | Idea | Notes |
| --- | --- | --- |
| **Round robin** | Cycles sequentially across upstreams | Does not reflect per-request weight/cost |
| **Weighted round robin** | Higher-weight nodes receive more turns | Weights should reflect actual capacity |
| **Least connections** | Prefers nodes with fewer active connections | Long-lived connections and short requests skew metrics |
| **Weighted least connections** | Combines active connections and weights | Requires understanding how the product estimates load |
| **Hash / consistent hash** | Selects node based on a key | Can create skew; protect key/identity inputs |
| **Latency/response-time based** | Adjusts using timing metrics | Can overreact to noisy metrics or brief overload |
| **Random / power of two choices** | Picks randomly, optionally comparing a few candidates | Behavior depends on product algorithm |

No single algorithm is optimal for every application. With HTTP/2, one connection can carry **many concurrent streams**; "least TCP connections" does not always reflect actual request load.

### 19.1. Liveness, Readiness, and Health Checks

Health checks can evaluate:

- **TCP port reachable:** port accepts connections, does not prove the app is ready.
- **TLS handshake:** verifies certificate/trust if the health checker validates peers.
- **HTTP readiness endpoint:** is the app ready to serve traffic?
- **Dependency-aware check:** checks DB/cache/queue to an appropriate degree; avoid health endpoints that generate heavy load or cascading failures.
- **Passive health:** observes failures/timeouts on real traffic where supported.

Health checks should configure **interval, timeout, failure threshold, and recovery threshold** to prevent rapid removal/re-addition (*flapping*). Likewise, do not rely solely on a single endpoint returning HTTP 200 if core business paths are broken.

### 19.2. Fail-Open vs. Fail-Closed When All Upstreams Are Unhealthy

If every backend reports unhealthy:

- Some LBs **return 503** instead of forwarding requests to unready nodes.
- Other products offer a **fail-open** mode that sends traffic despite failed health checks.

You must know your **platform's actual mechanism and business risk**, rather than assuming one behavior is always right. Fail-open may preserve partial service during false-positive check failures, but can also worsen overload or route requests to unsafe backends.

## 20. Sticky Sessions and Stateless Application Design

**Session affinity / sticky sessions** attempt to keep a client's or session's requests on the same backend. Enforcement may rely on cookies, source IP, route keys, or LB-managed session identifiers.

Benefit: enables legacy applications storing sessions in backend memory to run across multiple nodes.

Limitations:

- If a node fails, clients may lose state.
- Load becomes skewed if certain clients/sessions are heavy.
- Source IP affinity is unstable when many users share a proxy or CGNAT.
- Affinity cookies require proper **Secure/HttpOnly/SameSite** attributes, scope, and signing by design.
- Client reconnects, WebSockets, and long-polling may require special handling.

**Prefer distributed session designs**: external session stores, controlled tokens, databases, or state replication rather than permanent reliance on a single node. Still, do not assume every application must be strictly stateless; decide based on workload.

## 21. Timeouts, Retries, Circuit Breakers, and Idempotency

A reverse proxy may fail to reach an upstream or wait too long. How this is handled affects both **availability** and duplicate business operations.

| Mechanism | Meaning | Risk |
| --- | --- | --- |
| **Connect timeout** | Time limit to establish an upstream connection | Too short causes false errors on slow networks |
| **Read/response timeout** | Waiting for upstream data within defined bounds | Too long holds resources and masks hung apps |
| **Idle timeout** | Closes inactive connections | Can sever WebSocket/streaming if misconfigured |
| **Retry** | Retries on another upstream/connection | **Re-executes operations with side effects** |
| **Circuit breaker** | Throttles traffic to failing dependencies | Poor tuning blocks too long or triggers cascading failure |
| **Connection pooling** | Reuses upstream connections | Can expose parser/identity issues if reused improperly |
| **Backpressure** | Controls rate/buffering when upstream slows | Unbounded buffers exhaust memory |

### 21.1. Why Retrying POST Can Be Dangerous

An order-creation request may have been executed successfully by the backend while the response was lost before reaching the proxy. If the proxy automatically **retries POST** without idempotency controls, two orders could be created.

Requirements:

- Retry only when **method semantics, request state, and business logic** permit.
- Implement **idempotency keys / transaction guarantees** for state-changing APIs where needed.
- Bound retry count, retry budgets, and jitter/backoff per platform.
- Avoid stacked retries across **client + proxy + service mesh** multiplying load excessively.
- Track metrics for request attempts, duplicate operations, and upstream errors.

**Standard safe/idempotent HTTP method semantics** are an important guide, but poorly implemented apps can still trigger side effects on GET or other methods. Test against the actual backend.

## 22. Reverse Proxy Caching, CDNs, and Cache Poisoning Risks

Reverse proxies/CDNs can cache responses to accelerate static assets or suitable APIs. However, sharing cache improperly across clients or tenants can leak data.

### 22.1. Cache Keys and Normalization

A cache key typically incorporates **scheme, host, path, query, method, and selected headers/variants** per policy. If the proxy and backend interpret hostnames, query parameters, or headers differently, a response generated under condition A may be served for condition B.

Essential controls:

1. Cache only approved routes and status codes.
2. Honor **Cache-Control, Vary, Authorization, Set-Cookie** per valid HTTP caching rules.
3. Never cache responses containing private data unless **cache partitioning and access control** are fully engineered.
4. Implement cache key versioning/invalidation on application updates.
5. Ensure client-supplied Host/Forwarded headers cannot alter cache namespaces outside policy.
6. Test the same URL under **two different users/tenants**; confirm zero cross-leakage.
7. During incidents, inspect cache logs, proxy configs, and response headers before broad purges if evidence preservation is needed.

### 22.2. Is a CDN a Reverse Proxy?

A CDN providing HTTP edge termination, caching, TLS/WAF, and origin fetch typically **acts as an edge reverse proxy**. However, a CDN encompasses multiple services, features, and PoPs; do not treat **all CDNs as a single uniform reverse proxy configuration**.

When troubleshooting, distinguish **edge POP, regional cache, origin shield, internal reverse proxy, and backend app**.

## 23. WebSocket, gRPC, HTTP/2, and HTTP/3 Through Proxies

Not every application uses short HTTP/1.1 requests:

- **WebSocket** undergoes an HTTP setup/upgrade (or equivalent mechanism) and then maintains long-lived bidirectional communication.
- **gRPC** typically uses HTTP/2 with concurrent streams; it may require trailer support, streaming, and long-lived connections.
- **HTTP/2** multiplexes multiple requests over a single TCP connection.
- **HTTP/3/QUIC** uses UDP and integrated TLS 1.3 over QUIC, unlike HTTP over TCP.

### 23.1. Common Issues

| Symptom | Hypothesis to check |
| --- | --- |
| REST APIs work, WebSockets drop after idle | Proxy/LB idle timeout or improper upgrade/persistent connection support |
| gRPC fails through L7 LB | HTTP/2 support, authority/trailers, upstream protocol, or gRPC-aware health check |
| HTTP/3 clients fall back to HTTP/2 | UDP/443 blocked, QUIC unsupported, or endpoint policy |
| Multiple streams on one connection skew load | LB balances by connection instead of request/stream |
| Streaming connection stalls with full buffers | Inappropriate proxy buffering/backpressure and limits |
| WebSocket opens without AuthZ | Authenticated only at handshake, missing message/session authorization |

**Do not treat "proxy supports HTTPS" as a guarantee for every transport or application protocol.** Test each real traffic pattern alongside timeout and stream policies.

## 24. DNS, Routing, SNI, IPv6, and Proxies in Cloud/Hybrid Environments

### 24.1. DNS Resolution at a Forward Proxy

When a client sends **CONNECT hostname:port**, the proxy usually performs DNS lookup by design; if the client sends an IP or uses SOCKS/HTTP proxy modes differently, DNS resolution responsibility between client and proxy can shift.

Know:

- Which resolver determines the destination IP.
- Whether split DNS or private zones apply to the proxy.
- Whether hostnames legitimately rotate RRsets via CDN/geo-DNS and TTLs.
- Whether the proxy checks the resolved IP against a **network egress allowlist**.
- Whether policies are re-evaluated appropriately upon destination IP changes or redirects.
- Whether IPv6 AAAA records are governed alongside IPv4 A records.

### 24.2. DNS and Reverse Proxies

Public DNS may point hostnames to a **CDN/WAF/LB** rather than the origin. The reverse proxy then selects backends via **routing/service discovery**. A valid DNS record does not guarantee healthy upstreams, valid TLS certificates, or healthy application responses.

### 24.3. Cloud Service Mesh, Ingress, and Egress

In Kubernetes/microservices environments:

- **Ingress controllers / Gateway API implementations** act as reverse proxies for cluster ingress traffic.
- **Egress gateways** or outbound proxies enforce external service access policies.
- **Service mesh sidecars/proxies** sit between workloads to handle mTLS, traffic policy, retries, and telemetry.
- **Cloud LBs / managed API gateways** combine L4/L7 routing, rate limiting, and authorization depending on the service.

Check for **direct bypass paths**, Service/Ingress/Gateway routes, security groups, network policies, IAM, certificate trust, and workload identities. A sidecar proxy does not guarantee all cluster traffic traverses it if topology or policy allows exceptions.

## 25. Pseudo-Policy for a Secure Forward Proxy

Below is a **policy intent** example, not syntax to paste into Squid, Envoy, NGINX, or a cloud product.

```yaml
policy_id: EGRESS-WEB-STAFF
purpose: "Control employee web access"
source:
  network_zone: managed-employee
  require_device_posture: compliant
  require_user_authentication: true
destination:
  allowed_protocols: [http, https]
  connect_ports: [443]
  allowed_categories: [business-approved, collaboration]
  deny_networks:
    - loopback
    - link-local
    - private-management
    - cloud-metadata
  validate_resolved_ip_against_policy: true
  recheck_redirects_when_applicable: true
traffic:
  log_policy_decision: true
  tls_interception:
    enabled: false
    exception_process: security-review
  maximum_concurrent_connections: reviewed-capacity
exceptions:
  owner_required: true
  expiry_required: true
  deny_bypass_without_approval: true
monitoring:
  send_to: siem
  protect_user_privacy: true
  alert_on_unknown_proxy_or_direct_egress: true
```

Values such as **private-management** are policy labels, not engine CIDR syntax. Real implementations must verify how the platform expresses URLs/ports, regex, CIDRs, DNS pinning, and authentication.

### 25.1. Assumptions That Must Not Be Skipped

- Client authentication to a proxy **does not mean** all egress destinations are allowed.
- A proxy with strong ACLs still needs a **firewall blocking direct egress** if proxy use is mandatory.
- "Allow domain" policies must account for **DNS results, redirects, and IPv6** per product behavior.
- Prevent the proxy from initiating requests to **management/metadata/loopback** addresses just because a client supplies a valid-looking external name.
- TLS inspection must be decided separately based on **privacy policy, key security, and compatibility**.

## 26. Pseudo-Policy for Reverse Proxy and Load Balancing

```yaml
policy_id: INGRESS-PUBLIC-API
asset: api.example.net
listener:
  protocol: https
  tls_certificate: managed-public-certificate
  require_sni_hostname_match: true
  default_virtual_host_action: reject
  supported_application_protocols: [http1, http2]
network:
  origin_access:
    only_from_trusted_edge: true
  trusted_forwarding_peers:
    - "10.20.0.0/24"  # example private LB subnet; never blindly trust all private IPs
identity_headers:
  strip_untrusted_forwarded_headers: true
  set_canonical_client_ip_from_trusted_chain: true
  reject_unapproved_hostnames: true
security:
  waf_policy: approved-api-ruleset
  request_size_limit: reviewed
  rate_limit: per-identity-and-source-policy
  resource_authorization: enforced-by-app
upstream:
  service: api-backend
  protocol: https
  tls_verify_peer_certificate: true
  expected_server_name: api.internal.example.net
  load_balance: weighted-round-robin
  health_check:
    type: application-readiness
    interval: reviewed
  retry:
    only_when_safe: true
    budget: reviewed
observability:
  request_id: generated-at-edge
  log_upstream_latency: true
  redact_credentials_and_tokens: true
change:
  require_positive_and_negative_tests: true
  rollback_artifact: previously-reviewed-config
```

This is an **intent model**, not a schema for any specific proxy. Real deployments must check public/private CA usage, trusted CIDRs, WAF exclusions, gRPC/HTTP/3 support, health checks, retry semantics, and backend routes.

## 27. Multi-Hop Monitoring and Logging

When traffic traverses multiple proxies, a single request may generate **multiple connection IDs, IPs, status codes, and timestamps**. Correlation fields are essential across hops.

| Log field | Question answered | Notes |
| --- | --- | --- |
| **Timestamp/zone** | When did it occur? | Time synchronization, timezone/UTC |
| **Request ID/trace ID** | Which hops did the same request traverse? | Prevent clients from controlling trusted IDs |
| **Client observed IP** | Where did the proxy receive the request from? | May be LB/CDN or NAT |
| **Canonical client IP** | What source IP is derived from the trusted proxy chain? | Trusted only per topology/config |
| **Authenticated identity** | Which user/service/device? | Never log sensitive passwords/tokens |
| **Proxy decision** | Allow, deny, auth required, WAF action? | Log policy/rule ID |
| **Host/SNI/ALPN** | Which service/protocol did the client request? | TLS metadata may be limited without termination |
| **Upstream target** | Which backend was selected? | Include service ID and IP/port where needed |
| **HTTP status** | What did the proxy return to the client? | Distinguish proxy status from upstream status |
| **Upstream status** | What did the backend return to the proxy? | 502 may indicate proxy–backend error |
| **Connect/TLS/TTFB latency** | Is the bottleneck DNS, TCP, TLS, or app? | Define metrics per product |
| **Bytes/packets** | Traffic volume and anomaly indicators? | Does not guarantee valid payload |
| **Cache status** | HIT/MISS/BYPASS/REVALIDATED? | Bad cache keys can leak data |
| **Retry count** | How many times was the request sent to backends? | Protect business idempotency |

### 27.1. Illustrative Log Sample

```json
{
  "timestamp": "2026-11-28T07:00:00Z",
  "edge_request_id": "req-demo-001",
  "role": "reverse-proxy",
  "public_host": "api.example.net",
  "client_ip_from_trusted_chain": "198.51.100.25",
  "upstream": "api-backend-02",
  "tls_frontend": "tls1.3",
  "tls_upstream_validated": true,
  "http_status_to_client": 200,
  "http_status_from_upstream": 200,
  "upstream_connect_ms": 8,
  "total_duration_ms": 42,
  "cache_action": "bypass",
  "waf_action": "allow",
  "policy_id": "INGRESS-PUBLIC-API",
  "sensitive_fields_logged": false
}
```

All values are **illustrative data**; **198.51.100.0/24** is a documentation address block. Logs must be protected because hostnames, URLs, user IDs, client IPs, and timestamps can expose personal or sensitive information.

### 27.2. Separating Logs Per Hop

An HTTP **504** at a reverse proxy may occur when a backend **fails to return a response within the timeout**, rather than the backend actually sending HTTP 504. When investigating, compare:

- What status did the proxy return to the client?
- Was an upstream connection opened?
- Did the backend receive the request, and what status did it log?
- Did retries send the request to multiple nodes?
- Where are deadlines/timeouts configured across client, L7 proxy, LB, and service mesh?
- Are queues, pools, CPU, or database dependencies saturated?

## 28. Common Error Codes and How to Distinguish Them

| Code/Status | Common meaning | Hypotheses to check |
| --- | --- | --- |
| **407 Proxy Authentication Required** | Forward proxy requires authentication | Proxy auth/session/identity policy |
| **401 Unauthorized** | Origin/app or auth gateway requires authentication | Token/cookie/IdP or app auth |
| **403 Forbidden** | Access denied by policy | Forward proxy deny, WAF, authorization, or backend |
| **404 Not Found** | Route/resource does not exist | Virtual host, path rewrite, or app endpoint |
| **421 Misdirected Request** | Request sent to an endpoint not authoritative for the authority | SNI/:authority, connection reuse, and virtual hosting |
| **429 Too Many Requests** | Rate limit or quota exceeded | Proxy/gateway or application |
| **502 Bad Gateway** | Proxy received an invalid/error upstream response or could not communicate properly | Upstream TLS trust, connection reset, protocol mismatch |
| **503 Service Unavailable** | Service unavailable/overloaded, no healthy backends, or policy | Health checks, capacity, draining |
| **504 Gateway Timeout** | Gateway did not receive a timely upstream response | Connect/read timeout, slow backend, network loss |
| **TLS alert / cert error** | TLS handshake/verification failed | SNI, SAN, CA trust, expiry, cipher/version |
| **DNS resolution error** | Destination IP could not be resolved or used | Resolver, split DNS, private zone, IPv6 |

**A single status code does not imply a single root cause.** Whether a code originated at the proxy or the application must be verified via headers, logs, and timelines; products also emit internal error codes.

## 29. Diagnostic Workflow: Checking Boundary by Boundary

```mermaid
flowchart TD
    Alert["Client reports error through proxy"]
    Role{"Forward or\nReverse proxy?"}
    F1["Forward: client proxy config,\nPAC/auth, egress firewall"]
    F2["Forward: CONNECT/HTTP policy,\nDNS, target IP/port"]
    R1["Reverse: public DNS,\nSNI/Host, TLS, and WAF"]
    R2["Reverse: route/backend selection,\nhealth, upstream TLS"]
    Common["Check ACL, DNS, route,\nTLS, timeouts, bytes/status"]
    App["Check app AuthN/AuthZ,\ntraces, and dependencies"]
    Verify["Compare allow/deny tests,\nlatency, logs, and rollback"]
    Alert --> Role
    Role -- Forward --> F1 --> F2 --> Common
    Role -- Reverse --> R1 --> R2 --> Common
    Common --> App --> Verify
```

### 29.1. Step 1 — Identify the Role Correctly

Ask: is the request **outbound from a client** or **inbound from the Internet to an application**? Which client, hostname, proxy, destination/backend, port, and protocol? Is TLS termination involved?

### 29.2. Step 2 — Locate the First Failure Point

For a forward proxy: verify whether the client uses the right proxy, check **407/403**, identify who performs DNS resolution, and check whether the destination is denied by an egress ACL.

For a reverse proxy: verify public DNS, **SNI/certificate, Host/path rule, WAF decision, and backend health/routing**. If the proxy receives the request but the backend does not, investigate the proxy–backend boundary.

### 29.3. Step 3 — Verify Live Connectivity, Not Just Dashboards

A "healthy" UI indicator is not proof enough. Test **real application access** with a valid identity, while verifying **unauthorized paths** remain blocked.

### 29.4. Step 4 — Controlled Remediation

Change one layer at a time when feasible; maintain a baseline and rollback plan. Never disable TLS verification, WAF, or firewalls across the board just to fix one broken service; pinpoint the exact rule, dependency, and exception impact.

## 30. Safe Verification Commands Within Authorized Scope

The commands below **do not modify proxy configs**; they only observe connections to endpoints you own or are authorized to test. Use illustrative hostnames, IPs, and URLs; do not run against unauthorized third-party systems.

### 30.1. Using curl Through an Explicit Forward Proxy

```bash
# View HTTP headers and connection details through a lab proxy only
curl -I -v --proxy http://proxy.corp.example.net:3128 \
  https://www.example.net/

# Check response when accessing an HTTP (non-HTTPS) service
curl -I -v --proxy http://proxy.corp.example.net:3128 \
  http://www.example.net/

# Inspect HTTPS connection details to a reverse proxy
curl -I -v https://api.example.net/
```

Notes:

- Proxy addresses and hostnames are examples; **proxy.corp.example.net** will not resolve outside a corporate network.
- **curl -I** sends HEAD; an application that does not support HEAD may return **405** even when the proxy/TLS works.
- **Never** pass proxy passwords directly on a command line that gets logged in history; use credential mechanisms supported by your managed environment.
- Do not use options that disable certificate verification to force a "passing test" in security operations.

### 30.2. Inspecting HTTP Response Headers and TLS

```bash
# Inspect HTTP status and response headers from a reverse proxy
curl -I -v https://api.example.net/health

# Observe the certificate actually presented by the TLS endpoint, with SNI/hostname verification
openssl s_client -connect api.example.net:443 \
  -servername api.example.net \
  -verify_hostname api.example.net \
  -verify_return_error
```

These results reflect the **endpoint the client connects to**, which may be a CDN/LB/WAF rather than the backend behind it. To inspect backend TLS, test from an **authorized infrastructure path** with the proper trust store rather than bypassing production controls.

### 30.3. Checking DNS and Routing on Linux

```bash
# Addresses, routing, and DNS on the test host
ip -br address
ip -4 route show
ip -6 route show
resolvectl status

# Inspect DNS answers if dig is installed
dig api.example.net A
dig api.example.net AAAA
```

`resolvectl` applies only when systemd-resolved is used; some browsers/apps use their own DoH resolvers. Determine **whether DNS resolution occurs on the client or at the proxy** before drawing conclusions.

### 30.4. Windows PowerShell

```powershell
# Proxy and network status via Windows-supported commands
netsh winhttp show proxy
Get-NetIPConfiguration
Get-DnsClientServerAddress
Get-NetRoute -AddressFamily IPv4

# Check TCP connectivity for an authorized target
Test-NetConnection -ComputerName api.example.net -Port 443
```

**WinHTTP proxy settings do not necessarily reflect every browser/app proxy**, since WinINET, PAC files, environment variables, and per-client settings may differ. **Test-NetConnection** verifies TCP reachability within that scope, not that traffic traversed the proxy or that the backend succeeded.

### 30.5. Scoped Packet Capture

In a lab or authorized environment:

```bash
# Capture at most 100 packets between client and proxy on the specified interface
sudo tcpdump -ni eth0 -c 100 'host 192.0.2.10 and tcp port 3128'
```

**192.0.2.0/24** is a documentation range. Captures may contain plaintext HTTP requests, hostnames, and sensitive metadata; capture only with authorization, protect pcaps, and avoid capturing raw credentials. For HTTPS tunnels, a pcap at the proxy does not automatically decrypt HTTP bodies.

## 31. Operational Scenario A — Forward Proxy Authenticates, but SaaS Is Unreachable

**Context:** An employee has logged into SSO and connected to VPN successfully, yet opening **https://collab.example.net/** fails.

**Symptoms:** The browser reports proxy authentication failure or access denied.

**Investigation:**

1. Verify whether the client uses the correct **PAC/explicit proxy** after VPN connects.
2. If **407** appears, check proxy session/SSO/group mapping rather than needlessly resetting the SaaS password.
3. If **403** appears, inspect egress rules, category/destination allowlists, and approved redirects.
4. Compare **DNS resolution at the proxy**, destination IP, IPv6, and CONNECT port.
5. Check whether a firewall blocks the path to the proxy or from the proxy to the Internet.
6. If TLS inspection is authorized and enabled, check CA trust and origin certificate verification.

**Remediation:** Fix the exact identity, policy, DNS, or routing issue and test with an authorized account—never open full Internet access or enable DIRECT bypass just to get one app working.

## 32. Operational Scenario B — Reverse Proxy 502 Due to Backend TLS

**Context:** Clients complete TLS 1.3 to the WAF for **api.example.net**, but requests return **502 Bad Gateway**.

**Hypothesis:** The proxy fails to verify the upstream certificate because the SAN does not match **api.internal.example.net**, an intermediate CA is missing, or upstream mTLS is misconfigured.

**Investigation:**

- Separate **client → WAF** and **WAF → backend** into two TLS sessions.
- Inspect the certificate/SNI/trust store on the **failing segment**.
- Check proxy upstream connection logs and verify whether app logs show incoming requests.
- Compare whether health checks perform the same TLS verification as live requests.
- Check routing/firewalls between proxy and backend before blaming certificates exclusively.

**Remediation:** Fix upstream identity/PKI/mTLS and re-test. **Never disable upstream verification** or revert to plaintext HTTP if policy requires backend encryption.

## 33. Operational Scenario C — Incorrect Rate Limiting Due to X-Forwarded-For

**Context:** Several Internet users are blocked with 429, while backend audit logs show strange IPs sent by clients in headers.

**Hypothesis:** The backend or reverse proxy **trusts client-supplied X-Forwarded-For**; the rate-limiting algorithm uses an unnormalized client IP.

**Investigation:** Inspect the placement of CDN/LB/WAF, which hops are **trusted**, whether the edge strips/appends/overwrites headers per policy, and how the backend framework configures trusted proxies/CIDRs.

**Remediation:** Lock down the trust boundary, never trust headers directly from the Internet, use the canonical client IP confirmed by a trusted edge or rate limit by **authenticated identity** where appropriate. Test for false positives affecting users behind CGNAT/shared proxies.

## 34. Operational Scenario D — New Deployment Drops WebSockets After 60 Seconds

**Context:** REST requests work normally, but realtime WebSocket connections drop after an idle period.

**Possibilities:** Proxy/LB idle timeout, WebSocket upgrade handling, upstream keepalive, or firewall/NAT state timeouts. Actual timeout values depend on product and configuration; **60 seconds is only a scenario value**.

**Investigation:** Check the negotiated protocol, HTTP/1.1 Upgrade/Connection semantics where applicable, HTTP/2 stream state if used, per-hop idle timeouts, and application heartbeats.

**Remediation:** Tune timeouts/keepalive/backpressure in a tested manner while protecting resources, and confirm legitimate clients reconnect safely. Avoid unlimited timeouts or unbounded connection counts.

## 35. Operational Scenario E — Proxy Does Not Prevent Direct Origin Traffic

**Context:** An application is fronted by a CDN/WAF, yet authorized testing shows the origin still accepts direct connections bypassing the edge.

**Risk:** Requests can **bypass edge WAF, rate limiting, or access logs**, and may encounter different certificates, auth, or security headers.

**Investigation:** Check historical public IPs/DNS records, IPv6, security groups, secondary load balancers, NAT, firewall rules, and private link configurations. Do not scan or test assets outside the authorized scope.

**Remediation:** Restrict origin reachability to **trusted edges/private networks**, maintain independent application authentication/authorization, and verify that traffic through the WAF succeeds while direct access is blocked.

## 36. Forward Proxy and Reverse Proxy Test Matrix

| Test | Scope | Authorized/lab test condition | Expected result |
| --- | --- | --- | --- |
| **T01** | Forward | Managed user uses valid explicit proxy | Proxy authenticates and permits approved destination |
| **T02** | Forward | Unauthenticated user | 407/deny per policy |
| **T03** | Forward | Valid user accessing destination outside allowlist | Denied, policy ID logged |
| **T04** | Forward | Client attempts direct egress when proxy is mandatory | Firewall blocks bypass path |
| **T05** | Forward | CONNECT to out-of-policy port | Denied |
| **T06** | Forward | Destination resolves to private/loopback/link-local outside policy | Tunneling to sensitive resources blocked |
| **T07** | Forward | Untrusted or tampered PAC source in lab | Client/MDM policy rejects unapproved sources |
| **T08** | Forward | TLS inspection if approved | Client and origin verified; logging stays within scope |
| **T09** | Forward | App with pinned cert/mTLS incompatible with inspection | Handled via explicit policy exception without disabling verification |
| **T10** | Forward | IPv4/IPv6/DoH/QUIC per policy | No unintended bypass |
| **T11** | Reverse | Valid SNI/Host | Correct TLS certificate and backend |
| **T12** | Reverse | Unknown/mismatched hostname | Default route denies; never routes to admin backend |
| **T13** | Reverse | Direct request to origin bypassing edge | Blocked by firewall/ingress policy |
| **T14** | Reverse | Client sends forged X-Forwarded-For | Canonical IP cannot be manipulated |
| **T15** | Reverse | PROXY protocol from trusted LB only | Backend rejects metadata from untrusted sources |
| **T16** | Reverse | Backend certificate with wrong SAN/CA | Re-encryption fails safely with alert |
| **T17** | Reverse | Unhealthy backend | LB removes node and routes to healthy nodes |
| **T18** | Reverse | All upstreams unhealthy | Responds per fail-open/closed policy, no arbitrary fallback |
| **T19** | Reverse | HTTP 401/403 from app | Proxy does not confuse with TLS/route error |
| **T20** | Reverse | Rate limit by trusted identity/IP | Protects load and avoids CGNAT false positives |
| **T21** | Reverse | Retry on state-changing request in lab | No duplicate records/transactions created |
| **T22** | Reverse | Two-tenant cache test | No Tenant A response leaked to Tenant B |
| **T23** | Reverse | WebSocket/gRPC/HTTP/2 streaming | Idle timeout, trailers, streams, and upstream policy work properly |
| **T24** | Both | Connection loss/recovery/failover | Legitimate service recovers, logs accurate, no bypass opened |
| **T25** | Both | Config rollback after fault test | Expected paths restored and deny rules remain active |
| **T26** | Both | API authz denies even when proxy allows route | Application still denies unauthorized actions |

**Negative tests must be performed within authorized scope** using test data, endpoints, and accounts. Do not generate disruptive traffic, test desync payloads on live traffic, or scan unauthorized origins.

## 37. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "Proxies and NAT are the same" | NAT translates IP/port; a proxy can establish separate application sessions | Distinguish layers and functions |
| "Forward proxies are always on-prem" | May be a cloud secure web gateway | Identify client representation and egress boundary |
| "Reverse proxies are always Internet-facing" | May be an internal gateway between services | Identify backend representation |
| "Port 443 means the proxy reads HTTP" | TLS may simply be tunneled | Check termination/inspection |
| "HTTPS through a proxy is always end-to-end TLS" | TLS inspection creates two sessions | Inspect each hop |
| "Enabling TLS inspection automatically makes it secure" | Requires CA/trust, upstream verify, and privacy governance | Hardening and governance |
| "PAC alone forces clients through the proxy" | Clients/apps can bypass or use IPv6 | Firewall/MDM/network enforcement |
| "Blocking a domain blocks all its IPs" | DNS, redirects, IP literals, and CDNs vary | Check actual destination and policy |
| "Having a reverse proxy prevents direct backend access" | Origin may still expose a public IP/port | Ingress restrictions and negative tests |
| "X-Forwarded-For is always the real IP" | Header can be forged by clients | Trusted proxy chain, canonicalization |
| "HTTP Host always matches TLS SNI" | Different layers/protocol fields | Validate SNI/authority per route |
| "An L4 load balancer understands URL paths" | It does not necessarily inspect HTTP | Requires L7 termination/routing |
| "Least connections always balances load optimally" | HTTP/2 streams and request weights differ | Match algorithm to workload |
| "A TCP-healthy node means the app is healthy" | Port may be open while DB/app fails | Readiness/application checks |
| "Retrying every 5xx is safe" | May duplicate business operations | Idempotency/retry budgets |
| "Proxy caches cannot leak PII" | Misconfigured cache keys/headers can leak cross-user | Shared cache policy/tenant partitioning |
| "HTTP proxy support guarantees WebSocket/gRPC works" | Timeouts/protocols/trailers differ | Test long-lived/streaming traffic |
| "Authenticated forward proxy users can access any URL" | AuthN is not AuthZ | Per-role destination policies |
| "A reverse proxy WAF replaces secure coding" | WAF does not fix BOLA/logic/SSRF | Defense in depth |
| "502 always means the backend is down" | Can be upstream TLS, protocol, or routing | Correlate gateway/upstream logs |
| "VPN connected means traffic goes through the corporate proxy" | Split tunneling and client config may differ | Check routing, DNS, and proxy policy |
| "Blocking all UDP/443 always improves security" | Can break legitimate QUIC and fallback behavior | Design around risk and SLOs |
| "A proxy improves security so monitoring isn't needed" | Proxies are concentration points and failure domains | Logs, capacity, HA, alerts, DR |

## 38. Implementation and Operations Checklist

- [ ] Clearly distinguish forward proxy, reverse proxy, NAT, firewall, and L4/L7 LB.
- [ ] Every flow has an owner, source, destination, protocol, trust boundary, and business justification.
- [ ] Forward proxy enforces user/device/zone authentication and destination authorization.
- [ ] Firewall blocks **direct egress bypass** in zones where proxy usage is mandatory.
- [ ] PAC/MDM/WPAD/proxy configurations come from approved sources with auditing and failover policies.
- [ ] HTTP CONNECT/SOCKS tunnels allow only approved target ports/networks/services.
- [ ] DNS A/AAAA, IPv4/IPv6, redirects, and final resolved addresses are evaluated in egress policy.
- [ ] Proxy cannot reach loopback/link-local/metadata/management endpoints outside approved needs.
- [ ] If TLS inspection is used, privacy policies, CA trust, upstream verification, and exception processes are in place.
- [ ] Never disable certificate validation or expose private CA keys to fix TLS errors.
- [ ] Reverse proxy default virtual host rejects unknown hostnames.
- [ ] SNI/Host/:authority are verified against virtual host and routing policies.
- [ ] Backends/origins accept connections only from trusted proxies/approved paths as required.
- [ ] Forwarded/X-Forwarded-For/Proto/Host are sanitized and trusted only from trusted hops.
- [ ] If using PROXY protocol, backend ports accept connections only from trusted LBs.
- [ ] Edge → upstream TLS validates SAN/CA/trust/mTLS by design.
- [ ] WAF/rate limiting are tested and do not replace application AuthZ or secure coding.
- [ ] Proxies/backends are kept patched to reduce parser mismatches and request desync.
- [ ] L4/L7 load balancing algorithms and health checks match actual workloads.
- [ ] Timeouts/retries/circuit breakers/connection pooling are bounded and tested for idempotency.
- [ ] Cache keys, Cache-Control/Vary, and tenant isolation are tested against data leakage.
- [ ] WebSocket, gRPC, HTTP/2, and HTTP/3 have compatibility tests where used.
- [ ] HA, capacity baselines, upstream DDoS controls, CPU/memory/FD metrics, and failover runbooks exist.
- [ ] Logs capture trace ID, canonical client IP, upstream status/latency, policy decision, without secrets.
- [ ] Monitor 407/403/429/502/503/504, DNS, TLS, routing, and upstream health on a unified timeline.
- [ ] Negative tests exist for proxy bypass, unknown host, header spoofing, cross-tenant cache, and direct origin access.
- [ ] All changes undergo review, canary/staging, rollback planning, and post-deploy allow/deny verification.
- [ ] Temporary exceptions have an owner, expiration date, and revocation plan.
- [ ] Testing/pcaps remain strictly within authorized assets, endpoints, and users.

## 39. Summary

Both **forward proxies** and **reverse proxies** mediate connections, yet they protect opposite directions. **A forward proxy stands on the client side**, enforcing outbound egress control, user/device authentication, destination restrictions, and policy logging. **A reverse proxy stands on the backend side**, publishing services through a managed ingress, handling TLS, routing HTTP, integrating WAF/rate limiting, caching, and load balancing.

Operating them securely requires understanding **HTTP CONNECT, SOCKS, explicit/transparent proxies, TLS termination/re-encryption, SNI/Host, client identity via trusted headers, L4/L7 load balancing, health checks, retries/idempotency, cache keys, and streaming protocols**. Security is never achieved merely by "putting a proxy in the path": **bypass paths, forged headers, public origins, disabled certificate verification, and overly broad policies** can all undermine the design.

Within **SECURITY_NETWORK_SECURITY**, proxies work best alongside **firewalls/NGFWs, DNS security, TLS/PKI, VPN/NAC, WAFs, network segmentation, IDS/IPS, cloud IAM, and multi-source monitoring**. Acceptance criteria require that **legitimate paths operate reliably, unauthorized paths are denied, source/access identities are properly verified, and every incident leaves sufficient evidence to pinpoint the exact failing boundary**.
