# Application firewall

> **Chapter:** Firewall  
> **Module:** SECURITY_NETWORK_SECURITY  
> **Scope:** Application-aware firewalls, especially Web Application Firewalls (WAF), within a network defense architecture comprising segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, cloud, and intrusion monitoring.

## 1. What is an application firewall?

An **application firewall** is a category of traffic controls based on understanding **application protocols or application behavior**, rather than relying solely on IP addresses, ports, and transport protocols. In the context of protecting web applications, this term usually refers to a **Web Application Firewall (WAF)**—a component that inspects and makes decisions on HTTP/HTTPS requests destined for an application or API.

For instance, a network-layer firewall may permit TCP connections to port 443. A WAF can further inspect an HTTP request: the GET/POST method, path `/api/orders`, headers, cookies, query string, content type, body size, and anomalous data patterns. From there, the WAF can block requests containing attack indicators, apply rate limiting, or log events for investigation.

However, **a WAF does not by itself make an application secure**. When an application has authorization flaws, leaks secrets in responses, or implements faulty business logic, a syntactically valid HTTP request can still cause damage. Proper protection requires secure application design, authentication, authorization, testing, infrastructure hardening, and multi-layered monitoring.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish among WAFs, L3/L4 firewalls, NGFWs, host firewalls, API gateways, and IDS/IPS.
2. Explain where to place a WAF and the impact of TLS, reverse proxies, load balancers, NAT, and real client IP addresses.
3. Read WAF policies by match condition, action, priority, monitoring mode, and confidence level.
4. Design scoped policies for APIs and web apps against common exploits, abuse, and request floods.
5. Build a rollout plan, testing matrix, false-positive handling workflow, and effectiveness evaluation.

## 2. Distinguishing firewall types and adjacent components

| Component | Information typically inspected | Primary use case | Key limitations to remember |
|---|---|---|---|
| **L3/L4 network firewall** | IP, subnet, protocol, port, direction, session state | Zone segmentation, blocking unauthorized connections | Does not inherently understand URLs, APIs, parameters, or app permissions |
| **Next-Generation Firewall (NGFW)** | Connections, application identification, sometimes TLS inspection, IPS, URL filtering | Controlling applications traversing the enterprise network | Inspection depth depends on decryption, features, and actual traffic path |
| **Web Application Firewall (WAF)** | HTTP requests, URI, headers, cookies, query/body, web patterns | Protecting websites, reverse proxies, and HTTP APIs | Does not replace authz, code review, app testing, or L3/L4 DDoS defense |
| **Host/application-aware firewall** | Process, binary, user, endpoint connections; OS/product dependent | Restricting which apps can open or accept connections | Does not imply ability to parse and block HTTP payloads |
| **API gateway** | API routes, tokens, quotas, schemas, transformations, auth when configured | API management, authentication, and routing | Not every gateway provides a WAF or deep exploit blocking |
| **IDS/IPS** | Signatures and behavioral anomalies in observed traffic | Detecting/preventing network attack patterns | Depends on sensors, decryption, visibility, and false positives/negatives |
| **RASP / in-app controls** | Execution context, data, and operations at runtime | Protecting in-app processing paths where supported | Does not replace secure app design or perimeter network policy |

Because the term **application firewall** is used differently by different vendors, when selecting a product you must verify precisely: does it protect **HTTP ingress**, control **application-based egress**, monitor **endpoint processes**, or combine multiple capabilities? The remainder of this lesson focuses on HTTP-layer WAFs while connecting to NGFWs and network controls.

## 3. Where does a WAF operate in the OSI model?

HTTP is an application-layer protocol (typically mapped to **OSI Layer 7**). That is why a WAF is often called a **Layer 7 firewall**. This does not mean a WAF is independent of lower layers: it still relies on TCP or the corresponding transport mechanism, TLS if present, routing, DNS, and connections to the origin.

~~~mermaid
flowchart LR
    C[Browser or API client] -->|HTTPS| E[DNS / CDN / Edge]
    E -->|HTTPS| W[WAF / Reverse proxy]
    W -->|HTTP or HTTPS per design| L[Load balancer]
    L --> A[Web app / API]
    A --> D[(Database)]
    W -. HTTP security events .-> S[SOC / SIEM]
    L -. Access logs .-> S
    A -. Auth and application logs .-> S
~~~

This is a **logical diagram**: a WAF may be embedded in a CDN, API gateway, load balancer, reverse proxy, cloud service, or run as standalone software. An organization may deploy multiple WAF layers, provided each layer is configured coherently to avoid redundant processing or blind spots.

### 3.1. Common deployment models

- **Inline reverse proxy:** clients connect to the proxy/WAF, and the proxy opens a separate connection to the origin. It can inspect and block requests before forwarding.
- **CDN/Cloud WAF:** requests pass through the provider's edge before reaching the system. You must ensure the origin cannot be accessed directly outside the legitimate path.
- **WAF integrated into an API gateway/load balancer:** applies rules per listener, route, domain, API, or provider policy.
- **Network inline or bridge:** a device sits in the traffic path and inspects traffic if it understands/sees HTTP; TLS and failover characteristics vary.
- **Out-of-band detection:** receives a copy of traffic for analysis; it generally **cannot block a request that has already passed** the way an inline proxy can.

