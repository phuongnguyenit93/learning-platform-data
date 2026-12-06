# Indexing, Keyset Pagination, and Collection Query Bounds

A REST API may run very fast when the `orders` table holds a few thousand records, yet degrade noticeably once data reaches millions of rows. For instance, `GET /orders?page=10000&size=50` can force the database to walk through hundreds of thousands of rows before returning 50; a `size=100000` request can spike memory, connection usage, and latency; and a query missing a `tenant_id` predicate even causes cross-tenant data leakage.

In the **Performance** chapter of the **INTEGRATION_API_REST** module, this lesson combines three pieces: **query-aligned indexing**, **keyset/cursor pagination**, and **server-side collection query bounds**. Examples use HTTP, PostgreSQL, and Java/Spring; the same principles apply to equivalent relational databases and frameworks after adapting syntax and optimizer capabilities.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Inspect a REST API list query, identify filter predicates and sort order, and propose suitable composite indexes.
2. Explain the cost and data anomalies of `OFFSET/LIMIT` when datasets mutate or pages are very deep.
3. Write a keyset query with a **total deterministic order**, properly oriented seek predicates, and a one-row lookahead for `hasNext`.
4. Design an opaque, signed, expiring cursor bound to tenant, filters, sort order, and page size.
5. Bound collection queries: page size, time range, filters, fan-out, N+1, counts, batches, and timeouts.
6. Test performance, correctness, tenant authorization, and concurrent-update behavior using Java/Spring and a real database.

## 2. Sample Problem: Multi-Tenant Orders List API

Suppose a multi-tenant platform has an `orders` table with millions of orders. A user authorized to view tenant A's orders wants to retrieve paid orders, newest first.

```http
GET /api/tenants/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/orders?status=PAID&size=20 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

Product requirements:

- Read only data belonging to the authenticated and authorized tenant.
- Sort by `created_at DESC, id DESC`; even when two orders share the same creation timestamp, order remains deterministic.
- Maximum 100 records per page, default 20; unbounded fetches are disallowed.
- Support forward traversal via `nextCursor`; the API does not need to return exact page numbers.
- Respond quickly and avoid deep scans when users paginate repeatedly.
- Define clear semantics when orders are created, deleted, or change status while a user paginates.

Simplified PostgreSQL schema:

```sql
CREATE TABLE orders (
    id            uuid PRIMARY KEY,
    tenant_id     uuid NOT NULL,
    customer_id   uuid NOT NULL,
    status        text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    amount        numeric(19, 2) NOT NULL,
    currency      char(3) NOT NULL,
    version       bigint NOT NULL DEFAULT 0,
    CONSTRAINT ck_order_amount CHECK (amount >= 0),
    CONSTRAINT ck_order_status CHECK (
        status IN ('PENDING', 'PAID', 'CANCELLED')
    )
);
```

In this lesson, `created_at` and `id` are treated as **immutable after creation**. If business rules allow editing the sort key, pagination stability must be re-evaluated. The unique `id` breaks ties among records with identical `created_at`; UUIDs have a comparable order in PostgreSQL, though that ordering does not reflect order issuance sequence.

The initial endpoint returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "11111111-1111-4111-8111-111111111111",
      "createdAt": "2026-11-18T08:10:00Z",
      "status": "PAID",
      "amount": 150000,
      "currency": "VND"
    }
  ],
  "pageSize": 20,
  "hasNext": true,
  "nextCursor": "<opaque-signed-cursor>"
}
```

This is a **format illustration**, not a complete logical response: the `items` array is abbreviated to one element and `nextCursor` is a placeholder. In practice, `hasNext` is computed from the rows actually read; never return `true` unless the database has proven more records exist. The cursor is only part of the query contract and never replaces per-request authorization checks.

## 3. Why Does OFFSET/LIMIT Struggle on Deep Pages?

Common pagination approach:

```sql
SELECT id, created_at, status, amount, currency
FROM orders
WHERE tenant_id = :tenantId
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20 OFFSET 200000;
```

When requesting a distant page, PostgreSQL may have to traverse a large number of index entries or sorted rows to discard `OFFSET` before returning `LIMIT`. For many execution plans, cost grows with page depth. A good index avoids sorting the entire matching subset, yet stepping over skipped rows still consumes I/O or CPU; large `OFFSET` does not become free just because an index exists.

Approximate intuition for a plan scanning entries sequentially in order:

```text
rows examined ≈ offset + limit

OFFSET 0,     LIMIT 20  → roughly 20 positions
OFFSET 200000, LIMIT 20 → roughly 200,020 positions
```

This is an intuition about cost, not an exact prediction of block reads or execution time. The planner may choose another strategy depending on filters, cache state, data distribution, and indexes.

### 3.1. New Data Causes Duplicates or Skipped Rows with OFFSET

Suppose the list is ordered newest first:

```text
First call, page size = 3:
Page 1: [A, B, C]
Remaining rows: [D, E, F]

Between two requests, a new order X is inserted at the top:
New list: [X, A, B, C, D, E, F]

Second call with OFFSET 3:
Page 2: [C, D, E]   ← C appears a second time
```

Similarly, deleting a row ahead of the offset can cause an unread row to be skipped. REST requests typically execute in separate database transactions, so `OFFSET` does not provide a snapshot across multiple HTTP requests.

### 3.2. When Is OFFSET Still Reasonable?

`OFFSET/LIMIT` is not always wrong. It is convenient when tables are small, pages are shallow, data rarely changes, the UI genuinely requires jumping directly to page N, or the backend reads from a fixed snapshot. The problem is using it for **infinite feeds, large datasets, and write-heavy tables** without measuring cost.

| Criterion | OFFSET pagination | Keyset pagination |
|---|---|---|
| Direct jump to page N | Convenient | Not direct; requires a prior cursor or another positioning mechanism |
| Deep pages | May have to skip a large number of records | Can seek directly from the previous page's last key |
| Inserts ahead of cursor | Easily causes duplicates/skipped rows across pages | Minimal impact from inserts ahead of the cursor |
| Requires stable sort | Yes | **Mandatory** total order |
| Total page count | Commonly paired with count | Optional; can use `hasNext` |
| Changing filters/sort | Recomputes offset | Must issue a fresh cursor for the new query |
| Mutating sort-key values | Still exhibits drift | Can also duplicate/skip; requires extra design |

