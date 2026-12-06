# Page Size Limits and the Cost of Counting Total Items

## 1. Why is pagination more than just adding `page` and `size`?

REST APIs returning resource collections normally support filtering, sorting, and pagination so clients do not have to load all data at once. For instance, an order service exposes:

```http
GET /orders?status=PAID&page=0&size=20 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

In many Java/Spring apps, implementation looks simple: accept `Pageable` and return `Page<Order>`. Yet two easily overlooked decisions heavily affect the system:

1. **How many items may a single request fetch at most?** If a client requests `size=1000000`, the server can exhaust memory, database resources, bandwidth, and serialization time.
2. **Do you really need to count total items?** Returning `totalElements` and `totalPages` can trigger a `COUNT(*)` query across all matching rows even when the client only needs the first 20 items.

Combining page queries and count queries can spike API latency, raise infrastructure cost, and hurt stability at scale. Good design balances **pagination UX**, **total accuracy**, **authorization**, **database cost**, and **scalability**.

This lesson belongs to the **Collection Queries** chapter of the **INTEGRATION_API_REST** module. Concepts apply directly when designing resources, URIs and HTTP contracts, filtering/sorting, caching, API error codes, OpenAPI, authentication, authorization, and tests in Java/Spring or equivalent stacks.

### Learning outcomes

After studying this lesson, you will be able to:

- Define `default page size`, `maximum page size`, and policies for invalid values.
- Explain the costs of `LIMIT/OFFSET`, `COUNT(*)` queries, and sorting/filtering.
- Choose between **Page**, **Slice/hasNext**, and **cursor/keyset pagination** for business needs.
- Design API contracts when `totalItems` is required, optional, approximate, or omitted.
- Implement limits and deterministic pagination in Spring Data while protecting tenant access scopes.
- Measure performance, test pagination boundaries, and recognize anti-patterns that overload systems.

## 2. Mental model: one page query and one count query

An order screen showing **20 rows and a "Next" button** usually needs to answer two questions:

1. Which orders belong on the current page?
2. Is there at least one more item after this page?

If the UI also displays "Total 2,483 orders" and jumps to the last page, the API needs a third piece of information:

3. **Exactly how many** items match the filter at a meaningful point in time?

Those two pieces of information can require very different amounts of work.

```mermaid
flowchart TD
  C[GET /orders?size=20&page=0] --> A[Validate scope + size + filter + sort]
  A --> Q[Query page data: ORDER BY, LIMIT/OFFSET]
  Q --> D[(Database)]
  A --> T{Does client need exact total?}
  T -->|No| S[Fetch size + 1 records to compute hasNext]
  T -->|Yes| K[Run COUNT query with same auth scope and filters]
  K --> D
  Q --> R[Return items and metadata]
  S --> R
  K --> R
```

*This diagram depicts alternative strategies, not three queries always executed simultaneously. With `Slice`, the page query itself fetches `size + 1` records in a single query.*

### SQL example

Page query:

```sql
SELECT id, created_at, status, total_minor
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 0;
```

If a total is needed:

```sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status;
```

The first query needs only **20 results** after filtering and sorting. The second must **determine the count of every matching item**. With proper indexes and plans, databases can optimize both; however, `COUNT(*)` often traverses many matching rows or index entries, especially with complex filters or frequent writes.

**`LIMIT 20` does not limit `COUNT(*)` to 20 items.** That is the core difference between "fetch one page" and "count everything".

## 3. Choosing page size: default, minimum, and maximum

A pagination contract should publish:

| Property | Meaning | Illustrative example |
|---|---|---|
| `page` | Page index; 0-based vs. 1-based must be explicit | 0-based |
| `size` | Max items requested per page by client | 20 |
| `defaultSize` | Item count when client omits `size` | 20 |
| `minSize` | Minimum accepted value | 1 |
| `maxSize` | Hard cap enforced on server | 100 |
| `maxPageIndex` or offset cap | Guardrail avoiding ultra-deep offsets if needed | Per endpoint type |
| `sort` | Result order, requiring allowlist and trailing tie-breaker | `createdAt,desc` then `id,desc` |

**20 and 100 are illustrative design numbers**, not universal REST limits. Proper page size depends on record payload size, query complexity, callers, SLOs, and cost.

### Why is a hard cap required?

Consider an endpoint returning JSON records averaging 4 KB:

- At `size=20`, raw list payload is roughly 80 KB before envelope and HTTP overhead.
- At `size=1000`, roughly 4 MB.
- At `size=100000`, roughly 400 MB before object allocation, collection, serialization, and buffer overhead.

These numbers are simple multiplications, ignoring compression or actual size variance, yet demonstrate why clients cannot pick unbounded `size`. Oversized requests also trigger lock contention, memory pressure, GC pauses, timeouts, and cross-tenant disruption.

**Limits must be enforced server-side** after parsing the request and before calling repositories/databases. Putting `maximum: 100` in OpenAPI or restricting a UI dropdown does not protect the API.

### Two policies when clients exceed the cap

| Policy | Behavior for `size=500` when max is 100 | Pros | Trade-offs |
|---|---|---|---|
| **Reject** | `400 Bad Request` with code `INVALID_PAGE_SIZE` and `maxAllowedSize: 100` | Clear contract, catches misconfigured clients early | Clients must fix their requests |
| **Clamp** | Return at most 100 items and report `effectiveSize: 100` | Tolerant for some legacy clients | Easy to confuse clients thinking they got 500; must be documented clearly |

Both can be reasonable when documented. This lesson uses **reject**, so clients immediately see invalid `size`. Never silently clamp while still returning `size: 500` in metadata or computing `nextPage` from 500; that breaks pagination.

Example:

```http
GET /orders?size=500 HTTP/1.1
```

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/invalid-page-size",
  "title": "Invalid page size",
  "status": 400,
  "code": "INVALID_PAGE_SIZE",
  "detail": "size must be between 1 and 100.",
  "maxAllowedSize": 100
}
```

