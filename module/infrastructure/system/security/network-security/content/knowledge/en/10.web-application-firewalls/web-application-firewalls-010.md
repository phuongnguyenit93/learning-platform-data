# WAF in Front of a Reverse Proxy: Architecture, Policy, and Safe Operations

A **Web Application Firewall (WAF)** is an HTTP/HTTPS traffic control layer designed to detect, log, or block requests exhibiting signs of policy violations against Web/API applications. A **reverse proxy** receives requests on behalf of application servers, then routes, load-balances, or forwards them to backends. Placing a **WAF in front of a reverse proxy** in the user traffic path allows the WAF to inspect requests at the perimeter before they reach the proxy tier and application.

This lesson belongs to the **Web application firewall** chapter of the **SECURITY_NETWORK_SECURITY** module. Positioning a WAF requires alignment with network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, wireless networks, and cloud infrastructure—while applying traffic analysis, threat modeling, intrusion monitoring, and secure network design. A well-placed WAF that leaves direct origin paths exposed, trusts client-spoofed headers, or breaks valid flows still fails its security objective.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Diagram the **client → WAF → reverse proxy → backend** path and identify trust boundaries at each hop.
2. Distinguish the WAF's role from reverse proxies, network-layer firewalls, CDNs, IDS/IPS, and application security controls.
3. Explain where **TLS terminates**, how to secure the WAF–reverse proxy hop, and why the WAF must read HTTP to inspect content.
4. Protect the **origin** against WAF-bypass traffic; identify client IPs and process trusted forwarding headers.
5. Design WAF rules, exception governance, rate limits, bot controls, and detection-before-blocking modes.
6. Assess limitations with HTTP/2, HTTP/3, WebSockets, uploads, APIs, and multi-proxy chains.
7. Build test suites, monitoring, and incident/rollback procedures for a WAF positioned ahead of a reverse proxy.

## 2. How Do a WAF and a Reverse Proxy Differ?

| Component | Primary Role | What Does It See? | Limitations |
|---|---|---|---|
| **WAF** | Enforces security policies on HTTP requests (and responses depending on product); blocks or logs application-layer risks | Method, path, headers, query, body if traffic is decrypted and parser-supported | Does not replace app authorization logic or guarantee catching all exploits |
| **Reverse proxy** | Terminates client connections, forwards requests, selects backends, load balances, enforces timeouts, sometimes caches/terminates TLS | HTTP at the proxy decryption point; upstream and downstream details | Not inherently a WAF even when basic filters are configured |
| **L3/L4 Firewall** | Restricts sources/destinations, protocols, ports, ingress/egress flows | Primarily IP, port, connection state | Typically blind to API paths and JSON payloads inside TLS |
| **IDS/IPS** | Detects or prevents intrusion indicators across observed traffic | Depends on sensor placement and decryption capability | Does not automatically see end-to-end HTTPS payloads |
| **CDN** | Distributes and caches content near users; may include DDoS/WAF | Edge-traversing requests and cacheable content | CDNs do not always enable WAF or protect origins by default |
| **Application/API** | Authentication, per-resource authorization, business logic, data protection | Full user, resource, and business action context | Should not bear all edge filtering and anomalous load absorption alone |

A single platform can **bundle WAF and reverse proxy inside one product or process**. Component names denote **processing roles**, not necessarily separate physical hosts. The essential architectural requirement is that **WAF inspection logic executes ahead of forwarding logic into the origin** along the request path.

WAFs often provide rule sets for common threats such as SQL injection, cross-site scripting (XSS), path traversal, malformed requests, bots, or rate abuse. Capabilities, inspection depth, and effectiveness vary by product and configuration; turning on a default rule set never guarantees comprehensive application security.

## 3. Architecture Diagram: WAF in Front of a Reverse Proxy

Suppose a system exposes a public order API at `api.example.test`:

~~~mermaid
flowchart LR
    C["Browser / API client"] -->|"HTTPS"| W["Edge WAF"]
    W -->|"Private HTTPS to origin"| P["Reverse proxy / Load balancer"]
    P -->|"Internal TLS if needed"| A["Order API"]
    A -->|"Protected DB connection"| D[("Database")]
    W -->|"Filtered WAF events"| L["Security logs / SOC"]
    P -->|"Filtered access logs"| L
    subgraph Untrusted["Internet / client zone"]
      C
    end
    subgraph Edge["Edge or CDN zone"]
      W
    end
    subgraph DMZ["Reverse proxy / origin zone"]
      P
    end
    subgraph Internal["Application and data zone"]
      A
      D
    end
~~~

Boundaries in the diagram must be documented explicitly:

- **Client → WAF:** clients are untrusted; the WAF accepts Internet-edge requests and is the first point able to read HTTP if it terminates TLS.
- **WAF → reverse proxy:** traffic between two organization-authorized systems, yet still requires source restrictions, TLS, and mutual authenticity; never blindly trust traffic merely for crossing internal links.
- **Reverse proxy → API:** private hop; specify whether the proxy terminates TLS, opens fresh connections, injects headers, and which sources the backend accepts.
- **API → database/telemetry:** requires independent network controls and resource permissions; the WAF does not replace them.

### 3.1. Request Journey

~~~mermaid
sequenceDiagram
    participant U as Client
    participant D as DNS
    participant W as WAF
    participant P as Reverse proxy
    participant A as API
    U->>D: Resolve api.example.test
    D-->>U: WAF / CDN endpoint
    U->>W: TLS handshake and HTTPS request
    Note over W: Decrypt HTTP if WAF terminates TLS
    W->>W: Evaluate policy, rules, rate limits
    alt Request allowed
      W->>P: Connect to origin and send HTTP request over TLS
      P->>A: Forward request per configured route
      A-->>P: HTTP response
      P-->>W: Response
      W-->>U: Response over client HTTPS connection
    else Request blocked
      W-->>U: Block / challenge / rate-limit response
    end
~~~

DNS merely directs clients to a connection endpoint; **pointing DNS at a WAF does not prevent clients from hitting the origin IP directly**. Block WAF-bypass paths via network policies/firewalls and suitable origin authentication.

### 3.2. Deployment Variants

| Variant | Traffic Path | Verification Points |
|---|---|---|
| Cloud WAF/CDN → on-prem reverse proxy | Internet → provider edge → company origin | WAF source IPs, origin connectivity, certs, allowlist updates, regions, HA |
| Cloud WAF → cloud load balancer/reverse proxy | Internet → WAF → load balancer → workload | Security groups/NSGs, private/public origin, VPC/VNet routes, WAF bypass |
| WAF appliance → internal reverse proxy | Perimeter firewall → WAF → proxy → API | HA, symmetric routing, TLS termination, admin plane, and logs |
| Reverse proxy with embedded WAF | Client → WAF-enabled proxy → upstream | Filter ordering, protected route scope, per-host/path policies |
| API gateway with WAF features | Client → gateway/WAF → backend | Policy differences between gateway and WAF, auth, body limits, HTTP versions |