**Core requirement:** A WAF protects only **requests that actually traverse the enforcement point** and expose readable application data. If DNS, routes, public IPs, peering, tunnels, or admin hosts provide an alternate path to the origin, WAF rules can be bypassed.

## 4. TLS, reverse proxies, and trust boundaries

### 4.1. When can a WAF read HTTP inside HTTPS?

HTTPS encrypts HTTP content. A WAF must **sit at a legitimate TLS termination/decryption point**, or receive plaintext HTTP from a trusted component, before it can inspect most request fields and bodies. If it only sees encrypted TLS packets without decrypting them, it cannot rely on full HTTP content to evaluate rules.

Common patterns:

| Pattern | What does the WAF see? | What needs protection? |
|---|---|---|
| Client → **WAF terminates TLS** → Origin HTTPS | WAF sees decrypted HTTP at termination; backend leg is re-encrypted | TLS certificates and keys, origin authentication, TLS on both legs |
| Client → TLS terminator → **WAF receives internal HTTP** → Origin | WAF sees HTTP if the terminator forwards plaintext | Internal network segmentation, proxy trust, restricting internal HTTP access |
| Client → **WAF performs TLS pass-through only** → Origin | Does not see full HTTP requests without another decryption point | Cannot expect full HTTP body inspection capabilities |
| Client → CDN/WAF edge → Origin | WAF inspects at the edge; origin receives edge-forwarded requests | Block origin bypass, verify proxy source, and secure edge–origin connections |

A WAF may supplement this with TLS fingerprinting or connection signals, but **TLS metadata does not replace HTTP payload inspection**.

### 4.2. Real client IP address

When multiple proxies sit in front of an application, the socket IP connecting to the WAF may belong to a CDN or load balancer. Headers such as **X-Forwarded-For** or **Forwarded** can carry the forwarded address chain. However, **clients can spoof these headers** unless the system enforces trust boundaries properly.

Design rules:

1. Identify **which proxies are trusted** using IP/identity and actual connection paths.
2. Extract the client address only from **the header chain normalized by trusted proxies**, as supported by the vendor.
3. Strip or overwrite forwarded values supplied by untrusted clients; do not trust arbitrary `X-Forwarded-For` values appearing in a request.
4. Test scenarios involving multiple proxies, shared NAT, IPv6, and provider IP range changes.

If the client IP is misidentified, rate limits, allowlists, or incident investigations may target **the wrong user** or be bypassed via spoofed headers.

## 5. How does a WAF evaluate a request?

Exact sequencing depends on the product. A logical model:

~~~mermaid
flowchart TD
    A[Receive HTTP/HTTPS request] --> B[Decrypt TLS at authorized point]
    B --> C[Parse method, path, headers, query, body]
    C --> D[Normalize data per engine]
    D --> E{Match policy / rules / anomaly score}
    E -- Risk matches policy --> F[Block, challenge, or rate limit]
    E -- Observe only --> G[Log / count / monitor]
    E -- Valid --> H[Forward request to origin]
    G --> H
    F --> I[Record event for investigation]
    H --> J[Application authenticates and authorizes]
~~~

**Frequently inspected elements:** HTTP method, host, path, URL encoding, query parameters, headers, cookies, content type, JSON/XML structure, body size, and API call rate. Some WAFs inspect responses as well, though response-body and sensitive-data inspection depends on product and configuration; do not assume a WAF prevents all data leakage.

### 5.1. Rule matching and actions

| Rule element | Illustrative example | Purpose |
|---|---|---|
| Scope/target | Host `api.example.com` and path `/v1/orders/*` | Restrict rule to a specific service |
| Method | Only GET/POST per API contract | Reduce unnecessary surface |
| Data condition | Anomalous header, oversized body, dangerous payload indicators | Detect inappropriate requests |
| Priority | Specific user/exception rule before or after general rules per engine semantics | Resolve conflicts and scoping |
| Mode | Monitor/count, challenge, block, rate limit | Test impact before enabling blocking |
| Metadata | Rule ID, owner, rationale, review date, logs, and metrics | Policy auditing |

**Rule order differs across WAFs.** Some products use priority numbers, some accumulate anomaly scores before deciding, and some separate managed rule groups from custom rules. You must verify how the engine handles multiple matching rules, how exceptions interact with managed rules, and which actions terminate evaluation.

### 5.2. Positive security model vs. negative security model

A **negative model** searches for patterns known to be malicious: SQL injection signatures, XSS, path traversal, or suspicious payload strings. This protects many applications quickly, but always carries **false negative** risk as attack techniques evolve.

A **positive model** defines allowed behavior: API paths, methods, `Content-Type`, schemas, sizes, valid value lists, and context-appropriate permissions. This works well for stable APIs but requires maintenance and can cause **false positives** when applications add features or change schemas.

In practice, these can be combined: managed signatures/anomaly scoring, rate limiting, endpoint-specific rules, and **schema validation** at the API gateway or application. Even then, the WAF is not the sole authority for business authorization.

