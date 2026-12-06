# Controlling Response Payloads and Error Messages to Minimize Leaks

## 1. An API Can Protect Endpoints and Still Leak Data

A valid JWT and proper HTTP status code do not guarantee an API is safe. If `GET /v1/orders/{id}` returns payment details, internal notes, or another tenant's data, **the response itself leaks secrets**. `404`/`409` errors revealing the state of an order the caller is unauthorized to know are equally dangerous.

~~~http
GET /v1/orders/o-42 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-token>
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "o-42",
  "status": "PAID",
  "total": 125000
}
~~~

The response is for an **authorized customer**, omitting `riskScore`, `paymentToken`, `internalNotes`, or another tenant's fields; errors must likewise avoid disclosing hidden order details.

This lesson belongs to the **Authorization and Security** chapter of **INTEGRATION_API_REST**, linking resource URIs, HTTP status codes, REST contracts, caching/pagination, OpenAPI, and Java/Spring. Focus is on **reducing leaks across both success and error responses**.

You will design minimal DTOs, object/field authorization, neutral Problem Details, safe caching/logging, and cross-tenant tests.

## 2. Separating Three Security Questions

| Question | Where enforced | Example |
|---|---|---|
| **Who is calling?** (authentication) | Spring Security / IdP | JWT has valid issuer, audience, signature, expiry |
| **Which resource may be accessed?** (object-level authorization) | Policy + scoped service/repository | Customer A sees only orders in A's tenant and scope |
| **Which fields may be seen?** (field-level authorization + minimization) | Policy + DTO assembler | Customer sees `status/total`, fraud analyst also sees `riskScore` if authorized |

`@PreAuthorize("isAuthenticated()")` does not grant reading arbitrary orders: unscoped `findById(id)` causes **BOLA/IDOR**; returning internal fields of an authorized order causes **BOPLA/excessive data exposure**.

### 2.1. Resource and Field Permission Matrix

Example multi-tenant commerce system:

| Caller | Order in scope | `id/status/total` | `shippingAddress` | `riskScore/internalNotes` |
|---|---|---|---|---|
| Customer A | A's own | Allowed | Allowed per purpose | No |
| Customer A | B's | Not disclosed | No | No |
| Tenant A Support | Assigned | Allowed | Only per task, audited | Not by default |
| Tenant A Fraud Analyst | Assigned + specific permission | Allowed | Only when needed | Per explicit policy |
| Unauthenticated caller | Any | No | No | No |

The `SUPPORT` role does not replace tenant/assignment/field policies. Permissions rely on the **authenticated principal**, never on client-supplied `X-Tenant-Id` or `customerId`.

### 2.2. Separating Public and Internal Boundaries

Use `CustomerOrderView`, `SupportOrderView`, `FraudOrderView`, or explicit field policies. **Fixed projections** prevent newly added DB fields from appearing automatically in public APIs.

Emails, addresses, KYC, risk flags, internal IDs, and customer relationships can all be sensitive data, even when leaked indirectly via `Link` headers or error URLs.

## 3. Designing Minimal Purpose-Built Responses

### 3.1. Avoid Returning JPA Entities Directly

~~~java
// ANTI-PATTERN: @Entity may gain new fields not meant for public APIs.
@GetMapping("/v1/orders/{id}")
OrderEntity get(@PathVariable UUID id) {
    return orderRepository.findById(id).orElseThrow();
}
~~~

Entities can carry `paymentToken`, `internalNotes`, and lazy relations; Jackson serializing getters causes the **public contract to shift automatically with entity changes**. `@JsonIgnore` is an error-prone blacklist; use DTOs.

Better design:

~~~java
public record CustomerOrderView(
    UUID id,
    String status,
    long totalMinorUnits,
    String currency
) {}

static CustomerOrderView toCustomerView(OrderEntity order) {
    return new CustomerOrderView(
        order.getId(),
        order.getStatus().name(),
        order.getTotalMinorUnits(),
        order.getCurrency());
}
~~~

Express amounts clearly in minor units/decimals rather than `double`; never expose `entity.toString()`. DTOs block new entity fields from leaking outside the contract.