Never choose or trust architecture purely by component labels. Verify that **every public hostname, API route, port, and address** traverses the WAF ahead of the reverse proxy; staging environments, admin endpoints, and secondary ports are easily overlooked.

## 4. TLS and HTTP Content Inspection Capabilities

### 4.1. Why Must a WAF Decrypt HTTPS?

A WAF inspecting HTTPS methods, URL paths, headers, and request bodies normally must sit **at an authorized TLS termination point** or possess equivalent decryption access. If traffic flows through the WAF purely as TLS pass-through without keys or decryption rights, it cannot fully inspect encrypted HTTP payloads; it can only enforce metadata-based or product-specific transport controls.

Common two-hop model:

~~~text
Client ----- HTTPS / TLS A -----> WAF
WAF    ----- HTTPS / TLS B -----> Reverse proxy / origin
Reverse proxy --- TLS C or protected private link ---> API
~~~

**TLS A and TLS B are two distinct connections.** The WAF inspects HTTP after decrypting connection A, enforces policies, and forwards allowed traffic to the reverse proxy over connection B. A browser showing the HTTPS padlock **does not prove** connection B or C uses TLS, or that downstream certificates are properly verified.

### 4.2. Securing the WAF → Reverse Proxy Hop

- **HTTPS from WAF to origin:** use modern TLS with strict certificate/hostname verification per product capability and policy; avoid disabling cert verification just to make connections succeed.
- **Origin and WAF mutual authentication:** use mTLS, origin authentication, or equivalent connection verification where supported. Manage key lifecycles, certs, and issuance authority.
- **Hostname/SNI:** define which hostname the WAF sends in the origin TLS handshake and which `Host` header it forwards. Mismatched hostnames cause the reverse proxy to serve wrong sites or fail cert checks.
- **Source restriction:** on the reverse proxy or origin firewall, permit connections solely from approved WAF endpoints or tightly scoped health checks.
- **Secret protection:** protect private keys, certificates, and credentials across WAF, proxy, and APIs; rotate/renew proactively and monitor expiration.
- **Private links:** private tunnels or internal networks reduce exposure only when configured strictly; traversing a private network never replaces authentication and access control.

Some setups speak HTTP/3 to clients while talking HTTP/2 or HTTP/1.1 to the origin. Version translation between hops **does not break TLS protection**, but it raises the need for consistent request and header interpretation.

### 4.3. TLS Responsibility Matrix

| Hop | TLS Terminator | Where HTTP Is Plaintext | What to Verify |
|---|---|---|---|
| Client → WAF | WAF/edge or front-end service | Inside WAF inspection boundary | Hostname, certs, TLS settings, no accidental HTTP downgrade |
| WAF → reverse proxy | Reverse proxy/origin | WAF before sending; reverse proxy after decrypting | Origin TLS, cert verification, WAF source, peer identity if mTLS |
| Reverse proxy → backend | Backend or proxy per architecture | Reverse proxy and backend handler | Internal TLS if needed, ACLs, mTLS/identity, logging |

Decrypted traffic inside the WAF or reverse proxy is **sensitive data observable in memory, logs, or by privileged operators**. Enforce access controls, key/memory protection, minimal body logging, and select vendors aligned with data governance requirements.

## 5. Blocking Direct WAF-Bypass Paths to the Origin

This is a critical risk when placing a **WAF in front of a reverse proxy**. If the reverse proxy retains a public IP open to the entire Internet, clients can skip the WAF's DNS endpoint and connect straight to the origin, completely bypassing WAF rules.

### 5.1. Common Bypass Paths

| Path | Cause | Mitigation |
|---|---|---|
| Client → public origin IP | Origin accepts arbitrary inbound | Move origin to private network if possible, or allow only WAF sources in firewall/SG |
| Secondary DNS or legacy hostname → origin | Old records, test hosts, historical DNS | Inventory all domains and endpoints; decommission old paths |
| Secondary ports 8080/8443 on reverse proxy | Policy guards only 443 while other ports stay open | Restrict ports and sources near the origin |
| Direct IPv6 path | WAF covers IPv4 while origin `AAAA` or IPv6 stays exposed | Audit `A`/`AAAA` records, IPv4/IPv6 firewalls, DNS, and routing |
| Temporary operational CDN/WAF bypass | Direct path opened during incident and never closed | Require owner, expiry, logging, and post-rollback verification |
| Spoofed WAF identity via headers | Origin trusts client-supplied `X-Forwarded-For` | Trust headers solely from authenticated WAF/proxy connections |

### 5.2. Origin Protection Controls

1. Prefer architectures where the **origin accepts zero unneeded public connections** where supported.
2. When public WAF-to-origin links are required, **allowlist verified WAF source ranges** at firewalls/security groups, updating via official provider feeds.
3. Add **mTLS or origin authentication** to distinguish authorized edge nodes from unrelated tenants sharing provider infrastructure.
4. Audit **DNS `A`/`AAAA` records, alternate ports, admin hostnames, test hostnames, VPN routes, and standby endpoints**.
5. Enforce controls at **both reverse proxy and backend** where needed; prevent clients from bypassing the WAF via secondary listeners on the reverse proxy.
6. Test connections from a source **outside** the allowlist in an authorized environment; expect **origin connections to fail** while traffic via the WAF succeeds.

Never rely solely on a custom header like `X-Origin-Secret` to authenticate the WAF: headers can be forged or leaked if direct origin access remains open. Any origin token must travel over protected channels, remain secret, and pair with source restrictions.

## 6. Identifying Client IP and Trusting Forwarding Headers

When the WAF opens a fresh connection to the reverse proxy, the **TCP peer IP seen by the reverse proxy is typically the WAF's IP**. To pass the external client IP to apps and rate limiters, proxies forward metadata via headers like **`X-Forwarded-For`**, **`Forwarded`**, or vendor-specific headers.

Logical example:

~~~text
Actual client:         198.51.100.25
WAF origin-facing IP:  203.0.113.20
Reverse proxy:         10.30.20.10

WAF forwards client metadata to reverse proxy:
X-Forwarded-For: 198.51.100.25
X-Forwarded-Proto: https
Host: api.example.test
~~~

In practice, **clients can inject identical header names**. If the reverse proxy/app blindly trusts `X-Forwarded-For` from any source, attackers can spoof client IPs to evade IP-based rate limits, poison logs, or bypass IP-gated rules.

