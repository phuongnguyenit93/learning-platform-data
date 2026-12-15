# Protecting REST APIs at the Network Boundary: Designing Control Points Between the Network and Services

The **network boundary** is where traffic traverses between zones with different trust levels or access permissions—for example, Internet → public edge, partner → B2B API, VPN → internal network, Kubernetes namespace → backend services, or one VPC/VNet → another VPC/VNet. **Protecting REST APIs at the network boundary** means designing and verifying controls at these points so that **only valid, classified, and authorized traffic reaches the right API**, while limiting exploitation, abuse, overload, and lateral movement.

REST APIs typically serve HTTP/HTTPS with resource-oriented endpoints, such as `GET /v1/orders` or `POST /v1/payments`. Unlike browser-only web pages, API clients can be **mobile apps, backend services, IoT devices, partners, or browsers**, so CORS, session cookies, or a WAF alone cannot be treated as complete protection.

Within the **API and network service security** chapter of the **SECURITY_NETWORK_SECURITY** module, API protection requires combining **segmentation, firewalls/ACLs, VPNs, DNS, TLS/mTLS, WAF, API gateways, DDoS protection, IDS/IPS, identity, and cloud security**. The key point: **the network boundary is a necessary enforcement layer, but it does not replace object-level authorization and business logic inside the application**. A request that passes TLS and the WAF can still be unauthorized if the API fails to check whether the caller is permitted to view that specific object.

This lesson builds a reference architecture, threat model, illustrative configurations, defensive testing, and operational procedures. Domain names ending in **.example**, private IPs, and figures in the examples are for educational purposes only; active commands must only be used in environments you administer or are authorized to test.

## 1. Learning Objectives

Upon completing this lesson, learners can:

1. Identify the **trust boundaries** that a REST API request traverses and determine appropriate enforcement points.
2. Distinguish the roles of **network firewall, DDoS protection, reverse proxy, WAF, API gateway, identity provider, service mesh, and application**.
3. Design **TLS/mTLS and endpoint authentication** per hop, without assuming HTTPS at the edge implies end-to-end encryption.
4. Apply authentication/token verification at the edge while preserving **object-level and function-level authorization** in the backend.
5. Control routes, HTTP methods, request size, `Content-Type`, headers, schema, timeouts, and anomalous input forms.
6. Defend against **request floods, bot abuse, credential abuse, and resource exhaustion** using rate limits, quotas, and backpressure.
7. Recognize risks from **spoofed client IPs, forwarded headers, origin bypass, SSRF, CORS/CSRF, and shadow API endpoints**.
8. Design policies for REST APIs running in cloud/Kubernetes with ingress/egress, identity, and segmentation.
9. Create a matrix of **positive/negative tests** for allow/deny, identity, object ownership, and permitted load.
10. Read telemetry to investigate incidents without exposing tokens, personal data, or business secrets.

## 2. What Is a Network Boundary in a REST API System?

A network boundary is defined by **trust level and access policy**, not merely by a physical firewall. A request may cross multiple boundaries:

~~~mermaid
flowchart LR
    C[Internet / Partner Client] --> E[DDoS protection / CDN]
    E --> W[WAF / Edge reverse proxy]
    W --> G[API Gateway]
    G --> S[Service firewall / mesh]
    S --> A[REST API]
    A --> D[(Database / Internal Services)]
    I[Identity Provider] -.Issuer, keys, introspection.-> G
    G -.Verified Auth context.-> A
    W -.Security logs.-> SOC[SIEM / SOC]
    G -.API audit/metrics.-> SOC
    A -.Object authorization logs.-> SOC
~~~

Not every architecture has all of these blocks. One API gateway product may integrate WAF, rate limiting, routing, and authentication; a CDN may include a DDoS protection layer. **Actual capabilities depend on the service, version, and configuration**. Multiple layers are only useful when they address **different threats or reduce blast radius**, rather than overlapping without clear ownership.

### 2.1. Boundaries by Location

| Boundary | Example | Security Question |
|---|---|---|
| **Internet → public edge** | External client reaching CDN/WAF | Who can connect, and can it be flooded or origin-bypassed? |
| **Edge → origin** | CDN connecting to a private API gateway | Does the origin accept traffic only from approved edges? Is origin TLS verified properly? |
| **Gateway → application** | Request routed into a service | Is the identity context trustworthy, and which routes are allowed? |
| **Application → data/service** | API calling a DB or another backend | Are egress, service identity, and least privilege controlled? |
| **Partner → B2B API** | Another enterprise consuming the API | Partner identity, quota, IP range, and per-tenant permissions? |
| **VPN → internal API** | Remote staff calling an admin API | Are role, MFA, device posture, jump host, or per-app policy required? |
| **Pod → Pod / VPC → VPC** | East–west service traffic | Are NetworkPolicy/SG/mTLS in place and lateral movement blocked? |

**"Internal" does not automatically mean trustworthy.** Compromised workstations, containers, services, or accounts can send malicious requests from routed zones. Policies should bind to **identity, application, data, and access purpose**, rather than trusting every IP in private ranges.

### 2.2. Distinguishing Connection Controls from Data Controls

- **L3/L4 controls:** source/destination addresses, ports, protocols, zones, routes, stateful connections.
- **L7 controls:** HTTP methods, paths, headers, payloads, tokens, schemas, API consumers, quotas, status codes.
- **Business controls:** order/account ownership, tenant roles, permitted functions, business conditions.

A network firewall can allow TCP/443, but it **cannot decide whether a user has permission to `GET /v1/orders/42`** unless it has full application context and the corresponding policy.

## 3. Know Which API You Are Protecting: API Inventory

Before writing WAF or gateway rules, you must know the actual **API surface**. Many risks arise from legacy endpoints, publicly exposed staging environments, gateway routes still pointing to retired services, or unlisted cloud ingresses.

### 3.1. Minimum Inventory Record

| Field | Example | Value |
|---|---|---|
| API ID / Owner | orders-api / orders-team | Establishes accountability |
| Environment | production / staging | Prevents cross-environment access mistakes |
| Hostname/route | api.corp.example /v1/orders | Routing and policy |
| Exposure | public, partner, VPN-only, internal | Selects the trust boundary |
| Authentication | OAuth access token, mTLS, workload identity | Avoids applying the wrong profile |
| Authorization | user, tenant, scope, object owner | Who can call what |
| HTTP methods | GET, POST, PATCH, DELETE... | Deny out-of-contract methods |
| Data classification | public, internal, sensitive | Restricts logging, rates, responses |
| Upstream service | app namespace, deployment, port | Segmentation and ownership |
| API contract | OpenAPI version, schema ref | Request/response validation |
| Rate/budget | limit per consumer & workload | Prevents resource exhaustion |
| Controls | WAF, API gateway, DDoS, SG/NetworkPolicy | Knows where enforcement lives |
| Lifecycle | active, deprecated, retired | Prevents shadow APIs |
| Telemetry | gateway + app audit + metrics | Investigation capability |

**One hostname does not necessarily equal one API**: an API gateway can route to multiple services by prefix; one service can have multiple versions/hosts; one IP can represent a load balancer or CDN.

### 3.2. Shadow APIs and Stale Routes

A **shadow API** is an API/endpoint that exists outside intended governance. Common causes include:
- A developer temporarily opens an ingress and forgets to close it.
- Staging/demo shares the same hostname or gateway as production.
- `/v0`, `/internal`, `/debug`, or `/admin` paths remain published.
- An API gateway route still points to an old backend.
- A service has a public IP outside the CDN/WAF.
- A service ships a new endpoint without updating OpenAPI/inventory.

First reconcile the **service catalog, OpenAPI contracts, gateway configs, load balancers, cloud inventory, Kubernetes ingresses, and DNS**. There is no need to scan the Internet indiscriminately when governance data and scope are already well-defined.

## 4. Threat Model of a REST API at the Network Boundary

A useful threat model identifies **assets, actors, control points, paths, adversary capabilities, and impacts**.

### 4.1. Example: Orders API System

Assumptions:
- Users sign in via a mobile app and obtain an access token.
- Partners are issued client credentials to synchronize orders.
- The REST API is public behind a CDN/WAF/gateway.
- The Orders service needs access to a database and a notification service.
- Admin APIs are usable only from a VPN/admin group.

Assets: orders, account information, tokens, payment data, order status, backend credentials, and service availability.

Adversaries/failure sources:
- Internet clients sending malformed or excessive requests.
- Legitimate users attempting to access another user's/tenant's objects.
- Partners with leaked keys or sending requests beyond quota.
- Compromised internal workloads attempting to call admin APIs.
- Misconfigured proxies/gateways exposing the origin or trusting spoofed headers.
- Applications allowing arbitrary URL calls, causing **SSRF**.
- DDoS traffic exhausting connections/CPU/backend pools.
- Deployment config drift opening unapproved endpoints.

