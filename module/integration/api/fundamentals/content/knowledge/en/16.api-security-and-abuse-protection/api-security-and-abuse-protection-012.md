# Dividing Protection Responsibilities Between the Gateway and Business Services

Placing an API behind a gateway does not automatically make it secure. A gateway can reject requests exceeding rate limits, validate tokens, and cap payload sizes, yet it rarely knows which customer owns an order, which amounts require approval, or which states allow refunds. Conversely, forcing every business service to independently handle DDoS mitigation, TLS termination, CORS, bot detection, and edge quotas duplicates logic, causes inconsistent configurations, and creates gaps on overlooked routes.

The design challenge is **assigning responsibilities clearly**, not choosing one over the other:

> **The gateway protects the ingress path and enforces broad policies based on context it can reliably verify; business services protect actions, resources, and data that only they fully understand.** Overlapping controls require explicit owners, context-propagation contracts, and verification mechanisms.

The lesson **"Dividing Protection Responsibilities Between the Gateway and Business Services"** belongs to the chapter **Protecting APIs Against Untrusted Input and Traffic** in the `INTEGRATION_API_FUNDAMENTALS` module. Modeling an API as a contract between systems requires aligning HTTP demands, authentication/authorization, reliability, performance, errors, metadata, and safeguards all the way from clients to persistence.

Running scenario: a retail app calls `Orders API` to create and confirm orders; `Orders Service` calls `Inventory Service`; a partner app calls the API within its tenant scope. At every step, we identify **who genuinely knows what** and **who owns enforcing each check**.

After this lesson, you will be able to:

1. Identify trust boundaries spanning clients, CDNs/WAFs, API gateways, service meshes, and backends.
2. Separate gateway token validation from business-service resource authorization.
3. Layer request checks: rate limits, syntax, schemas, business semantics, and access control.
4. Distinguish rate limits from quotas, replay defenses from idempotency, and timeouts from actual write outcomes.
5. Design trusted identity propagation, consistent HTTP errors, non-leaking logs, and public-endpoint testing.
6. Prevent vulnerabilities caused by over-trusting gateways, bypassing routes, or conflicting defense layers.

## 1. Which Layers Does a Request Traverse?

Suppose a partner sends an order-creation request:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: order-partner-7821

{
  "customerId": "cus_104",
  "items": [
    {"sku": "SKU-RED-01", "quantity": 2}
  ]
}
~~~

Illustrative flow:

~~~mermaid
flowchart LR
    C["Client / Partner"] --> W["CDN / WAF / Edge"]
    W --> G["API Gateway"]
    G --> O["Orders Service"]
    O --> I["Inventory Service"]
    O --> D[("Orders DB")]
    I --> K[("Inventory DB")]
    G -.-> T["Telemetry"]
    O -.-> T
~~~

Each layer sees a different slice of information:

| Layer | Typically Sees | Typically Lacks Full Visibility Into |
| --- | --- | --- |
| CDN / WAF | Source IP/connection, host, path, HTTP metadata, traffic patterns | Customer–order relationships and domain transactions |
| API gateway | Route, method, configured token/client info, sizes, rates, request ID | Full business state and per-record permissions |
| Orders Service | Verified principal, order payload, tenant, customer, order state | Global edge traffic patterns or broad anti-bot rules |
| Inventory Service | Caller rights for stock holds, SKUs, warehouses, stock levels | Original end user unless explicitly delegated |
| Database | Transactions, constraints, rows, indexes | Full API/gateway policies unless explicitly designed in |

**Each layer must enforce checks based on facts over which it is authoritative**, never guessing from untrusted hints.

## 2. Trust Boundaries Matter More Than Product Names

A **trust boundary** is where untrusted data or connections cross into a context relied upon for security decisions. For example:

~~~text
Internet client
  |  all headers and body controlled by client
  v
Public gateway
  |  authenticates, strips spoofed headers, creates protected context
  v
Orders Service
  |  checks permissions by ID, state, and tenant
  v
Inventory Service
  |  authenticates workload or token scoped to Inventory
  v
Inventory DB
~~~

Merely running "inside the private network" does not confer trust. A compromised container, an over-privileged service credential, or an exposed backend route can still issue unauthorized requests.

### Do Not Confuse Forwarding Requests with Certifying Contents

A gateway might forward:

~~~http
X-User-Id: usr_admin
X-Tenant-Id: org_b
~~~

yet **who generated those headers?** If a public client sent them and the gateway failed to strip them, the backend must never treat them as authentication results.

To rely on gateway-verified context, establish an explicit contract covering:

1. Is the gateway the **sole permitted entry point**?
2. Which internal headers are **stripped/overwritten** at the edge?
3. Which issuer, audience, and credentials does the gateway verify?
4. How is forwarded context protected—trusted network links, signed internal tokens, or equivalent?
5. How does the backend verify the context's source?
6. If context is absent or unverifiable, does the backend **reject** or run independent verification?

No single answer fits every architecture, yet **every system must have explicit answers**.

## 3. Control Ownership Matrix

An initial division of duties:

| Control | Gateway / Edge Often Leads | Business Service Must Enforce |
| --- | --- | --- |
| TLS at public edge | Terminates TLS, enforces protocol/cert policies | Protects internal hops per trust model |
| Route / method | Routes only to published APIs | Executes only defined operations |
| Bearer token auth | Can verify issuer/audience/signature/profile | Trusts only protected context or re-verifies tokens; checks principal |
| Coarse scopes | Can block tokens lacking route scopes | Never skips object/tenant/field authz based on broad scopes |
| Rate limiting | IP/client/principal rates and bursts | Business quotas, consumption, concurrency caps protecting resources |
| WAF / bot screening | Blocks common attack patterns and bad traffic | Input validation, safe parsers, parameterized queries, output escaping |
| Request size | Early limits per route, headers, body | Post-decompression/parse sizes and per-field/array bounds |
| Schema | Simple generic structural checks if supported | Operation-specific schemas and business rules |
| BOLA / BFLA | Blocks broad routes/roles when enough info exists | Resource, tenant, relationship, state, and field decisions |
| Idempotency | Optional coarse replay/throttle by key | Atomic business-effect deduplication and safe replays |
| Timeouts | Upstream hop timeouts | Deadlines, cancellation, and transaction boundaries |
| Caching | Coordinates caching per headers/permissions | Defines what may be cached and invalidation rules |
| Errors / telemetry | Standardizes infra errors and request IDs | Structured business errors, audits, data privacy |
| Service-to-service | Provides shared ingress policies | Authenticates callers, audiences, and downstream permissions |

**Never read this table as "only the gateway does X, only the service does Y."** Many controls require **defense in depth**, yet primary ownership and sources of truth must be clear so no gaps remain.

## 4. Gateway Authentication Does Not Replace Service Authorization

The gateway can verify a token:

~~~text
signature valid
issuer trusted
audience = orders-api
not expired
scope includes orders:write
~~~

Yet only Orders Service knows:

~~~text
order.customerId == caller.customerId ?
order.tenantId == caller.authorizedTenantId ?
does order.status permit cancellation ?
may caller edit amount or address ?
is order under hold or special approval ?
~~~

Example request:

~~~http
DELETE /v1/orders/ord_901 HTTP/1.1
Authorization: Bearer <token-of-org_a>
~~~