### 6.1. Designing a Trusted Proxy Chain

- Explicitly define **trusted upstream proxy addresses or identities** (WAF, CDN, load balancer); never allowlist arbitrary Internet IPs.
- At the trust boundary, **strip or normalize client-supplied headers** for IP, scheme, host, and forwarding metadata per edge capabilities.
- The reverse proxy should extract client IP from headers **only when the direct TCP connection comes from a trusted proxy**; otherwise treat forwarding headers as untrusted.
- Across multi-proxy chains, define hop rules clearly (typically walking right-to-left past trusted hops to the first untrusted IP, per implementation); never blindly trust the leftmost list element.
- Log **direct peer IP at the reverse proxy**, **verified client IP**, **WAF request ID**, and decision rationale for investigations; keep forged data out of authoritative logs and policies.
- Account explicitly for **IPv6**, NAT/CGNAT addresses, and vendor-specific headers.

### 6.2. Forwarded Scheme, Host, and Redirects

When TLS ends at the WAF and the reverse proxy receives traffic over a separate hop, the app may need the **original scheme** (`https`) to generate redirects, absolute URLs, or `Secure` cookies correctly. Headers like `X-Forwarded-Proto` and `Forwarded` supply this **only when set by a trusted proxy**.

Trusting client-supplied `Host` or `X-Forwarded-Host` enables **host header injection**, poisoning password-reset links or causing unsafe redirects. Strictly constrain **allowed hostnames**, forwarding rules, and scheme handling inside the application.

### 6.3. Conceptual Trust Policy Example

~~~yaml
trusted_proxy_policy:
  accepted_direct_sources:
    - approved-waf-endpoints
  forwarded_client_ip:
    source: edge-managed-header
    trust_only_from: accepted_direct_sources
    reject_or_ignore_untrusted_forwarding_headers: true
  forwarded_scheme:
    expected_public_scheme: https
  allowed_hostnames:
    - api.example.test
  audit:
    include: [waf_request_id, trusted_client_ip, direct_peer_ip, matched_policy]
    redact: [authorization, cookie, sensitive_query_and_body]
~~~

This is **pseudo-YAML expressing design requirements**, not live config for Nginx, Envoy, HAProxy, or cloud platforms. Actual configuration depends on syntax, real-IP modules, proxy ordering, and product trust chains.

## 7. Designing WAF Policies Ahead of a Reverse Proxy

WAF policies should reflect **application structure and per-endpoint risk**, rather than relying solely on one generic signature bundle. Public routes, payment APIs, uploads, admin portals, and partner webhooks exhibit vastly different traffic patterns.

### 7.1. Common Control Categories

| WAF Control | Objective | Configuration & Limitations |
|---|---|---|
| Managed rules / security rule sets | Detect request patterns linked to SQLi, XSS, path traversal, or common exploits | Track versions, monitor false positives; rules never replace backend validation and parameterized queries |
| Positive security / allowlisting | Accept only expected methods, content types, hostnames, and routes | Apply only with clear API contracts to avoid breaking new features |
| Custom rules | Enforce app- or partner-specific rules | Match on host/path, trusted sources, identity, or supported fields; record rationale and owner |
| Rate limiting | Cap request rates by IP, token, route, or supported criteria | Clients may share NAT IPs; IP-only rate limits risk false blocks |
| Bot management / challenges | Detect, challenge, or throttle automation | Challenges must accommodate M2M APIs, assistive tech, and non-browser clients |
| Geo/IP reputation | Reduce exposure to risky networks via geo/reputation feeds | VPN, CDN, roaming, or NAT IPs do not prove identity or exact location |
| Request size/body inspection | Cap oversized requests or inspect payloads within limits | WAFs cap body/buffer sizes, formats, decompression, and streaming; define overflow behavior |
| Protocol validation | Catch malformed or ambiguous requests | Never substitutes for hardened parsers, header limits, and consistent proxy/backend settings |
| Response inspection / DLP controls | Some products inspect responses or scrub sensitive strings | Not universally supported; never treated as full DLP |

**A WAF lacks full business-permission awareness.** For Broken Object Level Authorization (BOLA/IDOR), a completely well-formed HTTP request can read another user's records if the backend omits object ownership checks. For CSRF, stored XSS, or order-logic flaws, a WAF helps block certain vectors yet still requires CSRF tokens, output encoding, session hygiene, and application authorization.

### 7.2. Prioritizing Policies by Route

Example storefront architecture:

| Host/Path | Function | Proposed Controls | False-Positive Watchouts |
|---|---|---|---|
| `api.example.test/v1/products` | Public catalog/search | Managed rules, anomalous-request caps, fair quotas | Valid search queries with special characters |
| `api.example.test/v1/orders` | Create/view orders | Managed rules, method/body restrictions, identity-based rate limits post-auth | Seasonal peaks, complex JSON bodies |
| `api.example.test/v1/payments` | Payments | Strict method, size, rate limits, telemetry; API-side auth | Legitimate payment-gateway retries |
| `api.example.test/v1/uploads` | Document uploads | File-type/size bounds plus dedicated content scanning | Multipart uploads, large or chunked files |
| `api.example.test/webhooks/vendor` | Partner webhooks | Stable source networks if applicable, webhook signature auth or mTLS, dedicated rules | Never serve browser challenges to webhooks |
| `admin.example.test` | Administration | Dedicated hostname, network/VPN/ZTNA controls, strong auth | Never treat IP allowlists or WAF as a substitute for MFA |

Paths are **illustrative only**. Confirm actual API specs and traffic sources before enforcing. If routes carry user identifiers, avoid logging sensitive path/query fragments verbatim.

### 7.3. Evaluation Order and Exceptions

WAF platforms evaluate **rule priorities, groups, managed rules, custom rules, allow, block, count, and challenge** with varying semantics. A broad `ALLOW` rule skips subsequent checks in some products while behaving differently in others.

Before adding an exception, verify:

1. **Which rule matched** and which request was blocked? Inspect rule ID, path, method, match signals, and sanitized request ID.
2. **Is the false positive real?** Verify against authorized application behavior rather than trusting hearsay.
3. Can you **narrow the condition** by route, parameter, structure, or rule ID?
4. Is the exception scoped strictly to the **approved hostname, path, method, and subject**?
5. When does the exception expire and who owns reviewing it?

For instance, if a rule flags valid characters in a search parameter, tune **only that false-positive condition** after analysis; never blanket-ALLOW all traffic from that IP or disable all managed rules.

### 7.4. Rate Limiting and Client Identification

When many users share a corporate, VPN, or CGNAT IP, tight per-IP quotas block entire groups. Conversely, attackers distribute bursts across thousands of IPs. Select signals suited to WAF capabilities:

