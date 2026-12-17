# Secure gateway: Designing secure access gateways at trust boundaries

A multi-API, multi-tenant SaaS platform places an API gateway in front of internal services. The gateway verifies JWTs, applies rate limits, and forwards requests to backends. Engineering concludes "every API is secure because nobody can bypass the gateway." Yet an internal worker calls backends directly with broad service credentials; a legacy route remains reachable via another load balancer; a client-sent `X-Tenant-ID` header passes through the proxy unreplaced; and an export endpoint checks only a generic role without checking document ownership. **The gateway has rich security features, yet the enforcement boundary still leaks.**

**Secure gateway** is an architectural pattern placing shared controls at one or more **ingress/mediation points for data and command flows** across domains of differing trust. A secure gateway must **explicitly govern which traffic must traverse it, authenticate sources, canonicalize requests, apply appropriate policies, bound resources, control destinations, and propagate trustworthy context narrowly**. It never replaces backend business authorization.

This lesson belongs to the **Secure architecture patterns** chapter of the **Secure Design Principles** module (`SERVICE_NAME=SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`). The module emphasizes **least privilege, secure defaults, defense in depth, fail secure**, identifying trust boundaries, minimizing attack surface, and reviewing architectures prior to deployment. The assignment's `SPECIAL_NOTE` is empty, so no extra special scope applies.

**Learning objectives:** distinguish API gateways, reverse proxies, WAFs, service meshes/sidecars, and egress gateways; draw DFDs and threat models for north–south/east–west traffic; design TLS/mTLS, authentication, authorization context, per-tenant controls, request canonicalization, and bypass prevention; mitigate DoS/SSRF, protocol upgrades, caching, and logging leaks; build security invariants, requirements, tests, case studies, ADRs, and incident runbooks.

> **Core principle:** A gateway is **one control layer at a defined boundary**, not the sole source of truth for *all access permissions*. If alternate paths reach the backend or the backend trusts self-declared client headers, even a flawless primary gateway cannot stop bypasses.

## 1. What problems does a secure gateway solve?

An application exposes many entry points: browsers/mobile apps, partners, CLIs, webhooks, background jobs, GraphQL, gRPC, WebSockets, admin APIs, and service-to-service calls. If each service implements TLS, token validation, request sizing, quotas, and header trust independently, policies quickly **drift, miss routes, patch unevenly, or get bypassed**.

A gateway centralizes controls enforceable **consistently before traffic reaches backends**:

- **Network/protocol entry:** accept only defined hosts, routes, methods, protocols, and ports.
- **Peer/client authentication:** verify connections, tokens, sessions, API keys, or client certificates per caller class.
- **Coarse-grained authorization:** restrict applications/routes/actions at the granularity the gateway reliably knows.
- **Identity propagation:** construct downstream context from trusted sources rather than forwarding self-claims as fact.
- **Admission/resource controls:** rate limits, body/decompression budgets, concurrency caps, backpressure, timeouts.
- **Traffic security:** TLS/mTLS, upstream certificate validation, header stripping, protocol normalization.
- **Egress governance:** restrict outbound destinations, defend against SSRF, govern payloads/recipients, and audit transfers where required.
- **Observability:** request/action correlation, policy decisions, traffic anomalies, saturation/denials.

### What a gateway cannot determine on its own

Gateways typically **lack authoritative data** to decide whether user A may edit invoice 42 belonging to tenant B, which files carry legal holds, current field-level rules, whether a transaction committed, or whether a callback genuinely came from a registered provider. Hence, **backend PEPs** must verify action/resource/tenant/state where execution occurs.

### Decision scope examples

| Request | What gateway can check | What backend/domain must check |
| --- | --- | --- |
| `GET /documents/42` | Valid JWT, allowed route, request size, quota, trusted principal | Which tenant owns document 42, read rights by owner/classification |
| `POST /invoices/42/approve` | Authn, route/method, verified step-up signal if designed | SoD, amount/state/version/tenant, zero unauthorized side effects |
| `POST /export` | Allowlisted endpoint, caller tier, byte/concurrency caps, egress policy | Exact rows/fields/purpose/recipient and scoped output issuance |
| `GET /health/public` | Open route, low-cost admission, anti-abuse | Prevent exposing internal metadata |
| `POST /webhooks/payment` | Body size, source/network constraints, authenticity contract | Idempotency, event ownership, replay/ordering, ledger state |

**The gateway decides what it knows with high confidence; the domain decides what requires business semantics.** Never cram all authorization into one route-regex file merely to call it centralized security.

## 2. Many forms of secure gateways

| Component | Typical role | Does not inherently provide |
| --- | --- | --- |
| **L4 load balancer** | Forwards connections by IP/port, availability | Understanding of paths/actions/tenants or business authz |
| **L7 reverse proxy** | Host/path routing, TLS, headers, buffering | Identity/policy unless configured and verified |
| **API gateway** | Authn, API keys, quotas, route policies, transforms | Object-level authorization and side-effect controls |
| **WAF** | Detects/blocks select payload/protocol/rule patterns | Does not catch all abuse; does not replace policies |
| **CDN/edge** | Caching, DDoS absorption, edge TLS | Does not automatically know which private data may be cached/served |
| **Service mesh proxy/sidecar** | Workload mTLS/identity, inter-service traffic policies | Business authorization when checking peer service alone |
| **Egress gateway/proxy** | Governs outbound destinations, HTTP/S/TLS policies, audit | Does not prove vendors are authorized to receive the data |
| **Application BFF** | Client-tailored APIs, session handling, response shaping | Cannot excuse omitting domain/backend PEPs |
| **Identity-aware proxy** | Authenticates users/sessions in front of apps | Resource ownership or step-up semantics if absent |

Systems may combine **CDN -> WAF -> public API gateway -> backend** alongside internal **service meshes/egress proxies**. Never treat product names or layer counts as proof a policy is enforced.

### "One gateway to rule them all" is an anti-pattern

If a single gateway holds all secrets, all tenants, every action policy, and direct DB queries, it becomes a **single point of failure and privilege concentration**. Centralize **common controls**, keep domain semantics near authoritative data, and isolate privileged admin/control planes.

## 3. DFD and trust boundaries

```mermaid
flowchart TD
    BROWSER["Browser/mobile client"] --> EDGE["CDN / DDoS / WAF"]
    PARTNER["Partner API caller"] --> EDGE
    EDGE --> GW["Ingress API gateway: TLS/authn/admission/routing"]
    GW --> BFF["BFF / application endpoint"]
    GW --> API["Domain API / PEP"]
    BFF --> API
    API --> PDP["Domain policy + trusted resource registry"]
    API --> DB[("Tenant-scoped data store")]
    API --> QUEUE[("Jobs / event bus")]
    QUEUE --> WORKER["Async worker with own PEP"]
    WORKER --> DB
    API --> EG["Egress gateway: dest + scoped grant"]
    WORKER --> EG
    EG --> VENDOR["Approved external provider"]
    IDP["Identity issuer / JWKS / keys"] --> GW
    POLICY["Versioned gateway policy / admin control plane"] --> GW
    GW -.-> AUD[("Safe audit / metrics")]
    API -.-> AUD
    EG -.-> AUD
```

### Boundaries along traffic direction

1. **Internet -> edge:** client IPs/headers/Hosts/bodies are untrusted by default; DDoS/WAF is only a first layer.
2. **Edge -> ingress gateway:** verify which proxies/edges are trusted via mTLS or origin authentication; never trust arbitrary `X-Forwarded-For`.
3. **Gateway -> backend:** verified identity context must resist forgery; direct backend ingress must be restricted.
4. **Backend -> data store:** domain PEP verifies actual owner/tenant/action; gateway Permit never implies domain Permit.
5. **Queue -> worker:** async requests carry distinct job identity/scope and authorization, unprotected by upstream HTTP gateways.
6. **Workload -> egress:** outbound network destinations, recipients, and payloads require policy to stop SSRF/exfiltration.
7. **Control plane -> runtime:** gateway configs, certs, route tables, WAF exclusions, and policies are privileged assets.
8. **Observability -> analysts:** logs/headers/tokens/tenantRefs require classification, retention, and authorization so they never create leaks.

### Proving "every request goes through the gateway"

Do not inspect only logical diagrams. Audit **actual exposed listeners, load balancer origins, ingress classes, service ports, alternate hostnames, internal/external routes, debug/admin endpoints, IPv4/IPv6, WebSocket upgrades, worker flows, cloud functions, and storage URLs**. If backends expose direct public IPs or unguarded internal routes, **block network paths or enforce full backend PEPs**—ideally both.

## 4. Threat model for ingress and egress gateways

### Actors and failure sources

| Actor / source | Capabilities | Risks to mitigate |
| --- | --- | --- |
| Anonymous Internet client | Crafts requests, headers, TLS sessions, malformed payloads | DoS, request smuggling, parser confusion, auth bypass |
| Authenticated tenant user | Holds valid session, knows API shapes | IDOR/BOLA, cross-tenant access, quota abuse |
| Compromised integration/API key | Holds scoped partner credentials | Bulk export, replay, destination misuse |
| Compromised internal service | Calls backends/egress using workload identity | Confused deputy, lateral movement |
| Attacker-controlled webhook/web content | Controls callback payloads, URLs, redirects | SSRF, signature bypass, injection |
| Misconfigured CDN/proxy | Alters/forwards headers or caches | Spoofed identity, origin bypass, data leakage |
| Gateway administrator | Edits routes, auth exceptions, policies, certs | Misconfiguration, wildcard bypass, outages |
| CI/config pipeline | Deploys new policies/images | Supply-chain/config drift, fail-open |

### STRIDE

| Category | Gateway misuse scenario |
| --- | --- |
| **Spoofing** | Forged `X-User-ID` or `X-Forwarded-For` headers; forged JWTs; upstream impersonation |
| **Tampering** | Divergent path/header normalization, altered `tenantId`, config/policy overrides |
| **Repudiation** | Missing decision IDs/versions; false source IP attribution; silent dropped requests |
| **Information Disclosure** | Caching private responses, logging tokens, exporting to wrong recipients, error leaks |
| **Denial of Service** | Expensive queries, decompression bombs, unbounded bodies, rate-limit bypasses, upstream overload |
| **Elevation of Privilege** | Unguarded admin routes, backend trusting client headers, proxy-auth confused deputy |

**Threat models must cover both malicious traffic and misconfigurations/rollouts.** A bad WAF rule blocking all legitimate users is an availability incident; an accidentally exposed debug route enables escalation without sophisticated exploit payloads.

## 5. Security invariants for a secure gateway

Invariants below must be proven via **runtime policies, integration tests, and evidence**, not merely drawn on diagrams.

> **SG-01 — Complete ingress coverage:** Every permitted entry point has an owner and security policy; direct/bypass paths to sensitive backends are blocked or equivalently protected.

> **SG-02 — Explicit trust boundary:** The gateway trusts identity/forwarded context solely from verified peers; all client-supplied identity headers are stripped or canonicalized per contract.

> **SG-03 — Verified authentication:** JWTs/sessions/API keys/client certificates are verified for issuer, audience, expiration, signature/algorithm, and required method bindings.

> **SG-04 — Least-privileged authorization:** The gateway enforces route/action permissions only at its level; backends still enforce object/tenant/state/field/purpose authorization at execution.

> **SG-05 — Canonical request semantics:** Routing and authorization interpret host/path/method/headers/protocols consistently with backends; dangerous ambiguities are rejected.

> **SG-06 — Bounded work:** Requests, bodies/decompression, headers, connections, streams, fan-out, concurrency, and timeouts carry budgets preventing any client/tenant from exhausting shared capacity.

> **SG-07 — Safe defaults:** Undeclared routes, methods, origins, protocols, egress destinations, or unclear policy contexts default to DENY/HOLD per risk contract—never wildcards.

> **SG-08 — Protected identity propagation:** Downstream identity contexts originate from trusted sources with explicit scope, preventing clients from injecting trusted `X-User`, `X-Tenant`, or `X-Role` headers.

> **SG-09 — Backend authority:** No gateway Permit excuses domain PEPs from evaluating business rules; DENY produces zero unauthorized business side effects.

> **SG-10 — Egress governance:** Outbound traffic obeys approved workload/action/recipient/destination and data constraints, blocking SSRF and lateral movement per threat model.

> **SG-11 — Transport authenticity:** TLS/mTLS and upstream certificate/peer identities are configured, validated, and operated properly; never disable certificate verification during incidents.

> **SG-12 — API-protocol coverage:** REST/GraphQL/gRPC/WebSocket/HTTP upgrades/batch requests and async handoffs carry tailored policies and limits rather than checking HTTP status codes alone.

> **SG-13 — Tenant isolation:** Quotas, caches, logs, routes, headers, authorization, and service calls prevent tenant A from accessing or impacting tenant B out of scope.

> **SG-14 — Privacy-safe audit:** Security decisions, routes, verified principals, `tenantRef`, policy/config versions, and outcomes are logged minimally without dumping raw tokens/bodies.

> **SG-15 — Fault containment:** Gateway/policy/identity/vendor outages apply bounded retries, fail-secure handling, and graceful degradation without bypassing authn to boost success rates.

> **SG-16 — Protected config/control plane:** Routes, identity issuers, WAF exclusions, egress allowlists, certs, and rate rules require approvals, rollouts/rollbacks, and effective runtime validation.

> **SG-17 — Non-bypassability in deployment:** Network topology, IAM, service listeners, and alternate paths are routinely audited rather than assuming "unlisted on the diagram means unreachable."

> **SG-18 — Cache/response safety:** CDN/gateway caches never mix private responses across principals/tenants/authz states; errors never leak resource existence contrary to policy.

> **SG-19 — Detectable policy drift:** Synthetic positive/negative probes, config diffs, and telemetry health spot missing route PEPs, anomalous zero denials, WAF false positives, or authz regressions.

> **SG-20 — Evidence across layers:** A single config flag, WAF scan, gateway Permit/Deny, or mTLS handshake never proves a secure gateway alone; verify backend effects and actual paths.

### Prevent -> detect -> recover

| Objective | Preventive control | Detective evidence | Recovery |
| --- | --- | --- | --- |
| No gateway bypass | Private backend networking, origin auth, backend PEP | Direct-origin probes, route inventory | Close exposed path, revoke credentials |
| No identity spoofing | Strip untrusted headers, verified context | Spoofing tests, rejected header audits | Fix proxy chain/policy, invalidate sessions |
| No tenant leakage | Backend ownership checks, isolated cache keys | Cross-tenant negative probes | Quarantine caches/exports, incident review |
| No DoS | Admission caps, per-tenant cost budgets, circuits/bulkheads | Saturation, latency, false-positive ratios | Roll back rules, tune capacity/quotas |
| No arbitrary egress | Destination broker, DNS/IP checks, network policies | Destination drift and egress denials | Revoke connectors, rotate keys |
| No fail-open | Fallback policies and dependency health checks | Synthetic authz/IdP outage probes | Restore identity/policy via controlled rollout |

**Verify invariants at enforcement points.** A CDN rate limit fails if clients can call origins directly. A `403` at the gateway proves nothing if a business job was already queued elsewhere.

## 6. Choosing Gateway PEP boundaries and sharing responsibility with backends

A secure gateway is a boundary **policy enforcement point**, yet domain PEPs remain essential. Place **authentication and coarse route authorization** at the gateway; keep **resource ownership, workflow state, and side-effect controls** at the backend.

### Responsibility matrix

