# Offset Pagination and Its Limitations When Data Mutates

A list API should generally avoid sending every record in a single response. For thousands of orders, events, or products, **pagination** lets clients read in chunks, shrinks response payloads, and bounds processing time. The most common approach is **offset pagination**: the client specifies a starting position and how many records to retrieve.

For instance, `GET /v1/orders?offset=20&limit=10` requests up to 10 orders starting from the 21st position in a defined sort order. This model is easy to understand and makes "page 1, 2, 3" UIs straightforward, yet it has a limitation: **when records are inserted, deleted, or updated between two calls, record positions can shift**. Clients may receive duplicate records, skip records, or observe totals inconsistent with page contents.

This lesson belongs to the chapter **Designing Queries, Collections, and Pagination** of the **INTEGRATION_API_FUNDAMENTALS** module. Its goal is designing APIs as communication contracts between systems: clearly defining `offset`/`limit`, understanding interactions with sorting and filtering, evaluating consistency, performance, and security, and choosing alternatives when data mutates rapidly.

After this lesson, you will be able to explain offset mechanics accurately, analyze duplicate and skipped-record scenarios during pagination, structure helpful response metadata, identify when to use cursor/keyset or snapshot pagination, and design proper test suites for list APIs.

## 1. Minimum Contract of a Paginated Endpoint

Consider an order management API:

```http
GET /v1/orders?offset=0&limit=3&sort=-createdAt,-id HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

Key components:

| Component | Meaning | Example |
|---|---|---|
| `offset` | Number of records to **skip** from the start of the filtered, sorted set; typically starts at `0` | `offset=0`, `offset=3` |
| `limit` | Maximum number of records returned in a single call | `limit=3` |
| `sort` | Sorting rule determining record order before skipping | `-createdAt,-id` |
| Filters | Restricts which records qualify to appear in the list | `status=paid` |
| Access scope | Only records the caller is authorized to view belong to the result set | Tenant scope from access token |

In this example, `-` is **an illustrative convention specific to this API** indicating descending order (newest first). Not every API uses `sort=-field`; publish each service's official syntax.

To understand `offset` properly, picture the server executing three logical steps:

1. Filter records by access permissions and query predicates.
2. Sort the result set using a deterministic ordering.
3. Skip the first `offset` records and return up to `limit` subsequent records.

Concretely, given sorted list `[A, B, C, D, E, F, G]`:

| Request | Positions Fetched | Result |
|---|---|---|
| `offset=0&limit=3` | 1–3 | `[A, B, C]` |
| `offset=3&limit=3` | 4–6 | `[D, E, F]` |
| `offset=6&limit=3` | 7–9 (if any) | `[G]` |
| `offset=9&limit=3` | Starts past end of list | `[]` |

**`offset` is the number of records to skip, not a page number.** If an API also supports `page`, document explicitly whether pages are 0-based or 1-based and never mix the two conventions.

For **1-based** pages, the standard formula is:

\[
\text{offset}=(\text{page}-1)\times\text{limit}
\]

For example, page 4 with 25 items per page corresponds to `offset=75`. This formula holds only when `limit` stays constant across pages, and arithmetic must be checked against integer overflow.

## 2. Why Must a Stable Sort Order Be Defined?

Without an explicit sort order, a database **does not guarantee** returning rows in the order the client expects. Running the same `offset` and `limit` twice can produce different results whenever execution plans, data, or storage layouts change.

Even `ORDER BY created_at DESC` is insufficient when multiple records share the same `created_at`. Suppose:

| ID | `createdAt` |
|---|---|
| `ord_A` | `2026-11-27T09:00:00Z` |
| `ord_B` | `2026-11-27T09:00:00Z` |
| `ord_C` | `2026-11-27T09:00:00Z` |

All three tie on the primary sort key; without a tie-breaker defined by the server, the order among A, B, and C is undefined. This easily causes page drift when tied rows sit across a page boundary.

The solution is defining a **deterministic total order** over accessible records, usually via a unique secondary key:

```sql
SELECT id, created_at, status, total_minor
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset;
```

In this example:

- `created_at DESC` places newer orders first.
- `id DESC` breaks ties among rows sharing the same timestamp.
- `id` must be unique within the result set; otherwise another tie-breaker is required.
- `tenant_id` comes from the verified identity or trusted context—never trust a client-supplied tenant parameter blindly.

Consistent rules are also needed for `null` ordering, string collation, timezones, and timestamp precision when sorting on those fields. `DESC` only controls comparison direction; it does not settle edge-value policies by itself.

**Deterministic ordering is necessary but not sufficient.** Even with `ORDER BY created_at DESC, id DESC`, if the dataset mutates between two requests, record positions still shift.

## 3. How Mutating Data Causes Duplicate Records

Suppose a client reads orders newest-first. Initially the server holds:

```text
Time T0 — dataset:
Position:  0  1  2  3  4  5
Record:    A  B  C  D  E  F
```

The client fetches the first page:

```http
GET /v1/orders?offset=0&limit=3 HTTP/1.1
```

```json
{
  "items": [{"id": "A"}, {"id": "B"}, {"id": "C"}],
  "pagination": {
    "offset": 0,
    "limit": 3,
    "hasMore": true
  }
}
```

Immediately afterward, another system creates a new order X. Because X is newest, it goes to the front:

```text
Time T1 — after inserting X:
Position:  0  1  2  3  4  5  6
Record:    X  A  B  C  D  E  F
```

The client requests the next page normally:

```http
GET /v1/orders?offset=3&limit=3 HTTP/1.1
```

The result is now:

```json
{
  "items": [{"id": "C"}, {"id": "D"}, {"id": "E"}],
  "pagination": {
    "offset": 3,
    "limit": 3,
    "hasMore": true
  }
}
```

The client received `C` on **both page 1 and page 2**:

| Page | Records Received by Client |
|---|---|
| Page 1 at T0 | `A, B, C` |
| Page 2 at T1 | `C, D, E` |
| Combined pages | `A, B, C, C, D, E` |

The cause is not a buggy SQL query. **Offset is a relative position in the result set at query execution time.** When X was inserted at the top, C shifted from position 2 to 3. The client still asked to skip three rows, so it received C again.

Deduplicating by unique ID in the UI can soften visual impact for end users, yet **it does not turn pages into a consistent snapshot** and does not guarantee all records are visited.

## 4. Deleting Data Can Cause Clients to Skip Records

Keep the initial dataset:

```text
T0: A  B  C  D  E  F
Page 1 (offset=0, limit=3): A, B, C
```

After page 1, record B is deleted or leaves the filter set (e.g., status change), leaving:

```text
T1: A  C  D  E  F
          ↑
      D is now at position 2