Even if `ord_901` is well-formed and the token holds `orders:write`, if the order belongs to `org_b` the backend must reject it. This is **Broken Object Level Authorization (BOLA)**, which checking JWT signatures alone cannot prevent.

### Inputs Feeding Authorization Decisions

~~~text
authorize(
  principal = authenticated user/client/workload,
  operation = "order.cancel",
  resource = ord_901,
  context = tenant + ownership + state + policy
)
~~~

Resource attributes must come from trusted records. Never pull `tenantId` from the request body and assume it represents an authorized tenant.

### Two Common Ways to Split Authentication

- **Gateway verifies token; backend trusts protected context:** requires guaranteeing zero gateway bypasses and unforgeable context.
- **Gateway checks coarsely; backend re-verifies token:** adds defense in depth, yet requires keeping issuers, audiences, clocks, and key rotations synchronized.

Neither "backends must always re-decode JWTs" nor "gateways checked auth so backends can skip verifying request origin" holds universally. Choose an explicit, verified model.

## 5. Operation, Resource, and Field-Level Authorization

Consider:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Deliver in the afternoon",
  "totalAmountMinor": 1
}
~~~

The gateway knows `PATCH /orders/{id}` and scope `orders:write`. However, it rarely has the context to allow editing `deliveryNote` while forbidding edits to `totalAmountMinor`.

The service must:

1. Load the resource scoped to the authorized tenant.
2. Authorize the operation by role/scope/relationship.
3. Determine **writable fields** for that action.
4. Check state and version at update time.
5. Map through DTOs/allowlists to prevent mass assignment.
6. Record audits and return semantically accurate errors.

Never bind an entire request body directly onto an entity simply because it passed the gateway. Fields like `tenantId`, `approvedBy`, `internalMarginMinor`, and `ownerId` need explicit write policies.

### APIs Often Need Both BFLA and BOLA

- **BFLA:** a regular user invokes an administrative bulk-export function.
- **BOLA:** a user authorized to read orders reads an ID owned by another organization.

Gateways stop many BFLA flaws by route/scope, yet backends must check specific functions and target objects—especially on aggregate, batch, export, and bulk endpoints.

## 6. Input Validation Layers: From Wire Bytes to Business Semantics

A practical pipeline:

~~~mermaid
flowchart TD
    A["Raw HTTP request"] --> B["Edge HTTP framing and header limits"]
    B --> C["Route, method, token, coarse limits"]
    C --> D["Content-Type, body size, parser safety"]
    D --> E["Schema + types + field allowlists"]
    E --> F["Business constraints + resource auth"]
    F --> G["Atomic side effect or safe read"]
~~~

Steps may span layers or reorder for efficiency, provided **every responsibility has a real enforcement point**.

### Gateways Suit Broad Structural Limits

- Oversized headers or excessive header counts.
- Bodies exceeding endpoint byte caps.
- Disallowed `Content-Type`s on routes.
- Unpublished methods or paths.
- Excessive request rates or open connections.
- Payloads matching WAF attack signatures.

### Services Understand Post-Parse Semantics

- `quantity` must be a positive integer.
- `sku` exists in the catalog and permitted warehouse.
- `currency` matches the order's funding currency.
- `customerId` belongs to the caller's tenant.
- `paymentMethodId` is authorized for this transaction.
- Whether the request duplicates an existing business intent.

**Syntactically valid JSON does not mean valid for business rules or safe to execute.**

## 7. WAFs Are Useful Filters, Not Guarantees of Safe Data

A **Web Application Firewall (WAF)** helps block common exploit signatures, bots, and anomalous HTTP traffic. Yet a WAF lacks domain context:

~~~json
{
  "customerId": "cus_999",
  "shippingAddressId": "addr_885"
}
~~~

This body contains zero malicious syntax. Still, if those IDs belong to another user, it is an unauthorized request—something a WAF cannot easily judge without access to domain ownership data.

### Avoid Two Extremes

**Flaw 1:** "We have a WAF, so the backend can concatenate SQL directly without validation."  
**Flaw 2:** "The backend validates inputs, so the gateway doesn't need request or rate limits."

Combine both:

- WAF/edge filters known patterns early and shrinks exposure.
- Backend parses with safe libraries, validates schemas and business logic, parameterizes queries, and encodes outputs per context.
- Services catch domain-aware abuse; gateways absorb high-volume traffic.

### SQL Injection and Output Handling Belong to the Application

Wrong:

~~~python
# Anti-pattern: never use
sql = "SELECT * FROM orders WHERE id = '" + order_id + "'"
~~~

Better:

~~~python
# Illustrative code; binding syntax varies by driver.
sql = "SELECT * FROM orders WHERE id = :order_id AND tenant_id = :tenant_id"
params = {"order_id": order_id, "tenant_id": authorized_tenant}
~~~

A gateway cannot guarantee every downstream query is safely built. Likewise, HTML escaping, template-injection defense, and safe handling of untrusted data must happen right where data is consumed.

## 8. Size Limits: Edge and Service Measure Different Things

A gateway bounds request bodies by **wire bytes**. Services must also account for size **after decompression and parsing**.

Example:

~~~http
POST /v1/import-jobs HTTP/1.1
Content-Type: application/json
Content-Encoding: gzip

<compressed-data>
~~~

A tiny compressed payload can decompress into gigabytes. A modest JSON file can contain **arrays of millions of elements**, deep nesting, or pathological strings.

### Sensible Division of Limits

| Risk | Edge / Gateway | Service |
| --- | --- | --- |
| Large wire body | Caps bytes/request, aborts early | Applies secondary bounds |
| Large headers | Caps header size and count | Distrusts abnormal metadata |
| Decompression expansion | Caps if gateway decompresses | Must cap decompressed output wherever parsed |
| Deeply nested JSON | Optional parser policy | Caps parser depth and array lengths |
| `quantity=10^100` | Not always caught | Validates types, ranges, overflows |
| Batch with 100,000 ops | Gateway sees raw bytes | Service caps item count and work cost |
| Multipart / file upload | Can bound stream bytes | Inspects file type, scans, isolates storage, checks authz |

Never raise gateway limits to "unlimited" to accommodate a large-import use case. Instead use **chunked uploads, narrow-scoped presigned uploads, or async jobs** with explicit quotas.

### Useful HTTP Statuses

- `413 Content Too Large`: payload exceeds limit.
- `431 Request Header Fields Too Large`: headers exceed cap.
- `415 Unsupported Media Type`: unsupported request media type.
- `400 Bad Request` or `422 Unprocessable Content`: syntax/validation failures per contract.

Statuses should reflect **actual causes**; gateways should not turn every failure into `500`.

## 9. Gateway Rate Limiting vs. Service Business Quotas

**Rate limiting** caps request counts or bursts over time. **Business quotas** cap consumed domain value or allowances—such as daily exports, order counts, total refunded amount, or active inventory holds.

| Concept | Example | Where Authoritative Facts Live |
| --- | --- | --- |
| IP-level rate limit | Max X requests/second per source | Gateway / edge |
| OAuth client rate limit | X requests/minute per client | Gateway post-authentication |
| User/tenant rate limit | Caps per principal/organization | Gateway or service depending on design |
| Concurrent request cap | Caps in-flight requests | Both gateway and service to protect downstreams |
| Business quota | Max N data exports/day | Business service / quota owner |
| Financial limit | Max approved refund amount | Payment / Policy Service |
| Resource budget | Max 500 items per batch | Operation-owning service |

