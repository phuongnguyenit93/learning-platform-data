# Compatible Changes in Structure, Semantics, and Behavior

## 1. Why Can "Not Changing the JSON Schema" Still Break Clients?

A REST API already has multiple consumers: a website, un-updated mobile apps, partner SDKs, and batch systems. The backend team changes `GET /orders` from sorting **newest first** to **oldest first**; the URL, HTTP status, and JSON schema remain identical, yet a dashboard that takes the first element to display the latest order suddenly returns wrong results.

In another change, the backend team adds the value `AWAITING_PAYMENT` to the `status` enum. In JSON, the field is still a string; however, a mobile app using an exhaustive switch over the old values can crash. API compatibility is not just about whether the OpenAPI file still parses.

**API evolution** is the ability to change an API that already has active users while maintaining **the necessary commitments to existing consumers**, or proactively planning a transition when compatibility is not possible. This lesson analyzes three dimensions:

1. **Structure:** URI, method, headers, fields, types, required/optional, schema, and media types.
2. **Semantics:** the meaning of data, states, units, resource relationships, and operation effects.
3. **Behavior:** actual status codes, sorting, pagination, errors, caching, response timing, permissions, and retries.

This lesson belongs to the **API Evolution** chapter in the **INTEGRATION_API_REST** module, situated in the context of resource/URI design, HTTP methods/status codes, OpenAPI, caching, idempotency, authentication/authorization, and REST API testing with Java/Spring.

### Objectives

After this lesson, you will be able to evaluate changes across all three dimensions, distinguish compatibility with **old clients** from the ability of **old servers to understand new clients**, classify the risk of a change, create an expand–migrate–contract plan, write consumer-based regression tests, and choose when a new API version is needed.

## 2. Compatible with Whom and in Which Direction?

"Compatible" must be tied to **the consumer and deployment direction**:

- **Old client → new server:** do existing applications still work properly when the backend upgrades?
- **New client → old server:** during multi-region deployments or offline mobile usage, can a new client hit an old server?
- **Old SDK → new response:** will a strict parser accept the new field/enum?
- **New SDK → old response:** does the new client handle the new field being absent?

| Change | With old client | With old server |
|---|---|---|
| Add optional request parameter, default unchanged | Usually fine | May reject the new parameter |
| Add optional response field | Depends on strict parser | New client must tolerate absent field |
| Require a new request field | **Breaking** | New client might also send unknown field |
| Remove previously present response field | Potentially **breaking** | Must have fallback if client supports both |
| Change meaning of money, status, or default sort | **Breaking in domain/behavior** | Same JSON may be interpreted differently |

This lesson prioritizes protecting **running consumers** as the server evolves; mixed deployment scenarios must consider both directions.

## 3. How to Classify Changes Before Merging

For each PR, record **what was previously promised to clients**, then compare the change across three axes:

| Axis | Evidence |
|---|---|
| Structure | Published OpenAPI, path/method, schema, headers |
| Semantics | Domain definitions, currency units, states, business examples |
| Behavior | Status, sort/filter, cache, permissions, retry, performance expectations |
| Consumer | SDK/versions in use, consumer tests, telemetry |

The conclusion should be **compatible**, **risky requiring consumer tests**, or **breaking requiring migration**. Consider both old client → new server and new client → old server during multi-version rollouts. OpenAPI diff tools do not automatically detect unit changes or default sort changes.

## 4. Request Structure: Adding Is Not Always Safe

Old request:

```http
POST /orders HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-4b81

{"customerId":"c-12","items":[{"sku":"SKU-7","quantity":2}]}
```

The server wants to add `deliveryNote`. The lowest-risk approach is an **optional field**, and when omitted the server continues to process **identically to before**.

| Change | Old client → new server |
|---|---|
| Optional field/query, default unchanged | Usually compatible |
| New request field **required** | **Breaking**: old client does not send it |
| `quantity` integer changed to string | **Breaking**: old payload has different type |
| Tighten `size` from 100 down to 20 | **Breaking** for previously valid requests |
| Remove old media type | **Breaking** for clients still using it |
| Require `If-Match` previously absent | **Breaking**, requires migration |
| Accept additional values, old meaning unchanged | Usually compatible |

In OpenAPI 3.1, `required` enforces **presence**, not non-empty content. Java `@NotNull`, constructors, Jackson unknown-property policies, or request mappers can inadvertently tighten the contract even if the YAML only adds an optional field.

