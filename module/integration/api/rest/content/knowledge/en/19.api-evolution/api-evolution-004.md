# Versioning in Path, Header, or Media Type and Trade-Offs

> **Module:** `INTEGRATION_API_REST` — REST API design by resources, URIs, HTTP methods/status codes, and data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring.  
> **Chapter:** API Evolution.  
> **Focus:** Choosing a versioning strategy via **path**, **HTTP header**, or **media type**, evaluating impacts on clients, caches, gateways, OpenAPI contracts, and migration operations.

## 1. The Problem: Changing a Contract Without Breaking Clients

An Orders API v1 is currently used by two mobile apps and three partners:

```http
GET /api/v1/orders/ord-501 HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"id":"ord-501","totalAmount":125000,"status":"PAID"}
```

In v2, business requirements call for explicit currency and restructuring `totalAmount`:

```json
{
  "id": "ord-501",
  "total": {
    "amount": 125000,
    "currency": "VND"
  },
  "status": "PAID"
}
```

This is a **breaking change** for clients reading `totalAmount` at the root level. The fact that v1 and v2 both return JSON does not make them compatible.

The team has three typical options:

```text
Path:       GET /api/v1/orders/ord-501
            GET /api/v2/orders/ord-501

Header:     GET /api/orders/ord-501
            API-Version: 1
            API-Version: 2

Media type: GET /api/orders/ord-501
            Accept: application/vnd.example.order.v1+json
            Accept: application/vnd.example.order.v2+json
```

**The goal is not picking one "universally right" approach.** The goal is keeping the API evolvable so clients know the exact contract they use, operations can observe version usage, and engineering teams can transition safely.

After this lesson, you will know how to:

1. Distinguish **business API version** from **OpenAPI document version** and application build version.
2. Evaluate path, header, and media type strategies across HTTP, caching, gateways, tooling, and DX.
3. Design rules for default versions, unsupported versions, and conflicting signals.
4. Implement all three approaches in Java/Spring without bypassing security or content negotiation.
5. Organize a v1 → v2 migration, deprecation, contract tests, and live tracking.

## 2. When Is a New Version Needed?

Not every change needs `v2`. Versioning is typically required when **consumer-observable contracts** change incompatibly and cannot be handled via safe extension.

| Change | Initial assessment | Why |
|---|---|---|
| Add **optional** field to response | Usually compatible, **if** clients ignore unknown fields | Strict generated SDKs/validators may still fail |
| Add **required** field to request | Breaking | Old clients cannot send it |
| Change numeric `totalAmount` to object | Breaking | Data type/path changed |
| Remove response field with active users | Breaking | Old clients lose expected data |
| Change `201` to `200` or drop `Location` | Potentially breaking | Clients and retry logic rely on status/headers |
| Extend response enum | Needs verification | Clients using exhaustive switches may fail |
| Tighten length/date validation rules | Potentially breaking | Previously valid requests now rejected |
| Refine OpenAPI descriptions, add examples | Usually non-breaking | Wire contract unchanged |
| Optimize database with unchanged response | No new version needed | Internal change |
| Change auth scopes, resource URLs, or pagination semantics | Potentially breaking | Protocol/permission contract changed |

Assess the **actual contract**, not only JSON Schema. Switching a field from `null` to omitted, changing default sort order, dropping idempotency key support, or replacing `409` with `202` can all affect clients even if the URL stays identical.

**Distinguish three "versions":**

- `openapi: 3.1.2` specifies the **OpenAPI specification dialect version**.
- `info.version: 2.0.0` in OpenAPI describes the **product-managed API/artifact version**.
- `/v2`, `API-Version: 2`, or a v2 vendor media type identifies the **runtime contract requested by the consumer**.

All three values may differ. Upgrading a document from OAS 3.0 to OAS 3.1 does not automatically release a v2 REST API.

### 2.1. Versioning What?

Before choosing where to place the version, define the scope:

