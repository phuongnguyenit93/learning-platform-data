# Mid-Pagination Inserts, Deletes, and Traversal Consistency

## 1. The real-world problem: collections do not stand still

In a REST API, `GET /orders` typically returns a slice of a list because loading all orders at once is too large. A client fetches page 1, then requests page 2. Between those two requests, the system can **create new orders, delete orders, update statuses, modify sort attributes, or alter access permissions**. Page 2 is therefore not necessarily computed from the exact same dataset as page 1.

When first implementing pagination, developers often check only that `limit=20` returns at most 20 items. A production-ready API must also answer: if records appear or vanish between calls, will clients see duplicated items? Will items be skipped? Does the traversal represent a consistent snapshot or the latest live state on every call?

This lesson belongs to the **Collection Queries** chapter of the `INTEGRATION_API_REST` module. It connects resource, URI, HTTP method, status code, and data contract design with pagination, caching, OpenAPI, authentication, authorization, error handling, and REST API testing in Java/Spring or equivalent technologies.

After this lesson, learners will be able to:

1. Reproduce cases of **duplicates, skipped items, or newly appearing records** across multi-page traversal.
2. Distinguish positional pagination (**OFFSET/LIMIT**) from key-based pagination (**cursor/keyset**).
3. Design deterministic total ordering and position-independent cursors.
4. State explicit consistency contracts: **live**, **anchored** (*bounded*), or **snapshot**.
5. Understand cursor limitations when records are deleted or when sort keys, filters, or permissions change.
6. Implement keyset pagination and test mid-traversal data changes using PostgreSQL and Java/Spring.
7. Document limits, response formats, and recovery paths when cursors expire or become invalid.

## 2. Baseline example: traversing orders by creation time

Suppose the API returns orders ordered by `createdAt DESC, id DESC`, two items per page. For clarity, the example uses a simple sort key and IDs A–E:

| Initial position | ID | createdAt |
| ---: | --- | --- |
| 0 | A | 10:00 |
| 1 | B | 09:00 |
| 2 | C | 08:00 |
| 3 | D | 07:00 |
| 4 | E | 06:00 |

A traversal when **nothing changes**:

```http
GET /orders?limit=2&offset=0 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"A"},{"id":"B"}],"nextOffset":2}
```

```http
GET /orders?limit=2&offset=2 HTTP/1.1

HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"C"},{"id":"D"}],"nextOffset":4}
```

When static, the client sees `A, B, C, D, E` across three pages with no duplicates or omissions. However, each standard HTTP request runs in its own transaction: the second page query evaluates against **data at a later point in time**.

### Assumptions maintained across all examples

- The API always enforces a defined sort order. Without `ORDER BY`, the DB guarantees no row order; comparing pages would be meaningless.
- Visible data is already scoped by tenant and access permissions.
- Examples omit extra business filters to focus on positional shifts.
- When speaking of "skips" or "duplicates", we examine a **full traversal** starting at page 1 and continuing onward, not an isolated GET.

## 3. OFFSET/LIMIT: inserting ahead of the current position causes duplicates

After the client receives page 1 `[A, B]`, another user inserts order `X` at 09:30. The collection becomes:

```text
Before insert: A B C D E
               ^ ^
             Page 1: A B

After insert:  A X B C D E
                   ^ ^
             OFFSET 2: B C
```

Page 2 returns `[B, C]`, so the client sees `B` **twice**:

```text
Already received: A, B
Page 2:           B, C
Traversal output: A, B, B, C ...
```

Reason: `OFFSET 2` skips **the first two rows present at the time of the second query**, rather than meaning "continue after record B". New record `X` pushed B from index 1 to index 2.

### An OFFSET page carries no state

SQL example:

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT 2 OFFSET 2;
```

The statement knows only how many rows to skip, not which IDs the client viewed previously. The previous request's transaction has already ended, so even with MVCC, page 2 normally sees a newer committed state.

## 4. OFFSET/LIMIT: deleting ahead of the current position causes skips

Return to the **initial** set `A, B, C, D, E`. The client received page 1 `[A, B]`. Then order `A` is deleted before page 2 is requested.

```text
Before delete: A B C D E
               ^ ^
             Page 1: A B

After delete:  B C D E
                 ^ ^
             OFFSET 2: D E
