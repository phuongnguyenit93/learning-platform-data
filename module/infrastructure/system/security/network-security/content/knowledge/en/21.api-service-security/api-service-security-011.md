# API Versioning and Deprecated Endpoint Controls: Lifecycle, Security, and Safe Migration

## 1. Why Is API Versioning a Network Security Topic?

APIs and network services often outlive individual software releases. One service might simultaneously serve **v1 for legacy mobile apps, v2 for partners, and v3 for a new web client**, alongside administrative endpoints, webhooks, and internal calls. Deploying v3 to production while forgetting that **v1 stays publicly exposed on a load balancer, direct port, or legacy hostname** leaves behind an **unmaintained attack surface**.

**Controlling API versions and deprecated endpoints** means identifying, communicating, monitoring, and enforcing **which versions/routes may be used, during what window, by whom, and under which security policies**. The objective is not merely deleting old URLs: it keeps legitimate customers running during transitions while **never leaving unpatched, untested, or unowned access paths open indefinitely**.

In the **SECURITY_NETWORK_SECURITY** module, this connects directly with **network segmentation, gateways/firewalls, reverse proxies and load balancers, TLS/mTLS, DNS, IDS/IPS, identity management, cloud ingress, and traffic monitoring**. An API version is truly retired only when every **external entry point and internal call path** to the old implementation has been closed per plan.

### Learning Objectives

After this lesson, learners can:

1. Distinguish **API version**, **endpoint**, **contract**, **deprecation**, **sunset**, **end of support**, and **retirement**.
2. Choose versioning schemes via **URL path, hostname, header, or media type**, understanding each trade-off.
3. Assess **backward-compatible**, **breaking**, and security-mandated changes.
4. Design an API catalog tracking **owners, consumers, deadlines, and status** across both gateway and runtime.
5. Use **OpenAPI, `Deprecation`/`Sunset`, migration guides, and telemetry** appropriately.
6. Block retired endpoints via **consistent policies** while preserving authentication/authorization and preventing route bypasses.
7. Plan client migrations, contract tests, canaries, fallbacks, rollouts, rollbacks, and incident investigations.

## 2. Vocabulary and Scope of an API Version

An **API contract** defines how to call an API and what requests/responses mean: routes, methods, query/body schemas, authentication, authorization, status codes, error semantics, pagination, ordering, timeouts, and side effects. An **API version** groups and distinguishes contracts so clients know which behavior is supported.

| Term | Meaning | Does It Mean Already Blocked? |
|---|---|---|
| **Active / supported** | Published, tested, supported, and security-maintained per policy | No |
| **Deprecated** | Discouraged for new integrations; typically has a replacement and migration plan | **Not necessarily** |
| **Sunset scheduled** | Has a planned date to stop serving/change behavior | Not yet, unless current policy blocks |
| **End of support (EoS)** | Standard support ends per SLA; patching/triage may stop or narrow | Depends on contract and live config |
| **End of life (EoL)** | Product/version lifecycle ends per org policy | Does not automatically mean the URL vanished |
| **Retired / removed** | Endpoint no longer served under old contract across controlled paths | Normally **yes** |
| **Disabled / blocked** | Access blocked due to security, incident, or policy | Yes, for in-scope traffic |
| **Shadow / zombie API** | Reachable API missing from official catalogs/governance | Often still callable; high risk |

**Deprecated differs from removed.** An endpoint marked **`deprecated: true`** in OpenAPI yet still returning 200 through the gateway is normal during migration. Conversely, an endpoint deleted from documentation yet still returning 200 on an old hostname **has not been technically retired**.

### 2.1. An Endpoint Is More Than a Path

Two API operations can share a path yet differ by method or selection criteria:

~~~text
GET    /api/v1/orders           List orders
POST   /api/v1/orders           Create order
GET    /api/v1/orders/{id}      Fetch one order
DELETE /api/v1/orders/{id}      Cancel/delete per permissions

Host: api.example.org
Accept: application/vnd.example.orders.v1+json
Authorization: Bearer [redacted]
~~~

An **operation identity** generally needs **hostname/authority, path template, HTTP method, version negotiation, and environment**. Never lump all operations under `/orders` into one policy, because **`POST` and `DELETE` have side effects** distinct from `GET`.

### 2.2. Version Scope Differs from Deployment Scope

Contract **v2** does not equal deployment **release 2.7.14**. A single client-facing v2 may run across multiple builds, regions, cloud accounts, or microservices. A new service release can preserve the v2 contract while patching vulnerabilities without **bumping the public API version**.

**Separate three IDs:** API contract version (`v1`/`v2`), implementation release (build/commit), and configuration/security-policy revision (gateway/WAF/identity). That lets investigators tell whether a legacy failure stems from **contract**, **runtime code**, or **routing config**.

## 3. Governed API Version Lifecycle

~~~mermaid
flowchart LR
    A["Design / Review"] --> B["Preview / Beta"]
    B --> C["Active / Supported"]
    C --> D["Deprecated"]
    D --> E["Sunset scheduled"]
    E --> F["Retired / Blocked"]
    F --> G["Post-retirement monitoring"]
    C -. "Critical security incident" .-> H["Emergency disable"]
    D -. "Critical security incident" .-> H
    H --> I["Approved remediation / migration"]
~~~

Statuses can apply to **an operation, a version, a hostname, a consumer cohort, or an entire API product**. Not every v1 endpoint must retire on the same day, yet any differences must be tracked so no route is forgotten.

### 3.1. Milestones to Separate

| Milestone | Meaning | Mandatory Work |
|---|---|---|
| **T0 – deprecation announced** | Clients notified old contract will be replaced | Publish migration guide, owners, support contacts |
| **T1 – close new onboarding** | Stop issuing new integrations on old version | Align portal/API-key provisioning and gateway policy |
| **T2 – end of normal support** | Stop active feature work under old SLA | Continue fulfilling security/incident obligations per commitments |
| **T3 – sunset/cutoff** | Old path rejected per schedule | Readback across all ingresses, canaries, regression tests |
| **T4 – delete implementation/routing** | Clean up old compute, secrets, IAM, DNS | Eliminate zombie routes; record decommission evidence |

**Never implicitly promise zero critical security patching after EoS** if contracts or policies retain obligations. For public APIs, explicitly publish **support-end dates, request-cutoff timestamps, and data/log retention**, avoiding using EoS, EoL, and Sunset interchangeably.

### 3.2. Endpoint Lifecycle Record

~~~yaml
# Hypothetical lesson schema; not an OpenAPI or vendor-specific standard.
api_id: orders-public
contract_version: v1
operation_id: listOrdersV1
authority: api.example.org
method: GET
path_template: /api/v1/orders
environment: production
owner: team-orders
security_owner: appsec-platform
status: deprecated
replacement: /api/v2/orders
deprecation_announced_at: "2026-01-15T00:00:00Z"
sunset_at: "2026-12-31T00:00:00Z"
last_security_review_at: "2026-10-01T00:00:00Z"
consumer_inventory: partner-register
gateway_policy_id: gw-orders-v1
telemetry_dashboard: orders-api-lifecycle
change_reference: CHG-EXAMPLE
~~~

This sample does not dictate that **every operation in the same version** shares the same sunset date. Live state must be verified on the gateway/runtime; a YAML file alone never proves an endpoint is blocked.

## 4. Versioning Strategies and Security Trade-Offs

### 4.1. Version in URL Path

~~~http
GET /api/v1/orders HTTP/1.1
Host: api.example.org
Authorization: Bearer [redacted]
~~~

**Pros:** clear in gateway path routing, logs, and docs; clients specify versions explicitly. **Cons:** proliferates routes; wildcards like `/api/*` can accidentally reopen v1, and direct backend paths can bypass retirement rules.

### 4.2. Version in Hostname/Subdomain

~~~text
https://v1.api.example.org/orders
https://v2.api.example.org/orders
~~~

**Pros:** clean separation of DNS/TLS/ingress for independent migration. **Cons:** multiplies DNS records, certificates, WAF/ingress configs, and risks **forgetting legacy hostnames**. Removing DNS records does not stop origin IPs/ports from serving.

### 4.3. Version via Header or Media Type

~~~http
GET /orders HTTP/1.1
Host: api.example.org
Accept: application/vnd.example.orders.v2+json
Authorization: Bearer [redacted]
~~~

**Pros:** stable URLs; supports server content negotiation. **Cons:** proxy/CDN caches, security logs, rate limits, and test suites must inspect **version headers**; if defaults vary by client, **cache confusion or policy mismatches** arise.

### 4.4. Version via Query Parameter

~~~text
GET /orders?api-version=2
~~~

Easy to implement, yet query strings often enter logs, cache keys/routing rules vary by platform, and intermediaries can strip or ignore parameters. If used, verify **cache variations, WAF policies, signing/auth, and default behavior**.

### 4.5. Internal Evolution in GraphQL/gRPC

**GraphQL** typically evolves schemas by **adding fields, marking deprecated fields, and migrating per client usage**, rather than spinning up `/v2` URLs. Yet removing fields, changing types, or altering resolver auth remains a breaking/security change requiring governance.

**gRPC/Protobuf** defines APIs via package/service/method and field numbers; schema edits affect **wire compatibility, `reserved` field numbers/names, enum handling, stream semantics**, and auth policies. Sharing a package name never guarantees old clients stay compatible.

### 4.6. Strategy Selection Criteria

| Criterion | Path/Hostname Versioning | Header/Media-Type Versioning |
|---|---|---|
| Gateway visibility of version | Usually direct | Requires header parsing/normalization |
| Cache keys | Naturally split by URL/host | Requires accurate key/`Vary` configuration |
| Per-version policies | Easy to isolate listeners/routes | Must prevent client header spoofing/ambiguity |
| Certificate/DNS maintenance | Higher for host-based | Can share one host |
| Fit for public REST APIs | Very common | Viable with contract/client discipline |
| Shadow endpoint risk | Old paths/hosts remain reachable | Forgotten default/legacy header branches |