- **Whole API:** `/api/v2/...` for endpoints sharing a single lifecycle.
- **A resource group:** only the Orders contract gets a separate version while Catalog remains independent.
- **A representation:** the same order has distinct v1 and v2 JSON shapes, suited to media type negotiation.
- **A capability/feature:** experiments using feature flags or capability negotiation without necessarily creating a major version.

If resource groups evolve at different paces, a global version can force creating `v2` for unchanged endpoints. Versioning every endpoint independently can make docs and client usage hard to track. Pick a **versioning unit** matching the contract boundaries integrators actually manage.

## 3. Version in Path: Visible and Easy to Route

Example:

```http
GET /api/v1/orders/ord-501 HTTP/1.1
Accept: application/json
```

```http
GET /api/v2/orders/ord-501 HTTP/1.1
Accept: application/json
```

The version lives in the URI, making it immediately visible to clients, logs, gateways, and HTTP caches without inspecting custom headers.

### 3.1. Pros and Trade-Offs

**Pros:**

- Clear to developers and in curl/browsers; easy to copy links, document, and route traffic by `/v1` or `/v2`.
- Caches inherently distinguish the two target URIs; per-route cache/rate-limit policies are straightforward.
- API gateways and reverse proxies typically route cleanly by path.
- Client generators normally emit separate base URLs per API version without header-injecting interceptors.
- Partners know immediately from the URL which version they are integrating with.

**Trade-offs:**

- URLs change when versions change; `self` links, `Location`, and HATEOAS links must point to the requested version.
- Major version bumps can create multiple routes and docs to maintain; though business logic need not be duplicated.
- Consumers mixing two versions in one workflow must manage multiple base URIs.
- Some teams view versions as not being part of resource identity and dislike URI versions; this is a design preference, not a protocol violation.

For public APIs with many SDKs and intermediaries, **path versioning is often the easiest to operate**. Avoid creating `/v3` for minor changes: each active version multiplies security and contract-testing overhead.

### 3.2. HTTP and HATEOAS Must Stay Consistent

```http
HTTP/1.1 201 Created
Location: /api/v2/orders/ord-501
Content-Type: application/json
```

If POSTing to `/api/v2/orders` unintentionally returns `Location: /api/v1/orders/ord-501`, the client could receive the old response shape on the next GET. In HAL, `_links.self.href` in v2 should point to the v2 representation or clarify how the next version is selected.

**Do not equate path versions with database versions.** Two API versions can read from the same data model and order ID through distinct presenters/DTOs.

## 4. Version in HTTP Header: Stable URI, Cross-Layer Handling Needed

The API keeps an unchanged URI:

```http
GET /api/orders/ord-501 HTTP/1.1
Authorization: Bearer <token>
API-Version: 2
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
API-Version: 2
Vary: API-Version
Cache-Control: private, no-cache

{"id":"ord-501","total":{"amount":125000,"currency":"VND"}}
```

`API-Version` is a **custom contract header**, not a standard HTTP header with universal gateway versioning semantics. Some systems use release dates such as `API-Version: 2026-11-01`, others use major numbers like `2`. Choose one style, document it, and stay consistent.

### 4.1. Why Teams Choose Headers

- No need to change links/URIs when changing representations.
- Versioning sits cleanly in the request metadata layer.
- SDKs can attach the header automatically from configuration.
- Works well when clients call a fixed set of endpoints managed centrally.

However, developers hitting URLs directly in a browser cannot easily tell the version. Headers may be dropped during retries, redirects, downloads, or across gateways; logs and monitoring might omit them. Custom headers also trigger CORS preflight requests in cross-origin browser calls.

### 4.2. Cache Keys and `Vary` Are the Primary Risk

Two requests to the same URI returning different bodies per `API-Version` **must never share a cache entry**. Include the version in cache keys, and for HTTP caches emit:

```http
Vary: API-Version
```

`Vary` informs caches that this request header affects representation selection. Yet you must **verify actual CDN/proxy behavior**: some platforms require explicitly configuring headers to forward and include in cache keys. Emitting `Vary` while the edge strips or ignores the header can still cause cache poisoning or wrong-version responses.