```

Page 2 returns `[D, E]`. Record `C` still exists, yet **the client never sees it during this traversal**. Deleting A shifted C from index 2 to index 1, causing OFFSET to skip over it.

| Event between pages | Page 1 | Data at page 2 call | Page 2 OFFSET 2 | Consequence |
| --- | --- | --- | --- | --- |
| No changes | A, B | A, B, C, D, E | C, D | Normal |
| Insert X between A and B | A, B | A, X, B, C, D, E | B, C | **B duplicated** |
| Delete A | A, B | B, C, D, E | D, E | **C skipped** |
| Delete B | A, B | A, C, D, E | D, E | **C skipped** |

These outcomes do not mean SQL misbehaved. Each SELECT accurately reflects the dataset at **its own execution time**. The flaw lies in the **multi-request traversal contract**.

## 5. Records moving via updates are trickier than inserts and deletes

Beyond inserts and deletes, a record can shift across pages when:

- The API sorts by `updatedAt DESC` and an older record is edited.
- The API filters `status=OPEN` and an order transitions to `CLOSED`.
- Prices or ranking scores change in a `sort=price` or `sort=score` list.
- Access rules change, making a record visible or hidden between two requests.

For example, the client already viewed `A, B`, and record `D` gets updated with an `updatedAt` newer than A. D jumps to the front; OFFSET can duplicate/skip just like an insert. **Cursors also cannot guarantee consistency** if sort keys are mutable: an already-read item can move behind the cursor and reappear, while an unread item can jump ahead of the cursor and be skipped.

Therefore, the design question is not merely **"OFFSET or cursor?"**—it is **"which attribute are we sorting by, can that attribute change, and what consistency level is required?"**

## 6. Cursor/keyset: resume after a key, not after a position

With keyset pagination, the client sends **the sort key of the previous page's last item** instead of a skip count. For example, page 1 is `A (10:00), B (09:00)`; the next cursor means "fetch orders with sort keys **smaller than B's key**".

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

Under `created_at DESC, id DESC`, the tuple predicate `(created_at,id) < (...)` continues in descending order. PostgreSQL supports tuple comparisons on compatible column types. Other DBMSs may require the explicit equivalent:

```sql
WHERE created_at < :last_created_at
   OR (created_at = :last_created_at AND id < :last_id)