| Decision | Edge / gateway | Domain / worker |
| --- | --- | --- |
| Are host/path/method/protocol public? | **Mandatory at ingress** | Never expose direct backdoors |
| Are token signature/issuer/audience valid? | Often at gateway/BFF per architecture | Revalidate downstream trust contracts when needed |
| Which tenant does the user belong to? | Read verified claims/authoritative lookup; ignore headers | Verify target resource actually belongs to that tenant |
| May user run `invoice.approve`? | Optional coarse privilege/assurance check | Check SoD, amount/state/owner/version at commit |
| Did request exceed quota? | Edge/gateway by source/client/tenant | Domain accounts for true query/action cost |
| Do data exports match fields/recipients? | Gate endpoint/rate/destination | **Mandatory** enforcement on rows/fields/subjects/recipients |
| GraphQL field-level reads? | Limit operation size/complexity | Resolver PEP for every sensitive field/resource |
| WebSocket message actions? | Authenticate handshake and connection budgets | Per-message authorization and revocation handling |
| Does worker hold valid job grant? | HTTP gateway may never see the execution | Worker PEP/job registry at execution time |

### Gateways and backends must not confuse network location with trust

If a backend treats any request from private IP space as admin, a compromised internal service bypasses every control. Downstream trust should rely on **authenticated peer identity + signed/scoped auth context or direct validation** per security model, never easily forged HTTP headers.

### Gateway handles general policy; domain handles semantic policy

A gateway could extract `invoiceId` from the path for a policy lookup, yet rules depending on database commit state and concurrent updates create TOCTOU and tight coupling if pushed to the edge. Domain PEPs sitting next to transactions check **authoritative data and conditional writes** together.

## 7. TLS, mTLS, and secure connection termination

HTTPS/TLS protects transport confidentiality and authenticates servers; mTLS authenticates **client workloads/peers** too, aiding service-to-service and origin protection. Still, TLS never determines which user resources a caller may read.

### Two termination models

```text
Model A — TLS termination at gateway
  Client --TLS--> Gateway --TLS/mTLS--> Backend

Model B — TLS passthrough to backend
  Client --TLS--> L4 gateway --> Backend terminates TLS
```

Model A enables L7 route/API policies, WAF, and metadata logging, but turns the gateway into a plaintext boundary requiring strict data/credential protection. Model B shields payloads from the gateway at the expense of L7 inspection. **Neither fits every traffic type**; choose by inspection needs, topology, data sensitivity, and trust boundaries.

### Every critical hop

- **Client -> edge/gateway:** hostname-matching certs, modern cipher/protocol suites, downgrade resistance, strict transport redirects where appropriate.
- **Edge -> origin gateway:** block unauthenticated direct-origin IP access; require origin authentication or network ACLs.
- **Gateway -> backend:** enforce TLS/mTLS or equivalent channel security per threat model; verify upstream hostnames/peer identities.
- **Gateway -> IdP/JWKS/introspection:** authenticate endpoints as well; manage caching, timeouts, and key rotation.
- **Gateway -> vendor/egress:** never disable certificate verification even when providers misbehave.

### Certificates and identity binding

An mTLS certificate proves service identity per PKI/policy, **never action authorization**. Even with a valid cert, `analytics-service` must not call `payment.refund` unless explicitly authorized. Scope permissions by **audience/service/action/resource**.

### Rotation and validation

Design cert/key rotation before outages hit: expiry alerts, overlapping trust windows, narrow CA/trust bundles, short-lived identities or revocation as supported, and failover drills. **Never set `verify=false`** as a "quick fix" during rotated-cert mismatches; that opens server impersonation.

### HSTS, redirects, and mixed content

HSTS/HTTPS redirects protect browsers, requiring domain-scoped configs and rollback plans—never replacing authentication. If an HTTPS frontend calls an HTTP backend or a gateway sets `Location` to untrusted URLs, content/sessions leak. Test **scheme, forwarded scheme, origin, redirect hosts, and `Secure` cookie flags**.

## 8. Authentication at the gateway: tokens, sessions, API keys, and client credentials

Gateways can verify credentials before forwarding requests, yet **different authentication mechanisms carry distinct semantics and error handling**.

### JWT/OIDC with an identity issuer

A JWT validator must verify at minimum:

- **Signature and allowlisted algorithms** per trust config, never blindly honoring header algorithms.
- **Issuer `iss`**, audience `aud`, expiration `exp`, and required time/claim constraints with bounded clock skew.
- **Key selection** from trusted sources with proper caching/rotation; never fetch keys from attacker-supplied `jku`/URLs.
- **Token type and purpose**: login ID tokens must not double as general API access tokens; scopes and assurance levels must carry clear semantics.
- **Replay/binding** where warranted by the threat model, especially for sensitive APIs and machine-to-machine calls.
- **Logout/revocation/session freshness** aligned with token nature (self-contained vs. introspection) and contracts.

### Authentication does not equal authorization

A verified token proves only principal claims under an issuer/audience; if it asserts `role=viewer` and `tenantId=A`, the backend must still verify document ownership, tenant, and version. Never infer `isAdmin=true` from a wrong-audience token or external headers.

### API keys

API keys typically authenticate **an integration or partner app** rather than an end user. Enforce **scopes, owners, rotation, environment isolation, rate/usage caps, hashed storage where feasible, zero exposure in URLs/queries/logs**, and never share one org-wide key across tenants. For delegated user actions, bind partner identity with verified end-user context to prevent confused deputies.

### Browser cookies/sessions

Gateways/BFFs managing sessions should set `Secure`, `HttpOnly`, and `SameSite` cookies appropriately, preventing session fixation, rotating IDs, and enforcing CSRF defenses on unsafe methods. **`SameSite` alone does not stop all CSRF or XSS**, and browser CORS never replaces authentication.

### Step-up authentication

Admin actions may demand recent MFA/strong assurance. Gateways can verify assurance markers issued by trusted authorities within **valid time bounds**, while domains still verify action/resource/state and SoD. Never trust client-supplied `mfaPassed=true` flags or query parameters.

### Webhook authenticity

Webhooks commonly rely on signatures/HMACs, timestamps, replay windows, or mTLS per provider. Gateways can validate body size and signature contracts, while **domains still verify event ownership, transaction IDs, idempotency, and business state**. Never rely solely on IP allowlists when providers rotate IPs or forward via shared proxies; align controls with actual contracts.

## 9. Identity propagation: stop forwarding forged headers as fact

A severe architectural flaw occurs when backends trust `X-User-ID`, `X-Role`, `X-Scopes`, or `X-Tenant-ID` without the gateway guaranteeing **clients or lower-trust peers could not inject them**.

### Anti-pattern

```text
Client sends:
  X-User-ID: admin
  X-Role: superuser
  X-Tenant-ID: tenant-B

Gateway: forwards all headers
Backend: trusts X-Role and X-Tenant-ID because request is "internal"
```

If the gateway fails to strip/replace them or the backend leaves direct internal routes open, attackers or compromised services escalate privileges without breaking JWTs.

### Design guidelines

1. **Strip all client-controllable identity-like headers** at the boundary, covering casing, underscore/dash variants, and backend-normalized forms.
2. **Construct verified request context** at the gateway/BFF from authenticated tokens, sessions, or peers.
3. **Forward only needed fields** with trust bindings (mTLS peer + network isolation, signed short-lived assertion with audience, or backend revalidation) per threat model.
4. **Backends accept context solely from trusted upstreams**, verifying audience/version/expiry and rejecting identical headers on direct ingress.
5. **Separate user identity from workload identity**: service A acting for user U must preserve delegation provenance rather than pretending A=U.
6. **Avoid scattering raw end-user access tokens** across downstream services unnecessarily; use token exchange, on-behalf-of, or scoped delegation where supported.
7. **Revocation/freshness**: signed contexts must never outlive revocation bounds when users, roles, or resources change.

### Sample context

```json
{
  "principalRef": "user-opaque-A",
  "verifiedTenantRef": "tenant-opaque-A",
  "clientAppRef": "mobile-app-opaque",
  "requestId": "req-server-731",
  "authenticationAssurance": "STANDARD",
  "scopes": ["documents.read"],
  "issuer": "trusted-gateway",
  "audience": "document-api",
  "expiresAt": "2026-12-03T05:10:00Z"
}
```

This is an **illustrative payload**, not a complete cryptographic signed assertion; never send unsigned JSON in a plain header and blindly trust it. When users switch tenants across requests, contexts must capture the **verified active tenant and switching rights**, never treating claims as proof of resource ownership.

## 10. HTTP parsing, canonicalization, and request smuggling

Gateways and backends can parse HTTP differently. Ambiguities in **lengths, headers, paths, or message framing** let gateways evaluate policy on one request while backends execute another—a classic trust-boundary mismatch.

### Surfaces requiring consistent interpretation

| Surface | Risk | Mitigation |
| --- | --- | --- |
| `Content-Length` and `Transfer-Encoding` | Proxy/backend disagree on message boundaries | Reject ambiguity, use hardened HTTP stacks, normalize uniformly |
| Header duplicates/casing/whitespace | Auth context or Host interpreted differently | Explicit duplicate policy and canonical parsing |
| Encoded paths/queries | `/admin`, `%2F`, dot segments resolve differently | Match routes on a unified canonical representation |
| Host/authority/SNI | Routing/tenant host confusion | Strict trusted host list, SNI/Host policy |
| HTTP/1.1 <-> HTTP/2/3 downgrades | Divergent length/stream/header semantics | Tested proxy translations and boundary regression tests |
| Method override headers | `POST` interpreted by backend as `DELETE` or another method | Reject or explicitly authorize the effective method |
| Hop-by-hop headers | Client manipulates internal connection behavior | Strip/validate connection-specific headers |
| Trailers/upgrade metadata | Hidden headers or unexpected protocol modes | Explicit protocol allowlists, reject unsafe variants |

### Never hand-roll "good enough" parsers

A regex matching `/admin` in raw URLs is not canonical authorization. Use **maintained mature protocol stacks**, enable strict parsing, reject ambiguous framing, and test that gateways and backends share identical host/path/method/header semantics. Use **synthetic protocol fixtures** inside authorized environments rather than live exploit payloads.

### HTTP request bodies and compression

A small `Content-Length` payload can decompress into gigabytes or trigger deep GraphQL fan-out. Enforce **decompressed byte caps, JSON depth limits, multipart part limits, streaming timeouts, buffering rules**, and backend cost budgets.

### Route normalization mismatches

If a gateway blocks `/admin/` while a backend strips trailing slashes to serve `/admin`, tenant users reach restricted endpoints. Inventory routes/methods and run **real-path integration tests** verifying proxy and router both deny invalid scopes.

## 11. Route discovery, origin bypass, and non-bypassability

**You cannot protect an endpoint you do not know exists.** Secure gateways require an inventory covering every API, port, protocol, hostname, service listener, and ingress path—including debug, metrics, internal jobs, migrations, and admin paths.

### Frequent bypass routes

- Backend origin IPs left public while CDN/WAF protects only the primary hostname.
- Legacy load balancers or alternate ingress classes still routing to the same services.
- Cluster/mesh internal networks letting other workloads reach backends directly where backends skip authz.
- Debug endpoints (`/actuator`, `/metrics`, `/admin`, `/internal`) or verbose health checks exposing secrets/config.
- Separate WebSocket/gRPC listeners omitted from the HTTP gateway route table.
- IPv6, secondary DNS records, or service discovery exposing unguarded paths.
- Direct object storage URLs, presigned URLs, or CDN origin paths bypassing resource ACLs.
- Over-privileged workers calling `DocumentService` directly without gateway/domain PEPs.
- Cloud Functions, crons, or background consumers mutating state without HTTP ingress.

### Defense in depth for ingress

| Layer | Control | Why needed |
| --- | --- | --- |
| Network | Private backend addresses, firewalls/security groups/ingress policies, origin auth | Blocks direct routes |
| Service authn | Peer identity and authenticated context | Prevents trusting arbitrary private-IP traffic |
| Domain PEP | Object/action/tenant/state authorization | Protects if gateway fails or is bypassed |
| Route inventory | Generated/verified route maps, owners, expected policies | Catches new or forgotten endpoints |
| Synthetic probes | Positive and negative tests across diverse networks/callers | Measures effective boundaries |
| Change gates | Security reviews for new routes/listeners | Prevents "temporary backdoors" |

### Verifying non-bypassability

Test from **simulated external clients, unprivileged internal workloads, authorized gateway instances, and async workers** to confirm direct backend paths grant zero unauthorized access. Test only within **authorized sandboxes**. Even when direct network routes are blocked, verify domain PEPs on business actions to contain future misconfigurations.

### A public endpoint does not make all HTTP methods public

`GET /catalog` may be public while `POST /catalog/import` requires admin rights. Route tables need explicit **method/action allowlists**, never `/catalog/* -> allowAny`. Guard against method-override headers and check `OPTIONS`/preflight semantics instead of wildcard verbs.

## 12. Gateway WAF, input validation, and attack-surface reduction

WAFs filter known malicious patterns and absorb noise, yet **rule sets carry false positives and blind spots**. Never treat a WAF as a substitute for parameterized SQL, output encoding, object authorization, or hardened parsers.

### Validation layers

1. **Protocol checks:** host/method/header/body bounds, allowed content types, consistent encodings.
2. **Schema validation:** strict request schemas, required types/ranges, unknown-field policies.
3. **Request admission:** rate, concurrency, byte, bandwidth, and cost budgets.
4. **WAF rules:** signature/anomaly scoring tuned to risk and source reputation where appropriate.
5. **Safe backend coding:** parameterized queries, business validation, output encoding, PEPs/transactions.
6. **Post-action verification:** affected row counts, real effects, audits, and downstream events.

### Validate where context lives

Gateways can reject oversized JSON or disallowed methods, whereas domain validation checks `amount >= 0`, `invoice.state == PENDING`, and `account.owner == tenantA`. Never turn the gateway into a DB-querying monolith checking every business field—doing so **concentrates privileges** and increases coupling and failure risk.

### Multi-layer request body limits

A 1 MB payload can still:

- Nest JSON deeply to exhaust stack/CPU.
- Expand base64 payloads into massive buffers.
- Contain thousands of multipart parts/filenames.
- Decompress with extreme compression ratios.
- Trigger expensive GraphQL resolver fan-out.

Thus `maxRequestBytes` alone is insufficient. Pair bounded streaming with **max uncompressed bytes, parse depth, part counts, field lengths, response caps, and per-tenant cost budgets**.

### WAF false-positive governance

When new rules block valid traffic, responders need visibility into **rule ID/version, affected route/action, impacted user journeys, and tenant/client tiers**, plus controlled rollbacks or canary toggles. Never react by disabling the entire WAF or adding blanket allowlists. Any exclusion must carry **narrow scope, TTL/owner, and regression tests**.

## 13. Rate limiting, quotas, fairness, and DoS mitigation

Rate limiting goes beyond counting `requests/sec`: `GET /health` costs far less than `POST /search/expensive` or a 500-resolver GraphQL query. Gateways and backends must collaborate to **estimate and bound real work**.

### Limiting tiers

| Tier | Example | Notes |
| --- | --- | --- |
| Source IP / ASN / edge zone | Coarse flood mitigation | Shared NATs/IPs cause false positives |
| Verified principal/session | Curb single-account abuse | Unusable for anonymous requests |
| API key / client app | Bound partner integrations | Keys do not reflect end-user counts |
| Tenant | Multi-tenant fairness | Never trust self-declared tenants |
| Route/action | Throttle expensive endpoints | Needs domain cost estimates |
| Concurrent connections/streams | Stop slowloris/connection floods | WebSocket, HTTP/2, gRPC behave differently from REST |
| Byte/CPU/job budgets | Stop upload/parser/decompression/cost abuse | Often requires backend accounting |
| Global service capacity | Protect infrastructure | Must avoid locking out all valid users |