```

The client calls `offset=3&limit=3` and receives:

```text
Page 2 at T1: E, F
```

D was never returned on page 1, yet shifted from position 3 to position 2; the next request skips the first three rows `A, C, D`. Thus **D is skipped**.

| Mutation Between Requests | Potential Outcome |
|---|---|
| Insert record before the page boundary | An older record is pushed into the next page and may appear twice |
| Delete record before the page boundary | An unread record shifts into the skipped prefix and may be lost |
| Sort field changes, shifting record position | May duplicate or skip, depending on shift direction |
| Filter condition changes on a record | Record enters/leaves the set, shifting subsequent offsets |
| Permission/tenant visibility changes | Visible record set shifts, invalidating prior page positions |

Notably, **updates** can also shift pages without any inserts or deletes. For example, sorting by `updatedAt DESC` moves any edited record to the top. On frequently updated feeds, that sort makes offset unsuitable for full traversal.

## 5. "Stable Sorting" Differs from a "Consistent Snapshot"

Distinguish three guarantees:

| Property | Meaning | Satisfied by One Query with `ORDER BY ... id`? |
|---|---|---|
| **Deterministic ordering** | Given the same dataset, order among records is unambiguous | Yes, if comparison keys establish a total order |
| **Single-request consistency** | One query reads data consistent with the DB's isolation level | Depends on DB and transaction/isolation |
| **Cross-page consistency** | Separate HTTP calls traverse a single fixed set of records | No, with offset and independent queries |

In MVCC databases, a single SQL query sees a snapshot within its transaction/isolation scope. However, **two separate HTTP requests do not automatically share a snapshot**; a valid page 1 query does not mean page 2 reads the same data state.

Holding a database transaction open across multiple HTTP requests while a user clicks "Next" ties up connections, retains row versions, and causes timeouts. If the business needs an exact scan at a point in time, implement **a managed-lifecycle snapshot mechanism** rather than keeping transactions open indefinitely.

The insert-X and delete-B examples above depict **independent requests running against live state**, a very common implementation for list APIs.

## 6. Choosing `limit` Bounds and Input Rules

The API contract should specify:

- `offset` starts at **0** and must be a non-negative integer.
- `limit` is a positive integer with a default and upper bound.
- Whether `limit=0` is allowed; usually reject it unless the API documents a special purpose.
- Whether a maximum `offset` applies; if so, explain how clients access deeper data.
- If `limit` exceeds the max, whether the API **rejects** or **clamps**; pick one clear rule.
- Filter and sort parameters must stay constant when moving between pages.

Suppose the illustrative endpoint adopts:

| Parameter | Default | Valid Range | Behavior When Invalid |
|---|---:|---|---|
| `offset` | 0 | Integer from 0 to 100,000 | `400 Bad Request` |
| `limit` | 20 | Integer from 1 to 100 | `400 Bad Request` |
| `sort` | `-createdAt,-id` | Allowed sort specs | `400 Bad Request` |
| `status` | Unfiltered | Published status enum value | `400 Bad Request` if invalid |

These numbers are **illustrative design choices**. Large reporting APIs, admin tables, or real-time feeds may have completely different bounds.

With `offset=100001` under the contract above, the server returns an input error per policy. With `offset=90000` (valid, yet beyond current row count), returning **`200 OK` with `items: []`** is usually appropriate: it is an empty page of a valid query. Never default to `404 Not Found` just because a high-offset page has no items.

### 6.1. Integer Overflow Checks

When converting page numbers to offsets or computing `offset + limit`, check integer limits of your runtime and DB. For instance, `page=999999999999` can overflow 32-bit integers or lose precision in JavaScript past `Number.MAX_SAFE_INTEGER`.

In HTTP APIs, query params arrive as **strings**. Parse strictly and reject values like `-1`, `2.5`, `1e309`, unsupported whitespace/formatting, or out-of-range numbers rather than coercing loosely.

### 6.2. Illustrative OpenAPI Snippet

The following describes `offset` and `limit` in OpenAPI syntax; this is only an **excerpt** of an operation definition:

```yaml
parameters:
  - name: offset
    in: query
    required: false
    description: Number of records to skip after filtering and sorting; starts at 0.
    schema:
      type: integer
      minimum: 0
      maximum: 100000
      default: 0
  - name: limit
    in: query
    required: false
    description: Maximum number of records returned per call.
    schema:
      type: integer
      minimum: 1
      maximum: 100
      default: 20