### Which values must be validated?

- Missing `size` → apply default value.
- `size=0` or negative → reject if the contract specifies minimum size 1.
- `size` above max → reject or clamp per published policy.
- `size=abc` or integer overflow → parameter error, typically `400`.
- `page < 0` → `400` if 0-based.
- Huge `page` → check `page × size` overflow and depth cap; suggest cursors where needed.
- Unsupported `sort` → `400` instead of interpolating client column names into SQL.
- `size` paired with `cursor` → define a consistent contract; some APIs disallow changing `size` mid-cursor.

**Never use `429 Too Many Requests` to reject an oversized `size`.** `429` is for rate limiting; invalid request parameters fit `400` in the sample contract.

## 4. Size caps do not replace overall resource limits

An API with `maxSize=100` can still overload if it receives thousands of requests per second, each joining many tables. Combine:

1. **Rate limiting** per principal/tenant/API with `429` and `Retry-After` when appropriate.
2. **Timeouts/deadlines** on queries and requests, with proper cancellation handling.
3. **Concurrency limits** for expensive queries to keep one group of clients from exhausting the connection pool.
4. **Excluding heavy fields** in collection responses; use lightweight projections/DTOs rather than full entities and associations.
5. **Indexes and query plans** aligned with common filters and sorts.
6. **Depth caps** when using offset; prefer cursors for deep scanning.
7. **Monitoring** latency, rows scanned/returned, DB CPU, I/O, count query time, and saturation.

Do not turn list requests into bulk data exports. When downloading millions of records is genuinely needed, use **asynchronous export jobs** with authorization, quotas, status tracking, and dedicated lifecycles:

```text
POST /order-exports        -> 202 Accepted + Location: /order-exports/job-17
GET  /order-exports/job-17 -> 200 with job status
GET  /order-exports/job-17/download -> download file when ready and authorized
```

## 5. Offset pagination: simple, yet know deep-page costs

Offset pagination commonly uses:

```text
GET /orders?page=0&size=20
GET /orders?page=1&size=20
GET /orders?page=2&size=20
```

With 0-based pages:

\[
\text{offset} = \text{page} \times \text{size}
\]

For instance, page 10,000 with size 100 has offset **1,000,000**. The database typically still has to locate and skip many preceding rows to reach deep pages, depending on indexes, filters, and query plans. `LIMIT 100` does not make a million-row offset automatically cheap.

### Deterministic ordering is required

This is insufficient:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC
LIMIT 20 OFFSET 20;
```

Multiple orders can share `created_at`. Sorting only by timestamp leaves ties unordered, causing duplicates or skips across pages even on static data.

Add a unique tie-breaker:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 20;
```

Adding `id` as a tie-breaker establishes **deterministic ordering on an unchanging dataset**. Still, if new orders arrive, old orders are deleted, or sort attributes change between requests, offset positions shift. Thus offset pagination can still duplicate or skip items under concurrent mutations.

### When does offset fit?

- Small datasets or bounded page depths.
- UIs needing specific numbered pages with infrequent data changes.
- Bookmarkable URLs/query strings jumping directly to a page.
- Cases needing `totalPages` where COUNT cost is accepted and controlled.
- Queries executed against a consistent snapshot or where strict cross-page item completeness is unneeded.

Do not assume offset is the right default for activity feeds, event logs, or continuously mutating data.

## 6. Cursor/keyset pagination: suited for deep pages

Cursor pagination tracks **the position of the last read record**, instead of asking the database to skip millions of rows.

Suppose the list sorts by `created_at DESC, id DESC`. After page 1, the server issues a cursor bound to the last row's values. The next query fetches records **following that pair**:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (
       created_at < :cursorCreatedAt
       OR (created_at = :cursorCreatedAt AND id < :cursorId)
  )
