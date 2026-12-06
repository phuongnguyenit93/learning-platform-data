# Cursor Pagination, Keyset Pagination, and Unique Sort Keys

## 1. Context: why is pagination more than slicing a list?

Suppose a REST API serves a list of orders:

~~~http
GET /orders?status=PAID&limit=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
~~~

When a system holds a few dozen records, returning the entire list may be acceptable. When data grows to millions of orders, clients need partial reads to reduce response times, memory, bandwidth, and database load. However, pagination must solve a harder problem: **data is continuously inserted, updated, and deleted between calls**.

For example, a user loads the 20 newest orders, then fetches the next page while a new order is created. If the API relies on row positions within a changing set, an order can appear twice or get skipped. For transactional APIs, duplicating or omitting records can cause erroneous client actions, incomplete reports, or excessive requests.

This lesson belongs to the **Collection Queries** chapter of the **INTEGRATION_API_REST** module: designing APIs from resources, URIs, HTTP methods, and clear data contracts; practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing with Java/Spring or equivalent technologies.

After this lesson, learners will be able to:

- Distinguish **offset pagination**, **keyset/seek pagination**, and **cursor pagination**.
- Design a **total** ordering using sort keys with a unique component to prevent non-deterministic results.
- Write SQL for the first page and subsequent pages using **created_at DESC, id DESC**.
- Generate cursors with sufficient filter/sort context, integrity verification, and access-scope binding.
- Explain consistency limits when data mutates, even when using keyset pagination.
- Document the API in OpenAPI, implement Java/Spring examples, and test concurrency scenarios.

## 2. Three easily confused concepts

| Concept | What is it? | Example | Key point to remember |
| --- | --- | --- | --- |
| **Offset pagination** | Selects a slice based on row position after sorting. | LIMIT 20 OFFSET 40 | Positions shift when data is inserted/deleted; large offsets can be costly to scan. |
| **Keyset/seek pagination** | Retrieves rows lying **after the last received sort-key values**. | WHERE (created_at, id) < (:time, :id) | Requires deterministic ordering, comparable keys, and direction-matched seek predicates. |
| **Cursor pagination** | An API contract using a **token** to resume querying. | GET /orders?cursor=eyJ2... | A cursor can carry seek keys, context, and a signature; it does not have to be a SQL cursor. |

**Keyset is a data-querying technique; cursor is how the client carries continuation state.** A cursor API is commonly implemented via keyset, though it can also use a snapshot ID or another internal mechanism. Conversely, a keyset API can expose explicit parameters like **afterCreatedAt** and **afterId** without wrapping them in a token.

A **database SQL cursor** is a separate concept tied to execution/row-fetching context, usually scoped to a connection or transaction. Never assume a **cursor** URL token is a live SQL cursor surviving across HTTP requests.

## 3. Why can OFFSET duplicate or skip records?

An initial list of 5 orders sorted by **created_at DESC**, assuming distinct timestamps per order:

| Position | ID | created_at (UTC) |
| ---: | ---: | --- |
| 1 | 105 | 2026-11-18 10:05:00 |
| 2 | 104 | 2026-11-18 10:04:00 |
| 3 | 103 | 2026-11-18 10:03:00 |
| 4 | 102 | 2026-11-18 10:02:00 |
| 5 | 101 | 2026-11-18 10:01:00 |

The client fetches page 1 of size 2:

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 2 OFFSET 0;
-- Returns: 105, 104
~~~

Before the second call, a new order **106** is created with the newest timestamp. The list becomes **106, 105, 104, 103, 102, 101**. The client calls:

~~~sql
SELECT id, created_at
FROM orders
ORDER BY created_at DESC
LIMIT 2 OFFSET 2;
-- Returns: 104, 103
~~~

**Order 104 is duplicated** because a new row inserted at the front pushed its position from 2 to 3. Similarly, deleting an earlier row can cause an unread row to be skipped. Moreover, with large offsets, the database typically has to walk or sort enough rows to discard them even when returning a small page; actual cost depends on the execution plan and indexes.

~~~mermaid
flowchart LR
    A["Page 1: 105, 104"] --> B["Insert order 106 at front"]
    B --> C["OFFSET 2: 104, 103"]
    C --> D["104 appears a second time"]
~~~

Offset still has valid uses: small datasets, nearly immutable data, UIs needing direct jumps to page 30, or systems backed by an explicit stable snapshot. For large, continuously mutating feeds and collections, however, **keyset + cursor** is typically better for sequential page traversal.

## 4. Prerequisite: ordering must be unique and deterministic

### 4.1. What is wrong with only ORDER BY created_at?

Many orders can share the same creation time, especially when timestamps are stored only to second or millisecond resolution. With:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC
LIMIT 20;
~~~

The database **is not required** to preserve a fixed order among rows sharing the same `created_at`. If page 1 ends in the middle of a tied timestamp group, using only **created_at < :last_time** will skip unread orders with that same timestamp. Conversely, using **created_at <= :last_time** can repeat orders already read.

### 4.2. Adding a unique *tie-breaker* key

Choose the order:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

Assuming **id is unique and non-NULL**, the pair **(created_at, id)** uniquely determines each record's position in the collection at query time.

| created_at | id | DESC order |
| --- | ---: | ---: |
| 2026-11-18 10:05:00 | 105 | 1 |
| 2026-11-18 10:04:00 | 104 | 2 |
| 2026-11-18 10:04:00 | 103 | 3 |
| 2026-11-18 10:04:00 | 102 | 4 |
| 2026-11-18 10:03:00 | 101 | 5 |