```

`default` in the schema documents expected behavior, yet populating omitted values is the responsibility of configured application logic/tooling; never assume every validator automatically injects defaults.

## 7. Designing Responses and Pagination Metadata

A response can include the list plus a metadata object:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id": "ord_A", "createdAt": "2026-11-27T09:30:00Z"},
    {"id": "ord_B", "createdAt": "2026-11-27T09:29:00Z"},
    {"id": "ord_C", "createdAt": "2026-11-27T09:28:00Z"}
  ],
  "pagination": {
    "offset": 0,
    "limit": 3,
    "returned": 3,
    "hasMore": true,
    "nextOffset": 3
  }
}
```

Field meanings:

| Metadata | Role | What to Understand |
|---|---|---|
| `offset` | Offset actually used by the server | Do not confuse with page index |
| `limit` | Applied record cap | May differ from client request if contract allows clamping |
| `returned` | Actual count of items in `items` | May be less than `limit` |
| `hasMore` | Whether at least one more item exists after this page at query time | Can change immediately after response is sent |
| `nextOffset` | Suggested offset for fetching the next page | Meaningful only with identical filter/sort/limit |
| `totalCount` (optional) | Total matching records under filter/permissions | Incurs cost and can change between requests |

When `hasMore: false`, omit `nextOffset` or return `null` consistently. Clients should never infer another page exists solely because `returned === limit`; when total records are an exact multiple of `limit`, a reliable indicator of "more" is needed.

