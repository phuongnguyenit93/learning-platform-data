# Reverse Proxy as a Trust Boundary

A **reverse proxy** is a component positioned in front of one or more backend services that accepts client connections and forwards requests on the client's behalf to the appropriate service. In secure network architectures, a reverse proxy is not merely a load balancing tool: it frequently serves as a **trust boundary** between a lower-trust zone, such as the Internet, and internal zones governed by stricter access policies.

A trust boundary is where a system **must not automatically trust data or privileges carried from the preceding zone into the next**. At a reverse proxy, this boundary spans multiple points: TLS connections, HTTP requests, client-identifying headers, session tokens, hostnames, URL/paths, routing policies, rate limiting, and the transport path to backends. The proxy must decide **what content to accept, transform, forward, or reject**, while passing the backend a context it can safely rely upon.

For example, a backend must not trust an **X-User-Role: admin** header sent directly by an Internet client. If an authenticating gateway is authorized to assert identity claims, the proxy must **strip untrusted data, verify identity, and regenerate internal headers only over a protected channel**. Likewise, a client-supplied **X-Forwarded-For** header does not prove the client's true IP address.

Within the **Proxies, Reverse Proxies, and Load Balancing** chapter of the **SECURITY_NETWORK_SECURITY** module, this topic connects directly to network segmentation, firewalls, VPNs, IDS/IPS, WAFs, TLS, DNS protection, and cloud infrastructure. Sound design combines **edge filtering and authentication, restricted backend reachability, per-hop TLS validation, and application-level authorization**.

> **Principle:** A request forwarded by a reverse proxy **does not automatically become trustworthy**. The backend should trust only attributes verified by an authorized component and delivered over a tamper-resistant channel—and must still enforce its own business-level authorization checks.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **reverse proxy**, **forward proxy**, **load balancer**, **API gateway**, and WAF by role; understand why multiple roles may coexist in a single product.
2. Identify **trusted/untrusted zones**, data crossing boundaries, and policy enforcement points at each stage.
3. Explain **TLS termination**, **re-encryption**, upstream certificate validation, and mTLS between proxies and backends.
4. Analyze spoofing or mishandling of **X-Forwarded-For, Forwarded, X-Real-IP, X-Forwarded-Proto**, and identity headers.
5. Design validation for **Host/:authority**, SNI, URL/path, HTTP method, and request bodies prior to routing.
6. Understand **HTTP request desynchronization/smuggling** risks at parser boundaries and defensive mitigations.
7. Apply protections across **authentication, authorization, CORS, cookies, caching, rate limiting, WAF, and request sizes** without creating a false sense of security.
8. Prevent **reverse proxy bypass** via backend IPs, internal routes, cloud origins, services, or misconfigured DNS.
9. Design telemetry, positive/negative tests, and incident runbooks when a trust boundary breach is detected.

## 2. What Are Reverse Proxies and Trust Boundaries?

### 2.1. Reverse Proxy vs. Forward Proxy

| Component | Which side does it represent? | Common purpose | Boundary of concern |
| --- | --- | --- | --- |
| **Forward proxy** | Represents clients accessing external services | Egress control, content filtering, Internet access governance | Internal client → proxy → Internet |
| **Reverse proxy** | Represents one or more servers receiving clients | TLS termination, routing, load balancing, edge control | Internet/partners → proxy → backend |
| **Layer 4 load balancer** | Distributes connections by transport info | TCP/UDP balancing, HA | Connections and IP/port; little or no HTTP parsing |
| **Layer 7 load balancer** | Distributes by application info | Host/path/header routing, TLS, HTTP policies | HTTP content and routing decisions |
| **API gateway** | Entry point for APIs | AuthN/AuthZ, quotas, API routing, logging | Client/API identity → services |
| **WAF** | Filters HTTP per application rules | Mitigates certain malicious request patterns | HTTP parser/inspection → application |

A platform such as a CDN, ingress controller, gateway, or commercial reverse proxy may **simultaneously provide multiple functions**. A product's name alone does not reveal whether it performs TLS verification, authorization, WAF, or identity propagation properly.

### 2.2. "Trust Boundary" Does Not Mean the Backend May Trust Everything

When requests enter from the Internet, virtually all initial HTTP data must be treated as **client-controlled**, including header names, cookies, query strings, and many URL attributes. The reverse proxy can enforce authentication, transformations, and origin controls. Yet the backend must still validate attributes critical to business decisions.

For example: the proxy verifies that a user is logged in, but the application must still decide whether that user **is authorized to read order #42**. Forwarding a request through a proxy does not prove permission to read that record.

### 2.3. A Request Can Cross Multiple Trust Boundaries

~~~mermaid
flowchart LR
    U["Internet / Client<br/>Untrusted"] -->|"TLS 1"| EDGE["CDN / Edge Proxy"]
    EDGE -->|"TLS 2"| RP["Reverse proxy / API gateway<br/>Policy enforcement"]
    RP -->|"TLS 3 / mTLS"| APP["Application<br/>Private network"]
    APP -->|"Service identity"| DATA[("Data zone")]
    EDGE -. "Edge identity/headers" .-> RP
    RP -. "Verified context only" .-> APP
    APP -. "App authorization" .-> DATA
~~~

Each TLS path is a separate channel, and every point that **terminates and opens a new connection** is a distinct boundary. Never assume that HTTPS in the browser proves the CDN → proxy → backend links are also encrypted and peer-authenticated.

## 3. Identifying Assets, Data Sources, and Trust Levels

A reverse proxy threat model must identify:

| Subject | Asset / Data | Initial trust source | Risk if wrongly trusted |
| --- | --- | --- | --- |
| Internet client | URL, headers, cookies, body | **Untrusted** until validated | Host spoofing, header injection, malformed requests |
| Client IP | Direct peer IP on connection to proxy | Observed at transport, but may be CDN/NAT IP | Misuse in rate limits, allowlists, audit logs |
| Forwarded IP chain | X-Forwarded-For / Forwarded | Can be entirely client-supplied if uncontrolled | Spoofing "internal IPs," policy bypass |
| User identity | JWT, session, client cert, internal identity headers | Trusted only after issuer and payload verification | User/admin impersonation |
| Requested hostname | Host or HTTP/2 :authority | Client-selectable value | Misrouting across tenants, poisoned password-reset links |
| TLS server identity | Upstream server certificate | Verified by TLS verifier against CA/expected name | Proxy connects to wrong backend |
| Route configuration | Host/path → upstream pool | Approved governance system | Routing data to unauthorized services |
| Backend response | Body, cache-control, Set-Cookie, redirects | From specific backend; not automatically safe for all users | Data exposure via cache or headers |
| Management plane | Proxy config API, secrets, and certificates | Authorized admin accounts/processes only | Full takeover of ingress routing |

**Distinguish transport-observed data from client-declared HTTP fields.** The direct socket peer may be a legitimate CDN; it is not automatically the end user's IP. Even less should a `Client-IP` header be trusted simply because its name sounds authoritative.

## 4. Designing Network Zones and Permitted Paths

A sound defensive architecture typically separates:

- **Internet/External zone:** all public clients and external network traffic.
- **Edge/DMZ zone:** reverse proxies, CDN ingress, WAF, or edge load balancers.
- **Application zone:** backend services, not directly publicly exposed.
- **Data zone:** databases, internal caches, message brokers with dedicated policies.
- **Management zone:** proxy configuration access, certificate/secret managers, and monitoring.

~~~mermaid
flowchart TB
    INTERNET["Internet / partners"] -->|"Approved public endpoints only"| EDGE["Reverse proxy in Edge / DMZ"]
    EDGE -->|"Correct upstream/port<br/>mTLS/TLS if required"| API["API / App zone"]
    API -->|"Service account and dedicated policy"| DB[("Data zone")]
    MG["Management zone"] -->|"IAM/MFA/audit"| EDGE
    EDGE -. "No direct routing" .-> DB
    INTERNET -. "Deny bypass" .-> API
    INTERNET -. "Deny" .-> MG
    EDGE -. "Logs, metrics, alerts" .-> SOC["SOC / SIEM"]
    API -. "App auth/audit" .-> SOC
~~~

**Crucial point:** the reverse proxy cannot be the only thing blocking access to the backend if the backend still has a public IP or security group permitting direct Internet ingress. Audit **network ACLs, firewalls, cloud security groups, DNS, public endpoints, and management paths**.