ORDER BY created_at DESC, id DESC
LIMIT :sizePlusOne;
```

With an index supporting filters and ordering, keyset typically avoids scanning and skipping huge row counts. Speed still depends on selectivity, indexes, filters, and actual execution plans.

### Illustrative cursor contract

```http
GET /orders?status=PAID&size=20 HTTP/1.1
```

```json
{
  "items": [
    {"id":"o-101","createdAt":"2026-11-18T09:10:00Z"},
    {"id":"o-100","createdAt":"2026-11-18T09:00:00Z"}
  ],
  "page": {
    "size": 20,
    "hasNext": true,
    "nextCursor": "opaque-token-from-server"
  }
}
```

`nextCursor` here is an illustrative placeholder. Real cursors should be **opaque to clients**, storing or encoding needed state safely; never let clients modify `tenantId`, sort, filter, or pagination direction.

A cursor normally binds:

- **Filters and sort order** active when issued.
- **Verified permission/tenant scope**, plus re-checking permissions on reuse.
- **Position keys** (e.g., timestamp + ID) and traversal direction.
- **Token version** and expiration if TTLs are enforced.
- **Integrity protection** (e.g., signed tokens) or server-side token storage when tokens hold editable data.

Never treat client-sent cursor fields as an authority source. The server must enforce authorization on the active request.

### Cursor trade-offs

| Strengths | Limitations |
|---|---|
| Efficient deep traversal with proper indexes | Inconvenient for "jump directly to page 500" |
| Avoids large offset penalties | Requires cursor design, lifecycle, and security checks |
| Reduces duplicates/skips from head inserts | Does not guarantee a multi-request snapshot; rows can still be updated or deleted |
| Typically omits `totalPages` | UI must use "Next" or infinite scrolling |

**Cursor/keyset does not equal snapshot isolation.** When exporting an exact complete dataset at a cutoff timestamp is required, use snapshots, watermarks, export jobs, or dedicated consistency mechanisms.

## 7. Where does the cost of COUNT(*) come from?

Many developers see a response like:

```json
{
  "items": [{"id":"o-101"},{"id":"o-100"}],
  "page": 0,
  "size": 20,
  "totalElements": 2483754,
  "totalPages": 124188
}
```

and assume `totalElements` comes for free. In reality, computing an exact count matching filters and permissions often requires a **separate query**, especially on large datasets.

### Factors making COUNT expensive

| Factor | Impact |
|---|---|
| **Matching row count** | Counting many rows/index entries increases I/O and CPU; page `LIMIT` does not cap COUNT |
| **Complex filter conditions** | Expressions, joins, subqueries, or functions can prevent index usage |
| **1-to-many JOINs** | One order produces multiple joined rows; counting orders requires `COUNT(DISTINCT order.id)` |
| **Tenant/user authorization** | COUNT must apply identical policies, potentially adding joins/exists; never count unauthorized rows |
| **Frequent data changes** | DB must check MVCC visibility and maintain indexes; cached totals go stale quickly |
| **Concurrency** | Many clients concurrently asking for totals multiplies COUNT load |
| **Database engine and statistics** | Index-only scans, partition pruning, optimizer choices, and isolation change cost |
| **Unnecessary sorting** | Count queries should omit pointless `ORDER BY`; query builders must optimize properly |

It is inaccurate to claim `COUNT(*)` **always** full-scans a table or always has identical complexity. On small tables, well-indexed/partitioned data, or pre-aggregated summary tables, counts can be cheap. Yet **never assume it is cheap** under arbitrary filters and multi-tenancy.

### Counting across joins requires knowing the counted unit

Wrong if intending to count orders:

```sql
SELECT COUNT(*)
FROM orders o
JOIN order_items i ON i.order_id = o.id
WHERE o.tenant_id = :tenantId;
```

An order with 4 items gets counted 4 times. Depending on business rules, use:

```sql
SELECT COUNT(DISTINCT o.id)
FROM orders o
JOIN order_items i ON i.order_id = o.id
WHERE o.tenant_id = :tenantId;
```

Or rewrite with `EXISTS`/a root-table query to avoid multiplying rows when merely checking whether an order has matching items. `COUNT(DISTINCT)` adds CPU/memory overhead, so check execution plans on representative data.

### Exact totals are not always immutable

Across multi-request pagination:

1. Client reads page 1 with `totalItems = 2483754`.
2. Orders are created, deleted, or permissions change.
3. Client fetches page 2; the new count differs.

Even within **the same request**, if the page query and count query run on two different statement-level snapshots depending on DB isolation, `items` and `totalItems` may slightly disagree. `@Transactional(readOnly = true)` **does not automatically establish one shared snapshot** on every database and isolation level. If strict consistency is needed, pay the cost of snapshot isolation or redesign accordingly.

## 8. Only need "is there a next page?": the `size + 1` technique

To determine whether at least one item follows the current page, request **`size + 1` rows** from the database under identical permissions, filters, and ordering:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT 21 OFFSET :offset;
```

With `size=20`:

- If 21 rows return, send only **20** items in the response and set `hasNext = true`.
- If 20 or fewer rows return, set `hasNext = false` within the executed query scope.
- No total count across the entire dataset is needed.

The 21st record serves solely to detect the next page; never include it in `content` when the contract promises at most 20 items.

### Comparing Page and Slice

| Property | `Page<T>` in Spring Data | `Slice<T>` in Spring Data |
|---|---|---|
| Current page content | Yes | Yes |
| `hasNext()` | Yes | Yes |
| `getTotalElements()` | Yes | No |
| `getTotalPages()` | Yes | No |
| COUNT query | Usually needed for total; framework may skip in specific cases | Typically avoids COUNT, fetching an extra element to detect next |
| Best suited for | UIs genuinely needing total and page counts | Infinite scrolling, next/previous, large datasets |
| Trade-off | Count query can be expensive | Cannot determine the last page number from this metadata |

`Slice` fits whenever clients need only `hasNext` without displaying `totalItems`. Never fetch a `Page` and then strip `totalElements` from JSON: if the repository ran the count query, you already paid the cost.

### Do not confuse `hasNext` with totals or "a page forever available"

`hasNext=true` only states that at query time, at least one further item matched filters, sort, and permissions. It does not guarantee that item will still exist when the client sends the next request. Inserts, deletes, and status transitions affect subsequent results.

## 9. Designing response contracts without totals