- Client IP verified across a trusted proxy chain.
- Session/account identity or token **verified at the right layer**, if integrated and securely handled by the WAF.
- Route or endpoint group, method, request type, and API operational metrics.
- Edge limits paired with per-account quotas at the API gateway/application.

Never use an unverified client-supplied header as a trusted rate-limit key. Align **over-limit responses** (commonly 429, though product settings vary), `Retry-After` if present, client backoff/retries, and retry-storm mitigation.

### 7.5. Bot Challenges Do Not Fit Every Client

JavaScript challenges or CAPTCHAs target interactive browsers and break CLIs, mobile SDKs, webhooks, service-to-service traffic, and some assistive tools. For machine-to-machine APIs, favor client identity, request/webhook signatures, mTLS, or contracted quotas; configure WAF policies without browser-dependent challenges on non-browser routes.

## 8. Protocol and Parsing Differences That Cause Misalignment

### 8.1. HTTP/1.1, HTTP/2, and HTTP/3

| Hop | Typical Reality | What to Verify |
|---|---|---|
| Client → WAF (HTTP/1.1) | Text-based HTTP over TCP; HTTPS wraps TLS | Request line, `Host`, headers, body, keep-alive, timeouts |
| Client → WAF (HTTP/2) | Binary framing, multiplexed streams over TCP; typically TLS-protected | Pseudo-header translation, `:authority`, stream limits, parsers |
| Client → WAF (HTTP/3) | QUIC over UDP/443 with integrated TLS 1.3 | UDP/443 policy; whether WAF supports and inspects HTTP/3 |
| WAF → reverse proxy (HTTP/1.1 or HTTP/2) | WAF may speak a different HTTP version than the client | Normalization of method, host, headers, body, and protocol translation |

When the WAF translates HTTP/2 down to HTTP/1.1 toward the origin, both tiers must **agree on message boundaries, headers, and body lengths**. Parser discrepancies, header precedence differences, or framing mismatches can enable **HTTP request smuggling/desynchronization**. Keep proxies, WAFs, and servers patched, strip ambiguous headers, bound limits, and test WAF–reverse-proxy compatibility per vendor guidance.

Never assume a WAF accepting HTTP/3 at the edge must speak HTTP/3 to the reverse proxy; each hop negotiates independently. If the WAF lacks full support for an advertised protocol, disable that protocol at the edge or enforce architectural fallback.

### 8.2. Encoding, Normalization, and Paths

The WAF and reverse proxy may normalize URLs, percent-encoding, Unicode, paths, slashes, query strings, or headers under slightly different rules. If the WAF evaluates one path string while the origin routes to a different resource, **path-based** policies misfire.

Controls include: restricting permitted methods/formats, aligning URL/header normalization, validating normalized requests, checking route case-sensitivity, and enforcing authorization inside the backend. Run parser-discrepancy or bypass tests solely on authorized systems within safe test plans.

### 8.3. Request Bodies, Uploads, and JSON APIs

A WAF may cap inspected body bytes, parse only specific content types, or treat compressed, streamed/chunked, multipart, GraphQL, and deeply nested JSON bodies differently. Check:

- **Body inspection limits** and overflow behavior: block, allow, partial inspect, or log only, depending on vendor.
- **Request/header size limits**, timeouts, and slow-request protections.
- **File uploads**: WAFs never replace malware scanners, content-type validation, and safe server-side storage.
- **GraphQL/JSON APIs**: policies must match routes and data contracts; valid queries may include strings flagged by generic signatures.
- **Webhooks**: verify signatures or peer identity in the app; path filtering alone is insufficient.

When rolling out new rules, test valid large payloads, Unicode text, pagination, retries, and real uploads. Never declare safety from a single simple `GET` test.

### 8.4. WebSockets, SSE, and Long-Lived Connections

WebSockets initiate via HTTP upgrade or connection setup depending on HTTP version, then stream frames differently from standard HTTP request–response exchanges. Some WAFs inspect only the initial handshake, while others support frame inspection depending on product. For **Server-Sent Events (SSE)** and long-lived connections, check buffering, idle timeouts, keepalives, and rate limits.

If the WAF inspects only the handshake, **never** assume WebSocket application messages are thoroughly scanned. The backend must still authenticate sessions, authorize each message, and cap resources.

### 8.5. Caching and CDNs

When a WAF pairs with a CDN, map which requests are served directly from edge cache, which traverse WAF inspection, and which reach the reverse proxy. Cache-key rules, header/cookie variations, TTLs, and `Cache-Control` affect private data safety. Never cache personalized responses as public without strict policy; a WAF does not automatically prevent cache poisoning or data leaks from bad cache rules.

## 9. Threat Modeling a WAF Ahead of a Reverse Proxy

Ask: **Which assets need protection? Who can reach them? Where is data decrypted, filtered, forwarded, and logged?** Build the threat model around actual request flows.

| ID | Threat / Failure | Precondition | Impact | Mitigation & Test |
|---|---|---|---|---|
| T01 | WAF bypass via origin IP | Origin accepts public Internet inbound | Traffic skips WAF policies | Firewall/SG allows approved WAFs only; test direct-origin from unauthorized source |
| T02 | Client IP spoofing via headers | Proxy trusts `X-Forwarded-For` from any source | Poisoned logs, evaded or misapplied rate limits | Trust chain, header stripping; test forged header with lab data |
| T03 | WAF → origin skips TLS verification | WAF ignores hostname/cert errors | Spoofing/tampering risk on origin hop | Enable TLS verification, mTLS where fitting; test invalid cert in lab |
| T04 | WAF and reverse proxy parse HTTP differently | Inconsistent protocol downgrade or framing | Request misinterpretation or policy bypass | Patch parsers, align configs, test compatibility |
| T05 | False positives on valid requests | Overly broad managed rule, complex bodies | Disrupted transactions | Count mode, inspect logs by rule ID/route; narrow exclusions |
| T06 | False negatives on API logic | Syntactically valid request lacks authorization | Data leak or tampering | API authorization, object-level access tests |
| T07 | NAT IP false rate-limiting | Many users share one public IP | Valid users blocked | Choose reliable keys, route/identity quotas, monitor error distributions |
| T08 | Rules miss HTTP/3 or secondary hostnames | WAF policy not attached uniformly | Traffic slice goes uninspected | Inventory endpoints and HTTP versions; test IPv4/IPv6/TCP/UDP |
| T09 | WAF logs leak tokens/sensitive payloads | Uncontrolled full body/header logging | Secret leakage in SOC/SIEM | Redaction, RBAC, retention, export controls; test with dummy tokens |
| T10 | WAF outage or upstream exhaustion | Missing HA, bad timeouts/buffers | Service outage | Failover, health checks, capacity sizing, explicit fail-open/closed policy |

