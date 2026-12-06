# Managing Multiple Versions Concurrently with Separate Contracts

## 1. Objective and Real-World Scenario

In the **INTEGRATION_API_REST** module, an API that is well-designed in terms of resources, URIs, HTTP methods, status codes, and data contracts still needs to remain **stable for existing integrated applications**. When a product change introduces something old clients cannot understand, **v1 and v2 must run concurrently**, each with its own public contract, rather than modifying the v1 response and hoping every client updates in time.

**Scenario:** a legacy mobile app calls **GET /api/v1/orders/{id}**, expecting an integer **totalAmountVnd** field and status **NEW**. The new version wants to return money as a **total: {amountMinor, currency}** object and use status **PENDING**. Changing v1 directly will break old SDK parsing or miscalculate monetary totals.

After this lesson, you will be able to:

- Distinguish API version, documentation version, deployment version, and resource ETag.
- Manage **two separate OpenAPI contracts**, including schemas, errors, security, and HTTP behavior.
- Choose routing by URI, header, or media type, understanding caching and redirect implications.
- Design separate v1/v2 controllers, DTOs, and mappers in Spring while sharing the domain service.
- Preserve tenant permissions, idempotency, optimistic locking, data integrity, and quotas across versions.
- Execute migrations, deprecation/sunset notices, contract tests, and legacy-client testing.

**The goal is not to fork two codebases forever**, but to separate contract boundaries when needed, measure usage, and retire the old version along an owned roadmap.

## 2. There Are Many Kinds of "Version": Do Not Confuse Them

| Type | Example | Meaning |
| --- | --- | --- |
| **Public API major version** | /api/**v1**/orders | Public contract selected by clients |
| **OpenAPI document version** | info.version: **1.8.2** | Documentation revision of v1 |
| **Server build/release** | build **2026.11.18** | Deployed software artifact |
| **Resource version/ETag** | ETag: **"order-17-r9"** | Validator for conditional GET and If-Match |
| **Database schema version** | migration **V42** | Persistence structure |
| **Event schema version** | OrderCreated.v2 | Separate message/event contract |

A single deployment can serve **both v1 and v2**; a DB migration does not automatically force bumping the public API version. Likewise, never use an ETag in place of a v2 API identifier: **ETags describe representation state**, not which request/response schema a client expects.

**When is a new version truly needed?** When a change to fields, enums, defaults, errors, auth, pagination, URI/methods, or request completion timing cannot be safely absorbed by existing clients. Additive changes can stay in v1 once compatibility is proven—do not spin up v2 for every minor edit.

## 3. Where Must "Separate Contracts" Be Independent?

Each version must be specified and verified as a standalone interface product:

- **URIs, methods, requestBody, responses, status codes, and headers** for that specific version.
- **Objects/arrays/enums/required/null/defaults**, pagination, and error contracts.
- **Authorization scopes, tenant policies, rate limits**, caching, and idempotency behavior.
- **Request/response examples**, supported SDKs, changelogs, and independent test suites.
- **Support window**, migration guide, and sunset criteria.

An **illustrative** layout for docs and CI:

~~~text
contracts/
  orders-v1/openapi.yaml
  orders-v1/contract-tests/
  orders-v2/openapi.yaml
  orders-v2/contract-tests/
~~~

The v1 contract can still receive bug fixes or new optional fields if they do not break clients. However, changes to **shared schemas** must be reviewed against both contracts: renaming a field in a shared DTO must never silently turn v1 output into v2.

**Anti-pattern:** reusing one `OrderResponse` class across all controllers; when the v2 team changes the money field and enum, `/api/v1` also emits the new shape. The solution is **separate DTOs/mappers at the HTTP boundary**; domain and DB layers can still be shared.

## 4. Same Order, Two Representations

An order with ID **11111111-1111-4111-8111-111111111111**, total **150,000 VND**, is pending processing.

### 4.1. v1 Contract

~~~http
GET /api/v1/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "NEW",
  "totalAmountVnd": 150000
}
~~~

v1 only recognizes statuses **NEW/PAID/CANCELLED** and integer totals denominated in **VND**.

### 4.2. v2 Contract