Example response for `GET /orders?page=0&size=20`:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-cache
```

```json
{
  "items": [
    {"id":"o-101","status":"PAID"},
    {"id":"o-100","status":"PAID"}
  ],
  "page": {
    "number": 0,
    "size": 20,
    "hasNext": true,
    "nextPage": 1
  }
}
```

This is an **illustrative schema** with a shortened item array; in real responses, `hasNext=true` is emitted only when the query confirms more items follow, not just because two elements are shown.

For a valid collection matching zero items:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[],"page":{"number":0,"size":20,"hasNext":false}}
```

Returning `200` with an empty collection is appropriate; do not use `404` merely because a filter matched zero rows.

### Defining clear navigation contracts

Choose one style:

- `page.number`, `page.size`, `page.hasNext`, and `page.nextPage` for offset.
- `page.size`, `page.hasNext`, and `page.nextCursor` for cursor.
- Standard `Link: <...>; rel="next"` header or `links.next` when using HATEOAS or pre-built URLs.

Emit `nextPage`/`nextCursor` only when a next page exists; if emitting `null` instead of omitting the field, document it clearly. Preserve all active filters and sorts in next-page URLs. Never let link generation drop tenant/authorization predicates or alter filters across pages.

## 10. When should you provide an exact total?

`totalItems` is valuable for:

- Business tables showing "Viewing 1–20 of 2,483 records".
- Jumping to the last page or an arbitrary page number.
- Authorized admin reports with controlled query loads.
- Workflows verifying exact counts against a defined snapshot.

If business needs require an exact total, do not simply delete the field for speed. **Define requirements and measure costs**:

1. Which filter and authorization scopes must the exact total reflect?
2. How fresh must it be?
3. Must it match `items` within the exact same snapshot?
4. Can the UI load the total asynchronously/separately?
5. At millions of rows, can counts be cached/maintained along appropriate dimensions?
6. Is there a threshold or timeout at which count requests must be rejected?

### Optional on-demand `includeTotal`

```text
GET /orders?status=PAID&size=20
GET /orders?status=PAID&size=20&includeTotal=true
```

Default response:

```json
{
  "items": [{"id":"o-101"}],
  "page": {"size":20,"hasNext":true}
}
```

When total is requested and permitted:

```json
{
  "items": [{"id":"o-101"}],
  "page": {
    "size":20,
    "hasNext":true,
    "totalItems":2483754,
    "totalAccuracy":"EXACT"
  }
}
```

This is an **illustrative contract**, not a mandatory REST format. The server must document that **COUNT is skipped by default** and runs only when `includeTotal=true`. If counting is too costly for a given filter, restrict the flag per endpoint/role or offer a dedicated reporting flow; never return an approximation labeled `EXACT`.

### When to use a separate count endpoint?

A dedicated endpoint or job for totals helps when:

- COUNT costs significantly more than the page query.
- Totals are computed asynchronously and clients accept delayed arrival.
- Counts can be cached by filter/tenant/time window.
- Aggregate numbers require separate authorization or quota policies.

If exposing `GET /orders/count?status=PAID`, define consistency, filters, auth, and caching equivalent to `GET /orders`; this is **one design option**, not a REST requirement.

## 11. Approximate totals, lower bounds, and count metadata

Not every count needs to be exact. Options:

| Total type | Meaning | UI example | What must be published |
|---|---|---|---|
| **EXACT** | Counted exactly over the defined dataset/snapshot | "2,483 orders" | Timestamp/scope and consistency level |
| **APPROXIMATE** | Estimated from statistics, caches, or probabilistic structures | "About 2.5k orders" | Estimation source, timestamp, and error margin if known |
| **LOWER_BOUND** | At least N items are known to exist | "At least 1,000 results" | Why only a lower bound is provided |
| **UNAVAILABLE** | Not computed or not permitted to disclose | Only "Next" button | Never infer as 0 |

Example response with explicit metadata:

```json
{
  "items": [{"id":"o-101"}],
  "page": {"size":20,"hasNext":true},
  "total": {
    "value": 2500000,
    "accuracy": "APPROXIMATE",
    "computedAt": "2026-11-18T08:00:00Z"
  }
}
```

**Never display `2,500,000` as an exact figure** when derived from estimated statistics. `computedAt` does not turn an approximation into an exact count. An omitted `total` differs from `total.value = 0`: clients must distinguish them.

### Estimates must match the scope

Table-wide estimates are meaningless when clients filter by tenant, role, date window, or search query. Never take global table stats and present them as the total for `tenantId=A AND status=PAID` without scoped estimation and permission checks.

Maintaining counters per `tenant + status` via events or materialized views lowers read cost by shifting cost to **writes, reconciliation, out-of-order/duplicate event handling, and lag**. That is a data engineering trade-off, not "free counting".

## 12. COUNT queries and database indexes

Actual performance must be measured; never assert any single index guarantees both lists and counts are cheap.