If page 1 is **105, 104**, the cursor records **(10:04:00, 104)**; the next page must select rows with `created_at` less than 10:04 or **the same timestamp with `id` less than 104**. Thus page 2 returns **103, 102** without skipping any tied-timestamp rows.

Note: "unique key" here means **the combined tuple of all sort columns**, not that every individual column must be unique by itself. If IDs are unique only per tenant, the **tenant_id = ...** predicate must remain fixed across all pages, or tenant must be part of the key when a global ordering is truly needed.

### 4.3. Properties of a good sort key

- **Deterministic and unique:** the final combination of fields must break all ties, usually ending with a unique ID.
- **Unambiguous types and comparison rules:** timestamps use consistent time zone, precision, collation, and NULL rules across DB and cursor.
- **Immutable where possible:** prefer unchanging fields like `created_at` and `id` so rows do not jump across pages.
- **Properly indexed:** tenant/filter columns followed by ORDER BY/seek columns to avoid costly scans and sorts.
- **Protected:** clients must never inject arbitrary column names or SQL expressions into ORDER BY; allow only published sort keys.

**A unique sort key does not imply the dataset has a consistent snapshot**; it only guarantees a well-defined ordering within each individual query result.

## 5. Writing accurate keyset queries

Assume table `orders` has **id BIGINT PRIMARY KEY**, **created_at TIMESTAMPTZ NOT NULL**, **tenant_id BIGINT NOT NULL**, and **status VARCHAR NOT NULL**. The API filters by authenticated tenant and selected status.

### 5.1. First page

~~~sql
SELECT id, tenant_id, status, created_at, total_minor_unit
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

If the client requests 20 rows, query **21 rows**. The 21st row only checks whether more data remains; do not include it in `items`. If 21 rows come back, **hasNext = true**. The next-page cursor comes from **row 20 (the last row actually returned)**, not row 21.

### 5.2. Next page

Given a cursor carrying **last_created_at** and **last_id** from the previous page's last row:

~~~sql
SELECT id, tenant_id, status, created_at, total_minor_unit
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       created_at < :last_created_at
       OR (
            created_at = :last_created_at
            AND id < :last_id
          )
      )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
~~~

This is **lexicographic comparison** (*left-to-right ordering*). When both fields sort descending, tuples "after" the cursor have smaller tuple values. In some DBMSs like PostgreSQL with NOT NULL columns, you can write it compactly as:

~~~sql
AND (created_at, id) < (:last_created_at, :last_id)
~~~

Tuple syntax should only be used when column comparison semantics, sort directions, and NULL behavior align; **it does not apply automatically to mixed ASC/DESC ORDER BY clauses**. The explicit `OR` version is clearer to reason about and verify.

### 5.3. Sort directions

| ORDER BY | Rows after cursor must satisfy |
| --- | --- |
| created_at **DESC**, id **DESC** | created_at **<** t, or same t and id **<** i |
| created_at **ASC**, id **ASC** | created_at **>** t, or same t and id **>** i |
| score **DESC**, id **ASC** | score **<** s, or same s and id **>** i |
| price **ASC**, id **DESC** | price **>** p, or same p and id **<** i |

Do not guess operators intuitively. Each column uses the "strictly after" operator matching its sort direction; subsequent columns are compared only when preceding columns tie. For three keys, expand the expression level by level.

### 5.4. What if a sort value can be NULL?

A query such as **ORDER BY score DESC NULLS LAST, id DESC** requires an explicit ordering and matching predicates for the NULL group. Direct comparison **score < :score** will not select rows with NULL score; once the cursor enters the NULL group, that predicate fails as well.

One design option is **forbidding NULLs in pagination keys**, or deliberately normalizing via a non-NULL secondary sort key with deterministic order (e.g., an expression or generated column holding **null_rank** plus a normalized score) and building matching seek logic. Never use `COALESCE` with a sentinel value that might collide with real data unless the domain rules strictly rule out collision. For complex searches, test every transition: **non-NULL → NULL → end of data**.

## 6. From keyset to cursor in a REST API

### 6.1. Recommended endpoint contract

First page:

~~~http
GET /orders?status=PAID&limit=2 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id": 105, "createdAt": "2026-11-18T10:05:00Z", "status": "PAID"},
    {"id": 104, "createdAt": "2026-11-18T10:04:00Z", "status": "PAID"}
  ],
  "page": {
    "limit": 2,
    "hasNext": true,
    "nextCursor": "<opaque-signed-token>"
  }
}
~~~

The client fetches the next page using the returned token:

~~~http
GET /orders?status=PAID&limit=2&cursor=<opaque-signed-token> HTTP/1.1
Authorization: Bearer <access-token>
~~~

Second page response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": 103, "createdAt": "2026-11-18T10:04:00Z", "status": "PAID"},
    {"id": 102, "createdAt": "2026-11-18T10:04:00Z", "status": "PAID"}
  ],
  "page": {
    "limit": 2,
    "hasNext": true,
    "nextCursor": "<opaque-signed-token-2>"
  }
}
~~~

