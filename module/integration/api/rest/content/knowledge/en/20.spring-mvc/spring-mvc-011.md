# Mapping Pagination, Sorting, and Query Limits

## 1. From Query String to Controlled Queries

A client calls a REST API:

~~~http
GET /api/orders?page=0&size=20&sort=createdAt,desc&sort=id,desc&status=PAID HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

The client wants **20 PAID orders**, newest first with `id` as a tie-breaker. If the server passes `size=1000000`, `page=999999`, or `sort=customer.password` straight down to the ORM, the query can become prohibitively expensive or leak information.

This lesson **"Mapping Pagination, Sorting, and Query Limits"** belongs to the **Spring MVC** chapter of the **INTEGRATION_API_REST** module, connecting resources/URIs, HTTP, OpenAPI, caching, authorization, and Java/Spring testing.

Objectives: bind `page/size/sort` accurately, enforce bounds and allowlisted fields, pick `Page`/`Slice`/cursor based on cost, filter by tenant **before pagination**, and contract-test the endpoint.

> **Query parameters are untrusted input.** Spring handles binding; validation, permissions, and load bounds are the API's responsibility.

## 2. HTTP Contract for Collections

| Parameter | Illustrative Default and Bounds |
|---|---|
| `page` | **0-based**, default 0, non-negative integer |
| `size` | Default 20, allowed **1..100** |
| `sort` | Repeatable: `field,asc` or `field,desc`; fields `createdAt/totalMinor/id`, max 3 fields |
| `status` | Enum `PAID/PENDING/CANCELLED`, optional |
| `page×size` | **No more than 10,000** (illustrative offset cap) |

This is the illustrative API's policy, **not a universal REST/Spring default**. `GET /api/orders` returns **200 with empty items** when the page is valid yet has no remaining rows; queries violating policy return **400**.

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"items":[{"id":"o-913","createdAt":"2026-11-18T09:30:00Z",
          "status":"PAID","totalMinor":150000}],
 "page":0,"size":20,"totalElements":52,"totalPages":3,"hasNext":true}
~~~

`totalElements` usually relies on a **COUNT query** and reflects the point of observation, not a guarantee across requests when data changes. `no-store` is a conservative policy for private orders, not mandatory for public collections.

Multi-level sorting uses **ordered repeated query parameters**: `sort=createdAt,desc&sort=id,asc`. The contract must state how duplicate fields, invalid directions, and default tie-breakers are handled.

## 3. Binding: `@RequestParam` and Spring Data Web `Pageable`

**Spring MVC** supports typed binding:

~~~java
@GetMapping("/api/orders")
ResponseEntity<?> list(
    @RequestParam(defaultValue = "0") int page,
    @RequestParam(defaultValue = "20") int size) {
    // Validate page/size before querying.
    return ResponseEntity.ok().build();
}
~~~

`page=abc` cannot convert to `int` and usually yields **400** via the conversion error handler. However, `page=-1` or `size=1000000` is **type-valid** and must be caught by validation. You can use Bean Validation `@Min/@Max` with method validation matching your Spring version/config, or explicit validation code.

With **Spring Data Web support**, `PageableHandlerMethodArgumentResolver` binds `page,size,sort` into `Pageable`:

~~~java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;
import org.springframework.data.web.PageableDefault;

@GetMapping("/api/orders")
ResponseEntity<?> list(
    @PageableDefault(page = 0, size = 20,
        sort = {"createdAt", "id"},
        direction = Sort.Direction.DESC)
    Pageable pageable) {
    return ResponseEntity.ok().build();
}
~~~

Configurable in Spring Boot:

~~~yaml
spring:
  data:
    web:
      pageable:
        default-page-size: 20
        max-page-size: 100
        one-indexed-parameters: false
~~~

`Pageable` **belongs to Spring Data, not Spring MVC core**. The resolver may **silently cap `size`** instead of returning 400; `@PageableDefault` does not enforce a sort allowlist. If the contract requires **strict 400**, validate explicitly before creating the repository request. Use `@RequestParam` when strict input control is needed; use `Pageable` when its conventions fit and guardrails are added.

## 4. Limiting Queries Before the Database

`page=25000&size=50` creates an offset of **1,250,000**: the DB may scan many rows just to return 50. Safe pipeline: parse numbers → validate `page/size/offset` → allowlist sort/filters → derive tenant from security context → construct `PageRequest` → query with indexes/timeouts.