### 4.2. Distinguishing Types of Controls

| Risk | How Can the Network Boundary Reduce It? | What the Backend Must Still Do |
|---|---|---|
| Scans/invalid traffic | ACLs, WAF, route allowlist, request size limit | Avoid exposing debug/unnecessary APIs |
| Missing/invalid token | API gateway verifies issuer/audience/expiry | Object/action authorization |
| Excessive requests | Rate limits/quotas/bot policies, queues/bulkheads | Limit DB work, transaction cost |
| Injection payloads | WAF and schema input validation assist | Parameterized queries, output encoding, semantic validation |
| BOLA/IDOR | Edge authenticates user/tenant context | Check access rights on **each object** |
| SSRF | Egress proxy/network policy/destination allowlist | Do not let users control arbitrary URLs; handle redirects/DNS |
| Origin bypass | Origin firewall/private networking/edge→origin mTLS | Do not trust every request just for having the right header |
| Data leakage | TLS, response headers, logging controls | Data minimization, field-level authorization |
| Service-to-service abuse | Segmentation, mTLS, egress ACLs | Workload authentication and internal RBAC/ABAC |
| API DoS | Edge DDoS, connection limiting, caching | Backpressure, concurrency limits, and timeouts |

**Having a WAF "enabled" does not prove all OWASP API risks are mitigated.** Business logic flaws such as unauthorized object access require the backend to know **who owns what**, which the edge does not always have.

## 5. Multi-Layer Defense Architecture

It can be organized into five layers:

1. **Reachability:** DNS/routing/firewalls ensure only approved edges have a path to the origin.
2. **Transport:** TLS and certificate verification protect each hop appropriately, with mTLS where suitable.
3. **Request gate:** gateway/WAF restricts HTTP methods/routes, authentication, quotas, and malformed requests.
4. **Service authorization:** application checks role, tenant, object ownership, data, and operations.
5. **Operations:** logs, metrics, alerts, incident response, config drift, secret rotation, and SLOs.

~~~mermaid
flowchart TD
    PUB[Public client] -->|HTTPS| EDGE[CDN + DDoS]
    EDGE --> WAF[WAF: managed + custom rules]
    WAF --> GW[API gateway: route/auth/quota]
    GW -->|mTLS or verified TLS| APP[REST application]
    APP --> AUTHZ[Object + function authorization]
    AUTHZ --> DATA[(Database)]
    GW -.Rate/error/audit events.-> SOC[SIEM / Observability]
    APP -.Identity/tenant/business audit.-> SOC
    CTRL[Policy as code + approval] -.Controls.-> WAF
    CTRL -.Controls.-> GW
~~~

In a small deployment, a single reverse proxy in front of the application may serve as the L7 control point. In large organizations, multiple components handle different functions. Regardless of form, there must be an **owner for each policy and tests proving the real traffic path**.

## 6. Protecting TLS at the Edge and En Route to the Backend

**TLS** reduces the risk of eavesdropping/tampering on the protected hop and helps clients authenticate the server by certificate. However, many architectures terminate TLS at the CDN, WAF, or load balancer.

### 6.1. Two or More Independent TLS Sessions

~~~text
Client --TLS A--> CDN/WAF --TLS B--> API Gateway --TLS C/mTLS--> Backend API
                   ^                       ^                     ^
                Decrypt A               Decrypt B              Decrypt C
~~~

Each hop has its own **certificate trust, hostname verification, TLS versions, cipher policy, and key management**. You must verify:
- Does the edge properly verify the origin's HTTPS certificate name?
- Does the gateway receive traffic from the edge over a private network or mTLS?
- Does the backend have its own certificate and identity?
- Is there a direct path to the origin bypassing the WAF?
- Do API logs contain overly sensitive headers or access tokens?
- Does certificate renewal/rotation cause downtime?

**HTTPS in the browser does not automatically prove end-to-end TLS to the database.** After termination, data may be processed in plaintext at authorized points, so appropriate data-read minimization and auditing are required.

### 6.2. TLS Policy

For modern deployments:
- Prefer TLS 1.3; use TLS 1.2 with a strong profile if compatibility is required.
- Use cipher suites and key exchange groups approved by the organization.
- Verify the certificate chain, hostname/SAN, and certificate validity.
- Do not re-enable legacy versions/ciphers just to let one legacy client work without a risk assessment.
- With mTLS, verify client/workload identity **and** enforce authorization after TLS.
- Manage private keys, session ticket keys, and rotation through an appropriately permissioned system.
- Check HTTP/2 and HTTP/3/QUIC if supported by the edge, as transport paths differ.

**mTLS proves both ends possess an accepted credential; it does not mean every user request inside is permitted.** The backend still needs to validate token contents and business permissions.

## 7. Authentication at the Gateway and Authorization in the Application

Two questions must not be conflated:

- **Authentication (AuthN):** Who is the caller/actor, and what is the proof?
- **Authorization (AuthZ):** Which **functions, resources, and objects** is this actor allowed to invoke?

### 7.1. OAuth 2.0 and Access Tokens

An API design may use access tokens issued by an Authorization Server/IdP. The gateway or resource server validates the token according to its **format and trust contract**.

**Not all OAuth access tokens are JWTs**. Tokens may be opaque and require introspection or an IdP-supported verification mechanism. If the access token is a signed JWT, validation typically checks:

| Check | Why It Is Needed |
|---|---|
| Signature with allowed key and algorithm | Prevents using tampered or forged tokens |
| **Issuer (iss)** | Accepts only authorized IdPs |
| **Audience (aud)** | Token must be intended for this API, not another service |
| **Expiry (exp)** and not-before (nbf) when present | Rejects out-of-window tokens |
| Token type/scope/permission | Prevents confusing an ID token or other type for an access token |
| Key ID/JWKS rotation | Locates the right key with proper trust policy and caching |
| Tenant/client identity | Maps the token to the correct permission domain |
| Revocation/session policy | Handles revoked tokens, logouts, or disabled accounts |

**Do not use an OpenID Connect ID token in place of an access token** unless the protocol/API is explicitly designed for it. An ID token provides user session authentication info to the client; the resource server must accept only the designated credential type.

### 7.2. Token Validation Does Not Equal Authorization

For example, `GET /v1/orders/42` with user Alice's token:
- The gateway verifies the token was issued by a valid IdP for the Orders API.
- The gateway allows route `GET /v1/orders/{id}` with scope `orders:read`.
- The backend checks **whether Order 42 belongs to Alice or a tenant Alice is authorized to access**.

If only the scope is checked without checking ownership, the application may suffer from **Broken Object Level Authorization (BOLA/IDOR)**. Changing an order ID should not allow a user to view someone else's order.

### 7.3. Function-Level Authorization

An endpoint like `POST /v1/admin/refunds` or `DELETE /v1/users/{id}` requires specialized functional permissions. A valid token may only be sufficient to read data, not to issue refunds or delete users.

**Deny by default** for routes/methods outside the approved list. The gateway may block calls to admin paths from the Internet, but the backend must still check roles/permissions because internal paths or edge configurations can change.

### 7.4. Client Credentials and Machine-to-Machine

Partners or workloads using OAuth client credentials receive tokens representing an **application/client**, not an interactive user. Policy must restrict:
- Client ID and tenant/partner.
- Scopes and permitted methods.
- Target API audience.
- Quotas, rate limits, and data egress.
- Token lifetime, credential rotation, and revocation.
- Each resource/tenant the client is allowed to act upon.

**Do not store client secrets in mobile apps or browser public clients** as long-lived confidential credentials, since those environments cannot guarantee secret confidentiality.

### 7.5. Sender-Constrained Tokens

Some sensitive systems use **mTLS-bound access tokens** or **DPoP** to bind token usage to proof of key possession. This can reduce the replay risk of stolen bearer tokens under appropriate conditions, but still requires the gateway/resource server to enforce the binding properly and protect keys. Do not assume every signed JWT is a sender-constrained token.

## 8. Route and HTTP Method Policies at the Boundary

The API Gateway should know which routes are public, which are partner/VPN-only, and which are internal-only.

### 8.1. Example Matrix

| Route | Method | Consumer | Boundary Policy | Backend Policy |
|---|---|---|---|---|
| `/health/live` | GET | Load balancer/monitor | Approved monitor sources only if not public | Do not expose configs/secrets |
| `/v1/products` | GET | Public | Rate/cache, request size, bot policy | Public data only |
| `/v1/orders` | POST | Authenticated user | Valid token, body size, quota | Validate user, input, transaction |
| `/v1/orders/{id}` | GET | Authorized user or service | Token + `orders:read` | Check object owner/tenant |
| `/v1/partner/reconcile` | POST | B2B partner | mTLS/token + dedicated quota | Per-partner permissions and data |
| `/v1/admin/config` | PATCH | Admin over managed channel | Not public; VPN/ZTNA + MFA/role | Check permission and audit changes |
| `/internal/debug` | Any | None | Deny at public boundary | Do not enable in production |