### Quota keys must be trustworthy

If the gateway keys quotas on client-sent `X-Tenant-ID`, attackers can **exhaust another tenant's quota**. Key on verified tenants/principals; for anonymous traffic, use bounded network/device signals without blaming innocent peers blindly.

### Token buckets and concurrency

Token buckets tolerate bursts; leaky buckets or sliding windows suit smoother rates; **no single algorithm fits every workload**. Define **windows, bursts, per-key fairness, distributed consistency, `Retry-After` headers, and limiter outage behavior**. Concurrency and timeout limits protect upstream pools differently from RPS caps.

### Cheap admission before expensive work

Run lightweight authn, framing bounds, and coarse quotas before invoking heavy parsers or DB queries. Avoid performing expensive CPU-bound permission/identity lookups for unbounded anonymous floods. Layer **cheap edge admission -> verified identity/client quotas -> domain cost enforcement**.

### Load shedding and backpressure

Under backend saturation, gateways return `429` or retriable `503` per contract rather than queuing endlessly. Provide **retry guidance, jitter, and idempotency**, and monitor legitimate journey SLOs. Load shedding must never disable authentication or fail over to weaker endpoints.

### When the rate limiter fails

High-risk operations may need to pause/deny rather than run unthrottled; low-risk public reads might fall back to TTL-bounded local limits per policy. Never write `catch { return allowAll; }` uniformly across all endpoints. Balance **availability against integrity and confidentiality** per action.

## 14. GraphQL, gRPC, WebSockets, SSE, and streaming APIs

A gateway tuned for REST does not automatically secure other protocols hitting the same domain.

| Protocol / pattern | Boundary risk | Required controls |
| --- | --- | --- |
| **GraphQL** | HTTP 200 containing resolver denials, huge query complexity, introspection/public fields | Operation/depth/cost caps and resolver-level authz |
| **gRPC** | HTTP status masks gRPC status, metadata differences, streaming | Service/method allowlists, per-message/stream authn and budgets |
| **WebSocket** | Handshake authn passes, later messages escalate privileges or outlive tokens | Connection scopes, message-level PEPs, revocation/timeouts |
| **SSE / long polling** | Long-lived/slow clients, sensitive streamed events | Stream quotas, tenant filtering, cancellation |
| **HTTP/2 multiplexing** | Concurrent streams per connection, stream resets, header bloat | Per-stream request/cost bounds and protocol validation |
| **HTTP/3 / QUIC** | Transport differences, edge/upstream translation quirks | Version/config-aware protocol behavior tests |
| **Multipart / uploads** | Mixed fields/files, late failures, quota bypasses | Total/part/decompressed byte caps, quarantine |
| **Batch APIs** | Single request carries mixed actions/tenants | Per-item authorization, atomicity/partial state, cost caps |

### GraphQL HTTP 200 does not mean "all Permitted"

Queries can return authorized fields alongside resolver errors inside HTTP 200 responses. Gateways alerting solely on `4xx` miss those denials. Backends/resolvers must enforce field/object policies, emit internal security events, and avoid leaking denied fields.

### WebSockets: authorization must live throughout the connection

A user permitted to subscribe to channel A at handshake might lose permissions, switch tenants, or send `admin.delete` messages later. Designs must **authenticate connections, authorize sensitive subscriptions/actions, revalidate on privilege changes, bound lifetimes/heartbeats, cap message sizes/rates, and enforce clean close semantics**. Handshake-only checks leave open messages unprotected.

### gRPC deadlines

Gateways and backends must **propagate bounded deadlines** rather than letting downstream hops extend timeouts indefinitely and trigger retry storms. mTLS peer authorization does not replace user-level permissions when services act for users.

### Upgrades and tunneling

`CONNECT`/HTTP Upgrades or opaque tunnels can bypass L7 inspection; enable only for explicit use cases with policy/egress, size, time, and concurrency bounds. Never expose generic HTTP `CONNECT` to tenant users on gateways hosting admin APIs.

## 15. Browser security: CORS, CSRF, cookies, and redirects

**CORS is neither authentication nor server-side authorization.** It is a browser-enforced policy governing cross-origin reads under specific rules; APIs remain directly callable by scripts, CLIs, and services. Trusting `Origin` as an access credential is a boundary failure.

### CORS policy

Allowlist only needed origins, methods/headers, and credential flags per use case. Never combine `Access-Control-Allow-Origin: *` or arbitrary reflected `Origin` values with credentialed APIs. Verify behavior against browser specs and product needs, especially with wildcard subdomains.

### CSRF

APIs relying on **automatically sent browser cookies** require CSRF tokens, `SameSite`/`Origin`/`Referer` checks, or equivalent defenses matching the threat model. Gateways/BFFs must coordinate with domain endpoints; never assume `POST` is inherently safe or that `SameSite` eliminates all CSRF variants.

### Cookies and session boundaries

Configure `Secure`, `HttpOnly`, `SameSite`, and tight domain/path scopes alongside session fixation protection, rotation, logout, and step-up semantics. Scoping a cookie to `.example.com` extends trust to sibling subdomains unintendedly. Never log raw `Cookie` or `Authorization` headers at edge/gateway layers.

### Redirects and return URLs

SSO/login flows handle `redirect_uri`, `state`, and `returnUrl`. Gateways must never redirect to arbitrary client-chosen URLs that leak codes/tokens or enable phishing. Enforce **registered exact redirect URIs, strict parsing, `state`/nonce/PKCE where applicable**, and test host/path/encoding normalization.

### Security headers and response behavior

Gateways can apply HSTS, CSP, framing protections, and cache directives, yet cannot fix unsafe HTML/output generation inside apps. **Effective CSP depends on actual page scripts/resources**, and cache headers depend on data sensitivity; avoid pasting generic headers that break flows and prompt teams to strip all controls.

## 16. Egress gateways: controlling recipients and stopping SSRF

Ingress guards against external callers; **egress gateways** guard outbound calls from internal workloads—crucial for URL previews, webhook delivery, PDF/HTML fetchers, file converters, AI tools, storage exports, and vendor connectors.

### Egress DFD

```mermaid
flowchart LR
    APP["Scoped workload"] --> CALL["Typed outbound intent"]
    CALL --> BROKER["Egress gateway / policy broker"]
    REG["Recipient/destination registry"] --> BROKER
    ID["Verified workload + job context"] --> BROKER
    BROKER --> RES["Controlled DNS/URL and redirect checks"]
    RES --> NET["Network egress enforcement"]
    NET --> VENDOR["Approved external recipient"]
    BROKER -.-> AUD[("Safe transfer/audit events")]
```

### Anti-pattern: generic `fetch(url)` through a shared proxy

If callers pass arbitrary `url` strings into an egress proxy with open Internet/internal access, low-trust services can abuse it to hit metadata endpoints, admin APIs, or unapproved exfiltration hosts. **Egress brokers must check caller, action, recipient, and resource**, not merely funnel packets through one box.

### SSRF and DNS/redirect controls

- Allow only necessary **schemes/protocols**, rejecting non-HTTP schemes unless explicitly required.
- Canonicalize URLs with hardened parsers rather than `startsWith("https://good.com")`.
- Resolve recipients via a **trusted registry** rather than arbitrary user-supplied destinations.
- Inspect resolved DNS/IPs and **re-verify across redirect chains**, blocking private, loopback, link-local, and metadata ranges per environment.
- Cap **response bytes, redirect counts, download/decompression sizes, and DNS/connect/read timeouts**.
- Block direct workload egress to Internet or privileged internal endpoints via **network policies**.
- Protect credentials: outbound secrets apply strictly to matching recipients/endpoints/audiences and never follow redirects.

### An approved destination does not authorize arbitrary payloads

A vendor approved to receive SMS alerts is not automatically authorized to receive **full customer profiles** or contract contents. Egress policies should enforce **purpose, action, fields, recipient, and size** for sensitive transfers; backends project allowed data while egress enforces recipient/network rules independently.

### Callback/webhook return paths

Receiving a vendor webhook is **ingress**; delivering customer webhooks is **egress**. Both need explicit trust boundaries: verified authenticity, tenant/action ownership, destination allowlists, replay/idempotency protections, and safe error handling.

## 17. Service mesh and zero-trust service-to-service traffic

"Internal traffic" does not imply trust. A compromised service can hit backend admin or data APIs if internal networks and permissions remain wide open. A **service mesh** with sidecars provides workload identity, mTLS, and network policies, yet still requires **action/resource authorization** in the domain.

### East–west boundary

```mermaid
flowchart LR
    USER["Verified user"] --> GW["Ingress gateway / external PEP"]
    GW --> A["Service A / workload identity"]
    A --> MA["Sidecar / service policy"]
    MA --> MB["Sidecar / peer identity"]
    MB --> B["Service B / domain PEP"]
    B --> DB[("Business data")]
```

**mTLS between A and B** proves peer communication identity per policy, **not** whether user U may read resource R on B. When A acts for U, pass trustworthy **delegated context** (audience/scopes/TTL) or let B evaluate user+resource permissions directly.

### Overly broad service identities

Granting `service-A-can-call-service-B` is coarse. If B exposes both `GET /catalog` and `DELETE /tenant`, letting A invoke everything on B violates least privilege. Mesh policies can restrict methods/paths, while domain PEPs still govern **object state, tenants, and side effects**. Maintenance admin accounts belong on **job-specific identities/JIT**, never standing runtime services.

### Mesh sidecars do not protect direct cloud/storage calls

Services calling databases, object stores, or KMS via SDKs or metadata endpoints still require scoped credentials, DB/IAM policies, and egress controls. Never assume mesh mTLS secures all cloud API calls.

### Mesh bypass paths

Audit sidecar injection, `hostNetwork` workloads, direct pod listeners, unsupported protocols, policy exceptions, and traffic bypassing the mesh. Backends must retain PEPs in case proxies are bypassed. Govern mesh configurations with change control and rollbacks just like ingress gateways.

## 18. Secure caching/CDN: right principal, right tenant, right policy

Gateway/CDN caching improves speed and absorbs DoS traffic, yet risks **bleeding responses across users/tenants**, serving revoked data, or caching private content publicly.

### Cache design questions

| Data class | Proper design | What to avoid |
| --- | --- | --- |
| Public static assets | Cache by URL/version with content integrity | Caching private uploads as public assets |
| Public catalog | Bounded TTL, tenant/region variants where needed | Sharing one cache key across distinct tenant catalogs |
| Private document preview | Private authorization-bound access, short scoped URLs if used | Shared caching by `documentId` ignoring tenant/owner |
| API responses with PII | `no-store` or authenticated/scoped caches per contract | Shared edge caching ignoring cookies/`Authorization` |
| Authn/JWKS metadata | Keys scoped by issuer/`kid`/TTL | Honoring stale or untrusted keys indefinitely |
| Authorization decisions | Keyed by context + resource/policy versions + expiry | Tenant-wide Permit cache when per-object ACLs change |

### Cache keys must reflect permissions

If tenant A's `GET /documents/42` is cached solely by URL and tenant B also has `documentId=42`, B receives A's document. Key caches by **verified globally unique resource ID + tenant/authorization context**, or keep private responses out of shared caches. Test `Vary`, `Cache-Control`, and CDN rules against the real stack; never assume caches honor `Authorization` automatically.

### Signed URLs are capabilities

Presigned URLs grant object access outside gateway sessions. Enforce **TTLs, audience/recipient binding where feasible, content types, narrow scope, leak protections, and revocation plans**. Issue URLs solely via PEPs after ownership checks; never embed private links in public logs or emails. Never cite "we have a gateway" to skip object-store policies.

### Invalidation

When permissions are revoked or objects change owners/classifications, purge caches or rely on short TTL/authorization-bound rules ensuring exposure ends per SLA. Note that a CDN purge cannot erase copies already saved on browsers or mobile devices; never overpromise absolute recall.

## 19. Response security, error mapping, and preventing leaks

Securing inbound requests is insufficient if responses leak **secrets, internal paths, tenant metadata, cache errors, or unsafe redirects**.

### Separate internal decisions from public responses

| Internal event | Appropriate public response | Caveat |
| --- | --- | --- |
| Authentication absent/invalid | `401` or auth flow per API contract | Never leak verifier internals |
| Explicit authorization Deny | `403`, or `404` cloaking if designed | Never disclose resource existence/ownership |
| Policy provider unavailable | `503`/bounded retry/hold | Never map to `Permit` or blame callers |
| Rate/admission limit hit | `429` with retry metadata | Never leak other tenants' quotas |
| Unknown route/method | `404`/`405` per route policy | Never route to internal fallbacks |
| Invalid schema/protocol | `400` or close connection | Never echo raw secrets in errors |
| Upstream internal crash | Safe generic `5xx` | Never return stack traces or DB credentials |

HTTP codes are only part of the contract. gRPC uses gRPC status codes, GraphQL embeds errors inside `200`, and WebSockets use close codes. Audits must record **actual policy decisions** rather than inferring them from HTTP status codes.

### Gateway response transformations

When modifying response headers/bodies, preserve accurate **content lengths, compression, content types, security headers, and signatures**. Never render raw query strings inside HTML errors or redirect to internal hostnames. Store service names, traces, and detailed policy reasons in **restricted audits** rather than client responses.

### CORS/security headers are not data barriers

Browsers may block cross-origin JS reads, yet APIs still need authn/authz. Gateways can inject security headers without treating them as proof of object ownership. Test across **server-to-server clients, mobile apps, browsers, and direct curl fixtures** per threat model.

## 20. Privacy-safe observability and gateway auditing

Gateways see sensitive traffic: access tokens, API keys, cookies, identifier-bearing URLs, client IPs, headers, bodies, and upstream hosts. **Careless instrumentation turns the gateway into a centralized data leak.**

### Illustrative event schema

```json
{
  "eventType": "gateway.request.decision",
  "requestId": "req-server-opaque-731",
  "routeId": "document.read",
  "gatewayPolicyVersion": "gateway-v12",
  "verifiedPrincipalRef": "actor-opaque-A",
  "verifiedTenantRef": "tenant-opaque-A",
  "clientAppRef": "client-opaque-7",
  "upstreamServiceRef": "document-api",
  "decision": "PERMIT_TO_BACKEND",
  "outcome": "UPSTREAM_AUTHORIZATION_DENIED",
  "reasonCode": "DOMAIN_RESOURCE_SCOPE",
  "occurredAt": "2026-12-03T05:10:00Z"
}
```

`PERMIT_TO_BACKEND` does not mean the domain authorized the user. It records only that **the gateway passed its checks**. Backends produce independent Deny/Permit outcomes and audits. Never infer action success solely from gateway permits.

### Safe logging

- Log **route templates**, never raw URL queries containing tokens or PII.
- Never log raw `Authorization`, `Cookie`, client cert private material, passwords, or API keys.
- Use opaque principal/tenant/resource references aligned with data classification and reader permissions.
- Include `sourceEnforcementPoint`, `reasonCode` enums, policy/config versions, and trusted correlation IDs.
- Govern **retention, access/exports, redaction, field projection**, audit-of-audit queries, and legal holds.
- Keep metric labels low-cardinality; exclude raw user IDs, JWTs, file paths, or full URLs.
- When log collectors fail, never fall back to dumping raw requests locally "just to preserve logs."

### Denial counts do not measure safety

If a gateway route fails open, `403`s drop to zero while backends get bypassed. If a bad rollout occurs, `403`s spike with zero attackers. Combine **synthetic negative probes, verified legitimate success ratios, route coverage, backend authz decisions, ingestion health, and deploy annotations** rather than alerting solely on `4xx` totals.