### 3.2. Do Not Confuse OpenAPI Hiding with Runtime Protection

`@Schema(hidden=true)`/`@Hidden` only hides documentation in **OpenAPI** without blocking runtime output. `@JsonIgnore` only affects serialization and does not stop reading another user's order if queries are unscoped.

### 3.3. Return Null or Omit the Field?

`email=null` differs from an absent field: specify optional/nullable behavior clearly. `"restricted":true` can also reveal that hidden data exists.

Never send the full object and hide fields in the frontend: the data has already crossed the wire. **Minimize responses on the server.**

### 3.4. Relationships, URLs, and Indirect Data

A response might return only `downloadUrl`, yet that URL acts as a **signed-URL bearer credential**. Use short TTLs, exact object/method scoping, avoid logging URLs, and verify user access at issuance time. If `items[]` exposes an undisclosed `supplierId` or `warehouseCode`, that is still a leak even if sensitive fields are absent at the root.

## 4. Authorization Must Occur Before Returning Data or Business Errors

A dangerous check order:

~~~java
OrderEntity order = repository.findById(id).orElseThrow(NotFound::new);
if (order.getStatus() == PAID) {
    throw new OrderAlreadyPaidException();
}
if (!order.getTenantId().equals(actor.tenantId())) {
    throw new ForbiddenException();
}
~~~

Checking state before permission tells another tenant that the order **exists and is already paid**. Query within the **authenticated scope** first.

### 4.1. Querying by Tenant and Subject

~~~sql
SELECT id, status, total_minor_units, currency
FROM orders
WHERE id = :orderId
  AND tenant_id = :trustedTenantId
  AND customer_id = :trustedCustomerId;
~~~

`trustedTenantId`/`trustedCustomerId` come from principal/policy; out-of-scope orders return **0 rows**. For staff, use assignment/role predicates while still enforcing tenant boundaries in multi-tenant systems.

~~~java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Optional<OrderEntity> findByIdAndTenantIdAndCustomerId(
        UUID id, UUID tenantId, UUID customerId);
}

@Service
public class CustomerOrderService {
    private final OrderRepository repository;

    CustomerOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public CustomerOrderView getVisible(Actor actor, UUID id) {
        OrderEntity order = repository
            .findByIdAndTenantIdAndCustomerId(
                id, actor.tenantId(), actor.customerId())
            .orElseThrow(ResourceNotVisibleException::new);
        return new CustomerOrderView(
            order.getId(), order.getStatus().name(),
            order.getTotalMinorUnits(), order.getCurrency());
    }
}
~~~

`Actor`/`ResourceNotVisibleException` are application types; actor comes from a trusted principal. Complex policies need a shared authorization component applied equally across **exports/bulk/async**.

### 4.2. Enforcing Field-Level Permissions on Responses

~~~java
record SupportOrderView(
    UUID id,
    String status,
    String maskedPhone,
    String riskFlag
) {}

SupportOrderView toSupportView(OrderEntity order, Actor actor) {
    var phone = actor.hasPermission("orders.contact.read")
        ? maskPhone(order.getCustomerPhone())
        : null;
    var flag = actor.hasPermission("orders.fraud.read")
        ? order.getRiskFlag()
        : null;
    return new SupportOrderView(
        order.getId(), order.getStatus().name(), phone, flag);
}
~~~

If **null** violates the contract, use distinct DTOs/field omission. `maskPhone` is not anonymization; `includeSensitive=true` does not grant permission. Prefer DB projections whenever you can avoid loading sensitive entities entirely.

### 4.3. State Changing Between Check and Response

Permissions or states can change after a read. **Write operations** must re-verify policy/state/version at write time using transactions/CAS; read caches must never outlive policy. Workers must never process bare IDs without scope.

## 5. 401, 403, or 404: Avoid Creating a Resource Enumeration Oracle