```

This is only the **keyset filter**; real queries combine it with `tenant_id`, access permissions, filters, and identical `ORDER BY` across every page. Mixed ASC/DESC sorts or nullable fields require custom comparators rather than copying the tuple predicate directly.

### Illustration under mutating data

Given page 1 `[A, B]`, cursor holds B's key 09:00:

| Event before page 2 | Current set | Page 2 with "after B" | Notes |
| --- | --- | --- | --- |
| No changes | A, B, C, D, E | C, D | Continues cleanly |
| Insert X at 09:30, ahead of B | A, X, B, C, D, E | C, D | **No duplicate B**; X sits outside remaining range |
| Delete A | B, C, D, E | C, D | **No skipped C** from positional shift |
| Delete B | A, C, D, E | C, D | Cursor retains B's key even though row B was deleted |
| Insert Y at 08:30, after B | A, B, Y, C, D, E | Y, C | **New Y can appear** in traversal |

**Exact conclusion:** keyset prevents duplicates/skips **caused by positional shifts from inserts/deletes ahead of the cursor**, assuming deterministic order and unique keys. It **does not create a snapshot** of the entire collection. A new item landing **after** the cursor can still show up on subsequent pages.

## 7. Total order: why is a tie-breaker required?

Sorting solely by `createdAt DESC` fails if multiple records share the same millisecond or timestamp resolution. Two orders with equal `createdAt` lack a guaranteed order, allowing cursors to skip or duplicate items across page boundaries.

Example:

```text
A: createdAt = 10:00:00.000
B: createdAt = 10:00:00.000
C: createdAt = 09:59:59.000
```

If page 1 holds only A and the cursor saves only timestamp 10:00:00.000, the next query `createdAt < 10:00:00.000` skips B even though B was never seen.

Order design:

```sql
ORDER BY created_at DESC, id DESC
```

Pairing `created_at` with a **unique, non-NULL, immutable** `id` establishes a total order. Cursors must store **both values**, not just the timestamp. Even when business rules sort by price, score, or name, a unique tie-breaker is still mandatory alongside evaluating sort-key mutability.

### Key points to lock down

1. **Sort keys:** explicitly specify columns, ASC/DESC directions, and NULL rules.
2. **Uniqueness:** the trailing key must be a tie-breaker creating a total order.
3. **Immutability:** if sort fields can mutate, explicitly reflect that in the consistency contract.
4. **Indexes:** align indexes with filters, ordering, and cursor keys to avoid large scans/sorts.
5. **Filters:** enforce identical filter semantics and authorization on every request; old cursors must never grant out-of-scope reads.

## 8. Three traversal consistency levels to publish

No single pagination model fits every requirement. A REST API must clarify **what users can expect when data changes**.

| Level | Sample contract | When appropriate | Limitations |
| --- | --- | --- | --- |
| **Live pagination** | Each request reads current matching data; no shared snapshot promised | Feeds, catalogs, continuously updating dashboards | Result set can mutate between pages |
| **Anchored / bounded pagination** | Traversal fixes an **upper bound** on the sort key; later pages stay below it | Traversing append-style created records while keeping new head items out | No snapshot guarantee if new items arrive inside older key ranges, rows mutate/delete, or keys diverge from commit order |
| **Snapshot pagination** | All pages in one traversal read from **one fixed logical version** of the dataset | Report exports, reconciliation, jobs that must not miss point-in-time records | Storage/history overhead; requires TTL, permission, and deletion management |

**Never call results a "snapshot" merely because the cursor carries a timestamp.** A timestamp can be a filter cutoff, not a DB snapshot. For rows edited or deleted afterward, querying current live tables cannot reconstruct prior values without history or snapshot storage.

### 8.1. Live: returning the latest data on every call

For example, browsing a product list whose prices and stock levels change constantly. Live semantics work when clients expect:

- Each page reflects data that may have changed.
- No fixed total page count is guaranteed.
- Records can appear, vanish, or change mid-traversal.
- Using "Refresh" or restarting from page 1 is normal.

With stable sorting and keyset, positional duplicates/skips drop sharply. Still, document actual guarantees clearly, especially with dynamic filters/sorts.

### 8.2. Anchored: fixing an upper boundary

An order list sorted by an immutable creation key can freeze **the highest key seen on the initial read**. Subsequent cursors carry two markers:

- `anchorKey`: highest key allowed in this traversal.
- `lastKey`: last key of the previous page; the next page fetches items strictly following it.

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) <= (:anchor_created_at, :anchor_id)
  AND (created_at, id) <  (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

When keys increase monotonically, new inserts normally land **ahead of the anchor** and are excluded. Yet consider a late-committing transaction with an older `createdAt`, historical backfills, or client-supplied timestamps: new items can still land **below the anchor** and appear on later pages. Even monotonic sequence IDs do not automatically reflect commit order when transactions finish out of order.

Anchored contracts must therefore state **key assumptions** and avoid promising "the exact records present at page 1 time". Deletions or filter-attribute edits can also make rows disappear despite an unchanged anchor.

### 8.3. Snapshot: fixing membership and state at a version

When business rules require **exact membership and field values at one point in time**, design an architecture capable of reconstructing that state. Options include:

1. **Materialized snapshot:** capture a snapshot holding the ID set—and, where needed, field values—at cutoff time; return a time-limited snapshot ID/cursor.
2. **Temporal/versioned data:** store change history (effective-time versions or revisions), querying all pages against one chosen version.
3. **Snapshot export/job:** generate an output file at a consistent version and let clients download by chunks/pages. Suits large reports or reconciliations.
4. **Dedicated datastore/search snapshots:** if your backend provides time-bounded point-in-time or snapshot reads, follow platform retention rules, limits, and costs.

**Saving only an ID list may not suffice:** if IDs remain in the snapshot while row contents change or are deleted, querying live tables by ID fails to return old values. For legal deletions or revoked access, snapshots must never bypass security requirements; define snapshot invalidation, masking, or access denial rules.

## 9. MVCC, transactions, and why holding transactions across HTTP pages is impractical

Many relational DBs use **Multi-Version Concurrency Control (MVCC)** to read consistent versions per statement or transaction depending on isolation level. This is often overstated as "every page is automatically consistent".

- Under PostgreSQL's default **READ COMMITTED**, each SELECT sees a snapshot as of statement start; a later request's SELECT sees newly committed transactions.
- Within a single PostgreSQL **REPEATABLE READ** transaction, queries share a snapshot. However, two independent HTTP requests **do not share that transaction**.
- Keeping a DB transaction open across dozens of user page turns can last seconds, minutes, or hours; it pins connections, retains old row versions, blocks cleanup/VACUUM, and breaks on client disconnects.
- DBMS exported snapshots or point-in-time features have their own lifetimes and resource pins. Never assume you can close a transaction and reuse a snapshot ID indefinitely.

Completing one GET request **does not give the client an immutable view of the whole collection**. If snapshots across requests are needed, build an explicit lifecycle-managed snapshot with storage and TTLs rather than relying on raw DB transactions.

## 10. Designing the HTTP contract for cursor pagination

An API choosing keyset might expose:

```http
GET /orders?status=OPEN&limit=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord-51","createdAt":"2026-11-18T09:00:00Z"},
    {"id":"ord-50","createdAt":"2026-11-18T08:58:00Z"}
  ],
  "page": {
    "limit": 2,
    "hasNext": true,
    "nextCursor": "opaque-signed-token",
    "consistency": "live",
    "sort": ["createdAt:desc", "id:desc"]
  },
  "links": {
    "next": "/orders?status=OPEN&limit=2&cursor=opaque-signed-token"
  }
}
```

`"opaque-signed-token"` is purely illustrative; the server must issue a real encoded/signed token per contract rather than a static string. `links.next` and `page.consistency` are **API-defined fields**. APIs can use `Link: <...>; rel="next"` headers or JSON links; stay consistent and document your choice.

After the last page:

```json
{
  "items": [{"id":"ord-3"}],
  "page": {
    "limit": 2,
    "hasNext": false,
    "nextCursor": null,
    "consistency": "live"
  }
}
```

This is still **200 OK**, even when `items` is empty. Standard collection APIs should not return 404 simply because filters match nothing; 404 applies when the target resource URI does not exist per contract. Never return `206 Partial Content` for an ordinary paginated response; 206 belongs to HTTP Range requests.

### Parameters to publish

| Parameter | Meaning | Recommended rules |
| --- | --- | --- |
| `limit` | Max records per page | Min/max bounds, e.g., 1–100; caps cost |
| `cursor` | Continuation point or page version token | Opaque; verified, time-limited, and parameter-bound |
| `status`, `createdFrom`, ... | Filters | Normalized values, permission checks, safe binding |
| `sort` | Result order | Allowlisted columns/directions; unique tie-breaker |
| `consistency` (if supported) | Requests live/anchored/snapshot | Expose only genuinely implemented modes |

Never let clients guess `nextCursor` from the last ID when the contract specifies opaque tokens. Always follow server-issued `links.next` or `page.nextCursor`.

### Why aren't totalCount/totalPages mandatory?

Exact counts can be expensive under broad filters, become stale immediately, and offer no stable "total pages remaining" in live pagination. If a UI needs a count, return `totalCount` separately, clearly marked as **point-in-time**, possibly approximate or asynchronous. Avoid treating an instantaneous count as a promise that the whole traversal is frozen.

## 11. Designing secure, reusable cursors

A cursor should be an **opaque token** holding or referencing required state. Never treat Base64 as security encryption; putting tenant IDs, emails, or private fields in bare Base64 leaves them readable by clients.

Logical payload before signing/encrypting or storing server-side:

```json
{
  "v": 1,
  "mode": "live",
  "sort": "createdAt:desc,id:desc",
  "anchor": null,
  "last": {
    "createdAt": "2026-11-18T08:58:00Z",
    "id": "ord-50"
  },
  "filterHash": "hash-of-canonical-query",
  "scopeHash": "hash-of-authorized-scope",
  "limit": 2,
  "expiresAt": "2026-11-18T09:30:00Z"
}
```

In use:

1. **Sign and verify integrity**, e.g., HMAC with a securely managed key; encrypt or use a server-side reference if carrying sensitive data.
2. **Bind to filter, sort, limit, and access scope**; reject or require restarting if a client alters filters while keeping an old cursor.
3. **Check expiration and token version**; support key rotation and format versioning.
4. **Re-authenticate and re-authorize every request**, never treating the token as a data access grant.
5. **Canonicalize filters before hashing** so equivalent parameter orderings do not fail spuriously; never inject raw sort keys into SQL.
6. **Enforce resource bounds:** token length, page counts, limit caps, snapshot lifetimes, and per-client quotas.

Tampered or unparseable cursors typically return **400 Bad Request** with an error code like `pagination.invalid_cursor`. Expired cursors can return **400**, **410 Gone**, or another 4xx per API semantics; HTTP does not mandate 410 for all expired cursors. Publish the status and how clients **restart from page 1**. If a snapshot has been purged, never silently fall back to live mode using the old token.

### When the previous page's last record is deleted

This highlights a practical advantage of storing **sort keys** in cursors. If B was just deleted, the cursor still holds `(createdAt_B, id_B)`; the next SELECT retrieves records smaller than those keys without needing to look up B again. An ID-only cursor that tries to query B to recover its timestamp fails once B is deleted, unless keys can be recovered elsewhere.

## 12. Keyset SQL in PostgreSQL

Given the table:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_minor_units BIGINT NOT NULL
);

CREATE INDEX idx_orders_tenant_status_created_id
  ON orders (tenant_id, status, created_at DESC, id DESC);
```