## 6. Threat categories a WAF can help mitigate

| Scenario | What can a WAF do? | What must complement it? |
|---|---|---|
| **SQL injection** | Detect/block certain suspicious query input patterns | Prepared statements, parameterized queries, DB least privilege |
| **Cross-Site Scripting (XSS)** | Detect certain payloads passing through requests | Context-aware encoding, safe templates, CSP, eliminating DOM XSS in code |
| **Path traversal / file inclusion** | Check paths/parameters showing signs of unauthorized file access | Safe path canonicalization, permission checks, filesystem isolation |
| **Command injection / RCE via input** | Detect certain command patterns or suspicious strings | Avoid shell execution on input, safe APIs, sandboxing, least privilege |
| **SSRF** | Block certain suspicious URL/host patterns or inputs | Egress firewalls, metadata protection, destination allowlists in the app |
| **HTTP request flood / bot abuse** | Rate limits, bot signals, challenges, URI/identity-based rules | Edge/L3/L4 DDoS mitigation, quotas, auth, caching, autoscaling |
| **Malformed HTTP** | Reject certain malformed requests or parser attack indicators | Align proxy/origin parsing, patching, and request-framing tests |
| **HTTP vulnerability scanning** | Log/block anomalous access patterns | Asset inventory, patching, log analysis, and behavioral detection |
| **API abuse** | Quotas, size limits, path/method, and schema checks where supported | Object-level authorization, token scopes, business logic controls |

**Not every WAF product supports all capabilities in this table.** Verify that the engine can parse the protocols, encodings, bodies, and application flows in use. For traffic a WAF cannot parse, restrictions may operate only on headers, connections, or metadata.

### 6.1. Why can attacks be missed?

Attackers can exploit syntax variations, multi-layer encoding, nested JSON, multipart forms, payload fragmentation, unsupported protocols, or differences between **how the WAF parses a request** and **how the origin parses it**. When two components interpret a request differently, HTTP boundary vulnerabilities can emerge.

Therefore, keep rules updated, align proxy/origin behavior, monitor live outcomes, and test complex application parsing paths. Enabling a generic signature set is not the end of protection.

### 6.2. Risks a WAF typically does not fully solve

- **Broken object-level authorization (BOLA/IDOR):** a legitimately authenticated user requests another user's data through a normal API call.
- **Business logic abuse:** repeated refund operations, abusing discount codes against policy, abnormal order state transitions.
- **Information disclosure from the server:** the origin returns improper data due to authorization or configuration bugs.
- **Credential theft / session hijacking:** a WAF can assist in detecting abuse, but does not replace token protection, MFA, and session management.
- **Internal attacks bypassing the WAF:** e.g., traffic going directly from a workload subnet to the origin or calling a private admin API.
- **Network DDoS:** packet floods, SYN floods, or link saturation occurring before traffic reaches the HTTP WAF.

Foundational controls remain **secure coding, patching, authentication/authorization, network segmentation, egress restrictions, and monitoring**.

## 7. Reference architecture: website and HTTP API in the cloud

Suppose an organization deploys an application in the cloud. This is an **illustrative environment**, not an actual enterprise configuration:

- **Public domains:** `app.example.com` and `api.example.com`.
- **Illustrative public IP:** `203.0.113.20` (documentation range).
- **Edge/WAF:** receives HTTPS from clients, inspects HTTP, and routes onward.
- **Private application subnet:** `10.60.20.0/24`; backend at `10.60.20.10`.
- **Database subnet:** `10.60.30.0/27`; DB at `10.60.30.10`.
- **Management subnet:** `10.60.40.0/27`; jump host for authenticated staff.
- **SOC:** ingests WAF events, firewall flow logs, authentication logs, and application logs.

~~~mermaid
flowchart TB
    I[Internet clients] -->|HTTPS 443| W[CDN + WAF]
    W -->|HTTPS per origin policy| L[Private application ingress]
    L --> A[Web / API 10.60.20.10]
    A -->|DB connection| D[(Database 10.60.30.10)]
    V[VPN / ZTNA admins] --> J[Jump host 10.60.40.10]
    J -->|Management only| A
    W -. WAF events .-> S[SOC / SIEM]
    A -. App/auth logs .-> S
    L -. Network flows .-> S
~~~

### 7.1. Dividing responsibilities between WAF and network firewalls

| Access path | Control layer | Decision |
|---|---|---|
| Internet → WAF, HTTPS | Edge, WAF, DDoS protection | Permit valid TLS connections to public endpoints; inspect HTTP requests |
| Internet → origin directly | Security group/ACL, origin identity, routing | **Deny** unless traversing the authorized proxy path |
| WAF → application ingress | Network firewall, origin auth, and TLS | **Allow** from trusted proxy source/identity on the right service |
| Application → Database | Private subnet firewall + DB authentication | **Allow** only required source, port, and role |
| Regular users → management | ACL, VPN/ZTNA, IAM, host firewall | **Deny** when lacking administrative rights |
| Admin VPN → jump host | VPN/ZTNA, MFA, ACL, logging | **Conditional allow**; authentication/authorization still mandatory |
| Application → DNS/IdP/monitoring | Egress policy, controlled resolvers | Allow genuinely needed services; monitor dependencies |