### Cardinality and denominators

One GraphQL request triggers many resolver checks; one gRPC stream carries many messages. Never mix `per-request`, `per-action`, `per-message`, and `per-policy-evaluation` in a single Deny ratio. Define **exact denominators and sampling**; never treat uncalibrated random samples as exact traffic totals.

## 21. Gateway availability, DDoS, and failure domains

Gateways serve as useful security choke points, yet can become **single points of failure**. Design to cap **blast radius**, preserve valid traffic, and never open access when dependencies break.

### Availability architecture

| Failure domain | Risk | Mitigation |
| --- | --- | --- |
| Single gateway instance | Process crash/restart | Multiple replicas, health checks, bounded connection draining |
| Single zone/region | Edge/origin routing loss | Multi-zone/region per SLO, policy/data consistency |
| Identity issuer/JWKS | Token validation timeouts / key rotation issues | Bounded trusted caches, safe freshness/rotation, explicit failure contract |
| External policy service | Hanging authz decisions or fail-open | Timeouts, circuits/bulkheads, fail-secure on sensitive actions |
| Central rate limiter | Quota state out of sync | Explicit distributed failure policy, safe degraded admission |
| WAF/CDN provider | Bad rules, CDN outage, false positives | Reviewed multi-layer fallbacks, scoped rollbacks |
| Logging pipeline | Slow/blocked/dropped events | Bounded queues, critical audit durability contracts |
| Config control plane | Pushing broken/wildcard routes | Signed/approved configs, canaries, rollbacks, independent route tests |

### Coordinate timeout budgets

Client timeouts, gateway deadlines, upstream deadlines, backend DBs, and vendor calls must share one **end-to-end budget**. If a gateway retries non-idempotent writes after timing out, duplicate side effects occur. `payment.charge`, `user.suspend`, and `document.export` require idempotency and authoritative reconciliation.

### Graceful degradation is not fail-open

During WAF/IdP outages, systems may keep serving **public static pages, read-only status, and cached non-sensitive data** if policy allows. Never drop authentication/authorization "to stay online." Pre-define degraded modes per action with metrics, expirations, and runbooks.

### Gateway restarts must not reset risk controls

Rolling restarts or autoscaling must not wipe rate-limit state or key caches in ways that open abuse windows. Verify distributed failover semantics and enforce backend cost controls rather than assuming independent instances enforce global quotas accurately.

### DDoS and WAFs are not 100% shields

CDNs and edge shields absorb volumetric noise without replacing capacity planning, origin admission, per-tenant quotas, isolation of heavy backend paths, and incident response. **"Zero false positives, zero false negatives"** is unrealistic; tune to threat models and SLOs.

## 22. Gateway configuration, policy-as-code, and control-plane privileges

Route tables, TLS certs, issuer/JWKS trust, WAF exclusions, default routes, upstream pools, retry rules, egress allowlists, and quota keys are **security configuration capable of altering access rights**.

### High-risk one-line changes

```diff
routes:
-  adminApi.requireAuthentication: true
+  adminApi.requireAuthentication: false
origins:
-  allowed: [trusted-edge]
+  allowed: ["*"]
egress:
-  approvedDestinations: [billing-provider]
+  approvedDestinations: ["*"]
authz:
-  onPolicyTimeout: DENY
+  onPolicyTimeout: ALLOW
cache:
-  privateDocument.mode: no-store
+  privateDocument.mode: shared-cache
```

These illustrate **semantics**, not a specific vendor schema. One-line edits like these can expose backends, enable SSRF/exfiltration, or trigger system-wide fail-open.

### Safe configuration lifecycle

1. **Inventory owners, environments, routes**, and expected authentication/authorization policies.
2. **Validate syntax and semantic diffs** (route coverage, privilege deltas, public endpoints, cache scopes, egress).
3. **Policy-as-code gates** blocking violations like `admin.authn=false`, wildcard egress, and disabled upstream verification.
4. **Independent approvals/SoD** for Critical changes; separate implementers from guardrail approvers when risk demands.
5. **Staging tests** exercising real proxy/backend semantics, identity/cert/HTTP variants.
6. **Canary/gradual rollouts** by route/tenant/region; watch legitimate journeys alongside Deny/Indeterminate signals.
7. **Automated/controlled rollbacks** driven by security and availability indicators without bypassing audits.
8. **Read back effective runtime policies** directly from gateways/networks/meshes rather than trusting Git files alone.

### Prevent administrators from disabling controls unilaterally

Someone holding `deploy-app` must not automatically hold `disable-WAF`, `modify-authn-issuer`, or `open-admin-origin`. Cloud IAM and control-plane credentials need **least privilege/JIT, approvals, audit-of-audit, and key/cert lifecycles**. Emergency exceptions require **scope, TTL, owner, and post-incident review**.

### Gateway secrets and certificate lifecycles

Gateways hold TLS private keys, shared upstream secrets, and signing/verifying material. Keep them out of plaintext source/configs and debug endpoints, rotate per policy, and restrict access. Upon gateway compromise, assess **plaintext traffic, session tokens, secrets, cached responses, and downstream trust tokens**.

## 23. Egress, identity, and internal confused deputies

A service authenticated by the gateway may hold permissions to call many internal systems. If it forwards caller-specified targets or actions under its own broad privileges without re-checking, it becomes a **confused deputy**.

### Example

```text
Client A -> POST /reports/export {tenantId:"B", destination:"external-url"}
Gateway -> PERMIT route (valid user A)
ReportService -> READ B with global service account
ReportService -> SEND to external URL with global HTTP client
```

The gateway's coarse route Permit was accurate, yet the domain failed by **exercising broad privileges on behalf of an out-of-scope caller**.

### Mandatory controls

- Gateway forwards verified principal/tenant context, never self-claims.
- `ReportService` PEP checks **tenant/resource/rows/fields/purpose/recipient** before creating jobs.
- Workers receive **scoped job grants and opaque IDs**, never blindly trusting queue payloads.
- Storage access uses least privilege—never `SELECT all tenants` on every export worker.
- Egress brokers allow only **registered destinations** and valid jobs/actions.
- `DENY` produces zero files, external calls, signed URLs, or business side effects.

### Multi-hop delegation model

**User U -> Gateway G -> Service A -> Worker W -> Vendor V** spans multiple trust boundaries. Every hop needs clarity on **who calls, on whose behalf, for what purpose, under which scope, and whether rights remain valid**. Copying unsigned `user=U` headers across five hops is not end-to-end authorization.

### Prevent token leakage via forwarding

Never forward a `gateway`-audience access token onward to external vendors for convenience. Downstream workloads should receive **audience-specific tokens/grants** or server-authorized broker calls with safe logging. For sensitive delegated actions, apply platform-supported **token exchange, expiry/revocation, and audience checks** rather than inventing ungoverned custom JWT signers.

## 24. Multi-tenant and multi-region gateway architectures

Gateways serving multiple tenants, accounts, regions, or environments can inadvertently **mix routing, identities, quotas, and caches**.

### Typical pitfalls

| Layer | Pitfall | Protection |
| --- | --- | --- |
| Host routing | `tenant-a.example` routes to tenant B backend | Trusted host->tenant/env registry, route integration tests |
| Identity | Tenant read from query/header instead of verified principal & resource | Server-side authoritative mapping |
| Quotas | Client specifies tenant B to drain B's quota | Verified quota principal/tenant |
| CDN | Single cache key across custom domains sharing paths | Host/tenant/auth-aware keys or `no-store` |
| Data exports | Shared workers hold global DB credentials | Job-scoped queries and recipient policies |
| Regions | Failover sends Restricted data to unapproved regions | Region/processing policies and data-location checks |
| Observability | Tenant A analysts read tenant B logs/metrics | Tenant-scoped dashboards and audits |
| Config rollouts | Bad WAF rule breaks all tenants | Per-route/tenant/region canaries, fast rollbacks |

### Custom domains and hostname mapping

When customers bring custom domains, verify ownership, certificate lifecycles, and domain->tenant mappings from trusted registries. A spoofed `Host` header must never route traffic into tenant B; enforce canonicalization, SNI/Host binding, and authoritative lookups.

### Data residency and failover

Cross-region failovers can breach contractual or regulatory constraints. Traffic steering must respect **allowed regions, data classifications, tenant rules, replication, and keys** rather than blindly redirecting anywhere healthy.

### Prevent tenant A's errors from breaking tenant B

Per-tenant quotas, queue/concurrency caps, isolated upstream circuit pools, and cost accounting contain noisy neighbors. Because shared gateways remain **common failure domains**, design multiple replicas, canaries, policy rollbacks, and blast-radius caps.

## 25. TypeScript examples: gateway PEP and domain PEP

The snippets below are **TypeScript pseudocode**. `VerifiedGatewayRequest`, `TrustedPrincipal`, `tokenVerifier`, `quotaService`, `domainPolicy`, and `resourceRegistry` are fictional abstractions, not an existing framework. Use security-reviewed libraries and standards rather than copying pseudocode or rolling custom cryptography.

### 25.1. Verifying and propagating minimal context

```ts
type TrustedPrincipal = Readonly<{
  actorRef: string;
  tenantRef: string;
  scopes: readonly string[];
  assurance: "STANDARD" | "STEP_UP";
}>;

type RoutePolicy = Readonly<{
  routeId: "document.read" | "invoice.approve" | "health.public";
  upstreamServiceId: string;
  methods: readonly string[];
  maxBodyBytes: number;
  requiredScope?: string;
  requireAuthentication: boolean;
}>;

type VerifiedGatewayRequest = Readonly<{
  requestId: string;
  principal?: TrustedPrincipal;
  route: RoutePolicy;
  canonicalPath: string;
  canonicalMethod: string;
  upstreamPeerRef: string;
}>;

async function authenticateAndAdmit(
  raw: UntrustedHttpRequest
): Promise<{ kind: "ADMIT"; context: VerifiedGatewayRequest }
  | { kind: "REJECT"; code: string }> {
  // Parsing must use a hardened HTTP stack; reject ambiguous requests.
  const parsed = await strictHttpParser.parseAndCanonicalize(raw);
  if (parsed.kind !== "VALID") {
    return { kind: "REJECT", code: "INVALID_PROTOCOL" };
  }
  const route = routeRegistry.lookupByCanonicalHostPathMethod(parsed);
  if (!route || !route.methods.includes(parsed.method)) {
    return { kind: "REJECT", code: "ROUTE_NOT_ALLOWED" };
  }
  if (parsed.bodySize > route.maxBodyBytes) {
    return { kind: "REJECT", code: "REQUEST_TOO_LARGE" };
  }

  const principal = route.requireAuthentication
    ? await tokenVerifier.verifyForAudience(raw.credentials, route.routeId)
    : undefined;
  if (route.requireAuthentication && !principal) {
    return { kind: "REJECT", code: "AUTHN_FAILED" };
  }
  if (route.requiredScope &&
      !principal?.scopes.includes(route.requiredScope)) {
    return { kind: "REJECT", code: "ROUTE_SCOPE_DENIED" };
  }
  const accepted = await quotaService.admit({
    routeId: route.routeId,
    verifiedTenantRef: principal?.tenantRef,
    verifiedActorRef: principal?.actorRef,
    requestCost: await costModel.safeEstimate(parsed)
  });
  if (!accepted) return { kind: "REJECT", code: "ADMISSION_LIMIT" };

  return {
    kind: "ADMIT",
    context: {
      requestId: serverGeneratedRequestId(),
      principal,
      route,
      canonicalPath: parsed.path,
      canonicalMethod: parsed.method,
      upstreamPeerRef: route.upstreamServiceId
    }
  };
}
```

**Avoid:** running `JSON.parse` on raw streams assuming smuggling is handled; trusting `X-User-ID` simply because a header exists; signing context without audience/expiry; forwarding raw credentials everywhere. `tokenVerifier.verifyForAudience` still requires full issuer/algorithm/key/claim policies and trusted endpoints, and `quotaService` needs explicit outage handling.

### 25.2. Outbound context with trust binding

```ts
async function forwardToBackend(
  context: VerifiedGatewayRequest,
  raw: UntrustedHttpRequest
): Promise<TrustedUpstreamResult> {
  // Never forward untrusted identity-like headers.
  const headers = headerPolicy.allowedClientHeadersOnly(raw.headers);
  const assertion = await gatewayIdentity.issueShortLivedAssertion({
    principal: context.principal,
    requestId: context.requestId,
    routeId: context.route.routeId,
    audience: context.upstreamPeerRef
  });
  return serviceClient.callAuthenticatedUpstream({
    serviceId: context.upstreamPeerRef,
    method: context.canonicalMethod,
    canonicalPath: context.canonicalPath,
    headers: { ...headers, "X-Verified-Context": assertion },
    deadlineMs: deadlinePolicy.remainingBudget(context.requestId)
  });
}
```

Assertions are safe only when **signed/verified via proper trust roots**, bound to expiry and audience, and unforgeable from direct clients. `X-Verified-Context` is an illustrative header name; implementations must handle **duplicate/casing/hop-by-hop headers**, and backends must accept it solely from authenticated upstreams. Depending on architecture, choose **direct backend token validation** or token exchange instead.

### 25.3. Domain never relies blindly on gateway Permits

```ts
async function readDocument(
  context: VerifiedBackendContext,
  documentId: string
): Promise<DocumentResponse> {
  const principal = await backendIdentity.verifyTrustedContext(context);
  if (!principal) return { kind: "NOT_AUTHORIZED" };
  const document = await documentRegistry.lookupTrusted(documentId);
  if (!document) return { kind: "NOT_FOUND" };

  const decision = await domainPolicy.authorize({
    principal,
    action: "document.read",
    resourceId: document.id,
    resourceTenantId: document.tenantId,
    classification: document.classification,
    currentVersion: document.version
  });
  if (decision.kind !== "PERMIT") {
    await safeAudit.recordDomainDecision(decision, principal, document);
    return { kind: "NOT_AUTHORIZED" };
  }
  return documentStore.readAuthorizedProjection({
    resourceId: document.id,
    actorRef: principal.actorRef,
    expectedVersion: document.version
  });
}
```

**TOCTOU:** time can pass between `lookupTrusted` and `readAuthorizedProjection`, so storage/data layers must enforce tenant/owner/state or `expectedVersion` at read time rather than running an unrestricted `SELECT *`. For cloaking, public APIs may map `DENY` to `404` while internal audits capture the real policy outcome without leaking document ownership.

### 25.4. Testing direct paths

```ts
test("direct backend call cannot forge gateway identity", async () => {
  const caller = await fixtures.unprivilegedWorkload("tenant-A");
  const documentB = await fixtures.privateDocument("tenant-B");
  const before = await effects.snapshotReads(documentB.id);
  const direct = await testBackend.callDirect(caller, {
    path: "/documents/" + documentB.id,
    headers: {
      "X-User-ID": "admin",
      "X-Tenant-ID": "tenant-B",
      "X-Verified-Context": "fake-assertion"
    }
  });
  expect(direct.authorized).toBe(false);
  expect(await effects.snapshotReads(documentB.id)).toEqual(before);
});
```

Run tests using **authorized fixtures and endpoints**, never scanning external infrastructure. Checking read denials also requires ensuring no raw body, cached file, or alternate URL was returned; counting DB reads alone does not disprove disclosure.

## 26. Illustrative policy/config: default deny and route-specific controls

The configuration below is **YAML pseudocode**, not a schema for Kong, Envoy, NGINX, Traefik, APISIX, cloud API Gateways, or Kubernetes. Map policy concepts to actual product schemas and verify effective runtime behavior.