## 4. Designing Composite Indexes Around Queries

Indexes should follow **actual queries**, not a rule like "create one separate index for every filtered column".

Primary query:

```sql
SELECT id, created_at, status, amount, currency
FROM orders
WHERE tenant_id = :tenantId
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

A matching composite index:

```sql
-- PostgreSQL: run outside a transaction block.
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_seek
    ON orders (tenant_id, status, created_at DESC, id DESC);
```

Purpose of each component:

| Index component | Role |
|---|---|
| `tenant_id` | Isolates the target tenant before scanning |
| `status` | Narrows to a specific status within the tenant |
| `created_at DESC` | Supports newest-first ordering |
| `id DESC` | Tie-breaker for a total order, while also supporting seek |

With `tenant_id` and `status` as equality predicates, the trailing index columns align with scanning in `created_at DESC, id DESC` order without sorting the entire matching subset, provided the planner picks an index scan. **There is no guarantee the planner always chooses the index**: on small tables or low-selectivity predicates, a sequential scan may be cheaper.

`CREATE INDEX CONCURRENTLY` is PostgreSQL syntax for building an index with reduced write blocking, though it carries resource overhead, special failure cleanup requirements, and **cannot run inside a transaction block**. Never drop this line verbatim into a migration tool that wraps every migration in a transaction by default.

### 4.1. Column Order Is Not Arbitrary

This index:

```sql
CREATE INDEX idx_orders_seek_wrong_shape
    ON orders (created_at DESC, tenant_id, status);
```

is not equivalently optimal to an index starting with `tenant_id, status` for `WHERE tenant_id = ? AND status = ?` in the example. Ordered by timestamp first, the database may have to traverse entries from many other tenants to gather 20 rows for tenant A. Actual efficiency depends on data distribution and the planner.

A useful starting rule: for B-trees and this query shape, place frequently used equality columns first, followed by `ORDER BY` columns and the unique tie-breaker. Verify this rule with `EXPLAIN` rather than applying it mechanically to every `OR`, range predicate, join, or multi-pattern workload.

### 4.2. Different Queries Require Re-Evaluating Indexes

Suppose the API allows omitting `status`:

```sql
SELECT id, created_at, status, amount, currency
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

The index `(tenant_id, status, created_at DESC, id DESC)` groups rows by status first; it **does not preserve** global creation order for the tenant when status is unconstrained. Consider adding:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_seek
    ON orders (tenant_id, created_at DESC, id DESC);
```

Do not create every index permutation for every query parameter. Add indexes only based on real traffic, query plans, and write/disk budgets. Every index adds cost to `INSERT/UPDATE/DELETE`, WAL volume, storage, and maintenance. On write-heavy tables, an index serving a rarely used endpoint may not justify its cost.

### 4.3. Partial and Covering Indexes

If most critical queries inspect only paid orders, evaluate a partial index:

```sql
CREATE INDEX CONCURRENTLY idx_paid_orders_tenant_seek
    ON orders (tenant_id, created_at DESC, id DESC)
    WHERE status = 'PAID';
```

The index contains only matching rows and can be smaller. However, the query planner uses it only when it can prove the query predicate implies `status = 'PAID'`; prepared statements with `status = :status` and generic plans may skip the partial index because parameter values are unknown at plan time. Measure with the exact SQL, driver, and parameter binding used in production.

Another option:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_status_cover
    ON orders (tenant_id, status, created_at DESC, id DESC)
    INCLUDE (amount, currency);
```

PostgreSQL can perform an `index-only scan` if all returned columns reside in the index **and** MVCC/visibility map state allows skipping heap fetches. `INCLUDE` enlarges the index and can raise write cost; do not blindly `INCLUDE` every response column. Sensitive fields should not be copied into indexes without clear query need.

### 4.4. Avoiding Index-Defeating Predicates

Queries that are harder to optimize:

```sql
-- Functions on columns can prevent regular timestamp index usage.
WHERE date(created_at) = :localDate

-- Dynamic OR predicates make it hard for the planner to pick one selective index.
WHERE tenant_id = :tenantId
  AND (:status IS NULL OR status = :status)

-- Leading-wildcard searches are not efficiently served by standard B-trees.
WHERE customer_name LIKE '%an%'
```

For dates, convert a business-timezone date range into two UTC boundary instants for direct comparison:

```sql
WHERE created_at >= :startInstant
  AND created_at <  :endInstant
```

For optional `status`, maintain **two safe SQL templates with bind parameters**: one with status and one without. Never concatenate user input directly into SQL. For full-text or substring search, evaluate full-text search or trigram indexes if query shapes and load warrant them.

## 5. Keyset Pagination: Seeking from the Last Returned Key

Instead of remembering "skip 200,000 rows", a cursor remembers the **last sort key returned**. With `ORDER BY created_at DESC, id DESC`, the next page needs rows whose key pair is **less than** the previous page's final key.

### 5.1. First Call

```sql
SELECT id, created_at, status, amount, currency
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limitPlusOne;
```

Suppose `size=20`, so the server sets `limitPlusOne=21`. If 21 rows are returned, return the first 20 and use the 21st solely as the `hasNext=true` signal. If at most 20 rows are returned, `hasNext=false`. Never include the lookahead row in the returned page; build the cursor from the **20th row**, not the 21st.

### 5.2. Subsequent Calls

Suppose the last row of the previous page was:

```json
{
  "id": "30000000-0000-4000-8000-000000000003",
  "createdAt": "2026-11-18T08:00:00Z"
}
```

Query for the next page:

```sql
SELECT id, created_at, status, amount, currency
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (created_at, id) < (:lastCreatedAt, :lastId)
ORDER BY created_at DESC, id DESC
LIMIT :limitPlusOne;
```

In PostgreSQL, tuple comparison `(created_at, id) < (...)` evaluates left-to-right: first comparing `created_at`, and comparing `id` only on ties. It is shorthand for:

```sql
AND (
    created_at < :lastCreatedAt
    OR (created_at = :lastCreatedAt AND id < :lastId)
)
```

`<` is right because **both columns sort descending**. If both sorted ascending, use `>`. For mixed directions (e.g., `priority DESC, created_at ASC`), do not use a single tuple comparator; construct explicit boolean branches matching each key's sort direction.