**Reverse direction:** a new client sending `deliveryNote` to an **old server** can be rejected if `additionalProperties: false` is set or the runtime blocks unknown properties. Do not enable a feature flag to send the new field before the entire server fleet supports it, unless version/feature negotiation is in place.

## 5. Response Structure and Risks of Old Parsers

Old response:

```http
HTTP/1.1 201 Created
Location: /orders/o-91
Content-Type: application/json

{"id":"o-91","status":"PENDING","totalMinor":850000,"currency":"VND"}
```

Add optional `estimatedDeliveryAt`:

```json
{"id":"o-91","status":"PENDING","totalMinor":850000,
 "currency":"VND","estimatedDeliveryAt":"2026-11-21T10:00:00Z"}
```

Adding a field can be **safe for clients that ignore unknown fields**, but strict parsers/closed schemas may fail; the new client must tolerate the field being **absent** when calling an old server or for orders without an ETA.

| Change | Risk |
|---|---|
| Add optional response property | Usually low, needs strict-consumer test |
| Remove old property; change non-null to nullable | High |
| Change number/string, object/array, or media type | High |
| Add response enum value | Can break exhaustive switch |
| Large payload growth | Memory/latency risk even when schema remains valid |

A tolerant reader is useful for **unknown fields**, but must not silently ignore domain values that carry different meanings regarding money, permissions, or workflow.

## 6. Adding a Response Enum Value Can Be Breaking

Old OpenAPI:

```yaml
status:
  type: string
  enum: [PENDING, PAID, CANCELLED]
```

A Java client might deserialize this into:

```java
enum OrderStatus { PENDING, PAID, CANCELLED }
```

When the server returns `PAYMENT_REVIEW`, the old SDK may fail to parse even though the JSON is still a string. If clients cannot be upgraded immediately:

- Keep the v1 enum and add a separate descriptive field when appropriate.
- Prepare clients with a safe **unknown state**, tested against the new response.
- For genuinely different state machines, publish a new representation/version and migrate.
- Measure adoption before enabling the new value for all clients.

**Do not coerce unknown into PAID/CANCELLED**: doing so can cause wrong financial decisions. An appropriate fallback is reporting an unsupported status or locking sensitive actions.

## 7. Semantics: Same Field, Same Type, Different Intent

```json
{"totalMinor":850000,"currency":"VND"}
```

Changing the interpretation of `totalMinor` from **pre-discount subtotal** to **final total after discount** is breaking even though it remains an integer. Some dangerous semantic changes include:

- **Units:** dong → thousands of dong, seconds → milliseconds.
- **Time:** UTC → local time while keeping the timestamp format.
- **Money:** before tax → tax-inclusive, list price → after promotions.
- **Status:** `PAID` from funds captured → funds only authorized/held.
- **Resource:** `customerId` from order placer → recipient.
- **Operation:** request cancellation → immediate cancellation; GET all orders → only open orders.

How to evolve: add a new field with an accurate name, such as `subtotalMinor`/`grandTotalMinor`, define the calculation and timing, and preserve the old meaning during migration. If both meanings cannot coexist simultaneously, consider a new version/resource. **Do not reuse an old name for a new concept just because the type happens to be the same.**

## 8. Behavior: Response Is Still Valid, Yet Client Misbehaves

| Runtime change | Why it can be breaking |
|---|---|
| `201 + Location` changed to `200` | Client does not receive URI, different branch logic |
| `204` changed to `200` with body | SDK/tests depend on status/body |
| Change default sort | "Newest order" might become oldest order |
| Offset/page changed to cursor without notice | Client loses ability to paginate |
| Change default result set | Consumers mistakenly assume resources disappeared |
| `404` changed to `403` | Changes UX and may leak resource existence |
| Cache `private` changed to `public` | Risk of cross-tenant data leakage |
| Change retry/idempotency retention or quota | Duplicate side effects, new 429/timeouts |

A change that satisfies a product requirement can still be **breaking for old consumers**. Publish stable rules (sort, filter, status, retention) and distinguish details that were **never committed**.

## 9. Do Not Overlook Implicit Assumptions

A `GET /orders?status=PAID&page=0&size=20` has three facets: the query schema, **the meaning of `PAID`**, and **the pagination/result ordering within the current tenant**. A schema validator only checks the first part.

| Evidence | What to protect |
|---|---|
| OpenAPI/schema tests | Path/method/parameters, request/response shape |
| Domain scenarios | Currency meaning, timestamps, states |
| HTTP/behavior tests | Status, ordering, pagination, retry/cache |
| Security/consumer tests | Tenant isolation, old SDKs, how clients consume data |