### 9.1. STRIDE in This Architecture

- **Spoofing:** forging client IP in forwarded headers, impersonating origins or unauthenticated peers.
- **Tampering:** modifying requests on an unprotected WAF–origin link; inconsistent parsing altering request meaning.
- **Repudiation:** inability to correlate WAF request ID, proxy trace ID, and API logs, obscuring event origin.
- **Information disclosure:** WAF logs exposing `Authorization`/`Cookie` or PII; unencrypted post-WAF hops crossing untrusted zones.
- **Denial of Service:** traffic floods or overly aggressive rules choking WAF/reverse proxy and blocking valid requests.
- **Elevation of privilege:** WAF-permitted requests exploiting missing app authorization; WAF never substitutes for authz.

### 9.2. Sample Threat Record: Direct Origin Bypass

| Field | Illustrative Value |
|---|---|
| Asset | Order API and customer records |
| Weakness | Reverse proxy exposes public origin IP open to arbitrary Internet sources |
| Precondition | Actor discovers origin IP or secondary hostname |
| Exposure path | Client → origin directly, bypassing WAF |
| Impact | WAF neither logs nor blocks direct traffic; raises backend exploitation risk |
| Mitigation | Restrict inbound to approved WAFs, mTLS/origin auth if supported, close spare ports and exposed IPv6 paths |
| Verification | Access via WAF succeeds; direct origin from outside allowlist fails; logs prove rule enforcement |
| Owner | Network/edge team with application team |
| Residual risk | Attacks along authorized paths can still occur; backend requires hardening and authorization |

Treat origin protection as an **independent control** alongside the WAF: strong WAF rules mean little if traffic never reaches them.

## 10. Workflow for Deploying a WAF Ahead of a Reverse Proxy

Deploying a WAF on the primary request path directly impacts customers. Sound rollouts pair protection with **availability and explainable blocking decisions**.

### Step 1 — Inventory Ingress Paths and Dependencies

Before swinging DNS or routing through the WAF, document:

- Domains and API versions: public site, admin, partner APIs, staging, and special endpoints.
- All ports and protocols: TCP/443, HTTP-to-HTTPS redirect on 80 if present, UDP/443 for HTTP/3, WebSockets, health checks.
- TLS termination points: client–WAF, WAF–origin, reverse proxy–backend; certificates and hostnames per hop.
- Expected WAF source IP ranges, approved admin paths, and where trusted headers are set.
- Timeouts, body/header size caps, upload sizes, reverse proxy buffering, and long-lived connections.
- External dependencies: DNS, identity providers, partner webhooks, CDNs, cloud load balancers, and SOC.

Deliverable: a **data-flow diagram and endpoint inventory** with service owners.

### Step 2 — Baseline Legitimate Traffic

Collect statistics over a representative window (including peak hours and batch jobs): methods, routes, content types, request sizes, call rates, client/region error rates, legitimate bots, and real uploads. Use logs stripped of unneeded PII and credentials.

Never assume historical traffic is automatically benign. Baselining builds **understanding of application behavior**, which you then compare against API docs and the threat model to decide what truly belongs.

### Step 3 — Enable Observe / Count Mode

Where supported, start managed rules in **log/count/detection-only** mode to gauge impact without breaking business traffic. Match rule signals against reverse proxy and API logs by request ID, time, and route.

**Log/count mode does not protect data during an active attack.** For high-threat systems or sensitive endpoints, transition to enforcement proportionally after risk review rather than lingering in observe mode indefinitely.

### Step 4 — Apply Tightly Scoped Policies

Prioritize high-risk hostnames/routes with clear contracts. Define concrete actions:

~~~yaml
# Illustrative policy; not executable configuration for a WAF product.
site: api.example.test
default_action: inspect_then_forward
rules:
  - name: managed-common-threats
    scope: host
    mode: count_first_then_block_after_review
    owner: security
  - name: order-api-methods
    scope: /v1/orders
    allowed_methods: [GET, POST]
    action_on_unexpected_method: block
    owner: orders-team
  - name: partner-webhook
    scope: /webhooks/vendor
    required_application_auth: webhook-signature-verified-by-backend
    browser_challenge: disabled
    owner: integration-team
  - name: temporary-rule-exception
    scope: /v1/products
    condition: reviewed-false-positive-only
    expiry: require-review-date
    owner: security-and-web-team
origin:
  require_approved_waf_path: true
  require_valid_tls_certificate: true
  enable_request_id_correlation: true
~~~

This sample highlights **scope, action, owner, and verification criteria**. Webhook signature verification still runs on the backend or a signature-capable gateway. Do not assume any WAF natively parses these illustrative YAML keys.

### Step 5 — Transition Gradually to Controlled Blocking

Promote reviewed rules from count to block, by endpoint, client group, or traffic percentage where supported. Prepare upfront:

1. **Allow tests:** login, API calls, uploads, checkout, webhooks, WebSockets, and simulated peak traffic.
2. **Deny tests:** policy-rejected inputs, unauthorized direct-origin connections, and rate limits in a lab.
3. **Rollback triggers:** 4xx/5xx thresholds, conversion drops, or latency breaches agreed upon beforehand.
4. **Accountable responders:** application, edge/network, security, and monitoring teams per org workflow.
5. **Recovery plan:** roll back the offending WAF rule by version while keeping traffic routed through the WAF and keeping the origin locked down where feasible.

For a misblocking rule, **disabling or narrowing that specific rule** is almost always better than sending users directly to the origin. Emergency changes still require logging, exception expiry, and an owner.

### Step 6 — Maintain, Update, and Govern Changes

Treat WAF policies like source code: versioning, diffs, reviewers, owners, rollbacks, change logs, and review dates. Revisit WAF and origin policies whenever apps add APIs, alter JSON schemas, enable HTTP/3, switch CDNs, replace reverse proxies, or open partner endpoints.

**Managed rules** also shift behavior when vendors ship updates: track new rule versions, false-positive spikes, and obsolete exceptions.

## 11. Observability, Logs, and Evaluation Criteria

### 11.1. Correlating WAF, Reverse Proxy, and Backend

An allowed request traverses multiple systems and emits multiple records:

~~~text
Client -> WAF -> Reverse proxy -> App API -> Database

WAF event:       event_time, request_id, host, route, rule_id, action
Reverse proxy:   request_id, direct_peer_ip, verified_client_ip, upstream, status
App telemetry:   request_id/trace_id, principal_id (pseudonymized), route, result
Network logs:    src/dst IP:port, protocol, allow/deny, interface/zone
~~~