### 5.3. Why Is a Unique Tie-Breaker Mandatory?

With only `ORDER BY created_at DESC`, multiple orders can share the exact same timestamp (especially during batch creation). A timestamp-only cursor suffers two bugs:

- `created_at < :lastCreatedAt` skips remaining orders sharing the last timestamp.
- `created_at <= :lastCreatedAt` can re-return orders that already appeared on the previous page.

Adding a unique `id` establishes a stable **total order** for rows with identical timestamps. Tables with monotonically increasing numeric IDs can use that ID; UUIDs also work as unique tie-breakers as long as comparison order and database binding are consistent.

Illustrative example:

```text
Sorted DESC by (created_at, id), size = 2:

(10:00, id=900)   ← Page 1, row 1
(10:00, id=700)   ← Page 1, row 2, cursor=(10:00, 700)
(10:00, id=500)   ← Page 2, row 1
(09:59, id=990)   ← Page 2, row 2
```

Using only `created_at < '10:00'` skips `id=500`. If a sort column can be `NULL`, row comparisons can yield unknown; specify `NULLS FIRST/LAST`, normalize to a non-null key, or write explicit predicates. This lesson intentionally defines `created_at NOT NULL` and `id NOT NULL`.

### 5.4. Navigating Back to the Previous Page

Keyset naturally favors `next`. If `previous` is needed, record the first key of the current page; for descending sort:

```sql
-- Fetch rows appearing BEFORE the current page's first key.
SELECT id, created_at, status, amount, currency
FROM orders
WHERE tenant_id = :tenantId
  AND status = :status
  AND (created_at, id) > (:firstCreatedAt, :firstId)
ORDER BY created_at ASC, id ASC
LIMIT :limitPlusOne;
```

Reverse the result list in the application before returning to the client. Compute `hasPrevious` accurately from actual rows read, and test boundary cases at page 1 and the last page. Never simply flip the comparator while keeping `ORDER BY DESC`, as that grabs the wrong slice of adjacent rows.

## 6. HTTP Contract with Opaque Cursors

Suggested REST interface:

```http
GET /api/tenants/{tenantId}/orders?status=PAID&size=20
GET /api/tenants/{tenantId}/orders?status=PAID&size=20&cursor=<opaque>
```

Sample response:

```json
{
  "items": [
    {
      "id": "11111111-1111-4111-8111-111111111111",
      "createdAt": "2026-11-18T08:10:00Z",
      "status": "PAID",
      "amount": 150000,
      "currency": "VND"
    }
  ],
  "pageSize": 20,
  "hasNext": false,
  "nextCursor": null
}
```

When `hasNext=false`, set `nextCursor=null` or omit the field per contract. Some APIs use `links.next` or HTTP `Link`; the essential rule is that clients must not construct cursors by editing IDs—use only server-issued cursors.

### 6.1. What Should a Cursor Contain?

An internal payload might look like:

```json
{
  "v": 1,
  "tenantId": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
  "status": "PAID",
  "sort": "createdAt:desc,id:desc",
  "size": 20,
  "lastCreatedAt": "2026-11-18T08:00:00Z",
  "lastId": "30000000-0000-4000-8000-000000000003",
  "expiresAt": "2026-11-18T08:30:00Z"
}
```

Keys and timestamps above are illustrative. In a real contract, cursors should be **encoded as an opaque string** using Base64URL of the payload plus an HMAC signature, or an ID token looking up server-side state. Never let clients pass `lastCreatedAt`/`lastId` directly as an authorization source or trust a tenant field inside a token without verification.

Protection requirements:

1. **Integrity:** sign the payload with HMAC-SHA256 or equivalent. Before using it, verify the signature with constant-time comparison and reject tampered tokens.
2. **Query binding:** tenant, filters (or a canonicalized filter fingerprint), sort, cursor version, and page size must match the current request. When the user changes filter/sort, start a fresh query.
3. **Expiration and size bounds:** avoid non-expiring tokens and oversized payloads; handle syntax errors safely.
4. **Independent authorization:** on **every** request, verify membership, scopes, and read permissions; a valid cursor **never grants access**.
5. **Confidentiality:** HMAC signing **does not encrypt the payload**. Do not include access tokens, PII, or secrets; if full confidentiality is required, use random opaque tokens backed by server-side state or authenticated encryption.
6. **Key lifecycle:** store the HMAC secret in a secret manager/secure config, supporting key IDs/rotation if cursors remain valid across key rollouts.

Canonicalize sort/filters before signing. For instance, `status=PAID` and `status=paid` represent the same filter only if the public API accepts lowercase; if so, normalize before computing the fingerprint. Dynamic filters must also enforce column/operator allowlists and length limits.

Invalid or expired cursors usually return `400 Bad Request` with application error codes such as `INVALID_CURSOR` / `CURSOR_EXPIRED`; use `410 Gone` only if defined by the API contract and clients know how to recover. Never expose signatures, secrets, or internal structures in error bodies.

### 6.2. Cursors, Mutating Data, and Snapshots

Keyset handles **new inserts ahead of the cursor** well: next-page requests do not skip a fixed row count, avoiding duplicates from recent inserts. Yet keyset **does not inherently create an immutable snapshot across HTTP requests**:

- If a row is deleted before the next page is read, it simply does not appear.
- If a `PAID` order changes status, it may drop out of the filter, changing items/pages.
- If `created_at` or a sort field is modified, a row can cross the cursor boundary, causing duplicates or omissions.
- If a row is inserted with a timestamp **older than the cursor** (backfill), it may appear on a subsequent page despite being created after the first request.

You can record an **upper anchor** `(anchorCreatedAt, anchorId)` on the first read and add a bounding condition to exclude rows *newer* than the anchor. Still, this anchor **is not a database snapshot**: status updates or backdated inserts still alter the result set.

When exporting millions of rows requiring strict point-in-time consistency, consider an **asynchronous export job**, versioned snapshots/materialized results, or database/search point-in-time mechanisms. Never hold a DB transaction/connection open across multiple HTTP requests to fake a snapshot, as doing so strains MVCC, locks/resources, and recovery.

### 6.3. Timestamp Precision and Other Sort Keys