Explicitly document defaults, limits, and what is permitted to change. Do not infer that "same JSON schema" means the same business outcome.

## 10. Example of a Controlled Compatible Change

### Requirement

The product team needs to add `deliveryNote` to the order creation request and `estimatedDeliveryAt` to the response. Old clients must continue working, without needing a new version yet.

Abbreviated OpenAPI 3.1:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.1.0
paths:
  /orders:
    post:
      operationId: createOrder
      summary: Create order
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          schema: {type: string, minLength: 8}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateOrder'
      responses:
        '201':
          description: Created
          headers:
            Location:
              required: true
              schema: {type: string}
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
components:
  schemas:
    CreateOrder:
      type: object
      required: [customerId, items]
      properties:
        customerId: {type: string, minLength: 1}
        deliveryNote:
          type: string
          maxLength: 500
          description: Optional; omitted preserves previous behavior
        items:
          type: array
          minItems: 1
          items:
            $ref: '#/components/schemas/OrderLine'
    OrderLine:
      type: object
      required: [sku, quantity]
      properties:
        sku: {type: string}
        quantity: {type: integer, minimum: 1}
    Order:
      type: object
      required: [id, status, totalMinor, currency]
      properties:
        id: {type: string}
        status:
          type: string
          enum: [PENDING, PAID, CANCELLED]
        totalMinor: {type: integer, format: int64}
        currency: {type: string}
        estimatedDeliveryAt:
          type: string
          format: date-time
          description: Optional; may be absent when no estimate exists
```

**Note:** this excerpt focuses only on schema evolution and omits full `securitySchemes`/401/403/409 responses and other operations. A real system must preserve existing security and error response contracts; do not treat omitting them from the example as permission to remove them from the API.

### Conditions for "Compatible" to Hold

- Old requests **without `deliveryNote`** are still accepted by the server.
- Default behavior when the field is absent matches prior behavior; it does **not** automatically add fees or send new notifications.
- The new response does not drop old required fields and does not change the meaning of `totalMinor`.
- `estimatedDeliveryAt` is optional; new clients handle an absent field, while old clients ignore unknown fields or have been verified.
- `201` and `Location` remain unchanged; tenant permissions, idempotency, and existing errors are not broken.
- Deployments may run multiple server versions briefly: new clients only send the new field after all destinations support it or via negotiation.

## 11. Spring Boot: Changing DTOs While Keeping Old Clients Working

The example uses Java records with Bean Validation and a Spring MVC controller. Service types are illustrative, not a standalone runnable application.

```java
import java.net.URI;
import java.time.OffsetDateTime;
import java.util.List;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import com.fasterxml.jackson.annotation.JsonInclude;

record OrderLineRequest(
    @NotBlank String sku,
    @Min(1) int quantity
) {}

record CreateOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> items,
    @Size(max = 500) String deliveryNote // optional
) {}