**A route named `/internal` does not automatically become private.** Privacy is determined by network path, service identity, and enforcement—not by prefix name.

### 8.2. Denying Out-of-Contract Methods

If an API only supports GET/POST, the gateway can reject unused methods. However, note:
- **HEAD** may be supported by the application/framework with GET semantics.
- **OPTIONS** may serve CORS preflight when browser clients exist.
- Method override via header/query must be controlled if supported by the framework.
- Custom methods may be valid for specific APIs and must be in the contract.
- Reverse proxies/backends may interpret requests differently if parsing is inconsistent.

**Do not strip OPTIONS indiscriminately** if browser clients genuinely require CORS preflight. At the same time, ensure OPTIONS does not provide an unauthenticated path to invoke business logic.

### 8.3. Versioning and Legacy Endpoints

API v1 and v2 may coexist. You must have:
- An owner and deprecation schedule.
- Accurate public/internal route lists.
- Consistent auth and WAF policies.
- Metrics proving whether clients still use the old version.
- A plan to block/remove routes after the end-of-support date.

**Do not delete v1 immediately when v2 deploys successfully**, nor keep a legacy route indefinitely just out of fear of impacting unknown clients.

## 9. HTTP Normalization and Request Limits

A key boundary risk is **the edge and backend interpreting a request differently**. An HTTP request has a path, method, headers, framing, and body. If the proxy, WAF, and app parse/normalize inconsistently, some L7 controls can be bypassed.

### 9.1. Inspection Categories

| Input | Policy to Consider | Potential Errors |
|---|---|---|
| URL path and percent-encoding | Normalize and match routes with a single consistent interpretation | WAF matches a different path than the backend |
| HTTP method | Per-route allowlist, handling HEAD/OPTIONS | Out-of-contract method reaches backend |
| Host/authority/SNI | Verify valid host and route to approved hosts | Request routed to wrong virtual host |
| Headers | Size/count limits, valid characters, strip untrusted headers | Parser ambiguity, identity spoofing |
| Content-Type | JSON or published media types | Backend parses with wrong format |
| Content-Length/framing | One consistent parser per hop | Request desynchronization/smuggling |
| Body size | Limits per route and business need | Memory/CPU exhaustion |
| JSON nesting/arrays | Depth/collection limits | Excessive parsing cost |
| Query parameters | Type, length, count, encoding | Query amplification |
| Timeout/deadline | Connection and upstream request limits | Slow clients holding resources |
| Compression | Size limits after decompression | Decompression/resource abuse |

### 9.2. Do Not Rely Only on WAF Regex Filtering

A WAF can block certain input patterns, but values such as `order_id`, `tenant_id`, `discount_code`, and business state must be validated **by schema and semantics** in the application. The backend must use parameterized queries and safe APIs; the network boundary does not replace secure database querying.

### 9.3. Request Smuggling and Parser Discrepancies

**HTTP request smuggling/desynchronization** can arise when hops disagree on request boundaries, especially in certain HTTP/1.1 framing combinations, HTTP/2↔HTTP/1.1 downgrades, and proxy/backend implementations. Core defenses:
- Use patched versions of reverse proxies/gateways and HTTP stacks.
- Reject invalid/ambiguous request framing.
- Configure hops consistently for header and message length handling.
- Minimize unnecessary protocol conversions.
- Use dedicated testing **with authorization in a lab** and verify vendor patches.
- Monitor for parse errors, unusual 400/502 spikes, and backend request mismatches.

Do not write custom string-based filters and claim to have eliminated all request smuggling. This is a **multi-component protocol interaction problem**.

## 10. Trust Boundaries for Client IP and Proxy Headers

**X-Forwarded-For, Forwarded, X-Real-IP, X-Forwarded-Proto**, and similar headers may be sent by reverse proxies to pass original client info to the backend. However, these are **HTTP headers**, and Internet clients can send values with the same names.

### 10.1. Source Spoofing in Logs or Policies

If an API uses the first `X-Forwarded-For` value supplied by a request to enforce an IP allowlist or rate limit, a caller can make the system **trust a spoofed IP** if the gateway does not properly verify or overwrite the header.

~~~mermaid
flowchart LR
    CLIENT[Internet Client] -->|TCP to edge| EDGE[Trusted edge proxy]
    EDGE -->|Edge-determined client identity header| GW[API Gateway]
    GW --> APP[Backend]
    CLIENT -.Untrusted self-asserted header.-> EDGE
    EDGE -.Restrict upstream via network ACL/mTLS.-> APP
~~~

### 10.2. Designing a Proxy Trust Chain

1. Define the **list of trusted proxies/hops** by network, mTLS, or identity.
2. Trust forwarded metadata only when the request comes from an **approved proxy**.
3. At the first ingress, **strip or regenerate** identity headers that clients can self-assert.
4. Configure trusted proxy count/CIDRs per product; avoid trusting the entire Internet.
5. Use the **verified network peer IP** and controlled proxy chain to select the client IP.
6. Log the ingress peer, normalized client IP, and proxy chain together for policy-compliant investigations.
7. Check direct paths to the origin: if any exist, clients can bypass proxy logic.

**An IP address is not a user identity.** NAT/CGNAT, proxies, and VPNs can cause many users to share the same IP, while a user's IP can change while roaming.

### 10.3. Identity Headers from the Gateway

Some gateways pass user/role in internal headers after authentication. The backend should trust those headers only when:
- External clients have no direct path to the backend.
- The gateway strips client-supplied header data.
- The gateway→backend channel is restricted by identity/mTLS/ACL.
- An appropriate context verification format/protocol and auditing exist.
- The backend continues to verify object and business permissions.

Never take a client-supplied **`X-User-Role: admin`** header as proof of authorization.

## 11. WAF: Capabilities and Limitations for REST APIs

A **Web Application Firewall (WAF)** inspects HTTP traffic and applies application-layer rules/detections. For REST APIs, a WAF can assist with:
- Blocking malformed request patterns and some common injection types.
- Restricting known methods/paths/content types.
- Detecting automated traffic and some bot signals.
- Classifying risky sources by reputation/geo where compliant.
- Applying challenges/rate policies in appropriate cases.
- Generating useful logs for SOC/incident response.

### 11.1. A WAF Does Not Replace Authentication and Object Authorization

A WAF does not inherently know whether user Alice is authorized to read Order 42 without business mapping. Nor does it validate JWTs automatically unless the product/policy is configured for that task.

**WAF managed rules have false positives and false negatives.** A valid JSON request may contain strings resembling SQL/HTML patterns; a business-logic abuse request may contain no suspicious strings at all.

### 11.2. Rollout Policy

A sound defensive workflow:
1. Enable **log/monitor mode** when evaluating new rules per product conditions.
2. Measure impact on real clients, especially mobile/partners.
3. Identify rules/paths/consumers causing false positives.
4. Create **narrow** exceptions scoped by endpoint, field, rule, and expiration rather than disabling the whole WAF.
5. Switch to enforce mode during a change window/canary.
6. Monitor denied legitimate requests and security alerts.
7. Review exceptions/managed rules when the API or vendor rules update.

**Relying solely on `WAF action=block` is not enough to confirm an attack was completely prevented.** The origin might still be public on another address, or requests might arrive from an internal network bypassing the WAF.

## 12. Rate Limiting, Quotas, and Consumer Fairness

An API can be overwhelmed by **well-formed requests that are too frequent or too resource-intensive**. Rate limiting restricts ingestion speed over a dimension; **quotas** limit total usage over a time period; **concurrency limits** cap the number of in-flight tasks.

### 12.1. Choosing the Right Limit Key

| Key | Benefit | Limitation |
|---|---|---|
| Source IP | Simple before authentication | NAT/CGNAT shares IPs, dynamic IPs, proxy spoofing if misconfigured |
| Authenticated user ID | Fair per user | Requires verifying the token first |
| Client ID/partner ID | Quota per B2B contract | One client may represent many users |
| Tenant ID | Protects capacity per tenant | Large tenants need dedicated allocations |
| Route/method | Caps expensive endpoints | Must account for cost variance by parameters |
| Device/session ID | Helps curb per-device abuse | Identifiers can be rotated or spoofed |
| API key | Easy consumer quota accounting | API key is a secret and can be leaked/shared |
| Global concurrency | Protects backend pools | Does not ensure per-client fairness on its own |