**Never mix versioning mechanisms without a strict precedence order.** A request hitting `/v1` with a header asking for `v2` must behave deterministically and be tested—never let the gateway evaluate path while the backend evaluates header and enforces **two conflicting policies**.

## 5. Backward Compatibility Means More Than "JSON Still Parses"

**Backward compatibility** means legitimate clients using an older contract can still execute **promised behavior**, not merely deserialize schemas. A change can remain type-valid while breaking business behavior or security.

| Change | Typical Compatibility | Risks to Test |
|---|---|---|
| Add optional response field | Usually non-breaking for tolerant clients | Strict-schema clients may reject |
| Rename/remove response field | Usually breaking | Mobile/partner parsers fail |
| Add optional request field with old default | Potentially compatible | Validate server defaults and constraints |
| Turn optional field into required | Usually breaking | Old clients hit 400/422 |
| Change number→string or enum values | Potentially breaking | Serialization, exhaustive switches, caches |
| Change pagination/sort defaults | Behaviorally breaking | Missing/duplicate rows, cursor stability |
| Change timezone/currency units | Semantically breaking despite valid JSON | Corrupted business data |
| Tighten auth or required scopes | Breaking yet security-mandated | 401/403 spikes; requires credential migration |
| Tighten validation on malicious input | May affect non-compliant clients | Never roll back security fixes to keep bugs working |
| Drop operation or sunset version | Policy-breaking | Needs timelines, telemetry, notices, fallbacks |

**Semantic versioning (SemVer)** works well for compliant packages/releases, yet does not define API change contracts automatically. Package **major/minor/patch** numbers need not match public API **`v1`/`v2`**. Public APIs need a **written compatibility policy** specifying which edits are permitted without bumping major versions.

### 5.1. Security Fixes Can Break Clients Relying on Bugs

Suppose v1 previously lacked complete **object-level authorization**. Fixing it to reject unauthorized requests causes previously working misbehaving clients to receive **403**. That is **never a reason to leave insecure behavior active** for 100% backward compatibility.

Sound process: **patch the vulnerability, identify affected legitimate clients, communicate/remediate data or access rights, maintain audits**, and grant exceptions only with approved risk controls. Never exempt old versions from authentication, rate limiting, or input validation.

## 6. Inventorying APIs and Identifying Authoritative Sources

A sunset program is unreliable if based solely on **published OpenAPI specs**. Gateway routes, reverse proxy configs, DNS, Kubernetes ingresses, cloud API endpoints, service meshes, traffic logs, and partner SDKs often reveal **live paths** omitted from docs.

### 6.1. Reconciling Source of Truth with Runtime

~~~mermaid
flowchart TB
    S["API registry: owner, version, lifecycle"] --> R["Reconciliation"]
    G["Gateway / ingress routes"] --> R
    D["DNS / hostnames / certificates"] --> R
    C["Cloud / Kubernetes / service mesh"] --> R
    T["HTTP access & tracing logs"] --> R
    P["SDK / Partner / Mobile consumer inventory"] --> R
    R --> X{"Any discrepancy?"}
    X -- "No" --> K["Record last-verified + evidence"]
    X -- "Yes" --> I["Drift ticket, owner, security review"]
~~~

The **registry** states approved intent. **Observed runtime** shows what the system actually serves. An API marked **retired in the registry** while still reachable on another listener or private IP must be treated as **security drift**.

### 6.2. Minimum API Inventory Requirements

| Data Group | Required Fields | Why |
|---|---|---|
| Identity | API ID, operation ID, method, normalized route template, version | Avoid duplicate routes or counting IDs as distinct endpoints |
| Exposure | Hostnames, public/internal, ingress gateway, IP family, region/AZ | Know all access paths |
| Ownership | Product owner, technical owner, security owner, on-call | Incident handling, change approvals |
| Lifecycle | Active/deprecated/sunset/retired, effective timestamps, timezone | Enforce exact cutoffs |
| Consumers | SDK/app versions, partner/client IDs, service accounts, owner contacts | Notify and track long tails |
| Auth | Scheme, scopes, issuer/audience, BOLA/BFLA policies, mTLS if used | Avoid gaps on old versions |
| Operations | Backend deployment, OpenAPI/Proto schemas, dependencies | Locate code execution and data access |
| Telemetry | Route version, request rate, active client count, failure metrics | Measure migration progress |
| Security | Risk review, unsupported libraries/CVEs, rate limits, WAF profiles | Prioritize patches or early shutdown |
| Governance | Change ID, exception approvals, sunset notices, rollback | Audit decisions |

**IP addresses and hostnames alone cannot identify operations** behind shared gateways. Conversely, one operation can span multiple hostnames/IPs or **HTTP/2, IPv4, IPv6**. Use **stable contract identifiers** linked to live **exposure points**.

### 6.3. Discovery Does Not Mean Blind Network Scanning

Prioritize **read-only inventories, API gateway exports, route tables, DNS, cloud control planes, logs, and service discovery**. Active probing/scanning belongs strictly within **authorized scope** and test plans. For sensitive endpoints, logging full URLs containing tokens adds risk.

### 6.4. Identifying Clients Sharing NAT

Request totals by source IP do not show how many **integrated clients** exist. One partner may exit multiple IPs, while thousands of mobile users share CGNAT. Track v1 usage via **authenticated client IDs/service accounts, suitably attested app versions, partner contracts, and verified request identities**. Never trust client-supplied **`X-App-Version`** headers as sole proof before blocking a partner.

## 7. Establishing Lifecycle Policies and Time-Bounded Exceptions

Not every API can share identical deprecation windows. **Mobile apps offline for months**, partner webhooks, embedded/IoT hardware, or contractual APIs upgrade at different speeds. Yet exceptions must be **time-bounded, owned, and security-controlled**—never "v1 stays up because nobody dares turn it off."

### 7.1. Classification Template

| Category | Characteristics | Decision Approach |
|---|---|---|
| Public interactive API | Clients typically update relatively fast | Clear notices, metrics, SDK migration, sunset date |
| Partner B2B | Tied to SLAs/contracts and external release cycles | Named consumer owners, test sandboxes, clear support dates |
| Mobile/IoT | Old builds stay offline or cannot update rapidly | Version telemetry, grace policies, safe failure UX |
| Internal service API | Own both producers and consumers | Contract tests, staged rollouts, service discovery |
| Admin/privileged API | High privilege, high bypass risk | Rapid sunset if risky; strict least privilege |
| Vulnerable legacy endpoint | Confirmed flaw or unpatchable stack | Emergency risk-based block; do not wait for marketing schedules |

### 7.2. Criteria for Granting Extensions

An extension should record **consumer ID, operation/version scope, business justification, compensating controls, expiration, owner, approver, metrics, and revocation steps**. Grant extensions only when residual risk stays acceptable.

**Never substitute IP allowlists for authentication**: source IPs change via NAT, ISPs, or shared links. When granting one partner an extension, bind it to **verified client credentials/identities, scopes, and specific operations**. An **extend** grant must never unlock every endpoint in v1.

### 7.3. Deadlines and Timezones

Store lifecycle milestones as **UTC ISO 8601 with explicit timezone**. Announcing "retiring Dec 31" without hours and offsets invites international confusion. A sunset record should state:

~~~text
Deprecated announcement: 2026-01-15T00:00:00Z
Normal support end:      2026-11-30T23:59:59Z
Request cutoff:          2026-12-31T00:00:00Z
Policy execution:        API gateway + backend, under monitored clocks
Owner/exception contact: [public support channel]
Replacement contract:    v2
~~~

This is an **illustrative schedule**. Account for **clock skew, multi-region rollout lag, provider caches**, and delayed cron jobs: a timestamp sitting in a table does not mean every instance cuts off instantaneously together.

## 8. OpenAPI and Contract Catalogs: Signaling Deprecation Properly

OpenAPI supports marking operations or schema items **`deprecated`**. Example:

~~~yaml
# Illustrative OpenAPI snippet, not a complete document.
paths:
  /api/v1/orders:
    get:
      operationId: listOrdersV1
      summary: List orders (legacy)
      deprecated: true
      description: >
        This endpoint is scheduled for deprecation.
        New integrations should use GET /api/v2/orders.
      responses:
        "200":
          description: Successful legacy response
~~~

**`deprecated: true` is descriptive metadata**—it does not block HTTP requests or emit warning headers automatically. Wire metadata into **developer portals, SDK generation, linting, gateway policies, and migration workflows** to achieve real warnings and enforcement.

### 8.1. What Notices Must Publish

A high-quality notice answers:

1. Which exact endpoints/operations are deprecated, from which version and environments?
2. Why migrate: schema, behavior, performance, or **security requirements**?
3. What is the replacement endpoint and field/status-code mapping?
4. Must **OAuth scopes, API keys, mTLS certs, or webhook secrets** be reissued?
5. Do **pagination, ordering, idempotency, rate limits, or error semantics** change?
6. Are **deprecation, support-end, and sunset** dates given with timezones?
7. What **HTTP status/body** returns at cutoff, and is it retryable?
8. Are **sandboxes, SDK migration guides, and contact/escalation channels** provided?

### 8.2. Reach Multiple Consumer Roles

Do not email only the original registrant and assume all apps/partners noticed. Use **developer portal banners, release notes, in-product notices, support cases, SDK warnings, partner account managers, and API response signals**. Internally, use **CI contract checks, service catalogs, change tickets**, and owner reviews.

## 9. HTTP `Deprecation`, `Sunset`, and Guidance Link Signals

HTTP provides standardized headers to signal that a resource is **deprecated or slated to stop responding**, complementing formal documentation.

### 9.1. `Deprecation` Response Header

**`Deprecation`** (standardized in RFC 9745) announces resource deprecation appropriately. It **does not imply immediate rejection**. It can carry a **Structured Field Date** per the specification; illustrative example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1768435200
Link: <https://docs.example.org/api/migrate-v2>; rel="deprecation"

{"items":[]}
~~~

In Structured Field Dates, **`@`** precedes Unix epoch seconds; verify the timestamp matches your real published date rather than copying sample numbers. **`rel="deprecation"`** links to migration docs; clients should parse or safely ignore these headers per protocol.