@JsonInclude(JsonInclude.Include.NON_NULL)
record OrderView(
    String id,
    String status,
    long totalMinor,
    String currency,
    OffsetDateTime estimatedDeliveryAt // optional
) {}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<OrderView> create(
            @Valid @RequestBody CreateOrderRequest request,
            @RequestHeader("Idempotency-Key") String key,
            Authentication identity) {

        OrderView saved = service.createAuthorizedIdempotently(
                identity, key, request);

        return ResponseEntity.created(
                URI.create("/orders/" + saved.id())
        ).body(saved);
    }
}
```

### Points to Check During Code Review

- `deliveryNote` has neither `@NotNull` nor `@NotBlank`, so old requests missing the field deserialize to null and are not required to provide it.
- `@Size(max=500)` constrains length when a value is supplied; the server must still guard against disallowed characters/content per domain rules.
- `@JsonInclude(NON_NULL)` ensures a null ETA can be omitted from JSON. OpenAPI describes ETA as optional, **not guaranteed to always be present**.
- `@Valid`/`@NotEmpty` preserve existing constraints; when upgrading libraries or mappers, actually test constraint enforcement.
- `service.createAuthorizedIdempotently` must enforce permission to create an order for `customerId` within the identity's tenant and prevent duplicates by key; controller annotations **do not enforce this logic automatically**.
- `201 Created` and `Location` match the previous contract.

**Do not expose JPA entities directly** where adding a DB column unintentionally alters the JSON. DTOs decouple the public schema from database migrations, though mappers and serialization still require contract tests.

## 12. Security Is Also a Compatibility Contract

An API tightening its requirement from any bearer token to the `orders:write` scope can cause old clients to receive `403`. Converting a public endpoint to authenticated is also breaking. Changing between `401/403/404` impacts error handling; sometimes `404` is intentionally used to conceal resource existence.

**Prioritize fixing security vulnerabilities—do not preserve improper access just for compatibility.** However, measure the impact, guide consumers through upgrading, and test after the fix.

Mandatory requirements:

- Authentication and **resource/tenant authorization** on both old and new API paths; job IDs/URIs do not replace authorization.
- When changing schemas, do not inadvertently expose JPA fields, PII, tokens, SQL errors, or another tenant's data.
- Per-user responses must never be shared by CDNs or shared caches; changing `private` to `public` can cause severe leaks.
- Test old tokens, missing scopes, revoked permissions, and A/B cross-tenant isolation; do not rely solely on OpenAPI security annotations.

CORS does not replace authorization; a proper security fix still needs release notes and migration guidance when it affects clients.

## 13. Preserve HTTP Semantics and Observable Behavior

- **Status/headers:** `201 + Location` when creating a resource, `202` when only accepted for processing, `204` with no body. Changing these can break SDKs/UX.
- **Pagination:** do not silently change offset to cursor, default sort, or filters; preserve the old mechanism during migration.
- **Caching:** changing TTL, ETag, `Vary`, or `private/public` affects freshness and security even if JSON stays the same.
- **Retry/idempotency:** do not turn an idempotent state-setting PUT into an additive command, and do not alter key retention windows or error statuses without notice.
- **Errors:** `409/412/422` and `Retry-After` are control signals; changing codes can cause clients to act incorrectly.

Not every behavior must be frozen forever. Aspects the contract **does not promise** (for example, exact per-request latency) may change; define the boundary before modifying anything.

## 14. When Is a New API Version Needed?

**Not every additive change requires `/v2`.** However, a change that breaks committed structure, meaning, or behavior requires an explicit migration.

| Evolution approach | When appropriate | Trade-offs |
|---|---|---|
| In-place extension | Optional fields, old defaults preserved | Test old SDKs and mixed rollouts |
| URI version: `/v2/orders` | Major changes needing parallel run | Two routes and security policies |
| Media type/profile version | Multiple representations of one resource | `Accept`, `Vary`, SDK/negotiation |
| Contract-defined header version | Gateway/SDK support available | Complex cache keys and tooling |
| New resource/endpoint | Truly distinct domain concept | Avoids changing old resource meaning |

`info.version` in an OpenAPI document is only metadata; it **does not automatically create routes or version negotiation**. A silent change to monetary values or enums can be breaking even if the version string and schema remain unchanged.

## 15. Expand → Migrate → Contract: A Safe Transition Process

A rollout pattern for changes with existing consumers:

```mermaid
flowchart LR
  A[EXPAND: server accepts both old and new contracts] --> B[OBSERVE: measure usage, test compatibility]
  B --> C[MIGRATE: clients switch to new approach]
  C --> D[DEPRECATE: announce end-of-support timeline]
  D --> E[CONTRACT: remove old behavior only when conditions are met]