First page with `status=OPEN`:

```sql
SELECT id, created_at, status, total_minor_units
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

With the previous page's cursor:

```sql
SELECT id, created_at, status, total_minor_units
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

In anchored mode, add `(created_at,id) <= (:anchor_created_at,:anchor_id)` on subsequent pages, capturing the anchor from page 1 and persisting it in the cursor. This bounds keys ahead of the traversal start, subject to the caveats explained in Section 8.

### Why fetch `limit + 1`?

Suppose the client requests `limit=20`. The server fetches up to 21 records:

- Return the first **20** records to the client.
- If a **21st** record exists, `hasNext=true`.
- Point the cursor to **the last record actually returned** (the 20th), never the 21st.
- If no 21st record exists, `hasNext=false`.

Never use `rows.size() == limit` to guess another page exists: if exactly 20 rows remain, that is the final page. Nor is `COUNT(*)` needed to compute `hasNext` here.

### Conditions that make keyset slow or incorrect

- Order or filters do not align with indexes; queries fall back to large sorts/scans.
- Mixing sort directions, NULLs, or collations without matching comparators.
- Paginating by mutable `updated_at` or ranking scores while promising zero duplicates/skips.
- One-to-many joins multiplying rows before applying LIMIT.
- DBMS lacks matching tuple comparison; requires properly ordered `OR`/`AND` predicates.
- Non-unique timestamp key missing an ID tie-breaker.
- Changing permissions or filters without validating token scope.

## 13. Java/Spring implementation example: separating cursors from data queries