**Do not use IP as the sole rate-limit key** in all cases. An enterprise or carrier IP can represent hundreds of legitimate users.

### 12.2. Token Bucket, Sliding Window, and Quotas

Common algorithms:
- **Token bucket:** allows bounded bursts, then refills at a steady rate.
- **Fixed window:** simple to implement, but can allow bursts at window boundaries.
- **Sliding window:** reduces boundary effects; requires considering memory/distribution.
- **Leaky bucket/queue:** smooths traffic/work at a steady rate.
- **Concurrency semaphore:** limits simultaneous in-flight requests.
- **Daily/monthly quota:** limits long-term consumption.

No single algorithm fits every endpoint. **`GET /v1/products`** may cache well, whereas **`POST /v1/reports`** triggers heavy DB queries and needs a different cost/concurrency policy.

### 12.3. Client Responses and Experience

When exceeding a rate limit, REST APIs typically return **`429 Too Many Requests`**, optionally with **`Retry-After`** or limit metadata if supported and allowed by policy. Clients should:
- Respect `Retry-After` when present.
- Use exponential backoff with jitter for retryable errors.
- Avoid infinite retries.
- Be cautious with **non-idempotent** operations like creating payments/orders.
- Use idempotency keys as designed if supported by the API to avoid duplicate transactions.

**A 429 is a rate/quota signal, not proof of an attacker.** A legitimate consumer can also exceed limits due to a bug or traffic spike.

### 12.4. Distributed Limits and Accuracy

When an API gateway has multiple instances/regions, local counters do not automatically yield an accurate global quota. You must decide on:
- A shared store or distributed limiter with appropriate consistency.
- Behavior when the limiter store loses connectivity (conditional fail-open/fail-closed).
- Limits at both edge and backend to avoid a single point of protection.
- Key cardinality, memory, hot tenants, and preventing exhaustion of limiter resources.
- HA and failover scenarios when a region goes down.

Do not let the rate limiter become a **single point of failure** that brings down the entire API.

## 13. Preventing Application-Layer DoS/DDoS at the Boundary

Even a small HTTP request can consume large resources: unbounded searches, report aggregations, file exports, multi-table joins, or calls to external services. Therefore, L7 defense is not just counting requests per second.

### 13.1. Resources to Protect

- Connections and TLS handshakes.
- Worker threads/event loops, CPU, and memory.
- DB connection pools, query times, and locks.
- Cache capacity and cache miss rates.
- Queues/brokers, external API quotas, and storage I/O.
- File upload counts or decompressed bytes.
- Downstream dependencies such as payment/notification services.

### 13.2. Defense in Depth for DoS

~~~mermaid
flowchart TD
    IN[Client requests] --> DDOS[Upstream DDoS/L3-L4 filtering]
    DDOS --> WAF[WAF/bot & route policy]
    WAF --> RATE[Rate/quota/concurrency limit]
    RATE --> GW[Gateway timeouts, payload bounds]
    GW --> APP[Application budgets/backpressure]
    APP --> DB[(DB pool, query cost limits)]
    APP -.SLO/error/queue metrics.-> OBS[Monitoring]
~~~

Multiple layers serve **different goals**:
- Upstream mitigates volumetric traffic before links saturate.
- Edge reduces invalid HTTP traffic.
- Gateway enforces consumer quotas/fairness.
- Backend caps actual work cost, queues, retries, and timeouts.
- Network/firewall maintains reachability policy, preventing direct calls to the origin.

### 13.3. Circuit Breakers, Retries, and Bulkheads

- **Timeout/deadline:** prevents requests from hanging indefinitely.
- **Circuit breaker:** reduces continued calls to a failing dependency.
- **Bulkhead:** isolates resources across request groups/tenants.
- **Backpressure:** rejects/throttles when the backend nears overload.
- **Queue bounds:** prevents unbounded queue growth.
- **Retry budget:** prevents multiple layers from retrying simultaneously and amplifying load.

All of these must be measured on the real system. Too low a timeout can drop legitimate requests; too high a timeout can exhaust worker pools.

### 13.4. HTTP Status Codes Under Overload

- **413 Payload Too Large:** body exceeds the enforced limit.
- **429 Too Many Requests:** consumer/route limit exceeded.
- **503 Service Unavailable:** backend/gateway temporarily unavailable, possibly due to overload or maintenance.
- **504 Gateway Timeout:** gateway did not receive an upstream response in time.
- **408 Request Timeout:** some cases where the client request did not complete within the time limit.

**Do not use status codes in place of investigation.** A 503 may stem from a bad deployment or DB outage rather than a DDoS attack; logs, latency, and resource metrics determine the cause.

## 14. Bot Abuse, Credential Stuffing, and Sensitive APIs

Endpoints such as login, password reset, OTP, token issuance, voucher redemption, and search can be abused even when requests are validly formatted.

### 14.1. Protecting Login/Credential Endpoints

- Rate limit by **account/user and normalized source**, not solely by IP.
- Block or throttle based on anomaly/velocity and risk signals.
- MFA appropriate to the use case.
- Responses should not disclose account existence beyond what policy permits.
- Control reset/OTP resends and email/SMS sending costs.
- Bound lockouts so attackers cannot lock out large numbers of legitimate accounts.
- Monitor login failure/success ratios, token issuance, and unusual client patterns.
- Ensure credentials are never written to access logs.

### 14.2. Bot Challenges Are Not for Every API

Browser challenges can break machine-to-machine API clients or mobile apps. For partner APIs, client identity, mTLS/sender-constrained tokens, quotas, and business policies are far more appropriate than placing a CAPTCHA on every request.

### 14.3. Enumeration and Data Scraping

Public REST APIs can be queried repeatedly to extract data. Combine:
- Object-level authorization and field-level access.
- Pagination limits and query cost budgets.
- Consumer quotas and anomaly detection.
- Clear cache policies and public/private data separation.
- Data minimization: do not return excessive fields just because the API schema includes them.
- Auditing and limits on export/bulk endpoints.

**Defending against scraping does not mean blocking every crawler**: define public data, usage rights, and product policy before applying rules.

## 15. CORS and CSRF: Protecting at the Right Client Layer

**CORS (Cross-Origin Resource Sharing)** is a **browser-enforced** policy that determines whether JavaScript from another origin can read a response. CORS **is not a firewall** and does not stop `curl`, backend services, or mobile clients from sending requests.

### 15.1. Common CORS Mistakes

- Allowing all origins for sensitive APIs without evaluating the data.
- Reflecting arbitrary `Origin` headers with credentials enabled.
- Misconfiguring `Access-Control-Allow-Credentials` with a wildcard origin.
- Exposing cookie-protected APIs cross-origin without proper CSRF controls.
- Testing only from a browser and assuming the API cannot be called by other clients.

**A leaked token** can still be used by non-browser clients depending on design; CORS does not replace authentication.

### 15.2. CSRF When Using Cookies/Sessions

If an API relies on **cookies automatically sent by the browser**, state-changing operations may need CSRF defenses such as tokens, `SameSite` cookies, and appropriate `Origin`/`Referer` checks. When using bearer tokens explicitly attached by the client in the `Authorization` header, the CSRF model differs, though you must still defend against **XSS/token theft** and other browser credential paths.

Evaluate CORS/CSRF based on **how clients actually send credentials**, rather than applying one rigid template to every REST API.

## 16. SSRF and Controlling Egress from APIs

**Server-Side Request Forgery (SSRF)** occurs when an API causes the server to make a request to a destination that an attacker can influence beyond intended permissions—for example, URL import features, webhooks, image fetchers, or document converters.

**The network boundary is not only ingress.** At the API/backend, an **egress boundary** is also required to prevent services from reaching metadata services, management networks, DBs, or out-of-scope endpoints.

### 16.1. Secure Egress Architecture

~~~mermaid
flowchart LR
    API[REST API] --> EGRESS[Egress policy / proxy]
    EGRESS --> ALLOW[Approved partner endpoint]
    EGRESS -.Deny.-> META[Cloud metadata / control-plane]
    EGRESS -.Deny.-> MGMT[Management / internal sensitive subnets]
    EGRESS -.Deny.-> OTHER[Unapproved destinations]
    EGRESS -.Logs.-> SOC[SIEM]
~~~

### 16.2. Combined Measures

1. Do not let client requests specify arbitrary URLs when unnecessary.
2. Select destinations via an **application allowlist** or managed partner IDs.
3. Restrict allowed schemes/protocols, ports, redirects, and URL forms.
4. Check DNS resolution and **DNS rebinding** risks in the connection flow.
5. Block private/link-local/metadata endpoints by policy, especially in the cloud.
6. Apply **network egress ACLs, Kubernetes NetworkPolicy, security groups, and proxies** along the actual path.
7. Use least-privilege IAM to avoid overly broad metadata credentials.
8. Limit timeouts, response sizes, redirect counts, and content-fetching costs.
9. Audit outbound requests and alert on destinations deviating from baseline.