A WAF placed in front of a website does not cover direct Application → Database connections, VPN → SSH, Layer 2 Wi-Fi traffic, DNS traffic, or IPsec. Those paths require **appropriate network, identity, or endpoint controls**.

### 7.2. Preventing origin bypass

A common mistake is leaving the origin IP or load balancer public and merely pointing DNS to the WAF. If the origin firewall still permits **any source → origin TCP 443**, external clients can reach it directly without traversing the WAF.

Ways to mitigate this risk:

1. Place the origin in a private network or block direct Internet access where the architecture supports it.
2. Allow only trusted edge/proxy sources/connections to reach the origin, keeping source lists updated via provider mechanisms.
3. Use **mTLS, origin authentication, or edge–origin verification** when supported; relying solely on a static secret HTTP header may be insufficient in some threat models.
4. Audit secondary domains, IPv6, legacy IPs, private routes, VPNs/peering, and admin ports to eliminate bypass paths.
5. Monitor origin access logs for traffic arriving without traversing the WAF.

**Pointing DNS through a WAF does not enforce WAF traversal.** Enforcement must come from routing, network policy, and origin connection authentication.

## 8. Designing HTTP and API policies

A sound policy prioritizes **the right application, right endpoints, and required behaviors**. Before enabling blocking rules, understand the API contract, sensitivity, normal request volumes, and legitimate client systems.

### 8.1. Illustrative policy matrix

| ID | Host/path | Condition | Intended action | Rationale |
|---|---|---|---|---|
| W-010 | `app.example.com/*` | HTTP methods supported by app; valid HTTPS | Allow after managed rules | Standard user access path |
| W-020 | `api.example.com/v1/orders` | GET/POST per contract; valid body type and size | Allow, record metrics | Business API |
| W-030 | `api.example.com/v1/orders` | Unsupported HTTP method | Block or return 405 from API/gateway per design | Reduce API surface |
| W-040 | `app.example.com/admin/*` | Requests via authenticated admin access portal | Restrict at WAF and **enforce authz in app** | Protect administrative interface |
| W-050 | All public paths | Managed rules for known exploit patterns | Monitor first, block after validation | Reduce risk of common patterns |
| W-060 | Login endpoint | Anomalous rate based on appropriate signals | Rate limit / challenge | Curb abuse, mindful of shared NAT |
| W-070 | Public API with quotas | Exceeds limit per verified API key or equivalent identity | 429 / quota policy | Protect resources and fair usage |
| W-080 | Undeclared paths | Does not match API contract | Block per policy once coverage is verified | Prevent unintended endpoints |

These decisions are **design examples**, not valid rules for every WAF. Some applications require `OPTIONS`/CORS preflight, `PATCH`, or health-check requests; blocking every method other than GET/POST without inspection will break functionality. Administrative endpoints must rely on **authentication and authorization at the application or access gateway**, never treating IP allowlists as sufficient.

### 8.2. Pseudocode declarative policy example

~~~yaml
# Illustrative policy profile; not directly executable on a WAF vendor
policy_id: WEB-APP-PROTECTION-001
asset: "Public Web and HTTP API"
owners:
  - "Application Team"
  - "Network Security"
mode: monitor
scope:
  hosts: ["app.example.com", "api.example.com"]
  paths: ["/", "/v1/*"]
controls:
  managed_rules:
    enabled: true
    action_after_validation: block
  request_limits:
    max_body_size: "Per API contract and engine limits"
    allowed_content_types: ["application/json"]
    applicable_path: "/v1/orders"
  rate_limit:
    identity: "Verified API key or trusted client identity"
    threshold: "Determined from baseline; no fixed number set yet"
  exceptions:
    owner_required: true
    expires_at_required: true
validation:
  - "Allow legitimate API clients"
  - "Reject unsupported methods"
  - "Observe false-positive rate"
  - "Verify origin cannot bypass WAF"
rollout: "monitor -> selective block -> production enforcement"
~~~

Content-Type and body size limits must be evaluated per path: a file-upload endpoint needs `multipart/form-data`, whereas a JSON API needs only `application/json`. Applying one uniform restriction to all URLs can break legitimate features.

## 9. Rate limiting, bot mitigation, and request flood control

WAFs commonly support **rate limiting** to curb request floods or patterned abuse. For example, a client sends thousands of requests to a search endpoint in a short window, exhausting backend resources.

Design variables to define:

| Component | Design questions |
|---|---|
| **Counting key** | By IP, session, account, verified API key, device identity, or combination? |
| **Time window** | Sliding window, fixed window, or token bucket? How does the engine implement it exactly? |
| **Scope** | Entire domain, path, method, resource-heavy endpoint, or per tenant? |
| **Threshold and burst** | Baseline, legitimate peak, client retries, shared NAT, and campaign spikes? |
| **Action** | Log, delay, challenge, 429, or temporary block per policy? |
| **Distributed state** | Are counters shared across edge points or regions? |