Common workload example:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :size;
```

Candidate index:

```sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
```

This index can speed up tenant/status filtering and chronological ordering. However:

- Filters omitting `status` may work better with a `tenant_id, created_at` index prefix.
- Selecting many non-indexed columns can trigger extra heap/table fetches.
- Additional indexes raise write/update cost, storage usage, and maintenance overhead.
- Under skewed data distributions, optimizers may switch plans; test on representative data.
- An index helping list queries does not automatically make COUNT fast, particularly when COUNT visits many entries, joins, or checks row-level policies.

### How to verify costs

Use your database's query inspection tools (e.g., `EXPLAIN (ANALYZE, BUFFERS)` in PostgreSQL or equivalent) **in a test environment with representative data**. Inspect:

1. First-page and deep-page latency.
2. COUNT latency under identical filters/auth.
3. Rows scanned vs. rows returned, I/O, and cache hit ratios.
4. Tied timestamps, rare filters, and common filters.
5. Concurrent load across multiple users/tenants.
6. Index impact on write throughput and operational cost.

Avoid running heavy load tests or high-I/O `EXPLAIN ANALYZE` directly on production without an operational plan.

## 13. Keeping filters, sorting, and authorization aligned

A multi-tenant API must never return a total count including records the caller lacks permission to view.

Wrong:

```sql
-- Page query filtered by tenant
SELECT id FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT 20;

-- Whole-table COUNT: leaks other tenants' data volume
SELECT COUNT(*) FROM orders;
```

Properly scoped:

```sql
SELECT COUNT(*)
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status;
```

Adding `tenant_id` alone is still insufficient when permissions depend on order owner, role, group, or RLS rules. **Page queries and count queries must enforce identical access filters and business predicates.**

For example, if a user sees only orders from their assigned branch, the count query must include that same branch constraint, not just tenant. Database row-level security can reinforce this, yet still requires testing connection contexts, policies, service-account roles, and count query behavior.

### Protecting from request entry

- Derive tenant from **verified authenticated identity**, never trusting client-declared `tenantId` parameters without explicit authorization.
- Allowlist sort/filter fields; never interpolate raw SQL column names or expressions.
- Bound filter condition counts, search lengths, and expensive filter combinations.
- Return `total` only when policies permit disclosing resource counts.
- For sensitive endpoints, apply `Cache-Control: private`/`no-store` as needed and include permission scope in cache keys.
- Re-check authorization when decoding cursors, especially if permissions were revoked after page 1.

## 14. Implementing page size and Slice in Java/Spring

### 14.1 Controller validating inputs before calling the service

Illustrative Spring MVC/Spring Data example. `OrderQueryService`, `OrderView`, and authentication mapping are application-defined:

```java
import java.util.List;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.domain.Sort;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;

record OrderSliceResponse(
    List<OrderView> items,
    int page,
    int size,
    boolean hasNext
) {}

@RestController
@RequestMapping("/orders")
class OrderQueryController {
    private static final int DEFAULT_SIZE = 20;
    private static final int MAX_SIZE = 100;
    private static final int MAX_PAGE_INDEX = 1000;

    private final OrderQueryService service;

    OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    OrderSliceResponse list(
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(required = false) String status,
            Authentication authentication) {

        if (size < 1 || size > MAX_SIZE) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST,
                "size must be between 1 and " + MAX_SIZE);
        }
        if (page < 0 || page > MAX_PAGE_INDEX) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "page is outside supported range");
        }

        Pageable pageable = PageRequest.of(page, size,
            Sort.by(Sort.Direction.DESC, "createdAt")
                .and(Sort.by(Sort.Direction.DESC, "id")));

        Slice<OrderView> result =
            service.findVisibleOrders(authentication, status, pageable);

        return new OrderSliceResponse(
            result.getContent(), page, size, result.hasNext());
    }
}
```

**Explanation and limitations of the code:**

- `MAX_SIZE` and `MAX_PAGE_INDEX` are **illustrative bounds**; tune them to your SLOs and data.
- `DEFAULT_SIZE` in the example states the default value; when using annotation `defaultValue="20"`, avoid maintaining two diverging config sources in real implementations.
- Spring rejects some unparseable arguments automatically, yet Problem Details contracts should be wired through centralized exception handling for consistency.
- `authentication` provides verified identity; the service must **derive effective tenant/permissions** rather than reading untrusted inputs.
- `Sort` is locked to two server-approved fields; any client `sort` parameter requires allowlisting plus an `id` tie-breaker.
- `MAX_PAGE_INDEX` prevents ultra-deep offsets here; offer cursor or export APIs for deep scanning.
- `Slice<OrderView>` needs no total and normally skips COUNT; ensure the service/repository genuinely fetches a `Slice` instead of calling `Page` and discarding metadata.

### 14.2 Repository returning Slice to skip unneeded counts

```java
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Slice;
import org.springframework.data.jpa.repository.JpaRepository;

interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    Slice<OrderEntity> findByTenantIdAndStatus(
        String tenantId, String status, Pageable pageable);
}
```

The service extracts tenant from the verified security context, validates allowed filters, queries the repository, and maps `OrderEntity` to DTOs. Example service logic:

```java
Slice<OrderView> findVisibleOrders(
        Authentication authentication, String status, Pageable pageable) {

    String tenantId = tenantResolver.requiredTenant(authentication);
    String effectiveStatus = status == null ? "PAID" : validateStatus(status);

    return repository.findByTenantIdAndStatus(
            tenantId, effectiveStatus, pageable)
        .map(orderMapper::toView);
}
```

This is a **service sketch**, not a standalone runnable file; `tenantResolver`, `repository`, `orderMapper`, and `validateStatus` must be implemented, and defaulting `status` depends on business rules. Here, absent `status` defaults to `PAID`; if the API needs **all statuses**, branch the query appropriately instead of silently forcing this default.

### 14.3 When Page is genuinely needed

Once the UI confirms an exact total is required, you can use:

```java
Page<OrderView> result =
    repository.findByTenantIdAndStatus(
        tenantId, status, pageable
    ).map(orderMapper::toView);