When responses depend on user/tenant, **versioning does not replace private cache protection**. Use `Cache-Control: private` or `no-store` depending on sensitivity; never enable shared caching on personal APIs merely because `Vary: API-Version` is present.

### 4.3. Explicit Policy When the Header Is Omitted

Decide on one policy:

1. **Require the header:** missing or unsupported returns `400` per contract, never silently switching versions.
2. **Time-bound default version:** default to v1 for legacy clients omitting the header, while logging metrics and planning to end the fallback.
3. **Client-registration-based version:** backend stores the pinned contract per registered client, kept synchronized with tokens/registries and documentation.

Never pick "always default to latest" if latest can shift unannounced. When the server silently flips the default from v1 to v2, un-updated clients omitting the header will break.

## 5. Version in Media Type: Leveraging Content Negotiation

Clients select **representations** via `Accept` while the resource URI stays constant:

```http
GET /api/orders/ord-501 HTTP/1.1
Authorization: Bearer <token>
Accept: application/vnd.example.order.v2+json
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.example.order.v2+json
Vary: Accept

{"id":"ord-501","total":{"amount":125000,"currency":"VND"}}
```

`application/vnd.example.order.v2+json` is an **example vendor media type convention**, not a standardized media type with global versioning semantics. The `+json` suffix denotes JSON syntax. Other systems use media type parameters to express versions; publish the format and keep it stable.

### 5.1. Pros and Trade-Offs

Media type versioning faithfully expresses **one resource with multiple representations** without changing URIs. However, clients must send accurate `Accept` headers and inspect the returned `Content-Type`; SDKs, gateways, and generators vary widely in support for multiple media types on one operation. This works best when the toolchain genuinely supports **content negotiation**, rather than simply reading JSON bodies.

### 5.2. `Accept` vs. `Content-Type`

- `Accept` (request): which representation the client wants **in the response**.
- `Content-Type` (request): the format of the body the client **is sending**.
- `Content-Type` (response): the format of the **returned body**.

PATCH example:

```http
PATCH /api/orders/ord-501 HTTP/1.1
Authorization: Bearer <token>
Accept: application/vnd.example.order.v2+json
Content-Type: application/vnd.example.order-update.v2+json

{"deliveryNote":"Deliver during business hours"}
```

`Accept` does not automatically convert a v1 request body into v2. Document schemas for **both request and response**, especially when their media types differ.

### 5.3. Errors and Caching

| Situation | Possible policy |
|---|---|
| GET requests unsupported media type | `406 Not Acceptable` if strict negotiation is used |
| POST/PATCH sends unsupported body type | `415 Unsupported Media Type` |
| Missing Accept or `*/*` | **Published** default version, never arbitrary latest |
| Multiple Accept entries with `q` weights | Select representation per HTTP negotiation and policy |
| Error responses use Problem Details | Document how clients receive `application/problem+json` |

Because **the same URI yields different bodies by `Accept`**, caches must key on `Accept`, typically using `Vary: Accept` and appropriate CDN configuration. Diverse `Accept` strings can explode cache variants, requiring cache-key normalization. As with header versioning, `Vary` does not replace `private/no-store` for tenant data.

HATEOAS links can retain a single `self` URI, but clients must **continue sending the matching `Accept` header** when following links. Omitting the header could return a different default representation. `406` is a strict API policy choice, not a claim that every HTTP server must return it in all negotiation scenarios.

## 6. Quick Comparison of the Three Strategies

| Criterion | Path `/v2` | Header `API-Version: 2` | Media type `Accept: ...v2+json` |
|---|---|---|---|
| Visibility in URL/curl | High | Requires extra header | Requires Accept |
| URI changes | Yes | No | No |
| Gateway/CDN routing | Usually simple | Needs header forwarding/cache key | Needs content negotiation/`Vary` |
| Cache version separation | By URI | By `API-Version` | By `Accept` |
| SDK/OpenAPI | Often easy to split artifacts | Needs interceptors/parameters | Must test multiple media types |
| HATEOAS links | Links embed version | Client preserves header | Client preserves Accept |
| Default version | Explicit in path | Must be defined | Must be defined for `*/*` |