### 7.1. Using `limit + 1` to Determine the Next Page

A common way to compute `hasMore` without running `COUNT(*)`:

1. Receive `limit = 3`.
2. Query up to **4 rows** starting at the current `offset`.
3. Return only the first 3 rows.
4. If a fourth row was actually read, set `hasMore = true`.

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one OFFSET :offset;
```

For example, when requesting 3 items, if the internal query reads `[A, B, C, D]`, return `[A, B, C]` with `hasMore: true`. If it reads only `[A, B, C]`, set `hasMore: false` **as of query execution time**.

This avoids a total-count query on every page, though it still pays the cost of skipping deep offsets and does not prevent mutations before the next call. The extra `+ 1` row must also be accounted for in internal limits.

### 7.2. `totalCount` Can Be Expensive and Quickly Stale

Some UIs display "1,240 results" or "page 3/62." However, `COUNT(*)` over large sets with complex filters or row-level permissions can be expensive. Moreover:

- `totalCount` reflects a point-in-time count, not a guarantee for subsequent pages.
- Separate data and count queries can see different states depending on transactions/isolation.
- If filters change, prior totals no longer reflect the new set.
- Never leak counts of records the caller **is not authorized to know**; `COUNT` must enforce the same permission scope as the list.

An API may omit `totalCount`, or publish `totalCountIsApproximate`/`countedAt` if using estimates or caches. Avoid labeling an approximate count as "exact" without explanation.

For apps needing only a "Load more" button, `hasMore` usually suffices. For reports requiring exact point-in-time totals, use snapshots or dedicated jobs.

### 7.3. Navigation Links and Preserving Parameters

An API can provide a `next` link in JSON or the HTTP `Link` header:

```http
Link: </v1/orders?status=paid&sort=-createdAt,-id&offset=3&limit=3>; rel="next"
```

If the client calls `GET /v1/orders?status=paid&offset=0&limit=3`, the next-page link must preserve `status=paid`, `sort`, and all active filters. Changing filters while keeping the old offset is not "paging"; the client must reset to `offset=0`.

Links are solely **navigational** and do not prove the next page belongs to the same snapshot. If a snapshot mechanism exists, links must also carry snapshot information safely.

## 8. Backend Implementation: Validating Input, Sort, and Permissions

Pseudocode close to JavaScript/TypeScript, using a repository capable of paginated queries:

```javascript
const MAX_LIMIT = 100;
const MAX_OFFSET = 100_000;

function parseDecimalInteger(value, fallback) {
  if (value === undefined) return fallback;
  if (typeof value !== "string" || !/^(0|[1-9]\d*)$/.test(value)) {
    throw badRequest("INVALID_PAGINATION");
  }
  const n = Number(value);
  if (!Number.isSafeInteger(n)) {
    throw badRequest("INVALID_PAGINATION");
  }
  return n;
}