```

Example of renaming `totalMinor` to `grandTotalMinor`:

1. **Expand:** return both fields with **clearly defined meanings**; if it is purely a rename, keep both values consistent.
2. **Migrate:** new SDKs/clients read `grandTotalMinor`, falling back to `totalMinor` when hitting an old server if needed.
3. **Observe:** measure which consumers still use the old approach via appropriate telemetry; note that **you cannot tell which field a client reads from server access logs alone** when both fields appear in the response. Consented SDK instrumentation or direct consumer coordination is needed.
4. **Deprecate:** announce the upcoming removal of the old field, deadline, documentation, and replacement path.
5. **Contract:** remove the old field **only after** consumers have migrated or when the old version reaches its published end-of-life date.

### Risks of Dual Representations in Data

If a new field reflects a **new calculation** rather than a simple rename, do not blindly populate it from the old field. Account for historical data migration, backfills, locked orders, in-flight transactions, and rollbacks. **Dual-read/dual-write** may be required when changing storage, but consistency and reconciliation mechanisms must be defined.

### Rollbacks Must Also Be Compatible

A new rollout may introduce data or enum values that an old binary does not understand. Rolling back code is insufficient if the database has already persisted `PAYMENT_REVIEW` while the old server only recognizes three states. Plan **data and contract** rollbacks, or defer generating new data values until the rollback window closes.

## 16. Deprecation and Sunset Require a Transition Schedule

Inform consumers: **which resource/field will be retired**, the replacement, warning start date, end-of-support date, SDK/migration guide, and support channel.

HTTP headers `Deprecation`, `Sunset`, and `Link` pointing to documentation may be used where appropriate; they must follow **exact header syntax and semantics**, be tested through gateways/CDNs, and do not replace direct partner communication. `@Deprecated` in Java does not automatically notify HTTP clients.

**Deprecation is not immediate deletion.** Only stop serving once published cutover conditions are met or a mandatory security exception applies; explicitly test post-sunset behavior (e.g., old route gone, returning 404/410 per contract).

## 17. Automation with Three Verification Layers

| Layer | Objective |
|---|---|
| **OpenAPI compatibility diff** | Detect path/method/required/schema/status/security changes |
| **HTTP + security tests** | Controller/gateway returns proper status, headers, JSON, permissions, cache, and validation |
| **Consumer tests** | Old SDKs/clients still parse responses and execute workflows correctly |

A diff tool cannot tell if `totalMinor` changed meaning or default sorting changed. Therefore, store representative **golden requests** from old clients (masking sensitive data), replay them against the new server, and assert **business invariants**, not merely body schemas.

Avoid byte-to-byte snapshot comparisons when JSON field order, timestamps, and random IDs are not guaranteed. Instead, verify status/headers, required fields, units, sorting, tenant scope, idempotency, and enums. Passing controller tests does not replace testing through the gateway/edge.

## 18. MockMvc and Compatibility Testing in Spring

For the controller in section 11, tests can be written as follows. Add `@WebMvcTest`/context setup, service mocks, security fixtures, and CSRF configuration if the app uses session authentication.

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.user;

// Old client payload: omitting deliveryNote must still work
mockMvc.perform(post("/orders")
        .with(user("buyer-a"))
        .header("Idempotency-Key", "legacy-key-123456")
        .contentType("application/json")
        .content("""
          {"customerId":"c-12",
           "items":[{"sku":"SKU-7","quantity":2}]}
        """))
    .andExpect(status().isCreated())
    .andExpect(header().exists("Location"))
    .andExpect(jsonPath("$.id").exists())
    .andExpect(jsonPath("$.totalMinor").isNumber())
    .andExpect(jsonPath("$.currency").value("VND"));

// New field remains optional; when present it must be accepted/validated
mockMvc.perform(post("/orders")
        .with(user("buyer-a"))
        .header("Idempotency-Key", "new-key-12345678")
        .contentType("application/json")
        .content("""
          {"customerId":"c-12",
           "items":[{"sku":"SKU-7","quantity":2}],
           "deliveryNote":"Call before delivery"}
        """))
    .andExpect(status().isCreated());

// Existing validation must not be silently relaxed or wrongly tightened
mockMvc.perform(post("/orders")
        .with(user("buyer-a"))
        .header("Idempotency-Key", "invalid-key-1234")
        .contentType("application/json")
        .content("""
          {"customerId":"c-12","items":[]}
        """))
    .andExpect(status().isBadRequest());
```

These are **illustrative assertions**, not a standalone runnable test class; service stubs must return matching DTOs, and duplicate-key tests must not share stale state. If secured by a JWT resource server, tests should simulate corresponding claims/permissions rather than relying solely on `user("buyer-a")`.

### Semantic and Behavioral Tests Must Be Dedicated

A test showing a schema-valid body does not prove business compatibility. Add:

- `GET /orders`: given a fixed dataset, default sort and pagination return the committed order.
- Total calculation: given identical input, `totalMinor` and `currency` preserve the old meaning.
- Idempotency: sending the same key/request does not create two orders.
- Old client with enum switch: run old SDK/fixtures against responses with the new status, or enforce a rollout gate.
- Caller from tenant B: must not read or create data under tenant A's identity.
- `201 + Location` response is accurate, including through gateways/path prefixes.
- Client serializes/deserializes the optional field when hitting an old server.

## 19. Consumer-Driven Contracts and Rollout

Consumer-driven contracts let clients describe the interactions they depend on; providers use them to verify new builds. These **complement** OpenAPI and business semantics tests.

Rollout: inventory active mobile/SDK/partner consumers → deploy canary/feature flag → monitor 4xx/5xx, parse failures, and **business metrics** → expand by cohort/region → remove old behavior once consumers have migrated. Zero HTTP errors do not prove semantic correctness: clients could receive 200 with the wrong currency or sort order.