The last page will be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    {"id": 101, "createdAt": "2026-11-18T10:03:00Z", "status": "PAID"}
  ],
  "page": {
    "limit": 2,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

IDs, timestamps, and tokens are illustrative. With exactly five records in the example and `limit = 2`, pages 1 and 2 have `hasNext = true`, and page 3 has no further page. In real datasets, `hasNext` must come from **LIMIT + 1**, never guessed from the page's row count.

**HTTP 200 OK** is appropriate for GET collections even when returning an empty set. Do not return 404 for an empty final page if the collection resource exists; likewise do not return 206 Partial Content merely because the API paginates with a cursor. **206** belongs to HTTP Range request semantics.

### 6.2. Next links, URLs, and cursors

You can include the next-page URI in JSON:

~~~json
{
  "page": {
    "hasNext": true,
    "nextCursor": "<opaque-signed-token>",
    "next": "/orders?status=PAID&limit=2&cursor=<opaque-signed-token>"
  }
}
~~~

Or use the HTTP **Link** header with relation **next** if the API contract defines it. Clients should treat the cursor as an **opaque** token: never parse it or modify timestamps, IDs, or filters. Tokens must be URL-encoded when placed in query strings; avoid placing sensitive data directly in URLs because URLs appear in logs, browser history, and analytics systems.

### 6.3. Should you return totalCount and totalPages?

Keyset is optimized for **sequential traversal**, and does not natively support "jump to page 500". Running **COUNT(*)** on a large collection with complex filters can be expensive, or the count can change while the client reads. The API can:

- Omit `totalCount` and return only **hasNext/nextCursor**.
- Return **estimatedCount** clearly labeled with its freshness policy.
- Provide counts via a separate endpoint or query only when truly needed, with performance limits.

Do not derive **totalPages** from a mutating record count and promise consistent ordering across requests.

## 7. What information should a cursor carry?

With keyset based on **(created_at DESC, id DESC)**, the cursor needs enough context for the server to resume the exact same query:

~~~json
{
  "v": 1,
  "sort": "createdAt_desc_id_desc",
  "lastCreatedAt": "2026-11-18T10:04:00Z",
  "lastId": 104,
  "filterHash": "sha256-of-canonical-filter",
  "tenant": "tenant-7",
  "subject": "user-19",
  "limit": 2,
  "issuedAt": 1794996300,
  "expiresAt": 1794999900
}
~~~

This is an **illustrative payload before token encoding**; `issuedAt`/`expiresAt` must be generated by the system at runtime, not copied from these numbers. `tenant`/`subject` can be replaced with scope identifiers or hashed/opaque references to avoid leaking information. Commonly needed fields:

| Field | Why is it useful? |
| --- | --- |
| **v** | Versions the cursor format across implementation changes. |
| **lastCreatedAt**, **lastId** | Keyset boundary to query subsequent rows. |
| **sort** | Enforces the same ordering definition across all pages. |
| **filterHash** | Detects clients changing filters mid-traversal or reusing a cursor on another collection. |
| **tenant/subject/scope** | Binds the token to an access scope; authorization must still be re-checked each request. |
| **limit** | Keeps page size consistent if required by the contract. |
| **issuedAt/expiresAt** | Bounds token lifetime; supports evolving strategies or rotating signing keys. |
| **snapshot/watermark** (if any) | Maintains a well-defined consistency policy, whose true semantics must be specified. |

Not every token needs all fields. Alternatively, issue a random opaque token pointing to server-side state; the trade-off is requiring a state store, TTLs, and cleanup operations. For stateless APIs, packing and signing the payload is common.

### 7.1. Tokens must have integrity verification

Merely **Base64URL-encoding JSON** is not a security measure: clients can decode and alter fields. One way to issue a token:

~~~text
payloadBytes = UTF8(canonicalJSON(cursorPayload))
body = base64url(payloadBytes)
mac = HMAC_SHA256(serverSecret, body)
token = body + "." + base64url(mac)
~~~

Upon receiving a token, the server:

1. Checks length, format, part count, and supported version.
2. Verifies the HMAC using a server-managed key with constant-time byte comparison.
3. Validates expiration, seek-key formats, and supported sort.
4. Matches the canonicalized filters and page size per contract.
5. Binds against current identity/tenant/scope and **re-runs authorization on every request**.
6. Uses only validated fields to construct parameterized SQL.

**Signing does not encrypt token contents.** Anyone holding the token can still read the Base64URL payload; do not place tokens, personal data, or other secrets inside a cursor without proper controls. If contents must remain confidential, use a random opaque token mapped server-side, or proper authenticated encryption with key management.

Never take column names, WHERE predicates, or ORDER BY strings from a cursor into SQL. A signed token only proves the server issued that payload earlier; access policies and contract versions still need validation.

### 7.2. Signing keys and cursor lifecycle

- Store signing keys in a secret management system; never hard-code them in source code or write them to logs.
- Include a **key ID/version** for key rotation; keep accepting prior keys while tokens issued under them remain within policy TTL.
- Choose TTL balancing user behavior, compatibility overhead, and token-exposure risk.
- Define error codes and restart instructions when tokens expire or versions retire.
- Avoid leaking tokens to third parties via queries, referrers, or unnecessary logs.

## 8. Filters, sort, and access permissions must stay consistent

Suppose page 1 uses:

~~~http
GET /orders?status=PAID&sort=-createdAt&limit=20
~~~

Then the client changes `status` to `CANCELLED` while reusing the old cursor. If the server uses only `lastCreatedAt`/`lastId`, the next query is no longer the "next page" of the same filtered collection; results can duplicate or skip unexpectedly.

**Canonicalize queries** before computing `filterHash`:

- Normalize defaults: omitting `sort` and explicitly passing the default `sort` must produce the same meaning.
- Normalize representations: filter lists, order-insensitive item sets, time zones, and data types.
- Version sort/filter rules so changing server defaults never silently alters old cursors' meanings.
- Include the authorized data scope (tenant, organization, data scope).
- Enforce page size limits, e.g., **1–100**, and allowlisted sort keys.

**Permissions can change between pages.** A cursor issued when a user had access must never act as a permanent grant. The server always verifies current permissions, enforces tenant scope from the authentication token, and applies authorization predicates in SQL. Reject another tenant's token without leaking whether data exists.

### 8.1. Cursor error states

| Scenario | Possible response | What the client needs to know |
| --- | --- | --- |
| Malformed token, bad signature, or invalid payload | **400 Bad Request** | Invalid cursor; do not try editing manually. |
| Expired token | **400** with dedicated problem type, or **410 Gone** if API deliberately models cursors as expired resources | Restart from the first page. |
| Filter/sort/limit changed against contract | **400 Bad Request** | Continue with previous query or request page 1 of the new query. |
| Insufficient permission to read collection | **403 Forbidden**, or **404** if concealing resources | Cannot use cursor to bypass authorization scope. |
| Rate limited | **429 Too Many Requests** | Back off, honoring `Retry-After` if present. |
| Backend temporarily unavailable | **503 Service Unavailable** or appropriate 5xx | Bounded retry given GET's safety. |

No single HTTP status code is universally mandated for all cursor errors; what matters is that the API contract publishes stable error types, accurate statuses, and client recovery paths. **RFC 9457** Problem Details is effective for standardizing these errors.

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-cursor",
  "title": "Invalid cursor",
  "status": 400,
  "detail": "Cursor does not match the current query.",
  "code": "CURSOR_QUERY_MISMATCH"
}
~~~