Cursor values must preserve the **exact precision** stored in the database. If `timestamptz` stores microseconds while the API truncates to milliseconds before building the cursor, rows sharing the same second with different microseconds can be skipped. Serialize the raw JDBC/driver timestamp and parse with the matching type rather than a rounded display string.

When sorting by `amount` or `name`, enforce consistent indexes and collation/null rules; for volatile fields like price, keyset is less stable than creation time. For optional sort keys, accept only preconfigured allowlist values and never interpolate client strings into `ORDER BY` to prevent SQL injection.

## 7. Implementation with Java/Spring JDBC

Example client-facing API using Spring MVC, `NamedParameterJdbcTemplate`, and PostgreSQL. Classes use Java records; imports and security/JDBC configuration depend on your project version.

### 7.1. DTOs and Size-Bounded Controller

```java
public enum OrderStatus {
    PENDING, PAID, CANCELLED
}

public record OrderSummary(
        UUID id,
        Instant createdAt,
        OrderStatus status,
        BigDecimal amount,
        String currency) {}

public record OrderSlice(
        List<OrderSummary> items,
        int pageSize,
        boolean hasNext,
        String nextCursor) {}

@RestController
@RequestMapping("/api/tenants/{tenantId}/orders")
@Validated
public class OrderQueryController {
    private final OrderQueryService service;

    public OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    public OrderSlice list(
            @PathVariable UUID tenantId,
            @RequestParam(defaultValue = "PAID") OrderStatus status,
            @RequestParam(defaultValue = "20")
            @Min(1) @Max(100) int size,
            @RequestParam(required = false) String cursor,
            Authentication authentication) {
        return service.list(tenantId, status, size, cursor, authentication);
    }
}
```

`@Min/@Max` requires method validation support (Bean Validation and corresponding Spring configuration). If the framework does not map binding/validation failures to `400` automatically, configure an exception handler. Do not rely solely on controller annotations: the service must enforce final bounds too, since it can be invoked from other services, batches, or tests.

REST APIs should clearly document:

| Parameter | Bound | Behavior |
|---|---|---|
| `size` | Integer 1–100; default 20 | Out-of-range returns `400` per contract |
| `status` | Allowed enum | Never accept arbitrary strings into SQL |
| `cursor` | Short, opaque, signed string | Invalid/expired/mismatched-filter returns clear error |
| `tenantId` | UUID in path | Must verify tenant membership against real identity |
| `sort` if supported | Allowlist such as `createdAtDesc` | Cursor and index must match sort order |
| `from/to` if supported | Reasonable range, capped width | Avoid scanning full history on every request |

### 7.2. Query Service Using Seek and Lookahead

```java
@Service
public class OrderQueryService {
    private final NamedParameterJdbcTemplate jdbc;
    private final OrderReadPolicy policy;
    private final OrderCursorCodec cursors;

    public OrderQueryService(NamedParameterJdbcTemplate jdbc,
                             OrderReadPolicy policy,
                             OrderCursorCodec cursors) {
        this.jdbc = jdbc;
        this.policy = policy;
        this.cursors = cursors;
    }

    @Transactional(readOnly = true)
    public OrderSlice list(UUID tenantId,
                           OrderStatus status,
                           int size,
                           String opaqueCursor,
                           Authentication actor) {

        if (size < 1 || size > 100) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "size must be from 1 to 100");
        }

        // Must check authenticated JWT/session against tenant membership.
        policy.requireCanReadOrders(actor, tenantId);

        SeekCursor after = opaqueCursor == null
                ? null
                : cursors.decodeAndValidate(
                        opaqueCursor, tenantId, status, size);

        String sql = """
            SELECT id, created_at, status, amount, currency
            FROM orders
            WHERE tenant_id = :tenantId
              AND status = :status
            """;

        MapSqlParameterSource bind = new MapSqlParameterSource()
                .addValue("tenantId", tenantId)
                .addValue("status", status.name())
                .addValue("limit", size + 1);

        if (after != null) {
            sql += """
                  AND (created_at, id) < (:lastCreatedAt, :lastId)
                """;
            bind.addValue("lastCreatedAt",
                          OffsetDateTime.ofInstant(
                              after.lastCreatedAt(), ZoneOffset.UTC));
            bind.addValue("lastId", after.lastId());
        }

        sql += """
            ORDER BY created_at DESC, id DESC
            LIMIT :limit
            """;

        List<OrderSummary> found = jdbc.query(
                sql,
                bind,
                (rs, rowNum) -> new OrderSummary(
                        rs.getObject("id", UUID.class),
                        rs.getObject("created_at",
                                OffsetDateTime.class).toInstant(),
                        OrderStatus.valueOf(rs.getString("status")),
                        rs.getBigDecimal("amount"),
                        rs.getString("currency").trim()));

        boolean hasNext = found.size() > size;
        List<OrderSummary> visible = hasNext
                ? found.subList(0, size)
                : found;

        String nextCursor = null;
        if (hasNext) {
            OrderSummary last = visible.get(visible.size() - 1);
            nextCursor = cursors.encode(
                new SeekCursor(
                    1, tenantId, status, size,
                    last.createdAt(), last.id(),
                    Instant.now().plus(Duration.ofMinutes(30))));
        }

        return new OrderSlice(
                List.copyOf(visible), size, hasNext, nextCursor);
    }
}
```

`OrderReadPolicy` is a domain component to implement, not a built-in Spring class. Here `SeekCursor` holds `version`, tenant, status, size, lastCreatedAt, lastId, and expiry; the codec in the next section illustrates its structure. Key safety invariants include:

- `tenant_id` appears in the **SQL query**, not just in policy; policy in turn verifies membership/roles. Never accept a tenant from a query parameter and expose everything.
- SQL keeps a fixed structure with bound parameters; never interpolate raw `sort` or `status` from input.
- Fetch `size + 1` to detect a next page; do not run `COUNT(*)` on every call.
- Cursor captures the key of the **last returned row**, not the lookahead row.
- `@Transactional(readOnly = true)` ends within a short HTTP request; it does not provide a multi-page snapshot and is not an authorization mechanism.
- Controllers/services return public DTOs, never serializing entities holding unauthorized payment or PII fields.