A request can **pass rate limits** yet **breach business quotas**.

~~~http
POST /v1/refunds HTTP/1.1
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "paymentId": "pay_517",
  "amountMinor": 90000000
}
~~~

The gateway sees an acceptable request rate; only Payment Service knows refund caps, remaining refundable balances, and approval rules.

### IP-Only Rate Keys Are Insufficient

- Multiple users share corporate/mobile NAT IPs.
- Callers rotate IPs or use distributed networks.
- One client app serves thousands of end users.
- A single user across multiple tenants can have differing plan quotas.

Therefore, once a trusted principal exists, key rate limits by **client/user/tenant/route** suited to the goal. Keep IP as a pre-auth anti-abuse signal rather than sole business identity.

## 10. Designing Consistent `429` and `Retry-After` Responses

Example gateway throttle response:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/rate-limit-exceeded",
  "title": "Request limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED"
}
~~~

- `429` notifies the caller they exceeded limits.
- `Retry-After` **may** advise when to retry; it is optional on `429`.
- `30` denotes 30 seconds; HTTP also allows valid HTTP-dates.
- Problem Details bodies add context without replacing HTTP statuses/headers.

### Avoid Lumping Every Limit Under One Vague Code

A "two exports per day per customer" quota may use `429` or a published business-limit error code/status. Clients must be able to distinguish:

1. Will slowing down and retrying help?
2. Must they wait until the next quota reset?
3. Do they need a quota increase or higher permissions?
4. Should they reuse the same idempotency key on retry?
5. Can they look up an already-created job?

When multiple layers emit `429`, align `type`/`code` definitions and headers so clients never encounter conflicting contracts.

## 11. Distributed Limits Need Consistent Semantics

Across multiple gateway instances:

~~~text
Gateway A: quota count = 80
Gateway B: quota count = 10
Gateway C: quota count = 15
~~~

Independent per-node counters allow callers spread across nodes to exceed intended totals.

Architectural choices:

- Central or distributed counters with appropriate consistency guarantees.
- Token buckets / leaky buckets matching the contract.
- "Best effort" edge limits for infrastructure safety paired with strict quotas in the domain-owning service.
- Priority lanes for critical calls; starvation guards.
- Clear fallback rules when counter stores become unreachable: block, soft-limit, or degraded mode.

No single consistency level fits every limit. **DDoS filtering** tolerates approximate edge counts, whereas **monetary/entitlement quotas** demand atomic accounting or tighter reconciliation.

### "Fail Open" Cannot Be the Universal Default

If a quota service goes down, blindly approving unlimited payments is dangerous. Conversely, a soft limit on public catalog reads might fall back locally to preserve availability.

Define **fail-open vs. fail-closed per control, risk level, and privilege**; never skip authorization if a policy service hiccups merely to avoid `503`.

## 12. Gateway Route Policies and Method-Level Permissions

An API may publish:

~~~text
GET    /v1/orders/{id}                → orders:read
PATCH  /v1/orders/{id}                → orders:write
POST   /v1/orders/{id}/confirmations  → orders:confirm
POST   /v1/refunds                    → refunds:create
~~~

The gateway blocks undefined routes/methods and tokens missing coarse scopes. Treat this strictly as **coarse-grained authorization**.

The service still checks:

- May this user view `ord_517`?
- May they edit `deliveryNote` only, or also amounts?
- Is the order `draft` or `fulfilled`?
- Is four-eyes approval required (approver ≠ creator)?
- Are monetary/domain budgets already exhausted?

### Do Not Confuse `OPTIONS` with CRUD Permissions

`OPTIONS` handles CORS preflights. Permitting a valid preflight **never authorizes** the actual `PATCH`. Gateways may handle CORS preflights per policy while the API still enforces authentication and authorization on actual requests.

### `HEAD` and `GET`

If `HEAD` is supported, responses omit bodies yet still leak resource existence via status codes and headers. Never skip authorization merely because `HEAD` returns no JSON.

## 13. CORS and CSRF: Two Separate Concerns

**CORS** is a browser mechanism limiting how JavaScript on one origin reads responses from another origin based on server headers. It **is not authentication** and never stops non-browser callers.

Gateways may centralize general CORS headers:

~~~http
Access-Control-Allow-Origin: https://sales.example.com
Vary: Origin
~~~

When permitting cross-origin credentials, enforce browser rules strictly and avoid reflecting arbitrary origins. Never combine `Access-Control-Allow-Origin: *` with credentialed requests requiring allow-credentials; CORS is not user access control.

**CSRF** exploits browsers auto-attaching ambient credentials (such as cookies) on requests triggered from unintended contexts. Apply tailored defenses:

- `SameSite`/`Secure`/`HttpOnly` cookies per use case.
- CSRF tokens or trusted `Origin`/`Referer` checks where appropriate.
- Method discipline and zero state mutations on `GET`.
- Independent session and resource authorization.

Bearer-token-only APIs explicitly attaching headers in JS face a different CSRF model than cookie-based APIs; **never assume every API needs identical CSRF controls**. Gateways can check some signals, while services protect business operations and never mistake CORS for authorization.

## 14. HTTP Parsing and Canonicalization Must Match Across Layers

Gateways and backends often use different HTTP stacks. Disagreements on paths, percent-encoding, duplicate headers, transfer framing, or compression allow requests to pass gateway checks while meaning something else to the backend.

Design risks to audit:

- Percent-encoded paths, encoded slashes, and dot segments.
- Duplicate query parameters and parser selection rules.
- Duplicate headers, header sizes, and value folding.
- `Content-Length` vs. `Transfer-Encoding` handling across proxies and backends.
- `Host`/authority headers used in upstream routing.
- Unicode characters and normalization when used as identifiers.
- Declared `Content-Type` vs. how the backend parser actually decodes the body.

### Normalization Contract

If the gateway normalizes URIs, the backend must agree on **canonical resource identity post-decoding**. Never allow parser discrepancies to bypass scopes, tenants, or policies.

Two paths:

~~~text
/v1/users/caf%C3%A9
/v1/users/cafe%CC%81
~~~

may become identical under Unicode NFC username rules, yet HTTP paths alone do not make them identical resources. When usernames appear in URIs, define canonicalization once rather than letting gateways and backends diverge.

### Reject Ambiguity Rather Than Guessing

Gateways should reject malformed or ambiguous HTTP messages per protocol rules. Keep proxy–backend configurations aligned against **request smuggling / desynchronization**. Protocol-level alignment cannot be patched with a JSON body regex.

## 15. mTLS and Service-to-Service: Protect Internal Hops Too

Beyond the public edge, internal hops also need a clear trust model.

~~~mermaid
flowchart LR
    G["API Gateway"] -->|"mTLS / private authenticated channel"| O["Orders Service"]
    O -->|"workload identity + scoped token"| I["Inventory Service"]
    I --> D[("Inventory DB")]
~~~

Some architectures use service-mesh mTLS; others use per-API tokens, or both.

Distinguish:

- **Transport identity:** peer connection authenticated by certificate/network controls.
- **API principal:** token/context intended for the resource server.
- **Business authorization:** caller permitted to act on specific resources/tenants.

mTLS does not automatically prove the original end user owns an order. Conversely, a scoped user token does not guarantee the internal channel itself is authenticated.

### Never Forward Wrong-Audience Tokens

If a client token targets `orders-api`:

~~~json
{
  "aud": "orders-api",
  "scope": "orders:confirm"
}
~~~

Orders Service should not blindly forward that token to Inventory expecting Inventory to accept it. Downstream services need credentials scoped to **Inventory API**, or a governed delegation/token-exchange mechanism when user context must travel downstream.

### Gateway Bypass Is a Critical Vulnerability

If Orders Service trusts `X-Authenticated-User` from the gateway while a backend port is reachable directly, attackers bypass authentication completely. Lock down internal ingress, verify peers, networks, workloads, and context, and test explicitly for bypass paths.

## 16. Anti-Replay and Idempotency: Gateway Sees Requests; Service Knows Effects

Payment creation requests can repeat due to client retries after timeouts. The gateway sees two similar HTTP messages, yet rarely knows:

- Did the first call commit a database transaction?
- Which user/tenant/operation owns an idempotency key?
- Did an identical key carry a different **business intent**?
- Was an order or refund already created?
- Did side effects across DBs, queues, and payment providers complete?

### Sample Write Request with Idempotency Key

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: order-7821

{
  "customerId": "cus_104",
  "items": [{"sku":"SKU-RED-01","quantity":2}]
}
~~~

The gateway can throttle request bursts, yet **Orders Service / the operation owner** must enforce deduplication atomically where side effects persist.

A sound design defines:

1. Key scoping by principal, tenant, and operation.
2. What matching key + matching payload returns.
3. How matching key + mismatched payload is rejected.
4. Transactions/unique constraints preventing race conditions.
5. TTLs, retry budgets, and post-timeout reconciliation.
6. Idempotency/compensation limits across third-party side effects.

### Never Assume `504` Means No Order Was Created

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders Service
    participant D as Database
    C->>G: POST /orders + key=order-7821
    G->>O: Forward request
    O->>D: Write ord_517
    D-->>O: COMMIT succeeded
    Note over G: Upstream timeout
    G-->>C: 504 Gateway Timeout
    C->>G: Retry same key/payload
    G->>O: Forward within budget
    O-->>G: Return idempotent outcome
    G-->>C: Contracted response
~~~

The gateway knows **its wait timed out**, not whether the backend transaction committed. Never put "on 504, generate a fresh key and retry" inside SDKs.

## 17. Propagating Deadlines and Timeouts Across Layers

Suppose:

~~~text
Client deadline: 5 seconds
Gateway timeout: 4 seconds
Orders Service downstream timeout: 10 seconds
Inventory Service: can run for 8 seconds
~~~

After the gateway times out, backends can keep burning resources needlessly. Good design aligns **end-to-end time budgets and operation-appropriate deadlines**.

| Component | Responsibility |
| --- | --- |
| Client | Picks UX-appropriate deadlines and treats write timeouts as unknown outcomes |
| Gateway | Bounds hops, aborts hung calls, returns proper infra errors |
| Service | Computes remaining budget, sets DB/downstream timeouts, cancels safely |
| Downstream | Honors deadlines from trusted context rather than running endlessly |
| Long workflows | Moves to async jobs when exceeding synchronous HTTP budgets |

Propagate deadlines via verified internal context rather than trusting an Internet client's `X-Deadline` header. **Never let clients extend server limits arbitrarily.**

### Distinguishing Timeout Errors

- `408 Request Timeout`: server did not receive the complete request in time per HTTP semantics.
- `504 Gateway Timeout`: gateway/proxy did not receive a timely upstream response.
- `503 Service Unavailable`: temporary overload or maintenance.
- Client socket timeout: may yield **no HTTP response/status at all**.

Never collapse every timeout into `500 Internal Server Error`; clients need clear causes to retry or reconcile safely.

## 18. Backpressure and Circuit Breakers: Who Protects Downstreams?

One request passing the gateway can fan out to five backends, multiplying resource usage.

~~~text
1 client request
→ Orders Service
→ Inventory + Pricing + Promotion + Payment + Fraud
→ Multiple databases/queues
~~~

The gateway caps total requests/second, yet the backend understands **fan-out and true cost**. Therefore apply:

- Concurrency caps per expensive operation or resource.
- Bounded queues and backpressure.
- Per-downstream timeouts within overall deadlines.
- Circuit breakers when dependencies fail continuously.
- Bulkheads/isolation so slow operations cannot starve critical flows.
- Conditional load shedding during overload.
- Retries with **exponential backoff/jitter** and attempt budgets.

### Multi-Layer Retry Storms

If client, gateway, and backend each retry 3 times independently, one initial failure multiplies downstream attempts exponentially. Define **which layer retries which requests within a shared attempt budget**.

Never auto-retry non-idempotent writes solely because status is `5xx`. When circuit breakers trip, fail fast cleanly with proper telemetry.

## 19. Caching: Gateways Can Leak Data Even When Backends Are Correct

Gateways/CDNs can cache responses:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <token-usr_17>
~~~

If a response served to `usr_17` gets cached by URI alone and returned to `usr_91`, a backend with flawless authorization still suffers a data breach.

### Dividing Caching Duties

**Business services** decide:

- Is this data cacheable?
- Does it vary by user, tenant, role, locale, or content negotiation?
- What staleness window is acceptable?
- When do state/permission changes require invalidation?

**Gateway / cache layers** enforce:

- `Cache-Control` headers and HTTP cache rules.
- Scoped cache keys if private caching is explicitly supported.
- Never sharing authenticated responses unless conditions strictly permit.
- Never caching error bodies or sensitive data contrary to policy.

Private APIs may emit:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_517",
  "status": "confirmed"
}
~~~

`no-store` prevents compliant caches from storing sensitive responses; avoid applying it mechanically to public catalog endpoints. In architectures using `Authorization`, follow HTTP shared-cache rules strictly instead of stripping headers and hoping caching stays safe.

## 20. Proxy-Injected Headers Need Provenance Rules

Gateways commonly add:

~~~text
X-Request-Id
X-Forwarded-For
X-Forwarded-Proto
Forwarded
X-Authenticated-Subject
X-Authenticated-Tenant
~~~

These are **example names**, not all mandatory standards. External clients can spoof many of these unless the gateway strips or overwrites them.

### Rules to Define

- Which headers are accepted from the Internet?
- Which headers must be stripped/overwritten at the edge?
- Which proxy chain is trusted when deriving client IP?
- Are client request IDs preserved or regenerated?
- What format, authentication proof, and version govern internal context?
- May the backend authorize from this context or use it solely for telemetry?
- If expected headers are missing, does the backend fail closed or re-authenticate?

Notably, **request IDs and trace IDs are not authorization proof**. They serve observability, never user/session/workload identity.

### IPs in Forwarded Headers Are Not Self-Certifying

A caller can inject `X-Forwarded-For`. Enforcing "only office IPs may export" from unverified headers lets attackers spoof freely. Verify trusted proxy chains, actual peer socket addresses, and header-acceptance rules.

## 21. Protecting Uploads, URLs, and External Integrations

Some inputs trigger **server-side outbound calls or file parsing** where gateways lack full visibility.

### Server-Side Request Forgery (SSRF)

Example document import:

~~~json
{
  "documentUrl": "https://files.partner.example/document.pdf"
}
~~~

When the backend fetches URLs, enforce:

- Allowed schemes, hosts, and ports.
- Blocks on metadata services, internal networks, and disallowed ranges.
- Re-checking destinations after redirects.
- Size, content-type, and download-time caps.
- Controlled egress networking and DNS resolution.
- Zero internal credentials attached to caller-directed fetches.
- Audits and caller/operation rate limits.