Never include signature details, HMAC keys, or another tenant's ID in error bodies.

## 9. Does keyset guarantee a consistent snapshot?

**No.** Keyset lets you follow a deterministic order without offset dependence. It does not automatically guarantee all pages observe the same database snapshot.

### 9.1. New inserts

With **created_at DESC, id DESC**, a new record inserted ahead of the cursor at the front of the list typically **does not appear** in subsequent pages. This is desirable when scrolling down older orders. However, if a **backdated** insert arrives or a sort key is set *after the cursor*, that record can appear on a later page even though it did not exist during page 1.

### 9.2. Deletes and sort-key updates

If an order on a later page is deleted before the client gets there, it disappears. If **`created_at` or another sort key is updated**, the row can move from unread to read or vice versa, causing skips or duplicates even under keyset. If filtering by **status** and status changes from `PAID` to `CANCELLED`, the result set changes as well.

Summary:

| Change between requests | OFFSET | KEYSET with immutable keys |
| --- | --- | --- |
| New insert at the front | Can duplicate an old row. | Normally does not shift the already-read boundary. |
| Delete ahead of continuation point | Can skip an unread row. | Key boundary normally stays accurate. |
| Backdated insert placed after cursor | Can appear depending on position. | Can appear even though absent on page 1. |
| Update to a sort field | Can cause duplicates or skips. | **Can still** cause duplicates or skips. |
| Permission or filter membership change | Result set changes. | Result set also changes; permissions must re-apply. |

### 9.3. Watermarks and snapshots

If business rules need a steadier list, store a **watermark** when fetching page 1—for example, only reading orders with **created_at <= :cutoff** and passing that same cutoff across pages. This excludes most newer server-timestamped inserts. Yet it **does not prevent** backdated inserts, status updates, deletes, or permission changes, and is not proof of a strict database snapshot.

When an **exact fixed set** is required for reporting, reconciliation, or processing every record exactly once, consider:

1. Database snapshots with retention/restoration mechanisms suited to your tech stack and request lifecycle.
2. Materializing an ID set at start time with TTL and strict authorization.
3. An asynchronous export job with a fixed cutoff and immutable output.
4. An event stream with explicit offsets/checkpoints if the business problem is truly "consume every change" rather than paginating a current representation.

Never hold a database transaction open across multiple HTTP requests to simulate a snapshot without evaluating locks, VACUUM/retention impact, resources, and feasibility. "Duplicate-free keyset" always rests on the assumption that **data and sort keys do not mutate in ways that shift positions**.

## 10. Index design and performance evaluation

For the query:

~~~sql
SELECT id, created_at, status, total_minor_unit
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND id < :last_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT 21;
~~~

A strong candidate index in PostgreSQL:

~~~sql
CREATE INDEX idx_orders_tenant_status_created_id
ON orders (tenant_id, status, created_at DESC, id DESC);
~~~

Placing equality-filter columns ahead of seek/sort columns usually helps the database leverage the index. However, index column order should reflect **the full set of common queries, data distribution, and execution plans**. If `status` changes frequently, maintaining the index adds update cost. If the API also queries without a `status` filter, a separate index may be appropriate.

Use:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, status, total_minor_unit
FROM orders
WHERE tenant_id = 7
  AND status = 'PAID'
  AND (created_at, id)
        < (TIMESTAMPTZ '2026-11-18 10:04:00+00', 104)