| Scenario | Typical HTTP status | Must not disclose |
|---|---|---|
| Missing credentials or invalid token | **401 Unauthorized**; proper `WWW-Authenticate` | Raw tokens, detailed validation rules, user data |
| Valid credentials lacking permission **on a resource caller may know exists** | **403 Forbidden** | Internal role lists, private data |
| Resource does not exist **or existence must not be disclosed** | Neutral **404 Not Found** | Difference between "does not exist" and "exists in another tenant" |
| Resource visible to caller, but already closed | **409 Conflict** | Only disclose state within authorized scope |
| Client-sent ETag no longer matches | **412 Precondition Failed** | Do not reflect sensitive content/versions outside permitted scope |
| Requests exceed rate limit | **429 Too Many Requests** | Unrelated internal quotas/tenants, tokens |
| Infrastructure error | **500/503** | SQL, DSNs, stack traces, private IPs, secrets |

**Not every missing permission should be 404**: knowing a resource exists but lacking edit rights fits 403; non-visible resources use a neutral 404 per policy.

### 5.1. Identical Response for "Does Not Exist" and "Out of Scope"

~~~http
GET /v1/orders/o-foreign HTTP/1.1
Authorization: Bearer <redacted-token>

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/resource-not-visible",
  "title": "Resource not found",
  "status": 404,
  "code": "RESOURCE_NOT_FOUND"
}
~~~

Never return `ownerId`/`status` or another tenant's message. Both cases must share identical `type/code`, headers, and comparable sizes; exact timing parity cannot be guaranteed, so add rate limiting/detection.

### 5.2. Never Return Domain Errors Before Checking Visibility

If tenant A's ID returns `409 ORDER_ALREADY_PAID` while a fake ID returns `404 RESOURCE_NOT_FOUND`, caller B can enumerate A's orders. **Check visibility first**, and evaluate 409 conflicts only afterward.

### 5.3. Do Not Assume HTTP Status Alone Stops Enumeration

Enumeration can exploit latency, response size, ETags, redirects, or `Retry-After`. Combine unpredictable IDs, scoped queries, rate limiting, auditing, and consistent responses. **UUIDs do not replace authorization.**

## 6. Problem Details: Informative Enough to Fix Errors, Not Enough to Probe the System

RFC 9457 defines **Problem Details** with media type `application/problem+json`. Standard members are `type`, `title`, `status`, `detail`, `instance`; applications may add extensions like `code` or `invalidParams`. **The HTTP status line remains the protocol status**, never replaced by JSON's `status` field.

### 6.1. Designing a Public Error Taxonomy

| Error class | Public response | Internal log/audit only |
|---|---|---|
| Input wrong type/syntax | `400`, `INVALID_REQUEST`, or safe field code | Stack trace, raw malformed payload if retention permitted |
| Bean Validation failure | `400`/`422` per contract, **public field names**, safe constraint | Rule source, internal DTO class |
| Missing/invisible resource | `404`, `RESOURCE_NOT_FOUND` | Missing vs. cross-tenant distinction, actor/policy decision |
| Missing permission on known resource | `403`, `FORBIDDEN` | Policy ID, missing internal privilege, audit event |
| Visible state conflict | `409`, stable domain code | Internal workflow, detailed entity version |
| SQL constraint/DB outage | `409` **only if** a defined business conflict; otherwise appropriate 5xx | SQL, table/constraint, host, stack trace |
| Downstream timeout/circuit open | `502/503/504` per origin/proxy layer and contract | Private URI, partner token, circuit state |

Minimal 500 error body example:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-71f

{
  "type": "https://api.example.com/problems/internal-error",
  "title": "Internal Server Error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "requestId": "req-71f"
}
~~~

Never return `SQLException: duplicate key on orders(tenant_id, customer_email)`, `java.lang.NullPointerException at PaymentService.java:213`, DB host/port, stack traces, or full HTTP headers. `requestId` helps support trace logs, but should be **server-generated and character-bounded**; never treat client-sent `X-Request-Id` as trusted identity.

### 6.2. Validation Errors Can Contain Sensitive Data

Wrong:

~~~json
{
  "detail": "Value 4111-1111-1111-1111 for creditCard is invalid",
  "rejectedValue": "4111-1111-1111-1111",
  "constraint": "com.example.internal.PaymentRule",
  "trace": "..."
}
~~~

Better:

~~~json
{
  "type": "https://api.example.com/problems/validation-failed",
  "title": "Validation failed",
  "status": 400,
  "code": "VALIDATION_FAILED",
  "invalidParams": [
    {"name": "paymentMethod", "code": "INVALID_FORMAT"}
  ]
}
~~~

`invalidParams` **is not a mandatory RFC 9457 field**, but an API-defined extension. Take field names solely from the **public DTO schema**; never echo `rejectedValue`, account numbers, tokens, unmasked emails, or class names. When a client sends an unmodifiable field like `isAdmin`, return a generic input error instead of listing internal framework-known fields.

### 6.3. Do Not Swallow Errors to "Play It Safe" by Returning Success

Hiding stack traces does not mean converting every exception into `200 {"success":false}` or `404`. When the DB fails, preserve 5xx and alert monitoring; when callers lack permission, preserve 401/403/404 per policy. Returning 200 on failures breaks HTTP semantics, caching, retries, and monitoring. **Debugging details belong in access-controlled logs**, not public responses.

## 7. Spring Boot: A Pipeline from Principal to Safe Response

### 7.1. Controller Accepts Only Verified Identity

~~~java
@RestController
@RequestMapping("/v1/orders")
class CustomerOrdersController {
    private final CustomerOrderService service;
    private final ActorFactory actorFactory;

    CustomerOrdersController(CustomerOrderService service,
                             ActorFactory actorFactory) {
        this.service = service;
        this.actorFactory = actorFactory;
    }

    @GetMapping("/{id}")
    ResponseEntity<CustomerOrderView> get(
            @PathVariable("id") UUID id,
            @AuthenticationPrincipal Jwt jwt) {
        Actor actor = actorFactory.fromVerifiedJwt(jwt);
        CustomerOrderView view = service.getVisible(actor, id);
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(view);
    }
}
~~~

Example uses Java 17+, Spring Boot 3/Spring Security, `CustomerOrderService`, `ActorFactory`, and the DTOs shown earlier. `ActorFactory` is not a built-in Spring API: it must verify mappings between principal, tenant, and customer from a trusted source; **never infer tenant from a path ID**. JWTs must have signature, issuer, audience, expiry, and scopes verified by the Resource Server. If using sessions/cookies, obtain principals from an equivalent security context and enforce CSRF protection on writes.

### 7.2. HTTP Authorization Configuration at Entry