This outlines a Spring Boot API on PostgreSQL, illustrating **clean responsibility boundaries and page retrieval**; `CursorCodec`, `OrdersDao`, and DTOs must be implemented per project. No Spring SDK magically guarantees snapshots merely via `Pageable`.

### 13.1. Contract types

```java
record SortKey(Instant createdAt, UUID id) {}

record PageCursor(
    int version,
    SortKey lastKey,
    SortKey anchorKey, // null for live; used for anchored
    String queryFingerprint,
    Instant expiresAt
) {}

record OrderDto(UUID id, Instant createdAt, String status) {}

record PageResult<T>(
    List<T> items,
    String nextCursor,
    boolean hasNext,
    String consistency
) {}
```

Fields inside `PageCursor` represent logical state, **not** JSON for clients to construct. `CursorCodec` must verify signatures/tokens and reject invalid versions, mismatched filters/scopes, or expired tokens.

### 13.2. Fetching pages after cursor verification

```java
// Java 17+ / Spring; illustrative snippet omitting imports and wiring.
@Service
class OrderQueryService {
    private final OrdersDao dao;
    private final CursorCodec cursorCodec;

    OrderQueryService(OrdersDao dao, CursorCodec cursorCodec) {
        this.dao = dao;
        this.cursorCodec = cursorCodec;
    }

    PageResult<OrderDto> list(
        UUID authorizedTenantId,
        String status,
        int requestedLimit,
        String cursorToken
    ) {
        int limit = Math.max(1, Math.min(requestedLimit, 100));
        String fingerprint = canonicalFingerprint(
            authorizedTenantId, status, limit, "createdAt:desc,id:desc"
        );

        PageCursor cursor = (cursorToken == null)
            ? null
            : cursorCodec.decodeAndVerify(cursorToken, fingerprint);

        // DAO always enforces server-side tenant/status conditions;
        // never grant tenant access merely because a cursor claims it.
        List<OrderDto> fetched = dao.findAfter(
            authorizedTenantId,
            status,
            cursor == null ? null : cursor.lastKey(),
            limit + 1
        );

        boolean hasNext = fetched.size() > limit;
        List<OrderDto> items = fetched.subList(
            0, Math.min(fetched.size(), limit)
        );

        String next = null;
        if (hasNext && !items.isEmpty()) {
            OrderDto last = items.get(items.size() - 1);
            PageCursor nextState = new PageCursor(
                1,
                new SortKey(last.createdAt(), last.id()),
                null, // Live mode in this example
                fingerprint,
                Instant.now().plus(Duration.ofMinutes(20))
            );
            next = cursorCodec.encodeAndSign(nextState);
        }
        return new PageResult<>(items, next, hasNext, "live");
    }

    private String canonicalFingerprint(
        UUID tenant, String status, int limit, String sort
    ) {
        // Implement via canonical serialization + secure hash.
        throw new UnsupportedOperationException("Contract illustration");
    }
}
```

**Note:** `canonicalFingerprint` above is a stub clarifying responsibility, not runnable production code. Production requires full canonicalization, `status` validation, Problem Details mapping for bad cursors, tenant extraction from security context, and token length caps. When no records follow the page, `nextCursor=null`. When `limit` changes between requests, the contract may reject old cursors; this example binds `limit` into the fingerprint.

### 13.3. Key-based DAO query

```java
// Pagination predicate outline, omitting RowMapper mapping.
List<OrderDto> findAfter(UUID tenantId, String status,
                         SortKey after, int fetchSize) {
    String sql = """
        SELECT id, created_at, status
        FROM orders
        WHERE tenant_id = :tenantId
          AND status = :status
        """ +
        (after == null ? "" :
            " AND (created_at, id) < (:afterCreatedAt, :afterId)") +
        """
        ORDER BY created_at DESC, id DESC
        LIMIT :fetchSize
        """;

    // Use NamedParameterJdbcTemplate and typed bind parameters.
    // Append only fixed server SQL fragments, never arbitrary input.
    return executeQueryWithBoundParameters(sql, tenantId, status,
                                           after, fetchSize);
}
```

`executeQueryWithBoundParameters` is an assumed helper. The code demonstrates that `tenant`/`status`/`after`/`limit` are **bound**; sort direction is **allowlisted** rather than built from query strings. With Spring Data JPA, implement keyset via suitable queries/repositories; `PageRequest.of(page, size)` defaults to page/offset pagination and does not automatically switch to keyset.

### 13.4. Controller and HTTP response

```java
// Reads tenant from security context and maps to HTTP response.
@GetMapping("/orders")
ResponseEntity<PageResult<OrderDto>> listOrders(
    @RequestParam String status,
    @RequestParam(defaultValue = "20") int limit,
    @RequestParam(required = false) String cursor
) {
    UUID tenantId = currentAuthorizedTenantId();
    return ResponseEntity.ok()
        .cacheControl(CacheControl.noStore())
        .body(orderQueryService.list(tenantId, status, limit, cursor));
}
```