**Limitations of IP-based rate limiting:** hundreds of legitimate users may share an enterprise/NAT IP; conversely, a botnet spans many distinct IPs. IPs can also be spoofed in headers if proxy trust is misconfigured. For authenticated APIs, rates can be evaluated per **verified identity/token**, tenant, or gateway token bucket—though unauthenticated endpoints and pre-auth paths still require protection.

When returning HTTP **429 Too Many Requests**, APIs can provide retry signals per contract, such as a `Retry-After` header. Do not assume every WAF's rate limiting feature returns exactly 429 or shares identical configuration semantics.

### 9.1. A WAF does not solve all DDoS

A WAF can mitigate **HTTP request floods** if traffic reaches the filtering point, but it cannot by itself protect the network link against **volumetric DDoS** occurring upstream. The architecture may require a CDN, edge anti-DDoS service, upstream filtering, SYN/UDP flood protection, autoscaling, caching, and coordination plans with ISPs/cloud providers.

## 10. False positives, false negatives, and rule tuning

A **false positive** is a legitimate request blocked or flagged as malicious by the WAF. For example, a user posts a code snippet in a technical forum, uploads a document containing special keywords, or an API sends JSON with unusual yet valid structures.

A **false negative** is a dangerous request that goes undetected—due to novel attack patterns, missing parsers, unexpected encoding/obfuscation, or traffic bypassing the WAF.

| Symptom | Hypothesis | Appropriate action |
|---|---|---|
| Sudden spike in 403s after enabling managed rules | Rule blocking legitimate requests | Inspect event ID, path, matched variable, app logs, and recent releases |
| API file uploads fail intermittently | Body size, multipart parser, timeout, or upload limits | Check contract, engine limits, and HTTP responses from each hop |
| API still accessed unauthorizedly with WAF on | Authz bug or origin bypass path | Check app permissions, direct-origin traffic, and access logs |
| Suspicious requests missing from WAF logs | Traffic bypassing WAF or incomplete telemetry | Check DNS, origin, routing, log forwarding, and zones |
| Office users all receive 429 after rate limiting | Shared NAT IP or poorly chosen rate key | Tune by identity, path, and baseline; avoid whitelisting entire broad networks |

### Rules for handling exceptions

Prefer **narrow exceptions** scoped by rule ID, endpoint, method, specific field, verified client, or application context. Attach a rationale, owner, expiration date, and repeatable test. Never disable an entire protection group just because one legitimate request was blocked.

For signatures producing false positives, choose deliberately among **tuning**, tightening application validation, replacing the rule, or adding a precise exception. Every choice must account for residual risk.

## 11. Modern traffic patterns requiring special evaluation

### 11.1. JSON APIs and schema validation

A WAF must recognize JSON by `Content-Type` and supported parsers, handling nested objects/arrays, escaped strings, character encodings, and body sizes. **Schema validation** helps restrict fields, data types, and sizes accepted by the API, but **cannot replace object-level authorization**.

### 11.2. GraphQL

GraphQL typically sends multiple operations through a single HTTP endpoint. Rules inspecting only `/graphql` cannot distinguish heavy queries, mutations, introspection, or per-field permissions. At the gateway/application, supplement with query complexity, depth/cost limits per policy, resolver-level authz, and controls on query batching or persisted queries where appropriate.

### 11.3. WebSockets and long-lived connections

WebSockets typically start with an **HTTP Upgrade handshake** and then exchange frames that differ from standard HTTP requests. A WAF inspecting only the handshake does not inherently understand or fully protect WebSocket payloads. Verify actual product support, enforce auth/authz at connection setup, and validate inputs on the server.

### 11.4. gRPC, HTTP/2, and HTTP/3

gRPC typically uses HTTP/2 with Protocol Buffers payloads; many WAFs cannot deeply parse all messages without specific integration. HTTP/2 multiplexing and HTTP/3 over QUIC also differ in stream handling, TLS, and proxying. Verify **protocol support, body limits, stream handling, and logging** per product—do not equate "HTTP support" with equal coverage across all API styles.

### 11.5. Request parsing across proxy chains

A chain of Client → CDN → WAF → Reverse proxy → Application must consistently handle HTTP framing and URL/header normalization rules. Differences in how components parse HTTP requests can create **request smuggling/desynchronization** risks. Keep devices patched, adhere strictly to HTTP semantics, test proxy chains, and minimize unnecessary rewrites. Do not rely solely on WAF signatures when the root cause is parser discrepancy.

## 12. Operating a WAF with network segmentation, VPN, DNS, and cloud

An application firewall is most effective within a **layered architecture**, where each layer addresses its respective risk class.