A gateway can validate `documentUrl` schema, yet usually **cannot verify the final destination after DNS and redirects**. The fetching service must guard its own egress.

### File Uploads

On `POST /v1/attachments`, the gateway bounds body size; the service checks:

- Actual file type, not just extensions or client `Content-Type`.
- Decompressed sizes and archive entry counts.
- Risk-tiered content scanning and quarantined staging.
- Non-execution, never opening as code/templates.
- Safe filenames/paths preventing traversal.
- Tenant/resource download authorization.
- Lifecycle deletion and storage quotas.

### Inbound Webhooks

For partner webhooks hitting your API:

- Gateway bounds IPs, rates, body sizes, and TLS.
- Handler **verifies webhook signatures/credentials per contract**, checks timestamps/nonces/replays, parses payloads, and authorizes event actions.
- Enforces event-ID idempotency to avoid duplicate processing.
- Never trusts `eventType=payment.completed` solely because it appears in JSON.

Webhook signatures often require hashing the **exact raw request body**; if a gateway normalizes or alters bodies before verification, signatures break. Define clearly where verification runs and which bytes are signed.

## 22. Standardizing Errors: Who Emits Statuses and Bodies?

Clients receive errors from three places:

1. **Edge / gateway** rejecting requests before the backend.
2. **Backend service** rejecting on validation, permissions, or business rules.
3. **Proxy / gateway** failing to get an upstream response after forwarding.

A solid contract lets clients distinguish these without knowing internal topology.

| Scenario | Typical Detector | Usually Appropriate HTTP Status |
| --- | --- | --- |
| Missing/invalid token | Gateway or service | `401` with `WWW-Authenticate` |
| Missing resource permission | Service | `403` or `404` concealment per policy |
| Unsupported route/method | Gateway/backend per routing | `404`/`405`, `405` with `Allow` |
| Oversized body | Gateway or service | `413` |
| Unsupported media type | Gateway or service | `415` |
| Invalid schema/input | Service or schema-aware gateway | `400`/`422` per contract |
| Order state conflict | Service | `409` |
| Rate limit | Gateway/service by key | `429`, `Retry-After` if available |
| Temporary service unavailability | Service/gateway | `503` |
| Gateway upstream wait timeout | Gateway | `504` |
| HTTP parsing/framing error | Edge/gateway | `400` or appropriate error |

### Problem Details Unifies Formatting

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
X-Request-Id: req_88b

{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Not permitted to perform operation",
  "status": 403,
  "code": "INSUFFICIENT_OBJECT_PERMISSION"
}
~~~

`type`/`title`/`status` follow Problem Details, while `code` is an API extension. Body error codes must never contradict the HTTP status.

### Do Not Promise Every Error Is JSON If the Gateway Cannot Guarantee It

WAFs and load balancers sometimes return HTML, plain text, or dropped sockets under overload. If your API promises `application/problem+json` on all public errors, configure and test every error-emitting component—not just backend controllers.

Clients should still fall back cleanly on **actual HTTP status codes** when bodies fail schema checks or responses drop.

## 23. Information Security in Error Responses and Logs

Errors themselves can leak data:

~~~json
{
  "status": 403,
  "detail": "Order ord_901 belongs to org_b and customer victim@example.com"
}
~~~

When callers cannot view `ord_901`, omit such details. Gateways handle generic errors, while **backends know which attributes are sensitive per object and tenant**.

### Log Enough to Investigate Without Keeping Credentials

Prefer:

~~~json
{
  "requestId": "req_88b",
  "route": "POST /v1/orders",
  "principalKind": "partner-application",
  "tenantRef": "org_a",
  "decision": "deny",
  "reasonCode": "INSUFFICIENT_OBJECT_PERMISSION",
  "origin": "orders-service"
}
~~~

Never log verbatim:

- Bearer tokens, API keys, client secrets, or session cookies.
- Passwords, OTPs, or webhook signatures.
- Full bodies containing phone numbers, addresses, or payment info unless strictly required.
- Raw `Authorization` headers or secret-bearing signed URLs.
- Stack traces or SQL exposing internals in client responses.

Even when logging minimal IDs for tracing, enforce log access controls and retention rather than assuming correlation IDs carry zero privacy sensitivity.

### Distinguish Traces from Permission Audits

A trace ID links distributed spans; it **grants no permission** to read logs. Permission audit events record subject, operation, resource/tenant, and decision from trusted sources—distinct from aggregate gateway metric counters.

## 24. Secrets and Credentials: The Gateway Cannot Hold Everything

Gateways manage TLS certs, token-verification keys, upstream credentials, or routing API keys. Services manage DB passwords, payment keys, or workload certs.

Each owner must enforce:

- Secure secret storage with scoped retrieval access.
- Provisioning, rotation, expiration, and revocation lifecycles.
- Zero secrets committed to repos or container images.
- Zero secrets exposed in debug endpoints or metrics.
- Graceful key rollovers without breaking active valid clients.
- Least-privilege credentials per workload.

If Orders Service calls Payment API, **never store payment credentials on the public gateway** just because "security lives at the gateway" unless formally designed and safeguarded that way. No single component should hold every secret unnecessarily.

## 25. Protecting Webhooks, Queues, and Asynchronous Tasks

Gateways guard HTTP ingress, yet **message queues are not HTTP gateways**. When an order request enters a queue for async fulfillment, consumers must still validate context.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders API
    participant Q as Queue
    participant W as Fulfillment Worker
    C->>G: POST /orders + token + key
    G->>O: Request passed edge checks
    O->>O: Object auth + business validation
    O->>Q: Publish recorded job/event
    O-->>C: 202 Accepted / job ID
    Q->>W: Deliver message (may repeat)
    W->>W: Verify origin + idempotency + resource check
    W-->>Q: Ack upon valid handling
~~~

Key reminders:

- Producers must be authorized to publish jobs/events.
- Messages are not infallible truth merely for coming off an internal queue.
- Consumers must handle **redeliveries**, stale messages, schema mismatches, version skew, and tenant mismatches.
- Avoid placing long-lived user access tokens in messages without explicit security design.
- Workers use dedicated workload identities for downstream calls.
- When permissions can change between enqueue and execution, define **when authorization is re-evaluated**.
- Never treat `202 Accepted` as completed work.

This underscores a core rule outside gateways: **abuse defense and authorization must follow the data flow**, never stopping at the HTTP edge.

## 26. Designing an Endpoint "Protection Contract"

Every endpoint deserves a verifiable policy table:

| Attribute | Example for `POST /v1/orders` |
| --- | --- |
| Entry points | Strictly via defined public gateway |
| TLS | Edge HTTPS; internal hops protected |
| Authentication | Valid bearer token / partner credential per profile |
| Audience | `orders-api` |
| Coarse scope | `orders:create` |
| Authorization | Caller permitted to create orders for valid tenant/customer |
| Content-Type | `application/json` |
| Byte limit | e.g., 256 KiB request body |
| Parsed limit | e.g., max 100 line items |
| Rate limit | e.g., client/tenant rate with explicit burst |
| Business quota | Partner contract limits and order caps |
| Idempotency | Key scoped by tenant/client/operation |
| Deadline | Per published time budget |
| Error contract | `400/401/403/409/413/415/422/429/503/504` |
| Audit / logs | Request ID, verified principal, operation, outcome |
| Fallback | Incomplete by deadline → reconcile via key |