~~~http
GET /api/v2/orders/11111111-1111-4111-8111-111111111111 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "11111111-1111-4111-8111-111111111111",
  "status": "PENDING",
  "total": {
    "amountMinor": 150000,
    "currency": "VND"
  }
}
~~~

Both responses can originate from **the same Order aggregate in the database**, rather than two separate copies just because the URL prefixes differ.

**Compatibility boundary:** if v2 later allows USD while v1 only understands VND, never emit USD amounts under `totalAmountVnd` or alter status meanings implicitly. Enforce a **capability gate/compatibility policy** while v1 remains supported, or complete migration before introducing data that v1 cannot faithfully represent.

### 4.3. Write Operations

Suppose v2 requires **shippingMethod** on order creation POST requests, while v1 lacks that field. As long as v1 stays supported, the domain must preserve v1 semantics (e.g., defaulting to **STANDARD** if business rules allow), **never reusing the v2 DTO to reject v1 requests missing the new field**. Every write operation must likewise maintain independent schemas and validation.

## 5. Two Separate OpenAPI 3.1 Specs

### 5.1. GET v1 Contract

~~~yaml
openapi: 3.1.0
info:
  title: Orders API v1
  version: 1.8.2
paths:
  /api/v1/orders/{orderId}:
    get:
      operationId: getOrderV1
      summary: Read order under v1 contract
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Authorized v1 representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderV1'
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '404':
          description: Order not found within authorized scope
components:
  schemas:
    OrderV1:
      type: object
      required: [id, status, totalAmountVnd]
      additionalProperties: false
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [NEW, PAID, CANCELLED]
        totalAmountVnd:
          type: integer
          minimum: 0
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

### 5.2. GET v2 Contract

~~~yaml
openapi: 3.1.0
info:
  title: Orders API v2
  version: 2.1.0
paths:
  /api/v2/orders/{orderId}:
    get:
      operationId: getOrderV2
      summary: Read order under v2 contract
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Authorized v2 representation
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderV2'
        '401':
          description: Unauthenticated
        '403':
          description: Forbidden
        '404':
          description: Order not found within authorized scope
components:
  schemas:
    Money:
      type: object
      required: [amountMinor, currency]
      additionalProperties: false
      properties:
        amountMinor:
          type: integer
          minimum: 0
        currency:
          type: string
          enum: [VND]
    OrderV2:
      type: object
      required: [id, status, total]
      additionalProperties: false
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
          enum: [PENDING, PAID, CANCELLED]
        total:
          $ref: '#/components/schemas/Money'
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
~~~

**Read accurately:** **openapi: 3.1.0** is the specification version; **info.version: 1.8.2/2.1.0** is the document/product version; **/api/v1** and **/api/v2** are the major versions in the public URI.

These two OpenAPI specs illustrate only the GET operation; production systems must declare POST/PUT/PATCH/DELETE, **RFC 9457** error schemas, headers, scopes, caching, pagination, and examples per contract. When deprecating v1, set **deprecated: true** on the affected operations; that flag does not disable routes automatically.

## 6. Compatibility Change Matrix

| Change | Breaking risk? | Recommendation |
| --- | --- | --- |
| Add optional request field, preserve old defaults | Usually low | Can stay in v1 after testing |
| Add required request field | High | New contract or explicit migration |
| Rename/retype response field | High | Split into v2 |
| Add response field | Usually low, though strict clients may fail | Test real SDKs |
| Add response enum value | Yes, closed-enum SDKs break easily | Contract review/feature gate |
| Optional → required | High | Do not apply silently to v1 |
| Non-null → nullable response field | High | Evaluate clients/SDKs |
| Integer money → Money object | High | Separate DTOs and contracts |
| Page/size → cursor | High for old clients | Separate endpoint/version |
| Synchronous 200 → async 202 | Yes, changes completion timing | New contract |
| Change status or error type | Yes, client retry/error handling may break | Contract tests |
| Add mandatory auth scope | Yes, may cause 403 for existing clients | Credential/permission migration |

**Breaking depends on consumer behavior**, not merely whether JSON "added a field." If an old client deserializes into a closed enum, adding a new status can crash it even if a new schema validator accepts the payload.

**Security patches must still reach v1** while v1 remains supported. Stability never means keeping an IDOR or rate-limit flaw unfixed just because it was "old behavior."