**Checking URL strings for keywords alone is insufficient against SSRF.** DNS can change, redirects alter destinations, IP formats have multiple representations, and networks have multiple paths. Validate the actual connected destination and enforce independent egress policies.

## 17. Protecting the Origin: Prevent Direct Calls Bypassing WAF/Gateway

A common mistake: an API is public via a CDN with WAF, yet the origin load balancer still has a public IP and accepts direct connections from the Internet.

### 17.1. Layers Against Origin Bypass

- Place the origin in a **private subnet** when architecture permits.
- Firewall/security groups allow connections only from approved **CDNs/edges/gateways**, updating IP ranges via provider mechanisms.
- **mTLS** or caller identity verification on the edge→origin link where appropriate.
- Validate Host/SNI and certificates at the origin instead of relying on spoofable headers.
- Eliminate unmanaged legacy public paths/alternate hostnames/IPs.
- Prevent direct access to admin/debug routes on the origin.
- Test network paths from **unauthorized** sources within approved lab/test scopes.

**A custom secret header sent by the CDN can add a layer of control**, but if leaked or if the origin remains open to the Internet, it is weaker than network isolation and peer authentication. Do not equate a hardcoded header with mTLS.

### 17.2. Protect More Than Inbound 443

Management ports, health endpoints, metrics endpoints, SSH/RDP, and database ports must be protected separately. Do not place admin APIs on the same public route without explicit policy; do not bind backend services on all network interfaces beyond necessity.

## 18. REST APIs in Kubernetes and the Cloud

### 18.1. Separating Ingress, Service, and Workload

A Kubernetes deployment may include:
- **Cloud LB** receiving traffic.
- **Ingress controller or Gateway API** applying route/TLS/auth plugins.
- **Service** distributing to Pods.
- **NetworkPolicy/CNI** controlling Pod↔Pod flows and egress where supported/enforced.
- **Service mesh** providing workload identity/mTLS/policy depending on architecture.
- **Application** validating object and business permissions.

~~~mermaid
flowchart TD
    INTERNET[Client] --> LB[Cloud LB]
    LB --> ING[Kubernetes Gateway / Ingress]
    ING --> SRV[Service]
    SRV --> POD[REST API Pods]
    POD --> DB[(DB / downstream)]
    NP[NetworkPolicy + Cloud SG] -.Ingress/Egress controls.-> POD
    MESH[Mesh identity / mTLS] -.Workload policy.-> POD
    OBS[Logs / Metrics / Tracing] -.Observe.-> ING
    OBS -.Observe.-> POD
~~~

**Ingress/Gateway resources do not replace NetworkPolicy**, and **NetworkPolicy is not enforced** if the CNI does not support the required semantics. You must also account for cloud load balancers/security groups, host networking, IPv6, and other admin/service paths.

### 18.2. Items to Verify

| Area | Verification |
|---|---|
| Cloud WAF/CDN | Policy bound to the right hostname/route and no origin bypass |
| Load balancer | TLS listener, security policy, healthy targets, client IP handling |
| Kubernetes Gateway/Ingress | Route/hostname/method, TLS termination, auth, and defaults |
| NetworkPolicy | Only permitted namespaces/services can reach Pods, plus required outbound only |
| Service mesh | mTLS peer identity, authorization, and bypass paths |
| API Pods | No unnecessary admin privileges; secrets from secure mechanisms |
| Database | Not public; only authorized API identities; auth mandatory |
| DNS | Public/private zones; no mistaken backend routes |
| CI/CD | Image scanning, secrets, policy as code, provenance |
| Cloud audit | IAM changes to LB/WAF/routes/SGs, API key and token key rotation |

### 18.3. Multi-Region and Failover

A WAF/gateway may work fine in region A, yet upon failing over to region B, the new backend may lack:
- Equivalent allow/deny policies.
- JWT issuer/JWKS cache/IdP connectivity.
- mTLS certs and CA trust bundles.
- Consistent rate-limit counters/quotas.
- DNS/private endpoints, database routes, and firewalls.
- Log forwarding/SIEM collectors.
- DDoS capacity or connection limits.

Test **security parity during failover**, not just 200 OK availability. Forbidden flows must remain forbidden in the standby region.

## 19. Illustrative Configurations at Reverse Proxy and Gateway

The following examples are **learning templates**, not complete production configurations. Do not copy them into real systems before verifying product/version, trust chains, backend routes, and security policies.

### 19.1. Nginx: Basic Load Limiting and Request Proxying

~~~nginx
# Abbreviated example: limit_req_zone is typically placed in the http block
http {
    limit_req_zone $binary_remote_addr zone=public_api:10m rate=20r/s;

    upstream api_backend {
        server 10.30.20.15:8080;
    }

    server {
        listen 443 ssl;
        server_name api.lab.example;

        ssl_certificate     /etc/tls/lab/fullchain.pem;
        ssl_certificate_key /etc/tls/lab/private.key;

        client_max_body_size 1m;
        client_header_timeout 10s;
        client_body_timeout 15s;
        send_timeout 15s;

        # Basic example: not yet a complete policy for an authenticated API.
        location /v1/ {
            limit_req zone=public_api burst=40 nodelay;
            limit_req_status 429;

            proxy_set_header Host $host;
            proxy_set_header X-Request-ID $request_id;
            proxy_set_header X-Forwarded-Proto $scheme;

            # Use the direct peer address rather than blindly appending client headers.
            # Multi-proxy chains require dedicated real_ip configuration.
            proxy_set_header X-Forwarded-For $remote_addr;

            proxy_connect_timeout 5s;
            proxy_read_timeout 20s;

            proxy_pass http://api_backend;
        }

        # Do not expose admin/debug publicly.
        location /internal/ {
            return 404;
        }
    }
}
~~~

Limitations to understand:
- This example uses **IP-based rate limiting**, with no identity-aware quotas, OAuth/JWT validation, or WAF.
- **`proxy_pass http://...`** is suitable only for labs/trusted backends in the example; production may require **HTTPS/mTLS and upstream certificate verification**.
- This Nginx config does not automatically restrict every URL outside `/v1`; proper **default-deny/default-route policies** are needed.
- If a CDN sits in front, **`$remote_addr` may be the CDN IP**, breaking per-consumer rate limiting; configure a trusted proxy chain instead of accepting arbitrary `X-Forwarded-For` values.
- Additional TLS profiles, safe request logging, header-size limits, health checks, HA, and upstream/backpressure controls are needed.
- **`return 404`** on one route does not prove another origin lacks access to that path.

### 19.2. API Gateway Pseudopolicy

~~~yaml
# Logical policy example; not an official schema for any specific gateway.
api: orders
version: v1
public_hosts:
  - api.lab.example
routes:
  - path: /v1/products
    methods: [GET]
    authentication: optional
    rate_limit:
      key: verified-client-ip
      budget: low-cost-public-read
    body_limit_bytes: 16384

  - path: /v1/orders
    methods: [POST]
    authentication:
      type: oauth2-access-token
      issuer: https://id.lab.example/
      audience: orders-api
    authorization:
      required_scope: orders:write
      backend_object_check: required
    rate_limit:
      key: authenticated-subject-and-tenant
      budget: write-operation
    body_limit_bytes: 65536

  - path: /v1/admin/config
    methods: [PATCH]
    exposure: private-only
    authentication: managed-admin-identity
    authorization:
      role: platform-admin
      backend_permission_check: required

defaults:
  unknown_route: deny
  unknown_method: deny
  client_identity_headers: strip-and-rebuild
  upstream_tls: verify-peer
~~~

Translate the pseudopolicy into **exact product configuration** and verify that the backend enforces object authorization. Some gateways do not support all features shown above; similarly named policies may have different semantics across products.

### 19.3. How Does OpenAPI Help?

**OpenAPI** can describe routes, request/response schemas, authentication schemes, and general security requirements. It helps:
- Detect API drift outside the contract.
- Generate accurate test cases for methods/paths/content types.
- Classify routes requiring tokens, scopes, or mTLS.
- Define input sizes/schemas and response fields.

However, OpenAPI security declarations **do not create enforcement on their own**, and declarations cannot fully express per-object ownership for every tenant. Both gateway configs and code-level authorization tests are required.

## 20. Observability, Auditing, and Protecting Log Data

At the boundary, logging must answer: **who called which API, through which hops, where it was blocked/allowed, why, and whether the backend processed it successfully?**

### 20.1. Useful Telemetry Fields