| Defense layer | Role complementing the WAF |
|---|---|
| **Network segmentation** | Keep origin, DB, and management in separate subnets/zones; limit WAF bypass and lateral movement |
| **L3/L4 firewalls, SG/NACL** | Allow only needed proxy-to-origin connections; block direct Internet access |
| **VPN / ZTNA + IAM** | Control administrative access based on identity, device, and session policy |
| **TLS / mTLS** | Protect confidentiality/integrity across legs and authenticate peers where appropriate |
| **DNS security** | Manage public domains and resolvers, reducing misconfiguration and DNS anomaly risks |
| **Wi-Fi / NAC** | Protect internal networks and endpoints; a public WAF does not filter all Wi-Fi traffic |
| **IDS/IPS / NDR** | Observe traffic at network boundaries and non-HTTP behavior, enriching WAF telemetry |
| **Cloud WAF / DDoS / CDN** | Block/throttle HTTP at the edge, protect availability, and support scaling |
| **Application / API gateway** | Authentication, authorization, input validation, business logic, quotas, and detailed logs |

### Two flows to distinguish

**North–south:** Internet users send HTTPS requests to websites through edge/WAF. This is the flow a public WAF typically protects best when fully configured.

**East–west:** app servers call internal APIs, service meshes communicate across microservices, and workers access databases. These flows may **never traverse the Internet-edge WAF**; they require API auth, host firewalls, service mesh policies, mTLS, microsegmentation, and suitable monitoring. If internal L7 inspection is desired, a dedicated enforcement point must be placed along those paths.

### Protect management access and dependencies

A WAF is itself a critical asset: cloud/WAF admin accounts, API keys, certificates, policy updates, and rule-disabling permissions must be protected with IAM, MFA, least privilege, audit logs, and change control. If an attacker gains WAF admin access, they can alter policies or open bypass paths.

## 13. Designing WAF logging and monitoring

A WAF produces rich signals, but **having logs does not mean incidents are being detected or handled**. Events must be correlated with application, identity, and network telemetry.

### 13.1. Important log fields

| Field | Investigative value |
|---|---|
| Timestamp (consistent timezone) | Establish event order and correlation |
| Request ID / correlation ID | Link WAF events with reverse proxy, API, and application logs |
| Trusted client IP / proxy source | Isolate the real source along the trusted proxy chain |
| Host, path, method, response status | Identify the affected API/endpoint |
| Rule ID, rule group, action | Know which policy blocked, counted, or challenged the request |
| Anomaly score / matched field if supported | Distinguish real threat patterns from false positives |
| Upstream/origin response, latency | Determine whether errors originate at WAF, origin, or dependencies |
| Verified user/session/tenant ID (when permitted) | Tie requests to identity and business context |
| Edge/device/region, policy version | Investigate discrepancies across distributed deployments |

**Protect log data:** requests may contain cookies, `Authorization` headers, personal data, or secrets. **Mask/redact** sensitive fields, restrict access, set appropriate retention periods, and avoid logging entire sensitive bodies solely for visibility. Never write passwords or active tokens into logs.

### 13.2. Metrics to track

- **Allow/block/challenge/count** request rates by host, endpoint, rule, and time.
- Rate-limited requests, spikes in 403/429 responses, and origin latency fluctuations.
- False positives reported via user tickets, API error rates, and pre/post-policy change comparisons.
- Percentage of public apps/paths **covered by the WAF**; endpoints not yet traversing the WAF.
- Log coverage, log ingestion latency, risky rule changes, and expired exceptions.
- Abuse indicators by identity, IP/ASN/geography where appropriate, avoiding attribution of malice from a single signal alone.

### 13.3. Contextual alerting

For example, the SOC sees SQLi blocks spiking on `/v1/orders` from multiple clients. Instead of merely counting signature hits, correlate **origin access logs**, application errors, recent releases, client sources, potential WAF bypasses, and traffic trends. The goal is to determine whether an attack is progressing or whether it reflects authorized testing or post-deployment false positives.

## 14. Safe rollout workflow from monitor to block

### Step 1 — Inventory applications and flows

Catalog hosts/domains, IPs/VIPs, proxies, services, APIs, HTTP methods, `Content-Type` values, upload limits, authentication flows, WebSocket/gRPC/GraphQL usage if any, admin paths, legitimate clients, and DNS/CDN/load balancer dependencies.

### Step 2 — Define the threat model

Analyze critical assets and data, entry paths from the Internet/partners/VPNs, trust boundaries, direct origin reachability, abuse scenarios, and WAF visibility limits. Prioritize by **impact and testability**, avoiding turning on every signature blindly without understanding the app.

### Step 3 — Design the policy

Select managed rules, custom rules, positive validation, rate limiting, bot controls, and endpoint scopes. Tie rules to owners, justifications, measurement criteria, and exception conditions. Keep L3/L4 policies and origin access restrictions independent of WAF policies.

### Step 4 — Run in observation mode

If supported by the platform, enable **monitor/count/detection-only** mode to measure match rates on legitimate traffic before blocking. Check differences across environments, tenants, regions, sessions, peak traffic, and users behind shared NAT.

### Step 5 — Roll out selective blocking

Enable blocking incrementally for validated rule groups or endpoints. Prioritize low-impact changes, maintaining a rollback plan and controlled emergency admin procedures. For policies protecting sensitive endpoints, test valid cases before applying to production.

### Step 6 — End-to-end testing