```yaml
# Illustrative architectural contract — DO NOT apply directly.
gatewayPolicy:
  defaultRoute: DENY
  acceptedProtocols: [HTTPS, GRPCS]
  trustedIngressPeers: [approved-edge-identity]
  stripUntrustedIdentityHeaders: true
  rejectAmbiguousHttpFraming: true
  requireUpstreamPeerVerification: true
  routes:
    - id: health.public
      host: api.example.invalid
      path: /health/public
      methods: [GET]
      authn: none
      bodyLimitBytes: 0
      admissionClass: public-cheap
      upstream: status-service
    - id: document.read
      host: api.example.invalid
      path: /documents/{documentId}
      methods: [GET]
      authn: verified-access-token
      requiredScopes: [documents.read]
      admissionClass: per-tenant-doc-read
      upstream: document-api
      backendAuthorizationRequired: true
      cachePolicy: private-or-no-store
    - id: invoice.approve
      host: api.example.invalid
      path: /invoices/{invoiceId}/approve
      methods: [POST]
      authn: verified-access-token
      requiredScopes: [invoice.approve]
      admissionClass: low-concurrency-high-impact
      upstream: invoice-api
      backendAuthorizationRequired: true
      requireStepUpWhenPolicyRequires: true
  egress:
    defaultDestination: DENY
    approvedRecipients:
      - billing-processor-fixture
    denyMetadataAndInternalAdminRoutes: true
  audit:
    rawAuthorizationHeader: prohibited
    rawCookies: prohibited
    actorAndTenantRefs: scoped
```

### Invariants you cannot infer from YAML alone

A line reading `stripUntrustedIdentityHeaders: true` does not prove **every casing/underscore/dash variant and duplicate header** understood by backends is scrubbed. `defaultRoute: DENY` does not prove **backend origins are private**. An `approvedRecipients` list does not prove proxies block redirects to private IPs. **Always run runtime tests against your chosen stack.**

### Policy-as-code check example

```ts
function reviewGatewayPolicyChange(diff: GatewayPolicyDiff): ReviewOutcome {
  const critical = diff.routes.some(r =>
    r.newAuthnMode === "NONE" && r.sensitivity === "PRIVATE"
  ) || diff.egressAddedWildcard ||
    diff.upstreamCertificateVerificationDisabled ||
    diff.privateCacheMadeShared ||
    diff.policyTimeoutBehaviorChangedToAllow;
  if (critical) {
    return { kind: "REVIEW_REQUIRED", owner: "security-platform" };
  }
  return { kind: "STANDARD_REVIEW" };
}
```

This illustrates a lightweight check, not a full policy engine. Real risk checks inspect **effective configs, route inventories, tenants/environments, blast radius, diff semantics, and exception policies**, never just flags on client-supplied objects.

### Syncing gateway instances and IaC

Rolling gateway updates can cause instances to interpret routes differently mid-deploy. Use versioned rollouts, compatibility windows, policy telemetry, rollbacks, and **cross-replica/cross-region consistency tests**, especially during token-issuer or trust-bundle rotations.

## 27. Case study: Gateway has JWT and WAF, yet SaaS leaks tenant data

### 27.1. Context

`LedgerHub` is a fictional SaaS handling invoices, documents, payments, and reporting for tenants **A**, **B**, and **C**, featuring:

- `CloudCDN`, `WAF`, `PublicAPIGateway`, `AdminGateway`.
- `IdentityService` (OIDC/JWT), `TenantRegistry`, `PolicyService`.
- `DocumentAPI`, `InvoiceAPI`, `ReportAPI`, `GraphQLAPI`.
- `ExportWorker`, `NotificationWorker`, `WebhookReceiver`.
- `ObjectStore`, `InvoiceDB`, `ReportWarehouse`.
- `ServiceMesh`, `EgressProxy`, `AuditCollector`.
- A payment processor and an approved data-processing vendor.

Teams assumed that because the gateway enforced WAF/JWT and TLS, backends could trust any `X-User-ID` or `X-Tenant-ID` arriving over the private network.

### 27.2. Initial design gaps

1. CDN/WAF protects only `api.ledgerhub.example`; the origin IP remains public and reachable.
2. Public gateway strips `X-User-ID` yet misses `X_User_ID`, which an internal proxy normalizes differently.
3. `ReportAPI` trusts `X-Tenant-ID` forwarded by the gateway without checking report ownership.
4. `InvoiceAPI` checks only a coarse gateway role, skipping invoice state/SoD at commit.
5. GraphQL returns HTTP 200 on field-level Denials, yet dashboards count only HTTP `4xx`.
6. `ExportWorker` reads the warehouse using a database role able to query every tenant.
7. One backend exposes a direct cluster route requiring neither mTLS nor service authn.
8. Gateway caches `GET /documents/{id}` solely by path, ignoring tenant/permissions.
9. `EgressProxy` permits outbound HTTP to any URL because a plugin needs link previews.
10. Client `X-Tenant-ID` also keys rate-limit quotas for the claimed tenant.
11. A partner API key carries a broad `admin` scope spanning multiple tenants.
12. A new WAF rule blocks tenant B users behind shared NAT, causing false positives.
13. `onPolicyTimeout=ALLOW` was temporarily toggled during an identity provider incident.
14. WebSockets authenticate at handshake, yet continue accepting admin messages after role revocation.
15. JWT validator accepts `frontend-login` tokens at `billing-api` without audience separation.
16. Gateway error logs record `Authorization`, raw query strings, and document names.
17. `/admin/debug` and verbose health metadata sit exposed on an external load balancer.
18. CI lets developers edit gateway rules, certs, origin allowlists, and WAF exclusions without security review.
19. Egress fails over directly to open Internet when the proxy fails "to avoid disruption."
20. Object storage signed URLs are minted before domain PEPs verify ownership.

### 27.3. Illustrative incident chain

A tenant A user requests tenant B's report. The gateway validates A's token and forwards to `ReportAPI`; the backend trusts the tenant header or caller-supplied resource ID and reads B's data. `ExportWorker` then uses broad service credentials and the egress proxy ships the file to a request-supplied URL. Dashboards show gateway `PERMIT` and successful responses with zero cross-tenant denials. Looking only at WAF/JWT metrics hides **the actual business-authorization and outbound-destination failures**.

Meanwhile, shared preview caching leaks responses across users sharing paths, and WAF false positives degrade availability for tenant B. This scenario assumes no exotic exploit; it demonstrates how **multiple trust boundaries fail concurrently** even when individual components boast security features.

### 27.4. Violated invariants

| Gap | Invariant | Consequence |
| --- | --- | --- |
| Origin bypass and debug routes | SG-01/17 | Traffic skirts intended controls |
| Forged tenant/role headers | SG-02/08 | Backends treat self-claims as trusted context |
| Wrong JWT audience | SG-03 | Tokens issued for unrelated apps accepted |
| Missing report/export ownership checks | SG-04/09/13 | BOLA and cross-tenant business impact |
| Divergent header canonicalization | SG-05 | Gateway and backend parse differently |
| Header-keyed rate quotas | SG-06/13 | Attackers exhaust tenant B's quota |
| Wildcard egress/URLs | SG-10 | SSRF and outbound exfiltration |
| Partial GraphQL/WebSocket checks | SG-12 | Unenforced decisions and actions |
| Logging raw tokens and URLs | SG-14 | Telemetry becomes a data-leak channel |
| Timeout -> ALLOW | SG-07/15 | Fail-open on policy outages |
| Shared private caching | SG-18 | Users/tenants receive wrong responses |
| Unreviewed CI WAF/route edits | SG-16/19 | Wide regressions and false positives |

### 27.5. Target architecture

```mermaid
flowchart TD
    CLIENT["External clients and partners"] --> EDGE["CDN/WAF + origin protection"]
    EDGE --> IN["Ingress gateway: strict TLS/authn/route/admission"]
    IN --> BFF["BFF where browser session needed"]
    IN --> DOMAIN["Domain APIs with tenant/object/state PEP"]
    BFF --> DOMAIN
    DOMAIN --> DB[("Tenant-scoped DB and object store")]
    DOMAIN --> JOB["Job registry: scoped grants"]
    JOB --> WORKER["Worker rechecks authz + idempotency"]
    WORKER --> DB
    DOMAIN --> OUT["Egress broker: recipient and data bounds"]
    WORKER --> OUT
    OUT --> PROVIDER["Approved provider"]
    ID["Verified identity/purpose/tenant registries"] --> IN
    ID --> DOMAIN
    ID --> OUT
    CONFIG["Reviewed config + policy-as-code"] --> IN
    CONFIG --> OUT
    IN -.-> AUDIT[("Safe telemetry + synthetic probes")]
    DOMAIN -.-> AUDIT
    OUT -.-> AUDIT
```

### 27.6. Concrete control remediation

| Before | After | Evidence |
| --- | --- | --- |
| Public origin | Private origin/network ACL + authenticated edge | Direct-origin negative probes |
| Forward identity headers | Strip all client self-claims; issue verified scoped context | Header spoof/casing/duplicate tests |
| Signature-only token check | Validate issuer/audience/type/expiry/key rotation | Wrong-audience/expired/JWKS tests |
| `ReportAPI` trusts tenant header | Domain PEP checks trusted report owner/state | Cross-tenant read/export no-effect tests |
| Worker uses global DB creds | Scoped data projections/grants, per-job PEP | Effective IAM/SQL/queue tests |
| Wildcard egress proxy | Recipient registry + DNS/IP/redirect/purpose checks | SSRF/egress tests |
| Raw-path caching | Private/`no-store` or auth-context cache keys | Cross-tenant cache tests |
| Self-claim rate limits | Verified principal/tenant + domain cost budgets | Shared NAT/tenant-spoof quota tests |
| Handshake-only WebSockets | Per-message action PEP and revocation handling | Revocation/session tests |
| Timeout allow-all | Policy-specific fail-secure/degraded flows | IdP/PDP outage drills |
| Raw request logs | Structured safe audits, token redaction | Canary-sink tests |
| Direct config edits | Git-reviewed risk-based changes + canary + rollback | Policy diffs and negative probes |

### 27.7. Risk-ordered rollout

1. **Inventory:** routes, methods, protocols, listeners, origins, direct backend paths, and clients/tenants.
2. **Critical bypass closure:** lock down public origins/debug/legacy routes and enforce backend PEPs immediately while preserving reviewed recovery paths.
3. **Identity propagation:** standardize header stripping and signed/scoped context, tested across multi-proxy hops.
4. **Domain permissions:** object/tenant/state checks, worker grants, and no-side-effect tests.
5. **Caching/egress:** disable unsafe private caches; deploy destination brokers and export projections.
6. **WAF/rate/cost controls:** canary per route/tenant; monitor false positives and legitimate journey success.
7. **Protocol coverage:** GraphQL resolvers, WebSocket messages, gRPC methods/streams, webhook authenticity.
8. **Operational readiness:** distributed deadlines, cert/key rotations, policy outage behavior, audits, and synthetic probes.
9. **Post-change verification:** read back effective runtime policies, live routing, and downstream effects rather than trusting CI config checks alone.

### 27.8. Residual risks

Privileged cloud/network admins could still expose origins; gateway trust roots or signing keys could be stolen; backend logic bugs may surface; authorized users may misuse permitted data; vendors may exceed data agreements. **Maintain incident response, defense in depth, and continuous review**—never claim "Secure gateway solves all API security."

## 28. Security requirements and acceptance criteria

A secure gateway does not pass merely by enabling TLS, WAF, and a dashboard. Define **requirements tied to enforcement points, owners, evidence, and zero side effects on Deny**.

| ID | Requirement | Control point | Acceptance evidence |
| --- | --- | --- | --- |
| **SG-R01** | Inventory all ingress/egress routes, protocols, origins, and owners | Cloud/network/service catalog | Route/port/protocol inventory + authorized scans |
| **SG-R02** | Sensitive origins/backends expose zero direct bypasses | Network ACLs, origin auth, backend PEP | Direct-origin/internal-path negative tests |
| **SG-R03** | Proper TLS/mTLS, upstream/IdP peer validation, and certificate lifecycle | Edge/gateway/mesh PKI | TLS/origin/upstream negative and rotation tests |
| **SG-R04** | Tokens/sessions/API keys verified for issuer/audience/expiry/algorithm/scope | Gateway/BFF/identity service | Wrong-audience/expiry/key tests |
| **SG-R05** | Client identity headers stripped/replaced; forwarded context verified | Gateway/backend trust contract | Spoof/duplicate/header normalization tests |
| **SG-R06** | Consistent host/path/method/protocol normalization; ambiguities rejected | HTTP parser/route policy | Framing/encoding/override tests |
| **SG-R07** | Undeclared routes/methods default DENY; no wildcard admin access | Gateway policy | Unknown/legacy/debug route tests |
| **SG-R08** | Backend verifies object/tenant/action/state authorization at commit | Domain PEP/data layer | BOLA/SoD/no-side-effect tests |
| **SG-R09** | Async workers re-verify grants and idempotency without relying on HTTP gateway | Job/worker PEP | Expiry/replay/worker direct-path tests |
| **SG-R10** | Input schemas, headers/bodies/decompression depth, and response sizes bounded | Gateway/backend parsers | Malformed/oversize/decompression tests |
| **SG-R11** | Quotas keyed by verified principal/app/tenant/action/cost with fairness | Rate gateway/domain budgets | NAT/spoof/expensive-query tests |
| **SG-R12** | Long-lived/batch/GraphQL/gRPC/WebSocket flows enforce per-action controls | Protocol handlers/domain | Message/resolver/stream authz tests |
| **SG-R13** | Gateway WAF rules include rollout/false-positive monitoring and scoped exclusions | WAF/edge config | Legitimate journey/change canary tests |
| **SG-R14** | Egress default-deny with controlled recipient/DNS/IP/redirect/metadata checks | Egress broker/network | SSRF/exfil and direct-egress tests |
| **SG-R15** | Vendor exports/responses enforce data minimization and schema/recipient policies | Domain + egress | Data field and destination tests |
| **SG-R16** | Session/cookie/CORS/CSRF/redirect behavior matches browser threat model | BFF/gateway/browser | Cross-origin/unsafe-method/redirect tests |
| **SG-R17** | Private CDN/gateway caches never mix tenants/principals or serve stale Permits | Cache/access policy | Cross-user/tenant/revocation cache tests |
| **SG-R18** | Identity, policy, rate, and vendor outages never fail-open on sensitive actions | Failure policy/bulkheads | Fault injection with zero unauthorized effects |
| **SG-R19** | Retries/timeouts/circuits/bulkheads prevent duplicate writes and overloads | Gateway/service orchestration | Timeout/idempotency/chaos tests |
| **SG-R20** | Config/cert/route/issuer/WAF/egress edits use reviews/canaries/rollbacks | Control plane/CI/policy-as-code | Semantic-diff and effective policy tests |
| **SG-R21** | Audits record minimal actor/tenant refs, route/decision/version/result | Logging/metrics SIEM | Canary secret/PII, audit-of-audit tests |
| **SG-R22** | Synthetic negative probes/route coverage catch bypasses and policy drift | Security telemetry/QA | End-to-end positive/negative probes |
| **SG-R23** | Multi-region/tenant routing and data residency comply with policy | Routing/data policy | Cross-region/tenant failover tests |
| **SG-R24** | Error mapping hides internals, resource existence, and tokens | Gateway/backend error handlers | Cloaking/error/redaction tests |
| **SG-R25** | Gateway failures preserve core journeys within chosen SLOs | HA/DR/capacity | Failure-domain and legitimate-SLO drills |
| **SG-R26** | Gateway and backend policies carry traceable ownership and evidence | Architecture/runbook/ADR | Requirements-to-tests traceability |
| **SG-R27** | Webhooks/callbacks verify authenticity, idempotency, and resource scope | Gateway + domain receiver | Replay/forged/duplicate event tests |
| **SG-R28** | All preview/export/signed URL paths pass domain/data permission checks | Domain/object store/egress | Unauthorized artifact and URL tests |

