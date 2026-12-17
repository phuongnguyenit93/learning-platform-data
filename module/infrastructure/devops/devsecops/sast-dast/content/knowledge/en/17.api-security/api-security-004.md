# Testing Versioned APIs and Deprecated/Retired Endpoints

A system may have migrated from `/api/v1/orders` to `/api/v2/orders`, updated its docs, and shipped a new UI, yet **the v1 route still runs** in the gateway, an older service, or another deployment environment. If v2 added tenant authorization checks, response field restrictions, and strict validation that were never backported to v1, users or clients still calling v1 can enter an **outdated security handling path**. Conversely, an old route still responding over HTTP **does not automatically prove a vulnerability**: an endpoint maintained under contract, or a deliberate `410 Gone`/redirect response, can be valid behavior.

The core challenge is **inventorying deployed versions and proving the reachability of each endpoint**, rather than reading only the latest OpenAPI file or running DAST against the current frontend URLs. Testing must account for versions in paths, hosts, headers, queries, media types, GraphQL fields/schemas, and internal routes mapped by the gateway. A route marked “deprecated” in documentation is not necessarily removed from the running app; nor should an old route be called a “zombie endpoint” if the team intentionally maintains it for authorized clients.

This lesson belongs to the **API Security** chapter of the **DEVSECOPS_SAST_DAST** module. The goal is to use **SAST with Semgrep/CodeQL** to inspect route definitions, handlers, and security guards in code; use **DAST with OWASP ZAP**, browsers, and API contract tests to test which endpoints are actually reachable; handle false alerts, coverage gaps, and evidence-backed reporting; and integrate multi-version regression tests into **CI/CD**.

> **Safety scope:** all examples use isolated staging/lab environments with synthetic accounts, tenants, and data. Only test **authorized** hostnames, gateways, methods, and routes. Do not probe hosts/IPs outside the approved list, send attack payloads to production, or brute-scan unapproved API versions. If an old endpoint has side effects, use a resettable copy or test double rather than triggering real transactions.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **API version**, **deprecated**, **sunset**, **retired**, **disabled**, **orphan/shadow endpoint**, and **compatibility route** using evidence.
2. Build an inventory of **version + host + method + route + environment + role + status**, without missing versions carried in headers or gateways.
3. Verify whether an old endpoint **still accepts requests, routes to a backend, or only returns a notice**, separating `404/410` from `401/403/302→200 login` and environment errors.
4. Test core risks—**authentication, authorization/BOLA, excessive data exposure, mass assignment, validation, and rate limits**—across authorized versions.
5. Compare v1/v2 policies using **the same fixture, identity, and business state**, detecting vulnerabilities caused by missing protections during backward compatibility.
6. Combine OpenAPI, code/routes, gateway configs, access logs, ZAP History, and Semgrep/CodeQL to identify **routes present in source yet untested**.
7. Handle **false positives, false negatives, and incomplete analysis** with conclusions separating scope, confidence, and severity.
8. Design regression tests and quality gates when deprecating, sunsetting, or removing an API in **CI/CD**.

## 2. Understanding the API Lifecycle: Old Does Not Equal Retired

Development teams often use terms like “legacy”, “deprecated”, “obsolete”, “sunset”, and “retired” inconsistently. Before testing, align on the **source of truth for lifecycle contracts**, who owns each route, and the policy for remaining dependent clients.

| Status | Practical meaning | Potentially valid runtime behavior | What to verify |
| --- | --- | --- | --- |
| **Active/current** | Primarily supported version | Accepts valid requests per contract | Authentication, authorization, validation, data, and schema |
| **Supported legacy** | Older version still maintained under commitment | Still accepts requests for appropriate clients | Does it receive security patches and match current permission boundaries? |
| **Deprecated** | Recommended for migration; usually has a replacement | May continue operating during transition window | Notices, migration plan, test coverage, and exposure level |
| **Sunsetting / scheduled removal** | Announced retirement milestone | May operate before cutoff; must follow policy after | Effective date, owner, remaining traffic, and migration options |
| **Retired / disabled** | Officially decommissioned endpoint | 404, 410, stable rejection mechanism, or approved migration routing | Can any path still invoke the old handler given valid session/route/host? |
| **Orphan/shadow/unmanaged** | May exist in code/runtime without clear governance/inventory | Varies by environment; not assumed public | Owner, purpose, reachability, policy, and safeguards |

**Deprecated does not mean disabled.** An endpoint marked “deprecated” in OpenAPI may still be validly called by clients during the compatibility period. Conversely, “retired” must be defined by the **expected deployment behavior**: some systems require no route, others return `410 Gone`, or maintain a controlled transition path. Do not force every organization onto one status code.

### 2.1. Visualizing Lifecycle Steps

```mermaid
flowchart LR
    A[Supported API v1] --> B[Release v2]
    B --> C[v1 marked deprecated]
    C --> D[Notify and migrate clients]
    D --> E[Sunset at approved milestone]
    E --> F[Remove route / block old handler]
    F --> G[Verify across environments and monitor regressions]
    C --> H[Continue security patches on v1 while active]
    H --> D
```

In practice there may be parallel branches, hotfixes, and approved exceptions. The testing objective is not forcing every client to upgrade overnight, but **ensuring no maintained route operates outside security policy and no supposedly removed route still processes data**.

### 2.2. Deprecation and Sunset Are Operational Signals, Not Security Verification

OpenAPI can mark operations or components with `deprecated: true`. APIs may publish migration schedules via documentation, release notes, version support policies, or lifecycle headers like `Deprecation`/`Sunset` when properly implemented. These signals help clients plan, yet **do not disable endpoints, enforce authentication, or fix authorization flaws**.

Do not conclude “route is retired” just because newer docs omit it. Ask the API owner for the **lifecycle decision, effective date, host scope, and expected behavior**.

### 2.3. Separating UI Removal, Doc Removal, and Runtime Removal

| Evidence | What can be concluded | What remains unproven |
| --- | --- | --- |
| Frontend no longer calls v1 | One UI/client switched paths | Whether mobile apps, partners, or direct callers still use v1 |
| New OpenAPI omits v1 | Published contract may have changed | Whether router/gateway/backend actually stopped serving it |
| v1 controller deleted from main repo | Handler absent in inspected source | Whether sidecars, old artifacts, caches/gateways, or other deploys remain |
| Gateway returns 404 to a guest request | Guest cannot reach the route in that case | Whether authenticated requests or other hosts reach the old backend |
| Lab checks all approved paths after removal | Supports retirement within **tested scope** | Whether out-of-scope environments/clients also removed it |

## 3. Why Older API Versions Can Expand the Attack Surface

### 3.1. Uneven Security Patches

For example, v2's service added `tenant_id = currentTenant` and trims returned fields. V1 still runs an older repository query by `id` without tenant binding, or serializes an entity containing internal fields. Clients calling v1 can expose **BOLA/excessive data exposure**, even while the main UI uses the safer v2 path.

**You cannot assert v1 is vulnerable merely because it is old.** Compare controllers, services, repositories, filter chains, and responses against the contract; an organization may share one patched implementation across both versions.

### 3.2. Divergent Auth/Security Policies Between Gateway and Backend

A gateway might apply `JWT validation` to `/api/v2/**` while an older `/v1/**` matcher was left unupdated. Backend v1 might trust the gateway to authenticate and omit object-level permission checks. Or API v1 might live on a legacy hostname that bypasses the primary gateway.

Never infer an endpoint is public from external config alone: verify **the actual request path, filter layers, and data-level permissions**.

### 3.3. Schema/Validation Drift

V2 may restrict updatable fields and strip dangerous parameters; v1 may still accept request bodies containing unauthorized fields. In API design, this can cause **mass assignment/over-posting** if the system binds client input directly onto models and modifies sensitive fields.

Signs to audit:

- v1 request DTOs accept more fields than necessary;
- entities used directly as request bodies;
- server-managed fields like `role`, `tenantId`, `ownerId`, or `status` accepted from clients;
- ORM/serializer processing without a field allowlist;
- v1 validation/mapping differs from current policy.

### 3.4. “Retired” APIs Still Receiving Traffic

A route absent from the new UI might still be called by older mobile app versions, partners, batch jobs, or other services. Blocking it abruptly can cause business outages. Security testing should pair with **usage observability** and a **migration plan**.

Traffic may hide behind gateways/CDNs, internal jobs, or incomplete logs. Seeing zero requests during one window **does not prove zero clients remain**, especially for monthly or event-driven jobs.

### 3.5. Version Changes Causing Non-Security Failures

Switching responses to `404`/`410` or redirects can break clients that mishandle the new response, triggering retry storms or queue backlogs. That is an **availability/compatibility risk**, not inherently a vulnerability; test migrations, health, and load shedding as planned.

## 4. Versioning Can Live at Multiple Layers, Not Just `/v1` in the URL

### 4.1. Versioning Styles

| Style | Example | Easily missed detail |
| --- | --- | --- |
| Path prefix | `/api/v1/orders` → `/api/v2/orders` | v1 router still open at gateway/backend |
| Host/subdomain | `v1.api.example.test` → `api.example.test` | Old host retains DNS/ingress or certificate |
| Query parameter | `/api/orders?apiVersion=1` | Code defaults to another version or lacks allowlist |
| Header | `X-Api-Version: 1` | Gateway/cache handles inconsistently |
| Media type negotiation | `Accept: application/vnd.example.orders.v1+json` | Wrong default client behavior or endpoint accepts old types |
| GraphQL | Fields/queries/mutations marked deprecated | Same `POST /graphql`, old fields remain callable |
| RPC/gRPC | Older package/service/method versions | Absent as typical REST URLs in ZAP History |
| WebSocket message protocol | Versioned operation/message types | Same handshake, different internal behavior |

Path-based versions are easier for crawlers to spot than header-based versions or GraphQL schemas. Inventories built solely from “observed URLs” can **miss many active API contracts**.

### 4.2. Routing Layer Map

```mermaid
flowchart TD
    C[Web/mobile/partner clients] --> DNS[DNS / host / CDN]
    DNS --> GW[Ingress / API gateway / WAF]
    GW --> R[Application router / version negotiation]
    R --> V1[v1 controller / compatibility handler]
    R --> V2[v2 controller]
    V1 --> S1[Service / repository / data]
    V2 --> S2[Service / repository / data]
    GW --> GONE[410 / 404 / approved retirement response]
```

An old route may be blocked at the gateway while the handler remains in the backend. Distinguish **vulnerabilities reachable within current scope** from **risky code that could become reachable if routing changes**. If direct backend access paths exist **within approved scope**, test them via authorized methods; never bypass firewalls or scan subnets to hunt for direct IPs.

### 4.3. Schema Versions and Data Versions

API versions do not always correspond 1:1 to database schema versions or deployment artifacts. API v1 may run on the exact same code and DB as v2; a new client may also send old formats. When reporting, record **API contract version**, **artifact commit**, **runtime environment**, and **relevant schema/feature flags** as separate fields to avoid conflating concepts.

## 5. Versioned API Surface Inventory: Combining Multiple Evidence Sources

### 5.1. Sources to Reconcile

| Source | What it discovers | Limitations |
| --- | --- | --- |
| OpenAPI/Swagger contracts | Routes, methods, schemas, security requirements, `deprecated` | May drift from runtime or omit internal routes |
| Controllers/routes in code | Mappings and version negotiation written at commit | May not be deployed or may be blocked by gateway |
| Authorized gateway/ingress policy | Hosts, path rewrites, auth policies, routing | Does not prove whether the handler executes |
| Access logs/APM | Real requests by host/route/method, time, errors | Missing traffic does not prove nonexistence; headers/versions may be omitted |
| ZAP Sites/History | URLs and real requests/responses proxied | Misses traffic from other clients/servers or unproxied paths |
| Browser/mobile/API tests | Real role/state journeys | Covers only configured versions/clients |
| Semgrep/CodeQL | Route definitions, source-to-sink paths in code | Cannot verify runtime gateway reachability alone |
| CMDB/API catalog and retirement tickets | Ownership, support policy, sunset dates | Often lags behind changes |

**No single source represents “the entire API surface”.** The goal is linking these sources by version, service owner, method+route, environment, deployed revision, and conclusion confidence.

### 5.2. Sample Inventory

| Version | Host / method + route | Environment | Expected status | Runtime evidence | Owner |
| --- | --- | --- | --- | --- | --- |
| v1 | `GET api.staging.example.test /api/v1/orders/{id}` | staging | Deprecated, limited support | 200 JSON with valid test user | Orders team |
| v1 | `POST ... /api/v1/orders/{id}/cancel` | staging | Retired per plan | 410 when tested with valid method and session | Orders team |
| v2 | `GET ... /api/v2/orders/{id}` | staging | Active | 200 JSON and authZ assertion | Orders team |
| v2 | `PATCH ... /api/v2/profile` | staging | Active | Present in contract; not yet observed | Identity team |
| header-v1 | `GET ... /api/reports`, `X-Api-Version: 1` | staging | Legacy | Version negotiation not yet tested | Reports team |
| GraphQL | `POST /graphql`, mutation `cancelOrderLegacy` | staging | Deprecated field | No current client test | GraphQL team |

**This is synthetic data** to illustrate table structure, not a scanned system. Unobserved routes must carry **`NOT_TESTED/UNKNOWN`**, never assumed retired simply from lack of traffic.

### 5.3. An Inventory Unit Fit for Security

Do not stop at “one URL”, since the same path can have differing GET/POST permissions, or one GraphQL endpoint can host many operations.

```text
API test target =
    (environment + host + API version selector +
     HTTP method / operation + normalized route +
     credential type + role/tenant + business state)
```

For example, `GET /api/v1/orders/{id}` for **Alice reading Order A** differs from **Bob reading Order A**, even with the same method and path: this is foundational for testing BOLA/IDOR.

### 5.4. Normalize Without Stripping Critical Details

Teams may fold `/orders/ORDER-A` and `/orders/ORDER-B` into `/orders/{id}` for route statistics, yet **must retain specific test cases, owner/tenant, and records** in sanitized test data. For path rewriting, also record both **external route** and **rewritten backend route** if authorized to view, otherwise it becomes hard to trace why requests bypass or miss handlers.

Avoid placing cookies, tokens, personal info, raw query strings with secrets, or sensitive response bodies into shared inventories. Retain **field names and data types** rather than real values when only statistics are needed.

## 6. Designing Preflight Before Testing Legacy Versions

Preflight aims to verify **the right deployment and contract**, preventing accidental calls to production URLs or falling back to login pages.

### 6.1. Checks Before Sending Requests

1. **Authorization and scope:** host, port, path, method, and version selector approved by the owner.
2. **Deployment:** right staging/lab environment, commit/artifact, gateway, and route policies.
3. **Version status:** owner confirms `active/deprecated/retired`, effective dates, and known scope.
4. **Test accounts:** guest, Alice, Bob, test admin if needed, never production privileges.
5. **Synthetic data:** A/B records, tenants, and workflow states so endpoints return **meaningful outcomes**.
6. **Authentication canary:** server confirms identity/role; protected routes do not redirect to HTML login.
7. **Health and cleanup:** readiness, rate limits, action caps, and fixture restoration plan.
8. **Test mode:** GET/read-only first during initial discovery; state-changing actions use controlled tests, never unguided spidering.

### 6.2. Positive and Negative Controls

For an old endpoint scheduled for retirement, design:

| Control | Identity | Request | What it distinguishes |
| --- | --- | --- | --- |
| **Current positive** | Alice (valid) | `GET /api/v2/orders/ORDER-A` | Fixture and v2 path actually work |
| **Legacy reachability** | Alice (valid) | `GET /api/v1/orders/ORDER-A` | Does v1 still serve JSON or is it retired per policy? |
| **Guest negative** | Unauthenticated | Same appropriate path | Is authentication required? |
| **Other-owner negative** | Bob | Same `ORDER-A` ID | Authorization/BOLA, beyond authentication |
| **Unknown resource** | Alice | `ORDER-UNKNOWN` | Separates 404 from missing fixture vs. retired response |
| **Wrong method** | Alice | Out-of-contract method | Separates 405 routing vs. removed route |

**Never use a single guest request returning 404 to declare v1 removed.** Control with an existing resource, right method, right host, and valid session; many apps deliberately return 404 instead of 403 to conceal resources.

### 6.3. Safety Principles for Negative Tests

Authorization tests must query only **lab-owned synthetic resources**. Never guess real users' IDs, extract out-of-policy data, or widen access because an old route is reachable. If unexpected data is returned, keep **minimal redacted evidence**, halt per policy, and notify the owner.

## 7. Verifying Whether a “Retired” Endpoint Still Serves Traffic

### 7.1. Decision Tree

```mermaid
flowchart TD
    A[v1 endpoint in inventory] --> B{Owner confirmed status and policy?}
    B -->|No| U[UNKNOWN: clarify lifecycle, do not guess]
    B -->|Yes| C{URL/host/method within approved scope?}
    C -->|No| S[OUT_OF_SCOPE: do not scan]
    C -->|Yes| D[Send read-only baseline with valid fixture]
    D --> E{Valid response and session?}
    E -->|302 login/401/403| F[Check identity, rights, policy; do not assume retired]
    E -->|404/410| G[Distinguish route retirement from missing resource/gateway]
    E -->|200 JSON or business response| H[Route is actively serving in scope]
    E -->|5xx/timeout| I[Analysis incomplete or environment error]
    G --> J[Compare positive control, gateway logs, and contract]
    H --> K{Violates retirement policy?}
    K -->|Yes| L[Review exposure and run permission security tests]
    K -->|No| M[Supported legacy: run security regression tests]
```

### 7.2. Interpreting HTTP Statuses in Context

| Observation | Possible explanation | Verification step |
| --- | --- | --- |
| `200 application/json` | v1 truly serves traffic; or gateway returns compatibility payload | Check schema, fixture, backend trace, and owner |
| `200 text/html` | Login page after redirect, SPA fallback, or docs | Check redirect chain, Content-Type, and final URL |
| `301/302/307/308` | Login, rewrite, or migration redirect | Inspect target and method; never assume retired |
| `401` | Missing/invalid session/token | Use canary and valid test account |
| `403` | Insufficient permission, WAF, or route policy | Identify responding layer, confirm role and scope |
| `404` | No route, missing record, or authorization masking | Positive/negative fixtures + gateway/router evidence |
| `405/415` | Wrong method or media type | Align request with contract |
| `410 Gone` | Endpoint/resource signaled retired per policy | Verify layer, host, session, and all version selectors |
| `429` | Rate/quota block | Throttle down, record coverage gap |
| `5xx/timeout` | Backend/gateway error or unhealthy test environment | Check health, traces, baseline; stop if impact occurs |

**410 is a strong retirement policy signal, yet does not prove all legacy paths are gone.** Alternate hosts, version selectors, or backend routes may persist. Do not probe unapproved paths; report the gap so the owner can expand approved scope.

### 7.3. cURL Example for Observing Raw Responses

```bash
# Use only authorized lab domains, never pass secrets.
# Do not auto-follow redirects so the initial rejection layer is visible.
curl --silent --show-error --output /dev/null \
  --max-redirs 0 \
  --write-out 'status=%{http_code} type=%{content_type}\n' \
  https://api.staging.example.test/api/v1/orders/ORDER-A
```

By default, cURL does not follow redirects without `--location`. This command is a **guest read-only probe**, observing only the initial response. Confirming retirement or BOLA on protected data requires a **test session passed via a proper secret channel** and API test assertions; never put cookies/Authorization headers into command lines or public logs.

### 7.4. Retirement Contracts Must Have Invariant Tests

Suppose the owner defines: “after the retirement cutoff, every public-ingress call to `/api/v1/orders/**` receives a structured 410 without reaching business handlers; v2 continues serving.” Tests must then verify:

- v2 positive control still passes with proper fixtures;
- v1 returns the contract-defined status and schema across in-scope methods;
- v1 causes zero side effects, even for authenticated accounts;
- if multiple gateways/hosts are authorized, each ingress is tested individually;
- logs show old handlers **were not invoked** where authorized backend evidence exists.

If the organization uses 404 rather than 410, do not change it to 410 just to “match generic advice”; what matters is **matching approved policy and proving old code paths do not run**.

## 8. Testing Security Parity Across Versions

When both v1 and v2 are active, the goal is not merely proving they return identical JSON: **different schemas can be valid**, yet security invariants such as **tenant isolation, ownership, sensitive field filtering, and disallowed actions** must hold across every supported version.

### 8.1. Test Matrix by User and Resource

Suppose the lab has three test accounts and three synthetic orders:

| Identity | Tenant | Owned resource | Permission per policy |
| --- | --- | --- | --- |
| `alice` | `tenant-a` | `ORDER-A` | Read Alice's own order |
| `bob` | `tenant-a` | `ORDER-B` | Cannot read Alice's order unless explicitly shared |
| `chloe` | `tenant-b` | `ORDER-C` | Cannot read another tenant's orders |

With both v1 and v2 authorized for testing, design:

| ID | Version | Identity | Endpoint | Expected security result |
| --- | --- | --- | --- | --- |
| `V1-A` | v1 | Alice | `GET /api/v1/orders/ORDER-A` | Permitted to read synthetic data per policy |
| `V1-B` | v1 | Bob | `GET /api/v1/orders/ORDER-A` | Does not disclose Alice's data |
| `V1-C` | v1 | Chloe | `GET /api/v1/orders/ORDER-A` | Does not cross tenant boundary |
| `V1-G` | v1 | Guest | `GET /api/v1/orders/ORDER-A` | Rejected when route requires auth |
| `V2-A` | v2 | Alice | `GET /api/v2/orders/ORDER-A` | Permitted to read per v2 schema |
| `V2-B` | v2 | Bob | `GET /api/v2/orders/ORDER-A` | Does not disclose Alice's data |
| `V2-C` | v2 | Chloe | `GET /api/v2/orders/ORDER-A` | Does not cross tenant |
| `V2-G` | v2 | Guest | `GET /api/v2/orders/ORDER-A` | Rejected per auth policy |

**Test A succeeding is a vital control.** If Bob gets 404 while Alice also gets 404 on the same `ORDER-A`, fixtures may be wrong, v1 backend may be off, or the version selector was wrong. Never conclude BOLA is mitigated from a 404 lacking a positive control.

### 8.2. Same Policy Does Not Require Identical HTTP Statuses

One API may use `403` on denial while another uses `404` to hide existence. Sometimes v1 returns XML and v2 returns JSON; **response formats can differ** while remaining secure. Assert **invariants**:

- Bob/Chloe **receive zero Alice data** and trigger zero side effects on Order A;
- Alice receives only contract fields, no secrets or internal metadata;
- login/roles are server-verified on the exact versioned route;
- authorization occurs **before returning data or invoking side-effecting actions**;
- switching versions never silently relaxes security checks.

In reports, store **each version's contract-expected status** rather than forcing identical status codes everywhere.

### 8.3. Testing Header-Selected Version Contexts

When versions are selected via headers, two requests to the same route can hit different handlers. An inventory recording only `GET /api/orders` misses the difference.

```http
GET /api/orders/ORDER-A HTTP/1.1
Host: api.staging.example.test
Accept: application/vnd.example.orders.v1+json
Authorization: <test-identity-managed-securely>
```

For version v2:

```http
GET /api/orders/ORDER-A HTTP/1.1
Host: api.staging.example.test
Accept: application/vnd.example.orders.v2+json
Authorization: <test-identity-managed-securely>
```

This syntax **illustrates** custom media-type negotiation; never assume every API uses it. Before comparing, confirm the gateway/router actually selects versions from that header and responses reflect the contracted media type.

### 8.4. Testing Business State on Mutating Operations

A v1 cancellation endpoint might skip checking “order unpaid” while v2 enforces it. Yet cancellation tests can create real side effects. In the lab:

1. Seed `ORDER-A` in state `CREATED` inside Tenant A.
2. Verify Alice can cancel Order A on supported versions.
3. For Bob or other tenants, use **independent synthetic records** and confirm zero side effects.
4. Reset fixtures between version runs—never compare v1 while `CREATED` against v2 when already `CANCELLED`.
5. Inspect audits/queues and post-test state; roll back transactions or clean up per design.

If v1 is retired per policy, the goal is not **making cancellation succeed**, but proving requests never reach the state-mutating branch per the retirement policy.

## 9. Security Areas to Compare Between v1 and v2

### 9.1. Authentication and Token Scopes

A v1 endpoint might accept expired bearer tokens or tokens issued for another audience, while v2 enforces full validation. This can happen in gateway policies, filter chains, or older auth libraries. Test using **owner-provided valid and invalid test tokens**, never forging illicit tokens or using production credentials.

Record: **client type**, auth mechanism, expected audience/scope/issuer if OIDC/JWT, server canary outcome, and role. A `401/403` from the gateway proves a protective layer, though proving a backend v1 route is retired needs additional evidence.

### 9.2. BOLA/IDOR and Object Authorization

BOLA occurs when authenticated users access or manipulate **unauthorized resources**, distinct from unauthenticated endpoints. V1 may query by ID without `owner/tenant`, whereas v2 enforces policy in services or repositories.

Tests require existing resources, separate A/B sessions, and **the exact same synthetic ID**. Do not probe random nonexistent IDs; a `404` cannot verify real-resource permissions.

### 9.3. Excessive Data Exposure

A v1 response might return an ORM entity directly—including `internalNotes`, `tenantId`, moderation flags, or sensitive metadata—while v2 uses a restricted DTO. Verify via **snapshot/schema diffs** and fixtures with distinct synthetic values.

Never share real-data responses in issues or PRs. When leaks appear, log **field names, data category, policy, and redacted evidence**; severity also depends on asset value, privileges, and exposure.

### 9.4. Mass Assignment / Over-Posting

V1 might bind JSON straight onto entities with server-managed fields. Test safely using synthetic values like `displayName` plus a **client-immutable contract field** (e.g., `isAdmin`), verifying the server rejects/ignores properly and state remains unchanged.

**Never use real accounts or alter production permissions** to prove this. In staging, prefer integration tests targeting DTOs/mappers with synthetic data while keeping session/permissions/CSRF consistent so schema errors are distinct from prohibited field mutations.

### 9.5. Validation, Injection, and Output Handling

V1 might concatenate `filter` into SQL text or emit raw HTML, while v2 uses parameterized queries/autoescaping. Check:

- whether requests have **valid schema/version** and fixtures to reach sinks;
- which inputs are client-controlled and which helpers process them;
- whether parameterization, output encoding, or context-appropriate sanitization exists;
- whether scanners stop at `400/404/login` before reaching sinks;
- whether Semgrep/CodeQL alerts map to code deployed on v1 or v2.

Do not assume “0 DAST alerts on v1” rules out SQL injection if the scanner never verified sessions and reachability.

### 9.6. Rate Limits, Quotas, and Resource Costs

API v2 may enforce user/tenant limits while v1 matches a legacy path lacking quotas, creating availability risks on expensive endpoints. Test on staging under **approved load limits**, never stressing systems to failure. Check gateway configs, gentle 429 triggers, resource metrics, and cost controls. Different rate limits may be intentional per contract; verify with the owner before calling it a vulnerability.

### 9.7. CORS/CSRF and Legacy Web Clients

If v1 accepts browser cookie-authenticated requests while v2 uses only explicit client headers, **CSRF** risks differ. Inspect **ambient credential mechanisms**, anti-CSRF tokens, Origin/Fetch Metadata, and CORS per design; never assume JSON APIs or legacy routes are immune to CSRF. For header-versioned routes, consider whether browsers/forms can forge requests and check preflight policies.

## 10. Java/Spring Example: v1 and v2 Routes Must Share Security Invariants

### 10.1. A v1 Pattern Worth Reviewing

Suppose an older version retrieves orders by ID:

```java
// Illustrative defective logic; do not use directly in real apps.
@RestController
@RequestMapping("/api/v1/orders")
class OrdersV1Controller {

    private final OrderRepository repository;

    OrdersV1Controller(OrderRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/{id}")
    OrderEntity getOrder(@PathVariable String id) {
        return repository.findByExternalId(id)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));
    }
}
```

What needs verification here is that **the controller returns an entity by ID without checking the principal in this snippet**. Yet you cannot declare confirmed BOLA from the snippet alone: security filters, repository policies, or another service might enforce authorization. Trace **the entire execution path**, runtime routing, and user/tenant policies.

### 10.2. Centralizing Authorization Across Supported Versions

One design for supporting both v2 and maintained v1 is sharing **a single authorization-enforcing service** instead of duplicating logic:

```java
@Service
class OrderReadService {
    private final OrderRepository repository;

    OrderReadService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderSummary readForUser(
            String externalId,
            String tenantId,
            String authenticatedSubject) {

        OrderEntity order = repository
            .findByExternalIdAndTenantId(externalId, tenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND));

        if (!order.getOwnerSubject().equals(authenticatedSubject)) {
            // Choose 403/404 per resource disclosure policy.
            throw new ResponseStatusException(HttpStatus.FORBIDDEN);
        }

        // DTO contains only fields permitted to return.
        return new OrderSummary(order.getExternalId(), order.getTotal());
    }
}
```

This is an **example model**, not a complete authorization policy. Real applications must obtain tenant/subject from **verified security context**, never trusting client-supplied tenant/owner values, and may need roles/sharing rules. Repositories need proper access scoping, safe query/transaction boundaries, and soft-delete policies where appropriate.

Some organizations intentionally let support agents view tenant orders under another policy, so the owner check above must align with approved policy.

### 10.3. Compatibility Handlers Must Still Use the Safe Service

Example of a supported v1 controller delegating to the safe service:

```java
@RestController
@RequestMapping("/api/v1/orders")
class OrdersV1CompatibleController {

    private final OrderReadService service;

    OrdersV1CompatibleController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderV1Dto getOrder(@PathVariable String id,
                        Authentication authentication) {
        String subject = authentication.getName();
        String tenantId = resolveTenantFromTrustedContext(authentication);
        OrderSummary summary = service.readForUser(id, tenantId, subject);
        return OrderV1Dto.from(summary);
    }
}
```

`resolveTenantFromTrustedContext(...)` and the DTO are **hypothetical components**: you cannot copy/paste and compile without defining them in the project. The core idea is that v1 may preserve **its legacy response schema** while never dropping **current security invariants**. If the retirement contract mandates not serving v1, remove/block the route per policy instead of keeping a compatibility controller.

### 10.4. Deleting Routes in Code Does Not Guarantee Removal at Runtime

Suppose an old controller was deleted in a recent commit, yet the gateway still routes to a pod running an older artifact or an independent deployment. SAST on `main` sees no controller, while DAST on staging receives JSON responses from v1.

Bind each service's **commit/build/container digest** to gateway requests while verifying routing configurations. An “unexpected reachable legacy API” finding requires **runtime evidence** and an owner, not merely noting the file vanished from git.

## 11. Testing Examples with Spring MockMvc and Real API Tests

### 11.1. Testing the Retirement Policy