This is a structural snippet omitting imports, authentication setup, validation, and error mapping. In real applications, **per-order** access rules can go beyond tenant filtering; DAOs and policies must enforce full authorization before returning data.

## 14. Errors and client behavior when cursors are unusable

A paginated API needs an explicit error contract:

| Scenario | Suggested status | Machine-readable code | Client behavior |
| --- | --- | --- | --- |
| `limit` out of range or unsupported sort | 400 | `pagination.invalid_parameter` | Fix request |
| Malformed cursor or invalid signature | 400 | `pagination.invalid_cursor` | Restart from page 1 |
| Cursor belongs to different filter/sort | 400 | `pagination.cursor_query_mismatch` | Do not reuse token on new query |
| Expired cursor | 400 or 410 per contract | `pagination.cursor_expired` | Start a new traversal |
| Requested snapshot already purged | 410 or defined status | `pagination.snapshot_unavailable` | Create new snapshot, handle data changes |
| Client lacks permission for collection | 403 or 404 per policy | `auth.access_denied` | Do not leak data |
| Snapshot store unavailable | 503 when appropriate | `service.temporarily_unavailable` | Bounded retry if safe |

Illustrative invalid cursor response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/pagination/invalid-cursor",
  "title": "Cannot continue list",
  "status": 400,
  "detail": "The next-page token is no longer valid. Please reload from the start.",
  "code": "pagination.invalid_cursor"
}
```

Never include decoded cursor internals, signing keys, SQL, or sensitive identities in error responses. `code` is an API-defined extension; `type`, `title`, and standard fields follow RFC 9457. If restarting is costly, provide a snapshot/export regeneration action per contract.

## 15. Caching, ETags, and collection consistency

In REST, GET responses can be cached under HTTP rules. However, **one GET page carrying an ETag does not place all pages into one snapshot**:

- An ETag validates the representation of **a single response/URI** under HTTP conditional requests; it does not lock data across other page URIs.
- HTTP `304 Not Modified` saves bandwidth when a page's representation is unchanged per its validator, **without guaranteeing** the next page comes from the same point in time.
- When responses vary by user, tenant, permissions, or language, caches must partition properly to prevent data leakage.
- On rapidly changing collections, cached TTLs can mix an old page 1 with a newer page 2; clearly document live semantics and when clients should refresh.
- Cursors carrying personal tokens or snapshot IDs must not enter unpartitioned shared cache keys; apply `private`/`no-store` as needed.

If "the entire traversal stays on one version" is required, back pages with a **genuine snapshot mechanism**. Adding a `snapshotTime` field without historical querying **does not create** snapshot consistency.

## 16. Testing inserts/deletes between requests

Testing pagination only against static fixtures misses the exact bugs we need to catch. Issue two separate HTTP requests and **mutate the database in between**. For PostgreSQL, use Testcontainers or a test DB matching production sorting and features.

### Test matrix

| Scenario | Expected OFFSET/LIMIT | Keyset with immutable keys | What to assert |
| --- | --- | --- | --- |
| No data changes | Sequential traversal | Sequential traversal | Each item appears exactly once |
| Insert X ahead of page 1's last key | Can duplicate item | Does not duplicate due to positional shift ahead of cursor | ID B does not repeat in keyset |
| Delete A ahead of page 1's last key | Can skip C | C still appears on the next page | C is returned in keyset |
| Delete B itself (last item of page 1) | OFFSET shifts positions | Cursor retains B's keys and continues cleanly | No need for B to still exist |
| Insert Y with key after B | Page 2 changes | **Y can appear** | Do not assert keyset is a snapshot |
| Two items sharing timestamp | Order can be non-deterministic | ID tie-breaker prevents skipping one | Cover tied sort keys |
| Update sort field on viewed item | Prone to duplicates/skips | **Can still duplicate/skip** | Document limit or use snapshot |
| Update `status` removing item from filter | Result set mutates | Result set still mutates | Do not promise initial item count |
| Filter/tenant changed between pages | Wrong scope if unchecked | Cursor rejected on mismatch | Zero cross-tenant leakage |
| Tampered or expired cursor | N/A | Error per contract | No SQL injection or token bypass |
| Page has exact `limit` items and no more | Needs extra check | `limit+1` confirms no next page | `hasNext=false` |
| Empty page | Returns empty array | Returns empty array | 200 and clean ending cursor |

### Integration test example (JUnit-style pseudocode)

```java
@Test
void deletingAnEarlierRowDoesNotSkipNextKeysetItem() {
    // Fixed data: A > B > C > D > E by createdAt, id.
    seedOrderedOrders("A", "B", "C", "D", "E");

    Page first = httpGetOrders("limit=2");
    assertIds(first.items(), "A", "B");
    String next = first.nextCursor();

    deleteOrder("A"); // mutation occurs between two HTTP requests

    Page second = httpGetOrdersWithCursor(next);
    assertIds(second.items(), "C", "D");
}