long totalItems = result.getTotalElements();
int totalPages = result.getTotalPages();
```

This assumes the repository exposes a matching method returning `Page<OrderEntity>`; you **cannot** assign a `Page` from a method declared to return `Slice` as above. Real applications define a dedicated `Page` method or pick the right repository/query design.

`Page` normally requires totals and can trigger COUNT queries. Measure how many SQL queries the framework/DB actually issues, their costs, and when counts are optimized away; never assume returning `totalElements` always implies exactly two queries.

## 15. Handling optional totals without running COUNT on every request

Service design when UIs need totals only occasionally:

```text
GET /orders?size=20&includeTotal=false
    -> run page + 1 query
    -> return items, hasNext

GET /orders?size=20&includeTotal=true
    -> verify permission to request total if applicable
    -> run page query + matching count query
    -> return items, hasNext, totalItems, and accuracy
```

Illustrative pseudocode:

```text
function listOrders(auth, filters, page, size, includeTotal):
    validatePageAndSize(page, size)
    scope = authorizedScope(auth, filters)
    itemsPlusOne = queryPage(scope, offset=page*size, limit=size+1)
    hasNext = length(itemsPlusOne) > size
    items = first(itemsPlusOne, size)

    result = {items, page: {number: page, size, hasNext}}
    if includeTotal:
        assertCanRequestExactCount(auth, scope)
        total = countMatchingRows(scope)
        result.page.totalItems = total
        result.page.totalAccuracy = "EXACT"
    return result
```

In production, guard against **data race conditions** between `queryPage` and `countMatchingRows` if the contract promises a unified snapshot, while bounding timeouts, quotas, and load amplification. If counting fails, define the error contract: fail the whole request, return the page with total omitted plus warning, or compute totals asynchronously. Never silently set `totalItems=0` when counting failed.

## 16. Keeping metadata consistent and usable

Common names include `totalElements`, `totalItems`, `totalCount`, and `totalPages`. Choose one consistent naming convention and document it.

### Define every field's exact meaning

| Field | Meaning | Pitfall to avoid |
|---|---|---|
| `size` | Max items allowed on the returned page per contract | Confusing with actual returned item count |
| `returnedCount` | Actual item count on this page (if included) | Confusing with total across all pages |
| `pageNumber` | Page index when using offset | Failing to publish 0-based vs. 1-based |
| `hasNext` | At query time, more items exist after this page | Treating as a permanent future guarantee |
| `nextCursor` | Continuation token for next slice | Letting clients tamper with tenant/filter |
| `totalItems` | Matching items within defined scope/point in time | Using global totals ignoring permissions/filters |
| `totalAccuracy` | EXACT/APPROXIMATE/LOWER_BOUND | Labeling an estimate as EXACT |
| `totalComputedAt` | Timestamp when count was computed or captured | Failing to disclose staleness |

Example: `size=20`, yet the final page has only 7 items. `returnedCount=7` is the items returned, while `totalItems` might be 47 if counted exactly. Returning `size=7` when the client requested 20 misleads clients into thinking the server lowered page size.

When counts are not requested, **omit `totalItems`** or represent it as "unavailable" rather than returning `0`. Zero means the dataset is genuinely empty.

## 17. Publishing limits and response shapes in OpenAPI

Illustrative OpenAPI 3.1 excerpt:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    get:
      summary: List accessible orders
      parameters:
        - name: page
          in: query
          required: false
          schema:
            type: integer
            minimum: 0
            maximum: 1000
            default: 0
        - name: size
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: status
          in: query
          required: false
          schema:
            type: string
        - name: includeTotal
          in: query
          required: false
          schema:
            type: boolean
            default: false
      responses:
        "200":
          description: Result page
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrderList"
        "400":
          description: Invalid pagination parameters
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"

components:
  schemas:
    OrderList:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          items:
            $ref: "#/components/schemas/Order"
        page:
          type: object
          required: [number, size, hasNext]
          properties:
            number:
              type: integer
            size:
              type: integer
            hasNext:
              type: boolean
            totalItems:
              type: integer
              format: int64
              minimum: 0
              description: Included only when includeTotal=true and supported
            totalAccuracy:
              type: string
              enum: [EXACT, APPROXIMATE, LOWER_BOUND]
```

This is an **excerpt**: define `Order`, `Problem`, security schemes, and remaining responses in the full OpenAPI spec. Importantly, `maximum:100` in the schema only informs clients and tooling; the controller/service **must enforce that limit at runtime**.

For cursor APIs, specify the `cursor` parameter and omit or restrict `page` per contract, returning string `nextCursor`. Never publish an OpenAPI spec describing offset while the implementation silently switches to cursors.

## 18. Caching and counting costs

Caching reduces repeated list and count queries, yet changes assumptions about **data freshness and scope**.

### Caching page data

Cache keys must consider at least:

- URI/path, filters, sort, `page/size` or cursor.
- Tenant/principal/permissions whenever data is non-public.
- Freshness policies and ETags for conditional GET.
- Data version or invalidation hooks when needed.

A response might use:

```http
HTTP/1.1 200 OK
Cache-Control: private, no-cache
ETag: "orders-tenantA-query-v12"
Content-Type: application/json
```