Suppose the **lab contract** specifies v1 must return `410 Gone` at the gateway/controller without running business actions, while v2 serves test resources:

```java
// Partial integration test illustration requiring Spring Security test dependency.
@SpringBootTest
@AutoConfigureMockMvc
class ApiVersionContractTest {

    @Autowired
    MockMvc mvc;

    @Test
    void retiredV1DoesNotServeOrders() throws Exception {
        mvc.perform(get("/api/v1/orders/ORDER-A")
                .with(user("alice")))
            .andExpect(status().isGone());
    }

    @Test
    void currentV2StillServesAuthorizedOwner() throws Exception {
        mvc.perform(get("/api/v2/orders/ORDER-A")
                .with(user("alice")))
            .andExpect(status().isOk());
    }
}
```

**Example limitations:** imports and fixtures/services are omitted; the app needs matching test accounts/auth and synthetic data. If retirement is enforced via **404 at the gateway**, MockMvc controller tests **do not verify the gateway**; add integration/E2E tests hitting the real ingress used by clients. A GET v1 returning 410 also does not prove POST v1 triggers no side effects.

### 11.2. Verifying Zero Side Effects

For state-changing legacy endpoints, verify **mutating services are never invoked** when policy says retired. Use:

- mock/spy services in integration tests confirming handlers were not called;
- DB fixtures and before/after record assertions;
- sandbox queues/emails to spot background tasks;
- audit traces carrying run IDs and test events without secrets.

Do not rely purely on client-side 410/404 if a proxy could respond after the backend already processed or enqueued the request. Still, never create heavy impact just for extra proof; owners can verify routing/handlers via config reviews and test doubles.

### 11.3. Cross-Version Authorization Tests in Parallel

An integration test can reuse the Alice/Bob dataset:

```text
Arrange:
  ORDER-A owner=alice tenant-a
  ORDER-B owner=bob   tenant-a
  alice/bob are two distinct test identities

Test V1 (if v1 still supported):
  alice GET ORDER-A => allowed
  bob   GET ORDER-A => denied; body leaks no A data

Test V2:
  alice GET ORDER-A => allowed
  bob   GET ORDER-A => denied; body leaks no A data

Verify:
  sessions not mixed, right routes hit, version-specific schemas,
  state unchanged by GET
```

Never share browser contexts or cookie jars between Alice and Bob, especially when logout/refresh in one test could invalidate another's session.

### 11.4. Testing Outside the Gateway with Playwright `APIRequestContext`

To verify routes on a real deployment, an HTTP test runner (Playwright or equivalent) can invoke each version. The example assumes a **lab** token issued for User A, contract says retired v1 returns 410, and v2 returns JSON:

```typescript
import { test, expect } from '@playwright/test';

test('version policy through approved staging ingress', async ({ request }) => {
  const token = process.env.LAB_TEST_ACCESS_TOKEN;
  if (!token) throw new Error('Missing lab test credential');

  const headers = { Authorization: `Bearer ${token}` };

  const oldResponse = await request.get('/api/v1/orders/ORDER-A', {
    headers,
    maxRedirects: 0,
  });
  expect(oldResponse.status()).toBe(410); // Valid only if policy specifies 410.

  const currentResponse = await request.get('/api/v2/orders/ORDER-A', {
    headers,
    maxRedirects: 0,
  });
  expect(currentResponse.status()).toBe(200);
  expect(currentResponse.headers()['content-type'])
    .toContain('application/json');
  const order = await currentResponse.json();
  expect(order.id).toBe('ORDER-A');
});
```

The lab setup requires `baseURL` in Playwright config, tokens issued from a secret store for the exact **user/tenant**, and matching routes/responses. **Never paste tokens into files** or log headers. Authorization header is one variant; if the app uses session cookies, configure proper contexts/cookies and canaries instead of assuming Bearer.

**Note:** this code is a **behavioral specification sample**, not confirmation of execution against a live system.

## 12. Using OWASP ZAP to Reconcile Versions at Runtime

### 12.1. Multiple Traffic Sources Are Needed for Full Surface Coverage

ZAP observes browser/API traffic via proxy, organizes hosts/URLs in **Sites/History**, runs passive analysis, and performs scoped dynamic tests. To capture legacy versions:

- route test runners calling **approved v1/v2 routes** through the ZAP proxy;
- import or supply API/OpenAPI specs per version when provided, then pair with sessions/fixtures;
- observe mobile/partner clients **in the lab** when scenarios and authorization exist;
- for GraphQL, record operations/fields, not merely `POST /graphql`;
- for header/media-type versioning, verify version-selection headers are sent and recorded in sanitized inventories.

Never assume “ZAP has API import” means the tool automatically discovers every deployment or authenticates with valid data.

### 12.2. What to Inspect in History

| Field | Reason |
| --- | --- |
| Timestamp, run ID, target build | Identifies tested artifact version |
| Host/origin + gateway | Separates legacy hosts from current hosts |
| Method + normalized path | Same path hosts multiple actions |
| Version selector | Header, query, path, media type, GraphQL operation |
| Test identity/role/tenant | Establishes authentication/authorization scope |
| Status + redirect chain | 200 login differs from 200 JSON; 404 has multiple causes |
| Content-Type/schema marker | Distinguishes live handlers from fallbacks |
| Business fixture/assertion | Confirms request entered real logic |
| ZAP mode | Passive, spider, active test, or passive proxy observation |
| Evidence reference | Authorized link to History/traces; never copy secrets |

**A URL appearing in the Sites tree only signals that the URL was observed.** It does not prove v1 still serves data or was active-scanned. If ZAP sees 404, verify with positive controls and owner policy before declaring the route retired.

### 12.3. ZAP Baseline/Passive Does Not Replace BOLA Tests

Passive scans inspect issues inferable from observed responses, headers, and bodies. **BOLA** depends on Alice and Bob accessing **the same resource** under owner/tenant policies; it cannot be proven reliably from anonymous scans or spiders alone.

Active scans generate requests, mutate state, and add load; run them only in authorized environments with valid baseline requests, rate/concurrency caps, and cleanup. Never expand onto out-of-scope legacy hosts just because you spot a link or redirect.

### 12.4. Responses When Legacy APIs Are Sunset

A retirement response may offer minimal appropriate migration info:

```http
HTTP/1.1 410 Gone
Content-Type: application/json
Cache-Control: no-store

{"error":"API_VERSION_RETIRED","migration":"Use supported API version"}
```

This is merely a **policy example**, not a mandatory standard requiring 410 or a `migration` field everywhere. Never leak internal hosts, tokens, or backend details in retirement messages. If caching is enabled, review cache policies carefully so stale notices are not served after changes.

## 13. Combining Semgrep and CodeQL to Find Source-Level Divergence

### 13.1. Questions SAST Should Help Answer

When v1/v2 coexist, reviewers should check:

1. **Route mappings:** `@RequestMapping`, `@GetMapping`, Express/NestJS routers, or gateway configs (if within access scope).
2. **Divergent handlers:** Does v1 call a legacy service while v2 calls a patched service?
3. **Authentication layer:** Do both pass through the same filter chain/middleware?
4. **Authorization layer:** Do both enforce owner/tenant/role, beyond mere login?
5. **Input schemas:** Do v1 DTOs accept sensitive fields forbidden in v2?
6. **Output serializers:** Does v1 return raw entities instead of restricted DTOs?
7. **Dataflow:** Does request input reach SQL/HTML/command/file sinks via outdated handlers?
8. **Dependencies:** Does v1 rely on outdated artifacts/frameworks or libraries with known policy violations?

One approach is extracting a **code-derived route list**, comparing it to OpenAPI and runtime inventories, then prioritizing handlers in Semgrep/CodeQL where untrusted input hits sinks or skips authorization checks.

### 13.2. Semgrep: Pattern Search and Manual Context Review

Semgrep excels at locating suspicious API calls/config patterns or enforcing custom rules for legacy version mappings, yet **cannot automatically know which endpoints are retired**. “Retired” is an operational policy and API contract concept, not reliably inferred from the substring `v1`.