async function listOrders(request, principal) {
  const offset = parseDecimalInteger(request.query.offset, 0);
  const limit = parseDecimalInteger(request.query.limit, 20);

  if (offset > MAX_OFFSET || limit < 1 || limit > MAX_LIMIT) {
    throw badRequest("PAGINATION_OUT_OF_RANGE");
  }

  // Illustrative API allows only one fixed sort.
  // If optional sorts are supported, use an allowlist of fields.
  const sort = "-createdAt,-id";
  if (request.query.sort !== undefined &&
      request.query.sort !== sort) {
    throw badRequest("UNSUPPORTED_SORT");
  }

  const status = validateOptionalStatus(request.query.status);

  const rows = await orderRepository.findVisibleOrders({
    tenantId: principal.tenantId,
    principal,
    status,
    orderBy: [
      {field: "createdAt", direction: "desc"},
      {field: "id", direction: "desc"}
    ],
    offset,
    limit: limit + 1
  });

  const hasMore = rows.length > limit;
  const items = rows.slice(0, limit).map(toPublicOrderSummary);

  return {
    items,
    pagination: {
      offset,
      limit,
      returned: items.length,
      hasMore,
      nextOffset: hasMore ? offset + limit : null
    }
  };
}
```

Key points of the example:

- Strictly parse query params; forbid negative offsets or out-of-bounds numbers.
- `limit + 1` computes `hasMore` without a full count.
- `sort` uses an allowlist rather than interpolating arbitrary column names into SQL, avoiding injection and unindexed queries.
- The repository always applies tenant/permission filters. Clients cannot switch tenants merely by editing query strings.
- Build responses from public DTOs to avoid leaking sensitive entity fields.

**This is pseudocode**, not production-ready code. Implement rate limiting, query timeouts, index governance, record-level authorization, DB error handling, and caching policies for your actual stack.

## 9. Performance: Why Are Deep Offsets Usually Expensive?

In many relational DBMSs, `LIMIT 20 OFFSET 100000` must still traverse, locate, or discard the preceding rows before returning the desired 20. Actual cost depends on indexes, query structure, filters, execution plans, data distribution, and storage engine; **`OFFSET` does not guarantee O(1) direct access to the 100,001st row**.

Typical observation:

| Query | Logical Rows Skipped | Risk |
|---|---:|---|
| `OFFSET 0 LIMIT 20` | 0 | Usually fine for rendering page 1 |
| `OFFSET 100 LIMIT 20` | 100 | Acceptable on moderate datasets |
| `OFFSET 10000 LIMIT 20` | 10,000 | Can require noticeably more work |
| `OFFSET 1000000 LIMIT 20` | 1,000,000 | Can cause high latency and heavy load |

These numbers show logical rows skipped, **not guaranteed query counts, exact physical scans, or performance benchmarks**. Always measure on real data and indexes.

### 9.1. Helpful Optimizations

- **Indexes matching filters and sort:** for tenant queries sorted by `created_at DESC, id DESC`, consider an index on `(tenant_id, created_at DESC, id DESC)` where appropriate for the engine and workload.
- **Cap `limit` and `offset`** so single requests cannot scan arbitrarily deep.
- Select only fields needed for the list; avoid per-row N+1 fetches for heavy data.
- When filtering by `status` and tenant frequently, inspect execution plans to pick composite indexes; never guess indexes.
- Use `limit + 1` for `hasMore` when totals are unnecessary, avoiding `COUNT(*)`.
- For "infinite scroll" or deep scans, evaluate **keyset/cursor pagination**.

Deep-offset limits are part of the contract. Once `MAX_OFFSET = 100000` is published, clients have clear guidance for deeper access—such as narrowing time filters, using cursors, or running async exports.

### 9.2. Security and Resource Isolation

A huge-offset request can consume substantial CPU/IO even with a small `limit`. That is a form of **unrestricted resource consumption**. Implement:

- Caps on depth, rate, and concurrent queries.
- Timeouts and query budgets on list endpoints.
- Restrictions on allowed filters/sorts to prevent expensive execution plans.
- Metrics broken down by endpoint, offset bucket, latency, and DB work; redact sensitive data in logs.
- Consistent authorization across `totalCount`, list retrieval, and link generation.

Pagination is not a data-security mechanism either. Proper `offset`/`limit` checks never replace per-record access control.

## 10. What Can Be Done When Data Mutates Continuously?

No single trick makes offset pagination "completely exact" in every scenario. Start from **the level of consistency the product requires**.

### 10.1. Accept a "Live" List and Handle UX Appropriately

Appropriate for admin tables, catalogs, or routine lookups where data mutates moderately and an occasional duplicate causes no serious harm.

Mitigations:

- Use deterministic ordering, a unique tie-breaker, and reasonable page sizes.
- Let users refresh the list from the beginning.
- Reset `offset` to 0 whenever filters or sort change.
- Optionally deduplicate by ID in the UI when appending "load more" pages.
- Display "Data may have changed" where helpful.

This **does not eliminate skipped records**. Deduplication makes the UI look cleaner, yet cannot restore records skipped due to deletions or sort changes.

### 10.2. Fix a Reference Point in Time

Some lists support an `asOf` or `snapshotId` parameter:

```http
GET /v1/orders?offset=0&limit=3&snapshotId=snap_9F2 HTTP/1.1
```

If the server genuinely maintains **the same dataset and ordering** across every page of a snapshot, offset can traverse stable positions within that snapshot.

Define the snapshot contract:

- When is a snapshot created and how long does it live?
- Does it freeze **the ID list and order**, or also the contents of each record?
- Which snapshots may a caller read, and what happens if permissions are revoked?
- When a snapshot expires, what error code does the client get and can it create another?
- Does the backend store materialized snapshots, query historical tables, or use versioning to fulfill that promise?

Simply adding `asOf=2026-11-27T09:00:00Z` while reading live tables **is not enough**. Filtering `createdAt <= asOf` excludes records created after that point, yet **cannot preserve deleted records, pre-update values, or prior sort positions**. Scanning the exact set at a point in time requires historical data or materialized snapshots under an explicit policy.

Large exports can use a background job that creates a snapshot and serves a result file when done, rather than keeping HTTP connections or DB transactions open.

### 10.3. Switch to Cursor/Keyset for Sequential Traversal

When the goal is continuous scrolling through a large feed in a suitable order, **keyset pagination** avoids deep-offset skipping costs and prevents certain insert-at-top duplicates/skips.

Instead of "skip 3 rows," the client says "fetch rows **after the last sort key of the previous page**." For descending composite key `(created_at, id)`:

```sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenant_id
  AND (created_at, id) < (:last_created_at, :last_id)
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