The numbers above are **design examples**, not universal defaults. Tune contracts to live traffic, backend limits, data sensitivity, and partner SLAs.

### Why Explicit Ownership Matters

If a request fits byte limits yet has 150 items:

- The gateway may miss item counts if it skips JSON parsing.
- Orders Service must return the contracted validation error.

If an IP is blocked before reaching the backend:

- Orders Service has zero logs for that call.
- The gateway must provide telemetry and reconciliation support.

If a caller submits another tenant's order ID:

- The gateway lacks object ownership data.
- Orders Service must deny it even though the gateway logged "authenticated."

## 27. Middleware Example: Trusted Context and Object Authorization

Python pseudocode highlighting **layered checks**:

~~~python
from dataclasses import dataclass

@dataclass(frozen=True)
class Principal:
    subject_id: str
    tenant_id: str
    scopes: frozenset[str]
    source: str

def trusted_principal(request) -> Principal:
    """
    Assumes deployment protects backend ingress.
    Must derive principal from a verified mechanism:
    verified token or protected internal assertion;
    NEVER read self-asserted X-User-Id and treat it as trusted.
    """
    ctx = request.verified_identity_context
    if ctx is None or ctx.audience != "orders-api":
        raise AuthenticationError()
    return Principal(
        subject_id=ctx.subject_id,
        tenant_id=ctx.tenant_id,
        scopes=frozenset(ctx.scopes),
        source=ctx.trusted_source,
    )

def can_cancel_order(principal: Principal, order) -> bool:
    if "orders:cancel" not in principal.scopes:
        return False
    if order.tenant_id != principal.tenant_id:
        return False
    if order.status not in {"draft", "confirmed"}:
        return False
    if not order.can_be_cancelled_by(principal.subject_id):
        return False
    return True

def cancel_order(request, order_repository):
    principal = trusted_principal(request)
    order_id = request.path_params["orderId"]

    # Query within verified scope, not solely by client-supplied ID.
    order = order_repository.find_for_tenant(
        tenant_id=principal.tenant_id,
        order_id=order_id,
    )
    if order is None:
        raise NotFoundOrConcealedError()

    if not can_cancel_order(principal, order):
        raise ForbiddenError()

    # Real operation also needs transaction/concurrency/idempotency,
    # commit-time state rechecks, and auditing.
    return order_repository.cancel_conditionally(
        tenant_id=principal.tenant_id,
        order_id=order_id,
        expected_version=order.version,
    )
~~~

This is **educational pseudocode, not runnable directly**: exceptions, context objects, repositories, and `can_be_cancelled_by` are unimplemented placeholders. It does not replace production auth/authorization libraries.

### What the Gateway Still Handles Upstream

- TLS and HTTP request validity.
- Route/method checks, size/rate caps, and coarse token checks per design.
- Stripping/overwriting client-supplied identity headers.
- Attaching request/correlation IDs and securely propagating context.
- Rejecting overloaded or unsupported traffic early.

### What the Service Must Never Skip

- Tenant- and permission-scoped resource lookups.
- State, relationship, and field rules.
- Concurrency and idempotency on side effects.
- Response data filtering and auditing.

Never write `if request.headers["X-User-Id"] == order.ownerId` when headers originate from an untrusted zone.

## 28. OpenAPI Example: Expressing Observable Protections

An OpenAPI 3.0.3 excerpt:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT

paths:
  /v1/orders:
    post:
      summary: Create order
      description: >
        Requires a token scoped to Orders API.
        Resource server enforces tenant/customer permissions and
        business rules; gateway enforces traffic and body limits.
        Requests support Idempotency-Key per separate contract.
      security:
        - bearerAuth: []
      parameters:
        - in: header
          name: Idempotency-Key
          required: false
          schema:
            type: string
            maxLength: 128
          description: >
            Deduplication key scoped by principal/tenant/operation.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [customerId, items]
              properties:
                customerId:
                  type: string
                items:
                  type: array
                  minItems: 1
                  maxItems: 100
                  items:
                    type: object
                    required: [sku, quantity]
                    properties:
                      sku:
                        type: string
                      quantity:
                        type: integer
                        minimum: 1
      responses:
        '201':
          description: Order created
        '400':
          description: Invalid syntax or format
        '401':
          description: Unauthenticated or invalid credential
        '403':
          description: Missing permission on target object
        '409':
          description: State or idempotency conflict per contract
        '413':
          description: Body exceeds limit
        '415':
          description: Unsupported media type
        '422':
          description: Payload fails business rules
        '429':
          description: Published rate or quota exceeded
        '503':
          description: Temporarily unavailable
        '504':
          description: Gateway timed out waiting on upstream
~~~

This is an **illustrative excerpt**, omitting full response schemas, Problem Details, OAuth scope models, WAF configs, and concrete thresholds. OpenAPI documents the API contract; **it never configures gateway policies or enforces backend authorization**.

`bearerFormat: JWT` is merely a documentation hint; services must still verify tokens against issuer, profile, and audience. Never assume "all Bearer tokens are JWTs" universally.

## 29. Case Study: B2B Partner Order Creation API

**Context:** Partner ERP connects to Orders API within `org_a`. Bots occasionally flood endpoints, valid clients send large batches, and the backend calls Inventory to reserve stock. The goal is blocking abuse without dropping legitimate orders or opening cross-tenant leaks.

### Architectural Decisions

**Gateway owns:**

- Public TLS and route allowlist.
- Partner authentication per profile, audience, and coarse scopes.
- Properly keyed IP/client/tenant rate limits once principal is known.
- Header/body bounds; rejecting invalid HTTP framing.
- CORS if browsers call endpoints and need cross-origin access.
- WAF/bot screening per risk policy.
- Correlation IDs and structured infra errors where possible.

**Orders Service owns:**

- Verifying customer and order belong to `org_a`.
- Schema, item limits, positive quantities, and product rules.
- Per-partner order quotas and resource authorization.
- Intent-based idempotency, transactions, and outbox.
- Orchestrating Inventory calls and rollback/compensation.
- Business `409/422/403` errors and auditing.
- Fan-out bounds, deadlines, backpressure, and external side effects.

**Inventory Service owns:**

- Authenticating `orders-api` or Inventory-scoped tokens.
- Permission to hold stock in contracted warehouses/tenants.
- Atomic stock checks and updates.
- Hold idempotency and anti-replay checks.
- Telemetry for out-of-stock vs. overload reasons.

### Happy Path and Error Flow

~~~mermaid
sequenceDiagram
    participant P as Partner ERP
    participant G as API Gateway
    participant O as Orders Service
    participant I as Inventory Service
    P->>G: POST /orders + token + key
    G->>G: TLS/auth/route/rate/body checks
    G->>O: Protected principal context + request
    O->>O: Validate + tenant/object auth + quota
    O->>I: Reserve stock with scoped credential
    I->>I: Workload auth + inventory policy
    I-->>O: Reservation result
    O->>O: Persist order idempotently
    O-->>G: 201 Created
    G-->>P: 201 Created
~~~

Invalid tokens receive `401` at the gateway without reaching the service. A `customerId` belonging to `org_b` gets `403`/`404` from Orders Service per policy. Excessive speed gets `429` at the gateway. Insufficient stock yields a consistent domain error from Orders Service. On gateway `504` after backend commit, the partner reconciles using the idempotency key.