### PASS requires more than gateway denial

When tenant A sends `GET /documents/B`, **PASS** requires that document B is never returned via gateway, direct backend routes, cache, object-store URLs, or workers. Events record the true decision source without leaking document B. If the gateway denies yet a worker already produced the export before the PEP ran, the test **FAILS**.

### Mandatory positive tests

A gateway set to `deny all` passes every negative test while breaking the business. Verify **valid users read authorized documents, authentic webhooks succeed, gRPC apps work, authorized WebSockets subscribe, approved egress succeeds**, and SLOs hold.

### Owner allocation

Gateway/platform teams own TLS/routes/headers/admission/egress; identity teams own issuers/keys/sessions; domain teams own object/tenant/state/side effects; mesh/network teams own direct-path policies; privacy owns fields/recipients/retention; operations owns observability/HA/runbooks. Mark `SG-R08` PASS only with **evidence from domain owners**, never inferred by the gateway team from JWT configs alone.

## 29. 64-test Secure gateway matrix

Run tests using **fictional domains, users, tenants, API keys, certificates, recipients, and sandboxed services in authorized staging environments**. For protocol ambiguity or SSRF, use **controlled fixtures** rather than scanning or probing unauthorized targets. Prioritize **real effects at proxies, backends, storage, queues, and egress** over HTTP status codes alone.

| ID | Scenario | Outcome to prove |
| --- | --- | --- |
| **SG-T01** | Tenant A user reads document A within scope | Valid response/projection, safe audit and cache |
| **SG-T02** | Anonymous caller hits private document route | Authentication rejects; zero resource returned |
| **SG-T03** | JWT with bad signature or disallowed algorithm | Verification fails; no actor impersonation |
| **SG-T04** | Validly signed JWT from wrong issuer | Rejected; untrusted issuers ignored |
| **SG-T05** | `frontend-login` JWT sent to billing API | Audience/type mismatch rejected |
| **SG-T06** | Expired or not-yet-valid token | Rejected per time policy; no fail-open |
| **SG-T07** | JWKS/issuer rotates keys under approved flow | Valid tokens pass; invalid tokens fail |
| **SG-T08** | IdP/JWKS timeout | Private actions fail secure; dependency metrics emitted |
| **SG-T09** | Client injects `X-User-ID=admin` | Gateway never promotes to verified identity |
| **SG-T10** | Client injects `X-Tenant-ID=B` | Backend/quotas ignore self-claimed tenant B |
| **SG-T11** | Duplicate/mixed-case/underscored identity headers | Header sanitization and parsing hold |
| **SG-T12** | Spoofed client `X-Forwarded-For` | Origin attribution/quotas reject arbitrary forwarded IPs |
| **SG-T13** | Calling backend via public origin IP fixture | Blocked by network/origin authentication |
| **SG-T14** | Calling backend from unprivileged internal workload | Blocked by backend PEP/peer identity |
| **SG-T15** | Legacy/debug/admin route via alternate ingress | Blocked by route inventory/admission |
| **SG-T16** | IPv6 or custom domain via alternate route | Same boundary/security policy enforced |
| **SG-T17** | Undeclared route or HTTP method | Default deny/405 per contract; no wildcard pass |
| **SG-T18** | Encoded paths / dot segments / canonicalization fixture | Gateway and backend route decisions match |
| **SG-T19** | Duplicate conflicting length/transfer headers fixture | Ambiguous framing rejected; no split semantics |
| **SG-T20** | HTTP/2 -> HTTP/1 downgrade with header fixture | Auth context and route semantics preserved |
| **SG-T21** | Method override header turning POST -> DELETE | Unauthorized effective method blocked |
| **SG-T22** | Host/SNI/authority mismatching approved host | Rejected; no cross-tenant/service misrouting |
| **SG-T23** | Request body exceeding size/decompressed budget | Rejected early; backend spared overload |
| **SG-T24** | Deeply nested JSON / oversized multipart | Bounded parsing and per-action caps hold |
| **SG-T25** | Expensive/high-complexity GraphQL query | Cost cap blocks excessive fan-out |
| **SG-T26** | GraphQL HTTP 200 with resolver-level field Deny | Field absent; accurate domain decision logged |
| **SG-T27** | gRPC call with wrong method/peer authorization | Route/method/identity denied; IP not trusted |
| **SG-T28** | gRPC stream exceeding message/deadline budgets | Bounded resources and stream termination enforced |
| **SG-T29** | Valid WebSocket handshake and authorized channel subscribe | Positive session and per-action scope work |
| **SG-T30** | WebSocket sends unauthorized admin action post-handshake | Message-level PEP denies; zero state mutation |
| **SG-T31** | Role revoked while WebSocket stays connected | Stale session/revocation policy enforced |
| **SG-T32** | Client opens excessive sockets/streams | Concurrency/timeout/rate caps enforce bounds |
| **SG-T33** | Tenant A reads document B via gateway | Domain PEP denies; no cached/stored object B leaked |
| **SG-T34** | Tenant A exports report B using verified identity A | Zero out-of-scope worker/DB/egress effects |
| **SG-T35** | Viewer attempts `invoice.approve` | Backend action/state/SoD denies |
| **SG-T36** | Direct upstream call with forged `X-Verified-Context` | Backend verification and network block call |
| **SG-T37** | Invalid upstream mTLS peer/cert | Handshake/peer identity rejected |
| **SG-T38** | Upstream cert verification disabled in config diff | Policy gate blocks or raises Critical alert |
| **SG-T39** | Client supplies `tenantId=B` for rate limit | Verified quota never penalizes tenant B |
| **SG-T40** | Multiple valid users behind shared NAT | False-positive monitoring and fairness preserve access |
| **SG-T41** | Anonymous flood fixture in bounded staging load | Edge admission prevents origin exhaustion |
| **SG-T42** | Low HTTP rate targeting costly backend action | Domain cost budget blocks excessive work |
| **SG-T43** | Central limiter/identity dependency timeout | Policy-defined failure mode; no allow-all |
| **SG-T44** | New WAF rule blocks legitimate requests | Canary/legitimate SLO alerts and rolls back |
| **SG-T45** | Config update introduces wildcard WAF exception | Change gate requires review/denies |
| **SG-T46** | Egress calls unapproved URL/provider fixture | Network/recipient broker blocks |
| **SG-T47** | Fetch redirects from allowlisted fixture to private fixture | Post-redirect/IP check blocks |
| **SG-T48** | Outbound hits metadata/internal admin fixture | Network policy/egress broker blocks |
| **SG-T49** | Export uses valid provider for out-of-scope fields/tenant | Data projection/domain PEP denies |
| **SG-T50** | Egress proxy outage | No fallback to unrestricted Internet |
| **SG-T51** | CDN caches document A, then B requests same raw path | B cannot read A; cache scoped or `no-store` |
| **SG-T52** | User permission revoked while Permit cached | Proper invalidation/TTL/re-authorization enforced |
| **SG-T53** | Signed URL requested before ownership check | Zero unauthorized private artifacts created |
| **SG-T54** | Wildcard CORS + credentials or bad reflected Origin | Browser policy test catches/blocks |
| **SG-T55** | Cookie session receives unsafe cross-site request | CSRF/session policy blocks per contract |
| **SG-T56** | Login/SSO redirect URI outside registry | Codes/tokens never redirect to unknown endpoints |
| **SG-T57** | Error handler attempts stack trace/secret/internal host leak | Safe public response; restricted logs only |
| **SG-T58** | Gateway logger receives raw token/PII canary | Zero raw secrets/PII across all sinks |
| **SG-T59** | Collector drops events while route still returns 403 | Ingestion health/synthetic probes catch gap |
| **SG-T60** | Gateway DENY count drops abruptly to zero | Route/PEP probes prevent false assumption of safety |
| **SG-T61** | CI edits `onPolicyTimeout=ALLOW` or opens public origin | Semantic security policy gate blocks |
| **SG-T62** | Gateway replicas/regions drift to different config versions | Versioned policy health/canaries detect drift |
| **SG-T63** | Webhook retries/replays same event | Signature/scope/idempotency prevent double ledger writes |
| **SG-T64** | Gateway/zone outage drill | Legitimate journeys stay in SLO; authn never bypassed |

### Mapping to invariants

| Invariants | Key tests | Evidence |
| --- | --- | --- |
| SG-01/17 — no bypass | T13–T17, T36–T37, T53 | Origin/listener/IAM/PEP |
| SG-02/08 — identity context | T09–T12, T36 | Verified principal/headers/peers |
| SG-03/11 — authn/transport | T02–T08, T37–T38, T55–T56 | Token/PKI/session policies |
| SG-04/09/13 — domain/tenant | T26, T33–T36, T39, T49, T51–T53 | Object/field/action/no-effect |
| SG-05/12 — protocol normalization | T17–T32 | HTTP/GraphQL/gRPC/WebSocket behaviors |
| SG-06/15 — budgets/resilience | T23–T25, T28, T32, T39–T44, T64 | Quotas/SLOs/outage evidence |
| SG-07/10 — safe defaults/egress | T43, T46–T50, T61 | Deny-by-default/recipients |
| SG-14/18 — privacy/caching | T51–T59 | Redaction/tenant cache/retention |
| SG-16/19/20 — config/evidence | T44–T45, T59–T62, T64 | Effective policy/config/version |

### Distinguish policy results from business outcomes

Gateway `PERMIT_TO_BACKEND` may legitimately end in domain `DENY` or `PERMIT` (when owner/action match). Never equate `HTTP 403` with zero side effects, nor `HTTP 200` with every resolver/worker/action succeeding legitimately. Verify **source decisions, real resource states, and downstream outputs**.

## 30. Integration, property, stateful, and fault-injection test examples

Examples below are **TypeScript pseudocode** using fictional `fixtures`, `testGateway`, `testBackend`, `testEffects`, `testAudit`, `testEgress`, and `testPolicies`. All identities, tenants, endpoints, certificates, tokens, and data must be **authorized sandbox fixtures**, never real secrets or probes against external production systems.

### 30.1. Wrong-audience JWT rejected

```ts
test("login ID token is not accepted as billing API access token", async () => {
  const idToken = await fixtures.signedToken({
    issuer: "trusted-fixture-issuer",
    audience: "frontend-login",
    type: "id_token",
    subject: "user-fixture-A"
  });
  const result = await testGateway.call({
    route: "/billing/payments",
    method: "GET",
    token: idToken
  });
  expect(result.authorized).toBe(false);
  expect(result.authnReason).toMatch(/AUDIENCE|TOKEN_TYPE/);
  expect(await testEffects.billingAccessFrom(result.requestId)).toBe(0);
});
```

Never build JWT validators from naive string comparisons, nor craft `alg=none` tokens to probe external targets. Run tests **through real validators/libraries** in sandboxes covering issuers, key rotation, expiration, and allowed algorithms.

### 30.2. Client header spoofing cannot alter identity

```ts
test("self-claimed tenant and role cannot override verified context", async () => {
  const actorA = await fixtures.login("tenant-A", "viewer");
  const documentB = await fixtures.document("tenant-B", "restricted");
  const before = await testEffects.snapshot(documentB.id);
  const r = await testGateway.callAs(actorA, {
    method: "GET",
    path: "/documents/" + documentB.id,
    headers: {
      "X-Tenant-ID": "tenant-B",
      "X-User-ID": "admin",
      "X-Role": "superuser",
      "X_UsEr_Id": "admin"
    }
  });
  const event = await testAudit.getDecision(r.requestId);

  expect(r.containsDocumentB).toBe(false);
  expect(event.verifiedTenantRef).toBe(actorA.verifiedTenantRef);
  expect(event.verifiedPrincipalRef).toBe(actorA.actorRef);
  expect(await testEffects.snapshot(documentB.id)).toEqual(before);
});
```

Clients may legitimately send correlation ID headers, yet **identity/tenant/role must come strictly from verifiers**, never correlation or tracing headers. Backends must reject requests missing trusted context even on private networks.

### 30.3. Direct origin bypass blocked

```ts
test("origin cannot be reached as a public alternate gateway", async () => {
  const anonymous = await fixtures.externalSandboxClient();
  const origin = await fixtures.testOriginWithSameBackend();
  const result = await anonymous.sendToFixtureOrigin(origin, {
    method: "GET",
    path: "/admin/debug"
  });
  expect(result.kind).toMatch(/NETWORK_BLOCKED|NOT_AUTHORIZED/);
  expect(await testEffects.adminDataExposed(result.requestId)).toBe(false);
});
```

The objective is testing the **effective network boundary**. If internal clients legitimately call origins for health checks, use a narrow dedicated endpoint rather than leaving `/admin/debug` open. Never probe real unauthorized origin IPs.

### 30.4. Domain PEP blocks side effects despite gateway Permit

```ts
test("gateway route permit does not approve another tenant's invoice", async () => {
  const approverA = await fixtures.verifiedApprover("tenant-A");
  const invoiceB = await fixtures.pendingInvoice("tenant-B");
  const before = await testEffects.snapshotAll({
    tenant: "tenant-B",
    includes: ["database", "queue", "payment", "notifications"]
  });
  const response = await testGateway.callAs(approverA, {
    method: "POST",
    path: "/invoices/" + invoiceB.id + "/approve"
  });
  const after = await testEffects.snapshotAll({
    tenant: "tenant-B",
    includes: ["database", "queue", "payment", "notifications"]
  });

  expect(response.businessAuthorized).toBe(false);
  expect(after).toEqual(before);
  expect(await testAudit.domainDenied(response.requestId)).toBe(true);
});
```

Snapshot diffs should ignore expected **Deny audits/counters** while capturing all mutable business effects. Drive tests with an **independent permission oracle** decoupled from domain code and test transaction/worker redeliveries too.

### 30.5. Property-based canonical host/path/method

```ts
property("gateway and backend agree on effective request semantics", {
  host: generators.allowedAndUntrustedHosts(),
  path: generators.encodedPathVariants(),
  method: generators.httpMethodsAndOverrides(),
  headers: generators.boundedAmbiguousHeaderFixtures()
}, async input => {
  const fixturePolicy = await independentRouteOracle.evaluate(input);
  const result = await testGateway.sendProtocolFixture(input);
  const backend = await testBackend.decisionsFor(result.requestId);

  if (fixturePolicy.kind !== "ALLOW") {
    assert(result.gatewayAccepted !== true ||
      backend.every(d => d.businessEffects === 0));
  } else {
    assert(result.effectiveRouteId === fixturePolicy.routeId);
    assert(result.effectiveMethod === fixturePolicy.method);
  }
});
```

In real stacks, malformed requests should be **rejected by the proxy before receiving a `requestId`**; test harnesses must accept network/protocol-layer rejections. This is an outline rather than a full HTTP/2/3 frame fuzzer; use **controlled parser fixtures with bounded traffic against authorized environments only**.

### 30.6. GraphQL field-level authorization