The example intentionally uses `Instant.now()` for readability. Systems needing deterministic clock testing should inject `Clock`, standardize TTL, and handle expired tokens consistently. Reading timestamps via `OffsetDateTime` relies on PostgreSQL JDBC driver support for `TIMESTAMP WITH TIME ZONE`; adjust the mapper and preserve precision for other drivers.

### 7.3. HMAC-Signed Cursor Codec: Never Trust Client Data

This Java skeleton focuses on secure cursor steps. `secretKey` must come from a secret manager/server config with sufficient entropy (e.g., at least 256 bits for HMAC-SHA256); never hard-code it in source code.

```java
public record SeekCursor(
        int version,
        UUID tenantId,
        OrderStatus status,
        int pageSize,
        Instant lastCreatedAt,
        UUID lastId,
        Instant expiresAt) {}

@Component
public class OrderCursorCodec {
    private final ObjectMapper json;
    private final byte[] secretKey;
    private final Clock clock;

    public OrderCursorCodec(
            ObjectMapper json,
            Clock clock,
            CursorSigningKeyProvider keys) {
        this.json = json; // Configure JavaTimeModule for Instant.
        this.clock = clock;
        this.secretKey = keys.currentHmacKey();
    }

    public String encode(SeekCursor payload) {
        try {
            byte[] bytes = json.writeValueAsBytes(payload);
            return url64(bytes) + "." + url64(hmac(bytes));
        } catch (JsonProcessingException ex) {
            throw new IllegalStateException("Cannot encode cursor", ex);
        }
    }

    public SeekCursor decodeAndValidate(
            String token,
            UUID expectedTenant,
            OrderStatus expectedStatus,
            int expectedSize) {
        try {
            if (token.length() > 4096) {
                throw invalid();
            }

            String[] parts = token.split("\\.", -1);
            if (parts.length != 2) {
                throw invalid();
            }

            byte[] body = Base64.getUrlDecoder().decode(parts[0]);
            byte[] receivedTag =
                    Base64.getUrlDecoder().decode(parts[1]);

            if (body.length > 2048
                    || !MessageDigest.isEqual(
                        receivedTag, hmac(body))) {
                throw invalid();
            }

            SeekCursor c = json.readValue(body, SeekCursor.class);
            if (c.version() != 1
                    || !expectedTenant.equals(c.tenantId())
                    || c.status() != expectedStatus
                    || c.pageSize() != expectedSize
                    || c.lastId() == null
                    || c.lastCreatedAt() == null
                    || c.expiresAt() == null
                    || !c.expiresAt().isAfter(clock.instant())) {
                throw invalid();
            }

            return c;
        } catch (IllegalArgumentException
                 | JsonProcessingException ex) {
            throw invalid();
        }
    }

    private byte[] hmac(byte[] payload) {
        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(new SecretKeySpec(secretKey, "HmacSHA256"));
            return mac.doFinal(payload);
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("HMAC unavailable", ex);
        }
    }

    private static String url64(byte[] bytes) {
        return Base64.getUrlEncoder()
                .withoutPadding()
                .encodeToString(bytes);
    }

    private static ResponseStatusException invalid() {
        return new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid or expired cursor");
    }
}
```

`CursorSigningKeyProvider` is an application-defined interface; add the corresponding Java/Spring/Jackson/JCE imports. In production, support key rotation via `keyId`, enforce key length checks, and follow token lifetime policies. This example uses a single current key, meaning old cursors become invalid immediately upon key rotation; that is acceptable if documented in the contract, or support multiple keys during transition windows.

HMAC prevents clients from tampering with `tenantId`, `status`, or seek keys undetected. However, **a valid cursor does not prove the caller has permission**: `policy.requireCanReadOrders` must run on every request, and SQL must always include `WHERE tenant_id = :tenantId`. If a user loses permissions between pages, the next request must be rejected according to revocation policy.

Additional filters (`from`, `to`, `customerId`) or optional sort parameters must be included in the signed payload or fingerprint; otherwise a client could reuse a cursor from one query on another and get wrong results.

## 8. Bounding Collection Queries at Multiple Layers

Keyset makes deep pages cheaper, yet **does not stop** clients from sending thousands of requests or issuing an overly wide query. An API's collection queries must be bounded across HTTP, service, SQL, and resource-protection layers.

### 8.1. Enforcing `size` Limits on the Server

Example policy:

```text
GET /orders?size=20       → default/allowed
GET /orders?size=100      → maximum allowed
GET /orders?size=1000000  → 400 Bad Request
GET /orders?size=0        → 400 Bad Request
```

These are **illustrative numbers**; choose them based on DTO size, load, SLAs, and product needs. Never validate only in the UI since clients can call the API directly; and do not use Spring `Pageable` while forgetting to configure a maximum page size.

Some APIs clamp `size=1000000` down to 100 instead of returning `400`. Either approach is valid if clearly stated in the contract, but **never silently change page size** when a cursor is already signed with the previous page size.

### 8.2. Bounding Filter Width and Predicate Count

Problematic endpoint call:

```http
GET /orders?from=2000-01-01&to=2100-01-01&status=PAID&size=100
```

Even with `size=100`, the database may have to scan and filter huge volumes of rows to find 100 matches if indexes/filters are misaligned. Reasonable bounds:

- Cap `from/to` to a maximum interactive query span (e.g., 90 days based on product needs).
- Allowlist `status`, `sort`, and filter fields; cap parameter count and filter complexity.
- Cap list inputs such as `ids` in count and request length, e.g., at most 100 or 500 IDs depending on the operation.
- Bound `search` string length, control characters, and wildcards, and pair with an appropriate index type.
- For multi-month or multi-million-row exports, offload to an **asynchronous export job** tracked via `202 Accepted` and a status endpoint.

Date-range caps only make sense if business workflows do not need full-history interactive queries. Distinguish regular user permissions/SLAs from administrative/reporting endpoints and route large queries through capacity-managed paths.

### 8.3. Avoiding N+1 When Returning Collections with Child Relations

A common ORM mistake:

```java
List<Order> orders = orderRepository.findFirst20ByTenantId(...);
for (Order order : orders) {
    // May trigger one SELECT per order.
    var count = order.getItems().size();
}
```

With 20 orders where each `getItems()` lazy-loads a collection, the backend can run 1 query for orders + 20 queries for items, or more for nested associations. Bounding `size` alone does not fix N+1.