Verify that **legitimate requests pass through the WAF**, **violating requests are handled as expected**, the origin cannot be bypassed, logs/alerts are delivered, and downstream applications do not break. For streaming, file uploads, and specialized APIs, test with real protocol behavior.

### Step 7 — Monitor and review

Monitor 403/429 rates, latency, cache hits, request errors, false positives, and API changes. Review policies whenever releasing new features, changing proxies/CDNs, altering TLS, updating origins, encountering relevant exploit scenarios, or detecting missing sensor/log data.

~~~mermaid
flowchart LR
    A[Inventory and API contract] --> B[Threat model / baseline]
    B --> C[Design managed and custom rules]
    C --> D[Monitor / Count]
    D --> E[Tune false positives]
    E --> F[Selective blocking]
    F --> G[Test allow / deny / bypass]
    G --> H[Monitor and improve]
    H --> B
~~~

## 15. WAF testing matrix

Testing must cover both **valid cases** and **invalid cases**, observing multiple layers to avoid confusing application errors with WAF errors. All testing must occur on authorized endpoints/environments using non-sensitive synthetic data.

| Test | Scenario | Expected outcome | Evidence |
|---|---|---|---|
| T-01 | Valid user GETs web page over HTTPS | Succeeds per application behavior | HTTP status, WAF allow, origin access log |
| T-02 | API sends valid JSON matching schema and permissions | API returns expected result | Request ID, application log, no WAF block |
| T-03 | Unsupported method on fixed endpoint | Rejected per contract (by WAF or app/gateway) | HTTP status, policy ID if handled by WAF |
| T-04 | Body exceeds test endpoint limit | Blocked or controlled error per policy | Rule match/limit log, no resource exhaustion |
| T-05 | Synthetic test request confirmed by team to trigger defensive rule | Blocked/challenged/monitored per registered policy | WAF event and correlation ID |
| T-06 | User uploads valid content prone to false positives | Not falsely blocked after tuning | Log of matched field and functional outcome |
| T-07 | Client exceeds test quota on dedicated endpoint | 429/challenge as configured | Rate metric, client state, no system degradation |
| T-08 | Multiple valid users share NAT | Not indiscriminately blocked en masse | Metrics by identity, IP, and user feedback |
| T-09 | Internet client attempts direct origin access in approved scenario | Blocked by network/origin policy | Network deny, origin logs, and connection result |
| T-10 | Modern app uses WebSocket/gRPC if present | No protocol breakage; protection scope understood | Handshake, app data, WAF and origin logs |
| T-11 | Rule change during live sessions/traffic | Follows rollout and rollback plan | Policy version, error rate, latency, logs |

### 15.1. Basic verification commands

The commands below **observe normal HTTP behavior only** and are insufficient to prove a WAF blocks exploits. Replace URLs with an environment you are authorized to test.

~~~bash
# Observe HTTP response status and headers
curl -sS -i https://app.example.com/

# Test API with valid JSON per illustrative contract
curl -sS -i -X POST https://api.example.com/v1/orders \
  -H 'Content-Type: application/json' \
  --data '{"productId":"example","quantity":1}'

# Verify how the API handles an unsupported method per contract
curl -sS -i -X TRACE https://api.example.com/v1/orders

# Measure total time and response code for pre/post rollout comparison
curl -sS -o /dev/null -w 'status=%{http_code} total=%{time_total}\n' \
  https://app.example.com/
~~~

In live environments, do not send order-creation requests unless you have confirmed it is a test API using safe data. For state-changing endpoints, use **staging/sandbox** or application-supported test requests.

### 15.2. Distinguishing errors and their origin

HTTP **403** can come from the WAF, API gateway, or application; **429** can come from the WAF, gateway, service, or reverse proxy. **502/504** can stem from origin connectivity, timeouts, or proxies. Compare **request IDs**, timestamps, rule logs, upstream status codes, and backend logs to pinpoint the component generating an error rather than guessing from status codes alone.

## 16. Operational scenarios

### Scenario A — WAF falsely blocks API after a new release

**Symptom:** After the API adds a JSON field accepting free-form text, many valid requests return 403.

**Analysis:** Inspect the rule ID, matched JSON field, blocking mode, deployment timestamp, and application logs. Valid text strings may be flagged by a signature as dangerous payloads. Fix by clarifying the API contract, applying narrow tuning/exceptions to that exact field and endpoint, and retesting with sanitized realistic data. Never disable the entire managed rule group to resolve one false positive.

### Scenario B — Website enables WAF, yet bots still hit the backend directly

**Symptom:** WAF logs show no traffic, while the origin receives bursts of anomalous requests.

**Analysis:** The origin may still have a public IP/hostname, open direct ports, or alternate paths over peering/VPNs. Inspect secondary DNS records, routes, security groups, origin access logs, and edge–origin authentication policies. Close **bypass paths** before adding stricter WAF signatures.

### Scenario C — IP-based rate limit impacts an entire office

**Symptom:** After setting a low threshold, many employees behind a shared egress NAT receive 429s.

**Analysis:** Not necessarily an attack. Inspect clients sharing the IP, normal request baselines, loaded endpoints, and options to bind quotas to verified identities. Adjust policies by client identity/tenant/path and burst allowance rather than whitelisting the entire corporate IP across all rules.