ORDER BY created_at DESC, id DESC
LIMIT 21;
~~~

Measure in a test environment with representative data. Inspect **Index Scan/Index Only Scan**, rows read/discarded, sorts, buffer reads, and latency as cursors advance deep. Never treat an execution plan on a tiny table as proof for production volumes.

Additional practical considerations:

- Preserve DB time precision in cursors. Microsecond timestamps from PostgreSQL must not be rounded to seconds before equality comparisons.
- When sorting on strings, keep collations aligned across queries, indexes, and comparisons; changing locales/collations can invalidate existing cursors.
- When sorting by dynamically computed ranking scores, keyset positions can shift; consider versioning scores or promising only eventual consistency.
- For multi-tenant data, indexes and seek queries must always include the server-enforced tenant filter.
- Bound page sizes and query timeouts; cursors must not become a mechanism to dump entire datasets beyond quotas.

## 11. Implementation example with Java/Spring

### 11.1. DTOs and query contract

Assume the API uses **Spring Boot/Spring JDBC**, PostgreSQL, and tenant authorization derived from user identity via **tenantId**. The code below illustrates the seek mechanism; authentication, cursor signing, and error handling appear as interfaces to highlight responsibilities.

~~~java
import java.time.Instant;
import java.util.List;

record OrderRow(
        long id,
        Instant createdAt,
        String status,
        long totalMinorUnit
) {}

record SeekKey(Instant createdAt, long id) {}

record OrderPage(
        List<OrderRow> items,
        boolean hasNext,
        SeekKey lastReturnedKey
) {}

record CursorPayload(
        int version,
        SeekKey after,
        String sort,
        String filterHash,
        long tenantId,
        int limit,
        Instant expiresAt
) {}
~~~

**lastReturnedKey** is internal state; the API should return only an encoded, verified **nextCursor**, without exposing seek fields directly to clients.

### 11.2. Repository using NamedParameterJdbcTemplate

~~~java
import java.sql.Timestamp;
import java.util.List;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.jdbc.core.namedparam.NamedParameterJdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
public class OrderReadRepository {
    private final NamedParameterJdbcTemplate jdbc;

    public OrderReadRepository(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public OrderPage list(
            long tenantId, String status, int pageSize, SeekKey after) {
        // Assumes pageSize was validated by service: 1..100.
        String seek = (after == null) ? "" : """
                AND (
                    created_at < :afterCreatedAt
                    OR (created_at = :afterCreatedAt AND id < :afterId)
                )
                """;

        String sql = """
                SELECT id, created_at, status, total_minor_unit
                FROM orders
                WHERE tenant_id = :tenantId
                  AND status = :status
                """ + seek + """
                ORDER BY created_at DESC, id DESC
                LIMIT :fetchSize
                """;

        var params = new MapSqlParameterSource()
                .addValue("tenantId", tenantId)
                .addValue("status", status)
                .addValue("fetchSize", pageSize + 1);

        if (after != null) {
            params.addValue("afterCreatedAt",
                    Timestamp.from(after.createdAt()));
            params.addValue("afterId", after.id());
        }

        List<OrderRow> found = jdbc.query(sql, params,
                (rs, rowNum) -> new OrderRow(
                        rs.getLong("id"),
                        rs.getTimestamp("created_at").toInstant(),
                        rs.getString("status"),
                        rs.getLong("total_minor_unit")));

        boolean hasNext = found.size() > pageSize;
        List<OrderRow> items = List.copyOf(
                found.subList(0, Math.min(pageSize, found.size())));

        SeekKey lastKey = (hasNext && !items.isEmpty())
                ? new SeekKey(
                        items.get(items.size() - 1).createdAt(),
                        items.get(items.size() - 1).id())
                : null;

        return new OrderPage(items, hasNext, lastKey);
    }
}
~~~

Key points:

- SQL has only **two fixed forms** (first page and next page), with data passed via bind parameters.
- No OFFSET; subsequent pages use the keyset condition.
- Reads at most **pageSize + 1**, yet returns at most **pageSize**.
- Cursor is built from **the last row actually sent to the client**, not the extra row fetched to detect `hasNext`.
- Bound `pageSize` before entering the repository to avoid overflows or excessive quotas. Real code must also enforce query timeouts and allowed status filters.

### 11.3. Codec and service validating cursors

Instead of concatenating query params into SQL, the service decodes and validates:

~~~java
interface CursorCodec {
    // encode must sign payload or use an opaque token referencing state.
    String encode(CursorPayload payload);