The WAF can block requests **before the reverse proxy ever sees them**. Absence of a reverse-proxy access log is normal for an edge-blocked request. Conversely, a 403 returned by the API may have passed the WAF legitimately.

Generate or propagate a **trusted request ID** and tie it to backend trace IDs. If clients send their own request ID, validate format/length and prevent log collisions or injection. Synchronized timestamps and timezones are critical for cross-layer correlation.

### 11.2. Logs Sufficient for Triage Without Leaking Secrets

| Should Log | Restrict or Redact |
|---|---|
| Timestamp, hostname, route template, method, status code | Access tokens, passwords, session cookies, `Authorization` headers |
| Rule ID, action: allow/count/block/challenge | Full request/response bodies with personal or payment data |
| Request/trace ID, upstream service, latency | Sensitive query parameters, uploaded file contents |
| Peer IP and verified client IP as needed | Untrusted client-supplied headers prone to log injection |
| Policy version, owner, and exception rationale | Private keys, integration credentials |

**WAFs, reverse proxies, SIEMs, APMs, and packet captures** can all become sensitive data stores. Redact at the source where possible, enforce least-privilege log access, encrypt in transit/at rest, set retention caps, and govern exports. When testing redaction, use **dummy lab tokens only**.

### 11.3. Evaluation Metrics

| Metric | How to Use | What Not to Assume |
|---|---|---|
| WAF allow/block/challenge counts | Track policy changes and per-route anomalies | More blocks do not automatically equal better security |
| Verified false-positive rate | Reduce disruption to valid requests | Never assume every 403 is a false positive |
| 4xx/5xx and business success rates | Measure customer impact | API 403s do not necessarily stem from the WAF |
| p50/p95/p99 latency across WAF and origin | Spot performance bottlenecks | Do not blame the WAF without isolating hops |
| Direct origin access denied | Evidence that bypass paths are closed | One IPv4 test does not prove IPv6 or spare ports are safe |
| Rate-limit 429, challenge pass/fail | Tune quotas and client UX | Clients behind CGNAT share IPs |
| Rule coverage by host/path/protocol | Spot unprotected endpoints | WAF coverage never replaces API authorization |
| Origin-hop TLS handshake/cert errors | Monitor WAF–proxy link health | Working client HTTPS does not verify every upstream origin |

Capture a baseline before edits and monitor afterward. In multi-region or failover setups, aggregate by **exact WAF instance/edge PoP and origin pool** so regional config drift does not hide.

## 12. Controlled Hands-On Testing

Execute only on authorized labs or permitted services. Domain **`api.example.test`** and ranges **`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`** are documentation addresses; substitute your lab's domains/IPs before running. Never send exploit payloads or scans out of scope.

### 12.1. Testing the WAF Path and TLS

In a lab with valid DNS and certificates:

~~~bash
curl -vI https://api.example.test/health
curl --http1.1 -I https://api.example.test/health
curl --http2 -I https://api.example.test/health
~~~

Inspect negotiated HTTP versions (if supported by your `curl` build), client-facing certificate, status, response headers, and latency. Client-side packet captures reveal **client–WAF TLS** only, never proving WAF–origin encryption; confirm the downstream hop via configs and telemetry.

If HTTP/3 is enabled, test **UDP/443 and QUIC** explicitly with an HTTP/3-capable client. Lack of client HTTP/3 support does not imply a WAF or origin bug.

### 12.2. Safely Testing Blocking with a Lab-Only Rule

To verify blocking mechanics without attack payloads, create a **lab-only custom WAF rule** denying requests bearing a fixed test header. Logic example:

~~~text
Rule LAB-ONLY:
  IF hostname == api.example.test
     AND header X-Lab-WAF-Test == deny-demo
  THEN BLOCK
  ELSE continue with normal inspection
~~~

Once active in the lab:

~~~bash
curl -i https://api.example.test/health
curl -i -H "X-Lab-WAF-Test: deny-demo" https://api.example.test/health
~~~

Normal requests proceed to the backend if other rules allow. Requests carrying the test header are rejected by the WAF per **configured action/status** and emit a WAF event, typically producing **no** backend access log if stopped ahead of the proxy. Never assume every product returns 403 or shares rule semantics; remove the demo rule after testing.

### 12.3. Verifying Anti-Bypass Controls

In the lab, test from a client **outside the approved WAF source list**:

1. Request the domain normally via the WAF: valid path must succeed.
2. Connect directly to the origin IP/port per lab config: connection must be denied at the origin boundary if direct-origin is prohibited.
3. Repeat across secondary hostnames, spare ports, IPv4/IPv6, and standby regions where present.
4. Inspect firewall/SG/flow logs to confirm direct requests hit an explicit deny rule rather than merely timing out against a stopped backend.
5. With origin-hop mTLS, test a client lacking an authorized cert; authentication must fail.

Never extract an unknown public IP from a live production service to “test bypass.” Use lab origin addresses provided by admins under explicit testing authorization.

### 12.4. Verifying Forwarding Headers

In the lab, send a request with a **spoofed `X-Forwarded-For`** and compare logs:

~~~bash
curl -i -H "X-Forwarded-For: 192.0.2.123" \
  https://api.example.test/health
~~~

The system must derive the trusted client IP from the connection entering the WAF/proxy chain, never treating `192.0.2.123` as real solely because the user sent that header. Verify at both reverse proxy and application, especially if rate limits key on normalized client IP.

### 12.5. Test Matrix

| ID | Flow / Scenario | Expectation | Evidence to Collect |
|---|---|---|---|
| T01 | Valid client → WAF → proxy → API | ALLOW | WAF request ID, proxy log, API response |
| T02 | Request carrying lab rule marker | BLOCK | WAF rule hit, backend did not process |
| T03 | Unauthorized client → direct origin IP | DENY at origin boundary | Firewall/SG deny log, no session reaching origin |
| T04 | WAF → proxy over valid TLS | ALLOW | Origin certificate verified, session log |
| T05 | Connection lacking required origin auth | DENY | TLS/mTLS failure or policy deny per design |
| T06 | Client sends spoofed `X-Forwarded-For` | Does not alter verified client IP | WAF/proxy/app correlation |
| T07 | Valid JSON API call with special characters | ALLOW | Success rate, zero false positives |
| T08 | Valid upload within caps | ALLOW | Route, size, MIME, backend success |
| T09 | Authenticated webhook | ALLOW without browser challenge | Request ID, backend signature verification |
| T10 | Lab rate limit exceeds threshold | Throttled per policy | Rule/action, timing, client response |
| T11 | Valid WebSocket/SSE | Functions within timeouts/policy | Handshake, long-lived session, app telemetry |
| T12 | HTTP/2 or HTTP/3 if enabled | Consistent policy across advertised paths | Negotiation, rule hit, origin path |
| T13 | API lacking object permissions | App returns proper denial | App authz log; never rely on WAF for authz |
| T14 | Secondary DNS/hostname and origin IPv6 | No out-of-scope bypass paths | `A`/`AAAA` records, routes, origin deny logs |