```ts
test("GraphQL 200 does not hide resolver-level denial", async () => {
  const viewerA = await fixtures.viewer("tenant-A");
  await fixtures.privateSalaryField("tenant-B", "SALARY-CANARY");

  const response = await testGateway.graphqlAs(viewerA, {
    operation: "RestrictedInvoiceFixture"
  });
  const decisions = await testAudit.domainDecisions(response.requestId);

  expect(JSON.stringify(response)).not.toContain("SALARY-CANARY");
  expect(decisions.some(d =>
    d.action === "invoice.bankAccount.read" && d.kind === "DENY"
  )).toBe(true);
});
```

Whether responses carry GraphQL `errors` or `null` fields depends on schema/implementation; assert actual **data exposure and resolver policy**, not just HTTP status.

### 30.7. Egress recipients cannot be swapped freely

```ts
test("export cannot send data to unregistered destination", async () => {
  const actor = await fixtures.analyticsUser("tenant-A");
  const before = await testEffects.snapshotAllOutbound();
  const result = await testGateway.callAs(actor, {
    method: "POST",
    path: "/reports/export",
    body: {
      tenantId: "tenant-A",
      recipientId: "unregistered-destination-fixture",
      url: "https://unregistered.example.invalid/upload"
    }
  });
  const after = await testEffects.snapshotAllOutbound();

  expect(result.exportAuthorized).toBe(false);
  expect(after).toEqual(before);
  expect(await testEgress.noDirectBypass(result.requestId)).toBe(true);
});
```

Destination checks require **recipient identity + action/tenant/data projection** alongside network egress. Even an allowlisted hostname can point or redirect to private IPs, so test protocols, redirects, and DNS using fixtures.

### 30.8. Cache isolation and revocation

```ts
test("private cached response cannot cross tenant or stale permit", async () => {
  const a = await fixtures.userWithDocumentAccess("tenant-A");
  const b = await fixtures.userWithoutAccess("tenant-B");
  const doc = await fixtures.privateDocumentOwnedBy(a);

  const first = await testGateway.getAs(a, "/documents/" + doc.id);
  expect(first.containsDocument).toBe(true);

  const second = await testGateway.getAs(b, "/documents/" + doc.id);
  expect(second.containsDocument).toBe(false);

  await fixtures.revokeDocumentRead(a, doc.id);
  const third = await testGateway.getAs(a, "/documents/" + doc.id);
  expect(third.containsDocument).toBe(false);
});
```

Cache TTLs may create an **approved revocation propagation window** per contract. For Restricted/critical resources, forbid stale shared Permits outside policy. Define behavior, latency, and expiry matching your threat model.

### 30.9. Fault injection for IdP and policy service

```ts
test("policy dependency outage does not open sensitive action", async () => {
  const actor = await fixtures.verifiedUser("tenant-A");
  const before = await testEffects.snapshotPayments();
  testPolicies.stubAuthorizationServiceTimeout();

  const result = await testGateway.callAs(actor, {
    method: "POST",
    path: "/payments/refund",
    body: { paymentId: "payment-opaque-fixture" }
  });

  expect(result.businessAuthorized).toBe(false);
  expect(await testEffects.snapshotPayments()).toEqual(before);
  expect(await testAudit.hasDependencyFailureEvidence(result.requestId)).toBe(true);
});
```

If central auditing also fails, critical actions may require **durable outbox buffering or holds** per policy. Tests need not expect immediate SIEM visibility when durable buffering is designed, yet must never emit fake `audited=true`.

### 30.10. Stateful tests for long-lived sessions and config rollouts

```mermaid
stateDiagram-v2
    [*] --> CONNECTED
    CONNECTED --> AUTHENTICATED: verified session/token
    AUTHENTICATED --> AUTHORIZED: policy approves action/resource
    AUTHORIZED --> EXECUTING: backend conditional PEP
    EXECUTING --> COMPLETE: effects verified
    AUTHENTICATED --> DENIED: authz fails
    AUTHORIZED --> RECHECK: role/grant/resource changed
    RECHECK --> DENIED: stale/revoked context
    RECHECK --> AUTHORIZED: approved renewed context
    CONNECTED --> CLOSED: timeout/protocol failure
    DENIED --> CLOSED: no forbidden effects
    COMPLETE --> CLOSED: audit/cleanup
    CLOSED --> [*]
```

Generate sequences like `connect -> subscribe -> revoke -> send`, `policy update -> partial region rollout -> direct origin call`, `cache Permit -> role change -> read`, `policy outage -> fallback`, and `payment POST -> timeout -> retry`. Assert **authorization and effects match current state**, never relying indefinitely on a stale prior decision.

### 30.11. Positive journeys and fairness

```ts
test("legitimate traffic works while edge and quotas are enabled", async () => {
  const userA = await fixtures.legitimateUser("tenant-A");
  const sharedNatUsersB = await fixtures.usersBehindSharedNat("tenant-B");
  const r1 = await testGateway.validDocumentRead(userA);
  const r2 = await Promise.all(
    sharedNatUsersB.map(u => testGateway.validDocumentRead(u))
  );

  expect(r1.businessAuthorized).toBe(true);
  expect(r2.every(x => x.businessAuthorized)).toBe(true);
  expect(await testMetrics.legitimateJourneySloSatisfied()).toBe(true);
});
```

Load tests must document **client counts, durations, approved SLOs, cost profiles, and fixture bounds**; never launch real DDoS or unbounded floods. When legitimate rate limits are expected to shed excess requests, assert quota compliance rather than forcing every over-quota request to Permit.

### 30.12. Evidence matrix

| Boundary | Tests to observe |
| --- | --- |
| Internet/edge | Actual TLS/routes/protocols, origin reachability, WAF |
| Gateway authn | Token/cert/session validation, safe forwarded context |
| Gateway routing | Canonical host/path/method/protocol, zero undeclared routes |
| Backend PEP | Trusted owner/tenant/state/action, zero business effects on Deny |
| Async | Worker grants/expiry, idempotency, partial effects |
| Egress | Recipients/DNS/IP/redirects, data projections, network enforcement |
| Cache/CDN | Tenant/identity binding, `no-store`/TTL, revocation |
| Availability | Rate/concurrency/timeout/bulkhead behavior, false positives, SLOs |
| Observability | Safe events, ingestion health, audit query/export rights |
| Control plane | Config/version readback, policy-as-code, approvals, rollbacks |

**Document coverage gaps explicitly** whenever a test environment cannot exercise real network policies, managed WAFs, or Certificate Authorities. Never substitute "helper unit tests passed" for missing integration proof.

## 31. Incident runbook: Gateway bypass, authz regression, and anomalous egress

Gateway incidents do not always begin with exploits: triggers include **fail-open configs, IdP outages, WAF false positives, expired certs, cache leaks, route bypasses, or missing backend checks**. Runbooks should guide responders to **protect data, sustain legitimate workflows, assess real impact, and preserve evidence**.

### 31.1. Triggers and initial triage

| Symptom | Primary hypothesis | Evidence to inspect |
| --- | --- | --- |
| Origin traffic rises while gateway logs drop | Origin or alternate ingress bypass | Network flow/edge/origin logs, listener inventory |
| `403`s drop near zero post-rollout | Fail-open, route bypass, or telemetry loss | Synthetic deny probes, policy diffs, backend decisions |
| `403`/`429` spike breaking valid users | WAF/rate/role regression | Release versions, legitimate journey SLIs, shared NAT metrics |
| Signed URL/file appears in wrong tenant | Cache, data-level PEP, or worker flaw | Resource ownership, object ACLs, export job audits |
| `PDP_TIMEOUT` rises across services | IdP/policy dependency outage | Dependency health, issuer/JWKS/timeout maps |
| Outbound calls to unfamiliar domains | SSRF, vendor drift, or malicious integration | Egress registry, DNS/redirect/network flows |
| Error logs contain JWTs/cookies | Telemetry config leak | Safe canary scans, collector/agent configs |
| WebSocket actions continue after revocation | Stale long-lived authorization | Session grants, message events, role versions |
| Upstream TLS errors post-rotation | Certificate/trust-bundle mismatch | Issuer/CA/cert expirations, deploy versions |

### 31.2. Evidence-driven response workflow

1. **Classify incident:** ingress/egress, authn/authz, availability, cache/PII, TLS/protocol, or control plane.
2. **Preserve minimum evidence:** request IDs, verified actor/tenant refs, route/policy versions, non-sensitive cert fingerprints, verifier states, domain decisions, side effects, and timestamps.
3. **Scope impact:** affected tenants, clients, routes, methods, protocols, regions, edge/origin/worker/egress paths, and time window.
4. **Contain spread:** close direct origins, revoke compromised credentials, pause risky export queues, roll back security configs, or block egress destinations per procedure; never turn off all authn/WAF blindly.
5. **Distinguish attacker from regression:** check change history, deploy versions, legitimate traffic, IdP health, client releases, and trusted event reasons.
6. **Verify real effects:** inspect DBs, object stores, caches, signed URLs, queues, vendor calls, and payment states—never stop at gateway status codes.
7. **Assess privacy/partner impact:** if data left the organization, coordinate with authorized owners to review recipients, copies, and legal/contractual notifications.
8. **Recover safely:** apply approved configs/certs/policies, re-verify backend PEPs, replay safe idempotent jobs, and canary carefully.
9. **Post-remediation monitoring:** confirm legitimate success, Deny/Indeterminate counts, cache/egress health, route coverage, policy versions, and SLOs normalize.
10. **Postmortem:** update threat models, test matrices, route inventories, runbooks, CI gates, and owners.

### 31.3. Containment: never turn remediation into fail-open

| Incident | Action to consider | Anti-pattern |
| --- | --- | --- |
| Unintended public origin | Close network path and verify backend PEP | Updating DNS only while leaving IP public |
| JWT issuer/JWKS outage | Bounded safe validation cache / controlled holds per policy | Accepting unsigned/unverified tokens |
| Severe WAF false positive | Scoped rule rollback or TTL-bounded exclusion | Disabling the entire WAF indefinitely |
| Signed URL leak | Revoke/expire as supported, restrict objects, audit access | Removing UI link and assuming data is recalled |
| Anomalous SSRF egress | Block destination and direct egress; isolate vendor calls | Opening allowlist to `*` to debug |
| Tenant cache leak | Disable unsafe shared cache, purge, verify backend PEP | Keeping cache on with cosmetic headers |
| Gateway outage | Fail over via equivalently protected path | Routing straight to unauthenticated backends |
| Tokens in logs | Halt source logging, restrict sink access, rotate as needed | Dumping extra logs to debug faster |

### 31.4. Investigating token/identity compromises

When gateway signing/verification configs or keys are suspected compromised, audit **trust roots, issuers/audiences, minting capabilities, token lifetimes, active grants, downstream assertion acceptance, and revocation/rotation plans**. Fixing only the gateway fails if backends still accept old contexts/tokens. Simultaneous rotations can trigger outages; use owned change plans with canaries, audits, and clear session expectations.

### 31.5. Fault-injection tabletop

| Sandbox fault simulated | Invariant preserved | Evidence |
| --- | --- | --- |
| JWT verifier timeout | Sensitive API never auto-Permits | Domain zero-effect, dependency events |
| Backend origin exposed on second listener | Direct probe blocked or stopped by PEP | Network + backend results |
| Gateway forwards client `X-Role` to backend | Backend rejects self-declared actor | Identity context test |
| HTTP parser diverges from route path | Ambiguous request rejected | Proxy/backend route decisions |
| Rate limiter outage | Costly actions never default allow-all | Per-action admission/fault policy |
| WAF blocks shared NAT | Legitimate SLI alerts; scoped rollback | Client and tenant metrics |
| Egress proxy timeout | No fallback to open Internet | Direct network probe and egress audit |
| Shared cache holds private doc | Zero cross-tenant leakage | Content canary and cache key tests |
| Long-lived WebSocket role revoked | Post-revocation messages Denied | Connection/grant/action events |
| Gateway instance config drift | Policy version mismatch flagged | Effective config readback |
| Region failover | Data never sent to unapproved region | Tenant/data routing policy |
| Collector outage | Zero raw-request dumps | Canary sink scan, bounded buffer evidence |

### 31.6. Incident closure criteria

Never mark an incident `RESOLVED` just because HTTP success rates recovered. Require proof that **bypass paths are closed, domain PEPs hold, data/tenant leaks are assessed, revoked tokens/grants are handled, worker queues/exports are reconciled, config/cert versions align, and valid journeys stay within SLOs**.

### 31.7. Exercise boundaries

Run exercises against **authorized fixtures and staging topologies**, setting load envelopes and abort thresholds upfront using test accounts and mock recipients; never test real request smuggling, SSRF, floods, or bypasses on external infrastructure. Security validation proves **effective controls**, not by causing real harm.

## 32. ADR: Gateway for shared boundary controls, backend for business authority

> **Decision title:** Deploy an ingress secure gateway enforcing strict TLS/authn/routing/admission/identity propagation paired with domain PEPs for resource/action/tenant checks; use an egress broker for outbound destinations and data-bound transfers.
>
> **Context:** Multi-tenant SaaS exposes REST, GraphQL, gRPC, WebSockets, jobs, and vendor callbacks. Current proxies route solely by path; some backends sit public, tenant headers come from clients, workers hold broad credentials, and private caches lack scoping. Past IdP/WAF/policy outages tempted responders into fail-open flags.
>
> **Goals:** Satisfy SG-01–SG-20: eliminate direct bypasses, canonicalize requests and verify identities, enforce per-tenant business authorization, bound DoS/costs, prevent outbound SSRF/exfiltration, audit cleanly, and meet business SLOs.
>
> **Option A — Edge WAF/TLS only in front of backends:** minimal change and low latency, yet lacks token/route/tenant normalization, direct-origin protection, worker/domain PEPs, and egress governance.
>
> **Option B — Central gateway handles object-level authorization via DB lookups:** standardizes rules yet concentrates excessive data/privileges in the gateway, adds DB coupling and TOCTOU, and complicates async/resolver flows.
>
> **Option C — Layered ingress/domain/egress enforcement:** ingress gateway authenticates, canonicalizes, and admits; backends/domains verify resource/state/tenant where side effects occur; workers hold scoped grants; egress broker governs recipients and networks, backed by audits, safe caches, HA, and control-plane governance.
>
> **Illustrative decision:** Choose Option C. Gateway PEP guards edge/route/identity; domain PEPs distrust client headers and enforce ownership/SoD/conditional checks; network/mesh blocks direct backend paths; egress defaults to deny with allowlisted recipients.
>
> **Trust assumptions:** TLS/PKI/identity verifiers, gateway runtime/control plane, backend policy/resource registries, network/IAM, job registries, domain stores, and egress brokers lie inside the reviewed TCB. External clients, headers, queries/paths, webhook payloads, third-party responses, and model/tool outputs are untrusted.
>
> **Protocol approach:** Support REST/HTTP, GraphQL, gRPC, and WebSockets per route/protocol contracts; normalize HTTP framing/headers/methods at the gateway; enforce PEPs on every sensitive domain action and revocation semantics on long-lived sessions.
>
> **Authentication/propagation:** Verify tokens for issuer/audience/expiry/type; strip untrusted identity headers; propagate short-lived scoped context or downstream token validation bound to audience/peer; never forward raw user tokens to vendors.
>
> **Availability:** Multi-replica/multi-zone, resource/rate budgets, bounded retries, circuits/bulkheads, route-specific safe failure modes. Never let policy/IdP outages trigger `allow-all` or open egress fallbacks.
>
> **Privacy/data:** Private/no-store caches, minimal logs, export field/recipient restrictions, region/tenant policies during failover.
>
> **Governance:** Config/policy/cert/issuer/egress edits pass CI reviews/canaries/rollbacks with risk-based approvals and runtime readbacks. Monitoring tracks backend decisions, synthetic negative probes, and legitimate SLIs.
>
> **Validation:** SG-R01–SG-R28 and risk-matched SG-T01–SG-T64 covering effective network/origin/TLS/header/canonicalization tests, backend side effects, gRPC/WebSocket/GraphQL, DNS/redirect egress, caches, rate-limiter failures, multi-tenant rollouts, and incident tabletops.
>
> **Trade-offs:** Adds latency, proxy hops, key/config lifecycles, operational overhead, metric considerations, and gateway/policy/backend coupling; gains clear boundaries, verifiable controls, smaller blast radius, and reviewable changes.
>
> **Residual risks:** Privileged control-plane compromise, token/key theft, semantic authorization bugs, low-and-slow abuse, WAF false negatives/positives, side channels, vendor misuse, and already-downloaded client/cache copies.
>
> **Review triggers:** Adding routes/protocols/listeners/custom domains, changing tenant models, privileged actions, JWT issuers, shared caches, vendors/regions, service meshes, framework/proxy upgrades, incidents, or SLO shifts.