## 7. Version Routing: URL, Header, or Media Type?

| Option | Example | Advantages | Operational needs |
| --- | --- | --- | --- |
| **URI path** | /api/**v2**/orders | Easy debugging; clear cache/log separation | Clients/links must change URI |
| **Custom header** | X-Api-Version: 2 | URI stays unchanged | Cache keys, gateways, SDKs |
| **Media type** | Accept: application/vnd.example.orders.v2+json | Ties version to representation | Vary: Accept, 406/415, tooling |
| **Hostname** | v2.api.example.test | Isolates infra/certs/policies | DNS, TLS, client config |

The lesson examples choose **URI path** for clarity in testing and documentation. When placing versions in **Accept**, responses must be cached/routed by **Accept** (e.g., **Vary: Accept**); with custom headers, cache keys must include that selection header. Never share cached bodies between v1 and v2 or leak personal data across versions.

**Never silently fall back** `/api/v3` requests to v2: clients must know exactly which contract they receive. Likewise, never use 307/308 to **auto-redirect v1 POST/PUT** to v2 once payload schemas diverge: redirects preserve method and body bytes, yet **cannot translate JSON semantics**. With content negotiation, **406 Not Acceptable** and **415 Unsupported Media Type** apply only when media type negotiation semantics match—not as generic codes for every version error.

## 8. Architecture: Contract-Specific Adapters, Shared Domain

~~~mermaid
flowchart TD
    C1[Client v1] --> V1[Controller/DTO v1]
    C2[Client v2] --> V2[Controller/DTO v2]
    V1 --> S[Shared domain service]
    V2 --> S
    S --> AUTH[Authorization + business rules]
    AUTH --> DB[(Canonical Order DB)]
~~~

**Keep separate:** request/response DTOs, schema validation, enum mappings, differing defaults, and error representations at the HTTP boundary.

**Share:** domain models, business invariants, transactions, substantive data authorization, storage, auditing, and outbox. If each version requires an independent deployment lifecycle, a gateway can route to separate deployments; even then, both servers must uphold consistent transactions and data contracts.

**Do not equate** "separate contracts" with "separate databases." If v1 and v2 manage the same Order, keeping two independent sources of truth creates reconciliation failures and double-processing bugs.

## 9. Java/Spring Boot: Versioned DTOs and Controllers

Java 17+, Spring Boot 3 example. **OrderAggregate** and **OrderQueryService** represent application abstractions, with imports/security/exception handlers omitted. The two controllers may live in **separate Java files**.

### 9.1. DTOs and Mappers

~~~java
public enum OrderStatus { PENDING, PAID, CANCELLED }

public record OrderV1Dto(
        UUID id, String status, long totalAmountVnd) {}

public record MoneyV2Dto(long amountMinor, String currency) {}

public record OrderV2Dto(
        UUID id, String status, MoneyV2Dto total) {}

public final class OrderContractMappers {
    private OrderContractMappers() {}

    public static OrderV1Dto toV1(OrderAggregate order) {
        // V1 only expresses VND. This invariant is enforced by the domain.
        if (!"VND".equals(order.currency())) {
            throw new IllegalStateException(
                "Cannot represent order with v1 contract");
        }
        String oldStatus = switch (order.status()) {
            case PENDING -> "NEW";
            case PAID -> "PAID";
            case CANCELLED -> "CANCELLED";
        };
        return new OrderV1Dto(
                order.id(), oldStatus, order.totalAmountMinor());
    }

    public static OrderV2Dto toV2(OrderAggregate order) {
        return new OrderV2Dto(
                order.id(), order.status().name(),
                new MoneyV2Dto(
                    order.totalAmountMinor(), order.currency()));
    }
}
~~~

**Do not use IllegalStateException as a production policy:** the snippet merely surfaces the assumption. While v1 remains live, **gate** incompatible data or implement a designed handling rule—never silently emit USD amounts as `totalAmountVnd`.