For one-to-many collections, **do not indiscriminately `JOIN FETCH` collections into a paginated query**: orders with multiple items multiply row counts, forcing the ORM to paginate in memory or miscount parent rows. A clean strategy:

1. **Primary** query fetches at most `size + 1` order IDs via keyset along with header columns.
2. For only the **size order IDs actually returned**, query child items with bounded limits; or use measured projections/aggregates.
3. Assemble DTOs in the application, preserving the order from the first query.
4. If each order can have many items, **paginate a sub-resource endpoint** `GET /orders/{id}/items` separately and bound `expand`.

Batch query example:

```sql
SELECT order_id, id, sku, quantity
FROM order_items
WHERE order_id = ANY(:orderIds)
ORDER BY order_id, id
LIMIT :maxRows;
```

Use a global `LIMIT` like this only if the contract accepts a partial subset of items **across the batch**; it **does not** guarantee every order receives its full items. When capping at most N items **per order**, use a window function `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY id)` with `row_number <= :maxPerOrder` or call a dedicated items endpoint. Never silently truncate when the DTO contract claims "all items".

`orderIds` must also be bounded and taken from an already authorized page; if clients submit IDs for batch lookup, check tenant/access permissions on every ID before returning data.

### 8.4. `COUNT(*)` and Total Page Counts Are Not Free

An API might return:

```json
{
  "items": [],
  "totalElements": 2871934,
  "totalPages": 143597,
  "page": 1
}
```

To compute exact `totalElements` under filters and MVCC, the database may have to visit many rows or index entries; having an index does not make every `COUNT(*)` O(1). With keyset pagination, prefer `hasNext` from `size + 1` rather than running a count query on every page.

If the product requires totals:

- Run `COUNT(*)` separately only when requested by the client or on the first page, measuring load and consistency.
- Cached, materialized, or approximate counts may be used, provided responses distinguish **exact** from **approximate**.
- Never return system-wide totals/facets to a user scoped to a single tenant; counts and aggregations must enforce the same authorization scope.
- When data mutates continuously, totals across requests reflect the instant measured, not an invariant across the page sequence.

### 8.5. Concurrency Limits, Timeouts, and Resource Budgets

Bounding response size and page size must work alongside:

| Layer | Goal | Example mechanism |
|---|---|---|
| HTTP ingress | Prevent oversized bodies/headers/URLs | Request size cap, validation, rate limiter |
| Controller/service | Block overly broad or off-contract queries | Max page size, date range, sort/filter allowlists |
| Database | Prevent queries from running too long | Query/statement timeout, indexes, connection pool |
| Concurrency | Prevent one tenant from monopolizing workers | Bulkheads, per-tenant concurrency limits, quotas |
| Response | Prevent unbounded serialization or secret leaks | DTO projections, streaming only under matching contracts |
| Export | Decouple heavy work from sync requests | Job queue, chunk size, backpressure, status API |

In PostgreSQL, `statement_timeout` bounds statement execution time, configured per session/role or via `SET LOCAL` inside properly managed transactions. Spring's `@Transactional(timeout = ...)` semantics depend on the transaction manager and driver; do not assume it reliably aborts every SQL query or HTTP call immediately. For heavy queries, measure in practice and configure timeouts at each relevant layer.

Basic API rate limiting is insufficient if one request triggers hundreds of SQL queries via N+1, retries, or fan-out. Protect capacity based on both request rate and **work cost** per request.

## 9. Measure and Optimize with EXPLAIN Instead of Guessing

Before adding indexes, collect the **actual SQL** sent by Spring/ORM, typical bind parameters, and tenant skew (small/large tenants, common/rare statuses, first/deep pages). On a staging environment with representative data, run:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, status, amount, currency
FROM orders
WHERE tenant_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
  AND status = 'PAID'
  AND (created_at, id) < (
      '2026-11-18T08:00:00Z'::timestamptz,
      '30000000-0000-4000-8000-000000000003'::uuid
  )