| Field | Role | Security Note |
|---|---|---|
| Event time, timezone, ingest time | Reconstruct timelines | Synchronize clocks and source time |
| Request/correlation ID | Link edge → gateway → app | Do not treat client-supplied IDs as proof of identity |
| Edge/LB/gateway instance | Locate enforcement point | Sufficient metadata without leaking secrets |
| Authenticated subject/client ID | Policy attribution | Pseudonymize if needed |
| Tenant/service identity | Quota control and investigation | Restrict log read access |
| Normalized client IP & trusted proxy path | Explain source | Do not trust unverified forwarded headers |
| Method and route template | Classify requests | Avoid storing sensitive IDs in raw paths unnecessarily |
| AuthN/AuthZ decision | Distinguish 401/403 and BOLA denials | Do not log full tokens |
| WAF rule/action | Triage false positives and threats | Log rule/version and mode |
| Rate/quota/concurrency decision | Identify overload/abuse | Do not expose another tenant's quota |
| HTTP status and upstream status | Distinguish edge vs backend errors | 5xx does not automatically mean an attack |
| Latency, bytes, request cost | Health monitoring | Keep sampling and cardinality reasonable |
| TLS version, peer identity when appropriate | Verify transport policy | Do not log session secrets |
| Change/policy version | Detect config drift | Audit actor/approval |

### 20.2. What Should Not Be Logged

- Authorization bearer tokens, OAuth client secrets, API keys, private keys.
- Session cookies, OTPs, password reset tokens, credentials.
- Full payment/PII or sensitive bodies without basis and controls.
- Query parameters containing secrets; URLs can appear in proxy logs if unfiltered.
- Unnecessary raw uploaded files.
- Admin access codes or internal tokens in error traces.

**Redacting a token in the response while still recording it in access logs is still a leak.** Review logs across CDN/WAF/gateway, application, APM, traces, and error reporting.

### 20.3. Limitations of IDS/NDR with TLS

An NIDS before TLS termination can observe IPs, ports, timing, and some handshake metadata, but cannot read TLS-encrypted HTTP payloads. A WAF/gateway/endpoint at the decryption point can provide authorized L7 telemetry.

When traffic shifts to a CDN, VPN, or another region, sensor coverage may change. **A drop in alerts after a route change does not prove risk decreased**; reassess observation points and log pipelines.

## 21. Monitoring SLIs/SLOs and Detecting Policy Drift

An API can have secure authentication yet fail availability; conversely, an API returning 200 quickly can still leak data due to broken authorization.

### 21.1. Important SLIs

- **Availability/success rate** for business transactions.
- **Latency p50/p95/p99** by route and consumer.
- **HTTP 4xx/5xx** grouped by edge/gateway/backend.
- **401/403** by route, tenant, and auth policy.
- **429 and limiter saturation** to check whether quotas fit or are too tight.
- **DDoS/WAF actions** and false-positive impact.
- **Origin bypass detections** and unowned public paths.
- **Backend concurrency, DB pool, queue depth, retries**.
- **Certificate expiry, TLS handshake failures, mTLS policy failures**.
- **Policy drift** across regions/environments.
- **Telemetry loss, log ingest delay**.
- Periodic **denied-flow tests** on sensitive routes.

### 21.2. Do Not Optimize a Single Metric

Lowering error rates by **disabling auth** is a security failure even if the availability dashboard looks greener. Blocking every user with a WAF may drop malicious requests to zero, but the service becomes unusable.

Evaluate **security decision quality, application SLOs, legitimate traffic success, and capacity** together.

### 21.3. Verifying Changes Per Region

A cloud API may be deployed across multiple regions. After a policy change, verify:
- Route/method and auth rules match intent across zones.
- JWKS issuer/audience and key rotations.
- Rate quotas remain fair or are defined per-region.
- Origin accepts traffic only from edges or approved networks.
- TLS certs/trust bundles, WAF rule revisions, and DNS.
- Log retention and alert routing.

## 22. REST API Test Matrix at the Network Boundary

**Test only in labs/staging or on authorized endpoints.** Active cases below must have load/path limits and must not impact production users.

| ID | Scenario | Expected | Evidence |
|---|---|---|---|
| B01 | Valid client calls public GET | 200/response per contract | Edge/gateway/app logs |
| B02 | Client without token calls private route | 401 or appropriate auth decision | Auth gateway logs |
| B03 | Expired access token | Rejected | Token validation logs |
| B04 | Wrong token issuer/audience | Rejected | Identity validation evidence |
| B05 | Read-scoped token calls write method | 403/deny per policy | Gateway + backend authZ |
| B06 | User A requests User B's object | Denied at backend | Object-level authorization tests |
| B07 | Partner authorized for tenant X calls tenant Y | Denied | Tenant authZ audit |
| B08 | Method not in contract | 405 or route deny per config | Route policy |
| B09 | `/internal/admin` path from Internet | Unreachable/denied | Boundary policy + flow |
| B10 | Request body exceeds threshold in lab | 413/deny and backend does not exhaust resources | Gateway logs, resource stats |
| B11 | Wrong Content-Type or JSON schema | Appropriate 4xx, does not enter unintended business logic | Validation logs |
| B12 | Self-asserted forwarded client IP | Not used to bypass rate/IP policy | Ingress peer vs normalized IP |
| B13 | Direct origin call from unlisted source | Blocked | SG/firewall/mTLS logs |
| B14 | Wrong edge→origin certificate | Does not skip verification | TLS upstream logs |
| B15 | Rate limit under controlled valid lab load | 429 at designed threshold | Limiter counters, Retry-After |
| B16 | Partner A and B quotas independent | No cross-impact outside policy | Consumer quotas |
| B17 | Slow backend dependency in lab | Deadline/bulkhead/circuit breaker active | Queue/latency metrics |
| B18 | Browser CORS with disallowed Origin | Browser does not read response per policy | Browser preflight/response |
| B19 | CSRF scenario with cookie session | Defenses active per auth scheme | SameSite/token/Origin checks |
| B20 | App computes outbound URL | Egress only to destination allowlist | Proxy/SG/egress logs |
| B21 | IPv6 client calling API | Same auth/TLS/WAF policy as IPv4 | IPv6 route + policy |
| B22 | mTLS client with wrong identity | Rejected | Gateway TLS + identity logs |
| B23 | CDN failover to region B | Positive and negative cases still hold | Policy version + app transactions |
| B24 | Valid mobile/partner client | Not falsely blocked by WAF/quota | Canary/false positive evidence |
| B25 | Log pipeline temporary failure | Alert on telemetry loss | Collector/ingest health |
| B26 | Unknown hostname/route | Not routed to sensitive backend | Default route/404/deny |
| B27 | Retired API version | No longer publicly accessible per plan | Gateway inventory + regression |
| B28 | Backend direct service-to-service access | mTLS/authZ/NetworkPolicy enforced | CNI/mesh + app audit |

**Do not mark PASS without actual results.** Record test owner, UTC timestamp, client identity, config version, request ID, and decision at each layer. Statuses may be **PASSED, FAILED, NOT_RUN, BLOCKED, or INCONCLUSIVE**.

## 23. Safe, Non-Load-Generating Verification Practices

Examples are strictly for lab APIs you administer or are authorized to test. Domain **`api.lab.example`** is a placeholder, not a live endpoint. Do not run loops sending thousands of requests to "test" rate limits without an isolated environment and approval.

### 23.1. Inspecting TLS/Certificates of a Lab API

~~~bash
# Replace hostname with your lab API
openssl s_client \
  -connect api.lab.example:443 \
  -servername api.lab.example \
  -verify_hostname api.lab.example \
  -verify_return_error \
  -brief < /dev/null
~~~

**`-servername`** sends SNI; **`-verify_hostname`** checks the name via OpenSSL against the appropriate trust store. A successful TLS handshake **does not** prove the edge→origin upstream is protected or that API authZ is correct.

### 23.2. Sending a Small Authorized GET Request

~~~bash
# Inspect headers and response of a public route in the lab
curl --fail-with-body --silent --show-error \
  --max-time 10 \
  -D - \
  https://api.lab.example/v1/products
~~~

If your `curl` version lacks **`--fail-with-body`**, use **`curl -i`** and inspect the HTTP status manually in the lab. Do not put real access tokens in shared commands/traces.

### 23.3. Observing Unsupported Methods

~~~bash
# Single request in lab; assumes the lab endpoint exists
curl --silent --show-error \
  --max-time 10 \
  -i -X OPTIONS \
  https://api.lab.example/v1/orders
~~~

The result may be 200/204 for CORS preflight, 405, or another policy decision. **`OPTIONS` is not inherently suspicious**; what must be checked is whether it can be used to bypass auth or invoke business logic.

### 23.4. Reading Response Statuses Instead of Guessing Error Sources

