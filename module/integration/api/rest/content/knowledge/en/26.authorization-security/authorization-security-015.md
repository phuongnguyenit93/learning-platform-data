# Risk Review Using the OWASP API Security Top 10

## 1. Purpose of a REST API Security Review

An orders API exposes `GET /api/orders/{id}`, `PATCH /api/orders/{id}`, and `POST /api/orders/{id}/approve`. All requests use HTTPS, verify JWT signatures, and return OpenAPI-compliant JSON. **Is the API secure?** Not necessarily. A user with a valid token might still change `{id}` to read another tenant's order, overwrite `ownerId` in JSON, or call an approval function meant for managers. These flaws involve **business authorization decisions**, not merely TLS or bearer token syntax.

The OWASP API Security Top 10 is a **framework for identifying common API risk categories**, helping organizations review systematically instead of running dependency vulnerability scanners alone. The list below follows **OWASP API Security Top 10 – 2023**; if an organization uses another edition, state the year explicitly because risk names and groupings change. It is not a security certification standard: an API addressing all ten categories can still have system-specific flaws.

This lesson belongs to the **Authorization and Security** chapter of the **INTEGRATION_API_REST** module: designing REST around resources, URIs, HTTP methods and status codes, data contracts, pagination, caching, idempotency, OpenAPI, authentication, authorization, errors, and testing with Java/Spring or equivalent stacks.

**After this lesson, you can:** inventory assets/endpoints and trust boundaries; distinguish every OWASP category; build an actor–resource–action–property matrix; implement mitigations in Spring Security and services; design HTTP/MockMvc/integration tests, capture evidence, and prioritize fixes by impact.

### 1.1. OWASP API Security Top 10 (2023) — Review Map

| Category | Official name | Question to verify |
| --- | --- | --- |
| **API1:2023** | Broken Object Level Authorization (BOLA) | Can user A swap `orderId` to view/modify B's object? |
| **API2:2023** | Broken Authentication | Are tokens/sessions/credentials verified and managed securely? |
| **API3:2023** | Broken Object Property Level Authorization | Can callers read or write unauthorized JSON fields? |
| **API4:2023** | Unrestricted Resource Consumption | Does the API cap sizes, record counts, CPU, timeouts, connections, and costs? |
| **API5:2023** | Broken Function Level Authorization (BFLA) | Can ordinary users invoke admin/approval/export functions? |
| **API6:2023** | Unrestricted Access to Sensitive Business Flows | Can booking, checkout, or hold workflows be automated/abused? |
| **API7:2023** | Server Side Request Forgery (SSRF) | Can the API fetch attacker-influenced URLs hitting internal networks/metadata? |
| **API8:2023** | Security Misconfiguration | Are CORS, debug modes, headers, TLS, errors, and defaults hardened? |
| **API9:2023** | Improper Inventory Management | Are legacy endpoints/versions/test hosts left unmanaged? |
| **API10:2023** | Unsafe Consumption of APIs | Are third-party responses/webhooks/APIs trusted without verification? |

Crucially, **a single endpoint can span multiple categories**: `POST /api/orders` requires authentication (API2), field checks (API3), request limits (API4), anti-bot order abuse controls (API6), and external payment callback verification (API10). The table provides **lenses for asking questions**, not ten rules checked automatically by one tool.

## 2. From Endpoint Inventory to a Testable Threat Model

### 2.1. Identifying Assets, Actors, and Trust Boundaries

For example, the Order API has three actor types: customers, support staff, and payment processors. Data to protect includes shipping addresses, totals, tenant identifiers, approval status, and idempotency records. Trust boundaries include Internet → Gateway → Service → Database and Service → External Payment API.

```mermaid
flowchart LR
    U[Customer / Partner / Staff] --> G[API Gateway]
    G --> O[Order REST API]
    O --> D[(Orders DB - multi-tenant)]
    O --> P[Payment provider / webhook]
    O --> Q[Queue / background jobs]
    G -. identity, TLS, rate policy .-> O
    O -. object, property, function policy .-> D
```

During review, explicitly note **where identity is authenticated, where permissions are enforced, where inputs are validated, and where side effects are guarded**. Gateway JWT validation does not excuse services from checking tenants; another API returning `200` does not mean its data is safe to use or return to callers.