    // decode must verify signature/format, size limit,
    // version, and expiry, throwing InvalidCursorException on failure.
    CursorPayload decode(String token);
}

record PageMeta(int limit, boolean hasNext, String nextCursor) {}
record PageResponse(List<OrderRow> items, PageMeta page) {}

// Pseudocode for application service flow:
//
// int size = validateLimit(requestedLimit, 1, 100);
// long tenant = authenticatedPrincipal.tenantId();
// String filter = canonicalizeFilter(requestedStatus);
// String hash = sha256OfCanonicalFilter(filter, "createdAt_desc_id_desc");
// SeekKey after = null;
//
// if (cursorToken != null) {
//     CursorPayload current = cursorCodec.decode(cursorToken);
//     require(current.tenantId() == tenant);
//     require(current.limit() == size);
//     require(current.sort().equals("createdAt_desc_id_desc"));
//     require(current.filterHash().equals(hash));
//     after = current.after();
// }
//
// authorizeCanListOrders(tenant, authenticatedPrincipal);
// OrderPage slice = repository.list(tenant, filter, size, after);
// String nextCursor = slice.hasNext()
//      ? cursorCodec.encode(new CursorPayload(
//            1, slice.lastReturnedKey(),
//            "createdAt_desc_id_desc", hash, tenant, size,
//            Instant.now().plusSeconds(3600)))
//      : null;
// return new PageResponse(slice.items(),
//      new PageMeta(size, slice.hasNext(), nextCursor));
~~~

This is service pseudocode illustrating responsibilities, not a complete production security/cursor implementation to copy verbatim. **Codec.encode/decode must be implemented securely** with signed/authenticated tokens or opaque server-side tokens; signature and permission checks must never be replaced with mere format validation. When user permissions vary within the same tenant, cursors must also bind **subject/scope** and SQL must apply record-level authorization predicates.

**Time precision note:** the repository reads `created_at` from the database; cursor encoding must preserve that exact precision. Rounding timestamps during serialization/deserialization breaks `created_at` equality checks and creates pagination gaps.

### 11.4. Controller and error codes

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
class OrderQueryController {
    private final OrderQueryService service;

    OrderQueryController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping
    ResponseEntity<PageResponse> list(
            @RequestParam(defaultValue = "PAID") String status,
            @RequestParam(defaultValue = "20") int limit,
            @RequestParam(required = false) String cursor) {
        return ResponseEntity.ok(
                service.list(status, limit, cursor));
    }
}
~~~

**OrderQueryService** is an assumed application class following the contract above. Handle **InvalidCursorException**, filter limits, principal permissions, and backend errors cleanly using Problem Details. If cursors represent tenant-specific data, responses should carry appropriate `Cache-Control` (e.g., `private, no-store`) and never be shared by CDNs across clients.

## 12. Describing the contract with OpenAPI 3.1

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /orders:
    get:
      summary: List orders with cursor pagination
      description: >
        Deterministically sorted by createdAt DESC, id DESC.
        Cursor is bound to filter, limit, and user scope.
        Arbitrary jumping to page N is not supported.
      parameters:
        - in: query
          name: status
          required: false
          schema:
            type: string
            enum: [PAID, PENDING, CANCELLED]
            default: PAID
        - in: query
          name: limit
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: cursor
          required: false
          description: Opaque server-issued token from the previous query.
          schema:
            type: string
      responses:
        '200':
          description: Deterministically ordered page of data
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrdersPage'
        '400':
          description: Invalid or mismatched filter/limit/cursor
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '401':
          description: Missing or invalid authentication
        '403':
          description: Not authorized to query collection
        '429':
          description: Query rate limit exceeded
        '503':
          description: Temporarily unavailable
components:
  schemas:
    OrdersPage:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Order'
        page:
          type: object
          required: [limit, hasNext, nextCursor]
          properties:
            limit:
              type: integer
            hasNext:
              type: boolean
            nextCursor:
              type: [string, 'null']
    Order:
      type: object
      required: [id, createdAt, status]
      properties:
        id:
          type: integer
          format: int64
        createdAt:
          type: string
          format: date-time
        status:
          type: string
    Problem:
      type: object
      properties:
        type: {type: string, format: uri-reference}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
~~~

This snippet illustrates the pagination contract and status codes, omitting `securitySchemes`, tenant permission constraints, all `Order` fields, ETags, and OAuth2 details. In OpenAPI 3.1, **type: [string, 'null']** indicates `nextCursor` is nullable; do not accidentally turn it into the literal string `"null"`.

## 13. Backward pagination and loading the previous page

The next page under **created_at DESC, id DESC** fetches rows with keys smaller than the trailing cursor. To go back to the slice immediately preceding the current page, use **the first row's key** as the boundary and query rows with larger keys, **flipping ORDER BY directions when limiting**, then reversing the display order:

~~~sql
-- :first_created_at, :first_id are keys of the first row on the current page.
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       created_at > :first_created_at
       OR (created_at = :first_created_at AND id > :first_id)
      )
ORDER BY created_at ASC, id ASC
LIMIT :page_size_plus_one;
~~~

The ASC query selects the **rows closest to the boundary**, which you then reverse back to DESC for the client. Returning ASC results directly displays the wrong order in the UI. If you only emit `nextCursor`, the API need not support backward paging; that is simpler and usually fits "infinite scroll" flows.

**Note:** when using `limit + 1` for the previous page, the extra row signals whether even earlier pages exist; still slice to `pageSize` and reverse the array properly. The API must distinguish **nextCursor** and **previousCursor** via explicit payloads/decoding rules rather than blindly reusing one token in both directions.

Another technique is **storing cursor history on the client** to revisit previously fetched pages; this is easy to implement, though data may change between requests so it is not equivalent to a snapshot.

## 14. Testing correct ordering, boundaries, and authorization

### 14.1. Test matrix