### Scenario D — WAF alerts on SQL injection while unauthorized data reads continue

**Symptom:** The WAF blocks many requests matching exploit signatures, yet valid accounts still read other users' orders through normal API calls.

**Analysis:** This is an **application authorization** flaw that does not require malicious payloads. Address it via per-object permission checks, BOLA/IDOR testing, API token scope reviews, and anomalous data access monitoring.

### Scenario E — Streaming protocols or uploads break

**Symptom:** Small HTTP requests work, while large file uploads or WebSocket streams fail after placing a WAF in path.

**Analysis:** Check size limits, request buffering, timeouts, content parsers, WebSocket support, TLS termination, and proxy behavior. Tune per owned endpoint and test live streaming rather than assuming large requests are malicious.

## 17. Application firewall review checklist

- [ ] Clearly identify the product type: HTTP WAF, application-aware NGFW, host firewall, or API gateway.
- [ ] Inventory apps, domains, APIs, methods, `Content-Type` values, special protocols, and owners.
- [ ] Map the **actual traffic path**, TLS termination point, and which traffic the WAF can actually read.
- [ ] Block origin bypass paths with routing, network policies, and appropriate edge–origin authentication.
- [ ] Verify how **trusted client IPs** are derived through CDNs/proxies; never trust client-supplied headers blindly.
- [ ] Scope managed rules, custom rules, positive validation, and rate limits appropriately.
- [ ] Control methods, paths, body sizes, schemas, and API quotas according to the actual contract.
- [ ] Assess support differences for HTTP/2, HTTP/3, WebSockets, gRPC, GraphQL, and uploads/streams.
- [ ] Never replace authentication, authorization, input validation, or app logic testing with a WAF.
- [ ] Perform controlled false-positive/false-negative testing before and after enabling blocking.
- [ ] Tie exceptions to specific rules, endpoints, owners, justifications, expiration dates, and test evidence.
- [ ] Monitor 403/429 rates, block frequency, origin performance, availability, and policy drift.
- [ ] Protect logs from exposing tokens, cookies, or PII; define correlation IDs and retention policies.
- [ ] Protect WAF admin rights, API keys, certificates, policy changes, and audit trails.
- [ ] Combine segmentation, L3/L4 firewalls, VPN, IAM, DNS, IDS/IPS, and anti-DDoS per the threat model.
- [ ] Maintain failover, rollback, and incident verification plans if the WAF or edge provider fails.

## 18. Self-check questions

**1. How does a WAF differ from an L3/L4 firewall?**  
An L3/L4 firewall focuses on IPs, ports, protocols, and connection state; a WAF inspects HTTP content/behavior when it has visibility into requests at the application layer.

**2. Why can HTTPS pass-through limit a WAF's inspection capability?**  
Because HTTP payloads remain encrypted if the WAF does not terminate/decrypt TLS or receive plaintext traffic from a trusted component.

**3. If DNS points a domain through the WAF, does that guarantee clients cannot access the origin directly?**  
No. DNS only guides name-based routing. Network policies, origin authentication, and testing of alternate origin paths are still required.

**4. Can a WAF rule blocking SQL injection resolve IDOR/BOLA?**  
No. BOLA/IDOR is typically an object-level authorization flaw; the application must verify permissions on every request, including completely normal HTTP requests.

**5. Why can IP-based rate limiting block legitimate users?**  
Because many users may share a single NAT IP, while bots can distribute across many IPs. Appropriate baselines and identity/session/path signals are needed.

**6. Can a WAF protect a database from direct access over an administrative network?**  
Not if that flow does not pass through the HTTP WAF. Segmentation, L3/L4 firewalls, IAM, DB auth, and monitoring must secure separate access paths.

**7. Is observing HTTP 403 enough to conclude the WAF just blocked a request?**  
Not yet. A 403 can also come from the application, API gateway, or reverse proxy. Correlation IDs, rule matches, and per-layer logs are needed.

**8. When should managed rules be switched from monitor to block?**  
After verifying traffic coverage, false positives, impact on valid endpoints, rollback paths, and priority test cases—followed by continuous monitoring.

## 19. References

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): principles for deploying and managing firewalls.
- [OWASP Core Rule Set (CRS)](https://coreruleset.org/): open-source WAF ruleset and rule/anomaly-scoring detection concepts.
- [OWASP Top 10](https://owasp.org/www-project-top-ten/): web application risk categories requiring fixes in both source code and architecture.
- [OWASP API Security](https://owasp.org/API-Security/): API security risks such as BOLA and abuse requiring appropriate app/gateway controls.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): verification requirements across application security layers.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): identity- and context-based authentication and access control.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, status codes, and semantics for request analysis.

**Key takeaway:** An application firewall, particularly a WAF, brings **HTTP context and application behavior** into traffic control decisions. Its protective value is realized only when requests traverse the enforcement point, TLS is handled appropriately, rules align with the API contract, origin bypasses are blocked, and results are **continuously tested, monitored, and tuned** alongside network and application defenses.