In the inventory, document `GET /orders/{id}`, `PATCH /orders/{id}`, `POST /orders/{id}/approve`, paginated lists, and payment webhooks individually: **who calls them, which fields are sensitive, which actions run, and which security policies apply**. In particular, webhooks cross an external-provider data boundary, not a normal logged-in user flow.

### 2.2. Actor × Resource × Action × Property Matrix

Never just write "role USER has permission `GET /orders/{id}`." Permissions must account for **the specific object**:

| Actor | Own order | Same-tenant order owned by another user | Other-tenant order |
| --- | --- | --- | --- |
| Customer A | Read allowed fields; edit note per state | Not readable/editable by default | Deny |
| Assigned Staff | View support scope per policy | Only when assigned with valid reason | Deny |
| Approver | Approve per function/state | Must have explicit assignment/scope | Deny |

For each operation, document **actor, resource, property, action, business state, and tenant**. JWT scopes are only coarse permissions and **do not** grant reading every order.

### 2.3. Prioritizing Risks

Record `asset`, `exposure`, `precondition`, `impact`, `likelihood`, `control`, `evidence`, `owner`, and `remediation`. Score using internal scales, prioritizing cross-tenant leaks, money movement, and unauthenticated flaws. Evidence consists of tests/traces/configs with sensitive data redacted; unresolved risks require clear owners, deadlines, and release gates.

## 3. API1, API3, API5: Three Authorization Layers Often Conflated

### 3.1. API1 — Broken Object Level Authorization (BOLA)

An authenticated customer calls:

```http
GET /api/orders/ord-101 HTTP/1.1
Authorization: Bearer <token-customer-A>
Accept: application/json
```

The server returns `200` because `ord-101` belongs to A. Changing the path to `/api/orders/ord-202` (belonging to B) and still receiving `200` is **BOLA**. Whether IDs are random UUIDs or sequential numbers does not change the flaw: **hard-to-guess IDs only reduce guessing odds, they are not authorization**.

Easily missed paths: `GET`, `PATCH`, `DELETE`, nested paths `/users/{userId}/orders/{orderId}`, `?tenantId=...` filters, batch `POST /orders/bulk-read`, exports, and background jobs. Every ID inside an **ID array** needs a permission check; checking tenant once on the request does not validate resources across tenants.

**Mitigation:** use queries scoped by verified identity/tenant combined with service-level ownership/ACL checks, never trusting `userId` or `tenantId` from query/body. `404` can mask resource existence under a consistent policy, but never replaces blocking unauthorized queries.

### 3.2. API3 — Broken Object Property Level Authorization

A customer is only allowed to update `shippingNote`, yet sends:

```http
PATCH /api/orders/ord-101 HTTP/1.1
Authorization: Bearer <token-customer-A>
Content-Type: application/json

{"shippingNote":"Deliver before 5 PM","totalMinor":1,"approved":true,
 "ownerId":"customer-B"}
```

If the backend binds JSON directly onto an entity and calls `save`, the caller can **write unauthorized fields** (*mass assignment*). API3 also covers **unauthorized property reads**: serializing an entity that leaks `internalRiskScore`, `paymentToken`, or support-only fields when the caller only needs `status`.

Mitigations include **request DTO allowlists**, role-specific response DTOs, validation, explicit mapping, and domain/service authorization. Do not rely solely on `@JsonIgnore` when multiple serializers, admin endpoints, or mappers can accidentally expose sensitive fields. For JSON Patch, allowlist exact paths/operations instead of applying arbitrary patches to persistence entities.

### 3.3. API5 — Broken Function Level Authorization (BFLA)

A customer may read their own order, **not** invoke:

```http
POST /api/orders/ord-101/approve HTTP/1.1
Authorization: Bearer <token-customer-A>
Content-Type: application/json

{"decision":"APPROVED"}
```

If the server validates only the bearer token without checking `approve` privilege, that is BFLA. A valid approver is also **not automatically allowed** to approve orders outside their tenant or self-created orders (per separation-of-duties policy). Thus one request may need **function, object, and business-state checks together**.

| Layer | Question | Example control |
| --- | --- | --- |
| API1 – Object | Authorized for *this order*? | Tenant/ownership-scoped query, ACL |
| API3 – Property | Authorized to *read/write this field*? | DTO allowlist, output projection |
| API5 – Function | Authorized to *perform this operation*? | Scope/role/method security + domain policy |