~~~java
final class PageLimits {
    static final int MAX_SIZE = 100;
    static final long MAX_OFFSET = 10_000;

    static void validate(int page, int size) {
        if (page < 0 || size < 1 || size > MAX_SIZE)
            throw new InvalidCollectionQuery(
                "page >= 0 and size must be in 1..100");
        if ((long) page * size > MAX_OFFSET)
            throw new InvalidCollectionQuery(
                "Offset too deep; use cursor pagination");
    }
}
~~~

Multiplying as `long` avoids `int` overflow. `InvalidCollectionQuery` is an application exception mapped to 400 in Section 11.

**Strict vs. lenient:** you can reject `size=5000` with 400 or cap it to 100; if capping, **return the effective `size`** to the client. Pick one policy and test it. Max size/offset **does not replace** indexes, query timeouts, rate limits, join/filter caps, and DB monitoring.

## 5. Stable Sorting: Field Allowlists, Direction, and Tie-Breakers

Suppose two orders share the same `createdAt`. `ORDER BY created_at DESC` alone does not define an order **among tied rows**. If the DB changes execution plans between two page requests, clients may see duplicated or skipped items even when data did not change.

Default contract:

~~~sql
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;
~~~

`id` acts as the **unique tie-breaker**. If a client requests `sort=totalMinor,asc`, the backend applies `ORDER BY total_minor ASC, id DESC` when `id` was not already specified, guaranteeing a total order.

**Note:** tie-breakers resolve **equal sort keys within a snapshot**; they **cannot prevent** items shifting across pages when inserts/deletes or updates to sorted fields happen between requests. For fast-changing datasets, use cursor/keyset or snapshot semantics.

### Never Trust Property Names from Clients

Inputs like `sort=customer.password,asc` or `sort=items.someLargeJoin,desc` must never pass straight into `Sort.by(...)`. Even when an ORM prevents raw SQL injection, **disallowed sort properties** still cause errors, leak entity structure, or trigger expensive joins. Likewise, never pass unchecked strings to `JpaSort.unsafe`.

Example **allowlist**:

| Public Field | Internal Entity Property | Allowed? |
|---|---|---|
| `createdAt` | `createdAt` | Yes |
| `totalMinor` | `totalMinor` | Yes, if user may view prices |
| `id` | `id` | Yes, as tie-breaker |
| `customer.password` | Not mapped | No |
| `computedRiskScore` | Privileged data | No on public API |

### Reusable `sort` Parser in the Application Layer

~~~java
import java.util.*;
import org.springframework.data.domain.Sort;

final class OrderSortPolicy {
    private static final Map<String, String> FIELDS = Map.of(
        "createdAt", "createdAt",
        "totalMinor", "totalMinor",
        "id", "id");

    static Sort parse(List<String> values) {
        if (values == null || values.isEmpty()) {
            return Sort.by(
                new Sort.Order(Sort.Direction.DESC, "createdAt"),
                new Sort.Order(Sort.Direction.DESC, "id"));
        }
        if (values.size() > 3) {
            throw new InvalidCollectionQuery("At most three sort fields");
        }

        List<Sort.Order> orders = new ArrayList<>();
        Set<String> seen = new HashSet<>();
        for (String value : values) {
            String[] parts = value.split(",", -1);
            if (parts.length != 2) {
                throw new InvalidCollectionQuery(
                    "sort must follow field,asc or field,desc");
            }
            String field = parts[0].trim();
            String property = FIELDS.get(field);
            if (property == null || !seen.add(field)) {
                throw new InvalidCollectionQuery(
                    "Sort field disallowed or duplicated");
            }
            Sort.Direction direction;
            switch (parts[1].trim().toLowerCase(Locale.ROOT)) {
                case "asc" -> direction = Sort.Direction.ASC;
                case "desc" -> direction = Sort.Direction.DESC;
                default -> throw new InvalidCollectionQuery(
                    "Direction must be asc or desc");
            }
            orders.add(new Sort.Order(direction, property));
        }
        if (!seen.contains("id")) {
            orders.add(new Sort.Order(Sort.Direction.DESC, "id"));
        }
        return Sort.by(orders);
    }
}
~~~

Here `sort=createdAt,desc&sort=id,asc` arrives as two elements in `List<String>`. If `sort=createdAt,desc` repeats the same field, the parser **returns 400** instead of silently picking the first/last value. You can extend this for `nullsFirst`/`nullsLast` or case-insensitive sorting, provided you verify **database collation, indexes, and performance**; never accept arbitrary function names from input.