### 9.2. `Sunset` Response Header

**`Sunset`** (RFC 8594) communicates when a resource is expected to **stop responding as before**, formatted as an **HTTP-date**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Sunset: Thu, 31 Dec 2026 00:00:00 GMT
Link: <https://docs.example.org/api/migrate-v2>; rel="sunset"

{"items":[]}
~~~

**`Sunset` is a planning signal**, not an automatic kill switch, and does not always mean the entire server shuts down. Dates can adjust per policy/commitments, provided edits are **communicated** and verified in deployment.

### 9.3. Combining Headers and Caching

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1768435200
Sunset: Thu, 31 Dec 2026 00:00:00 GMT
Link: <https://docs.example.org/api/migrate-v2>; rel="deprecation"
Cache-Control: private, no-store

{"items":[]}
~~~

Here **`Cache-Control: private, no-store`** protects an **illustrative private response**, not a required partner of deprecation headers. For cacheable public resources, configure **cache keys, TTLs, invalidation, and header propagation** per contract. CDNs may otherwise serve stale cached responses past cutoff.

### 9.4. Deprecation Headers Never Replace Server-Side Controls

**Response headers are informational**, not enforcement: they do not force client upgrades, replace auth, block zombie routes, or patch flaws in legacy versions. Relying purely on headers leads organizations to claim "v1 is sunset" while traffic still flows unimpeded.

## 10. Which HTTP Status Should Follow Sunset?

No single status fits every organization or API version. Choose based on contracts, security posture, semantics, and information-disclosure policy.

| Status | Meaning in Typical Contexts | Notes |
|---|---|---|
| **`410 Gone`** | Resource once existed and is intentionally no longer offered | Good for retired endpoints when disclosing existence is acceptable |
| **`404 Not Found`** | Server declines/cannot reveal whether resource existed | Suitable for sensitive resources and anti-enumeration |
| **`401 Unauthorized`** | Missing/invalid authentication | Do not use to mean version retired if retirement is the real cause |
| **`403 Forbidden`** | Authenticated yet unauthorized | Fits insufficient permissions or blocked cohorts |
| **`400 Bad Request`** | Request violates schema/syntax rules | Avoid as generic version cutoff |
| **`406 Not Acceptable` / `415 Unsupported Media Type`** | `Accept`/`Content-Type` negotiation cannot be satisfied | Fits media-type versioning, not general sunsets |
| **`429 Too Many Requests`** | Rate limit hit | Never substitute for retirement status |
| **`503 Service Unavailable`** | Temporarily unavailable, usually recoverable | Avoid labeling permanent retirement as temporary outage |

**`426 Upgrade Required`** refers to **upgrading the HTTP connection protocol** (via HTTP `Upgrade`), **not a generic status asking clients to upgrade API v1 to v2**. Avoid 426 just because the word *upgrade* sounds fitting.

### 10.1. Be Cautious with Automatic Redirects

Never blindly **`301`/`302`/`307`/`308`** every v1 call to v2 without verifying **methods, bodies, schemas, authentication, idempotency, cross-origin redirects, and caching**. A **`308`** preserving method can send a `POST` into an API with different semantics—making auto-redirects unsafe by default.

Better practice: **return explicit policy responses**, link migration docs, and have clients adopt the new contract deliberately. Use redirects only where **semantic equivalence is proven risk-free** and thoroughly tested.

### 10.2. Consistent Error Response Contracts

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store
Link: <https://docs.example.org/api/migrate-v2>; rel="deprecation"

{
  "type": "https://docs.example.org/problems/api-retired",
  "title": "API version no longer supported",
  "status": 410,
  "detail": "This operation was retired. Migrate to v2.",
  "instance": "/api/v1/orders"
}
~~~

**Problem Details JSON** structures error responses cleanly; **`instance`** must not leak internal paths, tokens, or confidential tenant info. Ensure user-specific responses never cache across users, and purge stale CDN caches around cutoffs.

## 11. API Gateways Enforce Lifecycle, Not Alone

An API gateway or L7 reverse proxy can inspect **`Host`, path, method, authenticated client, and headers** to route and reject retired versions. Yet you must also check **direct paths to backends**, internal ingresses, service meshes, private load balancers, legacy DNS records, WebSockets/HTTP/2, and alternate hostnames.

~~~mermaid
flowchart LR
    C["Client / Partner / Mobile"] --> E["DNS / CDN / WAF"]
    E --> G["API Gateway: auth + version policy"]
    G -->|"v2 allowed"| V2["Supported Backend v2"]
    G -. "v1 retired: 410 / deny" .-> OLD["Legacy v1"]
    C -. "Direct origin bypass?" .-> OLD
    OLD -. "Private ingress deny" .-> F["Firewall / SG / NetworkPolicy"]
~~~

**Important:** The dashed `"Direct origin bypass?"` line marks a **risk vector to check**, not an allowed path. If old backends keep public addresses or open private routes from unapproved zones, blocking `/v1` on the main gateway **is insufficient**.

### 11.1. Consistent Policy Chain

Exact execution order varies by gateway, yet security intent must stay clear:

1. Verify **TLS/mTLS and peer identity** at appropriate ingresses.
2. Determine **hostname, normalized route/method, and API version**, rejecting ambiguity.
3. Enforce **authentication, authorization, tenant/resource ownership, and abuse controls** where needed.
4. Apply **lifecycle policy** per version/operation/consumer; never forward retired calls to old code.
5. Apply **WAF, rate/body/timeout limits, and upstream routing** as configured.
6. Backends still verify **application authorization** rather than trusting the gateway blindly.
7. Log **policy version, decision, identity, route, and request correlation** without logging secrets.

Do not assume a rigid sequential order across every product. For instance, a gateway might emit **410 on a publicly retired path before authentication**; whether that fits depends on your **privacy and enumeration threat model**. Ensure **no path skips mandatory checks** even when rules span layers.

### 11.2. Exact Rules Beat Wildcards