~~~java
@Configuration
class OrderSecurityConfig {
    @Bean
    SecurityFilterChain orders(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(a -> a
                .requestMatchers(HttpMethod.GET, "/v1/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .anyRequest().authenticated())
            .oauth2ResourceServer(o -> o.jwt(Customizer.withDefaults()))
            .build();
    }
}
~~~

This layer guards **routes/methods** and requires scope, **without knowing who owns `o-42`**. Resource-level policy in the service remains mandatory; checking only `orders.read` and querying by unscoped ID lets users with the same scope read each other's orders. POST/PATCH/DELETE endpoints need dedicated policies and write-time checks.

### 7.3. @RestControllerAdvice for Service-Layer Exceptions

~~~java
@RestControllerAdvice
class ApiErrorAdvice {
    @ExceptionHandler(ResourceNotVisibleException.class)
    ResponseEntity<ProblemDetail> invisible() {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.NOT_FOUND);
        p.setTitle("Resource not found");
        p.setType(URI.create(
            "https://api.example.com/problems/resource-not-visible"));
        p.setProperty("code", "RESOURCE_NOT_FOUND");
        return ResponseEntity.status(404)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(p);
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ProblemDetail> conflict(OrderStateConflictException ex) {
        ProblemDetail p = ProblemDetail.forStatus(HttpStatus.CONFLICT);
        p.setTitle("Order cannot be changed in its current state");
        p.setProperty("code", "ORDER_STATE_CONFLICT");
        return ResponseEntity.status(409)
            .contentType(MediaType.parseMediaType("application/problem+json"))
            .cacheControl(CacheControl.noStore())
            .body(p);
    }
}
~~~

Never return `ex.getMessage()` verbatim: service exceptions may contain tenant names, SQL, states, or user input. `ResourceNotVisibleException` should unify both **missing records** and **out-of-visibility-scope** cases. Raise `OrderStateConflictException` only after confirming the caller is allowed to know the order and its state.

**Important:** 401/403 errors from `SecurityFilterChain` may be handled **before MVC**, so `@RestControllerAdvice` does not guarantee uniform formatting. If Problem Details are required for auth errors, configure custom `AuthenticationEntryPoint` and `AccessDeniedHandler` beans to write safe responses. For bearer tokens, preserve protocol-compliant `WWW-Authenticate`; never echo tokens or signature/JWT validation details.

### 7.4. Unexpected Errors and the "Fail Closed" Rule

Failures in a policy service, principal lookup, or tenant mapping must never cause the API to skip checks and return data "to keep things working." When permissions cannot be verified, **deny data access** and emit appropriate audits. Yet do not catch every `RuntimeException` and turn it into `403`/`404`: that hides system outages and skews operations. Handle known errors explicitly; let unknown failures emit minimal public 5xx responses with correlation IDs and monitoring.

## 8. Caches, Collections, and Metadata Can Also Leak Data

### 8.1. Private Responses Must Not Be Shared-Cached Accidentally

~~~http
GET /v1/orders/o-42 HTTP/1.1
Authorization: Bearer <redacted-token>

HTTP/1.1 200 OK
Cache-Control: private, no-store
Content-Type: application/json

{"id":"o-42","status":"PAID"}
~~~

For sensitive data, `Cache-Control: no-store` is the simplest choice; `private` only marks responses for private caches, whereas `no-store` forbids storing. **Never assume every endpoint with `Authorization` is safe from public/CDN caching.** When contracts allow caching, include identity/tenant and appropriate `Vary` dimensions in cache keys, manage TTL/invalidation, and test permission changes.

`ETag`/`304` can leak out-of-scope resources. **Check visibility before evaluating preconditions**; a customer representation's ETag may differ from support's because fields differ.

### 8.2. Pagination Must Filter Before Counting

~~~text
WRONG:
SELECT COUNT(*) FROM orders;       -- counts all tenants
SELECT ... WHERE tenant_id = A;    -- returns tenant A list

RIGHT:
SELECT COUNT(*) FROM orders WHERE tenant_id = A AND visibility_policy(...);
SELECT ... FROM orders WHERE tenant_id = A AND visibility_policy(...);
~~~

A system-wide `totalElements` reveals another tenant's scale. **Filters, sorts, counts, cursors, links, and aggregates must share the same scope**; opaque cursors bind tenant/filter/sort and are verified on use.

**Filter in the query**, rather than fetching everything and calling `stream().filter(...)` which breaks pagination/counts. Consider cursor + `hasNext` instead of total counts if the contract does not publish totals.

### 8.3. Side Channels: HEAD, Link, Search Suggestions, and Error Lists

A `HEAD` endpoint has no body yet can leak `Content-Length`, `ETag`, and `Last-Modified`. `Link` headers can disclose URIs of other resources; search autocomplete can leak emails/IDs; validation errors saying "email already exists" enable account enumeration. Enforce the same visibility policy across **GET, HEAD, exports, search, hypermedia, downloads, and event streams**—not just a single JSON GET controller.

## 9. Logs, Audits, Background Tasks, and Downstreams

Do not dump data forbidden in client responses into unrestricted logs. Audits like "denied by tenant policy" belong in restricted stores; never log `internalNotes`, JWTs, raw bodies, or sensitive SQL.

~~~text
Public response:
  404 RESOURCE_NOT_FOUND, requestId=req-a31

Security audit (restricted access):
  actorId=..., tenantId=..., operation=orders.read,
  decision=DENY, policyId=..., requestId=req-a31

Never log:
  Authorization token; full JWT claims; private order data;
  SQL query with PII; raw request body; secrets/signed URLs
~~~

Applications need **allowlisted** log fields, retention caps, access controls on audit reads, and metric labels free of per-record IDs/unbounded cardinality. When receiving partner errors, **never forward raw downstream bodies**: they may contain service hostnames, stack traces, credentials, or out-of-scope user data. Translate to neutral public errors (e.g., 502/503 per contract), keeping internal codes/traces in protected observability.

### 9.1. Exports and Asynchronous Jobs Must Preserve Identity Context

Common risk: `POST /v1/exports` checks export creation permission, after which a background worker runs `SELECT * FROM orders` under a service account and writes all tenants' data into a file. Safe workflows record **job owner, tenant scope, and policy constraints**, execute scoped queries in the worker, and **re-check permissions when downloading results**.

~~~text
POST /v1/exports            -> 202 + Location: /v1/exports/e-7
GET  /v1/exports/e-7        -> metadata visible only to owner/tenant
GET  /v1/exports/e-7/file   -> re-check permissions, issue short-lived URL if needed
~~~

Never stuff raw JWTs into message brokers/job payloads to "carry permissions everywhere." Use verified identity/scope with cleanly designed internal delegation/credentials; restrict worker privileges, set file TTLs, audit downloads, and support revocation if user rights change.

## 10. Testing: Catching Leaks in Both Success and Error Responses

### 10.1. HTTP/Security Contract Matrix

| Case | Request / state | Assertion |
|---|---|---|
| D01 | Customer A GETs order A | **200**, public fields only, no `riskScore/internalNotes` |
| D02 | Customer A GETs order B | Neutral **404**, no B ID/status/tenant |
| D03 | GET non-existent ID | Same public **status/body/type/code/headers** as D02 |
| D04 | GET without bearer token | **401**, proper challenge; never echoes token |
| D05 | Valid token lacking `orders.read` | **403**, no order data |
| D06 | Customer A GETs closed order A | **200** with allowed view; edit attempt may be **409** |
| D07 | Customer B edits closed order A | Neutral **404**, **never 409** disclosing state |
| D08 | `GET /v1/orders` with filter/page | Only A's orders, count/cursor/links share scope |
| D09 | `HEAD`/`If-None-Match` on order B | Leaks no ETag/Last-Modified/size of B |
| D10 | Binding/validation error containing card/token | Problem Details omits rejected value/stack trace |
| D11 | DB/downstream exception with SQL/host | Neutral public 5xx, details only in internal audit |
| D12 | Export/file link created by A, downloaded by B | **404/403** per policy, no signed URL issued |
| D13 | A's access revoked after cache/export created | Unauthorized representation/file no longer served |
| D14 | Entity gains a new internal field | DTO/snapshot contract test catches it, never exposed automatically |

### 10.2. MockMvc Testing Public DTOs and Permissions

Example with **Spring Boot 3.5.x, Spring Security Test, JUnit 5, Mockito**; `Actor`/`ActorFactory` are application types:

~~~java
@WebMvcTest(CustomerOrdersController.class)
@Import({OrderSecurityConfig.class, ApiErrorAdvice.class})
class SafeOrderHttpTest {
    @Autowired MockMvc mvc;
    @MockitoBean CustomerOrderService service;
    @MockitoBean ActorFactory actors;
    @MockitoBean JwtDecoder jwtDecoder; // satisfies resource server config

    @Test
    void successfulResponseExposesOnlyPublicFields() throws Exception {
        UUID id = UUID.fromString(
            "a4912fc2-9a1f-46b5-9c82-25c44dbc0771");
        Actor actor = testActorForTenantA(); // application fixture
        when(actors.fromVerifiedJwt(any(Jwt.class))).thenReturn(actor);
        when(service.getVisible(actor, id)).thenReturn(
            new CustomerOrderView(id, "PAID", 125000, "VND"));

        mvc.perform(get("/v1/orders/{id}", id)
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_orders.read"))))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.status").value("PAID"))
            .andExpect(jsonPath("$.riskScore").doesNotHaveJsonPath())
            .andExpect(jsonPath("$.internalNotes").doesNotHaveJsonPath())
            .andExpect(jsonPath("$.paymentToken").doesNotHaveJsonPath())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")));
    }

    @Test
    void unauthenticatedCallerCannotReadAnOrder() throws Exception {
        mvc.perform(get("/v1/orders/{id}", UUID.randomUUID()))
            .andExpect(status().isUnauthorized());
        verifyNoInteractions(service);
    }
}
~~~

Requires MockMvc, JUnit, Mockito, Spring Security Test, and Hamcrest imports per project. `testActorForTenantA()` is an assumed fixture; tests must supply valid actor data. `mockJwt()`/`jwt()` in MockMvc is a **test authentication post-processor** and does not verify real JWT signatures; Resource Server integrations must also test issuer/audience/expiry across the real security pipeline.

**Do not just mock the service to throw 404** and conclude BOLA is fixed. Write service/repository integration tests with fixtures across **two tenants**, querying with actor A and order B's ID, verifying B's entity is not retrieved, no side effects occur, and no logs leak B's data. For write operations, run DB concurrency tests to verify authorization/versions at write time.

### 10.3. Explicitly Testing "Non-Existent" vs. "Not Visible"

Send two requests with the same principal: one non-existent ID, one ID in another tenant. Assert identical **404 `type/title/code`**, with bodies containing no owner or secret state. Also test `HEAD`, conditional GET, and collections; analyze latency differences in appropriate load tests rather than writing brittle nanosecond assertions. Add rate limiting/auditing for bulk ID probing.

## 11. Exercise: Finding and Fixing Three Leak Paths

A Spring application has this handler:

~~~java
@GetMapping("/v1/orders/{id}")
OrderEntity get(@PathVariable UUID id, Authentication auth) {
    OrderEntity order = repository.findById(id).orElseThrow();
    if (order.getStatus() == PAID) {
        throw new ConflictException("Order paid for " + order.getEmail());
    }
    if (!order.getCustomerId().equals(auth.getName())) {
        throw new ForbiddenException("Owned by " + order.getCustomerId());
    }
    return order;
}
~~~

**Requirements:** (1) identify the leak points, (2) fix the architecture in Java/Spring, (3) propose the response when customer B requests customer A's order, (4) list at least three regression tests.

**Reference answer:** unscoped `findById`, checking `PAID` before authorization, error messages echoing email/owner, and returning `OrderEntity` directly are all dangerous. Obtain actor/tenant from a trusted principal, query by `id + tenant + customer`, return a fixed `CustomerOrderView`; if not found in scope, return a **neutral 404** regardless of whether the order actually exists. Only raise `409` when the caller is authorized to know the order/state. Test 200 omitting `internalNotes/paymentToken`; 404 for cross-tenant ID matching non-existent ID payloads; verify collection counts and no A→B data export; add tests for missing scope/401 and validation errors omitting rejected values.

## 12. Operational Checklist and References

- [ ] Return only **public DTOs/projections**; never serialize entities or let new fields auto-expose.
- [ ] Enforce **object authorization** by tenant/owner/assignment and **field authorization** where required.
- [ ] Scope queries everywhere, including lists/counts/sorts/cursors/exports/async/downloads and search suggestions.
- [ ] Never check state/conflict before visibility and disclose another user's order.
- [ ] 401/403/404/409/412 carry clear semantics and a consistent disclosure policy; neutral 404 when needed.
- [ ] `ProblemDetail` retains public `type/code`, omitting SQL, stack traces, rejected values, secrets, or partner content.
- [ ] Auth filters have proper entry points/denied handlers; `@RestControllerAdvice` does not cover all security errors.
- [ ] Caches/CDNs/ETag/304/HEAD never exceed scope or permission lifetime; apply `no-store` to sensitive data.
- [ ] Logs and audits have separated access; metrics/traces omit tokens/PII; rate limiting and enumeration detection exist.
- [ ] MockMvc and DB integration tests include multi-tenant fixtures, domain errors, DTOs, and metadata.

**References:** [OWASP API Security Top 10 — BOLA/BOPLA](https://owasp.org/API-Security/), [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html), [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html), [RFC 9457 — Problem Details](https://www.rfc-editor.org/rfc/rfc9457), [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110), [Spring Security Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html).

**Conclusion:** A secure API verifies not only **who may call an endpoint**, but also **which resources are visible, which fields may be output, and which errors may be disclosed**. Minimal DTOs, scoped queries, neutral Problem Details, permission-aware caching, and cross-tenant testing reduce data leaks even when HTTP status codes and authentication appear valid.