**Never replace these three layers with a blanket `hasRole('USER')`.** Add negative test cases for same-tenant users, cross-tenant users, unassigned staff, and roles with function permission targeting out-of-scope resources.

## 4. Java/Spring: Enforcing Object, Property, and Function Authorization

Examples below use **Java 17+, Spring Boot 3 / Spring Security 6**. The goal is an order-read path **cleanly separating tokens, policies, tenant queries, and response DTOs**. This is a condensed sample: real projects need DB configuration, JWT decoders, exception mapping, and repository implementations.

### 4.1. Accept Tenant Only from Verified Identity

```java
package example.orders.api;

import java.util.Optional;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;

record OrderRow(
    String id, String tenantId, String ownerSubject,
    String status, long totalMinor, String internalRiskFlag) {}

// Omit internalRiskFlag from the public DTO.
record OrderView(String id, String status, long totalMinor) {}

interface OrderRepository {
    Optional<OrderRow> findByIdAndTenantId(String id, String tenantId);
}

@org.springframework.stereotype.Service
class OrderReadService {
    private final OrderRepository repository;
    OrderReadService(OrderRepository repository) {
        this.repository = repository;
    }

    OrderView visibleOrder(String id, Jwt jwt) {
        String tenant = jwt.getClaimAsString("tenant_id");
        String subject = jwt.getSubject();
        if (tenant == null || tenant.isBlank() || subject == null) {
            throw new AccessDeniedException("Identity incomplete");
        }

        OrderRow order = repository.findByIdAndTenantId(id, tenant)
            .orElseThrow(() ->
                new org.springframework.web.server.ResponseStatusException(
                    org.springframework.http.HttpStatus.NOT_FOUND));

        // Example policy: customers view only their own orders.
        if (!subject.equals(order.ownerSubject())) {
            // Hide order existence per published policy.
            throw new org.springframework.web.server.ResponseStatusException(
                org.springframework.http.HttpStatus.NOT_FOUND);
        }
        return new OrderView(order.id(), order.status(), order.totalMinor());
    }
}

@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderReadService service;
    OrderController(OrderReadService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    OrderView get(
            @PathVariable String id,
            @AuthenticationPrincipal Jwt jwt) {
        return service.visibleOrder(id, jwt);
    }
}
```

**Why two checks?** `findByIdAndTenantId` enforces **the tenant boundary in the query**; `ownerSubject` enforces **per-order ownership** within the same tenant. The DTO deliberately **excludes** `internalRiskFlag` to mitigate excessive data exposure. For staff/approvers, build a separate policy branch with verified assignments and auditing rather than skipping ownership checks for higher roles.

`tenant_id`/`sub` are trustworthy only after the JWT's signature, issuer, expiry, and audience are validated. If tenants come from an external system, define the source of truth and prevent callers from switching tenants via body or `X-Tenant-Id`. Never treat any Base64-decodable `JWT` as valid.

### 4.2. Function Policy First, Domain Policy Second

Sample method inside a Spring-managed `OrderApprovalService` (called from controller via bean/proxy):

```java
@PreAuthorize("hasAuthority('SCOPE_orders:approve')")
public void approve(String orderId, Jwt jwt) {
    String tenant = jwt.getClaimAsString("tenant_id");
    String actor = jwt.getSubject();
    if (tenant == null || actor == null) {
        throw new AccessDeniedException("Identity incomplete");
    }
    // Repository enforces tenant + assignment + state within transaction.
    repository.approveIfAllowed(orderId, tenant, actor);
}
```

Imports: `org.springframework.security.access.prepost.PreAuthorize`, `Jwt`, `AccessDeniedException`; `repository` is an injected bean. `@EnableMethodSecurity` enables proxy method checks; internal `this.approve(...)` calls can bypass proxies. `approveIfAllowed` must still enforce object, assignment, state, and optimistic concurrency; never accept `tenant/actor` from body or client headers.

### 4.3. Allowlist DTO for Input Fields

```java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

record ChangeShippingNote(
    @NotBlank @Size(max = 300) String shippingNote
) {}

@PatchMapping("/{id}/shipping-note")
ResponseEntity<Void> changeNote(
        @PathVariable String id,
        @Valid @RequestBody ChangeShippingNote request,
        @AuthenticationPrincipal Jwt jwt) {
    // Service must verify tenant, owner, state, and If-Match
    // if the contract requires conditional updates.
    noteService.changeAllowed(id, jwt, request.shippingNote());
    return ResponseEntity.noContent().build();
}
```