@Test
void insertionBeforeCursorDoesNotRepeatPreviousItem() {
    seedOrderedOrders("A", "B", "C", "D", "E");
    Page first = httpGetOrders("limit=2");
    assertIds(first.items(), "A", "B");

    insertOrderBetween("A", "B", "X"); // X sits ahead of B

    Page second = httpGetOrdersWithCursor(first.nextCursor());
    assertIds(second.items(), "C", "D");
}

@Test
void insertionAfterCursorCanAppearInLiveMode() {
    seedOrderedOrders("A", "B", "C", "D", "E");
    Page first = httpGetOrders("limit=2");

    insertOrderBetween("B", "C", "Y"); // Y sits after cursor B

    Page second = httpGetOrdersWithCursor(first.nextCursor());
    assertIds(second.items(), "Y", "C");
}
```

This is **pseudocode**; helpers `seedOrderedOrders`, `httpGetOrders`, `deleteOrder`, and `insertOrderBetween` must be implemented in the project. Seed deterministic sort keys and commit independent transactions before subsequent GETs. Never rely on `Thread.sleep()` or wall-clock timing. When inserting at a target position, assign `createdAt`/ID values so the test order is unambiguous.

### Snapshot tests must be stricter

If an API promises snapshots, also assert:

1. Records **inserted after snapshot cutoff** never appear.
2. Records **present at cutoff** and later deleted still appear with their snapshot state if data policies allow.
3. Record fields updated afterward do not change inside the old snapshot.
4. Expired or canceled snapshot cursors fail accurately rather than silently serving live data.
5. Tenant/authorization checks apply on every snapshot read; snapshots never bypass permissions or deletion requirements.

A snapshot freezing only IDs without freezing values **will fail** assertion 3. Specify clearly whether a snapshot guarantees membership, content, or both.

## 17. Choosing an approach by need and cost

| Problem | Preferred approach | Reason | Trade-off to accept / resolve |
| --- | --- | --- | --- |
| Interactive product list, continuous mutations | **Live** keyset with stable sort keys | Smooth scrolling, efficient on large sets | New items can appear or be missed mid-traversal |
| Admin table needing jump to page 50 | OFFSET for page jumping or dedicated search | Convenient random page access | Positions shift; deep OFFSET can be costly |
| Append-only event feed with monotonic keys | Keyset + anchor if key model permits | Keeps new head items out of traversal | Backfills and delayed commits still need attention |
| Full order export at cutoff date | Snapshot/export job with explicit version | Needs consistent set and values | Snapshot cost, history storage, generation time |
| Transaction reconciliation | Snapshot/version or verified watermark pipeline | Zero missed or double-counted transactions at cutoff | Requires source-of-truth mechanism, completeness checks |
| Search with frequently changing ranking | Search backend point-in-time if available | Changing ranks break plain cursors | TTL, index size, latency, access control |

OFFSET fits small, rarely changing datasets or UIs accepting shifting pages while needing page-number jumps. Keyset excels at sequential reads over large, well-indexed sets. Snapshots cost more yet are indispensable when contracts demand **exact data at one version**.

### Questions to ask before designing

- Are users casually **browsing**, or performing work where **zero omissions** are mandatory?
- Can sort fields mutate, be NULL, or collide across many records?
- Can new inserts arrive with older keys (backfills, delayed jobs, historical imports)?
- Are page numbers, exact totals, or arbitrary page jumps required?
- How large is the dataset and how long can snapshots be retained within latency/storage budgets?
- If access is revoked mid-traversal, may the client continue viewing previously issued records?
- Are auditability/resume, cache/index cost caps, and per-traversal request caps needed?

## 18. Practice exercise: designing a transaction-history API

An internal finance system exposes `GET /transactions` for authorized administrators. Initial data:

```text
Transaction  CreatedAt         Amount
T5           11:00             +100
T4           10:00              -40
T3           09:00             +200
T2           08:00              -30
T1           07:00              -10
```

The API returns two records per page, sorted by `createdAt DESC, id DESC`. After the client receives `T5, T4`:

- Another staff member creates `T6` at 10:30.
- Transaction `T5` is hidden from the current query scope per business policy.
- A historical record `T0` is re-imported with `createdAt=08:30`.

### Task A — Simulating OFFSET and keyset

1. Write the list state after each event; compute `OFFSET 2` contents.
2. Compute keyset contents when the cursor holds `T4`'s keys.
3. Explain why deleting/hiding an item ahead of the cursor does not make keyset skip a position.
4. Determine whether `T0` (late-arriving record) appears on the next page under live keyset or anchored keyset.

**Hint:** `T6` at 10:30 precedes T4 so keyset resuming after T4 excludes T6; `T0` at 08:30 follows T4 so it can appear. Even an anchor from T5 does not exclude T0. Hiding T5 shifts OFFSET's positions.

### Task B — Defining the contract

Design two modes:

| Mode | Goal | Suggested implementation |
| --- | --- | --- |
| `live` | Display latest history in UI | Keyset cursor; accepts mutating data and offers refresh |
| `export-snapshot` | Export exact transactions at cutoff for reconciliation | Versioned snapshot/export job; returns snapshot ID and expiring download mechanism |

Specify which mode guarantees membership, which guarantees transaction values, and how deleted or revoked records are handled.

### Task C — Designing cursors and indexes

Propose a cursor payload carrying `lastKey`, sort, filter fingerprint, tenant/scope binding, and expiry. Pick a matching index:

```sql
CREATE INDEX idx_tx_tenant_created_id
  ON transactions (tenant_id, created_at DESC, id DESC);