Tuple comparison here illustrates DBMSs supporting row-value comparisons; on other DBs, use an equivalent predicate:

```sql
AND (
  created_at < :last_created_at
  OR (created_at = :last_created_at AND id < :last_id)
)
```

Once the client receives C at the end of page 1, inserting X **before** C does not alter "fetch items after C." Thus prepended inserts no longer duplicate C on the next page. However:

- If sort fields can mutate, records can still move across cursor boundaries.
- Records deleted after page 1 are no longer readable if not yet seen; cursors do not resurrect vanished data.
- Cursors **do not automatically provide a consistent snapshot** across all mutations; a frozen dataset still requires snapshots/versioning.
- Cursors should be opaque strings (typically signed/encrypted under control) bound to filters, sort, permission scope, and TTL; never let clients tamper with IDs or tenants.
- Keyset is less convenient than offset when jumping directly to "page 50."

**Keyset is an alternative when the access pattern fits**, not a claim that offset is always wrong. Each fits different goals.

### 10.4. Trade-Offs Among Options

| Criterion | Offset/Limit | Keyset/Cursor | Snapshot or Export |
|---|---|---|---|
| Jump directly to page N | Convenient | Usually hard | Depends on snapshot indexing |
| Client simplicity | Very easy | Must store/pass cursor | Must manage session/job |
| Deep offsets | Can be slow | Often more efficient with proper index | Depends on snapshot access mechanism |
| New record inserted at top | Can duplicate across pages | Usually avoids repeating passed anchors if sort keys are immutable | Does not affect fixed ID set |
| Record deleted/updated | Can skip/duplicate | Still affected depending on sort keys and predicates | Can remain consistent if snapshot is truly guaranteed |
| Total page count | Easy to show if count exists | Usually no natural page numbers | Can be exact within finalized set |
| Guaranteed full scan at time T | Not inherent | Not inherent | Achievable if properly designed and maintained |

## 11. Distinguishing UI Needs from Data Synchronization Needs

For a **user interface**, a mutating list is often acceptable. Users typically want to view recent items rather than an exact frozen view of T0; offset pagination with sorting and manual refresh can suffice.

For **inter-system synchronization**, skipping one record can cause persistent drift. Suppose system A periodically scans 10,000 orders to replicate to B. If statuses update during the scan, orders can cross page boundaries and vanish from the sweep. **Never treat offset scanning over live data as a sync protocol with "each change seen once" guarantees.**