Illustrative controller method with injected `noteService`. The DTO accepts only `shippingNote`, **omitting** `approved/totalMinor/ownerId`; Jackson may ignore unknown properties rather than returning `400`. Explicitly define reject vs. ignore policy and test that **forbidden fields remain unchanged**.

### 4.4. Security Filter Chain and URL Matcher Limits

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(s -> s
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(a -> a
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders:read")
            .requestMatchers(HttpMethod.PATCH, "/api/orders/{id}/shipping-note")
                .hasAuthority("SCOPE_orders:write")
            .requestMatchers(HttpMethod.POST, "/api/orders/{id}/approve")
                .hasAuthority("SCOPE_orders:approve")
            .anyRequest().denyAll())
        .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
        .build();
}
```

Illustrative config for a **stateless bearer API** (Spring Security, `HttpMethod`, `Bean` imports); do not disable CSRF for browser cookie/session flows. Add PATCH/DELETE matchers as needed; `denyAll` preserves safe defaults. Matchers check route/scope; domain services still enforce object/property rules.

Spring Resource Server needs `JwtDecoder`/validators checking **signature, issuer, expiry, audience, and allowed algorithms**, not merely relying on `issuer-uri`. Gateway CORS/rate limiters do not replace service authorization.

## 5. API2 — Broken Authentication: Proving Who the Caller Really Is

When reviewing API2, do not merely ask "is there an `Authorization` header?"—inspect **token issuance, storage, and verification**:

- **JWT access tokens**: valid signature with allowed algorithms/keys, `iss`, `aud`, `exp`, `nbf`, scopes/roles, and key rotation; reject `alg=none`, never substitute ID tokens for API access tokens.
- **Opaque tokens**: introspect against a trusted Authorization Server, caching per TTL/revocation policy; never treat arbitrary strings as authenticated.
- **Sessions/cookies**: `Secure`, `HttpOnly`, `SameSite` per threat model; CSRF protection when browsers attach credentials automatically.
- **Credentials/passwords/MFA** if the API issues tokens itself: protect login endpoints against brute force, credential stuffing, enumeration, and takeover; hash passwords appropriately.
- **Machine identities**: mTLS/service accounts authenticate workloads; still require audience, scopes, and resource policies.
- **Logout/rotation/revocation**: define TTLs, compromised-token handling, refresh-token reuse detection, and secret rotation by client type.

```http
GET /api/orders/ord-101 HTTP/1.1
Authorization: Bearer <expired-token>
Accept: application/json
```

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer error="invalid_token"
Content-Type: application/problem+json

{"type":"about:blank","title":"Unauthorized","status":401}
```

**`401`** means the request lacks valid authentication for the resource; **`403`** means authenticated but insufficiently authorized. `WWW-Authenticate` must follow the auth scheme (e.g. RFC 6750 Bearer); never disclose tokens, internal claims, or detailed auth-failure internals to attackers.

Negative checklist: unsigned tokens, tokens signed by another key, wrong audience/issuer, expired tokens, revoked tokens per policy, missing `Bearer`, missing scopes, and authenticated callers not belonging to the tenant. Tests for JWT signature/audience must go through a **real resource server**, not solely `MockMvc.with(jwt())` because that helper injects a test authentication without proving the decoder validates real tokens.

## 6. API4 — Unrestricted Resource Consumption: From HTTP to System Budgets

A valid endpoint can still exhaust threads, DBs, heap, or cloud budgets if requests can demand unbounded resources:

```http
GET /api/orders?limit=1000000&include=items,payments,history HTTP/1.1
Authorization: Bearer <valid-token>
```

Risks also arise in overly deep JSON, huge file uploads, image/zip decompression, full-table exports, GraphQL/query fan-out, looping pagination cursors, expensive downstream calls, and unbounded long-poll/SSE connections.

| Boundary | Control reviewed | Evidence |
| --- | --- | --- |
| HTTP request | Max header/body bytes, timeouts, media types, depth | `413 Payload Too Large`, validation tests |
| Pagination/query | Default/max `limit`, filter/sort allowlists, DB timeouts | Tests for `limit=0`, `limit=1000000`, query plans |
| Rate/concurrency | Per-identity/tenant quotas, bounded queues, bulkheads | `429` + `Retry-After` per policy, load tests |
| Upload/export | Byte quotas, scanning, storage budgets, cleanup | Cancelled upload/export leaks zero resources |
| External APIs | Connect/read/total deadlines, retry budgets, circuit breakers | Fault injection, timeout/retry metrics |
| Streaming connections | Subscriber caps, idle/max lifetimes, cancel cleanup | Client disconnect tests, pools do not grow unbounded |