### Verify Using Both Telemetry Sources

- Gateway: blocked/throttled calls, routes, client IDs, upstream latency.
- Orders/Inventory: authorization decisions, business quotas, reservation states, transactions.

Never rely solely on a gateway `2xx` dashboard to declare orders healthy.

## 30. Responsibility-Split Test Matrix

Contract/integration suites should verify both edge-blocked requests and requests that **pass the edge yet must be rejected by the backend**.

| Test | Expected Detecting Layer | What to Assert |
| --- | --- | --- |
| Missing token | Gateway or auth owner | `401` and appropriate challenge |
| Wrong-audience token | Gateway/service per model | Rejected for other APIs |
| Valid token, other tenant's order ID | Orders Service | `403`/`404`, zero data leaked |
| User with `orders:write` edits sensitive field | Orders Service | Field-level denial |
| Unpublished method/route | Gateway/backend routing | Right status and headers |
| Body exceeds byte cap | Gateway or first body reader | `413` without overloading backend |
| Deeply nested JSON post-decompression | Backend parser | Bounded without crashing |
| `quantity=0` | Orders Service | Field-specific validation error |
| Excessive request speed | Gateway | `429` / `Retry-After` if available |
| Within rate yet exceeds daily quota | Orders Service | Quota denied per contract |
| Multiple gateway nodes | Distributed limiter | Limits not bypassed unpredictably |
| Gateway loses counter store | Gateway policy | Expected fallback mode runs |
| Client spoofs `X-User-Id` | Gateway/backend boundary | Impersonation blocked |
| Direct backend call bypassing gateway | Network/service ingress | Auth cannot be bypassed |
| Orders token sent to Inventory | Inventory | Wrong audience rejected |
| `504` after Orders commit | Gateway and Orders | Same-key retry causes zero duplicates |
| Multi-layer retry storm | Gateway/service | Attempt budget enforced |
| Cache sharing URI across users | Gateway/cache | Previous user's response never leaked |
| SSRF URL pointing inside VPC | Import service / egress | Blocked per egress policy |
| Webhook with bad signature | Webhook handler | Event ignored |
| Queue redelivers message | Consumer | Zero duplicate effects |
| WAF returns HTML error | SDK/client | Graceful fallback |
| `401` missing `WWW-Authenticate` | Error contract | Missing challenge caught |
| Gateway changes encoded path parsing | End-to-end | No route/authz bypass |
| Auth policy service outage | Gateway/service | Risk-appropriate fail mode |
| Bulk export spanning tenants | Business service | Permissions filtered ahead of pagination/export |
| Secrets in logs | Telemetry pipeline | Redaction and retention verified |

### Test Through Public Endpoints and Service Ingress

Unit tests inside Orders Service will never catch broken WAF rules, cache leaks, or stripped headers at the gateway. Calling only the gateway will not prove the backend checks object IDs. Test:

1. Public Internet routes through official ingress.
2. Internal gateway-to-service hops, including peer/context authentication.
3. Service-to-service calls with distinct audiences and permissions.
4. Error paths: gateway timeouts, service timeouts, overload, policy-service outages.
5. Invalid tenant/data combinations even with valid tokens.
6. Latency and throughput under realistic protections enabled.

Never run overload attack tests against production without approved environments and safeguards. Use fixtures and bounded traffic per approved test plans.

## 31. Observability: Aligning Metric Meanings

A layered defense must answer:

- How many requests were rejected **before the backend**?
- How many reached the backend yet failed **resource authorization**?
- Which routes trigger `429` most often?
- How many `504`s occurred on already-committed transactions?
- What are CPU/DB/queue metrics when limits fire?
- Did any client's `403` rate jump right after a policy change?
- Is any service reachable via a bypass path?
- Are WAF false positives separated from real validation errors?

### Distinct Events Must Stay Distinct

| Event | Layer | Interpretation |
| --- | --- | --- |
| `edge.rate_limited` | Gateway | Dropped by limit before backend |
| `edge.waf_blocked` | WAF | Blocked by rule/risk signal |
| `auth.token_invalid` | Auth layer | Invalid credential |
| `orders.object_access_denied` | Orders | Token may be valid yet lacks resource rights |
| `orders.validation_failed` | Orders | Invalid body/business logic |
| `orders.duplicate_key_replayed` | Orders | Already-processed idempotency key replayed |
| `gateway.upstream_timeout` | Gateway | Wait timed out; backend state possibly unknown |

Never build a "security incidents" chart from raw `4xx` counts that lump valid client `400` bugs together with unauthorized `403` attempts.

### Telemetry Also Requires Privacy

Log route templates rather than PII-bearing paths where possible. Omit tokens, full URLs with secret queries, sensitive bodies, or high-cardinality metric labels. Use request IDs and strictly governed audits for reconciliation.

## 32. Changing One Layer Can Break the Whole Contract

Seemingly "gateway-only" changes impact clients and services:

- Lowering body limits causes previously valid requests to get `413`.
- Adding WAF rules triggers false positives on SKU codes or Unicode.
- Changing header stripping breaks backend auth context.
- Altering CORS blocks browser response reads.
- Tightening timeouts turns slow writes into frequent `504`s.
- Switching rate keys from client to IP locks out users behind NAT.
- Enabling caching on private routes leaks data.
- Adding URI rewrites breaks routes or signature verification.
- Changing JWT issuer/audience policies invalidates existing tokens.

Service-side changes also affect gateways:

- Adding endpoints without registering gateway routes, scopes, or rate limits.
- Expanding post-parse payload size unbeknownst to the edge.
- Adding expensive batch operations under cheap read rate limits.
- Changing backend error structures so gateway handlers emit wrong `Content-Type`s.
- Renaming services or mTLS identities without updating upstream policies.

### Recommended Change Workflow

1. Update the **responsibility matrix** and endpoint contract ahead of deployment.
2. Add tests guarding the right layer.
3. Verify backward compatibility with older SDKs/clients.
4. Test in staging with live gateway/WAF/mTLS/caches enabled.
5. Roll out via percentage/canary watching false positives, latency, and auth errors.
6. Keep safe rollbacks without opening critical security holes just to keep traffic flowing.
7. Align logs and correlation IDs to trace where rejections happen.

Never treat gateway security and business-service security as two isolated backlogs.

## 33. Common Misconceptions