~~~text
Desired:
  GET  /api/v2/orders             -> supported handler
  POST /api/v2/orders             -> supported handler
  GET  /api/v1/orders             -> retired response (410)
  POST /api/v1/orders             -> retired response (410)
  /api/v1/*                       -> per-operation policy evaluation
  Unknown method/version/Host     -> safe reject, never fall back to v1

Risks:
  /api/*                          -> proxies everything to legacy router
  /internal/v1/orders             -> forgotten legacy route
  v1.api.example.org              -> legacy hostname left exposed publicly
~~~

**Never just grep for `/v1`** and assume all old paths are gone. Versions also hide in **headers, query params, hostnames, RPC package names**, route rewrites, upstream aliases, and service discovery.

### 11.3. Avoid Route Confusion and Canonicalization Drift

Gateways and backends can disagree on **percent-encoding, slashes, dot segments, case, duplicate headers, HTTP/2 `:path`/`:authority`, and proxy rewrites**. If the gateway evaluates lifecycle rules on one normalized route while the backend parses the raw request onto another, requests can reach **retired handlers**. Enforce **trusted route classification and consistent canonicalization**, reject malformed inputs, and test in staging. Never test bypass strings against unauthorized systems.

## 12. Preserving Authentication and Authorization Across Versions

New versions frequently patch **object-level authorization (BOLA)**, **function-level authorization (BFLA)**, or tenant isolation bugs. Leaving unpatched old versions live lets attackers deliberately **downgrade to v1** for weaker controls.

### 12.1. Example: Same Resource, Two Security Behaviors

~~~text
Supported v2:
  GET /api/v2/orders/{id}
  Requires: authenticated user + owns order / valid delegated scope

Legacy v1 (hypothetical flaw):
  GET /api/v1/orders/{id}
  Only requires: valid token (lacks ownership check)

Risk:
  Attacker or unauthorized client calls v1 to bypass BOLA.
~~~

**Fix:** ensure **object/tenant authorization** runs in the backend or unified layer across **every live version**. If v1 cannot be patched, **block or strictly isolate it** via risk decision rather than keeping a weak path open for legacy clients.

### 12.2. Changing Authentication Schemes

When migrating from API keys to OAuth 2.0/mTLS or updating issuers/audiences/scopes:

- Track **per-consumer credentials**, owners, and expirations without issuing keys loosely.
- Distinguish **401** (authentication) from **403** (authorization); verify expiry/issuer/audience/signature.
- Never accept broad-scoped **v1 tokens** on v2 simply because the issuer matches; enforce distinct **audience/scope policies**.
- Never trust client-sent **`X-User-Id`, `X-Tenant-Id`, `X-Role`** headers as verified identities.
- Allow **dual credential support** only on a time-bounded migration exception—never a permanent backdoor.
- Post-retirement, revoke **API keys/service accounts** dedicated to v1 once no valid dependencies remain.

### 12.3. Security Baselines Must Not Drop on Legacy Versions

| Control | Enforce on Both Live v1 and v2 |
|---|---|
| TLS/peer validation | Approved ciphers and identities; no legacy TLS without formal exception |
| Authentication/authorization | Equivalent resource-level/tenant-level security goals |
| Input validation | Schema/size bounds; never accept dangerous payloads as "legacy" |
| Rate limits | By authenticated consumer/tenant, method, and operation |
| WAF/abuse monitoring | Per protocol/endpoint, tracking false positives |
| Logging | Legitimate identity, operation, status, version, audit ID, PII protection |
| Egress/network segmentation | Block v1 from unintended DB/metadata/admin reachability |
| Vulnerability patching | Patch security bugs or disable service when risk is unacceptable |

**API gateways do not replace business authorization** if they lack per-object order/payment ownership data. Explicitly divide edge, service, and data-layer responsibilities.

## 13. API Versions Across Segmentation, Firewalls, WAFs, and IDS/IPS

### 13.1. Gateways Are One Trust Boundary Among Many

~~~mermaid
flowchart TB
    U["Untrusted Clients"] --> W["CDN/WAF/Rate Controls"]
    W --> G["API Gateway: lifecycle + identity"]
    G --> A["Application v2"]
    A --> DB[("Production Data")]
    I["Internal callers / service mesh"] --> MG["Internal Gateway / mTLS"]
    MG --> A
    L["Legacy application v1"] -. "retired, network blocked" .-> DB
    U -. "origin bypass denied" .-> L
~~~

This does not imply **every** service needs separate public and internal gateways; it highlights that **every network path needs enforcement**. Internal clients are not exempt from version lifecycles or authorization merely for sitting on private subnets.

### 13.2. Legacy Endpoint Hazards in IDS/IPS

Old versions often introduce:

- URIs/headers uncovered by **newer WAF rulesets**.
- IDS/IPS baselines/signatures untested against legacy protocols.
- Noisy **404/410s, auth errors, and version fallbacks** obscuring real endpoint probing in SOC.
- Oversized legacy responses **exposing extra fields** if credentials later leak.
- Proxy rewrites **before/after TLS termination** producing mismatched route logs.

Monitor **traffic to deprecated/retired operations, client identities, rule hits, response statuses, source networks, environments, backend deploys, and change timestamps**. Do not assume every v1 hit is malicious—it can be a forgotten cronjob, old SDK, or long-offline device.

### 13.3. IPv4/IPv6 and Multiple Access Paths

A host may carry **`A` and `AAAA` records** or multiple public/internal load balancers. An IPv4 gateway might block v1 while an IPv6 listener still forwards to legacy code. Test **both address families, all regions, failover routes, CDN-to-origin, and direct backends**, rather than checking a single URL returning 410.

### 13.4. TLS Is Not Version Lifecycle

TLS 1.3 protects **transit**, without indicating API v1 is supported or safe. **API version** and **TLS protocol version** are orthogonal. Retiring TLS 1.0/1.1 does not retire `/api/v1`; retiring `/api/v1` does not guarantee v2 clients enforce strong TLS.

## 14. Migrating Clients and Partners Off Legacy Versions

Do not declare v1 safe to delete simply because **request volume dropped**: partners may run **quarterly batches**, mobile apps stay offline for months, or webhooks fire only on rare events.

### 14.1. Migration Workflow

1. **Identify:** list authenticated consumers active over 7/30/90 days plus rare periodic histories.
2. **Classify:** group by production/partner/mobile/internal/IoT, data sensitivity, and contractual impact.
3. **Notify:** message verified owners/channels rather than relying on a blog post.
4. **Compare contracts:** document fields, auth scopes, errors, pagination, idempotency, webhook payloads, callback verification.
5. **Provide sandboxes:** give clients v2 test environments, fixtures, and SDK release notes safely.
6. **Canary clients:** migrate willing cohorts first, checking success rates, latency, and business correctness.
7. **Enforce cutoff:** block per operation/identity on schedule once risk/approval criteria pass.
8. **Monitor stragglers:** log post-cutoff v1 hits and return helpful errors linking migration guides.
9. **Clean up:** remove old runtimes, routes, docs, credentials, certs/hostnames, and stale tests per process.

### 14.2. Role-Tailored Communication

| Role | Needed Information |
|---|---|
| External partner | Timezone milestones, replacements, sandboxes, auth edits, support contacts |
| Mobile app developer | Minimum supported app version, retry/offline behavior, rollout percentages |
| Internal service owner | Consumer dependency graph, contract tests, deployment plan |
| SRE/Platform | Gateway/CDN routes, monitoring, canaries, rollbacks, decommission checklist |
| Security/SOC | Unpatched legacy risks, identity shifts, expected 410/403 trends |
| Customer support | Clear user messaging and upgrade instructions |

### 14.3. When Clients Cannot Upgrade Immediately

If a partner is temporarily stuck on unsupported vendor software, weigh options **before granting exceptions**: deploy a **hardened compatibility adapter**, shift to policy-controlled file/queue exchange, use an **isolated access gateway**, or sign a time-limited upgrade/retirement agreement.

Never drop **allow-any firewalls** or run unauthenticated endpoints because "the partner can't upgrade." If ongoing risk cannot be brought within tolerance, execute **access termination** with transparent business handling.

## 15. Compatibility Adapters, Strangler Migration, and Data Consistency

A **compatibility adapter** accepts v1 requests, authenticates/authorizes, translates structures to v2, and returns v1-shaped responses. This decouples legacy code yet **does not eliminate all risk**: v1 semantics and old clients remain supported.

~~~mermaid
flowchart LR
    C["Legacy client v1"] --> G["Gateway: v1 still allowed per policy"]
    G --> A["Compatibility adapter: validate + translate"]
    A --> V2["Service v2: authorization + business logic"]
    V2 --> A
    A --> C
    N["New client v2"] --> G2["Gateway v2"]
    G2 --> V2
~~~

### 15.1. Invariants Adapters Must Preserve

- **Authentication, identity, tenant, and object authorization** must be no weaker than backend v2.
- Field transformations must avoid **truncation, currency/timezone shifts, precision loss, or unsafe defaults**.
- Error mapping must never mask 401/403 as **200 OK** or trigger retry storms.
- Side-effecting requests like **`POST`/payments** honor idempotency contracts; never double-send just to compare outputs.
- Path/header version selection must **normalize prior to auth/routing**.
- Adapters must hold **no broader network privileges** to DBs/admin than needed.
- Emit **deprecation/sunset signals** on v1 responses and meter real consumers.

### 15.2. Shadow Traffic and Safe Comparison

**Shadowing** mirrors selected traffic copies to a new system to compare responses. It is valid only when data is classified and **produces zero unintended side effects**. Never mirror **payment `POST`s, PII uploads, or live bearer tokens** into loosely controlled test environments.

Even read requests involve **data permissions, load limits, PII safety, and caching**, and can trigger indirect audit/billing side effects—enforce strict scoping and authorization on shadow paths.

### 15.3. Bounded Rollbacks

If v2 hits a severe bug, **rolling back deployments** never justifies **reopening a vulnerable v1**. Pre-document safe recovery paths in rollout records: fix forward, throttle via bounded queues, fall back to patched releases, or pause sensitive features. **Never leave legacy routes exposed to the Internet as a "recovery backdoor."**

## 16. Telemetry: Measuring Sunset Progress

### 16.1. Count More Than Total Requests

| Metric | Meaning | Caveat |
|---|---|---|
| **Deprecated requests/s** | Traffic still hitting legacy version | Rare batches may have tiny RPS yet high impact |
| **Distinct authenticated consumers** | Client/partner IDs still on legacy | Never equate single IPs with distinct identities |
| **Last seen per consumer/operation** | Most recent valid call | Account for quarterly/annual schedules |
| **Migration adoption** | Share of clients moved to new version | Separate sandbox from production |
| **Legacy API 4xx/410 rates** | Post-sunset attempts | Could be zombie SDKs or probing |
| **Auth failures and BOLA/BFLA denies** | Permission anomalies across v1/v2 | Spikes may show migration bugs or abuse |
| **Gateway-to-backend route drift** | Where old-route calls actually land | Catch lifecycle bypasses |
| **Vulnerability patch backlog** | Unresolved risk in old runtimes/libs | Guides early emergency disablement |
| **Version-specific SLIs** | Availability, errors, latency by cohort | Migration must not silently degrade quality |
| **Exception count/age** | Open extensions and elapsed time | Prevent indefinite legacy support |

### 16.2. Redacted Event Template

~~~json
{
  "timestamp": "2026-12-02T08:30:00Z",
  "service": "orders-public",
  "environment": "production",
  "region": "region-a",
  "authority": "api.example.org",
  "api_version": "v1",
  "operation_id": "listOrdersV1",
  "method": "GET",
  "route_template": "/api/v1/orders",
  "consumer_id": "partner-demo",
  "lifecycle_status": "sunset_scheduled",
  "gateway_policy_revision": "gw-rev-12",
  "decision": "allowed_during_grace_period",
  "response_status": 200,
  "request_id": "req-example-001",
  "authentication": "validated"
}
~~~

**Never log full bearer tokens, API keys, passwords, card data, raw request bodies, or query PII** in lifecycle logs. Log **normalized route templates** instead of URLs carrying order IDs; pseudonymize consumer IDs per retention policy.

### 16.3. A Useful Dashboard

Sunset dashboards should filter by **service/operation, owner, environment, region, API version, client cohort, auth scheme, IP family, and HTTP status**, displaying **legacy volume, remaining consumers, last-seen timestamps, policy drift, and security risks**. When traffic drops to zero, verify **truly zero traffic** vs. **dropped telemetry or route bypasses**.

**Thirty days of zero traffic does not guarantee safe deletion.** Weigh **consumer duty cycles, rare business events, contractual windows, backup/DR paths, and regression tests**.

## 17. Beyond REST: gRPC, GraphQL, WebSockets, Webhooks, and Event APIs

### 17.1. GraphQL Field Deprecation

GraphQL often uses one primary HTTP endpoint, yet schemas evolve across **types, fields, arguments, enums, mutations, and subscriptions**. Fields marked **`@deprecated`** still serve until removed; deleting a field breaks clients even though the URL stays identical.

~~~graphql
type Order {
  id: ID!
  legacyTotal: Float @deprecated(reason: "Use amountCents")
  amountCents: Int!
}
~~~

**Track usage per field/operation**, not just `/graphql` HTTP requests. An old mobile app might query `legacyTotal` after months of silence. Check **GraphQL resolver authorization** too: new field aliases do not automatically enforce the same permissions as retired fields.

### 17.2. gRPC and Protocol Buffers

gRPC identifies operations by **service/method** and protobuf schemas. Migrations can change **package names, methods, wire types, field numbers, streaming behavior, status codes, and deadline semantics**.

Preventive rules:

- Never **reuse deleted field numbers** for new meanings; mark them **`reserved`** properly.
- Wire-compatible additions can still introduce **breaking business semantics/authorization**.
- For service/method renames, run **v1/v2 side-by-side** per plan or behind controlled adapters.
- Verify **HTTP/2/gRPC routing, mTLS service identities, and method-level authorization**, not just health checks.
- When retiring a method, confirm **alternate cluster/service-discovery routes** no longer reach old implementations.

### 17.3. WebSockets and Streaming Endpoints

WebSocket sessions can outlive a sunset timestamp. Define:

1. Are **new connections** to the old version rejected post-cutoff?
2. Do **existing connections** drain until a deadline or sever immediately on critical vulnerabilities?
3. Do protocol messages carry their own **schema/version** post-upgrade?
4. Upon receiving shutdown notices, can clients safely **reconnect to the new version**?

For gRPC streams and Server-Sent Events, specify **drain deadlines and retry/replay semantics**. Returning 410 on new handshakes does not close already-established sessions.

### 17.4. Webhooks and Callbacks

Webhooks reverse direction: **the provider pushes events to partner endpoints**. Versions can live in **payload schemas, event types, signature schemes, callback URLs**, or headers. Sunset planning must check:

- Which callback version partners registered, and whether signatures/mTLS still validate.
- Whether **pending retries** sit in queues formatted under old schemas.
- Which events require replay or dead-lettering, and whether idempotency keys remain valid.
- Whether rotating callback URLs/secrets breaks verification or delivery.
- When retiring v1 events, whether **opt-in/upgrade** flows and deadlines were communicated.

**Never replay batches of live events into sandboxes** during migration tests if events trigger side effects or carry sensitive data.

### 17.5. Mobile, Offline, and Legacy API Clients

Users reopen mobile apps months later, and IoT devices run unpatched firmware. A post-sunset v1 request is not always malicious. Return **actionable error UX** prompting clear upgrades while managing log data safely. For un-upgradable hardware, **rejection, extensions, hardware swaps, or compatibility proxies** require explicit owners and security sign-off.

## 18. Retirement Must Close Every Entry Point

Marking a version retired on a **developer portal** is insufficient. Cross-check an **exposure matrix** across planes:

| Entry Point / Caller | Paths That May Linger | Evidence of Clean Closure |
|---|---|---|
| Public DNS `A`/`AAAA`/`CNAME` | Legacy v1 hosts or specific regions | DNS and network ingresses never reach old runtime unintentionally |
| CDN/WAF | Caches, path rules, legacy hostnames | Rule/config readback, cache checks, direct-origin tests |
| L4/L7 LB | Listeners, host/path, header routes, default backends | Live route maps and ALLOW/DENY regression tests |
| API gateway | API products, operations, consumer overrides | Policy revision, metrics, accurate 410/403/404s |
| Kubernetes | Ingress/Gateway/HTTPRoute, NodePort, Service, sidecars | Effective controller rules, NetworkPolicy, mTLS |
| Cloud | Managed API gateways, private links, function URLs, regional endpoints | Cloud inventory, IAM, SG/NSGs, log reconciliation |
| Internal service mesh | Virtual services, route subsets, service discovery | Traffic from verified service accounts and policies |
| Direct origin | Public IPs/hosts/ports, alternate domains | Network denials and backend auth, not hidden DNS |
| SDK/CLI/mobile | Hardcoded URLs, fallback paths, cached configs | Consumer versions and migration telemetry |
| Batch/webhooks | Low-frequency traffic, retry queues, scheduled jobs | Replay/queue handling and consumer owner sign-off |
| DR/failover | Old configs lingering in backup regions | Tested DR drills never resurrect retired routes |
| IPv6 | Separate `AAAA`/listeners/profiles | Parallel IPv4 and IPv6 testing |

### 18.1. "We Deleted DNS" Can Still Be a Vulnerability

DNS only resolves addresses. Anyone knowing the **origin IP, `Host` header, or private route** can still hit endpoints removed from DNS unless network ACLs or backends block them. **Deleting DNS records is not access control.**

### 18.2. Separating Request Blocking from Runtime Deletion

A low-risk retirement runs in two phases:

1. **Block requests to the old contract** at gateways/ingresses and network boundaries, confirming zero bypasses.
2. **Decommission implementations, credentials, storage access, DNS, certs, deployments, and routes** once no legitimate dependencies remain.

Phase 1 protects immediately before cleanup; Phase 2 shrinks **long-term attack surface**. Before deleting, verify **retention/legal holds, backups/DR, audits, and data migrations**. Never destroy incident-response logs or secrets needed for audits against policy.

### 18.3. Preserve Visibility After Retirement

After deleting v1 backends, retain **redacted ingress rejection telemetry** long enough to catch lagging clients, forgotten integrations, or anomalies. Never keep the v1 runtime alive just for logging; gateways can return **410 or safe denials** without calling legacy code.

## 19. Diagnosing Failures During API Version Changes

Post-upgrade errors may originate in **auth, contracts, DNS/caches, WAFs, gateway routing, SDKs, or data**—never blame deprecation blindly.

### 19.1. Layered Verification Workflow

~~~mermaid
flowchart TB
    C["Client: URL, method, version, request ID"] --> D{"DNS/ingress right?"}
    D -- "No" --> DN["DNS, TLS SNI/Host, IPv4/IPv6, CDN"]
    D -- "Yes" --> V{"Version/operation supported?"}
    V -- "No" --> S["Lifecycle response + migration guide"]
    V -- "Yes" --> A{"Auth / scope / resource permitted?"}
    A -- "No" --> F["401/403 and identity evidence"]
    A -- "Yes" --> R{"Route + schema + backend right?"}
    R -- "No" --> P["OpenAPI contract, proxy rewrites, errors"]
    R -- "Yes" --> O["Business behavior, SLI, dependencies, data"]
~~~

### 19.2. Common Symptoms and Causes

| Symptom | Hypothesis | Verification Steps |
|---|---|---|
| v1 still gets 200 post-cutoff | Gateway/region/backend bypass, open exception | Ingress route readback, consumer identity, timestamp, policy |
| v2 mistakenly gets 410 | Wildcard lifecycle rule shadows v2 route | Normalized paths, methods, route priority, version tests |
| 401 spike post-migration | Changed issuer/audience/token credentials | Redacted auth logs, token policy, client configs |
| 403 spike post-migration | Changed scope/resource permissions | BOLA/BFLA checks, account roles, migration mapping |
| 404 in one region | Unsynced regional DNS/route configs | Regional config snapshots, IPv4/IPv6 |
| 406 or 415 | Unsupported media-type version header | `Accept`/`Content-Type` negotiation, client headers |
| 400/422 spike | Schema/validation tightened | Contract diffs, field defaults, error bodies |
| 429 spike on v2 only | Changed rate-limit key/quota | Client ID, trusted identity, gateway policy |
| HTTP 502/503/504 | Upstream health/routes/timeouts, not necessarily lifecycle | Proxy vs. backend logs, SLIs, trace IDs |
| Legacy mobile app appears after 90 days | Offline/long-tail client | App lifecycle, owner, support strategy |
| Webhooks fail post-migration | Changed signature scheme/secret/callback | Signature verification, queues/dead-letter, event IDs |
| v2 works on IPv4 yet v1 stays open on IPv6 | Dual-stack route drift | `A`/`AAAA`, listeners, network policy, live requests |

### 19.3. Never Alter Status Codes to Mask Errors

When a retired endpoint legitimately returns 410, never switch it to **`503`** or hide it to make availability dashboards look prettier. Separate **expected policy rejections** from **unintended 5xx outages** in metrics. Conversely, if v2 breaks and a misconfigured gateway emits 410, fix **policy classification** rather than telling clients to upgrade again.

## 20. Offline Python Practice: Evaluating Sunset Policies

This lab uses **synthetic in-memory data**, makes zero network calls, reads zero real API keys or logs, and touches no gateway configs. It models **lifecycle decisions** by operation and timestamp, noting that **authorization must execute separately**.

### 20.1. Problem Statement

Orders API schedules v1 sunset for **`2026-12-31T00:00:00Z`**, v2 is active, and one partner holds an approved **short extension until `2027-01-15T00:00:00Z`** on a single operation. Post-cutoff, other clients receive **`410 Gone`**; unknown operations return **`404`** in this lab model.

~~~python
from dataclasses import dataclass
from datetime import datetime, timezone


def utc(value: str) -> datetime:
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("Timestamp must include timezone")
    return result.astimezone(timezone.utc)


@dataclass(frozen=True)
class Operation:
    method: str
    route: str
    version: str
    lifecycle: str
    cutoff_at: datetime | None
    replacement: str | None = None


@dataclass(frozen=True)
class ExceptionGrant:
    consumer: str
    method: str
    route: str
    valid_until: datetime


operations = [
    Operation(
        "GET", "/api/v1/orders", "v1", "sunset_scheduled",
        utc("2026-12-31T00:00:00Z"), "/api/v2/orders",
    ),
    Operation("GET", "/api/v2/orders", "v2", "active", None),
]

exceptions = [
    ExceptionGrant(
        "partner-approved", "GET", "/api/v1/orders",
        utc("2027-01-15T00:00:00Z"),
    ),
]


def decide(
    method: str, route: str, consumer: str, now: datetime
) -> tuple[int, str]:
    """Simulate lifecycle; ASSUMES consumer ID was authenticated elsewhere."""
    now = now.astimezone(timezone.utc)
    op = next(
        (x for x in operations if x.method == method and x.route == route),
        None,
    )
    if op is None:
        return (404, "unknown_operation")
    if op.lifecycle == "retired":
        return (410, "retired")
    if op.cutoff_at is not None and now >= op.cutoff_at:
        allowed = any(
            g.consumer == consumer
            and g.method == method
            and g.route == route
            and now < g.valid_until
            for g in exceptions
        )
        if not allowed:
            return (410, "sunset_cutoff")
        return (200, "approved_temporary_exception")
    if op.lifecycle in ("deprecated", "sunset_scheduled"):
        return (200, "deprecation_notice")
    if op.lifecycle == "active":
        return (200, "supported")
    return (403, "unrecognized_lifecycle_state")


checks = [
    ("GET", "/api/v1/orders", "partner-normal",
     utc("2026-12-20T10:00:00Z")),
    ("GET", "/api/v1/orders", "partner-normal",
     utc("2027-01-02T10:00:00Z")),
    ("GET", "/api/v1/orders", "partner-approved",
     utc("2027-01-02T10:00:00Z")),
    ("GET", "/api/v1/orders", "partner-approved",
     utc("2027-01-16T00:00:00Z")),
    ("GET", "/api/v2/orders", "partner-normal",
     utc("2027-01-16T00:00:00Z")),
    ("POST", "/api/v1/orders", "partner-approved",
     utc("2027-01-02T10:00:00Z")),
]

for method, path, client, timestamp in checks:
    print(method, path, client, decide(method, path, client, timestamp))

assert decide(
    "GET", "/api/v1/orders", "partner-normal",
    utc("2027-01-02T10:00:00Z"),
) == (410, "sunset_cutoff")
assert decide(
    "GET", "/api/v1/orders", "partner-approved",
    utc("2027-01-02T10:00:00Z"),
) == (200, "approved_temporary_exception")
assert decide(
    "POST", "/api/v1/orders", "partner-approved",
    utc("2027-01-02T10:00:00Z"),
) == (404, "unknown_operation")
~~~

Expected output:

~~~text
GET /api/v1/orders partner-normal (200, 'deprecation_notice')
GET /api/v1/orders partner-normal (410, 'sunset_cutoff')
GET /api/v1/orders partner-approved (200, 'approved_temporary_exception')
GET /api/v1/orders partner-approved (410, 'sunset_cutoff')
GET /api/v2/orders partner-normal (200, 'supported')
POST /api/v1/orders partner-approved (404, 'unknown_operation')
~~~

### 20.2. Mandatory Lab Limitations

- **Zero real authentication/authorization**; the function assumes `consumer` was verified upstream. Never grant exceptions using client-supplied values.
- Omits **routing, HTTP parsing, percent-encoding, CDN caching, `Host` headers, TLS, BOLA, tenant/data permissions**, and multi-region convergence.
- **`200`** represents only simulated *policy allow*; real backends can return 201/204/4xx/5xx.
- Exceptions match **exact method and route** rather than wildcards, yet lack scope/approval audits in this minimal code.
- Never deploy this directly to production gateways; production needs transaction/config controls, staging tests, canaries, metrics, and rollbacks.
- Avoid naive datetimes; all timestamps carry explicit timezones compared in UTC.

### 20.3. Extension Exercises

1. Add **`POST /api/v1/orders`** and verify a `GET` exception does not leak to `POST`.
2. Add **`environment`, `region`, `hostname`** to the operation key to detect lingering v1 routes on IPv6/DR.
3. Add **`scope`/`tenant`** and apply lifecycle only after authentic verification/authorization.
4. Add **`disabled_due_to_security_incident`** overriding active exceptions.
5. Emit log events containing **policy ID, status, timestamp, pseudonymous consumer ID** with zero tokens.
6. Implement **pre-cutoff warnings**, 410s with migration links, and distinguish gateway 410s from app-emitted 410s.

## 21. Case Study A: v1 Retired at Gateway Yet Reachable Directly

**Hypothetical Context:** An organization upgrades Orders API from v1 to v2. The main public gateway switches **`/api/v1/orders`** to **`410 Gone`**. Ops reports "v1 is turned off." Yet a standby region still exposes a **misconfigured public-facing internal load balancer**, and the v1 service remains registered on a separate IPv6 subnet.

### 21.1. Symptoms

- Requests to **`api.example.org`** via the main CDN/gateway return 410 as expected.
- v1 runtime logs keep showing **`200` responses** from non-gateway sources.
- **IPv4** endpoints block v1 while **IPv6** listeners/routes stay reachable.
- Network flow logs show traffic hitting the **v1 backend** without passing the new API gateway revision.
- Legacy v1 auth code still checks only token validity, lacking v2's **object authorization**.

### 21.2. Root Cause

The organization equated **"returning 410 on one URL at one edge"** with **"retiring the whole implementation."** It lacked a full inventory of **hostnames, direct origins, regions, IP families, service discovery, and service accounts**, leaving the legacy version reachable across another trust boundary.

~~~mermaid
flowchart LR
    C["External client"] --> G["Main API Gateway"]
    G -->|"v1 → 410 Gone"| STOP["Retired response"]
    G -->|"v2 → allowed"| V2["Orders v2"]
    C -. "Alternate path / IPv6" .-> O["Legacy origin v1 still open"]
    O --> DB[("Orders data")]
~~~

### 21.3. Controlled Response

1. **Contain exposure:** identify all v1 listeners/hostnames/routes, inspect timestamped access logs, without assuming all callers are attackers.
2. **Close high-risk paths first:** for severe authorization bugs, block ingress/backend access under approved emergency controls.
3. **Determine blast radius:** separate IP families, regions, environments, credentials, and accessible data.
4. **Reconcile route state:** audit gateways, cloud LBs, Kubernetes ingresses/NodePorts, security groups, NetworkPolicies, service meshes, and direct origins.
5. **Patch or isolate legacy code:** even with valid exceptions, never run BOLA-vulnerable v1 code—remediate security first.
6. **Verify both ALLOW and DENY:** v2 works cleanly; v1 blocked on every path; unauthorized users cannot read others' objects.
7. **Preserve evidence:** retain audits/logs per policy and investigate if exploitation indicators appear.
8. **Prevent recurrence:** add route-inventory reconciliation, policy-as-code, DR drills, and IPv6 tests to retirement runbooks.

### 21.4. Lesson

**Retirement is a property enforced across every exposure point, not a status tag in a portal.** When legacy code holds severe flaws, returning 410 at one ingress creates a **false sense of reduced attack surface**.

## 22. Case Study B: B2B Partner Fails to Upgrade SDK Before Sunset

**Hypothetical Context:** A partner syncs data only on the first day of each quarter and still uses v1. The 30-day dashboard shows **zero v1 requests**, so product deletes the implementation immediately. On the next quarterly sync, the partner hits 410s and reconciliation stalls.

### 22.1. Why Metrics Misled the Team

- A **30-day window** misses quarterly jobs.
- Missing **partner owner mapping** left nobody confirming v2 test sign-off.
- The partner SDK hardcoded v1 while internal docs had already dropped v1 from the portal.
- Zero **synthetic/contract tests** covered rare sync workflows.
- Contracts may specify longer **support obligations** than internal notices assumed.

### 22.2. Safe Transition Options

| Option | Benefit | Trade-Off and Controls |
|---|---|---|
| Partner upgrades SDK and passes v2 sandbox | Eliminates long-term dependency | Needs release lead time, contract/idempotency tests |
| Keep v1 open on a narrow extension | Avoids immediate breakage | Only if security posture allows; scope by identity/operation and expiry |
| Hardened compatibility adapter | Translates v1 contract onto v2 runtime | Verify auth, data mapping, and zero legacy flaws carried forward |
| Shift to secured batch/file exchange | Suits rare batches lacking realtime need | Adds integration and file/PII protection duties |
| Terminate integration if unsafe | Stops ongoing system exposure | Business/contract impact; needs clear communications |

### 22.3. Action Plan

1. Contact the partner's **technical and business owners** via verified channels.
2. Produce a **`v1 → v2` contract diff** covering auth, field mappings, pagination, and idempotency.
3. Supply sandbox/test data containing **zero real production data**.
4. Run staging trials verifying response/error semantics and batch schedules.
5. If extending, issue a **time-bounded audited exception**—never open v1 to all consumers.
6. Track v1 usage across a full real business cycle to confirm partner cutover.
7. Decommission v1 and remove stale tokens/routes/implementations.

**Lesson:** judge deprecation by **real consumer duty cycles**; relying purely on short-term RPS misses low-frequency, high-impact integrations.

## 23. Threat Modeling Lingering Legacy Versions

| Threat / Failure Scenario | Weakness | Consequence | Defense |
|---|---|---|---|
| **Zombie API** | Uninventoried route, departed owner | Unpatched and unmonitored | Runtime discovery, asset ownership, reconciliation |
| **Version downgrade to bypass auth** | v1 lacks v2's BOLA/BFLA fixes | Unauthorized data access | Patch all live versions or emergency disable |
| **Gateway/backend route confusion** | Paths/headers normalized differently | Requests hit gateway-blocked handlers | Consistent parsing/canonicalization, route tests |
| **Cross-version token reuse** | v1 tokens/scopes trusted broadly on v2 | Lateral/cross-tenant access | Audience, scopes, identity-specific policies |
| **Stale service account abuse** | Credentials unrevoked post-retirement | Unauthorized backend/data access | Credential inventory, revocation, IAM audits |
| **Hidden public origin** | Only DNS/edge rules removed | Bypasses WAF, auth gateway, rate limits | Private ingress, SGs/ACLs/NetworkPolicy, backend auth |
| **Replay during migration** | Shadow/dual-write mutating requests | Duplicate payments/orders | Idempotency, non-prod fixtures, read-only shadows |
| **Invalid cache version mixing** | CDN omits version header from cache key | v1/v2 or tenant responses cross-leak | Cache keys, `Vary`, `no-store` for private data |
| **Silent `301`/`308` redirect** | `POST` v1 re-sent to semantically different v2 | Corrupted data or duplicate charges | Never redirect without proven semantic equivalence |
| **Deprecated route lacks WAF** | Rules attached only to v2 | Legacy HTTP flaws exploited | WAF coverage across all live routes |
| **Old webhook secrets** | Legacy secrets/signature schemes linger | Event spoofing/unauthorized callbacks | Rotation, signature checks, partner lifecycle |
| **Long-tail mobile fallback** | SDK auto-falls back to v1 on v2 errors | Legacy version resurfaces unexpectedly | SDK policy disabling unsafe fallbacks |
| **DR/IPv6 drift** | Policies deployed inconsistently | v1 stays open on standby paths | Canaries/tests across every region and IP family |
| **Excessive lifecycle logging** | Logging tokens/PII to find old callers | Sensitive data exposure | Authenticated consumer IDs, redaction, retention |
| **Uncontrolled exceptions** | Open-ended extensions | Indefinite v1 support | Expiries, approvals, compensating controls, reviews |

### 23.1. Linking STRIDE to API Lifecycles

Across a **data flow diagram (DFD)** (`Internet client → API gateway → version router → app service → database`, plus webhooks and internal callers), assess:

- **Spoofing:** can clients spoof identity/version headers, or does the proxy verify?
- **Tampering:** can routing policies/configs be altered without authorization?
- **Repudiation:** do logs capture version, consumer, operation, decision, and UTC timestamps?
- **Information disclosure:** does the legacy version return extra sensitive fields or leaky errors?
- **Denial of service:** do legacy pools/parsers enforce traffic/rate limits and upstream guards?
- **Elevation of privilege:** does v1 expose admin calls or cross-tenant objects blocked in v2?

### 23.2. Separating Retirement Noise from Probing

Post-cutoff hits to v1 URLs can be **un-upgraded clients, Internet scanners, or deliberate probing**. Rising 410s alone do not prove an attack. Classify by **authenticated identity when present, source, history, rate, HTTP method, WAF/IDS correlation, and policy impact** rather than blocking entire IP blocks on one signal.

## 24. Endpoint Retirement Runbook

### 24.1. Pre-Deprecation

1. Define the **target replacement contract** ensuring equivalent or stronger authorization.
2. Inventory **entry points and client cohorts**, reviewing legal/contractual commitments and security risk.
3. Write **migration guides, error behaviors, API docs, and SDK changelogs**.
4. Assign **technical/product/security owners** and UTC timestamps for support, deprecation, and sunset.
5. Test **OpenAPI diffs, schema contract tests, ingress policies, WAF, and per-version metrics**.
6. Publish schedules via verified channels with **support and escalation paths**.

### 24.2. During Deprecation

1. Emit **`Deprecation`/`Sunset` headers** on eligible responses; ensure CDNs preserve them.
2. Close **new integration onboarding** onto v1 per policy.
3. Monitor **consumer identities, traffic patterns, auth errors, and business workflows**.
4. Migrate cohorts steadily, verifying **data correctness**, not merely 200 OKs.
5. Maintain **security patches/segmentation** across all still-reachable versions.
6. Govern exceptions strictly by **operation, client, owner, and expiry**.

### 24.3. At Cutoff

~~~mermaid
flowchart TD
    A["Approval + inventory freeze"] --> B["Deploy lifecycle policy to all ingresses"]
    B --> C["Scoped canary/rollout"]
    C --> D{"Verify v2 ALLOW and v1 DENY?"}
    D -- "No" --> E["Safe rollback / incident response"]
    D -- "Yes" --> F["Readback routes/regions/IPv4/IPv6"]
    F --> G["Monitor 410s, SLIs, clients, WAF logs"]
    G --> H["Planned runtime & credential decommission"]
    H --> I["Post-retirement monitoring / auditing"]
~~~

1. Verify all **gateways/ingresses/CDNs/backends**, including DR and IPv6.
2. Enable **cutoff blocking** so legacy backends stop receiving unauthorized traffic.
3. Test **v2 ALLOW, v1 DENY, unknown-version safe reject, auth/scope DENY**.
4. Track errors/latencies/SLIs, separating **expected 410s** from 5xx outages.
5. Maintain **safe rollback options** without reopening critical vulnerabilities.
6. Remove old code/runtimes/credentials/DNS after confirming **zero remaining dependencies**.

### 24.4. Emergency Retirement for Critical Vulnerabilities

A **security emergency** may mandate shutting down immediately **without full grace periods**. When doing so:

- Security and incident commanders align with product/owners on impact and authority.
- **Close risky paths via ingress/auth/IAM/network policies** first without deleting data or investigation logs.
- Optionally return a **maintenance response** with safe v2 migration pointers depending on service type.
- Never grant exceptions on vulnerable versions just to dodge SLAs without approved compensating controls.
- Notify consumers per obligations; log UTC timelines and approvals.

### 24.5. Change Record Template

~~~text
CHANGE ID:
API ID / OPERATION / VERSION / HOST / ENVIRONMENT:
OWNER / SECURITY REVIEWER:
MILESTONES: deprecated / support end / sunset / removal (UTC)
REPLACEMENT CONTRACT / SDK / MIGRATION GUIDE:
CONSUMER IMPACT / LAST-SEEN EVIDENCE:
EXCEPTION IDs / EXPIRY / APPROVAL:
AUTH / TENANT / RESOURCE-LEVEL POLICY:
INGRESS INVENTORY: CDN, gateway, LB, IPv4, IPv6, DR, internal
SECURITY: WAF, rate, origin restriction, CVEs and patching
DEPLOY PLAN: canary, stop-new-use, cutoff, backend cleanup
VALIDATION: ALLOW v2, DENY v1, origin bypass, auth, SLI
ROLLBACK: approved safe path and triggers
READBACK / LOGS / POSTMORTEM:
~~~

## 25. Versioning and Retired Endpoint Test Matrix

Tests below target **labs, staging, or authorized systems**. Use only authorized test requests and identities; never brute-force, fuzz, or scan third-party endpoints. Each test must verify both **functional** and **security** outcomes.

| Test ID | Scenario | Expected Result / Evidence |
|---|---|---|
| API-01 | New client calls active v2 operation | ALLOW when authenticated/authorized; SLIs met |
| API-02 | Valid client calls v1 pre-deprecation | Response/contract matches legacy policy |
| API-03 | v1 deprecated, pre-cutoff | Served per policy with appropriate deprecation notices/docs |
| API-04 | v1 post-cutoff without exception | Denied with contract 410/404 without reaching old backend |
| API-05 | Approved consumer/operation exception pre-expiry | Permitted strictly within scope/window and audited |
| API-06 | Expired exception | Denied with zero automatic fallback |
| API-07 | Exception for `GET` v1 attempts `POST` v1 | `GET` grant does not leak to `POST`; method scope isolated |
| API-08 | Unknown Host/version/HTTP method | Safe reject; never misroutes to legacy admin handlers |
| API-09 | URL v1 paired with header selecting v2 | Deterministic policy; rejects conflicting version negotiation |
| API-10 | Media-type version via `Accept`/`Content-Type` | Accurate negotiation; 406/415 where appropriate |
| API-11 | OpenAPI operation marked deprecated | Developer portal/SDK warns; runtime does not prematurely block |
| API-12 | `Deprecation`/`Sunset` response headers | Proper syntax and timestamps preserved by proxies/CDNs |
| API-13 | UTC sunset across multiple regions | Consistent post-convergence decisions, clock sync, readback |
| API-14 | v1 direct origin / alternate hostname | DENIED post-retirement; no gateway bypass |
| API-15 | v1 over IPv6 listener | DENIED equivalently to IPv4; no unintended paths |
| API-16 | v1 in DR region during failover drill | Does not resurrect old policies/routes |
| API-17 | v2 client missing authentication | 401 or policy response; not waived by lifecycle rewrites |
| API-18 | v2 client with token lacking object rights | 403/deny per policy; BOLA test PASS |
| API-19 | v1 client uses v1 scope/token on v2 outside audience | No automatic privilege escalation |
| API-20 | Cross-tenant order access across v1/v2 | DENIED across every live operation |
| API-21 | Identity-based rate limiting across versions | Cannot evade quotas by hopping `v1↔v2` |
| API-22 | CDN cache with `Accept`/header versioning | Never mixes v1/v2 or tenant/user responses |
| API-23 | Legacy client hits `301`/`308` redirect | Never replays side-effecting calls onto mismatched semantics |
| API-24 | Offline mobile SDK reopens post-cutoff | Receives upgrade guidance without unsafe auto-downgrade |
| API-25 | Quarterly B2B batch job | Tracked via owner/migration checks; not missed by 30-day metrics |
| API-26 | GraphQL deprecated field | Field usage tracked, resolver auth enforced, clean migration |
| API-27 | gRPC removed field/service method | Wire compatibility/authorization tested; `reserved` fields intact |
| API-28 | WebSocket/gRPC stream across sunset | New-connection and existing-session drain policies verified |
| API-29 | Legacy webhook schema/signature version | Retries/dead-letter, signatures, idempotency, migration verified |
| API-30 | Compatibility adapter translating v1 to v2 | Preserves tenant identity, authorization, data semantics |
| API-31 | Shadow traffic / v2 canary | Zero double-writes; zero PII leaks to test environments |
| API-32 | v1 has critical security vulnerability | Emergency disable overrides exceptions with full logs/approvals |
| API-33 | Old runtime removed after gateway block | Stale backend credentials/routes revoked; retention respected |
| API-34 | Rollback when v2 fails | Never reopens vulnerable v1; follows approved safe fallback |
| API-35 | Telemetry shows zero v1 traffic | Reconciled at gateway/ingress to tell zero traffic from log loss |
| API-36 | External client calls retired route post-cutoff | Gateway logs redacted metrics without invoking old backend |

### 25.1. Test Result Template

~~~text
TEST ID / CHANGE ID:
UTC timestamp / test owner:
API ID, operation, method and version:
Host, route, environment, region, IPv4/IPv6:
Client cohort and authenticated identity (no secrets):
Lifecycle expected state and policy revision:
Actual decision / response status / backend selected:
Authorization and tenant-object result:
Deprecation/Sunset response metadata:
Gateway, WAF, firewall and application logs:
Application/business outcome and SLI:
Rollback/defect/remaining risk:
~~~

### 25.2. Three Verification Levels

1. **Static:** API inventory, OpenAPI/Proto contracts, policy-as-code, deprecation/sunset dates, exceptions, security reviews.
2. **Runtime:** gateway/CDN/ingress/cloud/IPv6/DR route readback, negotiated auth, backend mappings, access logs.
3. **End-to-end:** authorized clients receive right behavior; **v2 ALLOW**, **v1 DENY post-cutoff**, **cross-tenant/admin DENY**, clear migration notices, zero data loss.

**Passing contract tests alone does not prove retirement is complete**, as forgotten listeners often sit outside CI/CD. Conversely, a gateway 410 alone does not prove v2 compatibility or absence of bypasses.

## 26. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Changing version means bumping the microservice release." | Public contract version differs from build/config revisions. |
| "Deleting v1 from docs retires v1." | Runtime routes, ingresses, credentials, and backends can stay reachable. |
| "Deprecated means requests are blocked." | Deprecated signals migration prep; not yet retired. |
| "EoS, EoL, Sunset, and Retired mean the same thing." | Support, availability, and enforcement milestones differ. |
| "Version is always in the `/v1` path." | Can live in hosts, headers, media types, gRPC packages, or GraphQL schemas. |
| "Bumping minor version guarantees non-breaking." | Schema/semantic/auth changes need testing; SemVer depends on policy. |
| "Adding a JSON field is always compatible." | Strict clients or validation logic can reject unexpected fields. |
| "v1 doesn't need patching since it sunsets soon." | Reachable endpoints carry live risk; patch or emergency-disable. |
| "Fixing BOLA broke old clients so roll back." | Security fixes are mandatory; migrate clients instead of keeping bypasses. |
| "v1 API keys work so allow them on v2." | Re-verify scopes, audiences, tenants, and credential lifecycles. |
| "HTTP 426 is the standard code asking for API v2." | 426 handles HTTP protocol Upgrades, not generic API sunsets. |
| "The `Sunset` header turns off endpoints automatically." | It is only a signal; server enforcement must be implemented separately. |
| "410 and 404 are always interchangeable." | They carry distinct semantics and resource-disclosure trade-offs. |
| "`301`/`308` redirecting `POST` v1 to v2 is always safe." | Methods/side effects/schemas can differ and create duplicate transactions. |
| "Zero v1 hits in 30 days means zero consumers." | Quarterly partner batches, offline mobile apps, or DR jobs may still rely on it. |
| "A partner uses NAT so IP allowlisting is enough." | IP is weak identity; require client auth and scoped operations. |
| "410 at the CDN means every path is closed." | Direct origins, IPv6, private ingresses, and DR routes can stay open. |
| "Deleting DNS removes API access." | DNS is not access control; origin IPs/`Host` headers remain reachable. |
| "Old backend lacks public HTTP so skip credential cleanup." | Stale keys/accounts/routes can still be abused internally. |
| "GraphQL has no versions so needs no lifecycle." | Fields/types/mutations/schemas still need deprecation/removal governance. |
| "gRPC only needs binary wire compatibility." | Business semantics, auth, streaming, and method lifecycles matter too. |
| "Connected WebSockets ignore sunset." | New vs. existing sessions and drain/reconnect rules must be defined. |
| "429 means the API expired." | 429 is rate limiting, not retirement. |
| "HTTPS/TLS 1.3 makes API v1 secure." | Transport encryption does not replace authorization, patching, or version governance. |
| "Rising 410 traffic proves an attack." | Could be un-upgraded clients, SDK fallbacks, or unmigrated batch jobs. |

## 27. Self-Check Questions and Design Exercises

1. **How does deprecated differ from retired?** Deprecated warns against new use and provides replacements; retired stops serving the old contract per policy.
2. **Where does an operation identity go beyond route path?** Host, method, version selection, environment, and often tenant.
3. **Why doesn't deleting DNS close an API?** Origin IPs/alternate paths still accept traffic unless network policies block them.
4. **Why isn't a 30-day request count enough to approve sunset?** Long-tail mobile apps, quarterly partner batches, and DR jobs can sit idle longer.
5. **What does OpenAPI `deprecated: true` do?** Attaches advisory metadata to operations/schemas; it does not block runtime traffic.
6. **Is the `Deprecation` response header a command forcing client upgrades?** No; it is a standardized descriptive signal.
7. **Does the `Sunset` header automatically disable endpoints?** No; separate server/gateway enforcement is required.
8. **When is `410 Gone` appropriate?** When a resource/operation previously existed, is intentionally discontinued, and disclosing that fact is acceptable.
9. **Why isn't `426 Upgrade Required` a general sunset code?** It belongs to HTTP protocol upgrades, not API version semantics.
10. **What makes redirecting `POST` from v1 to v2 risky?** Bodies, side effects, authorization, and idempotency may differ.
11. **How can v1 BOLA be exploited even after v2 is patched?** Callers pick the v1 route to bypass object ownership checks.
12. **Why shouldn't v1 tokens automatically authorize v2?** Audiences, scopes, and resource policies may differ; re-verify and re-authorize.
13. **What fields belong in a partner extension?** Consumer identity, operation, justification, approval, expiry, and compensating controls.
14. **Why do version headers create caching hazards?** Cache keys and `Vary` must prevent cross-version/cross-user poisoning.
15. **What must GraphQL track beyond `/graphql` request counts?** Per-field/operation usage, schema deprecations, and resolver authorization.
16. **What must gRPC guard when deleting fields?** `reserved` field numbers/names, wire compatibility, and semantic/permission shifts.
17. **Must WebSockets shut down immediately at sunset?** Define new connections vs. existing-session draining per contract and risk.
18. **Where can shadowing payment `POST`s go wrong?** Duplicate real transactions; use test fixtures or side-effect-free mechanisms.
19. **Why is 410 on IPv4 insufficient?** IPv6/DR/alternate ingresses can still route to old code.
20. **When is rolling back to re-enable v1 acceptable?** Only with an approved remediation that avoids re-exposing severe vulnerabilities.

### Chapter Capstone Exercise

An enterprise runs REST payment APIs v1/v2, GraphQL for mobile, internal gRPC, and partner webhooks across CDN, WAF, API gateway, multi-region LBs, dual-stack IPv4/IPv6, and a service mesh. v1 is deprecated; three B2B partners run periodic batches, and legacy mobile apps linger. v2 fixes an object-ownership bug still present in v1.

Tasks:

1. Draw an **end-to-end diagram** (`Internet/CDN/gateway/ingress/service/DB`), marking every potential bypass path.
2. Create a **minimal registry** covering REST operations, GraphQL fields, gRPC methods, and webhook event types.
3. Choose a **versioning strategy** and precedence order if both path and header appear.
4. Define **deprecation, support-end, sunset, and runtime removal** dates with UTC/owners/approvals.
5. Propose an **emergency plan for v1 BOLA**: patch, block, adapter, or service termination per policy.
6. Design **client migration** for quarterly batches and offline mobile apps, including extension scopes and expirations if permitted.
7. Write **HTTP response examples** pre- and post-cutoff, justifying 410/404/403 choices.
8. Build **at least 12 test cases** covering v2 ALLOW, v1 DENY, origin bypass, IPv6/DR, scopes, caching, idempotency, and rollbacks.
9. Design a dashboard keyed by **authenticated consumer**, last-seen/usage, exception age, and security events.
10. Write a **decommission checklist** spanning gateway, backend, secrets, docs, DNS, logs, and retention.

**Grading criteria:** the design must both give **legitimate clients clear migration paths** and guarantee **expired endpoints never remain open to unauthorized or unmonitored access**.

## 28. Checklist for Controlling API Versions and Retired Endpoints

- [ ] **API contract registry** tracks version, operation, method, hostname, owner, and environment?
- [ ] **Implementation releases** separated from API contract versions?
- [ ] Versioning via path/host/header/media type chosen with clear precedence?
- [ ] Approved **backward-compatibility and breaking-change** policy exists?
- [ ] Security patches applied across **all reachable versions**, or unpatchable versions blocked?
- [ ] **Deprecated, support end, sunset, retired, and emergency disabled** clearly defined?
- [ ] **UTC timestamps, communication plan, migration guide, and replacement links** published?
- [ ] OpenAPI/GraphQL/Proto/SDK artifacts carry accurate deprecation annotations?
- [ ] **`Deprecation`/`Sunset`/`Link`** headers formatted cleanly and preserved by edge/CDNs?
- [ ] Cutoffs use semantically accurate HTTP statuses, avoiding misusing 426/429/503?
- [ ] **Host/path/method/headers** normalized consistently across gateway and backend?
- [ ] Zero wildcard/default routes sending unknown versions to legacy/admin handlers?
- [ ] Gateway/backend enforce **AuthN/AuthZ, scopes, tenants, and BOLA/BFLA** cleanly?
- [ ] Legacy versions never drop **TLS, WAF, rate limits, logging, or network segmentation**?
- [ ] **CDN, WAF, public/internal gateways, LBs, and direct origins** reconciled?
- [ ] **IPv4/IPv6, all regions, DR/failover, and Kubernetes/service meshes** verified?
- [ ] **Zombie/shadow APIs** detected via registry + runtime reconciliation?
- [ ] Inventory tracks **authenticated clients, SDK/mobile builds, batch jobs, partners, and webhooks**?
- [ ] Policy governs **extension scope, identity, expiry, approval, and compensating controls**?
- [ ] **Contract tests, semantic tests, security ALLOW/DENY, and error contract tests** automated?
- [ ] GraphQL fields, gRPC methods, and streams governed across their lifecycles?
- [ ] Migration adapters preserve **auth/tenant/idempotency** without double-writes?
- [ ] Cache keys/`Vary`, CDN invalidation, DNS, and client fallback paths tested?
- [ ] Redacted telemetry tracks **version/operation/consumer/route/policy revision**?
- [ ] Verified **zero traffic** vs. **telemetry loss or bypass paths**?
- [ ] Canary, rollout, safe rollback, owner, change record, and readback established?
- [ ] Post-cutoff, v1 requests blocked on all paths while v2 remains ALLOWED per permissions?
- [ ] **Stale credentials/service accounts, runtimes, routes, and certificates** revoked cleanly?
- [ ] Logs/audits/backups protected per retention and legal requirements?
- [ ] Runbook exists when **legacy vulnerabilities** force accelerated shutdown?

**Conclusion:** Secure API versioning is a discipline of **contract governance, authentication, network exposure, and consumer lifecycle**—not merely putting `/v1` or `/v2` in a URL. **Deprecated** announces and prepares migration; **sunset/retired** must be proven across live policies, routes, and runtimes across every ingress, region, and IP family. Legacy API versions remain dangerous if unpatched or left reachable via alternate paths. Retiring endpoints safely requires **owned catalogs, UTC milestones, consumer tracking, ALLOW/DENY testing, transition plans, resource revocation, and readback evidence**—keeping legitimate integrations running while steadily shrinking attack surface.