`private, no-cache` allows private caches to store the response while requiring revalidation before reuse; it does not mean "never store". To **forbid storage**, use `no-store` per security needs. Collection ETags must reflect reliable query content/versions; never emit a dummy `v12` string that fails to change when the list mutates.

### Caching counts

Counts for popular filters can be cached with short TTLs or event-driven invalidation, keeping in mind:

- Totals can become **stale** relative to page items.
- Cache keys missing tenant/permissions leak counts.
- Filter/sort combinations may be too numerous, lowering cache hit rates.
- Invalidation and count reconciliation add operational overhead.

If returning cached totals, specify whether they remain **EXACT as of a known snapshot** or are stale/estimated. Never label a count as exact current truth after underlying data has changed without reconciliation.

## 19. Observability: measuring list queries and count queries separately

A `GET /orders` endpoint with 900 ms p95 does not reveal whether the bottleneck is page retrieval, total counting, DTO mapping, or serialization. Separate metrics and traces by stage.

| Metric | Question answered |
|---|---|
| `http_server_requests_seconds` per route | How long do callers wait? |
| `collection_page_query_duration` | How long does fetching page items take? |
| `collection_count_query_duration` | How much latency does COUNT add? |
| `count_requested_ratio` | What fraction of requests actually ask for totals? |
| `page_size_requested/effective` histogram | How many items do clients usually request? |
| `offset_depth` or cursor traversal depth | Are requests hitting abnormally deep pages? |
| DB scanned/returned rows, buffer hits | Are queries and indexes efficient? |
| `429`, timeouts, DB connection saturation | Are there signs of overload or abuse? |

**Never attach user IDs, order IDs, raw filters/cursors, or unbounded tenant IDs as high-cardinality metric labels.** Use route templates, pagination mode, bucketed size/offset ranges, and normalized error codes; enforce security policies on detailed traces.

### Suggested performance experiments

Use representative data—1 million or 10 million records, or volumes matching your product—and benchmark:

1. Page 1 with sizes 20/50/100, with and without totals.
2. Deep offsets with the same filters.
3. Cursors over the same sort and indexes if supported.
4. Simple COUNT vs. COUNT with joins/permission predicates.
5. Concurrent tenants using common and rare filters.
6. Concurrent read and write load to measure total-count consistency.

1 million and 10 million are **illustrative test scales**; no universal threshold fits every project.

## 20. Contract testing pagination in Java/Spring

### Test matrix

| Scenario | Expected |
|---|---|
| Omit `size` | Applies published default |
| `size=1` and `size=100` | Accepted within bounds |
| `size=0`, `size=-1`, `size=101` | `400` per this example's rejection policy |
| `size=abc` | `400` on parse failure |
| `page=-1` or above `maxPageIndex` | `400` |
| Empty page | `200` with `items=[]`, `hasNext=false` |
| Exact `size` records | `hasNext` comes from fetching one extra row, not guessed from item count |
| `size+1` records | Returns exact `size` items, `hasNext=true` |
| Two records sharing `createdAt` | Order stays deterministic via `id` |
| Total not requested | Omits `totalItems`; repository runs no unexpected COUNT |
| `includeTotal=true` | Total uses identical filters/permissions and accurate accuracy tag |
| Cross-tenant query | Never sees another tenant's items or counts |
| Tampered cursor / changed filter | Rejected or handled safely per contract |
| Concurrent writes/deletes | Never promises stable totals or snapshots unless contract guarantees them |

### MockMvc assertions

Examples assume `mockMvc`, test fixtures, and wired services:

```java
mockMvc.perform(get("/orders").param("size", "101"))
    .andExpect(status().isBadRequest());

mockMvc.perform(get("/orders")
        .param("page", "0")
        .param("size", "20"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.page.size").value(20))
    .andExpect(jsonPath("$.page.hasNext").isBoolean())
    .andExpect(jsonPath("$.page.totalItems").doesNotExist());

mockMvc.perform(get("/orders")
        .param("page", "-1"))
    .andExpect(status().isBadRequest());
```

Supplement with repository or real-query checks verifying:

- Default `Slice` flows run zero COUNT queries.
- Counts apply identical filters and authorization as item queries.
- Final pages compute `hasNext` accurately when item counts equal or fall below `size`.
- Returned rows never exceed max size even on crafted requests.
- Latency stays within SLO when many requests hit boundary sizes.

If interceptors, custom resolvers, or gateways process pagination, test **the full HTTP stack**, not just a standalone parameter-validation function.

## 21. Common anti-patterns

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Accepting arbitrary `size` from clients | OOM, timeouts, DB overload | Enforce default/min/max validation server-side |
| Using `Page<T>` on every endpoint | Runs unnecessary COUNT queries | Use `Slice<T>` when only `hasNext` is needed |
| Returning `totalItems=0` when uncounted | Clients misread as empty set | Omit field or mark unavailable explicitly |
| Presenting approximate counts as exact | UI makes wrong decisions | Attach accuracy label and timestamp/scope |
| COUNT skipping authorization/tenant checks | Leaks data scale, wrong counts | Share authorization filters with list queries |
| `ORDER BY created_at` without tie-breaker | Duplicate/skipped items across pages | Append a unique tie-breaker key |
| Offsetting millions of rows | Massive scan/skip latency | Cap depth or switch to cursor |
| Interpolating sort fields into SQL | Injection or unsupported sorts | Allowlist and map to approved fields |
| Keeping pointless `ORDER BY` in count query | Wasted compute | Strip ordering and optimize count queries |
| COUNT across 1-to-many joins without deduplication | Inflated counts | Use `COUNT(DISTINCT)` or better query shape |
| Caching global totals across tenants | Wrong numbers, data leaks | Scope cache keys and policies by permissions |
| Silently clamping `size` without reporting effective value | Clients miscalculate pages | Reject or explicitly report effective size |
| Measuring latency only on page 1 | Misses deep offsets and costly COUNTs | Benchmark across page depths, filters, and sizes |
| Returning `429` for invalid size | Misuses HTTP semantics | Return `400` with Problem Details |
| Letting clients alter cursors to switch tenants | Cross-tenant data exposure | Enforce token integrity and per-request authorization |