Enforce ceilings **at multiple layers**: gateway global caps, controller validation, per-tenant service quotas, and database/query limits. When returning `429`, document rate limits, retries/bursts, and ensure client retries do not cause **retry storms**. A `503` overload differs from a `409` business conflict. Never retry side-effecting POSTs without idempotency guarantees.

## 7. API6 — Unrestricted Access to Sensitive Business Flows

Not every abuse bypasses authentication or exhausts CPU. A bot with **valid accounts and tokens** can reserve all available slots, claim all promo codes, create bulk reward accounts, brute-force OTPs, or hoard inventory so real shoppers cannot buy.

```http
POST /api/reservations HTTP/1.1
Authorization: Bearer <valid-customer-token>
Idempotency-Key: intent-42
Content-Type: application/json

{"sku":"sku-7","quantity":1}
```

Each single request looks valid; the risk lies in **action sequences, velocity, state, and business impact**. Review every flow from cart creation → reservation → payment → refund, identifying where scarce resources are consumed and how one actor could control multiple sessions/accounts.

Mitigations must fit business logic: concurrent hold caps per trusted identity/unit, reservation TTLs, consistent stock updates, state-change caps, anomaly detection, multi-signal velocity rules, and releasing expired holds. CAPTCHAs can supplement when fitting, **never replacing** backend transaction controls; weigh accessibility and false positives.

**Distinguishing API4 and API6:** API4 addresses **unbounded technical resource consumption** (CPU, RAM, bandwidth, cost); API6 addresses **abuse of sensitive business workflows** even when individual requests are lightweight. Both can coexist, and defenses require more than generic rate limiters.

**Testing:** send a valid sequence of reservations exceeding business quotas, run concurrent requests on the same stock, replay idempotency keys, and test switching accounts without releasing holds. Expected outcomes: quotas enforce atomically, zero overselling, audited events; `409`, `429`, or other statuses reflect explicit policy rather than arbitrarily turning `200` into generic errors.

## 8. API7 — Server Side Request Forgery (SSRF)

An endpoint accepting a URL to fetch product images, generate PDFs from webpages, or test webhooks can make the server issue requests on the user's behalf:

```http
POST /api/preview-imports HTTP/1.1
Content-Type: application/json

{"sourceUrl":"https://partner.example.test/catalog/p-7"}
```

If the backend calls **arbitrary URLs** without destination controls, attackers can probe internal systems, loopback, link-local, cloud metadata, or services unreachable from the Internet. Checking `sourceUrl.startsWith("https://")` **is not enough**: hostnames can redirect, resolve to private IPs, shift DNS between check and connect, or use tricky encodings.

Review the data flow **input → URI parser → DNS/redirects → HTTP client → response**:

- **Best: do not accept arbitrary URLs** when only a resource ID is needed: the app fixes `baseUrl`, and callers pass validated `productId` and query params.
- If URLs are mandatory, restrict scheme (`https`), allowed hostnames/ports, resolvers/network routes, forbidden IP ranges (loopback, private/link-local/metadata per threat model), redirects, and DNS rebinding. Code-level allowlists must pair with infrastructure egress policies.
- Never forward bearer tokens, cookies, or mTLS client identities to caller-controlled hosts. Disable auto-following redirects across domains.
- Cap response bytes, streaming duration, and connect/read timeouts; never expose raw responses containing internal secrets to end clients.

Example **fixed-upstream** client:

```java
public final class PartnerCatalogClient {
    private final org.springframework.web.reactive.function.client.WebClient web;

    public PartnerCatalogClient(
            org.springframework.web.reactive.function.client.WebClient.Builder builder) {
        this.web = builder
            .baseUrl("https://partner.example.test")
            .build();
    }

    public reactor.core.publisher.Mono<String> product(String productId) {
        // Input is a resource ID, not an arbitrary user URL.
        if (!productId.matches("[A-Za-z0-9_-]{1,64}")) {
            return reactor.core.publisher.Mono.error(
                new IllegalArgumentException("Invalid product id"));
        }
        return web.get().uri("/catalog/{id}", productId)
            .retrieve().bodyToMono(String.class)
            .timeout(java.time.Duration.ofSeconds(3));
    }
}
```