Illustrative command for a repo with internal rules:

```bash
# Run in an authorized project with tested rules.
semgrep scan --config .semgrep/security.yml \
  --json --output reports/semgrep.json .
```

When triaging findings, record rule ID, code location, commit, scanner/rule version, and **the exact impacted controller/handler**. A rule flagging raw entity returns in v1 signals potential excessive data exposure, yet requires verifying serializers, emitted fields, and client permissions; **do not automatically treat every entity return as a vulnerability**.

### 13.3. CodeQL and Interprocedural Analysis

CodeQL can trace dataflow and calls across controllers, services, and repositories given matching queries/scope/languages. For example, a path might reveal:

```text
HTTP input @RequestParam("sort")
  -> LegacyOrdersController.list(sort)
  -> LegacySearchService.buildSql(sort)
  -> dynamic SQL text argument
  -> JdbcTemplate.query(...)
```

Whereas v2 uses a DTO, allowlists `sortBy`, and binds values. This prioritizes inspecting **the v1 path**, yet still requires checking context, library models, drivers/wrappers, route reachability, and real input validation. A static path alone does not prove runtime exploitability.

Do not assume CodeQL automatically recognizes every Spring filter or gateway policy. Where models/frameworks lack coverage, record **analysis limitations** rather than marking “route is safe”.

### 13.4. Version Differences Do Not Automatically Mean Defects

If v1 returns `customerName` and v2 returns `displayName`, that may be an intentional schema change. If v1 is read-only while v2 supports updates, that may reflect product strategy. Ask **which security invariant is violated per policy?** rather than flagging every difference.

When a static alert lacks runtime confirmation, separate:

- **Code-level finding:** risky code verified at commit;
- **Runtime exposure:** environments where the handler is reachable;
- **Business risk:** who can invoke it and the impact;
- **Confidence:** strength of supporting evidence;
- **Coverage:** what remains untested.

Record these axes separately, especially when endpoints are undergoing retirement.

## 14. Triage: False Positive, False Negative, or Insufficient Evidence?

### 14.1. Commonly Conflated Conclusions

| Scenario | Appropriate classification | What must be recorded |
| --- | --- | --- |
| Tool flags `/api/v1` as “old API” while owner still supports v1 per policy | **Review finding or false positive** for “retired endpoint”; does not prove security | Lifecycle contract, dates, owner, authZ test outcomes |
| OpenAPI omits v1, yet runtime test user gets data on v1 even though owner confirmed retired | **Unexpected reachable legacy endpoint** | Host, method, session, fixture, trace, retirement policy |
| v1 returns 404 to guest, without testing privileged accounts | **NOT_TESTED / insufficient evidence** of retirement | Missing authenticated positive/canary |
| Scanner saw only login 200 on v1 | **AUTH_FAILURE / coverage incomplete** | Redirect chain, Content-Type, identity |
| ZAP reports 0 alerts on v1 after spidering only public v2 UI | **Coverage gap**, not proof v1 is secure | Unreached versions/routes |
| Semgrep flags BOLA because controller lacks role check, yet service enforces policy | **Possible false positive** for that path once verified | Filter/service/repository policy and A/B tests |
| v1 API actually returns Order A data to Bob against policy | **Confirmed BOLA** in tested scope | Two test identities, existing resource, redacted response |
| CodeQL flags risky SQL path in v1, yet route is blocked on current staging | **Code-level risk; runtime not confirmed** | Commit, sink, gateway config, deployment scope |
| Scan repeatedly hits 429 or gateway 5xx | **Analysis incomplete / environment issue** | Baseline, logs, rates, health, timestamps |
| 410 on v1 GET, v1 POST or header versions untested | **Retirement partially verified** | Missing methods/version selectors |

**False positives** require **evidence refuting a specific hypothesis**. “The dev team says they deleted it” is insufficient while runtime responds; conversely, an intentionally supported route **is not a vulnerability** just because its path contains `v1`.

### 14.2. False Negatives When Scanning Legacy APIs

A scanner may fail to report real vulnerabilities because:

- only OpenAPI v2 was imported, omitting v1 imports/version selectors;
- legacy hosts/subdomains were unknown;
- gateway requires a version header while the scanner defaulted to v2;
- authentication/CSRF/sessions were unconfigured, yielding `401/403/302`;
- `ORDER-UNKNOWN` stopped every request before authorization or SQL logic;
- client/API tests never routed through the ZAP proxy;
- rate limiters/WAFs returned identical block pages;
- legacy GraphQL fields went uncalled while only `POST /graphql` was observed;
- v1 backend ran in an authorized deployment omitted from scan scope;
- Semgrep/CodeQL lacked modules or framework/extractor support.

When lacking evidence of a specific flaw, report accurately as **incomplete coverage or false-negative risk** rather than inventing unverified vulnerabilities and calling them “missed”.

### 14.3. Confidence Differs from Severity

You can have **high confidence that v1 is still reachable** on staging without knowing yet if it contains vulnerabilities. Similarly, **a code path missing a tenant guard** may be concerning without knowing whether it is reachable through production gateways. Severity/risk considers **assets, privileges, impact, real reachability, and app policy**; confidence measures certainty for **each specific claim**.

Example note:

```text
Observation: GET /api/v1/orders/ORDER-A returned 200 JSON to Alice
Contract: v1 is scheduled for retirement, not yet past the cutoff
Conclusion: legacy route is serving within the approved test scope
Confidence: high for reachability in staging
Security finding: not yet established
Next step: compare authorization and output data with v2
```

Do not rate severity “Critical” just because an old endpoint is reachable, nor ignore a confirmed BOLA simply because the version is scheduled for retirement next month.

### 14.4. When “Zero Traffic” Evidence Misleads

Seeing zero requests to v1 over 7 days is useful signal yet does not prove no clients remain: a client may run every 30 days, hit another host, miss logs, or hit caches. Before removing a route:

1. agree on an observation window aligned with usage cycles;
2. confirm which version selectors logs/gateways actually record;
3. coordinate with owners and customers/partners needing notice;
4. prepare rollback/compatibility recovery plans if issues arise;
5. assess risks of keeping out-of-policy routes active during support windows;
6. re-verify **runtime state after decommissioning**.

This is API lifecycle governance—related to security, though not identical to vulnerability testing.

## 15. Integrating Version and Retirement Testing into CI/CD

Pipeline goals: ensure **no retired route ships accidentally, active versions retain all security invariants, and scanners never PASS when failing to reach endpoints**.

### 15.1. Check Layers in the Workflow

```mermaid
flowchart TD
    A[PR / commit] --> B[SAST Semgrep / CodeQL]
    A --> C[Route/contract inventory diff]
    B --> D[Review handlers, authZ, dangerous sinks]
    C --> E[Owner reviews API lifecycle change]
    E --> F[Build/deploy isolated staging]
    F --> G[Seed identities + synthetic fixtures]
    G --> H[Auth canary / health / expected versions]
    H --> I{Preflight passed?}
    I -->|No| X[NO-GO / COVERAGE INCOMPLETE]
    I -->|Yes| J[Contract tests v1/v2 and retirement]
    J --> K[ZAP scoped discovery / approved checks]
    K --> L[Postflight health + state integrity]
    L --> M[Coverage by version/method/role]
    D --> N[Triage evidence + quality gates]
    M --> N
    N --> O[Report and approved release decision]
```

**A PR contract check cannot replace post-deploy runtime smoke tests.** Gateway configs, service routing, stale artifacts, and other clients can make runtime diverge from the main branch code.

### 15.2. Detecting Added/Removed Routes via Contracts

Suppose a project manages OpenAPI v1 and v2 in the same repository. CI can diff two snapshots/commits to output:

```text
Added:
  POST /api/v2/orders/{id}/refund

Changed:
  PATCH /api/v2/profile -> validation/schema updated

Deprecated:
  GET /api/v1/orders/{id}

Scheduled for retirement:
  POST /api/v1/orders/{id}/cancel

Removed from contract:
  GET /api/v1/reports/export
```

This is a **sample diff report**, not specific tool output. When a route leaves the contract, CI should add **runtime retirement verification tests** rather than assuming the backend deleted it. When routes are added, establish owner, scope, authentication/authorization, and role/tenant tests before counting the release as covered.

### 15.3. Pipeline Pseudocode

The script names below are **architectural placeholders**, not existing files; projects must build and verify them with their actual CI, ZAP, and test suites:

```yaml
# Pseudocode: adapt to your project's runner.
steps:
  - name: Build service and run SAST
    run: ./ci/build-and-sast.sh
  - name: Compare route and OpenAPI inventory with approved lifecycle policy
    run: ./ci/diff-api-versions.sh
  - name: Deploy isolated authorized staging
    run: ./ci/deploy-api-lab.sh
  - name: Seed identities, tenants and safe resource fixtures
    run: ./ci/seed-api-fixtures.sh
  - name: Verify target version, health, session and ownership controls
    run: ./ci/api-preflight.sh
  - name: Check supported-version and retired-route contracts
    run: ./ci/test-api-version-contracts.sh
  - name: Run safe cross-version authz and schema regression tests
    run: ./ci/test-api-version-security.sh
  - name: Capture authorized traffic through ZAP
    run: ./ci/capture-api-version-traffic.sh
  - name: Run only approved DAST checks
    run: ./ci/run-scoped-zap.sh
  - name: Verify postflight health, coverage and fixture integrity
    run: ./ci/api-postflight.sh
  - name: Publish sanitized findings and coverage
    run: ./ci/publish-safe-api-report.sh
  - name: Cleanup test sessions and fixtures even on failure
    run: ./ci/cleanup-api-lab.sh
```

In GitHub Actions or similar platforms, cleanup needs corresponding **always-run/finally** hooks. Prevent untrusted pull requests from altering target base URLs to redirect DAST traffic toward unapproved hosts; restrict network egress, credentials, and runner privileges.

### 15.4. Evidence-Based Quality Gates

| Status | Example | Appropriate decision |
| --- | --- | --- |
| **PRECHECK_FAILED** | Staging runs wrong artifact, missing users/fixtures | Skip active DAST; fix setup |
| **LIFECYCLE_POLICY_MISSING** | v1 route appears without clear owner/status | Require owner review |
| **UNEXPECTED_LEGACY_ROUTE** | Retired version still processes valid scoped business requests | Block/investigate per policy; do not call every case an exploit |
| **AUTHZ_REGRESSION** | Bob reads `ORDER-A` via v1 while v2 blocks | Security finding, prioritize by impact/risk |
| **SCHEMA_DATA_EXPOSURE** | v1 returns internal fields against policy | Triage security/privacy and remediate |
| **COVERAGE_INCOMPLETE** | Scanner hit only login or skipped header-v1 | Do not report DAST “PASS” for untested versions |
| **SCAN_INTERRUPTED** | 429s, expired sessions, unhealthy app | Stop, record untested scope, and rerun |
| **COMPLETED_NO_MATCHING_FINDINGS** | Valid tests ran, zero alerts in scope | Conclude strictly within the executed scope/ruleset |
| **ACCEPTED_LEGACY_RISK** | Approved exception with owner and expiry | Track risk, compensating controls, and review date |

Do not apply a blanket “fail on any v1” rule, since v1 may be **supported legacy**. Conversely, never suppress a confirmed BOLA finding with “retiring next month”: while still serving traffic, every route must uphold security policy.

### 15.5. Tracking Migration and Endpoint Decommissioning

An API version safety dashboard can track:

- routes/versions by **owner**, lifecycle status, sunset date, and environment;
- count of active serving versions and unowned legacy paths;
- versions observed in logs by client category (without storing unnecessary personal data);
- percentage of routes/methods/roles with valid baselines and security assertions;
- count of endpoints with **retirement contract tests** and post-deploy outcomes;
- authZ/response/schema parity gaps across supported versions;
- open findings, confidence, time-bound risk acceptances, and remediation times;
- gaps where scans lacked route access, credentials, or fixtures.

Never game metrics by **deleting a route from the inventory** without proving runtime stopped serving it. Whenever a dashboard reports “0 exposed retired endpoints”, preserve **scope, measurement method, and verification timestamp**.

## 16. Evidence Record Template for a Legacy Endpoint

A useful record shows **what was tested, against which contract, and in which environment**.

```markdown
## API Version Finding — <ID>

**Route/version:** <host + method + normalized path + version selector>
**Owner / lifecycle:** <active | supported legacy | deprecated | sunset | retired>
**Policy source and effective date:** <internal approved reference>
**Commit/build / environment:** <identifier>
**Scanner/method:** <Semgrep/CodeQL/ZAP/API test, versions>

### Scope and prerequisites
- Approved target hosts and methods:
- Test user/role/tenant and credential type (no secret values):
- Business fixture/state:
- Auth canary and positive control:
- Gateway/router version selection:

### Observations
- Request method, route, version selector:
- HTTP status / redirect chain / Content-Type:
- Response schema/field names (sensitive values redacted):
- Backend trace or handler evidence, if authorized:
- Comparison to supported version:
- Authorization positive/negative test:
- Side effects / data integrity checks:

### Conclusions
- Confirmed observations:
- Contract/lifecycle mismatch:
- Security hypothesis confirmed or unresolved:
- Confidence and why:
- Severity / risk priority (separately assessed):
- Untested versions, methods, roles and hosts:

### Remediation and retest
- Owner / agreed action / target version policy:
- Commit/config/route change:
- New regression tests / ZAP or API test evidence:
- Post-deployment validation across approved ingress:
- Migration communications / exception expiry if applicable:
- Safe artifact links / access controls / retention:
```

**Never include session cookies, JWTs, API keys, or personal responses** in reports. Raw HAR/ZAP sessions, if needed, must sit in ACL/TTL-protected storage and be sanitized before sharing. Linking a commit and test ID is usually better than pasting full responses into tickets.

### 16.1. Two Conclusions with Appropriate Precision

**Well-supported conclusion for a still-active route:**

> “On staging build X, `GET /api/v1/orders/ORDER-A` returned 200 JSON to Alice after a canary confirmed the right session. Under current policy v1 remains in its deprecation window, so this is a **legacy route serving per contract**, not yet an established vulnerability. Next step: verify Bob/Tenant B permissions and output parity against v2.”

**Actionable conclusion for a supposedly retired route:**

> “Policy states `POST /api/v1/orders/{id}/cancel` retired prior to build Y. On staging Y, requests with valid lab sessions still invoke the state-changing handler; the synthetic order fixture moved from CREATED to CANCELLED. Confirmed **retirement policy violation** within tested scope; review authorization/impact separately, block the route, and run regression tests.”

Both statements specify **exact scope**. Neither claims production behaves identically if environments and gateways differ.

## 17. Practice Exercises with Answers

### Exercise 1 — v1 Still Returns 200 While Marked Deprecated

OpenAPI marks `GET /api/v1/orders/{id}` deprecated, and the owner announced v1 remains supported for three more months. On staging, Alice calls v1 and gets 200 JSON.

**Question:** Is this immediately a security vulnerability?

**Answer:** No. Deprecated does not mean disabled; this may match the contract. Still inspect **authentication/authorization, response fields, validation, and migration policy**. Only log a security finding if a specific weakness or policy violation is discovered.

### Exercise 2 — 404 for Guest, 200 for Alice

v1 was believed retired. A guest calling `/api/v1/orders/ORDER-A` gets 404, yet Alice with a valid test session gets 200 JSON with synthetic order data.

**Question:** Did the guest test prove retirement?