| Misconception | Why It Is Wrong | Fix |
| --- | --- | --- |
| "With a gateway, backends need no authorization." | Gateways lack full object/state visibility | Services enforce resource permissions |
| "A WAF makes all input safe." | WAFs miss SQL/SSRF/business-logic flaws | Defense in depth, safe coding |
| "Secured backend means gateway needs no rate limits." | Backends still absorb bad traffic | Edge limits and backpressure |
| "Scoped token can read any record." | Scopes do not prove tenant/relationships | Object-level authorization |
| "`X-User-Id` definitely came from the gateway." | Clients can spoof headers | Strip/overwrite and verified context |
| "Internal services need no auth." | Lateral movement and bypasses happen | Workload identity and least privilege |
| "mTLS grants end-user rights." | mTLS only authenticates transport peers | Separate business authz |
| "CORS is access control for all callers." | CORS governs browser response reading | Real authentication and authorization |
| "Capping compressed body size is enough." | Decompression can expand massively | Cap post-decompression/parse size |
| "IP equals user identity." | NAT/proxies and dynamic IPs | Key limits by principal when possible |
| "Rate limits equal monetary quotas." | Frequency differs from business value | Enforce quotas at domain owner |
| "`429` always has `Retry-After`." | Header is optional | Client backoff fallbacks |
| "Gateway may retry all `5xx`." | Multiplies side effects and storms | Retry budgets and idempotency |
| "`504` means backend didn't write." | Commit may already have occurred | Reconcile and reuse same keys |
| "Storing idempotency keys at gateway suffices." | Gateway does not own DB transactions | Operation owner deduplicates atomically |
| "Okay to cache user `200` responses." | Shared caches leak across tenants | Auth-aware cache policies and keys |
| "Checking upload extension is enough." | Content can differ and exploit parsers | Scanning, parsers, quotas, isolation |
| "Gateway knows imported URLs are safe." | DNS/redirects/egress live in fetch service | Stop SSRF where outbound calls occur |
| "Valid webhook JSON implies trusted sender." | Anyone can send valid JSON | Verify signatures/credentials |
| "Unit testing each service suffices." | Bypasses, headers, caches, WAF span layers | End-to-end security tests |
| "Gateway edits never break API contracts." | Limits, statuses, and auth affect callers | Govern compatibility end-to-end |

## 34. Pre-Internet Exposure Checklist

- [ ] Mapped traffic from Internet through gateway to services and downstreams.
- [ ] Identified trust boundaries and **where context gets verified**.
- [ ] Backends cannot be called directly bypassing mandatory guards.
- [ ] Gateway strips/overwrites client-supplied identity headers.
- [ ] Tokens/context verified for issuer, audience, expiry, and profile per design.
- [ ] Services enforce object, tenant, relationship, and field permissions.
- [ ] Route/method allowlists and framing/header/body caps configured.
- [ ] Schemas and business validation live inside operation owners.
- [ ] WAF/bot rules tuned without replacing safe parsing or SQL parameterization.
- [ ] Limits cover post-decompression/parse size, batch counts, file size, and parser depth.
- [ ] Multi-layer IP/client/user/tenant rate limits distributed with explicit fallbacks.
- [ ] Business quotas and concurrency caps rely on more than raw request counts.
- [ ] Consistent contract across `429`, `Retry-After`, and `401/403/413/415/422/503/504`.
- [ ] `401` carries proper `WWW-Authenticate`; `405` carries `Allow`.
- [ ] CORS and CSRF match actual browser/credential models.
- [ ] HTTP parsing and URI normalization match across gateway, proxies, and backends.
- [ ] Internal hops use appropriate workload identities, mTLS, and token audiences.
- [ ] Service-to-service follows least privilege without forwarding wrong-audience tokens.
- [ ] Timeouts/deadlines aligned with retry budgets and backpressure.
- [ ] Writes use idempotency keys/transactions without assuming `504` rolled back.
- [ ] Caches never serve private responses across users/tenants.
- [ ] URL imports and file uploads checked at fetch/parse points against SSRF and parser exploits.
- [ ] Webhooks and queues verify origin, defend against replay, and run idempotent consumers.
- [ ] Logs exclude tokens, secrets, and unnecessary personal data.
- [ ] Audit/correlation trails identify who blocked what, why, and at which layer.
- [ ] Contract tests exercise public ingress and probe bypass routes.
- [ ] Gateway policies and service code are co-reviewed on route/limit/identity changes.

## 35. Scenario Practice

**Scenario A — Valid token, wrong tenant.**

The gateway verifies a JWT with scope `orders:read` and forwards `GET /orders/ord_901` to the backend. `ord_901` belongs to `org_b` while the user belongs to `org_a`. Who must block it?

**Hint:** Orders Service or a policy engine holding resource context must block it; the gateway can perform coarse checks yet cannot replace object authorization.

**Scenario B — Spoofed header.**

An Internet client sends `X-Authenticated-User: admin`, the gateway forwards it unchanged, and the backend allows admin actions. Where did the boundary break?

**Hint:** The gateway failed to strip/overwrite the header and the backend trusted unverified input; enforce verified context propagation and test bypasses.

**Scenario C — Compressed upload.**

The gateway caps bodies at 1 MiB; a client uploads a 100 KiB compressed file expanding to gigabytes. Which layer owns this?

**Hint:** The gateway bounds wire bytes, while the decompressing service/processor must cap decompressed size, entry count, and compute resources.

**Scenario D — Business quota.**

A client stays within 5 requests/minute, yet each request asks for huge refunds exceeding contractual caps. Why is gateway rate limiting insufficient?

**Hint:** Request rate differs from business quota; Payment Service must check amounts, refund history, and approval rules.

**Scenario E — Timeout after commit.**

The gateway returns `504` after the backend created the order. The client retries with a fresh key. What is the risk?

**Hint:** Duplicate creation. Services need atomic idempotency and reconciliation; gateways cannot prove rollbacks.

**Scenario F — Direct service call.**

Orders Service trusts `X-User-Id` from the gateway, yet pods accept direct ingress from another network. What protection is missing?

**Hint:** Network/service ingress restrictions and peer/context authentication; prevent gateway bypasses from forging principals.

**Scenario G — Caching.**

The backend returns properly authorized data for `usr_17`, yet the gateway caches by URI and serves it to `usr_91`. Where is the bug?

**Hint:** Cache policies/keys ignore auth/tenancy; backend correctness fails if an intermediary shares private responses.

**Scenario H — Webhooks.**

A schema-valid `payment.completed` JSON event hits a public endpoint and passes the gateway. Should the order update immediately?

**Hint:** No. The webhook handler must verify origin/signature, prevent replay, and verify business state.

**Scenario I — WAF false positives.**

After enabling a new WAF rule, customers fail to create orders because product codes contain unusual characters. Is turning off the entire WAF smart?

**Hint:** Not necessarily. Measure the rule, tune false positives vs. negatives, scope by route, and adjust from real traffic rather than stripping all protections.

**Scenario J — Retry storm.**

Client, gateway, and Orders Service each retry 3 times when Inventory saturates. What is the risk?

**Hint:** Multiplicative attempt amplification. Assign retry ownership, shared attempt budgets, jittered backoff, and circuit breakers.

**Scenario K — CORS.**

A disallowed origin's frontend cannot read responses, yet a CLI tool calls the API fine. Does that prove an auth bug?

**Hint:** No. CORS is browser-enforced; actual access control relies on server authentication and authorization.

**Scenario L — SQL injection.**

The gateway runs a WAF, while the backend concatenates `orderId` into a SQL string. Can parameter binding be skipped?

**Hint:** No. Services must use parameterized queries; WAFs can never guarantee every input variation is safe.

## Remember

**Gateways protect the ingress perimeter, yet do not own full business semantics.** They typically handle edge TLS/HTTP ingress, routing, coarse authentication, WAF, header/body/rate bounds, and infra errors. **Business services** must protect actual resources: tenants, permissions, lifecycles, validation, quotas, transactions, idempotency, response filtering, and downstream calls.

Never assume a request is safe just because it "came through the gateway," nor force backends to absorb raw DDoS floods just because "only services understand business rules." Map **trust boundaries**, assign clear control owners, secure context propagation, standardize error contracts, and test end-to-end across layers. When layers collaborate tightly, systems resist abuse while preserving contract fidelity, security, reliability, and integration ergonomics.