Prepare a **kill switch and data rollback**. If the new version writes an enum value that the old binary cannot understand, a code-only rollback is unsafe. Feature flags must have an owner, removal deadline, and criteria for deleting the old branch.

## 20. Case Study: Sort Order Changed Despite Unchanged Schema

`GET /orders?page=0&size=20` previously defaulted to `createdAt DESC`. Mobile used the first element as the newest order; batch scanned only the first page to find new orders. While optimizing SQL, the backend changed the sort to `id ASC`, still returning 200 with the same JSON schema. **OpenAPI diff saw no error, yet business behavior broke.**

**Fix:** restore the old default sort; add an optional allowlisted `sort` parameter with a documented default; use a deterministic tie-breaker such as `createdAt DESC, id DESC`; test orders sharing timestamps and IDs that are not monotonic with creation time. If migrating to cursor pagination, continue supporting legacy `page` during migration.

**Lesson:** review and test the behaviors consumers rely on. HTTP 200 and good latency do not prove the data is right.

## 21. Exercise: Decide Compatible vs. Breaking

For a live Orders API, classify each change as **usually compatible**, **risky requiring consumer testing**, or **breaking requiring migration**. Explain **structure/semantics/behavior** and propose a rollout strategy:

1. Add `deliveryNote` as an optional request field, preserving old defaults.
2. Make `deliveryNote` required because the delivery team wants notes on every order.
3. Add optional `estimatedDeliveryAt` to the response.
4. Change `totalMinor` from pre-tax to tax-inclusive while keeping it an integer.
5. Add `PAYMENT_REVIEW` to the `status` response enum.
6. Change `POST /orders` from `201 + Location` to `200`.
7. Change the default sort of `GET /orders`.
8. Require a new `orders:write` OAuth scope on old client tokens.
9. Add optional `sort=createdAt,asc`; omitting it preserves old behavior.
10. Reduce public catalog `max-age` from 300 to 30 seconds.
11. Change `DELETE /sessions/{id}` from "revoke session" to "mark request only".
12. Rename `id` to `orderId` and remove the old field in the response.

### Suggested Answers

- **1, 9:** usually compatible if the runtime accepts old payloads, defaults remain unchanged, and adding the parameter does not alter permissions.
- **3:** usually additive, but requires testing strict deserializers, nullability, and mixed deployments.
- **2, 4, 6, 7, 8, 11, 12:** breaking or high impact; require migration, a new representation, or appropriate notice. For 8, if tightening permissions patches a vulnerability, security still takes priority, but consumer impact must be evaluated.
- **5:** high risk for clients with exhaustive enums; keep the old state, add a detail field, or introduce a new version as needed.
- **10:** does not necessarily break schema, but affects cache load and freshness; evaluate consumers, CDN/proxies, and SLOs.

**Extended practice:** pick change 4 or 7, write a test with an old consumer fixture demonstrating the regression; then write a migration plan following expand–migrate–contract steps.

## 22. Pre-Release Checklist

- [ ] Contract baseline and active consumer/SDK inventory exist.
- [ ] Evaluated **structure, semantics, and behavior** across both requests and responses.
- [ ] Tested old client → new server; accounted for mixed deployments.
- [ ] Adding optional fields does not alter old defaults or validation.
- [ ] Tested new enums, nulls, units, timezones, and historical data.
- [ ] Status, Location, sort, pagination, errors, caching, and idempotency remain true to the contract.
- [ ] Authorization/tenant isolation enforced on both old and new APIs; no data leaks.
- [ ] OpenAPI diff, HTTP integration, security, and consumer tests all pass.
- [ ] Breaking changes have versioning/migration/deprecation, an owner, and a published schedule.
- [ ] Rollout has canaries, telemetry, and a code **and data** rollback plan.
- [ ] Old branch removed only after evidence confirms consumers have migrated.
- [ ] Release notes document **semantic/behavioral** changes, not only added/removed fields.

## 23. Conclusion

**API compatibility is not merely whether JSON still parses.** A change can leave paths, types, and OpenAPI schemas untouched while still breaking billing calculations, order states, or pagination order. Therefore, evaluate evolution across **three axes—structure, semantics, and behavior**—from the perspective of real running consumers.

The sustainable approach is to **expand first, measure and migrate consumers, and only then contract the old agreement**. Combine OpenAPI diffs with HTTP/security/consumer tests, deprecation notices, and rollback-ready rollouts. When old meanings or behaviors cannot be preserved, proactively choose a new representation/resource version instead of changing meaning silently.