**Answer:** No. Guest 404 can mask routes or data per policy. Alice's positive control shows the route still serves under tested conditions; compare against the owner's retirement decision. If the endpoint was supposed to be off for all users, this is a **retirement policy mismatch** requiring investigation and remediation.

### Exercise 3 — v1 Reads Another User's Order

Alice reads `ORDER-A` on both v1 and v2. Bob is denied on v2 for the same ID, yet receives A's data on v1.

**Question:** What conclusion and evidence should be saved?

**Answer:** Given an existing fixture, two isolated sessions, and policy forbidding Bob from reading Order A, there is basis for **BOLA/IDOR on the v1 path**. Save host/method/route, version, build, expected policy, A/B canaries, redacted response schema, and before/after state. Severity depends on assets/scope, not merely v1's age.

### Exercise 4 — ZAP Reports 0 Alerts After Importing OpenAPI v2

ZAP imported only the v2 contract and spidered as guest, with no tests for header-version v1. CodeQL flags SQL text concatenation in a legacy handler.

**Question:** Can ZAP's 0 alerts close the CodeQL finding as false positive?

**Answer:** No. This is a **DAST coverage gap**. Inspect source→sink code, drivers/wrappers, v1 gateway status, and craft baseline requests with valid sessions/fixtures; if v1 is outside authorized scope, document the limitation and escalate verification to the owner.

### Exercise 5 — 410 on GET While Another Method Still Works

Per policy, all methods on `/api/v1/orders/{id}` must be retired. `GET` tests return 410. However, a valid lab test shows `POST` still updates the synthetic order's state.

**Question:** Can v1 decommissioning be closed as complete?

**Answer:** No. Retirement is proven only for GET in scope; POST still creates out-of-policy side effects. Inspect routing/method matchers, disable POST handling, verify state, add per-method regression tests covering the contract, and re-verify at ingress.

### Exercise 6 — Missing an Older Instance on Another Hostname

Current OpenAPI lists only `api.staging.example.test`. The owner notes a legacy host **within approved scope** points to an older version, yet the scanner ran zero tests against it.

**Question:** Can you conclude the entire API was tested?

**Answer:** No. Add that host to the approved inventory/scope (if authorized), verifying auth, routes, versions, and fixtures there. Never expand to unapproved hosts not named by the owner, and do not flag a legacy host as a vulnerability merely for existing.

### Exercise 7 — Deprecated GraphQL Field

The GraphQL schema marks `updateOrderLegacy` deprecated; on the shared `POST /graphql` endpoint, tests call only the new mutation.

**Question:** Does 100% route coverage mean the old field was tested?

**Answer:** No. GraphQL operations/fields form a separate coverage dimension; the same URL hosts distinct resolvers and permission checks. Test the old operation **if still supported/in scope**, or test retirement/migration per policy using safe fixtures and state.

### Exercise 8 — Removed from Code Yet Still Serving

Developers deleted `OrdersV1Controller` from `main`, and unit tests pass; yet staging still returns data at `/api/v1/orders/ORDER-A`.

**Question:** Does this prove `main` still contains the old controller?

**Answer:** No. Staging may run an older artifact, the gateway may route to another service, a compatibility route may sit elsewhere, or a cache/fallback may respond. Verify **deployed artifact, routing, response schema, and backend traces**. Record “unexpected reachable legacy behavior” in scope without guessing root cause before gathering evidence.

### Exercise 9 — Build Your Own Test Matrix

Pick a lab API with at least two versions or one deprecated operation, and fill in:

```text
API owner, approved environment, build/commit:
Version selector (path/host/header/media type/operation):
Lifecycle status and policy effective date:
Method + normalized route:
Role/tenant and test credential mechanism:
Valid resource fixture + business state:
Positive control (current/supported route):
Guest negative and other-owner negative:
Retired route behavior expected:
Observed status/redirect/content type:
Evidence handler reached or not reached:
Response/schema differences and security invariants:
ZAP/SAST result and coverage gaps:
Conclusion, confidence, severity, owner, retest:
```

The goal is **evidence-backed reasoning about versions and behavior** instead of treating `v1/v2` names or `404` statuses as automatic answers.

## 18. Checklist for Testing Versioned APIs and Retired Endpoints

### Lifecycle and Inventory

- [ ] Owner and policy source identified for **active, supported legacy, deprecated, sunset, retired**?
- [ ] Effective dates and environment/host/method scope recorded for retirement decisions?
- [ ] Distinguished doc/UI removal from runtime removal?
- [ ] Inventoried versions across paths, hosts, headers, media types, queries, and GraphQL operations if present?
- [ ] Reconciled OpenAPI, source, gateway, logs, and ZAP History within approved scope?
- [ ] Every route has **method, normalized path, version selector, host, environment, and owner**?
- [ ] Unobservable routes/hosts explicitly documented rather than assumed retired?

### Preflight and Test Safety

- [ ] Target/hostname/artifact matches authorized staging/lab?
- [ ] A/B/tenant accounts and synthetic data exist in proper business states?
- [ ] Session/authentication canary confirms expected user/role/tenant?
- [ ] Never confused HTML login 200, 401/403, or missing-fixture 404 with retirement?
- [ ] All create/update/delete operations bounded, resettable, and cleaned up?
- [ ] Never sent probes to out-of-scope legacy hosts or scanned unapproved IPs/paths?

### Security Invariants and Coverage

- [ ] Supported versions have both positive and negative owner/tenant BOLA/IDOR tests?
- [ ] Output fields/schemas compared; secrets/excessive data exposure checked?
- [ ] Mass assignment and server-only fields evaluated?
- [ ] Input validation, query parameterization, and sink-appropriate output encoding checked?
- [ ] Auth/CSRF/CORS/rate policies compared per client type?
- [ ] For retired endpoints, evidence confirms **handlers no longer execute or cause side effects**?
- [ ] Every in-scope method/operation/version selector tested, not just GET?
- [ ] Requests verified through the real gateway when controller tests skip ingress?
- [ ] Distinguished observed, authenticated reachable, security tested, and confirmed finding?
- [ ] Recorded coverage gaps for GraphQL, gRPC, async jobs, or specialized clients if applicable?

### Conclusions and CI/CD

- [ ] Semgrep/CodeQL alerts reviewed alongside source→sink and runtime deployment, not severity alone?
- [ ] Never treated “ZAP 0 alerts” from a v2/login-only scan as proof v1 is secure?
- [ ] False positives backed by reasoning and evidence refuting **specific hypotheses**?
- [ ] Confidence, severity, impact, coverage, and lifecycle status recorded **separately**?
- [ ] CI enforces retirement contract tests and security regressions across supported versions?
- [ ] Fails/flags review if a retired route stays reachable, lacks policy, or lacks coverage?
- [ ] Secrets, ACLs, and TTLs enforced for HARs/ZAP reports/logs and lab sessions?
- [ ] Owner, migration/rollback plan, and post-deploy retest schedule assigned?
- [ ] Report conclusions bounded to **approved scope, exact commit/build, and test timestamp**?

## 19. Conclusion

**Testing versioned APIs and retired endpoints** is not merely checking whether `/v1` returns 404 and `/v2` returns 200. It demands understanding **owner-approved lifecycles**, version-selection mechanisms, gateway/router/backend layers, and security invariants applying to every serving route. A deprecated endpoint may be validly supported; a retired endpoint may still run due to misconfiguration or stale artifacts. Both must be judged via **version-accurate requests, valid resources, proper roles, and runtime evidence**, never by version labels alone.

A durable workflow is **multi-source inventory → verify owner and lifecycle → preflight with fixtures/auth canaries → cross-version positive/negative tests → check guards and side effects → ZAP runtime evidence → Semgrep/CodeQL correlation → scoped triage → CI/CD regression and retirement tests**. By separating **reachability, security findings, confidence, and coverage**, DevSecOps teams retire older versions on schedule without leaving dangerous legacy paths exposed or misreading “0 alerts” or contextless `404` responses.