**Recommendation:** public APIs with many partners and legacy gateways usually favor **path**; internal microservices sharing an SDK and header-capable gateway may prefer **header**; APIs focused on multiple representations with strong tooling benefit from **media type**. If an existing strategy works reliably, improving contract tests and migrations yields more value than changing conventions.

**Do not require clients to send all three signals** unless needed for a migration. If multiple signals are accepted, define one source of truth and reject conflicting signals instead of guessing a version silently.

## 7. Java/Spring: Three Ways to Map Versions

The examples are **independent**—do not mount all three on overlapping routes. `OrderV1`, `OrderV2`, and `OrderQueryService` are project-defined types; the business service always enforces tenant/permission checks.

### 7.1. Path: Two Adapters, One Service

```java
@RestController
@RequestMapping("/api")
class OrderPathController {
    private final OrderQueryService orders;
    OrderPathController(OrderQueryService orders) { this.orders = orders; }

    @GetMapping("/v1/orders/{id}")
    OrderV1 v1(@PathVariable String id, Authentication user) {
        return OrderV1.from(orders.findVisible(user, id));
    }

    @GetMapping("/v2/orders/{id}")
    OrderV2 v2(@PathVariable String id, Authentication user) {
        return OrderV2.from(orders.findVisible(user, id));
    }
}
```

Separate DTOs/representations, **never duplicate authorization or domain rules**. Response `Location` and HATEOAS links must stay aligned with the requested version.

### 7.2. Header: Validate Version Before Selecting DTO

```java
@RestController
@RequestMapping("/api/orders")
class OrderHeaderController {
    private final OrderQueryService orders;
    OrderHeaderController(OrderQueryService orders) { this.orders = orders; }

    @GetMapping("/{id}")
    ResponseEntity<?> get(
            @PathVariable String id,
            @RequestHeader(value="API-Version", required=false) String version,
            Authentication user) {
        if (version == null) throw new MissingApiVersionException();

        Order order = orders.findVisible(user, id);
        Object result = switch (version) {
            case "1" -> OrderV1.from(order);
            case "2" -> OrderV2.from(order);
            default -> throw new UnsupportedApiVersionException(version);
        };
        return ResponseEntity.ok()
                .header("API-Version", version)
                .varyBy("API-Version")
                .cacheControl(CacheControl.noStore())
                .body(result);
    }
}
```

An exception handler must map missing/unknown versions to `400` and Problem Details per policy rather than returning `500`. `no-store` reflects the private-data policy in this example.

### 7.3. Media Type: Spring Content Negotiation

```java
@RestController
@RequestMapping("/api/orders")
class OrderMediaController {
    private final OrderQueryService orders;
    OrderMediaController(OrderQueryService orders) { this.orders = orders; }

    @GetMapping(path="/{id}",
            produces="application/vnd.example.order.v1+json")
    OrderV1 v1(@PathVariable String id, Authentication user) {
        return OrderV1.from(orders.findVisible(user, id));
    }

    @GetMapping(path="/{id}",
            produces="application/vnd.example.order.v2+json")
    OrderV2 v2(@PathVariable String id, Authentication user) {
        return OrderV2.from(orders.findVisible(user, id));
    }
}
```

`produces` directs Spring to pick the handler by `Accept`; **test** `*/*`, missing `Accept`, `q`-values, and unsupported types. When multiple mappings match, define a default or `406` policy rather than relying on declaration order. Add `Vary: Accept` for cacheable versioned responses, and `consumes` when request bodies are also versioned. Imports and supporting Spring annotations are omitted to focus on the contract.

## 8. OpenAPI: Describing Versions So Generators Understand