Compare **expected vs. actual** outcomes. For deny tests, a timeout alone is inconclusive since broken routes, listeners, or DNS also time out. Record timestamp, source, WAF policy version, rule ID, network path, and tester.

## 13. Troubleshooting WAF in Front of a Reverse Proxy

### 13.1. Isolating Errors Across WAF, Reverse Proxy, and Application

| Symptom | Likely Cause | How to Check |
|---|---|---|
| Client receives 403 block | WAF, reverse proxy, or API can all emit 403 | Request ID, verified response headers, rule hits, and per-layer logs |
| 429 under traffic rise | Rate limit at WAF, gateway, or API | Quotas, trusted client IP, route, retries, and timestamps |
| WAF allows, origin returns 502/504 | Backend down, DNS/route/TLS/timeout error from WAF or proxy | Upstream connection state, TLS handshake, health checks, origin logs |
| Client sees valid cert yet WAF cannot reach origin | Origin-hop cert/SNI/hostname mismatch | Verify origin's own cert and WAF upstream settings |
| Only one IP group blocked | Reputation/geo, source rule, IPv6, or rate limit | Rule ID, verified IP, per-subject policy |
| M2M API gets CAPTCHA | Bot challenge scoped too broadly | Client/route type, API auth, narrow exception |
| Large uploads fail | Body inspection cap, proxy `max-body-size`, buffering/timeout | Limits across WAF, reverse proxy, and backend |
| WebSocket drops unexpectedly | Idle timeout, handshake rule, upgrade settings, gateway | Long-lived connection logs and WebSocket support per hop |
| Spoofed `X-Forwarded-For` still changes logged IP | Proxy trusts headers from untrusted sources | Trust list, header overwrite, direct peer logs |
| Domain via WAF blocked while origin IP still works | Origin lacks source restrictions | Origin SG/firewall, IPv4/IPv6, ports, and secondary hostnames |
| API returns 200 with unauthorized data | Application authorization flaw | API authz and object-level tests, independent of WAF |
| One cloud region enforces stale policy | Config drift or failover across edges | Policy version and routing per edge/origin |

### 13.2. Request-ID Diagnostic Flowchart

~~~mermaid
flowchart TD
    A["Request did not behave as expected"] --> B{"Corresponding WAF event?"}
    B -- "No" --> B1["Check DNS, endpoint, pre-WAF TLS, and bypass paths"]
    B -- "Yes" --> C{"WAF action: block/challenge?"}
    C -- "Yes" --> C1["Read rule ID, match condition, route, policy version"]
    C -- "No" --> D{"Reverse proxy received request?"}
    D -- "No" --> D1["Check WAF–origin route, TLS, DNS, and firewall"]
    D -- "Yes" --> E{"Backend received request?"}
    E -- "No" --> E1["Check proxy routing, headers, upstreams, and timeouts"]
    E -- "Yes" --> F{"App handled and authorized properly?"}
    F -- "No" --> F1["Inspect authn/authz, API logs, data, and logic"]
    F -- "Yes" --> G["Compare responses, latency, and per-hop telemetry"]
~~~

Before altering rules, confirm **which request, at which timestamp, to which hostname, from which source, and rejected by which component**. Status codes are only initial hints. A backend 403 usually requires app-team authz review; a WAF-blocked request may never reach the backend.

### 13.3. Handling False Positives

For example, users search for products containing brackets or ordinary SQL words in item names. A managed rule flags the request and blocks it, breaking checkout.

Workflow:

1. Verify the request is **valid and part of an authorized workflow**; record WAF request ID, rule ID, host/path, and sanitized sample input.
2. Cross-reference input/API docs and backend logs; pinpoint which parameter matched.
3. Trial an exception **only for the specific rule/parameter/route**, never exempting the whole endpoint from all checks.
4. Re-test valid requests and intended deny cases in a test environment.
5. Record owner, rationale, rule version, review deadline, and residual risk.

If the application changed its API contract, updating backend parsing or validation may be cleaner than relying solely on WAF exclusions.

### 13.4. When the Origin Wrongly Rejects the WAF

If the WAF is configured cleanly yet the reverse proxy drops edge connections, inspect the allowlist of WAF endpoints, provider IP updates, mTLS/certs, routes, and firewall rules. Never open the reverse proxy to **`0.0.0.0/0`** as a “quick fix” and forget to tighten it; identify the exact WAF source and auth requirements, deploy, verify, and log the change.

### 13.5. Fail-Open, Fail-Closed, and Availability

When the WAF or origin link fails, some architectures allow configuring **fail-open** (bypassing some controls to maintain availability) or **fail-closed** (halting traffic when inspection is unavailable). Exact behavior varies by vendor.

| Option | Benefit | Risk | When to Consider |
|---|---|---|---|
| Fail-closed | Preserves security perimeter per policy | Can cause service outage | High-risk data/apps where skipping checks is unacceptable |
| Conditional fail-open | Preserves partial service availability | Opens window of uninspected traffic | Only when risk-accepted/approved, bounded, alerted, and recoverable |
| Failover to standby WAF/edge | Maintains inspection and boosts availability if well designed | Cross-region policy drift risk | Multi-region HA, synced policies, tested failover |

Decisions must reflect **Confidentiality, Integrity, Availability** goals, change detection, and incident procedures. Avoid keeping a public direct-origin bypass open as a default fallback when the WAF overloads, as that nullifies the perimeter control.

## 14. Comprehensive Architecture Scenario

An enterprise deploys:

~~~text
Internet Users
        |
        v
Cloud WAF/CDN (public endpoint, TLS)
        |
        v
Reverse proxy (DMZ, HTTPS from WAF)
        |
        v
API Gateway / Order API
        |
        v
Internal Database
~~~

During review, security discovers:

- Public DNS points to the WAF, yet the reverse proxy retains a public IP left over from deployment.
- The reverse proxy reads the first entry of `X-Forwarded-For` as client IP without checking the peer connection source.
- Partner webhooks occasionally hit bot challenges, blocking valid transactions from reaching the app.
- The WAF ships full request headers to SIEM, including API `Authorization` tokens.
- Client–WAF TLS is valid, while WAF–reverse proxy temporarily has origin certificate verification disabled.

### 14.1. Prioritized Remediation Analysis