## 6. Complete Spring MVC Controller Following a Strict Contract

To preserve **repeated `sort` values in HTTP order**, read them with `MultiValueMap`. `page`/`size` still use converted `@RequestParam`; query logic lives in the service.

~~~java
import java.util.List;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.util.MultiValueMap;
import org.springframework.web.bind.annotation.*;

record OrderView(
    String id, String status, long totalMinor, String createdAt) {}
record OrderPage(
    List<OrderView> items, int page, int size,
    long totalElements, int totalPages, boolean hasNext) {}
class InvalidCollectionQuery extends RuntimeException {
    InvalidCollectionQuery(String message) { super(message); }
}

interface OrderSearchService {
    // Service must enforce tenant and permissions inside the query.
    Page<OrderView> findVisible(
        Authentication principal, String status, PageRequest pageable);
}

@RestController
@RequestMapping("/api/orders")
class OrderListController {
    private final OrderSearchService service;
    OrderListController(OrderSearchService service) {
        this.service = service;
    }

    @GetMapping
    ResponseEntity<OrderPage> list(
        Authentication principal,
        @RequestParam(defaultValue = "0") int page,
        @RequestParam(defaultValue = "20") int size,
        @RequestParam(required = false) String status,
        @RequestParam MultiValueMap<String, String> params) {

        PageLimits.validate(page, size);
        Sort sort = OrderSortPolicy.parse(params.get("sort"));
        // Validate status against enum/allowlist in service.
        PageRequest pageable = PageRequest.of(page, size, sort);
        Page<OrderView> result =
            service.findVisible(principal, status, pageable);

        OrderPage body = new OrderPage(
            result.getContent(),
            page, size,
            result.getTotalElements(),
            result.getTotalPages(),
            result.hasNext());

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(body);
    }
}
~~~

**Keep scope clear:** this is an MVC/service-level skeleton, not a complete runnable project with repositories, authentication, and fixtures. `MultiValueMap` captures exact `sort` occurrences from the query string; `PageRequest.of` is called **only after validation**.

For `status`, use an explicit enum/allowlist like `PAID/PENDING/CANCELLED` and reject invalid values with 400. If `status` appears multiple times when the contract allows only one value, **detect and reject duplicates** rather than letting binding silently pick one. For private data, `no-store` is a conservative choice; it does not replace authorization.

### Why Not Return `Page<OrderEntity>` Directly?

`Page`/entities are **library/storage models**, not necessarily stable HTTP contracts. Returning entities directly risks exposing internal fields (`tenantId`, lazy ORM relations, security fields) or coupling to how a particular Jackson/Spring version serializes `Page`. Use an **API-owned DTO/envelope** documented explicitly in OpenAPI.

## 7. Service/Repository: Filtering Permissions Before LIMIT, OFFSET, and COUNT

An illustrative Spring Data JPA repository:

~~~java
import java.util.UUID;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Page<OrderEntity> findByTenantIdAndStatus(
        String tenantId, OrderStatus status, Pageable pageable);
}
~~~

In the service: derive tenant from **verified `Authentication`**, validate `status`, push the **`tenant_id = :tenant`** predicate into SQL **before paging/counting**, and map entities to `OrderView` with only permitted fields. When `status` is optional, build the query appropriately; never treat `status = NULL` as skipping filtering carelessly. Never call `findAll(pageable)` and filter tenants in Java: that skews totals and introduces BOLA.

~~~sql
SELECT id, status, total_minor, created_at
FROM orders
WHERE tenant_id = :tenant AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :size OFFSET :offset;
~~~

An index like `(tenant_id, status, created_at DESC, id DESC)` **may** support this access pattern; verify actual execution plans. Use DTO projections to avoid extra loading/N+1; apply statement timeouts and DB resource budgets. Authorization may also depend on owner/role, not just tenant.

## 8. `Page` or `Slice`: Is Total Item Count Really Needed?

| Type | Returns | Cost / Characteristics |
|---|---|---|
| `Page<T>` | Content, page/size, `totalElements`/`totalPages` | Usually runs **COUNT**, which can be expensive |
| `Slice<T>` | Content and **`hasNext`** | Usually fetches **`size+1`**, no total count needed |
| `List<T>` | Content | Caller must enforce item bounds |
| Cursor/keyset | Content after last position | Suited to deep pages; needs token and index |

~~~java
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Pageable;