### 8.1. Path Versioning

You may publish **separate OpenAPI files for v1 and v2** or describe both paths in one document, depending on scale and SDK strategy. Example:

```yaml
openapi: 3.1.2
info: {title: Orders API v2, version: 2.0.0}
servers:
  - url: https://api.example.com/api/v2
paths:
  /orders/{id}:
    get:
      operationId: getOrderV2
      parameters:
        - name: id
          in: path
          required: true
          schema: {type: string}
      responses:
        "200":
          description: v2 order representation
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderV2"
components:
  schemas:
    OrderV2:
      type: object
      required: [id, total]
      properties:
        id: {type: string}
        total:
          type: object
          required: [amount, currency]
          properties:
            amount: {type: integer}
            currency: {type: string, enum: [VND]}
```

The v1 API can retain a separate artifact and retirement policy. Above, `openapi: 3.1.2` does **not** mean the URL is version 3.1; it only identifies the specification dialect.

### 8.2. Header Versioning

Declare the header parameter on versioned operations, or reuse it via `components.parameters`:

```yaml
parameters:
  - name: API-Version
    in: header
    required: true
    description: "1 or 2; missing/invalid rejected"
    schema:
      type: string
      enum: ["1", "2"]
```

If one path/method returns two response shapes depending on a header, OpenAPI only permits **one Operation Object** at that path/method. You can use `oneOf`/descriptions or publish separate versioned artifacts for SDKs. However, many generators **do not infer** "header 1 → schema v1, header 2 → schema v2" from `oneOf`; verify with canaries and tests.

### 8.3. Media Type Versioning

OpenAPI supports describing multiple response media types under the same status code:

```yaml
responses:
  "200":
    description: Order resource
    content:
      application/vnd.example.order.v1+json:
        schema: {$ref: "#/components/schemas/OrderV1"}
      application/vnd.example.order.v2+json:
        schema: {$ref: "#/components/schemas/OrderV2"}
```

Similarly, `requestBody.content` describes accepted payload media types. Client generators may emit a single operation taking a content-type selector rather than two separate methods; **test with your actual tooling** before promising automatic SDK version switching.

Across all strategies, specifications must document error responses, Problem Details media types, status codes, security requirements, cache headers, and deprecation policies.

## 9. Security and Correctness Across Versions

Versioning only **selects a contract**; it never grants permissions. A severe bug occurs when v2 checks tenant ownership while v1 still calls `repository.findById(id)`, exposing another tenant's orders (**IDOR**).

Enforce these rules across **every version**:

- **AuthN/AuthZ:** verify JWT/credentials and permissions by resource, tenant, and operation; never trust a version header to relax permissions.
- **Business invariants:** safety validation, fraud checks, and idempotency must remain consistent; do not fork domain logic just because DTOs differ.
- **Sensitive data:** do not keep v1 endpoints exposing PII already forbidden in v2; run security regression tests on legacy versions too.
- **Quotas:** prevent callers from alternating v1 and v2 to double rate limits when quotas apply per tenant.
- **Caching:** isolate by both version and user; `Vary` does not replace `private/no-store`.
- **Browsers and logs:** header versioning can trigger CORS preflights, cookie-based APIs still need CSRF protection; log sanitized versions/client IDs, never tokens or sensitive bodies.

```mermaid
flowchart LR
    V1["V1 HTTP adapter"] --> S["Shared domain service<br/>authz + invariants"]
    V2["V2 HTTP adapter"] --> S
    S --> DB["Same data model"]
    S --> D["Versioned DTO mapping"]
```

Versioning should live at the **HTTP/representation boundary** whenever possible; share business logic so security fixes apply once to both v1 and v2.

## 10. Version Lifecycle: Introduce → Migrate → Deprecate → Sunset

Releasing v2 does not finish evolution. You need a **v1 lifecycle** with an owner, metrics, and an exit plan:

1. **Inventory:** identify clients/tenants/partners on v1, including monthly batch jobs.
2. **Contract diff:** document schema, status, error, auth, and idempotency changes, plus client fix instructions.
3. **Parallel rollout:** run v1/v2 over the shared domain service, publish versioned SDKs/OpenAPI, test legacy clients.
4. **Adoption monitoring:** measure requests, errors, and distinct clients/partners by version, not just aggregate traffic.
5. **Deprecation notice:** announce transition milestones, support policy, and contact channels.
6. **Sunset:** turn off routes only after consumer sign-off and with an incident/rollback plan ready.

**Deprecation** warns that a version is no longer recommended; **Sunset** states when availability is expected to end. HTTP defines standard metadata for both (RFC 9745 for Deprecation, RFC 8594 for Sunset).

```http
HTTP/1.1 200 OK
Content-Type: application/json
Sunset: Thu, 01 Apr 2027 00:00:00 GMT
Link: <https://developer.example.com/migration/orders-v2>; rel="deprecation"
```

Headers do not automatically turn off endpoints; rollout operations and contract communications remain essential. Track `api_version`, sanitized `client_id`, 4xx/5xx, p95 latency, missing/invalid version rates, and cache mismatches. **Never conclude all clients are gone just because v1 sees zero requests in a single day**: periodic jobs and offline apps still exist.

## 11. Contract and Migration Testing

A thorough test suite must verify both the **wire contract** and **security/upgradability**:

| Test | Expectation |
|---|---|
| VER-01 | v1 preserves legacy schema/status/headers; v2 returns proper new schema |
| VER-02 | Path v1/v2 emit version-accurate `Location`/`self`/next links |
| VER-03 | Missing/unsupported/conflicting headers rejected per contract |
| VER-04 | Accept v1/v2 → matching body, Content-Type, and `Vary` |
| VER-05 | Unsupported Accept → 406 under strict policy; unsupported body type → 415 |
| VER-06 | CDN never mixes v1/v2 or cross-tenant responses |
| VER-07 | Both v1/v2 enforce AuthN/AuthZ, IDOR protection, and quotas |
| VER-08 | OpenAPI and Java/TypeScript SDKs parse, compile, and call live API |
| VER-09 | Deprecation/Sunset metadata and adoption reporting verified |
| VER-10 | Cross-version retries of the same intent do not duplicate side effects per policy |

**Cross-version idempotency** requires an explicit design choice: if key scoping includes `/v1` or `/v2`, retrying the same POST intent across versions could create **two orders**. You can share a stable business operation ID or idempotency mapping on the shared service, though v1/v2 request fingerprints may differ structurally; test the intended semantics carefully.