| Finding | Primary Risk | Concrete Action | Verification |
|---|---|---|---|
| Public direct origin | WAF bypassed | Block arbitrary Internet inbound, accept trusted WAFs only; consider origin mTLS | Domain via WAF works; direct origin denied on IPv4/IPv6 |
| Blindly trusting `X-Forwarded-For` | IP spoofing breaks rate limits and logs | Configure trusted proxies, strip untrusted headers, extract real client IP properly | Spoofed headers do not alter verified client IP |
| Bot challenge blocks webhooks | Transaction outage | Dedicated webhook route policy, backend signature/mTLS verification, contracted quotas | Valid webhooks succeed; unauthenticated requests rejected by backend |
| Logging raw `Authorization` | Credential leakage | Redact headers at source, restrict log read/export, handle legacy logs per policy | Dummy tokens absent from new logs; log access restricted |
| WAF skips origin cert verification | Unauthenticated origin connection | Enable hostname/cert verification, manage CA/SNI and mTLS if fitting | Valid TLS succeeds; bad cert fails in lab |

Remediation must connect **network paths**, **WAF config**, **reverse proxy**, **application authorization**, **log storage**, and **change control**. Adding one signature rule will not resolve origin bypass, TLS validation, or untrusted header risks.

### 14.2. Post-Change Verification Plan

1. Audit DNS/IPv4/IPv6 records and all hostnames before and after the WAF.
2. Verify both TLS hops, certificates, hostnames, SNI, and origin access rules.
3. Test WAF path and direct-origin from both authorized and unauthorized clients.
4. Send requests with spoofed forwarded headers in the lab; compare verified IPs across edge/proxy/API.
5. Test valid webhooks, invalid-signature webhooks, and rate-limit thresholds.
6. Audit WAF, SIEM, reverse proxy, and APM logs using dummy tokens.
7. Monitor transaction success, 4xx/5xx, p95 latency, and WAF rule hits post-rollout.
8. Archive evidence, owners, policy versions, and residual risks for the next review.

## 15. Design Exercise and Review Questions

### 15.1. Design Exercise

Design a **WAF in front of a reverse proxy** for an e-commerce website and order API that also includes an admin portal, document uploads, partner webhooks, CDN caching, HTTP/3 for browsers, and an internal payment-processing API.

Deliverables:

1. **Architecture diagram** showing WAF, DNS, reverse proxy, API, database, logs/SOC, and trust zones; mark where TLS terminates.
2. **Matrix of at least 10 traffic flows** listing source, destination, protocol/port, WAF-traversed vs. internal path, and allow/deny decision.
3. **Origin protection plan** covering firewalls/SGs, TLS authentication, hostnames, IPv4/IPv6, secondary ports, and admin access paths.
4. **Per-route policies** for public APIs, uploads, webhooks, and admin portal; distinguish managed rules, rate limits, challenges, and backend auth.
5. **Forwarded-header processing flow** with two proxy layers where clients may inject `X-Forwarded-For`.
6. **Suite of 5 allow tests and 5 deny tests** covering origin bypass, spoofed headers, lab rules, unauthorized API calls, and false-positive-prone valid payloads.
7. **Rollout plan** from observation to blocking, request-ID telemetry, owners, exception expiry, and rollback.

Pass criteria: zero unapproved direct-origin paths; TLS and identity verified at appropriate hops; WAF never substitutes for authorization; logs scrub unneeded secrets; exceptions have rationale and evidence.

### 15.2. Self-Check Questions

**Question 1.** If a domain's DNS points to a Cloud WAF, does every request to the origin pass through the WAF?

*Hint:* Not necessarily. Origin IP, secondary ports, stale DNS records, or IPv6 can create direct paths; enforce via network policies and suitable origin auth.

**Question 2.** Why does valid client-side HTTPS not prove the WAF–reverse proxy hop is secure?

*Hint:* They are two separate TLS connections. You must verify encryption, certificates, hostnames, and peers on the WAF-to-origin hop.

**Question 3.** The reverse proxy sees the WAF's TCP source IP. Can it trust the first entry of `X-Forwarded-For` as the client IP?

*Hint:* Extract only per trusted-proxy-chain rules. Client-supplied headers must be stripped/normalized; never blindly trust the leftmost item.

**Question 4.** The WAF permitted a TCP/443 request; does the API still need to check order-viewing permissions?

*Hint:* Yes. The WAF lacks full business-permission awareness for individual users and orders.

**Question 5.** Why separate a WAF-returned 403 from an API-returned 403?

*Hint:* Different denial points require different fixes. Use WAF events, request IDs, and proxy/backend access logs to pinpoint the decider.

**Question 6.** A partner webhook hits a CAPTCHA despite carrying a valid signature. Should you turn off the WAF across all app URLs?

*Hint:* No. Build a route-specific webhook policy with backend signature auth, suitable quotas, and no browser challenges on M2M APIs.

**Question 7.** What risks arise when the WAF inspects HTTP/3 at the edge but sends HTTP/1.1 to the reverse proxy?

*Hint:* Protocol translation requires consistent handling of headers, paths, request framing, and limits at every hop.

**Question 8.** Why can logging full request bodies for “better security analysis” be dangerous?

*Hint:* Bodies/headers may contain passwords, tokens, personal data, or payment details. Minimize collection, redact, and enforce strict log access/export controls.

## 16. Key Points to Remember

- **WAF in front of a reverse proxy** means Internet requests are evaluated by WAF policies before entering the proxy and backend; this is a decision about **processing order and trust boundaries**.
- To inspect HTTPS content, the WAF must **read decrypted HTTP** at an appropriate point. Client–WAF TLS and WAF–origin TLS are separate connections requiring independent protection.
- **Preventing origin bypass** is paramount: DNS pointing to the WAF is insufficient without network/firewall rules, peer auth, and checks across IPv4/IPv6, hostnames, and secondary ports.
- Trust **client IPs and forwarded headers** only after verifying the proxy chain; client-supplied headers must never serve as identity proof or trusted rate-limit keys.
- **Managed rules, custom rules, rate limits, and bot controls** must fit each endpoint, client type, and valid traffic baseline; avoid broad exceptions and disruptive false positives.
- **HTTP/2, HTTP/3, JSON, multipart uploads, WebSockets, and protocol translation** require end-to-end path testing; real inspection scope varies by WAF and proxy.
- A WAF complements **firewalls, IDS/IPS, segmentation, TLS/mTLS, and application security**. It never replaces authentication, authorization, data protection, or backend access checks.
- Operationalizing a WAF requires **baselines, log/count mode, phased rollouts, allow/deny tests, request IDs, redaction, alerts, owners, and rollback plans**.