interface OrderSliceRepository {
    Slice<OrderEntity> findByTenantIdAndStatus(
        String tenantId, OrderStatus status, Pageable pageable);
}
~~~

This interface illustrates a slice query following Spring Data conventions; actual repository declarations depend on the app. If the UI only needs "Load more," returning `items, size, hasNext` avoids computing totals. With `Page`, `COUNT(*)` across multi-table joins/filters can be costly.

**Offset is not a snapshot:** if page 0 holds A, B, C and X is newly inserted at the top, page 1 can repeat C. Tie-breakers guarantee ordering when sort keys tie, not immunity to concurrent mutations between requests.

## 9. Cursor/Keyset: Bounding Cost and Solving Deep Pages

For `created_at DESC, id DESC`, instead of passing `page=9000`, the client sends `nextCursor` from the prior response:

~~~http
GET /api/orders?limit=20&after=eyJ2IjoxLC4uLn0 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
~~~

The backend decodes a verified cursor containing **the last `createdAt` and last `id`**, then applies a lexicographic predicate:

~~~sql
SELECT id, status, total_minor, created_at
FROM orders
WHERE tenant_id = :tenant
  AND status = :status
  AND (
      created_at < :lastCreatedAt
      OR (created_at = :lastCreatedAt AND id < :lastId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limitPlusOne;
~~~

`limitPlusOne = limit + 1` checks whether another page exists. This query assumes **DESC sort on both columns**, a cursor holding the previous page's final values, and a matching index. If direction, null ordering, or sort fields change, the keyset condition must change accordingly; never copy this predicate blindly across arbitrary sorts.

**A cursor is not trustworthy Base64 merely because it looks opaque.** A safe design typically includes:

- Version, sort keys/values, filter hash, tenant scope, and expiry.
- Opaque encoding to clients; **HMAC/signature** or equivalent tamper protection.
- Validation that the token **matches the current request's filters, sort, and principal/tenant**.
- Independent `limit` bounds relative to `size`, rejecting ambiguous combinations of `page` and `after`.

Cursors **do not replace authorization** and do not provide snapshot isolation if sorted fields are mutated. If clients require point-in-time consistency, add a snapshot/version token model or export from a fixed source.

## 10. Navigation Links, Caching, and HTTP Semantics

An API can emit an **RFC 8288 Link**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders?page=1&size=20&sort=createdAt,desc&sort=id,desc&status=PAID>; rel="next"
Cache-Control: private, no-store

{"items":[{"id":"o-913","status":"PAID","totalMinor":150000,
           "createdAt":"2026-11-18T09:30:00Z"}],
 "page":0,"size":20,"hasNext":true}
~~~

The `next` link must preserve **validated filters/sort/size**, encode query values cleanly, and appear only when another page actually exists. Avoid building absolute URLs from untrusted `Host`/`X-Forwarded-Host`; never embed tokens in links.

HTTP caches key by **URI/query and `Vary` headers**. For tenant/user responses, use `private`/`no-store` or proper shared-cache controls to prevent mixing pages and leaking data. Mutations can leave cached pages/filters stale; `ETag`/304 does not fix offset shifts when underlying data changes.

## 11. API Errors and Problem Details for Invalid Queries

An intentionally out-of-bounds request:

~~~http
GET /api/orders?page=5&size=5000&sort=customer.password,asc HTTP/1.1
Host: api.example.test
~~~

The backend must reject before touching the database. Under this lesson's strict policy:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-collection-query",
  "title": "Invalid collection query",
  "status": 400,
  "code": "INVALID_QUERY",
  "detail": "size must be between 1 and 100."
}
~~~

**Never expose** internal column lists, SQL text, or stack traces when rejecting sorts. Valid sort fields can be published in API docs. Exceeding request quotas yields **429 Too Many Requests**, distinct from **400 for invalid parameters**. Transient DB overload can yield **503**, but never mask an input-policy violation known upfront as 503.

Illustrative `@RestControllerAdvice`:

~~~java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
class CollectionQueryErrors {
    @ExceptionHandler(InvalidCollectionQuery.class)
    ResponseEntity<ProblemDetail> badQuery(
            InvalidCollectionQuery ex) {
        ProblemDetail body = ProblemDetail.forStatusAndDetail(
            HttpStatus.BAD_REQUEST, ex.getMessage());
        body.setTitle("Invalid collection query");
        body.setType(URI.create(
            "https://api.example.test/problems/invalid-collection-query"));
        body.setProperty("code", "INVALID_QUERY");
        return ResponseEntity.badRequest()
            .contentType(MediaType.parseMediaType(
                "application/problem+json"))
            .body(body);
    }
}
~~~

Spring MVC type conversion failures like `page=abc` may route through a different handler than application exceptions; unify the **error format** across conversion, validation, and business query policy via `@ControllerAdvice`/exception handling matched to your Spring version.

## 12. OpenAPI 3.1: Modeling Repeated Query Parameters and Constraints

~~~yaml
openapi: 3.1.0
info: {title: Orders API, version: 1.0.0}
paths:
  /api/orders:
    get:
      summary: Paginated and sorted order list
      security:
        - BearerAuth: []
      parameters:
        - name: page
          in: query
          schema: {type: integer, minimum: 0, default: 0}
          description: 0-based page index; offset=page*size <= 10000
        - name: size
          in: query
          schema: {type: integer, minimum: 1, maximum: 100, default: 20}
        - name: sort
          in: query
          style: form
          explode: true
          description: >
            Repeatable sort=field,direction in priority order.
            Fields: createdAt, totalMinor, id. Direction: asc or desc.
            Max three fields, no duplicate fields.
          schema:
            type: array
            maxItems: 3
            items:
              type: string
              pattern: '^(createdAt|totalMinor|id),(asc|desc)$'
        - name: status
          in: query
          schema:
            type: string
            enum: [PAID, PENDING, CANCELLED]
      responses:
        '200':
          description: Order page (may be empty)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Invalid query
          content:
            application/problem+json:
              schema: {type: object}
        '401': {description: Unauthenticated}
        '403': {description: Not permitted to view orders}
        '429': {description: Rate limit exceeded}
components:
  securitySchemes:
    BearerAuth: {type: http, scheme: bearer, bearerFormat: JWT}
  schemas:
    OrderPage:
      type: object
      required: [items, page, size, totalElements, totalPages, hasNext]
      properties:
        items:
          type: array
          items: {$ref: '#/components/schemas/Order'}
        page: {type: integer}
        size: {type: integer}
        totalElements: {type: integer, format: int64}
        totalPages: {type: integer}
        hasNext: {type: boolean}
    Order:
      type: object
      required: [id, status, totalMinor, createdAt]
      properties:
        id: {type: string}
        status: {type: string}
        totalMinor: {type: integer, format: int64}
        createdAt: {type: string, format: date-time}
~~~

OpenAPI models `sort` as an **array with `style=form, explode=true`**, matching repeated query parameters. `page×size<=10000` is a **cross-parameter constraint** that two independent `minimum`/`maximum` rules cannot express; it needs documentation, server validation, and tests.

If the implementation supports **cursor APIs too**, separate the operations/query contracts or explicitly document **`after` and `page` as mutually exclusive**. `securitySchemes` do not replace object-level permissions; a valid token still does not mean the caller can view every order.

## 13. Testing Binding, Sorting, Security, and Query Cost

### MockMvc: Out-of-Policy Input Rejected

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.test.context.support.WithMockUser;

@SpringBootTest
@AutoConfigureMockMvc
class OrderPaginationContractTest {
    @Autowired MockMvc mvc;

    @Test
    @WithMockUser
    void invalidSizeRejected() throws Exception {
        mvc.perform(get("/api/orders")
                .param("page", "0").param("size", "5000"))
           .andExpect(status().isBadRequest())
           .andExpect(jsonPath("$.code").value("INVALID_QUERY"));
    }

    @Test
    @WithMockUser
    void unsafeSortRejected() throws Exception {
        mvc.perform(get("/api/orders")
                .param("sort", "customer.password,asc"))
           .andExpect(status().isBadRequest());
    }

    @Test
    @WithMockUser
    void negativePageRejected() throws Exception {
        mvc.perform(get("/api/orders").param("page", "-1"))
           .andExpect(status().isBadRequest());
    }
}
~~~

This is a **test skeleton** requiring fixtures, valid tenant principals, controller/service, and `spring-security-test`; not executed here. The 400 tests verify **binding/validation**, not tenant permissions or SQL correctness.

| Integration/Contract Test | What to Assert |
|---|---|
| Default with no params | Page 0 / size 20, sort `createdAt DESC, id DESC` |
| `page=abc`, size 0/101, deep offset | 400 before querying |
| Multi-level/duplicate/bad direction sort | Exact ordering or 400 |
| Tied timestamps, final page | Stable tie-breaker; empty page returns 200 |
| Two tenants / different roles | No leaked items, counts, or sensitive sort fields |
| Insert between pages / tampered cursor | Offset bounds enforced; cursor checks scope/signature |
| Expensive COUNT/filters | Query plans, timeouts, indexes, and resource limits |
| Cache/auth | Never mixes pages, filters, or tenants |

**DB integration tests** (e.g., Testcontainers/PostgreSQL) should seed tied rows, multiple tenants, and deep pages; MockMvc alone will not catch bad execution plans. Key metrics: page size/offset distributions, 400/429/503 rates, query p95/p99, scanned rows/COUNT cost, common sorts, and timeouts; keep raw queries/tokens out of high-cardinality labels.

## 14. Exercise: Course Catalog with Continuously Changing Data

API:

~~~text
GET /api/courses?page=0&size=25&sort=publishedAt,desc&status=PUBLISHED
~~~

Rows have `id,publishedAt,priceMinor,status,ownerId,tenantId`; many records share timestamps and admins insert continuously. The team plans to inject `Pageable` and call `findAll(pageable)`. Clients test `size=20000` or `sort=owner.passwordHash,asc`.

**Requirements:** (1) list four risks; (2) propose default/max size and sort allowlist; (3) write tenant-filtered SQL with tie-breaker; (4) choose among `Page`/`Slice`/cursor; (5) pick HTTP statuses for oversized page, invalid sort, unauthorized access, and empty page; (6) design six tests.

### Suggested Answer

1. **Unbounded load**, un-allowlisted sort, missing tenant predicate (BOLA), missing tie-breaker, expensive count, serializing entities leaking fields.
2. E.g., page 0, size 25 / max 100, offset <= 10000; sort allowlist `publishedAt/priceMinor/id`, direction `asc/desc`.
3. SQL:

   ~~~sql
   SELECT id, published_at, price_minor, status
   FROM courses
   WHERE tenant_id = :tenant AND status = 'PUBLISHED'
   ORDER BY published_at DESC, id DESC
   LIMIT 25 OFFSET 0;
   ~~~

4. `Slice` for "Load more," cursor/keyset for deep scrolling and frequent inserts; requires stable keys, scoped/expiring tokens, never replaces permissions.
5. Invalid size/sort: **400**; unauthorized: **403/404** per policy; valid empty page: **200 + `items=[]`**.
6. Test defaults, invalid size/page, unsafe sort, tie-breaker, tenant/role isolation, cursor tampering, concurrent inserts, and COUNT performance.

## 15. Production Checklist

- [ ] Document **0-based page**, defaults, max size/offset, and explicit reject vs. cap policy.
- [ ] Recognize `@RequestParam` belongs to Spring MVC and `Pageable` resolver to Spring Data Web; never treat binding as full authorization/validation.
- [ ] Preserve ordered repeated sort params; allowlist fields/directions, reject duplicates; append **`id` tie-breaker**.
- [ ] Apply tenant/role predicates **before paging/counting**; never pass raw SQL/entity paths or serialize sensitive entities.
- [ ] Choose `Page` when totals are needed, `Slice` for `hasNext` only, and cursor for deep scrolling and high churn.
- [ ] Verify indexes, DB timeouts, QPS/quotas, and query latency/COUNT cost.
- [ ] `next` links preserve validated filters/sorts; never trust unverified `Host`/forwarded headers.
- [ ] Cache/`Vary`/Auth never mix tenants or pages; mutations have an invalidation strategy.
- [ ] HTTP 400/401/403/429/503 and Problem Details are accurate; empty valid pages still return 200.
- [ ] OpenAPI models repeated `sort`, page size, and response DTO; MockMvc and DB integration tests cover bounds, ties, tenants, and concurrent updates.

**Conclusion:** Spring MVC turns query parameters into method arguments; **contracts, load bounds, sort allowlists, tenant authorization, and testing** determine whether a pagination endpoint is correct and safe. `Pageable` accelerates wiring without replacing any of these guarantees.

### Foundational References

- **Spring Framework — Spring MVC:** `@RequestParam`, conversion, `ProblemDetail`.
- **Spring Data Commons/JPA:** `Pageable`, `Page`/`Slice`, Web Support, sorting, count queries.
- **RFC 9110, RFC 8288, RFC 9457:** HTTP, Link, Problem Details.
- **OpenAPI 3.1:** query params `style=form`/`explode=true`, schemas, and security.