Depending on requirements, consider:

- Initial sync via a **snapshot/export** with an explicit ID and cutoff point.
- Subsequent updates via an **event stream, change log, or incremental sync** with reliable sequences/checkpoints.
- Handling duplicates, retries, out-of-order delivery, and periodic reconciliation on the consumer side.
- Exposing a dedicated cursor/checkpoint for change events; such a cursor is not equivalent to an entity-list offset.

Event publishing and sync may provide at-least-once delivery requiring client deduplication by event ID; document the exact semantics. What matters is picking a protocol that can prove data completeness rather than merely raising `limit` on offset queries.

## 12. Caching, ETag, and Page "Freshness"

`GET` responses are cacheable under HTTP rules, yet caching individual pages does not freeze the entire list.

Example:

- Page 1 `offset=0` is cached at T0.
- Page 2 `offset=3` is freshly queried at T1, after record X was inserted.
- Merging stale page 1 and fresh page 2 causes C to duplicate as before.

Even if each page carries its own `ETag` and uses valid conditional requests, **`ETag` protects a specific URI's representation**, not a consistent snapshot **across multiple paginated URIs**. Sharing a single result set as of T0 requires a snapshot token/version or reliable historical reads.

For private lists, caching must respect permissions and privacy; use shared caches only when authentication, access policies, and cache keys prevent cross-user or cross-tenant leakage. For sensitive data requiring strict current-permission accuracy, use `Cache-Control: no-store` or tight cache policies.

## 13. Common Implementation Mistakes

**Missing `ORDER BY` or tie-breaker.** Adjacent pages lack deterministic order even without significant business mutations.

**Assuming offset guarantees full traversal.** Inserts, deletes, and updates between requests cause duplicates or omissions.

**Changing filters/sort while keeping offset.** The client enters a new result set at an old positional offset.

**Running `COUNT(*)` on every call without measuring cost.** Counting slows queries on large sets and is not guaranteed to match later pages.

**Passing `offset` into SQL unchecked.** Negative, huge, or non-integer values cause errors or load spikes; parse strictly and cap.

**Allowing sorting on any client-supplied field.** Triggers expensive queries, exposes hidden fields, or invites SQL injection if column names are concatenated.

**Treating `limit=100` as safe regardless of deep `offset`.** A small page can still be expensive due to row skipping and complex filters.

**Returning `404` when `offset` exceeds available items.** For a valid collection query, an empty page should normally be `200` with `items: []`.

**Treating `hasMore` or `totalCount` as invariant.** They reflect a point-in-time observation unless backed by a snapshot guarantee.

**Confusing cursors with snapshots.** Cursors reduce offset-shift coupling, yet do not inherently prevent all deletions, sort-key changes, or permission changes.

**Forgetting permission and tenant limits on total counts.** Leaks existence or scale of unauthorized data.

## 14. Required Test Scenarios

An offset-based API should be tested against both static and concurrently mutating data:

| Test Case | Setup | Expectation |
|---|---|---|
| First page | 7 records, `offset=0&limit=3` | Returns first 3 sorted records |
| Middle page | `offset=3&limit=3` | Returns positions 4–6 |
| Last page | `offset=6&limit=3` | Returns 1 record, `hasMore=false` |
| Past end | `offset=9&limit=3` | `200` and `items=[]` |
| Tied sort keys | Multiple records with identical `createdAt` | Secondary `id` establishes deterministic order |
| Insert at top of list | Fetch page 1, insert X, fetch page 2 | Documents duplication possibility; matches contract |
| Delete before boundary | Fetch page 1, delete B, fetch page 2 | Documents potential omission of D |
| `updatedAt` change | Edit record so sort rank shifts | Verifies outcome and documented guarantee bounds |
| Filter/sort change | Re-query with new criteria | Client resets to `offset=0` |
| Invalid params | `offset=-1`, `limit=0`, `limit=1000` | `400` error per example policy |
| Integer overflow | Offset or page beyond safe integer range | Rejected, never wrapped or truncated |
| Deep offset | Query near maximum bound | Latency and DB work stay within defined budget |
| Total count | Mutate data between count and list | Never claims snapshot if none exists |
| Cross-tenant | Two callers with different scopes | List, count, and links stay strictly scoped |
| Snapshot | Pages sharing `snapshotId` | Item set and order stay invariant per snapshot promise |
| Cursor | Insert X ahead of anchor after page 1 | Keyset query does not repeat anchor on prepended insert when keys are immutable |
| Cache | Stale page 1 and fresh page 2 | Not misinterpreted as snapshot consistency |