ORDER BY created_at DESC, id DESC
LIMIT 21;
```

`EXPLAIN ANALYZE` **executes the statement**; for expensive or side-effecting statements, run only in suitable test environments and wrap mutations in rollback if appropriate. Do not assume output formats match across different database engines.

Signals to inspect:

- Does it use an appropriate `Index Scan` / `Index Only Scan`, or fall back to `Seq Scan` and `Sort` over huge datasets?
- Does `Index Cond` include `tenant_id`, `status`, and the seek predicate, or are conditions pushed to `Filter`, scanning excessive rows?
- `actual rows`, `Rows Removed by Filter`, `Buffers: shared hit/read`, execution time, and how they change across pages.
- If a `Sort` occurs, is it a small top-N sort or a large sort spilling to disk?
- Is there a large mismatch between `estimated rows` and `actual rows`, especially for skewed tenants?
- Does a prepared statement/generic plan with real status parameters differ from a plan using literals?

When optimizing, change one variable at a time: new index, query shape rewrite, replacing offset with seek, capping `size`, removing N+1, etc. After each change, re-measure **p50/p95/p99 latency**, database CPU/IO, active connections, query timeouts, SQL count per request, and impact on write throughput.

### 9.1. Example SLO Targets

Suppose experimental requirements are (for illustration only):

```text
P95 latency of GET /orders first page: < 150 ms
P95 latency of GET /orders deep page:  < 200 ms
Max orders in a single response:       100
Max SQL queries for list/header:       1
Auxiliary SQL query for batch items:   1
5xx and timeout rate:                  below defined operational threshold
```

SLOs are not universal defaults for every REST API. Measure at near-production traffic and data volume with multiple tenants and concurrent requests, testing unfavorable data distributions. One index may perform well for a small tenant yet poorly for a very large tenant; tune for real workloads.

## 10. Testing Keyset Correctness and Query Bounds

### 10.1. Fixtures Intentionally Creating Duplicate Sort Keys

Create:

- Tenant A with at least seven `PAID` orders, four of which share the exact same `created_at` with distinct `id`s.
- Tenant A with several `PENDING` orders interleaved in time.
- Tenant B with orders sharing timestamps or ID patterns, outside A's scope.
- One user authorized for A, one authorized only for B, and one with no membership.
- Some orders with 0 items and some with hundreds of items to catch N+1 and oversized child data.

Paginate with `size=2` repeatedly until `hasNext=false`; collect all IDs and compare against a reference query with identical filters and sort order on a fixed dataset.

Invariants to assert:

```text
Each page contains at most 2 items.
No duplicate IDs across pages on an unchanged fixture.
All IDs belong to tenant A and have status PAID.
Combined list follows (created_at DESC, id DESC) order.
No IDs skipped when sharing the same timestamp.
nextCursor is present only when a next page exists.
Page cost does not grow linearly with depth like deep OFFSET.
```

The "no duplicates/no omissions" invariant is tested on **immutable** data. Under concurrent writes, evaluate behavior against the published consistency contract rather than demanding a snapshot the API does not promise.

### 10.2. Negative and Security Test Matrix

| Scenario | Expected outcome |
|---|---|
| `size=0`, `size=-1`, `size=100000` | `400` per max-size policy |
| `status` outside enum | `400`, arbitrary string never reaches SQL |
| Cursor altered by one character | `400 INVALID_CURSOR`, no data returned |
| Expired or wrong-version cursor | Clear contract error; never falls back to page 1 |
| Using tenant A's cursor on tenant B's URL | `400` or `403/404` per check order; zero leakage of A's data |
| Using a `PAID` cursor with `status=PENDING` | `400`, forcing a fresh cursor |
| Using a `size=20` cursor with `size=100` | `400` if page size is signed |
| User B calls tenant A's URL even with valid cursor | Blocked by authorization; cursors never grant access |
| Reusing an old cursor after membership revocation | New request blocked per revocation policy |
| Two rows sharing `created_at` split across page boundary | No duplicates or omissions on a fixed dataset |
| Last page and empty dataset | `hasNext=false`, `nextCursor=null`, no errors |
| Overly broad query or too many IDs | Rejected or routed to export flow per contract |
| Large child relations | No unbounded output, no N+1, no silent truncation |

Run these tests against real PostgreSQL or Testcontainers PostgreSQL whenever verifying tuple comparisons, indexes, SQL/locking, and `timestamptz` precision. Tests on H2 may hide comparator, planner, and driver differences.

### 10.3. Illustrative Spring MockMvc Integration Test

The following test assumes fixtures, tenant policies, and Spring Security are configured. `jwt()` simulates an authenticated principal to test authorization; it **does not** verify real JWT signatures, issuers, audiences, or expiration. Test those separately with a JWT decoder/issuer in an appropriate environment.

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderListPaginationIT {
    private static final String TENANT_A =
        "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa";

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper json;

    private RequestPostProcessor alice() {
        return jwt()
            .jwt(token -> token.subject("alice"))
            .authorities(new SimpleGrantedAuthority(
                "SCOPE_orders:read"));
    }

    @Test
    void paginatesUsingOpaqueCursorWithoutRepeatingRows()
            throws Exception {
        String firstJson = mvc.perform(
                get("/api/tenants/{tenantId}/orders", TENANT_A)
                    .param("status", "PAID")
                    .param("size", "2")
                    .with(alice()))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.items.length()").value(2))
            .andExpect(jsonPath("$.hasNext").value(true))
            .andReturn().getResponse().getContentAsString();

        JsonNode first = json.readTree(firstJson);
        String cursor = first.path("nextCursor").asText();
        String id1 = first.path("items").get(0).path("id").asText();
        String id2 = first.path("items").get(1).path("id").asText();

        String secondJson = mvc.perform(
                get("/api/tenants/{tenantId}/orders", TENANT_A)
                    .param("status", "PAID")
                    .param("size", "2")
                    .param("cursor", cursor)
                    .with(alice()))
            .andExpect(status().isOk())
            .andReturn().getResponse().getContentAsString();

        JsonNode second = json.readTree(secondJson).path("items");
        for (JsonNode item : second) {
            assertThat(item.path("id").asText())
                .isNotIn(id1, id2);
        }
    }

    @Test
    void rejectsOutOfRangeSize() throws Exception {
        mvc.perform(get("/api/tenants/{tenantId}/orders", TENANT_A)
                .param("size", "10000")
                .with(alice()))
            .andExpect(status().isBadRequest());
    }
}
```

Standard imports from JUnit 5, Spring Test, Spring Security Test, Jackson, and AssertJ are added by your IDE. This **integration example requires deterministic fixtures**: if the fixture lacks at least three `PAID` orders, expecting `hasNext=true` in the first test is invalid. To test the entire list, loop until the final page and compare all IDs against a reference query on an unchanging dataset; this sample covers only the first two pages.

Wrapping the whole test in `@Transactional` can hide uncommitted fixtures from other threads or connections; seed data explicitly and avoid assuming test transaction behavior matches production. Performance tests require warmup, sufficient data volume, and a stable environment; never draw conclusions about indexes from timing a few rows in a unit test.

### 10.4. Testing Concurrent Inserts and Updates

Distinguish two scenarios:

**New insert at the head of the list:**

```text
1. GET first page, record nextCursor.
2. Insert a new order with created_at newer than all existing rows.
3. GET next page using the old cursor.
4. Verify page-1 records are not duplicated due to the head insert.
5. Accept that the new order does not appear in the current traversal.
```

**Update/delete of an order behind the cursor:**

```text
1. GET first page.
2. Change an unread order's status from PAID to CANCELLED.
3. GET next page.
4. Evaluate against the published "current result set" or snapshot policy.
5. Do not expect an order that left the filter to appear if the API does not guarantee a snapshot.
```

If a complete point-in-time export is required, build a dedicated export/snapshot flow with tests for data versioning and job status; do not alter keyset queries with long-lived HTTP-spanning transactions.

## 11. Common Mistakes When Optimizing List APIs