| ID | Scenario | Expected condition |
| --- | --- | --- |
| K01 | Empty collection | HTTP 200; items = []; hasNext = false; nextCursor = null. |
| K02 | Fewer rows than limit | Returns all rows, emits no nextCursor. |
| K03 | Exact `limit` rows | Do not assume more pages; `hasNext = false` when `limit+1` finds no extra row. |
| K04 | Multiple rows sharing `created_at` | No skips/duplicates on timestamp ties; ID tie-breaker sets order. |
| K05 | Three or more pages, static data | Combined results match order and exact record set; no duplicate IDs. |
| K06 | Head insert between two pages | With immutable keys, avoids repeating already-read rows from offset shifting. |
| K07 | Delete row ahead of cursor | Continues cleanly with remaining rows after cursor keys. |
| K08 | Sort key updated or status changed mid-traversal | Behavior documented as consistency limit; no false snapshot guarantees. |
| K09 | Cursor altered by one byte / bad signature | Rejected 400, never queries unauthorized data. |
| K10 | Expired cursor / unsupported version | Error with stable type/code, guidance to restart from page 1. |
| K11 | Changing status, sort, or limit while keeping old cursor | Rejected per contract; never applies seek point to another filter. |
| K12 | Reusing another tenant/user's cursor | Leaks no data; permissions re-verified. |
| K13 | Zero, negative, or oversized limit | 400 or published clamping rule, never runs unbounded query. |
| K14 | Reaching last page and continuing | Returns no duplicate IDs; matches end-of-list contract. |
| K15 | Testing ASC, DESC, and mixed directions | Seek predicate matches ORDER BY; no duplicates/skips on static data. |
| K16 | NULL values, time zones, precision, and collations | Follows published order or rejects unsupported sorts. |
| K17 | Rate limits or backend outages | Accurate 429/5xx; bounded, secure client GET retries. |

### 14.2. Minimal boundary dataset

To catch tie-breaker bugs, seed at least these rows for the **same tenant/status**:

~~~text
id  created_at
105 2026-11-18T10:05:00Z
104 2026-11-18T10:04:00Z
103 2026-11-18T10:04:00Z
102 2026-11-18T10:04:00Z
101 2026-11-18T10:03:00Z
~~~

With `limit = 2`, three sequential calls must produce:

~~~text
page 1: [105, 104], hasNext=true, cursor from (10:04:00, 104)
page 2: [103, 102], hasNext=true, cursor from (10:04:00, 102)
page 3: [101],      hasNext=false, nextCursor=null
~~~

This is a critical test: using only **created_at < last_created_at** makes page 2 start at 101, silently skipping 103 and 102. Using **created_at <=** without a tie-breaker causes page 2 to repeat 104.

### 14.3. Spring/JDBC tests

For the classes in Section 11, an integration test against a real database (e.g., PostgreSQL in a test environment) can assert:

~~~java
OrderPage first = repository.list(7L, "PAID", 2, null);
assertThat(first.items()).extracting(OrderRow::id)
        .containsExactly(105L, 104L);
assertThat(first.hasNext()).isTrue();

OrderPage second = repository.list(
        7L, "PAID", 2, first.lastReturnedKey());
assertThat(second.items()).extracting(OrderRow::id)
        .containsExactly(103L, 102L);
assertThat(second.hasNext()).isTrue();

OrderPage third = repository.list(
        7L, "PAID", 2, second.lastReturnedKey());
assertThat(third.items()).extracting(OrderRow::id)
        .containsExactly(101L);
assertThat(third.hasNext()).isFalse();
~~~

This snippet uses **AssertJ** and assumes the sample table data is seeded. Add separate API-layer tests for **signed tokens, statuses, headers, errors, and permissions**, since repository tests do not cover the full REST contract. Focus tests on tie-breakers, concurrency, filter changes, and tampered tokens rather than duplicating trivial repository calls.

### 14.4. Performance testing

Measure:

- p50/p95/p99 latency for first and deep pages.
- Rows/index entries read versus rows returned.
- CPU, buffer hit/miss ratios, and sort time as data scales.
- Token sign/verify speed, URI size, and invalid cursor rates.
- Rates of 400/403/429/5xx per route, tenant, and client group where permitted.

Test on large datasets reflecting realistic tenant/status distributions. Vary page sizes and indexes to evaluate trade-offs between request count, per-request latency, and DB load.

## 15. Common anti-patterns

| Anti-pattern | Why is it wrong? | Fix |
| --- | --- | --- |
| **ORDER BY created_at DESC** and seeking by timestamp only | Tied timestamps can be skipped or duplicated. | Add a unique ID and pair-based seek predicate. |
| Using **OFFSET** for mutating feeds | Inserts/deletes ahead shift positions. | Use keyset with stable sort for sequential traversal. |
| Cursor encoding page number N | Still relies on offset, keeping cost and shifting bugs. | Encode seek keys or a true snapshot reference. |
| Building cursor from the **LIMIT + 1** row | Skips the extra row that belongs on the next page. | Build from the **last row returned to the client**. |
| Wrong comparison sign for DESC/ASC | Returns earlier data or skips forward. | Match lexicographic predicate operators to each sort direction. |
| Letting clients edit Base64 cursor JSON | Clients can alter filters, tenant, or query limits. | Sign/MAC tokens or use stateful opaque tokens; check permissions each request. |
| Trusting prior authorization inside an old cursor | Permissions can be revoked; tokens can leak to others. | Bind scope and re-run authentication/authorization. |
| Changing filters while keeping old cursor | A seek boundary is applied to a different dataset. | Bind filter/sort/limit to cursor and validate. |
| Promising **strict snapshots** from plain keyset | Backdated inserts, updates, and deletes still affect results. | Publish true consistency guarantees or use snapshots/export jobs. |
| Returning exact `totalCount` on every request unmeasured | Counting large sets is costly and out of sync with pages. | Separate counts, estimates, or `hasNext` only. |
| Interpolating query sort columns into SQL | Enables injection or expensive queries. | Allowlist sorts and use fixed SQL/expressions. |
| Using rounded timestamps in cursors | Equality misses real DB rows. | Serialize timestamps at full DB precision. |