### 14.1. Reasoning Exercise

Suppose at T0 the dataset is `[H, G, F, E, D, C, B, A]` newest-first, and the client uses `limit=4`:

1. Which records appear on page 1?
2. Right after page 1, a new record X is inserted at the top. Which records appear on page 2 with `offset=4`?
3. If instead of inserting X, record G is deleted after page 1, which records appear on page 2?
4. Should a client exporting a report that must not miss any record from T0 use independent offset queries, cursors, or a snapshot?

**Suggested answers:**

1. Page 1: `[H, G, F, E]`.
2. After inserting X, the list is `[X, H, G, F, E, D, C, B, A]`; page 2 at offset 4 returns `[E, D, C, B]`. E is duplicated.
3. After deleting G, the list is `[H, F, E, D, C, B, A]`; page 2 returns `[C, B, A]`. D is skipped.
4. Use a **snapshot/export guaranteeing a fixed dataset** (or equivalent historical read mechanism). A cursor alone is insufficient if data and permissions can mutate.

This exercise shows that even when the server strictly honors `offset`, `limit`, and `sort`, live mutations still alter traversal completeness.

## 15. Offset API Design Checklist

- [ ] `offset` is defined as **records to skip**, starting from 0.
- [ ] `limit` has a default, maximum, invalid-value policy, and arithmetic bounds.
- [ ] Filters and sort order are published; sort includes a unique tie-breaker.
- [ ] Clients preserve filter/sort/limit across pages and reset offset when criteria change.
- [ ] Responses return unambiguous metadata such as `returned` and `hasMore`.
- [ ] If `totalCount` is exposed, its accuracy, permissions, and cost are defined.
- [ ] Tests cover inserts, deletes, updates, and permission changes between pages.
- [ ] Deep-offset bounds, rate limits, and performance telemetry are in place.
- [ ] Both the list query and `COUNT` enforce identical authorization/tenant rules.
- [ ] Duplicate/omission risks under mutating live data are documented.
- [ ] Full-traversal requirements use snapshots/exports or checkpointed sync protocols.
- [ ] If cursors replace offsets, sort keys, token lifecycle, and mutation limits are specified.
- [ ] Caching and pagination links do not mislead clients about cross-request consistency.
- [ ] Client compatibility is evaluated before changing default sorts, limits, or metadata shapes.

**Offset pagination works well when the goal is simple navigation over a result set where mutations between reads are acceptable.** Deterministic ordering, sensible limits, and clear metadata keep it easy to use and operate. When requirements shift toward scanning large datasets or strict completeness during synchronization, evaluate keyset/cursor pagination, snapshots, or dedicated change protocols instead of assuming consecutive offsets read an immutable snapshot.

### References

- **RFC 9110 — HTTP Semantics** (GET, representation, cache semantics): https://www.rfc-editor.org/rfc/rfc9110
- **RFC 8288 — Web Linking** (`next` and `prev` links when APIs publish navigation): https://www.rfc-editor.org/rfc/rfc8288
- **RFC 9111 — HTTP Caching** (cached responses and freshness): https://www.rfc-editor.org/rfc/rfc9111
- **OpenAPI Specification 3.1** (describing query parameters and response schemas): https://spec.openapis.org/oas/v3.1.1.html
- **PostgreSQL Documentation — LIMIT and OFFSET** (semantics and ordering notes): https://www.postgresql.org/docs/current/queries-limit.html
- **OWASP API Security Top 10 (2023) — API4: Unrestricted Resource Consumption**: https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/