### 11.1. MockMvc for Path Versions

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderVersionContractTest {
    @Autowired MockMvc mvc;

    @Test
    void v1Shape() throws Exception {
        mvc.perform(get("/api/v1/orders/ord-501"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.totalAmount").value(125000))
            .andExpect(jsonPath("$.total").doesNotExist());
    }

    @Test
    void v2Shape() throws Exception {
        mvc.perform(get("/api/v2/orders/ord-501"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.total.amount").value(125000))
            .andExpect(jsonPath("$.total.currency").value("VND"));
    }
}
```

These are **illustrative, unexecuted** tests requiring fixtures, Spring Security context, and imports. For header and media type versioning, also test `API-Version`, `Accept`, `Vary`, `406` errors, and caching through a real proxy.

### 11.2. Journey-Based Migration Tests

Create an order on v1 and read it on v2: same business resource, distinct representations; keep v1 clients running after v2 release; test unauthorized users on **both versions**. Never blindly return 301/302 redirects from v1 POST/PATCH to v2: redirects can alter methods, bodies, or auth, and the two payloads differ semantically. Migration requires compatible adapters or client updates.

## 12. Common Anti-Patterns

- **Defaulting to latest:** a versionless request got v1 yesterday and silently gets v2 today → breaking change. Maintain a documented, announced default.
- **Header versioning with URI-only cache keys:** v1/v2 responses get mixed. Test `Vary`, cache keys, and private-data policies.
- **Bumping version numbers unnecessarily:** creates SDK/docs overhead with no contract need; consider compatible changes instead.
- **Forked domain logic:** one version misses authz or idempotency; use a shared service and adapters.
- **Vendor media types returning plain `application/json`:** return the negotiated `Content-Type` per contract.
- **Sunsetting without client inventory:** infrequent batch jobs get missed; monitor over full business cycles.

## 13. Practical Exercises

### Exercise A — Choose by Context

Choose **path, header, or media type** and justify based on cache, gateway, SDKs, links, and migration:

1. A public API with hundreds of partners and older OpenAPI generators.
2. Internal microservices sharing an SDK, standardized header conventions, and a gateway supporting header routing.
3. A content API serving two different JSON representations of the same resource where clients and gateways fully support content negotiation.

No single answer is mandatory; what matters are **explicit constraints and verifying tests**.

### Exercise B — Fix a Strategy with a Caching Bug

Server returns:

```http
GET /api/orders/ord-501
API-Version: 2
```

```http
HTTP/1.1 200 OK
Cache-Control: public, max-age=300
Content-Type: application/json

{"id":"ord-501","total":{"amount":125000,"currency":"VND"}}
```

Identify what is missing regarding `Vary`/cache keys and why `public` is dangerous for tenant-scoped responses. Propose the right response/cache policy for private data, then write tests proving neither versions nor tenants mix.

### Exercise C — Write Spring and OpenAPI

Design two API versions for `GET /orders/{id}`: v1 has `totalAmount`, v2 has `total {amount, currency}`. Write a controller delegating to a shared service, OpenAPI describing responses, MockMvc tests for both shapes, unauthorized tests, and `Location` tests when creating orders in each version.

### Exercise D — Transition Plan

A partner uses v1, 40% of traffic has not migrated yet, and sunset is planned in six months. Draft a plan covering: client inventory, SDKs, migration guide, notices, 4xx/5xx tracking, retirement rehearsal, monthly jobs, and rollback. Explain why "zero v1 requests for 24 hours" is insufficient to retire.

## 14. Decision Checklist

- [ ] Identified the **specific breaking change** and version scope (whole API, resource group, or representation).
- [ ] Avoided confusing business API version with `openapi` and `info.version`.
- [ ] Selected one primary strategy; if multiple signals are accepted, conflict rules are published.
- [ ] Path: routes, `Location`, and HATEOAS links target the right version.
- [ ] Header: missing/invalid versions get clear errors; gateway forwards headers; `Vary` and cache keys are correct.
- [ ] Media type: `Accept`/`Content-Type`, defaults, 406/415, and `Vary: Accept` are tested.
- [ ] No silent default-to-latest; old versions have retirement dates and migration guides.
- [ ] Auth/tenant security, validation, and rate limits apply across **all** versions.
- [ ] Shared service/domain logic with versioned DTO mappings; no forked business invariants.
- [ ] OpenAPI, generated SDKs, gateways, CDNs, and contract tests provide compatibility evidence.
- [ ] Cross-version retry/idempotency and old clients have been evaluated.
- [ ] Deprecation/sunset metadata, adoption metrics, and retirement/rollback plans are in place.

## 15. Takeaways

**Path versioning** is straightforward to inspect, route, and cache, at the cost of changing URIs and maintaining versioned links. **Header versioning** keeps URIs stable but demands custom header rules, forwarding, and proper `Vary`/cache keys. **Media type versioning** cleanly models differing representations via `Accept`/`Content-Type`, though it depends on SDK and gateway content-negotiation support.

The right choice is one that **consumers understand, infrastructure distinguishes reliably, and operations can test**. Regardless of where the version lives, tenant security, HTTP status codes, error contracts, idempotency, OpenAPI, and contract tests must remain consistent. Successful API evolution means **v2 launches without breaking v1**, and v1 is sunset only after an evidence-backed migration plan.