This illustrates destination restriction: **production still requires egress allowlists, proxy/redirect/DNS settings, response-size caps, TLS validation, and safe JSON parsing**, avoiding `String` for unbounded payloads. DNS/routing changes can still redirect traffic unexpectedly; never rely solely on an ID regex.

## 9. API8 and API9 — Secure Configuration and Full API Inventory

### 9.1. API8 — Security Misconfiguration

This category covers debug endpoints, default credentials, misconfigured CORS, missing HTTP security headers, weak TLS, verbose errors, misconfigured caches, and exposed admin resources. Require **configuration evidence and real-request verification**:

| Component | What to review | Verification test |
| --- | --- | --- |
| TLS/proxy | Mandatory HTTPS at trust boundary, valid cert/hostname | Cannot bypass to plain HTTP admin port |
| CORS | Approved origins only; credentials never paired with wildcard origin | Preflight from unfamiliar origin rejected |
| Actuator/debug | No public heap dumps, env, mappings, traces, stack traces | Anonymous requests to sensitive endpoints denied |
| HTTP errors | No SQL, stack traces, JWTs, or internal hosts leaked | Trigger controlled validation/DB errors |
| Cache | Private responses never stored in shared caches | User B never receives A's body via CDN/proxy |
| Dependencies/config | Frameworks patched, no hardcoded secrets | Scan dependencies/configs and review secrets |

Example Spring Boot config restricting error details and Actuator exposure:

```yaml
server:
  error:
    include-message: never
    include-stacktrace: never
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: never
```

Properties are only **part** of hardening; also enforce network isolation, authentication on management endpoints, TLS, and per-environment configs. Never disable CSRF just because "the API is REST": if browsers send cookies/sessions automatically, evaluate CSRF. CORS **is not server-side authorization**: cURL and non-browser clients ignore browser CORS.

### 9.2. API9 — Improper Inventory Management

A deprecated `/v1` still running on a secondary domain, public OpenAPI debug docs in staging, an older un-rate-limited partner version, or an `/internal` endpoint exposed through a new ingress are all inventory management risks.

**API inventories should track:** host/environment/region, base path and version, owner, data classification, auth method, supported consumers, exposure, upstreams/downstreams, deprecation/sunset policy, and published spec version. Verification must combine repositories/routers/gateways/OpenAPI with **live traffic observation**; a spec omitting a secret endpoint does not prove it does not exist.

When retiring an old version: notify consumers and measure traffic, run a migration window, verify routes are actually shut down, revoke leftover credentials/ACLs, update docs, and check for bypasses via subdomains or alternate gateways. Never delete documentation while leaving the old service running.

## 10. API10 — Unsafe Consumption of APIs: Do Not Trust Upstream Because It Is a "Partner"

A REST API often calls payment providers, shipping APIs, webhooks, or message brokers. Inputs from those sources remain **untrusted input** until origin, permissions, schema, and business state are verified.

Webhook example:

```http
POST /api/payment-webhooks HTTP/1.1
Content-Type: application/json
X-Provider-Signature: <synthetic-signature>
X-Provider-Timestamp: 2026-11-18T10:00:00Z

{"eventId":"evt-42","orderId":"ord-101","status":"PAID"}
```

If the server accepts `status=PAID` solely from the JSON body, callers can forge payment states. **Controls depend on the provider contract:** verify signature/MAC over **raw request bytes** with proper canonicalization, key/rotation checks, timestamp/replay windows, event ID deduplication, and payment reconciliation against stored operation/amount/currency. Avoid inventing custom signature schemes when a verified provider scheme/SDK exists.

For **outbound HTTP**, verify certificates/hostnames, restrict hosts/redirects, cap timeouts and body sizes, parse schemas into DTOs, handle `4xx/5xx` and missing fields, and never pass upstream data into SQL/HTML/logs without context-appropriate handling. Never enter side-effecting workflows with unverified data. A third-party `200 OK` **does not prove** the final transaction actually settled.