## 22. Practice exercise: optimizing an order search REST API

### Context

An `orders` table holds 8 million multi-tenant records. Users can filter by `status`, creation date range, and sort newest first. Two client screens exist:

- **Mobile app order list**: loads 20 orders at a time with a "Load more" button.
- **Admin dashboard**: supports advanced filters, shows per-tenant totals, and jumps to specific numbered pages.

Current backend:

```java
@GetMapping("/orders")
public Page<OrderEntity> list(Pageable pageable) {
    return orderRepository.findAll(pageable);
}
```

### Issues to identify

1. `Pageable` accepts huge page sizes if uncapped at the boundary.
2. `findAll` applies no tenant/user filter, exposing cross-tenant data.
3. Returning entities directly can leak internal fields or trigger lazy loading/N+1 queries.
4. `Page` computes totals, triggering unnecessary COUNT queries for mobile.
5. Non-deterministic sort causes duplicates/skips during pagination.
6. Deep offsets and complex filters can breach SLOs.

### Reference solution

**For mobile:** implement `GET /orders?size=20&cursor=...`, filtered by tenant and permissions, sorted `createdAt DESC, id DESC`, returning lightweight DTOs, `hasNext`, and `nextCursor`. Omit totals by default.

**For admin:** use offset pagination with `size <= 100`, SLO-aligned depth caps, and optional `includeTotal=true` when authorized. Measure COUNT separately; for broad/expensive statistics, use background jobs/reports or pre-maintained business totals with explicit freshness.

**Shared:** clear OpenAPI schemas, service/repository-level security, Problem Details for bad pagination, query plans and indexes validated on representative data, and alerts when COUNT exceeds latency budgets.

### Tasks

1. Define default/min/max page sizes for each client type, justified with assumed data/load.
2. Design two JSON responses for mobile with and without a next page.
3. Write pseudo-SQL for a cursor sorted `createdAt DESC, id DESC` with tenant/status filters.
4. Write a matching COUNT query with identical filters and permissions; explain when 1-to-many joins need `COUNT(DISTINCT)`.
5. Propose a policy for `includeTotal=true` when COUNT exceeds 2 seconds.
6. Write MockMvc tests for `size=0`, `size>max`, empty collections, and cross-tenant counts.
7. Compare `Page`, `Slice`, and cursor latencies at page 1 vs. deep pages on a representative workload.

### Evaluation criteria

A strong solution enforces **server-side limits**, skips COUNT when UIs do not need it, distinguishes exact vs. approximate total semantics, prevents count queries from leaking cross-tenant scope, includes tie-breakers, rejects client-tampered cursors, and insists on measuring real data before declaring one strategy faster.

## 23. Checklist for finalizing collection query contracts

- [ ] `page` and `size` conventions, defaults, min/max bounds, and invalid-input policies are published.
- [ ] Server enforces page size limits before querying, independent of UI or OpenAPI validation.
- [ ] Deep offset limits or cursor pagination are in place.
- [ ] Sort has a unique tie-breaker; filters and sorts are allowlisted.
- [ ] Responses respect item caps; `hasNext` is computed reliably.
- [ ] `totalItems` is computed only when genuinely needed and authorized.
- [ ] Totals declare EXACT/APPROXIMATE/LOWER_BOUND when multiple accuracies exist.
- [ ] Unavailable totals are clearly distinguished from zero totals.
- [ ] List and count queries apply identical permission, tenant, status, and time predicates.
- [ ] Cache keys and invalidation never share data or totals across permission scopes.
- [ ] Cursors grant no permissions, verify integrity, and bind filters/sorts.
- [ ] Indexes and query plans are measured for common/rare filters on first and deep pages.
- [ ] Count latency and exact-total request ratio have dedicated metrics.
- [ ] Java/Spring repositories use `Slice` when only next is needed, and `Page` only when contracted for totals.
- [ ] OpenAPI and tests verify presence/absence of response fields and `400` for bad pagination.
- [ ] Dedicated export/report mechanisms exist when users need full bulk downloads.

## 24. Core takeaways

**Page size limits are part of a REST API's resource governance policy.** They protect databases, memory, bandwidth, and fair multi-client availability. Servers must enforce limits directly and publish defaults, caps, sort orders, and error policies.

**Counting total items is an architectural decision with real cost**, not free metadata. When screens only ask "is there a next page?", `size + 1` or `Slice` avoids COUNT entirely. When exact totals are required, measure the count query, clarify snapshot/freshness guarantees, enforce identical authorization, and manage load. For large or continuously mutating sets, cursor/keyset pagination and approximate or asynchronous totals are often better fits.

A strong collection API does more than return page 1 quickly—it preserves **contract consistency, tenant security, scalability, and predictable cost** as datasets and user traffic grow.