Hypothetical example:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 5

{"error":"rate_limit_exceeded","request_id":"lab-request-42"}
~~~

This is an **illustrative response**. A 429 may come from the edge, gateway, or backend; check the **request ID, policy version, and corresponding logs**. Do not conclude it is a DDoS just because a client exceeded its quota.

### 23.5. Verifying Decisions Across Multiple Points

A test should collect:
1. **Client:** request method/path, timestamp, response/status.
2. **Edge/WAF:** route, action, rule ID, and normalized client IP.
3. **Gateway:** authentication/authorization/quota decision.
4. **Backend:** object-level permission, data access, application result.
5. **Network:** flow/SG/NetworkPolicy logs when proving segmentation.

Avoid placing raw `Authorization` headers, cookies, access tokens, or personal data in evidence artifacts.

## 24. Diagnosing Failures When Applying Boundary Policies

### 24.1. Gateway Returns 401 for All Requests

**Possibilities:** wrong issuer/audience, unreachable JWKS, clock skew, wrong token type, client omitting header, or new gateway policy.

**Checks:** non-sensitive token metadata, auth logs, trust issuer, key rotation, and client config. Never disable signature verification for a "quick recovery."

### 24.2. Valid Token Still Receives 403

**Possibilities:** missing scope/role, tenant mismatch, invalid object ownership, gateway or app policy deny.

**Checks:** request ID and authZ decision at both layers. A 403 may be **correct security behavior**; do not open permissions without approval.

### 24.3. IP Allowlist Behaves Unexpectedly After Adding a CDN

**Possibilities:** origin sees CDN IP instead of client IP, or misconfigured trusted proxy chain.

**Checks:** peer IP at gateway, trusted proxy CIDRs, `X-Forwarded-For` handling, and WAF identity. Do not trust arbitrary `X-Forwarded-For` headers from the Internet.

### 24.4. API Returns Many 429s to Legitimate Customers

**Possibilities:** IP-only rate limiting behind CGNAT, unsynchronized local counters, mis-sized quotas, or mobile app retry storm.

**Checks:** authenticated user/client/tenant, actual load, `Retry-After`, limit logs, and error budget. Tune based on data and ownership rather than disabling the limiter globally.

### 24.5. API Returns 502/504 While Backend CPU Is Low

**Possibilities:** incorrect DNS/route, upstream TLS verification failure, connection pool exhaustion, network policy, timeouts, DB dependency, or drifted policy version.

**Checks:** edge/gateway/upstream statuses, routes, TCP/TLS logs, dependency metrics, firewall/SGs. Do not assume adding CPU will fix it.

### 24.6. WAF Blocks Valid JSON Uploads

**Possibilities:** body-size/depth limits, signature false positive, content encoding, or a rule that should apply only to one endpoint.

**Checks:** rule ID, redacted sample payload, route/method, schema, and business need. Add a **narrow** exception instead of disabling the entire WAF.

### 24.7. API Fails Only on IPv6 or HTTP/3

**Possibilities:** IPv6 firewall, load balancer listener, DNS AAAA, QUIC UDP/443, TLS config, or gateway compatibility.

**Checks:** address family, protocol, DNS, and edge logs separately. Success on IPv4/TCP does not prove IPv6/QUIC policies are correct.

### 24.8. API Runs Behind Edge but Direct-Origin Is Also Reachable

**Possibilities:** public origin route/SG open to the whole Internet, alternate hostname, wrong firewall attachment, or non-mandatory mTLS.

**Remediation:** make the origin private where possible, restrict ingress to edge identity, check backup paths, and add negative tests.

## 25. Runbook for API Abuse or Boundary Bypass Indications

### Phase A — Detection and Triage

1. Identify the issue type: **availability, auth abuse, route bypass, data exposure, config drift, or suspected malware**.
2. Record timestamp, hostname, API ID, route/method, cloud region, and policy version.
3. Correlate WAF/gateway logs with app authZ, IdP, database, and flow logs.
4. Distinguish legitimate surges (business events, deployments) from abusive behavior.
5. Determine impact on users, tenants, data, and dependencies.
6. Preserve logs/evidence per authorization, avoiding exporting tokens/secrets.

### Phase B — Controlled Mitigation

- If **request flood**: apply limits/challenges to the appropriate routes/consumers, coordinate upstream DDoS protection; avoid blocking all legitimate users.
- If **credential abuse**: check MFA/rate/account security and IdP data; do not lock out all users without basis.
- If **leaked token/credential**: revoke/rotate per capability, inspect logs, reduce permissions, and check active sessions.
- If **origin bypass**: tighten SG/ACLs and require edge→origin identity; check backup paths.
- If **object-level authZ flaw**: fix/disable sensitive functions or routes, protect data, and investigate read/write scope.
- If **SSRF**: tighten egress, lock down disallowed destinations, check IAM permissions and metadata/control-plane logs.
- If **WAF false positive**: create an exact rule/route exception rather than dropping all policies.
- If **capacity exhaustion**: trigger backpressure/circuit breakers/traffic shaping per runbook.

### Phase C — Recovery

1. Verify config/root cause and reviewed patch.
2. Run positive/negative tests in lab or staging.
3. Canary rollout and monitor security SLIs alongside application SLOs.
4. Restore quotas, WAF rules, and routing to approved states.
5. Verify origin/private backend, TLS, JWT, routes, and audit logs.
6. Close the incident only with evidence that legitimate traffic has recovered **and** unauthorized access is blocked.

### Phase D — Post-Incident Review

Document:
- Root cause and **trust boundaries** lacking controls.
- Detection, response, and recovery timestamps.
- Actual impact, not just blocked request counts.
- Why API inventory/contract/policy drift was not caught earlier.
- Action items: owner, due date, regression tests, and runbook updates.

## 26. Case Studies and Suggested Answers

### Scenario A — User with Valid Token Views Another User's Order

The gateway accepts a valid JWT and `orders:read` scope, yet User A calls `GET /v1/orders/42` and receives data belonging to User B.

**Analysis:** this is **BOLA/IDOR**. The gateway authenticated successfully, but the app lacks object-level authorization. Check object owner/tenant directly in the backend and add a test ensuring User A → User B's object is denied.

### Scenario B — WAF Active While Backend Remains Public

An enterprise enables WAF at the CDN. A backend group has a public IP and a security group allowing TCP/443 from any source.

**Analysis:** **origin bypass** risk. Use a private network or restrict ingress strictly to authorized edges/gateways, with mTLS if appropriate. Test that direct requests from unauthorized sources are blocked.

### Scenario C — IP-Only Rate Limit Impacts a Large Customer

Many legitimate users in one company share a NAT IP; all receive 429 when hitting a 20 requests/second cap.

**Analysis:** IP-only limits are unfair under CGNAT/NAT. Consider per-user/tenant/client quotas post-auth, combined with a separate pre-auth limit to curb abuse.

### Scenario D — Client Sends Self-Asserted X-Forwarded-For

The API Gateway accepts `X-Forwarded-For` from clients without checking whether the request came from a trusted proxy; IP allowlist rules rely on that header.

**Analysis:** confused trust boundary. Strip/rewrite the header at the first ingress, restrict the trusted proxy chain, and take the real peer IP from authorized connections.

### Scenario E — Mobile App Calls API Unblocked by CORS

A team believes `Access-Control-Allow-Origin` set only to the main domain will stop mobile apps or external scripts from calling an endpoint.

**Analysis:** CORS is a browser policy governing response reads, not a network or authentication control. Mobile apps/servers can send direct HTTP requests. Server-side tokens/permissions/quotas and validation are required.

### Scenario F — Browser Cookie API Hit by CSRF

An API uses session cookies to authenticate an email-change action; another site can cause the browser to send a request under active credentials.

**Analysis:** evaluate **CSRF** controls for cookies, `SameSite`, token/Origin validation, and how the app handles state changes. Do not rely on CORS alone.

### Scenario G — Partner Abuses Export Endpoint

A partner has valid client credentials but sends many heavy data-export requests, exhausting the DB connection pool.

**Analysis:** valid authentication does not prevent **resource exhaustion**. Apply per-partner quotas, concurrency limits, async export queues, query budgets, timeouts, and auditing, while ensuring tenant-scoped authorization.

### Scenario H — API Has WAF but Suffers SSRF to Internal Network

An image-fetch endpoint lets users supply a URL; the backend has connectivity to management networks and the metadata service.

**Analysis:** ingress WAF is insufficient. The application must enforce allowed destinations, handle redirects/DNS safely, apply egress network policies, minimize IAM permissions, and monitor outbound flows.

### Scenario I — Admin API "Hidden" Under `/internal`

A developer puts a route at `/internal/admin` believing outsiders will not guess the path. The cloud LB still forwards all requests to the service.