```

Write SQL using `LIMIT :limit_plus_one` and `(created_at,id) < (:last_created_at,:last_id)`. If adding status or start-date filters, explain index impact and how to prevent cursors from being reused across mismatched filters.

### Task D — Testing

Write integration tests for inserts before/after the cursor, deleting the first row, deleting the exact last row of page 1, tied timestamps, changed filters, expired cursors, and permission revocation. In snapshot mode, verify membership and values stay frozen at cutoff; include reconciliation assertions on transaction count and sum of amounts.

### Task E — Risk analysis

Suppose the requirement is "every transaction existing when the report opens must be exported exactly once". Explain why **merely replacing OFFSET with a cursor is insufficient**; propose a snapshot or watermarked export job with completeness verification. Discuss snapshot storage costs, export duration, handling deleted data, and restricting access permissions.

### Grading rubric (100 points)

| Criterion | Points |
| --- | ---: |
| Accurately simulating OFFSET duplicates/skips | 20 |
| Correct keyset, tie-breaker, SQL, and index | 20 |
| Distinguishing live, anchored, snapshot, and their limits | 25 |
| HTTP/cursor contract, security, and error handling | 15 |
| Testing mutating data and access permissions | 15 |
| Analyzing performance, cost, and business fit trade-offs | 5 |

## 19. Mistakes to avoid

1. **Paginating without `ORDER BY`:** order is unguaranteed and pages shift even without writes.
2. **Using only a timestamp in the cursor:** tied-timestamp rows can be skipped.
3. **Assuming a cursor is a snapshot:** new items whose keys follow the cursor can still appear.
4. **Assuming a creation-time anchor guarantees a snapshot:** backfills, late commits, updates, and deletes break that assumption.
5. **Sorting by mutable fields while promising zero duplicates/skips:** rows can jump across the cursor boundary.
6. **Holding DB transactions open while users scroll:** bloats row retention and holds connections.
7. **Treating Base64 tokens with sensitive data as confidential:** Base64 is trivially decoded; sign and encrypt or use server-side tokens.
8. **Trusting `tenantId` in a cursor without authorization:** cursors never replace permission checks.
9. **Letting clients switch filters while reusing an old cursor:** keyset becomes inconsistent.
10. **Running `COUNT(*)` on every request for `totalPages`:** wastes resources and implies a fixed page count.
11. **Silently falling back to live mode when a snapshot expires:** breaks the guarantee clients rely on.
12. **Testing only with static data:** misses inserts/deletes occurring between requests.
13. **Using `206 Partial Content` for every paginated response:** misuses HTTP Range semantics.
14. **Freezing snapshot IDs without freezing row contents:** values can change before later pages are read.

## 20. Self-check questions

1. Given `A,B,C,D,E`, page size 2, client already read `A,B`: inserting `X` before B makes OFFSET 2 return what, and why?
2. If A is deleted before calling OFFSET 2, which item can be skipped?
3. How does a cursor holding the previous page's last key differ from OFFSET?
4. If the previous page's last item is deleted, what must a keyset cursor store to resume cleanly?
5. Why is `ORDER BY created_at DESC, id DESC` needed instead of only `created_at DESC`?
6. How does inserting record Y with a key smaller than cursor B affect live keyset?
7. Under `updated_at DESC`, why can keyset still duplicate or skip items?
8. Does an anchor from page 1's first record block late-imported historical records with old `createdAt`?
9. Why doesn't single-request `REPEATABLE READ` isolation provide a snapshot across independent HTTP requests?
10. Does an ID-only snapshot guarantee record values stay unchanged? What else is needed?
11. How does `limit + 1` determine `hasNext` without `COUNT(*)`?
12. If a client changes `status=OPEN` to `status=CLOSED` while keeping the old cursor, how should the server respond?
13. Can a signed cursor replace tenant access checks?
14. Does an ETag on one page guarantee subsequent pages belong to the same snapshot?
15. For exporting a ledger with zero omissions or duplicates, do you pick live, anchored, or snapshot? What evidence proves completeness?

**Key takeaway:** each page of a REST collection can be evaluated at a different point in time. **OFFSET** easily duplicates or skips items when elements ahead of the current position are inserted or deleted; **keyset/cursor** resumes from stable keys and avoids positional shifting bugs, yet **does not automatically provide a snapshot** against older-key inserts, updates, deletes, or filter/permission changes. For consistent traversal, specify the required guarantee explicitly, use a total order, protect cursors, test mid-traversal mutations, and promise snapshots only when the system can truly reconstruct the exact versioned dataset.