| Mistake | Consequence | Fix |
|---|---|---|
| Indexing only `created_at` | Mixes many tenants/statuses before finding enough rows | Measure and build composite indexes aligned with `WHERE` + `ORDER BY` |
| Separate single-column index for every filter | Planner may not combine them effectively; higher write cost | Prioritize indexes by actual query workload |
| Large `OFFSET` with no page cap | Slow requests skipping huge row counts | Use keyset for next/scroll flows; cap `size` |
| `ORDER BY created_at` without tie-breaker | Rows sharing timestamp duplicate or get skipped across pages | Add a unique column such as `id` |
| Descending sort using `>` for next | Reads the wrong side of the cursor | When all columns sort DESC, next uses `<` |
| Unsigned Base64 cursor | Clients can tamper with keys, filters, or tenant | Sign with HMAC or use stateful tokens, and recheck permissions |
| Treating a signed cursor as read permission | Revoked users can still read tenant data | Run policy check on every request + tenant predicate in SQL |
| Reusing a cursor across different filters | Gaps, omissions, or wrong results | Bind filter/sort/size and version to the cursor |
| Truncating timestamps | Drops records at precision boundaries | Preserve DB timestamp precision in cursors |
| `JOIN FETCH` collection with arbitrary `LIMIT` | Row multiplication, N+1, or in-memory pagination | Keyset parent IDs first, then batch children or project |
| Always returning exact `totalElements` | Expensive counts under broad filters | Use `size+1` for `hasNext`; compute counts only when needed |
| Increasing `size` to reduce HTTP calls | Huge responses, higher heap and p95 latency | Balance against SLOs; enforce a hard max |
| Putting user ID, tenant, or cursor in metric labels | Cardinality explosion, bloated dashboards | Use route templates/status; keep IDs in controlled traces/logs |
| Optimizing from planner output on tiny tables | Misses I/O, tenant skew, and write impact | Test on representative staging data, measuring p95 and throughput |
| Implicitly treating keyset as a snapshot | Misleading behavior when status/sort fields mutate | Document consistency contracts or use snapshots/exports |

## 12. Practice Exercises

### Exercise 1 — Choosing Indexes for Three Queries

A system runs three queries:

```sql
-- Q1: Tenant's PAID orders, newest first
WHERE tenant_id = :tenant AND status = 'PAID'
ORDER BY created_at DESC, id DESC

-- Q2: All tenant orders, newest first
WHERE tenant_id = :tenant
ORDER BY created_at DESC, id DESC

-- Q3: Orders by customer within a tenant
WHERE tenant_id = :tenant AND customer_id = :customer
ORDER BY created_at DESC, id DESC
```

Propose composite indexes, explain column order, identify which indexes can be reused, and decide whether all three need separate indexes. Verify with `EXPLAIN (ANALYZE, BUFFERS)` on representative data and note the added write cost per index.

*Hint:* Q1 may want `(tenant_id,status,created_at DESC,id DESC)`; Q2 needs `(tenant_id,created_at DESC,id DESC)`; Q3 has a different shape with `customer_id`. Do not create indexes solely by query name; measure usage frequency and real planner behavior.

### Exercise 2 — Writing Keyset for DESC and ASC

Given non-null `created_at` and `id`, both sorted DESC, write SQL for the first page, next page, and previous page with `size=25`. Explain why `LIMIT 26` computes `hasNext`, why the cursor uses the last returned row, and why the "previous" query result must be reversed.

Next, change the sort to `priority DESC, created_at ASC, id ASC`. Write the full OR expression to fetch the next rows; test cases where two rows tie on priority and timestamp.

*Hint for mixed sort:* first branch `priority < :lastPriority`; when priority ties, `created_at > :lastCreatedAt`; when that also ties, `id > :lastId`. Watch nulls and collations against real data.

### Exercise 3 — Testing Tampered Cursors and Cross-Tenant Access

Create two tenants A/B, users A/B, and rows sharing timestamps. Request page 1 for A, flip one character in the cursor, and then replay A's valid cursor on B's URL. Write tests asserting HTTP statuses and confirming zero records from A appear in B's output. Revoke user A's membership before the next page and verify the API rejects the new request.

### Exercise 4 — Fixing N+1 and Oversized Collections

An endpoint `GET /orders?expand=items` loads 50 orders with 200 items each and issues 51 SQL queries. Design a two-step approach: fetch 50 parents via keyset, then batch items with bounds and a clear expansion contract. Propose alternatives if the product does not need all 200 items per order, such as `itemCount` or a sub-resource URI.

### Exercise 5 — Measuring Latency as Depth Grows

Prepare at least several hundred thousand rows across two differently sized tenants, and run `OFFSET 0`, `OFFSET 100000`, and keyset after the corresponding cursor. Record actual rows, buffer reads, execution time, and p95 request latency under concurrent load. Explain the differences and evaluate how new indexes affect insert throughput and WAL. Base conclusions on measurements rather than assuming keyset is always faster on every dataset.

## 13. Pre-Production Deployment Checklist

- [ ] Real list queries, filters, sort orders, and indexes are verified with `EXPLAIN` on representative data.
- [ ] Every collection query enforces tenant/authorization predicates before accessing rows.
- [ ] Pagination has a total deterministic order; tie-breakers are unique, non-null, and preserve exact precision.
- [ ] Next-page queries use properly oriented comparators, seek-aligned indexes, and `size+1` for `hasNext`.
- [ ] Cursors enforce integrity verification, versioning, expiry, and filter/sort/size/tenant binding; they contain no secrets.
- [ ] Permissions are re-verified on every page; cursors are never treated as bearer credentials.
- [ ] Max page size, filter/date-range/batch-ID caps, sort allowlists, and response DTOs are enforced.
- [ ] Child collections have an explicit strategy avoiding N+1 and broken paginated fetch joins.
- [ ] `COUNT(*)` is deliberate, not executed by default on every next page unless needed.
- [ ] The contract documents consistency behavior when inserts/updates/deletes occur between requests.
- [ ] Query timeouts, concurrency limits, rate limiting, and dedicated export flows protect capacity.
- [ ] Tests cover same-timestamp ties, first/last pages, invalid/expired cursors, cross-tenant access, revocation, and concurrent writes.
- [ ] Monitoring tracks p95/p99 latency, DB I/O, pool pressure, SQL count/request, and index write amplification.

**Key takeaway:** an efficient list API is not built by adding `LIMIT` alone. You must **filter accurately by permissions**, **sort deterministically**, **seek on aligned composite indexes**, **bound the work each request can trigger**, and **verify the actual execution plan**. Keyset avoids the cost and drift of deep offsets in many scenarios, yet never replaces authorization checks, capacity controls, or an explicit snapshot contract when business rules require strict consistency.