**Analysis:** security by obscurity. Use network segmentation/VPN/ZTNA, deny-by-default routing, roles/MFA, app authorization, and auditing.

### Scenario J — Failover to Standby Region Weakens Security

Region B serves the API successfully, but an outdated WAF policy and gateway allow an admin route that was blocked in Region A.

**Analysis:** failover failed **security parity**. Enforce policy-as-code, drift reviews, and test denied flows during deployments/failover drills.

### Scenario K — CDN TLS Good, Origin TLS Verification Disabled

Clients get valid HTTPS at the CDN, but the CDN→origin connection is configured to skip certificate verification.

**Analysis:** TLS A does not protect identity on hop TLS B. Enforce origin certificate, SNI/hostname, trust chain verification, and egress/network path controls; never infer "end-to-end secure" from a browser padlock icon.

### Scenario L — Backend Trusts Client-Supplied Role Header

The app reads `X-User-Role` to decide permissions, but the load balancer does not strip client-supplied identity headers.

**Analysis:** authorization context spoofing risk. The gateway must rebuild identity from verified tokens; the backend must trust traffic only from a network-authenticated gateway and still verify business permissions.

### Scenario M — WAF Blocks Valid Requests Containing Special JSON Content

A legitimate request is blocked by an injection rule due to a string inside a product description field.

**Analysis:** triage false positives using rule ID, schema, and a redacted request. Craft a narrow exception scoped to field/route/rule with an expiration rather than disabling all protection.

### Scenario N — API Returns 200 Yet Continues Leaking Data

An endpoint returns sensitive fields outside the client contract even though the request passed the WAF, carried a valid token, and stayed within quota.

**Analysis:** **object/field-level authorization and excessive data exposure** bug. Narrow response DTOs, classify data, enforce per-field permissions, and test returned payloads; the network boundary does not know which fields may be returned.

## 27. Common Mistakes

1. **Assuming HTTPS is enough to protect an API.** TLS does not verify object permissions.
2. **Trusting private IPs as trusted users.** Internal/VPN-connected clients can still be compromised.
3. **Relying solely on a WAF.** A WAF does not fix business logic flaws or object authorization.
4. **Assuming a valid JWT signature means the user is authorized.** Issuer/audience/type/scope/tenant and AuthZ still matter.
5. **Using an ID token as an access token.** Confuses token purpose.
6. **Assuming OAuth access tokens are always JWTs.** They may be opaque tokens requiring introspection.
7. **Failing to check each object/tenant.** Causes BOLA/IDOR.
8. **Leaving `/admin` public and just renaming the path.** Creates no network isolation.
9. **Exposing the origin publicly outside the WAF.** Allows bypassing rules and rate limiting.
10. **Trusting any `X-Forwarded-For`.** Lets clients assert fake IPs.
11. **Using source IP as user identity.** NAT/CGNAT and VPNs distort attribution.
12. **Applying one limit to every route.** Reporting endpoints differ from cached read endpoints.
13. **Disabling limiters when seeing 429s.** Can mask client retry storms or overload.
14. **Capping RPS without capping concurrency.** Slow tasks still exhaust resources.
15. **Omitting JSON/body size and depth limits.** Parsers/backends can be overwhelmed.
16. **Not aligning HTTP parsing between edge and backend.** Can enable request desync.
17. **Treating CORS as a firewall for all clients.** CORS is enforced primarily by browsers.
18. **Forgetting CSRF on cookie-authenticated APIs.** Auto-sent credentials must be accounted for.
19. **Neglecting outbound controls on URL fetch/webhook features.** SSRF can cross trust zones.
20. **Checking only IPv4 ingress.** IPv6 may expose alternate paths or lack rules.
21. **Assuming service mesh mTLS grants API permissions.** mTLS identity differs from function/object authorization.
22. **Having the gateway trust tokens while the backend trusts client-modifiable headers.** Breaks the trust boundary.
23. **Using a secret header as the sole proof between edge and origin.** Headers can leak or be forged if paths are unauthenticated.
24. **Not distinguishing 401 from 403.** Misleads auth vs authZ investigations.
25. **Enabling bot challenges for all B2B APIs.** Breaks legitimate machine clients.
26. **Not keeping logs after TLS termination.** External NIDS sees only ciphertext/metadata.
27. **Logging raw bearer tokens or payment data.** Increases secret leakage risk.
28. **Failing to verify distributed rate-limit state.** Quotas can be exceeded or skewed across gateways.
29. **Lacking an API inventory.** Shadow/staging/retired endpoints evade control.
30. **Treating a 200 response as a system-wide PASS.** Denied paths and returned payloads must also be tested.
31. **Testing only the primary environment.** Failover may lack WAF, auth, logs, or ACLs.
32. **Lacking rollback and rule owners.** Edge changes can cause widespread outages.

## 28. Checklist for Protecting REST APIs at the Network Boundary

- [ ] API inventory exists with owner, environment, public/private routes, methods, and data classification.
- [ ] Trust boundaries defined: Internet→edge, edge→origin, gateway→app, app→downstream.
- [ ] Public exposure goes only through approved endpoints/hosts; origin is not easily bypassed.
- [ ] Appropriate L3/L4 firewalls/SGs/NetworkPolicies exist for both IPv4 and IPv6.
- [ ] Modern TLS policy used; certificates and peers verified at every hop.
- [ ] mTLS or workload identity applied where needed, without equating mTLS with authorization.
- [ ] API Gateway/WAF enforces a route allowlist and default-deny for unknown/admin routes.
- [ ] Authentication verifies access token type, issuer, audience, signature, and expiry.
- [ ] JWT/JWKS rotation or opaque token introspection implemented per product.
- [ ] Object-level, tenant-level, function-level, and field-level authorization enforced in the backend.
- [ ] Distinct scopes/roles defined for partners, employees, admins, and workloads; no Any→Any grants.
- [ ] Forwarded headers from clients outside the trusted proxy chain are never trusted.
- [ ] Identity headers stripped/rebuilt and backend unreachable outside trusted paths.
- [ ] `Content-Type`, method, path, header/body size, JSON depth, and timeout limits enforced.
- [ ] Reverse proxy/backend use consistent HTTP parsing and receive security patches.
- [ ] WAF rules match API contract with staged rollout and false-positive monitoring.
- [ ] Rate limiting/quotas scoped by consumer/tenant/route alongside pre-auth IP guards.
- [ ] Concurrency bounds, query cost budgets, queue limits, and retry/backpressure enforced.
- [ ] 429/503/504 distinguished, with proper `Retry-After` and observability.
- [ ] Login/OTP/reset endpoints protected against abuse without causing mass lockouts.
- [ ] CORS treated strictly as browser policy; CSRF protection used when cookie credentials require it.
- [ ] Applications with URL fetch/webhooks protected against SSRF via egress policies.
- [ ] Egress to metadata/control-plane, management networks, and sensitive services restricted.
- [ ] Cloud/Kubernetes ingress, SGs, Gateway API, NetworkPolicy, and mesh verified.
- [ ] Failover regions/sites preserve security parity, identity, WAF, quotas, and logs.
- [ ] Access logs exclude tokens, API keys, cookies, and unnecessary PII/payment bodies.
- [ ] Request correlation IDs link edge, gateway, app, identity, and DB audits.
- [ ] Metrics cover p95/p99, request success, auth denials, WAF actions, 429s, saturation, and telemetry loss.
- [ ] Positive and negative tests executed across routes, roles, object ownership, HTTP methods, and origin.
- [ ] Owners, change approval, canary, rollback, and API incident runbooks established.
- [ ] Regular reviews of shadow endpoints, v0/v1, key/cert expiry, and cross-environment drift.
- [ ] No single security control or single test is treated as sufficient proof that the REST API is secure.

## 29. Summary

**Protecting REST APIs at the network boundary** means designing boundaries governing **who can connect, with which identity, sending which requests, consuming how many resources, and reaching which zones**, backed by verifiable evidence at every hop. **CDN/DDoS protection, WAF, API gateways, TLS/mTLS, firewalls, IAM, and network segmentation** work together to reduce risk, while **function-, tenant-, object-, and data-level authorization** must still be enforced by the application.

Within **SECURITY_NETWORK_SECURITY**, a trustworthy architecture must prevent **origin bypass**, distrust **proxy headers** outside verified sources, enforce **rate limits and backpressure** on real resources, control **both ingress and egress**, secure **cloud/Kubernetes/VPN** paths, monitor **IDS/IPS/telemetry**, and test both **permitted and forbidden** requests. The goal is not simply "blocking as much as possible," but **keeping the API available for legitimate users, curbing abuse, and preserving exact access boundaries across all network paths and operational states**.