### 9.2. Two Controllers Calling One Domain Service

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderV1Controller {
    private final OrderQueryService orders;

    public OrderV1Controller(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderV1Dto> get(
            @PathVariable UUID id, Authentication principal) {

        OrderAggregate domain = orders.requireReadable(id, principal);
        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(OrderContractMappers.toV1(domain));
    }
}

@RestController
@RequestMapping("/api/v2/orders")
public class OrderV2Controller {
    private final OrderQueryService orders;

    public OrderV2Controller(OrderQueryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    public ResponseEntity<OrderV2Dto> get(
            @PathVariable UUID id, Authentication principal) {

        OrderAggregate domain = orders.requireReadable(id, principal);
        return ResponseEntity.ok()
            .header(HttpHeaders.CACHE_CONTROL, "private, no-store")
            .body(OrderContractMappers.toV2(domain));
    }
}
~~~

**requireReadable** must verify principal, tenant, membership, and Order permissions before returning data. Both v1 and v2 must enforce identical substantive authorization rules; differing representations **do not** excuse skipping checks in v1.

If v1 uses custom error code **ORDER_NOT_FOUND** while v2 uses **RFC 9457 Problem Details**, two HTTP error mappers can translate the same domain exception. Status codes 401, 403, 404, 409, and 412 must still retain exact semantics.

## 10. When Both Versions Write Data

Separating contracts only protects JSON shape. When mutating the same database, you must also protect **business intent and atomicity**.

### 10.1. Defaults That Do Not Break Legacy Clients

v2 POST requires **shippingMethod**; v1 does not. If the v1 contract implies **STANDARD**, the v1 adapter supplies that default to the domain service. Do not turn v1 into `400 "missing shippingMethod"` by reusing the v2 DTO.

### 10.2. Cross-Version Idempotency-Key

POST is not idempotent by default. A client might time out and retry through a different SDK:

- Scope keys by **tenant/account, operation, contract version, fingerprint, key, and TTL**; never return raw cached v2 JSON to v1 just because keys match.
- If the same intent is retried **across both versions**, use a shared **business operation ID/unique constraint** to prevent creating duplicate orders or double payments.
- When an outcome is unknown after timeout, allow querying the resource/operation instead of blindly recreating it.

### 10.3. Concurrency and Events

If v1 and v2 both PUT/PATCH an Order, ETags may differ per representation, yet **If-Match must map safely onto a shared revision**. The data layer needs optimistic locking/versioning inside the transaction to prevent lost updates. One mutation should produce **one outbox event**, not two events just because two HTTP adapters exist. Event schema versioning is its own separate contract.

## 11. Security, Quotas, and Caching Across Versions

| Risk | Control |
| --- | --- |
| V1 authentication bypass | Security filters/gateway rules cover both v1 and v2 |
| BOLA/IDOR | Domain queries verify tenant/owner/role; never trust client-supplied tenantId |
| Loose scopes on v1 | Update security policies across every supported version |
| Mass assignment | Separate request DTOs; never bind directly to entities or server-managed fields |
| Quota bypass | Enforce aggregate rate limits per tenant/account, not solely per URL prefix |
| Mixed cached representations | Cache keys include URI/version/variant and authorization when caching is allowed |
| Sensitive data | Appropriate private/no-store headers; never log tokens or PII |
| CORS/WAF/CSRF | Do not protect v2 while leaving legacy routes exposed |
| Permission changes between requests | Re-verify current permissions rather than trusting stale ETags or caches |

In the private order example, both controllers set **Cache-Control: private, no-store**. When versions reside in **Accept** or custom headers, cache keys/`Vary` must separate variants; shared caches must never leak another user's v1/v2 response.

**As long as v1 stays live, v1 must receive security fixes.** An upcoming sunset is never an excuse to ignore IDOR, SQL injection, or rate limiting.

## 12. Data Migration: Expand–Migrate–Contract

When migrating the DB from **total_amount_vnd** to **amount_minor + currency**, do not drop the old column in the v2 launch release while v1 or background jobs still depend on it.

1. **Expand:** add the new schema while keeping legacy read/write paths functional.
2. **Backfill:** migrate historical data; verify precision, record counts, and edge cases.
3. **Adapt:** switch the domain to the canonical model; v1/v2 mappers read from the unified source. If dual-write is needed, protect consistency and update ordering.
4. **Cutover:** enable new reads/writes via canary, monitor discrepancies, and verify rollback.
5. **Contract:** drop old structures only once zero consumers or jobs remain dependent.

~~~mermaid
flowchart LR
    V1[Adapter v1] --> D[Domain service]
    V2[Adapter v2] --> D
    D --> DB[(Expanded DB schema)]
    DB --> B[Backfill + verification]
~~~

**Rolling back v2 code does not roll back v2 data.** If v2 created orders with currencies or statuses that v1 cannot represent, use capability gates during transition or a safe forward-only strategy. Never turn a new currency into VND by relabeling it.

## 13. Release, Deprecation, and Sunset

| Stage | Activities | Gate criteria |
| --- | --- | --- |
| **Review** | Finalize OpenAPI v1/v2, compatibility diff, migration guide | Consumer/provider reviews pass |
| **Dual-run** | Run v1/v2 concurrently | v1 regression + v2 contract tests pass |
| **Pilot** | Selected clients/tenants opt into v2 | Latency, errors, and data accuracy verified |
| **Rollout** | Expand v2 opt-in | Metrics, rollback, and capability gates ready |
| **Deprecation** | Publish schedule, SDK support, and migration resources | Remaining v1 consumers identified |
| **Sunset** | Retire support per public decision | Critical consumers migrated/addressed |

You can **shadow GET** requests to compare outputs in isolation, while controlling PII and quotas. **Never shadow POST/PUT/PATCH/DELETE as live commands**: doing so can trigger duplicate transactions. Canaries must never rewrite client URLs/methods if clients have not adopted the v2 contract.

### 13.1. HTTP Lifecycle Headers

Example v1 response with **illustrative** timestamps:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Deprecation: @1798761600
Sunset: Fri, 31 Dec 2027 23:59:59 GMT
Link: <https://docs.example.test/migrate/orders-v2>; rel="deprecation"
Cache-Control: private, no-store

{"id":"11111111-1111-4111-8111-111111111111","status":"NEW","totalAmountVnd":150000}
~~~

- **RFC 9745** defines the **Deprecation** HTTP response header field (Structured Fields Date).
- **RFC 8594** defines the **Sunset** HTTP header field.
- **Link rel=deprecation** points to migration documentation when supported.
- Headers do not automatically turn off routes. **deprecated: true** in OpenAPI is likewise only metadata.
- After sunset, **410 Gone** may be returned if semantically appropriate; not every URL is required to return 410. **426 Upgrade Required** is not a standard code for forcing JSON API clients onto v2.

Publish changelogs, field/enum mappings, approved end-of-support dates, SDK upgrade docs, and support channels. Base sunset decisions on **traffic by version and consumer group**, not average request volume alone; monthly jobs may still depend on v1.

## 14. v1/v2 Testing Matrix

| ID | Scenario | Expectation |
| --- | --- | --- |
| V01 | GET same order across both versions | Same domain record, both schemas accurate |
| V02 | v1 SDK reads response from new server | Zero enum/deserializer errors |
| V03 | Domain PENDING | v1 NEW, v2 PENDING |
| V04 | v1 leaks v2 `total` field | Contract test catches it |
| V05 | v2 omits `currency` | Contract test catches it |
| V06 | Client calls `/api/v3` | No silent fallback |
| V07 | v2 POST adds required field | Legacy v1 POST still succeeds per old semantics |
| V08 | Tenant A reads order B on v1 and v2 | Both return 403/404; no data leak |
| V09 | Invalid token on v1 | 401; legacy route does not bypass auth |
| V10 | Alternate v1/v2 to exceed quota | Blocked by aggregate quota |
| V11 | Cache holds both v1 and v2 | Never mixes bodies or principals |
| V12 | Retry POST for same business operation | Zero duplicate side effects |
| V13 | Concurrent PUTs across two versions | Shared optimistic locking, no lost updates |
| V14 | v2 adds another currency | Gate protects v1 expressiveness |
| V15 | OpenAPI lint & JSON schema validation | Both specs valid, no broken `$ref`s |
| V16 | Money backfill | Zero precision or record loss |
| V17 | v2 canary rollback | Produces no unreadable v1 data |
| V18 | Deprecation/Sunset | Headers/links and lifecycle policy accurate |

**Provider contract tests** validate live responses against **each version's** OpenAPI spec. **Consumer-driven tests** run against critical SDKs/clients; passing v2 tests never proves v1 compatibility. The v1 regression suite must run on **every release while v1 stays live**.

### 14.1. Spring MockMvc Example

~~~java
@Test
void contractsStayIndependent() throws Exception {
    UUID id = UUID.fromString(
        "11111111-1111-4111-8111-111111111111");

    mvc.perform(get("/api/v1/orders/{id}", id)
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.status").value("NEW"))
        .andExpect(jsonPath("$.totalAmountVnd").value(150000))
        .andExpect(jsonPath("$.total").doesNotExist());

    mvc.perform(get("/api/v2/orders/{id}", id)
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.status").value("PENDING"))
        .andExpect(jsonPath("$.total.currency").value("VND"))
        .andExpect(jsonPath("$.total.amountMinor").value(150000));
}
~~~

This example requires fixtures and security test setup. Add real DB integration tests for transactions and authorization—do not treat service mocks as proof against lost updates or IDOR.

## 15. Exercise: Task API v1 → v2

**Context:** v1 exposes GET/POST **/api/v1/tasks**, returning **dueDate** (YYYY-MM-DD), enum **TODO/DONE**, and optional **assigneeId**. v2 changes to ISO 8601 timezone-aware **dueAt**, enum **OPEN/IN_PROGRESS/COMPLETED**, and an **assignees** array. v1 mobile apps cannot upgrade immediately.

### 15.1. Tasks (100 Points)

1. **Contract – 30 points:** author separate v1 and v2 OpenAPI 3.1 specs; document breaking differences, null/required rules, enums, and HTTP errors.
2. **Spring – 25 points:** design separate DTOs/mappers/controllers, a shared domain service, and a policy for multi-assignee/timezone tasks that v1 cannot express.
3. **Security/rollout – 20 points:** enforce tenant, quota, cache, idempotency, and cross-version concurrency controls; plan canary/deprecation schedules.
4. **Testing – 25 points:** write at least eight tests covering v1 regression, v2 schema, enum/timezone, multi-assignee, cross-tenant, concurrent updates, old SDK, and rollback.

### 15.2. Reference Approach

v1 keeps `dueDate`/`TODO`/`DONE`/`assigneeId`. v2 uses `dueAt`, new statuses, and an `assignees` list. The domain can store timezone instants and an assignee list, yet the v1 mapper may convert only when **no meaning is lost**. If v1 only represents a single assignee, gate multi-assignee capabilities during the overlap window or follow an approved migration—**never silently drop remaining assignees**. Both controllers must share tenant permissions and proper optimistic locking, and every build must run regression suites for both specs.

A passing solution must explicitly identify **which fields cannot convert safely**, rather than merely renaming URI prefixes.

## 16. Summary Checklist

- [ ] Distinguished API version, OpenAPI doc version, server release, and ETag.
- [ ] Each version has its own schema, error, security, and test definitions.
- [ ] Clear routing; no silent fallbacks or redirects misrouting payloads.
- [ ] Separate DTOs/mappers at the HTTP boundary; controlled shared domain logic.
- [ ] Preserved semantic compatibility for currency, enums, timezones, and required fields.
- [ ] Authn/authz/tenant, quotas, caching, idempotency, and concurrency enforced across versions.
- [ ] DB follows expand–migrate–contract with rollback and capability gates.
- [ ] Canary, observability, migration guide, and verified deprecation/sunset schedule exist.
- [ ] Never retire v1 while critical consumers have not migrated.

**Remember:** multiple API versions **do not mean multiple data sources of truth**. Maintain **independent public contracts**, share domain/policies appropriately, and manage every version as a product with clear testing, security, and lifecycle ownership.

### References

- **OpenAPI Specification 3.1:** paths, schema, security, deprecated.
- **JSON Schema Draft 2020-12:** type, object, enum, null, and required.
- **RFC 9110 – HTTP Semantics:** content negotiation, status codes, validators, and redirects.
- **RFC 9111 – HTTP Caching:** Vary, Authorization, and cache keys.
- **RFC 9457 – Problem Details for HTTP APIs:** structured HTTP error responses.
- **RFC 9745 – Deprecation HTTP Response Header Field** and **RFC 8594 – Sunset HTTP Header Field**.
- **Spring Framework / Spring Boot:** versioned controllers, security, and testing.