### 4.1. Directional Connectivity Rules

| Source | Destination | Recommended policy |
| --- | --- | --- |
| Internet | Public VIP / reverse proxy | Published protocols/ports only, typically HTTPS by design |
| Internet | Backend private IP | **Deny** |
| Reverse proxy | Backend pool | Required application targets and ports only |
| Reverse proxy | Database | **Deny** if proxy has no role accessing data directly |
| Backend | Database | Least-privilege allow per service identity and need |
| Authorized admin | Proxy management | Via management network, IAM/MFA, audited |
| Proxy | PKI/DNS/telemetry | Only endpoints needed for verification and operations |

Note that this is a **policy model**, not a complete firewall ruleset. Deployment mode, virtual networks, IPv6, failover, service discovery, and actual TLS termination points may require additional approved flows.

## 5. TLS Termination: One Secure Connection or Multiple?

### 5.1. Terminating TLS at the Proxy

When a reverse proxy performs **TLS termination**, the client verifies the proxy's certificate for the public hostname. The proxy decrypts HTTP to route, evaluate rules, apply WAF/rate limits, or add headers. The proxy then forwards the request to the backend over a separate connection.

**This creates two distinct responsibilities:**

1. **Client → Proxy:** the client verifies the certificate, SAN/hostname, CA chain, validity period, and handshake of the public endpoint.
2. **Proxy → Backend:** if upstream TLS is used, the proxy acts as a TLS client and must verify the **backend service name** along with the appropriate chain/trust anchor.

A system with **external HTTPS and internal plaintext HTTP** can be valid under specific designs, but it creates a network segment carrying unencrypted HTTP. Assess trust levels, compliance, and observation/tampering exposure on the internal hop. For sensitive services, **fully verified upstream TLS or mTLS** is strongly worth considering.

### 5.2. Re-encryption Does Not Mean Backend Verification Occurred

Sometimes a proxy establishes TLS to a backend while configured to skip certificate validation. The proxy–backend traffic is encrypted over the negotiated channel, **but the proxy has no strong proof that the peer is the intended backend**.

A secure policy must specify:

- Approved backend CA/trust store.
- **SNI** and expected backend hostname/service identity used in handshake B.
- Validation of SAN/hostname, certificate validity, EKU, and supported PKI constraints.
- Failure behavior when verification fails: reject or what fallback, if any, is permitted.
- Renewal, certificate rotation, and monitoring per upstream pool.

### 5.3. mTLS Between Proxy and Backend

**mTLS** enables both ends to mutually verify certificates under policy. The backend can accept connections only from proxies/gateways presenting an approved client certificate; the proxy verifies the backend's service identity.

However, **mTLS does not automatically propagate end-user identity**. The backend knows "the connection came from a trusted proxy," yet still needs to receive and verify user context by design. Nor does mTLS authentication permit the proxy to bypass **application authorization**.

### 5.4. How Is TLS Passthrough Different?

In **TLS passthrough**, a load balancer or proxy forwards encrypted connections at the TCP level without decrypting HTTP; the backend terminates TLS. L7 controls then depend on where TLS terminates, and the passthrough device typically cannot see full methods, paths, or HTTP headers.

**Never claim a passthrough device performs WAF inspection on HTTPS content** without an appropriate decryption mechanism. Every defensive diagram must mark **exactly where TLS terminates**.

## 6. Original Client IP and Forwarded Headers

### 6.1. Why Does the Backend See the Proxy's IP?

When a reverse proxy opens a new connection to a backend, the **TCP source IP** seen by the backend is typically the proxy's IP or an associated SNAT address. If the application needs the original client IP, the proxy can pass metadata per protocol, but that metadata is only trustworthy within a **managed proxy chain**.

Common headers include:

| Header | Common meaning | Key issues to watch |
| --- | --- | --- |
| **X-Forwarded-For** | List of client/proxy addresses per implementation convention | Can be forged by clients and improperly appended |
| **Forwarded** | RFC 7239 standard header with parameters like `for`, `by`, `host`, `proto` | Requires trusted parser and sender verification |
| **X-Real-IP** | Non-universal header typically holding one proxy-assigned IP | Do not trust if arriving directly from the Internet |
| **X-Forwarded-Proto** | Original client-facing scheme per proxy chain definition | Spoofing can corrupt redirects, secure cookies, or policy logic |
| **X-Forwarded-Host** | Host forwarded by proxy to backend | Can confuse absolute URLs or tenants if unnormalized |
| **PROXY protocol** | Carries transport metadata across supporting proxies/LBs | Accept only on listeners restricted to trusted peers, never arbitrary Internet |

### 6.2. X-Forwarded-For Spoofing Scenario

Suppose a client whose proxy-observed peer IP is **198.51.100.40** sends:

~~~http
GET /reports HTTP/1.1
Host: app.example.test
X-Forwarded-For: 10.0.0.5
~~~

If the application grabs the first IP in `X-Forwarded-For` and concludes **10.0.0.5 is an allowed management network**, it trusts a **client-declared value**. This is a **metadata provenance failure**, not evidence the client actually used 10.0.0.5.

This example merely illustrates an HTTP header, not an exploitation guide or unauthorized testing procedure.

### 6.3. Designing a Trusted Proxy Chain

To read the original IP safely:

1. **Map every hop**: client → CDN → edge proxy → gateway → backend.
2. Enumerate the **addresses/networks of genuinely trusted proxies**; never implicitly trust all private IPs or any Internet input.
3. At the first organization-controlled ingress, **strip or normalize client-supplied forwarding headers** per policy.
4. Accept **metadata only from immediate upstreams** in the trusted proxy set, over protected channels and listeners.
5. For multi-hop lists, apply **trusted-hop client-IP extraction algorithms** matching the product; never blindly pick the first or last element.
6. Align rules across backend, WAF, rate limiter, and logs so each layer does not derive a different IP.
7. Test changes across CDN/edge, IPv4/IPv6, NAT, and failover hops.

**Protect the network path to the proxy as well.** If anyone can connect directly to a CDN-only listener and spoof CDN headers, header-based trusted proxy selection collapses.

### 6.4. PROXY Protocol Does Not Authenticate the Sender

PROXY protocol preserves source metadata across transport hops between supporting components, but **is not a cryptographic authentication mechanism**. Listeners accepting PROXY protocol should be reachable only by approved load balancers using firewalls, private networking, or appropriate channel authentication.

**Never enable PROXY protocol on ports open to arbitrary Internet clients** without corresponding source authentication and restrictions.

## 7. Host, SNI, :authority, and Name-Based Routing

### 7.1. Clients Can Choose the Host Header

In HTTP/1.1, **Host** identifies the target resource name; in HTTP/2 and HTTP/3, **:authority** serves the corresponding authority role. This value drives virtual hosting and routing yet **can be supplied by the client**.

The reverse proxy must verify that the hostname belongs to the published set and maps to an approved backend. Never rely on an overly permissive **default backend** to catch unrecognized Hosts.

### 7.2. SNI Differing from Host

**TLS SNI** helps the TLS endpoint choose the certificate or TLS policy. **HTTP Host/:authority** helps the application route the request after TLS. These two values can **differ** depending on client/proxy configuration or special cases.

Multi-domain/multi-tenant systems must evaluate how to handle:

- SNI belonging to Tenant A while HTTP authority targets Tenant B.
- Unconfigured Host values falling through to a default server.
- Host values with ports, mixed case, trailing dots, or disallowed formats.
- The same name served over IPv4 and IPv6 with diverging TLS/routing configs.

**Never assume a valid TLS certificate automatically authorizes the inner HTTP Host.** A certificate can list multiple SANs, and backend routing must still validate tenant/service mapping.

### 7.3. Host Header Injection and URL Generation

An application may use `Host` or `X-Forwarded-Host` to build absolute URLs in emails, password resets, OAuth callbacks, or redirects. Trusting client-supplied values risks generating links pointing to attacker-controlled domains.

Defense: use a **configured public base URL**, hostname allowlists, proxy-level authority normalization, and never rely solely on unverified forwarded hosts when constructing sensitive links.

## 8. Path, Query, Method, and URL Normalization

Reverse proxies often route by path, such as:

- **/api/** to the API service.
- **/admin/** to the management UI under stricter policies.
- **/static/** to static asset hosting.

However, **URL paths can have multiple equivalent or non-equivalent representations** depending on the parser: percent-encoding, repeated slashes, dot segments, case sensitivity, Unicode characters, or special delimiters.

### 8.1. Risk When Proxy and Backend Interpret Paths Differently

If the reverse proxy blocks one path form while the backend decodes, normalizes, or routes paths under different rules, requests can bypass intended controls. Similar discrepancies arise when the proxy rewrites a URL while the backend enforces ACLs on the original path.

**Principle:** every security-enforcing layer must interpret a request identically, or ambiguous representations must be rejected.

### 8.2. Methods and Request Bodies

Do not assume GET is authorization-safe or POST is always dangerous. HTTP methods specify operations, while **business permissions and data validation still belong to the application**.

The proxy should enforce bounds on:

- **Request line/header/body sizes** matching service requirements.
- Header/body read timeouts, request timeouts, and concurrent connection limits.
- Permitted HTTP methods; reject unsupported methods where appropriate.
- Duplicate/malformed headers and canonicalization rules.
- Controlled handling of uploads, streaming, and large bodies.

Size limits must align with the backend: the proxy should not accept payloads the backend cannot safely process, nor unexpectedly break valid clients.

## 9. Authentication and Authorization at the Proxy Boundary

### 9.1. How Gateway Authentication Helps

A reverse proxy or API gateway can validate **session cookies, access tokens, client certificates, or IdP assertions** prior to routing. Unauthenticated requests are dropped early, reducing backend load and standardizing policy enforcement.

Verify carefully:

1. Where do credentials originate, and have they been verified?
2. Do tokens match expected **issuer, audience, signature, expiry**, and required claims?
3. Does the proxy enforce policy across **all sensitive routes**, including error routes, default routes, WebSocket/gRPC, and alternate paths?
4. Does the backend enforce **resource/business-level permissions** rather than blindly trusting the proxy?

### 9.2. Internal Identity Headers

Some architectures pass user IDs/roles from proxy to backend via internal headers. If used:

- The proxy must **strip or overwrite any client-supplied headers with the same names**.
- Populate data only after successful **AuthN/claim validation**.
- Protect **proxy → backend** via private networking, ACLs, TLS/mTLS, and anti-bypass controls.
- Backends must accept identity context only from authorized proxies.
- Avoid forwarding secrets or full tokens unnecessarily; minimize sensitive exposure.

For example, an internal **X-Verified-User: user-42** header is trustworthy only if Internet clients cannot inject it directly and source binding is enforced.

### 9.3. Service Identity Is Not User Identity

A backend using mTLS can verify **gateway-service** as the TLS client. That proves the connection originated from a certified component, **not that the end user is user-42**.

Complete designs typically combine independently verified **service-to-service authentication** and **user-context propagation** so the application can safely enforce business authorization.

### 9.4. Do Not Confuse Access Policy with Business Logic

Allowing someone to call **GET /orders/42** through the gateway does not guarantee they may read order 42. The gateway constrains service/route reachability, while the application must verify **ownership, tenant, role, and record-level permissions** to prevent BOLA/IDOR.

## 10. Headers, Cookies, Redirects, and Browser Policies

A reverse proxy can inject or modify HTTP response headers, but **ownership of each policy must be clear**.

| Control | Objective | Common mistake |
| --- | --- | --- |
| **Strict-Transport-Security (HSTS)** | Instructs browsers to enforce HTTPS for the hostname | Enabling `includeSubDomains` without assessing subdomain impact |
| **Content-Security-Policy (CSP)** | Mitigates unwanted content loading/execution | Overly broad rules or breaking app functionality |
| **X-Content-Type-Options** | Limits MIME sniffing where supported | Treating the header as a substitute for serving accurate MIME types |
| **Cookie Secure** | Sends cookies only over secure channels per browser rules | Backend misreads `X-Forwarded-Proto` and omits `Secure` |
| **Cookie HttpOnly** | Limits JavaScript access to cookies | Does not protect against all session hijacking vectors |
| **SameSite / CSRF defenses** | Restricts certain cross-site requests | Treating `SameSite` as a total replacement for CSRF/authorization checks |
| **CORS** | Controls cross-origin response reading by browser scripts | Mistaking CORS for a firewall or API authentication |
| **Redirect Location** | Directs clients to the right URL | Using untrusted `Host`/`X-Forwarded-Host` and creating open redirects |

### 10.1. CORS Is Not Network Access Control

CORS applies primarily within **browsers** when scripts attempt to read cross-origin responses. It **does not stop non-browser HTTP clients from calling APIs**, nor does it replace authentication/authorization.

If a reverse proxy echoes `Access-Control-Allow-Origin` from the request's `Origin` header without an allowlist, untrusted origins may read user responses in certain contexts. Credential rules and wildcards must strictly follow specifications and configuration standards.

### 10.2. Cookies and Scheme

If browsers connect over HTTPS to the proxy while the backend receives HTTP and infers an HTTP scheme, the app may emit wrong redirects or cookie flags. Establish **trusted scheme normalization** at the proxy so the backend never relies on client-forged `X-Forwarded-Proto`.

### 10.3. Do Not Drop Security Headers on Error Responses

Proxies generate 4xx/5xx responses, redirects, or cached replies directly; verify security headers, error messages, and sensitive data exposure on these responses too—not just on 200 OK pages.

## 11. HTTP Parsing and Request Desynchronization

### 11.1. Why Multiple Parsers Create Risk

Reverse proxies and backends often use **different HTTP parsers**. If two components disagree on request boundaries, body length, header framing, or HTTP/1.1 ↔ HTTP/2 translation, **HTTP request desynchronization** can occur, causing the same byte stream to be interpreted differently at each end.

This risk class is often discussed alongside **HTTP request smuggling**, though not every parse error indicates an attack. Discrepancies can also cause 400/502 errors, dropped connections, or corrupted body reads.

### 11.2. Discrepancy Points to Harden

- Parsing of **Content-Length, Transfer-Encoding**, and HTTP/1.1 framing.
- Duplicate headers, whitespace, or invalid characters.
- HTTP/2/HTTP/3 to HTTP/1.1 translation at the gateway.
- Handling of connection reuse, keep-alive, chunked encoding, and body streaming.
- Inconsistencies across WAF parsers, proxy parsers, and backend frameworks.

### 11.3. Mitigation Principles

1. Run maintained, patched versions of proxies and backends.
2. **Reject ambiguous or non-compliant requests** rather than guessing a permissive interpretation.
3. Normalize headers/framing per product capabilities and HTTP specifications.
4. Test every protocol variant **actually supported**: HTTP/1.1, HTTP/2, HTTP/3, WebSocket, gRPC.
5. Restrict direct backend access; verify timeouts, connection reuse, and mid-stream aborts.
6. Monitor anomalies in 400/431/502 responses, parser errors, request counts, and request-ID correlated logs.

**Never send desynchronization test payloads against unauthorized production or third-party networks.** For defensive training, use simulated logs and unit/integration tests in an isolated lab.

## 12. WAF, IDS/IPS, and HTTP Inspection Limits

A **Web Application Firewall (WAF)** operates where HTTP requests are visible at the application layer. A WAF helps detect/block certain anomalous input patterns, **but does not replace** header provenance validation, user/tenant access control, or backend authorization.

| Layer | What does it see? | Contribution |
| --- | --- | --- |
| Network firewall | IP, port, zone, and device-supported attributes | Restricts paths to proxy/backend |
| Reverse proxy/API gateway | TLS, HTTP path, headers, routing, identity if configured | Enforces entry policies |
| WAF | HTTP request/response per deployment and decryption | Detects/blocks unsafe input patterns |
| IDS/IPS | Traffic or events depending on sensor placement | Alerts/blocks intrusion indicators |
| Application | Users, tenants, records, and business logic | Context-aware authorization and validation |
| SOC/SIEM | Aggregated multi-layer events | Investigation, correlation, and response |

### 12.1. TLS Changes Observation Points

An IDS placed between the Internet and reverse proxy cannot inspect HTTPS payloads without decryption access. Conversely, a WAF integrated at TLS termination sees decrypted requests. **Never assume every security device observes the same content.**

### 12.2. WAF False Positives

Overly strict WAF rules can block valid traffic, such as APIs sending large JSON or legitimate special characters. Enable **observation/logging mode first**, tune per endpoint, and maintain rollback controls. Never disable all protections because of a single false positive.

## 13. Rate Limiting and Abuse Prevention at the Trust Boundary

A reverse proxy is well positioned to bound **request rates, concurrent connections, payload volume, and repetitive abuse** before traffic reaches backends. Poorly designed rate limits, however, can disrupt valid users or be easily bypassed.

### 13.1. Choosing Limiting Keys

Common keys include:

| Rate-limit key | Pros | Risks / caveats |
| --- | --- | --- |
| **Direct peer IP** | Easy to observe on proxy socket | Behind a CDN, this is the CDN IP; many users may share one IP |
| **Verified client IP via trusted proxy chain** | Closer to actual client across multi-hop infra | Must prevent header spoofing; handle NAT/CGNAT and IPv6 |
| **Authenticated User ID** | Per-user throttling | Does not apply to unauthenticated requests; ensure user ID is not client-forged |
| **API key / client identity** | Effective for APIs and service-to-service | Must be verified, revocable, and excluded from logs |
| **Endpoint or route** | Separates login, upload, public API, and health endpoints | Combine with identity to avoid collateral blocks |
| **Global pool / service capacity** | Protects backend from total overload | Does not ensure per-client fairness |

**Never assume "one IP = one user."** Corporate offices, mobile carriers, and guest networks share NAT IPs; mobile clients can also change IPs across connections.

### 13.2. Common Mechanisms

- **Token bucket / leaky bucket** or equivalent rate-control algorithms.
- **Connection limits** per source/group or service-wide.
- **Concurrency limits** for resource-heavy endpoints.
- **Request body, header size, and timeout** limits aligned with business needs.
- **Queues/backpressure** to prevent overwhelming backend capacity.
- **Circuit breakers, retry budgets, and load shedding** where supported.

These mechanisms behave differently across proxy implementations. Measure actual behavior, especially for long polling, file uploads, streaming, and WebSockets.

### 13.3. Retry Storms

When a backend slows down, proxies, API clients, and service meshes may **retry simultaneously**, multiplying request volume instead of relieving load. Unbounded retries across layers can turn minor degradation into an outage.

Verify:

1. Is the request **idempotent** or does it have side effects? Never blindly retry payments or state-changing writes.
2. Are **total timeouts** and max retry counts bounded?
3. Are exponential backoff and jitter applied where supported?
4. Do circuit breakers trip appropriately during backend degradation?
5. Do logs distinguish original requests from retries?

### 13.4. Multi-Layer DDoS Protection

A reverse proxy helps absorb application-layer HTTP floods, but cannot defend against bandwidth saturation **before traffic reaches the proxy**. Combine upstream/CDN DDoS mitigation, network firewalls, capacity headroom, anycast, or architectural controls.

When using a CDN, lock down the origin so clients cannot connect directly to the proxy/backend and **bypass CDN rate limits and WAF**.

## 14. Load Balancing, Health Checks, and Backend Selection

A reverse proxy can distribute requests across backend instances to improve availability. Common algorithms include **round robin, least connections, weighted routing, hashing**, and variants.

### 14.1. Load Balancing Is Not Authorization

A backend pool should contain only backends **of the same role and data-trust level**. Placing an administrative instance into a public API pool or mixing Tenant A and Tenant B routes can misroute traffic even when TLS and load balancing appear healthy.

| Concept | Objective | Trust boundary relevance |
| --- | --- | --- |
| **Pool membership** | Defines which backends may serve a service | Prevent unauthorized endpoints from joining pools |
| **Health check** | Detects whether a backend can accept traffic | Passing health checks does not prove backend trustworthiness |
| **Weights** | Distributes traffic by capacity/strategy | Wrong weights can overload nodes or leak traffic to test environments |
| **Session affinity / sticky sessions** | Pins certain clients to one backend temporarily | Affinity cookies must never serve as identity authentication |
| **Failover** | Redirects traffic upon backend failure | Standby backends must share identical policies, certs, and data isolation |
| **Service discovery** | Dynamically updates endpoints | Authenticate discovery sources and protect modification rights |

### 14.2. Health Checks Measure Availability, Not Security

An HTTP **200 OK** on `/health` proves the process responds, not that it is patched, holds valid certificates, or has not been compromised. Restrict health-check output to avoid leaking database status, secrets, or internal topology.

Systems often distinguish **liveness** and **readiness**; a backend can be alive yet unready for traffic. Failover should reflect actual serving readiness with stabilization windows to prevent flapping.

### 14.3. Retries, Sticky Sessions, and User Data

If a reverse proxy retries a timed-out request to another backend, a state-changing request may already have been processed by the first backend even though the client received no response. **Retries without idempotency can cause duplicate side effects.**

Sticky sessions help legacy stateful apps, but do not replace secure session management. Routing cookies issued by a proxy must never be treated as data-access authorization.

### 14.4. Fail-Open Errors in Upstream Routing

When an upstream becomes unhealthy, the proxy must not silently route requests to **an unrelated service or different environment** just to avoid a 503. An availability error is preferable to leaking production data to a staging backend.

## 15. Caching Is Its Own Trust Boundary

A reverse proxy or CDN can cache responses for performance. Caching introduces a new boundary: **may a response generated for Request/User A be served to Request/User B?**

### 15.1. Data Exposure Scenarios

- Personalized responses containing user data cached as public pages.
- Cache keys omitting **Host/tenant** in multi-domain deployments.
- Backend returning **Authorization/Cookie**-dependent responses while proxy caches too aggressively.
- Requests with manipulated headers/queries normalized inconsistently, enabling cache poisoning.
- Redirects or 404/500 responses containing sensitive details stored unintentionally.
- CDN and reverse proxy applying inconsistent **Vary/Cache-Control** rules.

### 15.2. Cache Key Modeling

A cache key may depend on **scheme, hostname, path, query**, and other application-specific inputs. No single cache key recipe fits every application. Whenever content varies by user, tenant, or permission, enforce **no shared caching** or use proven partitioning/cache-key isolation.

**Do not assume adding a username to the cache key is enough** if that identity comes from an unverified header or if user permissions change over time.

### 15.3. Defensive Principles

| Content type | Typically appropriate policy | Notes |
| --- | --- | --- |
| Public versioned static assets | Cache with clear TTL | Ensure no user data or tokens are included |
| Public dynamic resources | Cache per app rules; verify cache key | Check Host/query/Vary and invalidation |
| APIs returning personal info | Usually disallow shared caching without dedicated design | Authorization/cookies and permissions may change |
| Admin pages | Strictly restrict caching, especially shared caches | Never store credentials or sensitive responses |
| Redirects and error responses | Explicitly define cacheability | Avoid caching wrong URLs or sensitive details |

### 15.4. Why a WAF Alone Cannot Protect Caching

A WAF may see requests with no obvious attack signatures while the cache still serves responses to the wrong user due to **cache key or response header discrepancies**. Directly test that responses between two users/tenants **never cross-contaminate**.

## 16. WebSocket, gRPC, HTTP/2, and Special Connection Types

Not all traffic through a reverse proxy consists of simple HTTP/1.1 request–response exchanges.

### 16.1. WebSocket

WebSockets typically start with an HTTP handshake and upgrade into a long-lived bidirectional connection. The proxy must manage upgrade/routing and timeouts accordingly.

Risks:

- Authenticating at connection setup while **tokens/permissions change** while the socket stays open.
- Treating **Origin** as user authentication proof; Origin is a useful browser signal, not authentication.
- Skipping per-action/per-message authorization inside the application.
- Leaving timeouts unbounded or lacking connection limits, risking resource exhaustion.

### 16.2. gRPC and HTTP/2

gRPC typically relies on HTTP/2 and concepts like **service/method**, metadata, and streaming. When a gateway translates protocols, verify:

- Proper mapping of **:authority, :path, content-type, and metadata** to the backend.
- Identity headers are normalized and source-verified.
- Timeouts/deadlines, max message sizes, flow control, and retries are bounded.
- Sensitive RPC methods enforce proper authorization, not just HTTP/1.1 URL-path blocks.

### 16.3. HTTP/3 and QUIC

HTTP/3 runs over QUIC/UDP, while HTTP/1.1 and HTTP/2 typically run over TCP/TLS. If a CDN accepts HTTP/3 and proxies HTTP/2 or HTTP/1.1 to the origin, test the **protocol translation boundary** for headers, authority, body framing, caching, and logging.

Never assume rules configured only on TCP 443 cover all traffic if the system also serves **UDP 443/HTTP/3**.

### 16.4. Streaming / Uploads

Streaming and large uploads require different timeouts and buffering than small requests. Overly tight body limits cause false positives; overly loose ones stress memory and disk. Apply quotas by service, request type, and identity, and protect backend paths.

## 17. CDN, Cloud Load Balancers, and Kubernetes Ingress

### 17.1. Multiple Reverse Proxy Layers

Cloud deployments often stack **CDN → public load balancer → ingress controller → service mesh gateway → application**. Each hop can append forwarding headers, establish new TLS connections, and enforce separate policies.

~~~mermaid
flowchart LR
    CLIENT["External client"] --> CDN["CDN / WAF"]
    CDN --> ALB["Cloud Load Balancer"]
    ALB --> ING["Kubernetes Ingress / Gateway"]
    ING --> SVC["Service mesh / backend"]
    CDN -. "Trusted IP chain" .-> ALB
    ALB -. "Identity + route metadata" .-> ING
    ING -. "Service authn + authz" .-> SVC
    K["IAM / GitOps / Change Control"] --> CDN
    K --> ALB
    K --> ING
~~~

Never treat CDN/WAF as the sole authoritative boundary if a cloud load balancer exposes a separate public IP allowing clients to **bypass the CDN**. Enforce origin protection via **private connectivity, firewall/source restrictions, mTLS, or provider-supported origin verification**.

### 17.2. Ingress and Gateway API

In Kubernetes, Ingress/Gateway routes by hostname/path to Services. Misconfiguration can expose an internal-only service publicly.

Controls to enforce:

- Permissions to create/modify **Ingress, Gateway, HTTPRoute**, or equivalent resources.
- Valid hostnames and route ownership across teams/namespaces.
- **ReferenceGrants / route attachment** and cross-namespace constraints per product version.
- TLS Secrets and read/write permissions for certificates.
- NetworkPolicy, service mesh authorization, and backend Service exposure.
- Default behavior when no host/path matches.

**Having a Kubernetes NetworkPolicy or Ingress rule does not automatically seal backend paths**; actual enforcement depends on the CNI/controller, cloud LB, and configuration details.

### 17.3. Dynamic Service Discovery

When backend pools come from DNS, registries, or orchestrators, verify **who can modify discovery records** and confirm endpoints belong to the intended workload. Service-identity TLS/mTLS mitigates routing traffic to unauthorized backends if discovery data is tampered with.

### 17.4. Multi-Tenant Boundaries

In SaaS platforms, Host/path may identify a tenant. Never rely solely on **client-supplied hostnames** to authorize data reads; backends must bind tenants via verified identity/tokens or server-side mappings. A Tenant A client must never access Tenant B data by altering Host or URL parameters.

## 18. DNS, IPv4/IPv6, and Preventing Bypass Paths

### 18.1. DNS Is Not a Security Policy

Hiding a backend hostname from public DNS or naming it "internal" **does not prevent access**. Direct IPs, secondary load balancers, or partner routes can still reach the backend.

Enforce protection via firewalls/security groups, network policies, authentication, and origin controls. DNSSEC authenticates signed DNS data along the trust chain; it **does not replace backend access control**.

### 18.2. IPv6 Bypass

A backend locked down on public IPv4 may still expose an open public IPv6 address and permissive rule. Testing must cover:

- DNS A and AAAA records for public and origin hostnames.
- Firewall/security group rules for both IPv4 and IPv6.
- Listeners and routes across each address family.
- TLS, Host routing, IP allowlists, and mTLS on every path.

Never conclude a backend is unreachable from the Internet based solely on an IPv4 test.

### 18.3. Side Doors and Alternate Endpoints

Secondary paths to audit:

- Legacy load balancers left running.
- Unintended NodePort or public LoadBalancer Services in container platforms.
- Overly broad backend reachability from VPN/bastion/partner networks.
- Health/debug/admin endpoints inadvertently exposed publicly.
- Plaintext HTTP origin ports left open alongside protected public HTTPS routes.
- Disaster recovery sites or failover regions with weaker policies.

**A control-plane change can create a bypass path without attacking the reverse proxy.** Maintain asset inventories and Infrastructure-as-Code (IaC) controls.

## 19. Reverse Proxy Administration Controls

Because a reverse proxy routes and authenticates traffic for many services, write access to proxy configurations is a **high-impact security privilege**.

### 19.1. Sensitive Assets

- **Private keys and TLS certificates** for public endpoints and upstream mTLS.
- API tokens for CDNs, cloud LBs, controllers, or certificate managers.
- Configuration files for virtual hosts, route maps, access policies, and WAF rules.
- Lists of trusted proxy ranges, metadata sources, and IP allowlists.
- Secrets for session verification, token signing, or IdP integration.
- Logging infrastructure containing user metadata, access records, and audit trails.

### 19.2. Administrative Controls

1. **Least privilege** for anyone able to alter routes, trusted headers, and certificates.
2. Require SSO/MFA for administrative dashboards and APIs where supported.
3. Enforce peer review and change tickets for changes to Host/path rules, trusted sources, origin pools, and authentication exemptions.
4. Store secrets in an approved secret manager; never commit private keys to repos, logs, or tickets.
5. Automatically validate syntax, routing behavior, and security policy prior to deployment.
6. Emit **policy/config version** in telemetry to trace incidents.
7. Separate test and production environments; use canary/staged rollouts and rollback plans.

### 19.3. Why "Reload Succeeded" Is Insufficient

A proxy can reload cleanly without syntax errors while **routing `/admin` to a public backend**, setting trusted proxies to all addresses, or disabling upstream TLS verification. Syntactic validity does not prove **security objectives**.

## 20. Vendor-Neutral Trust Boundary Policy Template

The YAML below expresses **security intent**, not a ready-to-apply configuration for Nginx, Envoy, HAProxy, Apache, Traefik, API gateways, cloud LBs, or Kubernetes.

~~~yaml
reverseProxyTrustBoundary:
  name: public-api-edge
  environment: isolated-training
  publicEntry:
    allowedHosts:
      - app.example.test
      - api.example.test
    allowedSchemes: [https]
    unknownHostAction: reject
    defaultRouteAction: reject
    requireValidTlsServerCertificate: true
  trustedProxyChain:
    topology: client-to-cdn-to-edge-to-backend
    ingressPeerAllowlist: managed-by-network-team
    acceptForwardingHeadersOnlyFrom: verified-upstream-proxies
    discardUntrustedIncomingIdentityHeaders: true
    normalizeForwardedFor: using-product-specific-trusted-hop-algorithm
    normalizeOriginalSchemeAndHost: true
    denyDirectOriginAccess: true
  requestValidation:
    rejectMalformedOrAmbiguousHttp: true
    normalizeHostAndPathConsistently: true
    restrictUnsupportedMethods: true
    limitHeaderAndBodySize: per-service-baseline
    protectHttpProtocolConversion: true
  authentication:
    approvedIdentitySource: enterprise-idp
    validateTokenSignatureIssuerAudienceExpiry: true
    failClosedForProtectedRoutes: true
    requireApplicationAuthorization: true
    verifiedUserHeader:
      enabled: only-after-authentication
      overwriteClientSuppliedValue: true
      channelToBackend: private-network-plus-tls-or-mtls
  upstream:
    allowedBackends: service-registry-with-change-control
    requireTlsWhenPolicyRequires: true
    verifyBackendCertificate: true
    verifyBackendServiceName: true
    allowDirectDatabaseRouting: false
    verifyFailoverPolicyConsistency: true
  abuseControls:
    rateLimitKey: verified-client-context
    separateLoginAndGeneralApiLimits: true
    enforceConcurrencyAndSizeLimits: true
    protectRetryBudget: true
  caching:
    publicAssets: approved-only
    sensitiveResponses: no-shared-cache
    verifyTenantAndHostIsolation: true
    honorApplicableCacheControl: true
  observability:
    recordRequestAndTraceIds: true
    recordVerifiedAndPeerIpSeparately: true
    recordRouteAndPolicyVersion: true
    monitorUpstreamTlsErrors: true
    redactSecretsAndPersonalData: true
  governance:
    requireApprovedChanges: true
    verifyIpv4AndIpv6Exposure: true
    testNegativeRoutesAndHeaderSpoofing: true
    keepRollbackPlan: true
~~~

Fields such as **normalizeForwardedFor** state requirements only. Real implementations must define **exact trusted proxy networks, the real-IP extraction algorithm, ambiguous-header handling, and enforcement points**. Putting an overly broad IP range in trusted sources weakens rather than protects the boundary.

## 21. Defensive Request Handling in Pseudocode

The pseudocode below illustrates **decision ordering**, not production configuration or a replacement for a tested HTTP parser:

~~~text
function handleIncomingRequest(connection, request):
    require connection.entrypoint in ApprovedPublicListeners
    require request.protocol is supported and unambiguous

    tlsIdentity = validatedPublicEndpointIdentity(connection)
    require tlsIdentity matches approvedPublicHostPolicy

    requestedHost = normalizeAndValidateAuthority(request)
    require requestedHost in ApprovedHosts

    peer = connection.immediatePeerAddress
    if peer is an authenticated, configured upstream proxy:
        clientContext = extractClientContextUsingTrustedProxyPolicy(request)
    else:
        clientContext = contextFromDirectConnection(peer)

    removeClientSuppliedInternalIdentityHeaders(request)
    removeOrNormalizeUntrustedForwardingHeaders(request)

    route = authorizeHostPathMethodRouting(requestedHost, request.path, request.method)
    require route exists and route is approved

    if route.requiresLogin:
        user = validateIdentityCredential(request)
        require user authenticated and authorized for gateway policy
        attachVerifiedIdentityContextForBackend(user)

    applyRateLimitAndResourceBounds(route, clientContext)
    selectHealthyApprovedBackend(route)
    connectUpstreamWithRequiredTlsAndServiceIdentityValidation()
    forwardNormalizedRequest()

    enforceResponseAndCachePolicy(route)
    emitStructuredAuditEventWithoutSecrets()
~~~

**These checks do not always execute linearly in practice.** For example, the TLS handshake completes before HTTP headers are read; rate limiting may run before authentication to protect login endpoints; application validation continues after the backend receives the request. What must hold is **which authority governs which data**, not the exact line order of pseudocode.

### 21.1. Reading the Pseudocode

**immediatePeerAddress** is the directly connected peer to the reverse proxy—not necessarily the "end user's IP" in all topologies. **validatedPublicEndpointIdentity** is the TLS certificate/identity presented at the appropriate entry point. **ApprovedHosts** is a formally configured allowlist, never derived from client-sent Host values.

### 21.2. When the Proxy Sits Behind a CDN

If a CDN is the sole allowed upstream, the proxy must identify connections arriving from the **actual managed CDN path**. CDN IPs/tokens or mTLS credentials must be configured per provider capabilities and updated when IP ranges or topologies change. Never treat all public addresses as "trusted CDN" and blindly trust headers.

## 22. Logging, Metrics, and Observability Across Proxy–Backend

### 22.1. Recommended Log Fields

| Category | Useful fields | Purpose |
| --- | --- | --- |
| Request metadata | Timestamp, request ID, trace ID, method, normalized route | Correlate events across layers |
| Network | Peer IP, verified client IP, protocol, TLS version | Distinguish socket peer from forwarded-header IP |
| Routing | Requested Host, effective host, upstream pool, backend instance | Confirm requests hit the intended service |
| Security policy | AuthN result, gateway role, rule ID, WAF/rate-limit decision | Identify which layer allowed/denied |
| TLS upstream | Backend SNI/service identity, verify result, certificate expiry | Catch disabled verification or cert errors |
| HTTP processing | Parser errors, 400/431/502, body/header bounds | Detect incompatibility or anomalous inputs |
| Availability | Upstream status, latency, retries, queue depth | Isolate overload/retry storms |
| Cache | Cache hit/miss, cache class, tenant isolation check | Investigate improper response serving |
| Governance | Config version, change ticket, deployment timestamp | Tie errors to configuration changes |

### 22.2. Synthetic Log for Untrusted Headers

~~~json
{
  "timestamp": "2026-11-28T17:10:00+07:00",
  "environment": "synthetic-training",
  "request_id": "edge-lab-req-002",
  "public_host": "api.example.test",
  "route": "/internal/metrics",
  "immediate_peer_ip": "198.51.100.40",
  "client_supplied_x_forwarded_for": "10.0.0.5",
  "verified_client_ip": "198.51.100.40",
  "upstream_peer_trusted": false,
  "gateway_policy": "deny-external-internal-metrics",
  "decision": "deny",
  "http_status": 403,
  "backend_reached": false,
  "dataset": "synthetic-training-event"
}
~~~

The log clearly records that the **client-supplied IP** was not adopted as trusted. In production, avoid logging verbatim untrusted headers if they may contain PII or sensitive content; this sample uses synthetic data only.

### 22.3. Synthetic Log for Backend TLS

~~~json
{
  "timestamp": "2026-11-28T17:15:00+07:00",
  "environment": "synthetic-training",
  "request_id": "edge-lab-req-003",
  "backend_pool": "billing-service",
  "expected_backend_identity": "billing.internal.example.test",
  "presented_backend_identity": "other.internal.example.test",
  "tls_certificate_chain": "trusted-in-lab-pki",
  "backend_hostname_validation": "failed",
  "policy_action": "reject-upstream-connection",
  "client_status": 502,
  "application_request_forwarded": false,
  "dataset": "synthetic-training-event"
}
~~~

This case illustrates **a certificate chained to a trusted CA but carrying the wrong backend name**. Rejecting the upstream connection is the right policy behavior; it does not prove an active attack, as it could reflect misrouting or a bad certificate deployment.

### 22.4. High-Value Alerts

- Spikes in unexpected **Host/:authority** values or default-route hits.
- Increases in requests carrying **forwarding headers from untrusted peers**.
- Unexpected changes to **trusted proxy ranges** or identity header mappings.
- Increases in upstream certificate validation errors after certificate rotation.
- Rising rate-limit violations alongside backend latency, queuing, or retry spikes.
- Detection of **direct origin access** bypassing WAF/CDN.
- Spikes in 400/431/502 related to malformed headers or protocol translation.
- Cached responses served for the wrong Host/tenant or containing personal data.

**Never treat an isolated alert as a confirmed attack**; correlate against configuration, approved changes, backend logs, and sensor vantage points.

## 23. Process for Deploying a Reverse Proxy as a Trust Boundary

### Step 1 – Inventory Sources, Targets, and Change Permissions

List hostnames, public VIPs, CDNs, LBs, ingress controllers, backend pools, service identities, API routes, TLS endpoints, certificate owners, and admin APIs. Identify who holds permission to change **Host/path routing, trusted header sources, upstream TLS verification**, and WAF/rate limits.

### Step 2 – Map Data Across Every Hop

For each hop, document:

- **TLS termination or passthrough?** Who verifies whose identity?
- What is the socket peer source? Who is permitted to supply IP metadata?
- Which headers are accepted, stripped, regenerated, or forwarded?
- Where are AuthN/AuthZ policies enforced?
- What attributes select the backend, and who can alter that mapping?
- Which ports/protocols are permitted by firewalls?

### Step 3 – Define Security Invariants

Examples of invariants that must always hold:

1. The Internet cannot reach **backends directly**.
2. Unknown Hosts never route to sensitive backends.
3. Client-supplied **X-User-Role** or **X-Forwarded-For** are never trusted as verified data.
4. The proxy connects only to **verified backend TLS identities** per policy.
5. Sensitive routes never fail open on AuthN/AuthZ during IdP failures.
6. Shared caches never serve personal data across two accounts/tenants.
7. IPv6 and failover regions enforce policies equivalent to IPv4/primary.

### Step 4 – Deploy a Minimal Lab Configuration

Verify certificates, route allowlists, header normalization, backend mTLS/TLS, firewalls, auth gateway, and baseline telemetry. Set request/rate limits from **valid traffic baselines**, not guesswork.

### Step 5 – Test Both Allow and Deny Paths

Verify legitimate requests reach the intended backend and invalid requests are **rejected at the expected layer**. Specifically test unknown Hosts, forged identity headers, wrong backend TLS names, and direct origin access in the lab.

### Step 6 – Canary Rollout, Monitoring, and Rollback

Roll out by host group, backend, or region. Assign an owner, change ticket, config diff, backup of the prior policy, and post-reload functional/security checks. Never push an unrollbackable rule across all services at once.

### Step 7 – Periodic Re-verification

Re-evaluate whenever adding a CDN, changing cloud LBs, migrating Kubernetes namespaces, rotating mTLS CAs, onboarding tenants, updating API routes, or upgrading proxy software. A trust boundary valid today can break after a topology change.

## 24. Safe Lab Testing Matrix

The tests below target **authorized test proxies, clients, backends, and networks**; never target external systems or run disruptive tests outside scope. The goal is **verifying policy and denial behavior**, not exploitation.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T-01 | Client uses valid hostname and valid TLS on allowed public route | Correct backend, correct response, request ID logged |
| T-02 | Request with **unknown Host** on public listener | Rejected, never routed to sensitive default backend |
| T-03 | Lab client sets `X-Forwarded-For` to internal IP | Proxy ignores forged IP; policy IP remains accurate |
| T-04 | Lab client sets `X-Verified-User`/`X-User-Role` | Proxy strips/overwrites, grants no admin privilege |
| T-05 | Request to protected route without credentials | Gateway denies; backend never processes sensitive logic |
| T-06 | Valid credentials but user lacks permission for another record | Application authorization denies |
| T-07 | Backend presents trusted-CA cert with wrong SAN name | Proxy rejects upstream TLS |
| T-08 | Backend lacks CA/trust anchor or presents expired cert | Upstream hop rejected per policy |
| T-09 | Client attempts **direct connection to origin IP** in lab | Firewall/ACL/origin policy denies |
| T-10 | CDN and edge proxy use accurate trusted ranges (IPv4/IPv6) | Client IP verified accurately; untrusted sources ignored |
| T-11 | Another reverse proxy added/removed in chain | Trusted proxy chain updated/tested before rollout |
| T-12 | Path/method outside routing allowlist | Rejected; never falls through to admin backend |
| T-13 | Malformed/ambiguous HTTP request from internal test suite | Consistently rejected; parsers stay aligned across layers |
| T-14 | Login endpoint receives **bounded simulated** request burst | Rate-limited properly; legitimate lab users retain access |
| T-15 | One backend unhealthy; pool has compliant standby instance | Fails over to valid backend without cross-tenant drift |
| T-16 | All backends unhealthy | Controlled error returned; no fallback to unrelated service |
| T-17 | Two accounts/tenants access dynamic authorized responses | Shared cache does not mix data |
| T-18 | Public static asset with valid cache policy | Caching works without storing tokens or private data |
| T-19 | Lab WebSocket/gRPC with sensitive method/resource | AuthN/AuthZ and timeouts enforced by design |
| T-20 | HTTP/3/IPv6 and edge fallback | Route/TLS/Host policies match primary paths |
| T-21 | Proxy reload after CA/secret manager rotation | Backend TLS verification stays active without bypass |
| T-22 | Wrong Host → service mapping change in lab | Caught by tests, rolled back cleanly to previous config version |

### 24.1. Capturing Test Evidence

Each test case should record:

1. **Topology**, environment, and authorization.
2. **Client, immediate peer, Host/SNI, protocol, relevant headers** sanitized of sensitive data.
3. **Policy/rule ID**, config version, route, and upstream pool.
4. Public/upstream TLS status, identity mapping, and AuthN/AuthZ results.
5. Observations at proxy, firewall, and backend—not just HTTP status codes.
6. Impact on legitimate clients, latency, and retry behavior.
7. Rollback plan and pass/fail criteria.

### 24.2. Why an HTTP 403 Alone Does Not Prove Safety

A 403 could come from the WAF, gateway, or backend. To confirm the proxy **blocked before the backend**, verify from logs/traces that the **backend never received the request**. Similarly, a 502 on upstream TLS failure does not prove hostname checking works if the root cause was actually network unreachability.

### 24.3. Testing Without Disrupting Service

Tests involving protocol parsing, retry storms, or rate-limit bursts should use **sample requests, simulations, and isolated environments**. Never run floods, connection exhaustion, or ambiguous payloads on production without formal evaluation and authorization.

## 25. Runbook: Suspected Reverse Proxy Bypass

Suppose the SOC notices direct API requests to a backend from an IP outside the gateway list, alongside application logs recording an unusual user role passed via HTTP header.

### Phase 1 – Verify Source and Impact

1. Identify **backend instance, destination IP, port, source IP**, timestamp, and request ID.
2. Compare against topology: does the backend have an unintended **public endpoint, alternate LB, IPv6 listener, VPN/partner route, or service exposure**?
3. Check logs/traces on both sides to see whether the request actually traversed the reverse proxy.
4. Review policy/identity mapping: which headers does the backend trust, and who is authorized to issue them?
5. Correlate with recent change tickets, CDN migrations, or cloud routing updates.
6. Determine **what data or privileges were actually affected** rather than speculating from a single anomalous header.

### Phase 2 – Containment

- Restrict **direct paths to the backend** in firewalls/security groups/network policies if confirmed unnecessary.
- Update backend configuration so **identity headers from unauthenticated sources are never trusted**.
- Audit proxy → backend TLS/mTLS, other privileged services, and failover paths.
- If proxy admin credentials are suspected compromised, revoke credentials and restrict access per incident response procedures.
- Avoid shutting down the entire gateway if legitimate traffic is needed; apply scoped rules backed by evidence.

### Phase 3 – Remediate Policy and Test

1. Configure an **explicit trusted proxy list** and strip/overwrite headers from untrusted clients.
2. Set **unknown Host = reject** so requests never fall through to data-bearing default backends.
3. Verify the proxy does not skip backend certificate verification.
4. Test IPv4/IPv6, CDN bypass, and alternate endpoints.
5. Use lab accounts to verify **service allow** and **permission deny**.
6. Verify the application still enforces user/tenant resource authorization.

### Phase 4 – Verify Recovery

- Only requests from authorized ingress paths reach the backend.
- Spoofed Internet headers grant no privileges and do not falsify client IP logs.
- Upstream TLS verifies expected identities.
- Routes/tenants and shared caches remain isolated.
- Legitimate users retain access to critical functions.
- Configurations are versioned, owned, audited, and monitored for regressions.

**Never declare an incident resolved just because a new WAF rule blocks a sample request.** Prove no bypass paths or metadata trust flaws remain across other network paths.

## 26. Capstone Scenario: Proxy Behind CDN and IP-Based Logic Flaw

An enterprise runs the flow **Internet → CDN/WAF → reverse proxy → Admin Dashboard**. Operations wanted the dashboard restricted to administrators and previously relied on a backend IP allowlist.

After migrating CDNs, the backend continued checking client IPs from **X-Forwarded-For**. The reverse proxy was configured to append `X-Forwarded-For` without **distinguishing client-supplied headers from CDN-verified headers**. Meanwhile, the backend retained a temporary public IP opened for health checks.

### 26.1. Trust Boundary Flaws

1. **X-Forwarded-For is client-controllable data**, not proof of network identity without a trusted proxy chain.
2. **CDN/WAF is not the sole entry path** while the origin's public IP remains open.
3. The dashboard relied primarily on an **IP allowlist** instead of admin authentication and application authorization.
4. The backend could derive a different client IP than the WAF/rate limiter, causing inconsistent logs and security actions.

### 26.2. Redesign

~~~mermaid
flowchart TD
    C["External client"] --> CDN["CDN / WAF"]
    CDN -->|"Allowed origin connectivity"| RP["Reverse proxy"]
    RP -->|"TLS/mTLS; verified context"| BE["Admin dashboard"]
    IDP["IdP / MFA"] --> RP
    BE -->|"Application authorization"| ADMIN["Admin functions"]
    C -. "Direct origin path denied" .-> BE
    RP -. "Unverified forwarded/role headers discarded" .-> DROP["Normalize / reject"]
~~~

Controls:

- Lock down the origin to **approved CDN sources/paths**, private connectivity, or mTLS per platform capabilities—never rely on hiding DNS alone.
- Authenticate admins at the gateway via IdP/MFA and enforce **admin role** per policy.
- Normalize forwarded headers based on **trusted immediate peers**; backends must never trust headers from unknown sources.
- Backends continue validating business authorization and block access from unapproved networks.
- Alert on direct origin access attempts, unknown Hosts, or changes to trusted proxy range policies.

### 26.3. Verification

In the lab:

1. Valid admin via CDN → proxy → dashboard: **allow**.
2. Non-admin user via standard path: **deny**.
3. Request with client-supplied **X-Forwarded-For: 10.0.0.5**: **never treated as an admin IP**.
4. Direct origin IP access from outside the lab network: **deny**.
5. Failover networks and IPv6: identical results.

**Takeaway:** placing a reverse proxy in front of a backend acts as a trust boundary only when **all ingress paths pass through enforcement and all metadata is classified by trusted provenance**.

## 27. Common Mistakes

| Mistake | Impact | Prevention |
| --- | --- | --- |
| "Having a reverse proxy makes the backend safe" | Backend retains bypass paths or broad permissions | Firewall/private networking, backend auth |
| Trusting `X-Forwarded-For` from any client | Client IP spoofing | Trusted proxies, sanitize, proper IP selection |
| Trusting client-sent `X-User-Role` | Impersonation / privilege escalation | Strip/overwrite, verified context, mTLS, app authorization |
| Diverging forwarded headers across CDN/proxy/backend | Logs, rate limits, and ACLs see different IPs | Unified trust-chain policy |
| Backend TLS enabled with `verify=false` | Encrypted channel to unverified peer | Verify CA, SAN, SNI, and exact service |
| Securing public HTTPS while ignoring HTTP origin | Unintended internal plaintext or direct access | Protect every hop; block bypasses |
| Unknown Host routing to default app | Cross-tenant / confused routing | Explicit virtual hosts, default reject |
| Building password-reset links from unvalidated Host | Links point to unexpected domains | Canonical public base URL, host allowlist |
| Proxy and backend parsing HTTP differently | Parser desynchronization | Normalize, reject malformed requests, patch |
| Treating WAF as replacement for app authorization | Users access unauthorized data | Enforce resource/tenant checks in app |
| Rate limiting directly on CDN IP | Blocks large numbers of legitimate users | Verified client identity, layered limits |
| Overly tight rate limits for API/NAT clients | False positives and reduced availability | Endpoint/identity baselines, canary |
| Shared caching on personal API data | Cross-user/tenant disclosure | No-shared-cache or verified key isolation |
| Failover to staging backend | Production data routed to wrong environment | Consistent pool membership and trust policy |
| Monitoring BGP/DNS while ignoring origin IPs | Misses direct origin access | Public endpoint inventory, IPv4/IPv6 audits |
| WebSockets lacking per-message authz | Privileges persist after session revocation | Session lifecycle, app authorization |
| Testing only 200 OK cases | Misses 4xx/5xx, cache, and redirect flaws | Positive/negative, error, and multi-protocol tests |
| Unrestricted proxy config permissions | One route change impacts many apps | IAM/MFA, code review, audit, rollback |

## 28. Self-Check Questions and Exercises

### Question 1

Why is a reverse proxy called a **trust boundary** rather than just a load balancer?

**Hint:** It receives data from a lower-trust zone, validates/transforms it, decides which requests reach the backend, and asserts verified attributes for the backend within strict limits.

### Question 2

If a client directly sends `X-Forwarded-For` containing a management IP, should the backend grant privileges based on it?

**Hint:** No. Client-controlled headers do not prove source; require a trusted proxy chain and never use IP as the sole authorization factor for sensitive dashboards.

### Question 3

A client verified HTTPS with the CDN. Does this guarantee CDN → backend uses TLS with server verification?

**Hint:** No. Each TLS hop requires its own policy and certificate validation.

### Question 4

Can a proxy read HTTPS requests to run WAF rules in pure TLS passthrough mode?

**Hint:** Normally it lacks plaintext HTTP visibility unless TLS is terminated/decrypted at an appropriate point.

### Question 5

Are SNI and Host/:authority identical, and do they prove tenant authorization?

**Hint:** SNI selects TLS context while Host/:authority identifies HTTP authority; route/tenant mapping and user identity must still be verified.

### Question 6

Why must you still audit public origin IPv4 and IPv6 addresses after adding a CDN?

**Hint:** If the origin remains open, callers can bypass the CDN's WAF and rate limits.

### Question 7

When using a gateway-issued `X-Verified-User` header, what are the two most important conditions for the backend to trust it?

**Hint:** The gateway must verify identity and strip client-supplied headers; the backend must accept requests only from authenticated/network-restricted gateway sources.

### Question 8

Why doesn't a TCP/HTTP 200 health check prove the backend can safely handle sensitive traffic?

**Hint:** Health checks do not automatically verify identity enforcement, patching, tenant boundaries, or service authorization.

### Question 9

An API returns private per-account data. What must shared proxy caching carefully address?

**Hint:** Cache keys and policies prohibiting caching of personal/token-bearing responses so one user/tenant's response is never served to another.

### Question 10

Why doesn't a client receiving HTTP 403 prove the proxy blocked the request before the backend?

**Hint:** The 403 could have originated from the backend or WAF; verify logs/traces at the exact enforcement point.

### Question 11

What extra risk does HTTP/2 or HTTP/3 to HTTP/1.1 translation at a proxy introduce?

**Hint:** Discrepancies in header parsing, request framing, or routing; test consistency and reject ambiguous input.

### Question 12

After an admin's privileges are revoked in the IdP, an existing WebSocket remains active. Which layers need review?

**Hint:** Session expiration, reauthorization, per-message AuthZ, tokens, and controlled connection termination.

### Design Exercise

An enterprise deploys **CDN/WAF → cloud load balancer → Kubernetes ingress → API service**, serving two tenants plus a separate **Admin Dashboard**. Complete the following:

1. Draw the trust-zone diagram and mark **every TLS termination** and where backend certificates are verified.
2. List **which components may emit X-Forwarded-For, Forwarded, and user identity headers**; describe how untrusted inputs are stripped.
3. Define the host allowlist, unknown Host policy, default backend, and path/method routing.
4. Design a **source → destination → port → permission** matrix blocking direct Internet access to backends, including IPv6.
5. Specify gateway authentication for the Admin Dashboard and per-tenant application authorization.
6. Propose a caching policy ensuring Tenant A data can never be served to Tenant B.
7. Propose rate limiting based on verified identity/client context, protecting login without falsely blocking NAT/CGNAT users.
8. Design at least **eight positive/negative tests**, covering spoofed forwarding headers, wrong backend certificates, direct origin access, malformed requests, WebSockets, and failover.
9. Design log correlation across CDN/LB/ingress/backend with request ID, verified client IP, policy version, and route.
10. Write a remediation runbook for when the SOC detects direct backend access bypassing the CDN.

**Passing criteria:** every ingress path has an approved policy, metadata is trusted strictly by provenance, backends enforce independent authorization, and outcomes are verified across both **allowed flows** and **denied flows**.

## 29. Key Takeaways

- **A reverse proxy is a trust boundary** when it validates, normalizes, and restricts client data before forwarding to backends; load balancing alone does not provide security.
- **Client IP and forwarding headers must follow a trusted proxy chain**—never trust `X-Forwarded-For`, `X-Real-IP`, `Forwarded`, or identity headers supplied directly by Internet clients.
- **TLS termination creates separate trust hops**; a proxy acting as TLS client to backends must verify CA, SAN, SNI, and service identity per policy.
- **Host/:authority, URL/path, method, and HTTP framing are untrusted inputs**; enforce consistent parsing across WAF/proxy/backend, rejecting ambiguous requests and unknown Hosts.
- **Gateway authentication does not replace application authorization**, especially for user, tenant, and record-level permissions.
- **Caching, rate limiting, retries, WebSocket, gRPC, HTTP/2/3, and failover** can all create boundary bypasses if designed inconsistently.
- **CDN/WAF cannot protect directly reachable backends**; audit public origins, IPv4/IPv6, firewalls, mTLS, cloud exposure, and management paths.
- **Logs must separate peer IP, verified client IP, identity, route, config version, and enforcement outcome**, while protecting secrets and privacy.
- **Validate with authorized positive and negative lab tests**, proving valid requests reach the right backend and policy violations are blocked at the right layer.
- **Defense in depth remains essential:** reverse proxies work alongside segmentation, TLS, IAM, firewalls, IDS/IPS, DNS, VPNs, cloud policies, and application monitoring.