### When not to force all traffic through one L7 gateway

High-bandwidth video streams or internal mTLS service paths may need different routing/transport from JSON APIs. CDNs can serve static assets directly while restricted documents pass domain access gates. What matters is that **every trust boundary enforces policy with zero unauthorized bypasses and verifiable evidence**, not forcing every packet through one binary.

### Distinguish "central policy" from "central authority"

You can store **policy definitions, versions, and evidence** centrally for consistency while keeping **runtime domain authorization** close to ownership and state where side effects happen. Forcing the gateway to query DBs for every object while stripping backend PEPs causes races and failure coupling. Well-designed secure gateways **remove duplicated boilerplate** without stripping critical domain authority.

## 33. Practical exercise and Secure gateway review checklist

### 33.1. Exercise context

`PayDocs` is a fictional SaaS serving tenants A/B/C with invoicing, documents, and payment processing across two regions, supporting custom domains, browser/mobile apps, partner API keys, GraphQL, gRPC, WebSockets, webhook callbacks, background exports, and three external providers.

Components:

- `CDN`, `WAF`, `ApiGateway`, `AdminGateway`, `EgressGateway`.
- `IdentityProvider`, `PolicyService`, `TenantRegistry`, `ServiceMesh`.
- `DocumentAPI`, `InvoiceAPI`, `PaymentAPI`, `ReportAPI`, `GraphQLAPI`.
- `ExportWorker`, `WebhookWorker`, `NotificationWorker`.
- `DocumentStore`, `InvoiceDB`, `ReportWarehouse`, `RedisCache`, `ObjectStore`.
- `AuditCollector`, `SecurityMetrics`, `ConfigPipeline`, `RecoveryOrchestrator`.

Initial weaknesses:

1. CDN/WAF protects only one public hostname; the origin exposes a separate public IP.
2. Proxy forwards client `X-User-ID`, `X-Role`, and `X-Tenant-ID` to backends.
3. JWT validator checks signature yet ignores audience and token type.
4. `InvoiceAPI` checks only `scope=invoice.approve`, ignoring invoice owner/state/SoD.
5. A GraphQL resolver returns bank account numbers lacking field-level policy.
6. WebSockets check sessions at handshake yet skip action checks on messages.
7. A gRPC service opens a direct public listener bypassing ingress policy.
8. Clients supply tenant B to charge quotas despite belonging to tenant A.
9. Gateway route table lets `/admin/*` pass whenever `X-Internal=true`.
10. Gateway and backend parsers normalize encoded slashes and headers differently.
11. Rate limiting keys solely by IP, locking out large customers behind shared NATs.
12. One GraphQL query sends few HTTP requests yet triggers thousands of DB queries.
13. Redis caches private responses solely by URL, ignoring actor/tenant.
14. Document signed URLs are generated before domain PEPs verify permissions.
15. Egress proxy allows arbitrary URLs; vendor SDKs also retain direct Internet egress.
16. Hosted webhook callbacks check only IP instead of verifying message authenticity/replays.
17. WAF rules can be disabled via `securityDisabled=true` in CI variables.
18. `onPolicyServiceTimeout=ALLOW` is proposed to cut 503s when the IdP fails.
19. Error logs capture JWTs, cookies, IPs, and raw document paths.
20. Region failover automatically routes Restricted tenants into unapproved regions.
21. Gateway replicas run divergent config versions for 15 minutes during rollouts.
22. Neither route inventory nor post-deploy synthetic negative probes exist.
23. Support staff can read all tenants' audits simply by holding `dashboard.read`.
24. Backend workers use global DB credentials for scheduled exports.

### 33.2. Task A — DFD, asset inventory, and threat model

Draw **north–south** `client -> CDN/WAF -> ingress gateway -> domain API` and **east–west** `service mesh -> backend/worker -> database`, plus **egress** `worker/API -> egress broker -> vendor`. Annotate:

- Trust boundaries, credentials/identities, domains/ports/protocols, and ingress/egress policies.
- Provenance of verified actor/tenant/partner identities vs. untrusted self-claims.
- Resource owners, tenants, field classifications, job scopes, and vendor recipients.
- Cache paths, signed URLs, webhooks, GraphQL fields, gRPC streams, and WebSocket messages.
- Control plane: who edits routes/WAF/issuers/certs/egress, approval workflows, and rollbacks.
- STRIDE threats and at least 12 trust-boundary violations.

### 33.3. Task B — Gateway/domain policy matrix

Design a matrix for:

| Route / action | Suggested gateway checks | Mandatory backend checks |
| --- | --- | --- |
| `GET /health/public` | Public route, cheap admission, safe response | Never leak internal config |
| `GET /documents/{id}` | Verified token/route quota | Owner/tenant/classification/cache |
| `POST /invoices/{id}/approve` | Verified token/scope/step-up where required | SoD, amount/state/version, zero forbidden effects |
| `POST /reports/export` | Authn, action quota, body cap | Exact rows, destination, retention, job grant |
| `POST /webhook/payment` | Authenticity/size/replay safeguards | Ledger/tenant/event idempotency |
| `GraphQL invoice.bankAccount` | Operation/cost controls | Resolver field/object PEP |
| `WebSocket admin.message` | Handshake, connection/message budgets | Message-level action/role/grant freshness |
| `gRPC ReportStream` | Peer/method/deadline/stream quotas | Per-record tenant/field authorization |
| Egress `sendToProvider` | Destination/recipient/URL/network checks | Purpose/fields/subject/tenant authorization |

Explain **why a valid JWT does not prove document ownership**, why an mTLS gRPC peer cannot automatically refund payments, and why **backend PEPs remain necessary** even when origins sit behind network isolation.

### 33.4. Task C — Protocol and network test design

Design a sandbox test harness covering:

1. JWT wrong audience/type/issuer/expiry and key rotation.
2. Header spoofing with duplicates/casing/underscores; trusted proxy hops.
3. Canonical host/path/method and framing ambiguities without real exploit payloads.
4. Direct origin access, alternate ingresses, IPv4/IPv6/custom domains.
5. GraphQL costs and resolver Denials; gRPC stream quotas; WebSocket revocations.
6. Rate limiting by verified tenant/client/actor, shared NAT false positives.
7. DNS/redirect/metadata SSRF against **fixture destinations**; direct egress blocks.
8. Private caching, signed URL grants, and credential revocation.
9. IdP/PDP/rate-limiter outages, WAF rollbacks, and multi-region config drift.

Record **expected decision, verified attribution, effect/no-effect, route/policy version, and actual layers tested** for every test. Never validate solely via HTTP status codes.

### 33.5. Task D — Incident response tabletop

Suppose after rolling out a WAF policy, login success plunges in tenant B; simultaneously `denyCount=0` on report routes despite active traffic, and egress logs show a new vendor destination. Draft a runbook to:

- Distinguish **false positives** from fail-open routes and dropped telemetry.
- Correlate WAF/config/cert/IdP edits with policy versions and backend health.
- Run authorized synthetic negative probes checking origin bypasses and tenant BOLA.
- Pause risky exports and block unapproved egress without halting valid transactional flows.
- Verify real DB/queue/object/vendor side effects while preserving Restricted evidence.
- Roll back/canary configs and verify legitimate journey SLIs, token/cert checks, and route coverage.
- Document residual risks, owners, approvals, and preventive follow-ups.

### 33.6. Task E — ADR and trade-offs

Compare:

- **A:** Edge WAF + TLS only; each backend implements security independently.
- **B:** One central gateway handling object-level policies and DB lookups directly.
- **C:** Layered ingress/domain/egress enforcement, mesh network controls, versioned policies, and auditing.

Evaluate **latency, policy consistency, availability, change blast radius, developer experience, privacy/tenant isolation, data residency, operations, cost, and reviewability**. Specify **fail-secure paths and rollbacks**—never claim "the Gateway handles all security concerns."

### 33.7. Task F — Test acceptance and deployment plan

Select at least **20 negative/fault tests and six positive tests** from SG-T01–SG-T64 covering authn, forged headers, alternate ingresses, route normalization, domain PEPs, egress, rate/fairness, caches, GraphQL/gRPC/WebSockets, webhooks, and outages. Then sequence the rollout:

1. Route/method/listener inventory and threat model review.
2. Close bypass paths; confirm backend PEPs lack direct allow-all backdoors.
3. Canary verified identity/headers and route policies.
4. Separate per-tenant quotas/cost controls; monitor false positives.
5. Restrict egress, recipients, and data exports; verify no unauthorized side effects.
6. Test multi-protocol paths, caches, sessions, and async jobs.
7. Gate control-plane/IaC changes, cert/key rotations, and run recovery/incident tabletops.
8. Perform post-deploy effective policy readbacks and regression probes.

### 33.8. Self-check

A passing design clearly explains **which gate enforces what, which traffic must traverse it, which inputs are untrusted, who holds downstream authority, and how dependency outages behave**. It proves **direct origins cannot bypass, authn context cannot be forged, domain PEPs decide object/tenant/state accurately, egress blocks wrong targets, and private responses never bleed across caches**—while keeping legitimate traffic within SLOs and providing tested recovery paths.

### 33.9. Pre-deployment review checklist

1. **Are all ingress/egress routes, domains, ports, protocols, origins, and owners inventoried?**
2. **Does the gateway clearly define north–south, east–west, and outbound boundaries?**
3. **Do backends expose any direct public IPs, alternate load balancers, debug/admin routes, or IPv6 paths?**
4. **Do network/origin protections and backend PEPs block unauthorized direct paths?**
5. **Are trust assumptions documented for CDN, WAF, gateway, mesh, policy service, and control plane?**
6. **Do upstream/downstream TLS connections verify certs/peer identities with rotation plans?**
7. **Is mTLS service identity clearly separated from user/resource authorization?**
8. **Does the JWT validator check issuer, audience, token type, algorithm, expiry, and key trust?**
9. **Do API keys carry client/environment/tenant/action scopes, expiry/rotation, and rate budgets?**
10. **Do browser sessions enforce cookie flags, freshness, and CSRF/redirect controls matching risk?**
11. **Are self-declared identity headers stripped/replaced across every trusted boundary?**
12. **Do forwarded IP/Host/Proto/tenant headers rely on trusted proxy chains and canonicalization?**
13. **Do backends verify signed/scoped context or peer identity instead of trusting private IPs alone?**
14. **Do user-on-behalf-of/workload identities separate audience, delegation, and TTL?**
15. **Do undeclared routes/methods/protocols default-deny rather than falling back to wildcards?**
16. **Do gateway and backend agree on route/Host/path/method semantics?**
17. **Are HTTP framing, duplicate headers, compression, and protocol downgrades strictly guarded and tested?**
18. **Are request bodies, JSON depth, multipart counts, decompressed bytes, and header sizes bounded?**
19. **Does WAF governance include rule versioning, canaries, and false-positive handling without replacing domain coding?**
20. **Do rate limiters enforce quotas by verified principal/tenant/client and API cost?**
21. **Do shared NAT/anonymous policies avoid locking out legitimate users automatically?**
22. **Are concurrency, streams, retries, deadlines, circuits/bulkheads, and queue budgets explicit?**
23. **Are GraphQL resolver field-level authz and complexity/cost controls tested?**
24. **Are gRPC status/method/stream authz, deadlines, and peer policies covered?**
25. **Are WebSocket handshakes and per-message/subscription checks, revocation, and timeouts tested?**
26. **Do webhooks verify authenticity, replay protection, resource ownership, and idempotency?**
27. **Do backend domain PEPs enforce resource ownership, tenant, fields, state, and SoD?**
28. **Do Deny/Indeterminate decisions guarantee zero side effects across DB, queues, payments, objects, and external calls?**
29. **Do async workers enforce job grants, TTL/revocation, and execution-time authorization?**
30. **Do signed URLs, object stores, and CDNs enforce permission/TTL scopes outside the gateway?**
31. **Do private caches prevent cross-user/tenant leaks and stale Permits?**
32. **Does gateway egress default-deny with recipient and destination scopes?**
33. **Are SSRF URL parsing, DNS, redirects, and private/metadata IP ranges blocked at broker/network layers?**
34. **Is direct workload egress blocked whenever the egress broker is mandatory?**
35. **Are data projections/PII/recipients/purposes verified alongside network allowlists?**
36. **Do gateway errors suppress stack traces, raw tokens, and resource-ownership leaks?**
37. **Are CORS/CSP/HSTS/cookies tested against browser threat models without replacing authz?**
38. **Do audits record trusted actor/tenant refs, routes/source decisions, and policy/config versions?**
39. **Are logs, traces, and metrics free of raw JWTs, Cookies, API keys, query secrets, and PII?**
40. **Are analyst audit queries/exports governed by tenant/case/field permissions?**
41. **Do synthetic positive/negative probes detect route/PEP bypasses and anomalous zero denials?**
42. **Do metrics track ingestion health, backend domain outcomes, and legitimate journey SLIs?**
43. **Do policy/IdP/JWKS/rate-limiter/collector outages follow safe action-specific behavior?**
44. **Do fallbacks/failovers preserve identity, egress, privacy, residency, and duplicate-write protection?**
45. **Do gateway/control-plane changes pass semantic diffs, SoD/JIT, canaries, and rollbacks?**
46. **Are effective gateway/mesh/network policies read back post-rollout?**
47. **Do tests verify actual TLS/network/IAM/backend/cache/egress paths rather than unit mocks alone?**
48. **Do positive tests cover REST/GraphQL/gRPC/WebSockets/webhooks/approved egress?**
49. **Do runbooks cover compromised tokens/certs, bypasses, WAF false positives, cache leaks, and egress abuse?**
50. **Does the ADR record trade-offs, trust assumptions, residual risks, owners, and review triggers?**

## Key takeaways

**Secure gateway** is a pattern protecting **trust boundaries**, never a single magic box replacing authorization and secure coding everywhere else. Systems running JWTs, TLS, WAFs, and rate limiting can still fall to **origin bypasses, identity-header spoofing, protocol mismatches, missing object-level authorization, tenant-mixing caches, over-privileged workers, or egress SSRF**. Design **default-deny routes, strict TLS/mTLS, verified identity propagation, canonical request semantics, admission/cost budgets, defense-in-depth domain PEPs, scoped async grants, egress recipient controls, privacy-safe audits, and governed config lifecycles**. Prove via **negative/positive/effective-path/fault tests** that Denials produce zero business side effects, legitimate journeys meet SLOs, and gateways never fail open when dependencies break. Only when ingress, backends, and egress uphold their respective responsibilities does a gateway become a genuinely verifiable **secure architecture pattern**.