**Testing:** invalid signatures, stale/replayed events, duplicate event IDs, out-of-order events, mismatched amounts/currencies, unexpected/null/oversized provider fields, `302` redirects to other hosts, socket timeouts after request submission. Verify the system **never** commits invalid states, leaks tokens, or executes duplicate side effects on retries.

## 11. Turning Reviews into Automated Tests and Review Evidence

### 11.1. A Negative Test Suite by Identity and Data

Do not run only happy paths with admin tokens. Create **two tenants, two customers in the same tenant, one approver, and unauthorized callers** in combined fixtures. Cover key cases: missing/invalid token (`401`), reading own order (`200`, public DTO), reading others/cross-tenant (`403`/`404` per policy), missing approve permission (`403`), PATCHing forbidden fields (**data unchanged**), quotas, internal URLs, spoofed webhooks, and legacy version endpoints. For rejected requests, verify **zero DB/queue side effects**.

### 11.2. MockMvc to Lock Down Authorization Behavior

Example using JUnit 5, `spring-security-test`, `@SpringBootTest`, and `@AutoConfigureMockMvc`. Fixtures are **seeded in the test DB**: `ord-alice` owned by Alice/tenant-A, `ord-bob` owned by Bob/tenant-A, `ord-other-tenant` in tenant-B. Run **real services/repositories**, never mocking `OrderReadService`, which could skip ownership checks.

```java
package example.orders.api;

import static org.springframework.security.test.web.servlet.request
    .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
    .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
    .MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.RequestPostProcessor;

@SpringBootTest
@AutoConfigureMockMvc
class OrderAuthorizationIT {
    @Autowired MockMvc mvc;

    private static RequestPostProcessor customer(
            String subject, String tenant, String scope) {
        return jwt()
            .jwt(j -> j.subject(subject).claim("tenant_id", tenant))
            .authorities(new SimpleGrantedAuthority("SCOPE_" + scope));
    }

    @Test
    void ownOrderHasOnlyPublicProperties() throws Exception {
        mvc.perform(get("/api/orders/ord-alice")
                .with(customer("alice", "tenant-A", "orders:read")))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("ord-alice"))
            .andExpect(jsonPath("$.internalRiskFlag").doesNotExist());
    }

    @Test
    void anotherCustomerSameTenantIsNotVisible() throws Exception {
        mvc.perform(get("/api/orders/ord-bob")
                .with(customer("alice", "tenant-A", "orders:read")))
            .andExpect(status().isNotFound());
    }

    @Test
    void foreignTenantOrderIsNotVisible() throws Exception {
        mvc.perform(get("/api/orders/ord-other-tenant")
                .with(customer("alice", "tenant-A", "orders:read")))
            .andExpect(status().isNotFound());
    }

    @Test
    void missingScopeCannotReadOrders() throws Exception {
        mvc.perform(get("/api/orders/ord-alice")
                .with(customer("alice", "tenant-A", "profile")))
            .andExpect(status().isForbidden());
    }
}
```

Crucial requirements: security/test DB configs must actually load fixtures and `@EnableMethodSecurity` if using method-level rules. `jwt()` from `spring-security-test` **injects a test authentication** without performing signature/issuer/audience checks. Add integration tests sending **real JWTs** (test issuer/keys) through the resource server and asserting `401` on invalid `aud`/`exp`/signatures. Assert both response statuses and DB/queue side effects on rejections to catch controllers returning `403` after business state already committed.

### 11.3. Layered Testing, Not Relying Only on Unit Tests

**Unit tests** check owner/role/state/fields; **MockMvc + DB fixtures** verify services and HTTP; **full HTTP integration** checks real JWTs, uploads/CORS/errors; **staging/gateway** verifies ingress, mTLS, routing/egress/caching; **load/fault injection** uncovers resource leaks; **DAST/SAST/dependency scans** catch misconfigurations/vulnerable dependencies. No single layer replaces another. A green scanner **does not prove** BOLA/BFLA safety; penetration testing must stay within authorized scope without using live customer data improperly.

## 12. Pre-Release Review Workflow and Risk Register Template

Follow an evidence-driven cycle:

1. **Establish baseline:** live API inventory (gateway/routes/OpenAPI), supported versions, data classifications, and owners.
2. **Map flows and policies:** actors, tenants, resources, properties, functions, side effects, upstreams/downstreams, and trust boundaries.
3. **Map to the 10 OWASP categories:** note affected endpoints, abuse conditions, and planned controls; prioritize high-impact risks.
4. **Design before/after tests:** HTTP requests, fixture data, expected status/body, and expected DB/queue state; never assert HTTP codes alone.
5. **Fix at the right layer:** JWT/ingress at security layer; object/property/function in service/domain; quotas, egress, config, and partner checks in their respective layers.
6. **Run CI/gates:** negative security tests, schema/contract tests, secret/dependency scans, config reviews, and load tests on costly endpoints.
7. **Review + rollout:** owner sign-off on residual risk, canary/rollback criteria, 401/403/429/5xx metrics, sensitive-event audits, and inventory update plans.

Sample risk register entry for an authorization bug:

```yaml
id: SEC-ORDER-017
category: API1:2023 - Broken Object Level Authorization
asset: GET /api/orders/{id}
threat: Customer in tenant-A can read tenant-B orders
impact: High - exposes order details/addresses
precondition: Caller holds a valid customer access token
evidence: Integration test crossTenantCannotRead (synthetic fixture)
control: Tenant-scoped repository query + ownership policy
owner: Order API team
verification: MockMvc + DB integration test, auth negative matrix
release_gate: Block until tests pass and reviewer approves
```

Do not treat this as a mandatory application YAML schema: it illustrates a **risk register** for reviews. Never place raw bearer tokens, signed-secret URLs, real user data, or sensitive exploit payloads into tickets or CI logs. Any release exception needs a named owner, remediation deadline, exposure bounds, and written risk acceptance—never "temporarily skip security tests so the pipeline goes green."

## 13. Exercise: Reviewing an Order API Against OWASP API Security Top 10

**Scenario:** A team is about to ship a release with these changes:

1. `GET /api/orders/{id}` requires only `orders:read` scope, repository calls `findById(id)`, and returns the raw JPA entity.
2. `PATCH /api/orders/{id}` binds JSON directly onto the entity, allowing `approved` and `ownerId`.
3. `POST /api/orders/{id}/approve` is open to any logged-in caller.
4. `GET /api/orders?limit=...` accepts arbitrary counts and expands full payment history.
5. `POST /api/reservations` lets each account hold unlimited inventory for 20 minutes.
6. An import API fetches arbitrary `sourceUrl` values from requests.
7. `/internal/actuator/env` is exposed on a staging host reachable from the Internet.
8. Legacy version `/v1` stays active yet is missing from the API registry.
9. The payment webhook checks only JSON `status=PAID` without verifying signatures/eventIds.
10. Token issuer is verified, but audience is not.

**Requirements:** assign the matching OWASP category to each issue, pick three release-blocking risks, propose fixes, and write at least five negative HTTP tests. Clearly distinguish "testing scope" from "testing resource permissions."

**Solution hints:** (1) API1 and API3; (2) API3; (3) API5 (and API1 if cross-tenant); (4) API4; (5) API6; (6) API7; (7) API8; (8) API9; (9) API10; (10) API2. Exact priority depends on data and exposure, though **cross-tenant reads, forging approval/owner, and forged payment webhooks** carry severe impact.

Example negative tests: Alice cannot read Bob's order in the same tenant; Alice cannot read a tenant-B order; a customer cannot call approve; PATCH leaves `approved/ownerId` unchanged; wrong-audience JWT returns `401`; `limit=1000000` does not run an unbounded query; internal import URL is rejected; invalid-signature webhook leaves order state unchanged from `PAID`. Authorization tests must assert **DB state/side effects**, not status codes alone.

## 14. Conclusion and Decision Checklist

Reviewing against **OWASP API Security Top 10 (2023)** means asking the right questions and gathering **test evidence** at every trust boundary—not merely turning on Spring Security or running one scanner. The three authorization checks—**object – property – function**—form the foundation; authentication, resource limits, workflow anti-abuse, SSRF, configuration, inventory, and partner data validation supply the remaining layers.

Before every release, answer: **Which APIs are open, who calls them, which data/operations are allowed, what gets rejected, which tests prove it, and who owns residual risk?**

### Reference Standards

- [OWASP API Security Top 10 – 2023](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) – categories and descriptions of each risk group.
- [OWASP API Security Project](https://owasp.org/www-project-api-security/) – guidance and updated editions.
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) and [RFC 9457 – Problem Details](https://www.rfc-editor.org/rfc/rfc9457) – HTTP status codes and error structures.
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750) – headers and authentication challenges.