## 16. Design exercise: multi-tenant transaction history

### Prompt

A payment system holds **8 million transactions** and continuously receives new entries. The API must display history ordered by **created_at DESC**. Many transactions share identical timestamps due to batch processing. Each user can view only transactions within their authorized tenant. The mobile UI loads 25 transactions per page with infinite scrolling. Product wants to add a **status=SUCCESS** filter and may later allow sorting by amount.

Tasks:

1. Choose offset or keyset and justify your choice.
2. Specify the complete sort order and SQL for subsequent pages.
3. Propose the cursor payload and security verification flow.
4. State the behavior when clients change filters or lose permissions.
5. Explain whether you can guarantee "every transaction existing at start appears exactly once".
6. Sketch indexes, response format, and at least five key test cases.

### Reference approach

**Choice:** use **keyset** with an opaque cursor because clients traverse sequentially at high volume while data continuously grows. Specify **created_at DESC, id DESC** with a unique ID. Assuming timestamps are non-NULL, the next-page predicate is:

~~~sql
WHERE tenant_id = :tenant_id
  AND status = 'SUCCESS'
  AND (
       created_at < :last_created_at
       OR (created_at = :last_created_at AND id < :last_id)
      )
ORDER BY created_at DESC, id DESC
LIMIT 26;
~~~

**Cursor:** store format version, `last_created_at`, `last_id`, sort definition, `filterHash`, tenant/subject or scope, page size, and expiry; sign for authenticity or issue an opaque server-side ID. **Never** put card numbers, payment tokens, or secrets inside cursors. Every request must still authenticate and enforce the server-side tenant filter.

**On filter change:** require clients to drop the cursor and fetch page 1 of the new filter; reject reused tokens with 400 and a stable error type. **On permission revocation:** deny per policy; old cursors cannot override current permissions.

**On consistency:** if `created_at` and `id` are immutable, keyset prevents positional shifting from head inserts; yet status updates, deletes, or backdated inserts can still alter results. Guaranteeing the exact point-in-time set requires a snapshot/materialized ID set or a watermarked export mechanism with completeness verification.

**Suggested index:** **(tenant_id, status, created_at DESC, id DESC)**, verified with EXPLAIN on representative data; consider an additional index if many queries omit the status filter.

**Tests:** tied timestamps; head insert mid-traversal; tampered cursor; cross-tenant cursor; changed filter; last page; limit bounds; transaction rollback/status change; p95 latency on deep pages.

### Follow-up questions

- To sort by **amount DESC**, can you swap **created_at** for **amount** while keeping the `id` tie-breaker? What happens if `amount` mutates after creation?
- If a user switches from tenant A to tenant B while holding A's cursor, how must the server respond?
- If an admin needs to jump to page 100 of an immutable summary table, could offset be a more reasonable fit?
- If an API wants to "resume from the exact spot" even when some transactions are deleted, is keeping only the ID sufficient?

**Hints:** (1) `amount + id` works if semantics align and indexed, though mutable amounts shift positions; (2) reject and enforce permissions; (3) yes, if data/snapshot and cost budgets permit; (4) you must keep the full sort tuple, not just ID, unless ID itself is the sole sort key.

## 17. Pre-release checklist for cursor pagination

- [ ] Chosen for the right use case: sequential scrolling rather than random page jumping.
- [ ] ORDER BY is deterministic, ending with a unique tie-breaker key.
- [ ] Sort columns have explicit NULL, time-zone, precision, and collation rules.
- [ ] Seek predicates match all supported ASC/DESC directions.
- [ ] First and subsequent pages apply identical filters, authorization, and sorting.
- [ ] Queries fetch **limit + 1** and derive the cursor from **the last row returned to the client**.
- [ ] API defines default limit, max limit, and returns HTTP 200 on empty collections/last pages.
- [ ] Cursor is opaque to clients, versioned, time-limited, and integrity-checked.
- [ ] Cursor binds filter, sort, limit, and data scope; permissions are re-checked per request.
- [ ] No PII leaks in cursors/URLs/logs; signing keys follow secure management and rotation.
- [ ] SQL uses bind parameters and allowlisted sorts; never interpolates column names from untrusted input.
- [ ] Evaluated indexes and execution plans on large data, including deep pages.
- [ ] Consistency under inserts/updates/deletes is documented accurately without promising unbacked snapshots.
- [ ] OpenAPI documents `items`, `page`, `nextCursor`, and errors such as invalid/expired cursor.
- [ ] Tested tied timestamps, final pages, filter changes, revoked permissions, forged cursors, and live mutations.
- [ ] Clients know how to restart when a cursor expires and never treat tokens as editable values.

**Key takeaway:** keyset pagination advances from **sort-key values**, not from **row positions**. Doing it right means building a **unique, deterministic order** like **(created_at DESC, id DESC)**, writing matching seek predicates, and wrapping that boundary in a safely verified cursor. Cursors make APIs ergonomic; keyset keeps queries efficient and resilient to head insertions; both still require explicit contracts for filtering, authorization, and consistency under data changes.
