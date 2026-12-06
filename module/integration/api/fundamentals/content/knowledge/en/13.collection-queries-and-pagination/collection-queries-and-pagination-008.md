# Page Size Limits, the Final Page, and Empty Result Lists

## 1. The Problem: A List Cannot Be Returned Unbounded

System A synchronizes orders from System B. Initially A calls:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

If B holds one million orders, returning everything in a single response spikes memory, latency, bandwidth, and timeout risk. B switches to a paginated API:

~~~http
GET /v1/orders?limit=10&offset=20 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Suppose the active filter matches only 23 valid orders. That request returns the **last 3 orders**. If A asks for `offset=30`, it should not hit a "system error" merely because no orders remain: that can be a **valid empty list**.

Still, many ambiguities can break integrations:

- If a client requests `limit=10000` while the server allows at most 100, does the API return an error or silently clamp?
- If a page contains 10 items, is there definitely a next page?
- How do "no results," "reached the final page," and "URI does not exist" differ?
- In cursor pagination, how does the server signal **no further pages exist**?
- If data mutates during traversal, do `totalCount`, `hasNext`, and page contents stay consistent?
- When GETting an empty collection, should you return **200**, **204**, **404**, or **206**?
- When an API changes page size limits, can older clients continue operating?

This is core material in the chapter **"Designing Queries, Collections, and Pagination"** of **INTEGRATION_API_FUNDAMENTALS**. An API is a **communication contract between systems**: methods, URIs, data shapes, metadata, HTTP statuses, and error policies must let clients walk from page 1 to the last page **predictably, efficiently, and safely**.

### Learning Objectives

After this lesson, you will be able to:

1. Design `defaultLimit`, `maxLimit`, and handling of invalid page-size parameters.
2. Detect the **final page**, including when the final page happens to be **full** (matching page size).
3. Distinguish **empty collection**, **past-the-end page**, **nonexistent parent resource**, and **invalid/expired cursor**.
4. Apply `hasNext`, `nextCursor`, `totalCount`, or `next` link metadata per contract.
5. Account for stable ordering, mutations between requests, access control, performance, and compatibility.
6. Build OpenAPI snippets, client code, test matrices, and checklists for collection endpoints.

## 2. Shared Vocabulary: Collection, Page, Page Size, and Results

**Collection:** a resource representing a set of entities, such as `/v1/orders` or `/v1/customers/{id}/orders`.

**Page:** a subset returned in a single API call according to agreed ordering and pagination rules.

**Page size:** usually the maximum number of items requested by the client or applied by the server to one response. It is **not** a guaranteed minimum count per page.

**Last page:** the page where, at processing time, the API determines no subsequent page exists matching the query and committed consistency model.

**Empty result:** a returned item list of length 0. This can happen on page 1, on a page past the end, or under concurrent mutations.

Example of a well-structured collection response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "id": "ord-021", "status": "CONFIRMED" },
    { "id": "ord-022", "status": "CONFIRMED" },
    { "id": "ord-023", "status": "CONFIRMED" }
  ],
  "page": {
    "offset": 20,
    "limit": 10,
    "returnedCount": 3,
    "hasNext": false
  }
}
~~~

In this example:

- The client requested up to **10** items.
- The server returned **3** items because the result set ended.
- `offset=20` indicates the starting index under **0-based** indexing.
- `hasNext=false` signals no next page exists in the query state evaluated by the server.
- `returnedCount` is the item count of **this response**, not total orders in the database.

Field names `items`, `page`, `returnedCount`, and `hasNext` are **choices of this illustrative API**. HTTP does not mandate this exact JSON schema across APIs. Contracts must define them before clients depend on them.

## 3. Page Size Limits: Default, Maximum, and Effective Limit

For each collection, define at least three values:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Default limit** | 20 | Page size used when the client omits `limit` |
| **Maximum limit** | 100 | Maximum items the API permits in a single request |
| **Effective limit** | 50 | Actual limit enforced by the server for a specific request |

Examples:

~~~text
GET /v1/orders             -> defaultLimit = 20
GET /v1/orders?limit=10    -> effectiveLimit = 10
GET /v1/orders?limit=50    -> effectiveLimit = 50
GET /v1/orders?limit=100   -> effectiveLimit = 100
GET /v1/orders?limit=500   -> handled per over-max policy
~~~

**HTTP sets no universal maximum.** Numbers like 20 and 100 are purely illustrative. Real APIs choose bounds based on per-item payload size, backend capacity, latency targets, quotas, and use cases.

### 3.1. Why Are Bounds Necessary?

An item might hold a few short fields or tens of kilobytes of JSON. Without bounds, a client could request `limit=1000000`, causing:

- Querying, serializing, and processing huge row counts at once.
- Huge payloads, high latency, and OOM risks on client and server.
- Mid-transfer timeouts or connection resets.
- Traffic spikes straining downstream dependencies.
- Unindexed queries scanning or sorting massive datasets.
- Uncontrolled callers abusing the endpoint to induce overload.

Page-size bounds are a **performance and reliability contract**, not merely a UI detail.

### 3.2. Over Maximum: Reject or Clamp?

Both policies are valid, yet **must never be mixed unpredictably**:

**Option A — Reject:**

~~~http
GET /v1/orders?limit=500 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-page-size",
  "title": "Invalid page size",
  "status": 422,
  "code": "PAGE_SIZE_EXCEEDS_MAXIMUM",
  "detail": "limit must be between 1 and 100.",
  "maxLimit": 100
}
~~~

Pros: clients learn immediately they violated the contract and fix requests cleanly. Cons: requires explicit error handling when clients ask for too much.

**Option B — Clamp to maximum:**

~~~text
GET /v1/orders?limit=500
  -> server applies limit = 100
  -> returns 200, metadata states effectiveLimit = 100
~~~

Pros: reduces failures in some interactive settings. Cons: clients may **mistakenly assume all 500 items were returned** or increment `offset += 500`, skipping 400 items.

If clamping, **you must document the behavior and return the effective limit explicitly**. Never truncate silently while letting clients believe their requested `limit` was honored.

### 3.3. `limit` Boundary Cases

A strict policy might accept **positive decimal integers from 1 to 100** while rejecting duplicate scalar keys:

| Query | Illustrative Handling |
| --- | --- |
| Omitted `limit` | Uses default 20 |
| `limit=1` | Valid |
| `limit=100` | Valid |
| `limit=0` | Error; do not overload 0 to implicitly mean count-only |
| `limit=-1` | Error; no negative page sizes |
| `limit=1.5` | Error; must be an integer |
| `limit=abc` | Parse error |
| `limit=` | Empty-value error |
| `limit=20&limit=30` | Duplicate scalar parameter error |
| `limit=101` | Error or clamp per published policy |

An API wanting **count-only queries** should design an explicit endpoint/mode instead of hiding implicit semantics behind `limit=0`, which confuses SDKs.

### 3.4. Do Not Confuse `limit` with Returned Item Count

If a client requests `limit=100` and the response has **7 items**, metadata `limit=100` is completely accurate: that is the **applied page size**, not the **actual items returned**.

An API can publish two fields:

~~~json
{
  "page": {
    "limit": 100,
    "returnedCount": 7
  }
}
~~~

Clients should inspect `items.length` or `returnedCount` for current item count, and use `limit` per published rules when computing next steps. With cursors, simply **follow `nextCursor`** rather than adding offsets manually.

## 4. Offset Pagination: First, Middle, Last, and Past-the-End Pages

With offset pagination, clients typically pass:

~~~text
GET /v1/orders?limit=10&offset=0
GET /v1/orders?limit=10&offset=10
GET /v1/orders?limit=10&offset=20
~~~

Here `offset` is the number of items skipped before the starting position in the sorted results. The contract must state `offset` is **0-based**, accepts non-negative integers, and runs under identical filter/sort criteria.

Suppose **23 orders** exist in a stable order:

| Request | Logical Positions | Item Count | Last Page? |
| --- | --- | --- | --- |
| `limit=10&offset=0` | 0–9 | 10 | No |
| `limit=10&offset=10` | 10–19 | 10 | No |
| `limit=10&offset=20` | 20–22 | 3 | Yes |
| `limit=10&offset=30` | Past set of 23 | 0 | Nothing left to read |

If using **1-based** `page` instead of `offset`:

~~~text
GET /v1/orders?page=1&pageSize=10  -> items 1–10
GET /v1/orders?page=2&pageSize=10  -> items 11–20
GET /v1/orders?page=3&pageSize=10  -> items 21–23
GET /v1/orders?page=4&pageSize=10  -> empty list
~~~

Over stable data with `page >= 1`, the conversion is:

~~~text
offset = (page - 1) * pageSize
~~~

**Never mix** 0-based `page` with 1-based `page`. An off-by-one mismatch causes clients to skip an entire page.

### 4.1. Past-the-End Offset Is Not Automatically `404`

`GET /v1/orders?offset=30&limit=10` against an **existing collection** remains a valid GET request when `offset=30` is within allowed bounds. When no items remain, a common contract returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "offset": 30,
    "limit": 10,
    "returnedCount": 0,
    "hasNext": false
  }
}
~~~

This differs sharply from `GET /v1/orders/unknown-id` returning `404` because the **item resource** does not exist. A valid state for a collection is **containing zero items**.

### 4.2. Do Not Automatically Clamp Past-the-End Requests to the Last Page

If a client asks for `page=9` when only 3 pages exist, silently returning page 3's items breaks correctness and hinders debugging. Specify clearly:

- Return **200 with `items: []`**, keeping `page=9` in metadata; or
- Return an explicit error if genuinely required by business rules and documented.

For general list APIs, **200 + empty array** is cleanest to handle, especially on filtered queries whose total counts fluctuate. Do not invent a "page not found" error merely because the list ended.

## 5. The Final Page Does Not Necessarily Have Fewer Items Than `limit`

A naive client heuristic:

~~~text
if items.length < limit:
    stop
else:
    requestNextPage()
~~~

can **reliably detect the final page when fewer than `limit` items appear** in a stable snapshot, yet **fails to detect the final page when `items.length == limit`**.

For **20 orders** with `limit=10`:

| Page | Items | More Pages? |
| --- | --- | --- |
| 1 | 10 | Yes |
| 2 | 10 | **No** |

A client relying solely on `items.length == 10` makes a third request receiving `[]` before stopping. While not always catastrophic, it wastes a round trip and blurs end-of-list detection in reconciliation tasks.

### 5.1. Detecting `hasNext` Using `limit + 1`

A server avoiding a full `COUNT(*)` can read **up to `limit + 1` matching rows**:

~~~text
effectiveLimit = 10
fetchCount = effectiveLimit + 1  # 11 records

If query reads 11:
    returned items = 10
    hasNext = true
If query reads <= 10:
    returned items = all read records
    hasNext = false
~~~

For 20 orders:

- Page 1 at offset 0 reads 11 → returns 10, `hasNext=true`.
- Page 2 at offset 10 reads exactly 10 → returns 10, `hasNext=false`.

**This tests whether a next item exists**; it does not compute `totalCount`. **Filters and authorization** must run before `limit+1` evaluation; filtering unauthorized items post-fetch corrupts `hasNext` or leaks the existence of forbidden records.

### 5.2. `hasNext` Is a Point-in-Time Commitment

If the dataset mutates right after the request, `hasNext=true` on page 1 does not guarantee page 2 will still find items; they might be deleted or change status. Conversely, `hasNext=false` does not stop new orders from arriving afterward.

Thus interpret `hasNext` as **the state observed when the server computed that page**, unless the API provides **snapshots** guaranteeing cross-page stability.

### 5.3. Never Emit Contradictory End-of-Page Flags

Avoid returning:

~~~json
{
  "items": [],
  "page": {
    "hasNext": true,
    "nextOffset": null
  }
}
~~~

unless the API documents a special semantic model, as clients cannot decide whether to continue. Normally, `hasNext=false` pairs with **no `next` link** or `nextCursor=null`; `hasNext=true` must provide a way to reach the next page.

## 6. Cursor Pagination: Final Page Signaled via `nextCursor` / `next` Link

In cursor pagination, clients generally do not increment offsets manually. They start with:

~~~http
GET /v1/orders?limit=3&sort=createdAt_desc HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "id": "ord-105", "createdAt": "2026-11-27T09:05:00Z" },
    { "id": "ord-104", "createdAt": "2026-11-27T09:04:00Z" },
    { "id": "ord-103", "createdAt": "2026-11-27T09:03:00Z" }
  ],
  "page": {
    "limit": 3,
    "returnedCount": 3,
    "hasNext": true,
    "nextCursor": "cursor-example-1"
  }
}
~~~

The partner uses the cursor **exactly as issued**:

~~~http
GET /v1/orders?limit=3&sort=createdAt_desc&cursor=cursor-example-1 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

A final page may return **exactly 3 items** while having no further pages:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "id": "ord-102", "createdAt": "2026-11-27T09:02:00Z" },
    { "id": "ord-101", "createdAt": "2026-11-27T09:01:00Z" },
    { "id": "ord-100", "createdAt": "2026-11-27T09:00:00Z" }
  ],
  "page": {
    "limit": 3,
    "returnedCount": 3,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

**`nextCursor=null` (or absent `next` link per contract) is the termination signal.** Clients must never assume "every page of 3 items must have another page." Nor should they compute cursor values from the last ID unless the API permits it.

### 6.1. Cursors Are Typically Opaque

A cursor may embed or reference:

- The last returned sort key values.
- The tie-breaker ID for colliding timestamps.
- Filters, sort, and/or their hash.
- Tenant and permission scope per policy.
- Cursor schema version, TTL expiration, or snapshot ID.

Those details are **server internals**. Clients should treat cursors as **opaque strings**: never decode, edit, assemble, guess, or self-issue them.

### 6.2. Cursors Can Expire or Become Incompatible

When a client sends a stale, malformed, mismatched-filter, or cross-tenant cursor, the server should return a machine-actionable error. Example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-cursor",
  "title": "Invalid cursor",
  "status": 400,
  "code": "INVALID_CURSOR",
  "detail": "The cursor is invalid for the current query."
}
~~~

For cursors that genuinely **expired** per server lifecycle, APIs may also choose another status like `410` per contract if semantically fitting. No universal status is forced for all expired cursors; what matters is **never returning an empty list pretending the end of pages was reached** when continuation actually failed.

### 6.3. Varying Page Size Between Calls

If a cursor was issued under `limit=3`, can the client switch to `limit=100` on the next call? **The contract must decide.** Some APIs permit changing page size within bounds while keeping the cursor anchor; others bind the cursor to all pagination parameters for consistency. Document which parameters may vary mid-traversal.

## 7. Three Easily Confused States: Empty Collection, Final Page, and Nonexistent Parent

### 7.1. Valid Collection with Zero Matches

A client filters cancelled orders on a date and finds none:

~~~http
GET /v1/orders?status=CANCELLED&createdDate=2026-11-27&limit=20 HTTP/1.1
Accept: application/json
Authorization: Bearer <access-token>
~~~

Recommended response for standard list contracts:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "limit": 20,
    "returnedCount": 0,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

`items: []` is an **empty array**, not `null`, not an omitted field, and not an empty body. Clients can parse one consistent schema across populated and empty pages.

### 7.2. Populated Final Page

With 23 total records and `limit=10`, page 3 holds 3 items:

~~~json
{
  "items": [
    { "id": "ord-021" },
    { "id": "ord-022" },
    { "id": "ord-023" }
  ],
  "page": {
    "offset": 20,
    "limit": 10,
    "returnedCount": 3,
    "hasNext": false
  }
}
~~~

This is a **non-empty final page**.

### 7.3. Past-the-End Page Returning an Empty Array

For `offset=30` over a stable 23-record set:

~~~json
{
  "items": [],
  "page": {
    "offset": 30,
    "limit": 10,
    "returnedCount": 0,
    "hasNext": false
  }
}
~~~

This is a **past-the-end page**, not an empty collection overall. Clients can distinguish them via `offset`, `page`, or `totalCount` (if provided)—not merely `items.length`.

### 7.4. Nonexistent Parent Resource

Request:

~~~http
GET /v1/customers/cus-unknown/orders HTTP/1.1
Authorization: Bearer <access-token>
~~~

If `cus-unknown` does not exist or cannot be disclosed, the API can return **404 Not Found** for the **parent resource**. That contrasts with an existing, accessible customer who simply has no orders yet: **200 with `items: []`** is normally appropriate there.

**Authorization still matters:** some APIs return `404` to avoid disclosing another tenant's resource; never infer "`404` means no data exists across all tenants."

## 8. Why Is `200` + `items: []` Usually Better Than `204` or `404`?

When a client calls a valid collection with zero matching items, normally use:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{ "items": [], "page": { "limit": 20, "hasNext": false } }
~~~

**Benefits of `200`:**

- Clients parse the exact same response schema as populated pages.
- Metadata such as `limit`, `hasNext`, `totalCount`, and `nextCursor` can still be returned.
- Empty queries are clearly distinguished from query errors via HTTP status.
- Clients avoid writing special branches for a normal empty page.
- Response shapes and contract tests remain uniform.

**204 No Content** is valid HTTP in appropriate contexts, yet **forbids a body**. In list APIs promising JSON metadata, returning `204` on empty pages drops metadata and forces special client handling.

**404 Not Found** indicates the target resource was not found (or is concealed), not merely "query matched 0 rows." Returning `404` for empty lists misleads clients into treating normal empty data as an error.

**206 Partial Content** is for HTTP range requests returning a partial representation. **Do not use `206` by default simply for paginated JSON**: `limit`/`offset` or cursor pagination is an application-level contract normally using `200`. Consider `206` only when implementing true HTTP byte/unit range semantics.

Likewise, **416 Range Not Satisfiable** belongs to HTTP Range mechanics when requested byte/range bounds cannot be satisfied; **never default to `416` for `page=9` or `offset=30` past the end of a collection**. That is an application pagination case handled per contract—here `200` with `items: []`.

## 9. Total Counts: Are `totalCount` and `totalPages` Truly Needed?

Some UIs display "23 results, 3 pages." An API may add:

~~~json
{
  "items": [
    { "id": "ord-021" },
    { "id": "ord-022" },
    { "id": "ord-023" }
  ],
  "page": {
    "pageNumber": 3,
    "pageSize": 10,
    "returnedCount": 3,
    "totalCount": 23,
    "totalPages": 3,
    "hasNext": false
  }
}
~~~

If exact `totalCount` is 23, `pageSize=10`, and pages are 1-based:

~~~text
totalPages = ceil(totalCount / pageSize)
           = ceil(23 / 10)
           = 3
~~~

### 9.1. For a Completely Empty Collection

When `totalCount=0`, a common convention is `totalPages=0`:

~~~json
{
  "items": [],
  "page": {
    "pageNumber": 1,
    "pageSize": 10,
    "returnedCount": 0,
    "totalCount": 0,
    "totalPages": 0,
    "hasNext": false
  }
}
~~~

Some UIs display "page 1/1" despite zero items; that is a **UI convention**, not an API obligation to return `totalPages=1`. If an API picks another rule, document it clearly to avoid division-by-page bugs, broken Next/Previous buttons, and confusing "0/0" labels.

### 9.2. Counting Total Items Can Be Very Expensive

Computing exact `totalCount` may require an extra `COUNT(*)` over large sets with complex filters, tenant checks, and row-level permissions. Counting can be slow or read a different snapshot from the page query.

**Not every list endpoint must return `totalCount`.** Many cursor APIs return only `hasNext` and `nextCursor` to avoid the cost. "Load more" clients generally do not need total page counts.

### 9.3. Exact Count, Estimated Count, and Unknown Count

When exposing counts, state clearly:

| Kind | Meaning | Recommendation |
| --- | --- | --- |
| **Exact count** | Total items matching filters/authorization at a point/snapshot | Publish scope and consistency |
| **Estimated count** | Approximate value | Flag explicitly with `isEstimated` or field naming; never disguise as exact |
| **Unknown/omitted** | Not computed or cannot be published | Omit field or use a declared null convention |

Never return `totalCount=0` when the server **skipped counting**, because clients will think zero items exist. Uncomputed counts must stay distinct from **actual zero**.

### 9.4. Counts Can Drift Out of Sync with Items

If a request counts first and reads items second, inserts/deletes can happen in between. When exact consistency between total and page is required, use transactions/snapshots or appropriate guarantees. If evaluated at separate moments, document the potential skew.

## 10. Stable Sorting Is Essential for Pagination

Multi-page APIs require deterministic ordering so clients do not hit duplicate or skipped items merely from unstable row order.

Example:

~~~text
GET /v1/orders?limit=10&sort=createdAt_desc
~~~

When multiple orders share `createdAt`, `ORDER BY created_at DESC` alone leaves their relative order undetermined. Include a stable **tie-breaker** such as ID:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
ORDER BY created_at DESC, id DESC
LIMIT :limit
OFFSET :offset;
~~~

Here `id` breaks ties on colliding timestamps. This SQL is illustrative; parameter binding, indexes, and tenant rules must fit your DBMS.

### 10.1. Sort Order Must Stay Constant Across Pages

If page 1 uses `sort=createdAt_desc` and page 2 switches to `sort=id_asc`, the client is no longer paging through **the same collection in the same order**.

With offset, keep **filters, sort, page-size policy**, and permissions constant. With cursors, bind cursors to filters/sort or reject mismatched cursors.

### 10.2. Inserts Can Shift Offsets

Suppose page 1 shows the newest orders. While the client prepares page 2, a new order arrives at the head of the list. Existing items shift right in offset. Requesting `offset=10` can repeat an order from page 1; deletions can skip an order.

This is an **inherent weakness of offset pagination on mutating sets**, not a coding bug fixed by tweaking offset arithmetic. Keyset cursors over stable keys fit continuously changing feeds better, though consistency and snapshots still require careful design when strong guarantees are needed.

## 11. Cursor/Keyset and Consistency Under Mutating Data

Cursor strategies typically anchor on the **last sort key** returned to the client rather than numeric `offset`.

Under `created_at DESC, id DESC`, an illustrative query for the page after `lastCreatedAt, lastId`:

~~~sql
SELECT id, created_at, status
FROM orders
WHERE tenant_id = :tenantId
  AND status = :requestedStatus
  AND (
    created_at < :lastCreatedAt
    OR (
      created_at = :lastCreatedAt
      AND id < :lastId
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :effectiveLimitPlusOne;
~~~

The server fetches up to `limit+1`, returns up to `limit`, and computes `nextCursor`. In practice:

- `lastCreatedAt` and `lastId` reside in or are referenced by the opaque cursor.
- **Filters, tenant, and permissions** must stay identical to the initial request.
- Suitable indexes are needed for efficient keyset queries.
- If `created_at` or another sort key mutates, duplicates/skips can still occur without snapshots or key immutability.

**Cursors do not automatically guarantee snapshot consistency.** They merely offer continuation generally more resilient than offset to certain mutations. If the business requires an **exact point-in-time list**, specify snapshot tokens, watermarks, transaction isolation, or strongly consistent exports.

### 11.1. Snapshots and Changing Final Pages

An API can capture the result set at traversal start and issue snapshot-referencing cursors. Then `hasNext` and the "final page" reflect **that snapshot**, unaffected by later inserts.

Snapshots carry storage/transaction cost and TTLs. When expired, return an explicit error rather than silently restarting from page 1 or returning an empty list.

### 11.2. Do Not Treat `hasNext` as an Immutable History Guarantee

When System A syncs periodically, pagination is only a **collection access mechanism**. To avoid missing changes between syncs, A may need:

- `updatedSince` queries with watermarks and tie-breakers.
- Change feeds or webhooks with dedup and ordering handling.
- Snapshot-consistent exports.
- Periodic reconciliation by business ID.

Never treat "finished paging right now" as proof that **all future mutations are accounted for**.

## 12. Final-Page Metadata: Pick Machine-Readable Signals

An API can expose one or more signals:

| Signal | Example | Meaning |
| --- | --- | --- |
| `hasNext` | `false` | Server confirmed no subsequent page exists |
| `nextCursor` | `null` | No cursor issued for a next page |
| `next` link | Absent | No remaining next navigation link |
| `nextOffset` | `null` | No next offset issued |
| `isLastPage` | `true` | Current page is the last page |
| `totalPages` + `pageNumber` | `3` and `3` | Current page reached exact total page count |

These fields may coexist yet must stay **consistent**. Never return `hasNext=false` alongside a non-null `nextCursor` in a way that leaves clients guessing which takes precedence.

### 12.1. `Link` Header Is an Option

Beyond JSON, an API can use HTTP `Link` per Web Linking:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/orders?limit=10&offset=10>; rel="next"

{
  "items": [
    { "id": "ord-001" }
  ],
  "page": { "hasNext": true }
}
~~~

The body above is abbreviated and need not contain `limit` items. `Link` gives clients ready-made next URIs instead of manual string assembly; servers must still construct links preserving **filters/sort/tenant** and security policies without injecting secrets into queries.

If `nextCursor` is already published, adding `Link` is helpful though optional. Clients should follow one documented traversal pattern rather than mixing offset and cursor arbitrarily.

### 12.2. Do Not Infer "More Pages Exist" from Stale `totalCount`

A UI might have read `totalCount=100` earlier, then records were deleted. To fetch the next page, follow the server's **next token/link** or current page metadata per contract instead of always computing `page+1` against a cached count.

## 13. HTTP Semantics: Which Status for Final Pages and Empty Lists?

| Scenario | Recommended Status | Notes |
| --- | --- | --- |
| Populated page | **200 OK** | Returns JSON collection and metadata |
| Partial final page | **200 OK** | `hasNext=false`, not an error |
| Full final page (`items.length == limit`) | **200 OK** | Can still have `hasNext=false` |
| Empty page 1 | **200 OK** | `items: []`, consistent metadata |
| Valid offset/page past end | **200 OK** per sample contract | `items: []`; never auto-404 |
| Missing parent resource | **404 Not Found** when appropriate | Distinct from a 0-item collection |
| Non-integer or negative `limit` | **400 Bad Request** or `422` | Fix query |
| `limit` over maximum | **400/422** if rejecting | Or clamp with explicit disclosure |
| Invalid or mismatched cursor | **400/422** per contract | Never treat as final page |
| Expired cursor | **400/410** per specific contract | Must start a new traversal session |
| Missing credentials | **401 Unauthorized** | Authenticate |
| Insufficient permissions | **403 Forbidden**, or `404` to conceal existence | Never leak items or counts |
| Rate limit exceeded | **429 Too Many Requests** | Wait per policy/`Retry-After` |
| Service unavailable | **503 Service Unavailable** | Bounded retry when safe |

Key reminders:

- **204 No Content** has no body; valid for empty lists in theory yet awkward if JSON metadata is required.
- **206 Partial Content** belongs to HTTP Range partial representations, **not** "page 2 of a JSON list."
- **304 Not Modified** occurs on conditional cached GETs with `If-None-Match`; `304` **has no body** and tells the client to reuse its cached representation. That is cache validation, **not an end-of-list signal**.
- An empty page should never be reported as a `500` server error. Zero matching items is a normal business state for a successful query.

## 14. Validation and Error Contract for Pagination Parameters

A query like:

~~~text
GET /v1/orders?limit=-5&offset=abc
~~~

has **two input errors**: negative page size and non-integer offset. Return machine-readable errors, such as RFC 9457:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/invalid-pagination",
  "title": "Invalid pagination parameters",
  "status": 400,
  "code": "INVALID_PAGINATION",
  "invalidParams": [
    { "name": "limit", "reason": "Must be an integer in 1..100." },
    { "name": "offset", "reason": "Must be a non-negative integer." }
  ]
}
~~~

`code` and `invalidParams` are **illustrative API extensions**, not mandatory members of every Problem Details payload.

### 14.1. Validate Inputs Before Querying the Database

The server should:

1. Parse queries per convention, rejecting ambiguous repeated scalar parameters.
2. Validate `limit`/`offset`/`page` are integers within allowed bounds.
3. Guard against overflow when computing `(page-1)*pageSize`.
4. Permit only one pagination strategy per request unless mixing is explicitly supported.
5. Verify cursors match filters/sort/tenant and have not expired.
6. Enforce permissions, filter caps, and load budgets.
7. Only then execute the query and build metadata.

### 14.2. Never Turn Invalid Input into an Empty Result

`limit=abc` or a tampered cursor **does not mean "no results."** Returning `200` `items: []` fools clients into thinking synchronization succeeded cleanly. Return an error status/code so the client fixes the request or restarts its pagination session.

### 14.3. Changing `limit` Behavior Affects the Contract

Lowering `maxLimit` from `500` to `100` breaks clients sending `500`—they suddenly receive `422` (if rejecting) or only `100` items (if clamping). That is a **potentially breaking change**, especially if clients increment offsets by requested values. Test legacy clients, announce changes, and provide a transition period.

## 15. OpenAPI 3.1: Sample Contract for Populated and Empty Pages

Abbreviated example for an **offset-paginated** endpoint:

~~~yaml
openapi: 3.1.0
info:
  title: Order Collection API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: List orders with offset
      description: >
        Default limit 20, max 100; limit above 100 returns an error.
        Offset starts at 0. Empty collections and past-the-end pages
        return 200 with items: []. hasNext reflects query state at
        processing time and does not guarantee a snapshot.
      parameters:
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: offset
          in: query
          required: false
          schema:
            type: integer
            minimum: 0
            default: 0
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [CONFIRMED, CANCELLED, SHIPPED]
      responses:
        "200":
          description: Result page, possibly empty
          content:
            application/json:
              schema:
                type: object
                required: [items, page]
                properties:
                  items:
                    type: array
                    items:
                      type: object
                      required: [id, status]
                      properties:
                        id:
                          type: string
                        status:
                          type: string
                  page:
                    type: object
                    required: [offset, limit, returnedCount, hasNext]
                    properties:
                      offset:
                        type: integer
                        minimum: 0
                      limit:
                        type: integer
                        minimum: 1
                      returnedCount:
                        type: integer
                        minimum: 0
                      hasNext:
                        type: boolean
        "400":
          description: Invalid parameter
        "422":
          description: Value exceeds API constraints
        "429":
          description: Rate limit exceeded
~~~

This **OpenAPI snippet is incomplete**: add security schemes, Problem Details error responses, business codes, pagination filters, and concrete examples. OpenAPI declares types/bounds, yet **the server must enforce validation**; never write `maximum: 100` assuming frameworks reject automatically.

### 15.1. Cursor-Based Variant

For cursor pagination, declare request parameters:

~~~yaml
parameters:
  - name: limit
    in: query
    required: false
    schema:
      type: integer
      minimum: 1
      maximum: 100
      default: 20
  - name: cursor
    in: query
    required: false
    schema:
      type: string
    description: API-issued opaque cursor; do not decode.
~~~

Response schema:

~~~yaml
type: object
required: [items, page]
properties:
  items:
    type: array
    items:
      type: object
  page:
    type: object
    required: [limit, returnedCount, hasNext, nextCursor]
    properties:
      limit:
        type: integer
      returnedCount:
        type: integer
      hasNext:
        type: boolean
      nextCursor:
        type: [string, "null"]
~~~

If an API returns `hasNext=true` alongside `nextCursor=null`, it must explain why and how clients proceed. Under this lesson's illustrative contract, the two fields **must stay consistent**.

## 16. Client Algorithm to Traverse All Pages

A paging client needs to know three things: **does the page have data**, **are more pages left**, and **did the request error**.

### 16.1. With Cursors: Trust `nextCursor` Over Item Count

~~~text
cursor = NONE
seenIds = emptySet()
requestCount = 0

while true:
    response = GET /v1/orders?limit=50&cursor=<cursor-if-any>
    requestCount += 1

    if response is 401 or 403:
        stopAndHandleAuthenticationOrPermission()
    if response is 429 or 503:
        applyBoundedRetryPolicy()
    if response is other non-success:
        stopAndReportError()

    assert response has valid items array and page metadata
    for item in response.items:
        if item.id not in seenIds:
            processItem(item)
            seenIds.add(item.id)

    if response.page.hasNext == false:
        break

    if response.page.nextCursor is null or invalid:
        stopAndReportContractViolation()

    cursor = response.page.nextCursor
    if requestCount >= MAX_PAGES:
        stopAndInvestigateUnexpectedPaginationLoop()
~~~

This is **pseudocode**; `<cursor-if-any>` is placeholder notation, not a real URI. In production, use URL builders to encode cursors, enforce deadlines, and persist checkpoints safely. `seenIds` illustrates duplicate prevention; for huge sets, persist state in batches/DB or use idempotent handlers rather than holding all IDs in RAM.

**Important:** if a page returns `items=[]` with `hasNext=true` under a special contract, handle per that contract or flag anomalies—never loop forever on an unchanging cursor.

### 16.2. With Offset: Use Effective Limit and `hasNext`

~~~text
offset = 0
requestedLimit = 50

while true:
    page = GET /v1/orders?limit=requestedLimit&offset=offset

    if error(page):
        handleErrorAndStopOrRecover()

    process(page.items)

    if page.page.hasNext == false:
        break

    effectiveLimit = page.page.limit
    assert effectiveLimit >= 1

    offset = offset + effectiveLimit
~~~

If the API **clamps limits** and the client keeps adding `requestedLimit=500` when the server returned 100, the client skips 400 items per step. Advance by **effective limit**—or better, follow server-issued `nextOffset`/links if supported.

Incrementing by effective limit assumes the server stepped by `effectiveLimit` logically, **not** by however many items the client kept after frontend filtering. Even if the client displays only 20 of 100 items, advance offset by the server's page step to avoid re-reading items.

### 16.3. Never Treat Empty Pages as Retryable Errors

If GET returns **200 + `items=[]` + `hasNext=false`**, traversal succeeded normally—do not retry continuously.

If GET returns **400/422** for an invalid cursor, fix the request or restart traversal; never retry the broken cursor forever.

If GET returns **429**, throttle and honor `Retry-After` if present; **503** may warrant bounded retries per API policy. Never silently convert errors into "end of list."

## 17. Performance of Page Size Limits and Counting

Small `limit` shrinks responses yet increases round trips to read the whole collection. Huge `limit` cuts round trips yet raises per-call latency, memory, and timeout risk.

Balance the trade-offs:

| Factor | Too-Small `limit` | Too-Large `limit` |
| --- | --- | --- |
| Request count | High | Lower |
| Payload size per call | Small | Large |
| First-page latency | Often low | Often high |
| Timeout / interruption risk | Low per page | High per request |
| Client / server memory | Usually low | Potentially high |
| Connection & auth overhead | Grows with many requests | Fewer requests, heavier per-call work |
| Traffic smoothing | Easier to pace | Can create load spikes |

Never pick `maxLimit` solely from item count; items may expand heavy relationships, contain nested objects, and vary wildly in byte size across filters. Consider **projection/field selection**, batch exports, or per-endpoint limits.

### 17.1. Large Offsets Can Be Costly

`OFFSET 100000 LIMIT 20` can force the database to walk/skip many rows before returning 20, depending on DBMS, indexes, and query plan. Cursor/keyset pagination scales better for very large feeds under compatible sorts.

Still, cursors are not always superior: UIs jumping directly to page 83 and displaying page totals fit offset/page-number well when data size and load allow.

### 17.2. `Limit + 1` Must Also Be Bounded

When detecting `hasNext`, fetch just **one extra record** beyond the effective limit. Never load all 1 million orders into memory and slice 20. Push filtering, sorting, authorization, and limits down into the data layer.

### 17.3. Do Not Compute `totalCount` by Fetching All Pages Unnecessarily

If the client only needs a "Load more" button, `hasNext`/cursor suffices. Fetching every page solely to count rows on the frontend wastes bandwidth and invites drift on mutating data.

## 18. Security: Empty Results and Metadata Can Still Leak Information

Even a response with zero items **can disclose sensitive information**:

- `totalCount` including another tenant's records.
- `hasNext` revealing existence of records the caller cannot access.
- `nextCursor` exposing unencrypted internal IDs, timestamps, or tenant identifiers.
- Pagination query params putting tokens or PII into URLs logged by proxies.
- Shared caches serving another user's authorized pages.

Safeguards:

1. **Enforce authorization before or inside the data query**, never merely filtering items after counting.
2. `totalCount`, `hasNext`, and `nextCursor` must reflect only the **caller's authorized scope**.
3. Cursors should be opaque, integrity-checked/signed or authenticated server-side references, with TTL and scope bindings.
4. Never treat cursors as credentials; re-verify auth/permissions on every call.
5. Cap `limit`, `offset`, filter counts, and URI length to prevent resource abuse.
6. For private data, set `Cache-Control: private`/`no-store` per policy; prevent shared caches from mixing identities.
7. Never expose global system-wide counts to callers lacking permission.
8. Use parameterized queries and schema validation so sort/filter/offset never enable injection.
9. Monitor rapid sequential scraping patterns and apply rate limits as needed.

**An empty list means neither that the resource doesn't exist nor that the caller can see the whole collection.** Separate collection-access permission from item visibility.

## 19. Integration Scenario: Syncing Orders from System B

Suppose A syncs confirmed orders from B via cursors. B enforces:

~~~text
defaultLimit = 20
maxLimit     = 100
requestedLimit = 10
~~~

At traversal start, **23 orders** match the filter and permission scope. For clarity, assume data **stays static** across three calls.

### 19.1. First Page

~~~http
GET /v1/orders?status=CONFIRMED&limit=10 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    { "id": "ord-001" },
    { "id": "ord-002" },
    { "id": "ord-003" },
    { "id": "ord-004" },
    { "id": "ord-005" },
    { "id": "ord-006" },
    { "id": "ord-007" },
    { "id": "ord-008" },
    { "id": "ord-009" },
    { "id": "ord-010" }
  ],
  "page": {
    "limit": 10,
    "returnedCount": 10,
    "hasNext": true,
    "nextCursor": "cursor-after-010"
  }
}
~~~

`cursor-after-010` is an **illustrative string**, not a recommended cursor construction. In real APIs, servers generate and verify cursors while clients pass them back verbatim.

### 19.2. Middle Page

~~~http
GET /v1/orders?status=CONFIRMED&limit=10&cursor=cursor-after-010 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "id": "ord-011" },
    { "id": "ord-012" },
    { "id": "ord-013" },
    { "id": "ord-014" },
    { "id": "ord-015" },
    { "id": "ord-016" },
    { "id": "ord-017" },
    { "id": "ord-018" },
    { "id": "ord-019" },
    { "id": "ord-020" }
  ],
  "page": {
    "limit": 10,
    "returnedCount": 10,
    "hasNext": true,
    "nextCursor": "cursor-after-020"
  }
}
~~~

### 19.3. Final Page with Only 3 Items

~~~http
GET /v1/orders?status=CONFIRMED&limit=10&cursor=cursor-after-020 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [
    { "id": "ord-021" },
    { "id": "ord-022" },
    { "id": "ord-023" }
  ],
  "page": {
    "limit": 10,
    "returnedCount": 3,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

A stops because **the server confirmed no next page exists**, not due to an error or missing data.

### 19.4. When the Query Matches Zero Items

If A requests `status=CANCELLED` and none exist in scope:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": {
    "limit": 10,
    "returnedCount": 0,
    "hasNext": false,
    "nextCursor": null
  }
}
~~~

A finishes cleanly, recording "0 orders synced" rather than reporting an "API failure."

### 19.5. When Data Mutates During Traversal

If orders are created, deleted, or change status between pages, A must follow **B's consistency commitment**. For strict completeness, both systems should use snapshots, watermarks/change feeds, or ID-level reconciliation. `hasNext=false` only means no further pages exist for **the evaluated query state**—it cannot substitute for receiving future mutations.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "`limit` is the exact item count the server must return." | `limit` is the max/target page size per contract; final pages can have fewer |
| "Any page with `limit` items definitely has another page." | The final page can be completely full; check `hasNext`/next link or lookahead |
| "An empty list should return `404`." | Valid collections can contain 0 items; normally return `200` + `[]` |
| "Paging past the end is a server error." | Valid past-the-end offsets/pages normally return `200` + empty items |
| "`204` beats `200` because it saves bytes." | `204` has no body, strips metadata, and forces special client branches |
| "`206` is the standard status for every page 2." | `206` is for HTTP Range, not default JSON pagination |
| "`totalCount` is always required." | Often costly or unneeded; cursors usually need only next tokens |
| "`totalCount=0` means count wasn't computed." | `0` is a real count; unknown counts need a distinct representation |
| "No sort needed if the DB returns by ID." | Without `ORDER BY`, ordering is not contractually guaranteed |
| "`createdAt` alone guarantees unique order." | Timestamps collide; add a stable tie-breaker |
| "Cursors solve all mutating-data issues." | Must still evaluate sort keys, snapshots, and consistency |
| "A cursor is just a Base64-encoded offset." | Can hold complex state and bindings; clients must treat as opaque |
| "Changing `maxLimit` won't affect clients." | Can break clients or skip items if offsets increment wrongly |
| "If page size is 100, next offset always equals `returnedCount`." | Follow effective limit / next link and pagination rules |
| "`hasNext` just checks `items.length == limit`." | Full pages can still be last; use lookahead or equivalent |
| "`GET 200` with 0 items means the system has zero orders." | Could be filters, permissions, or past-the-end paging |
| "All users see the same `totalCount`." | Counts must respect permission scopes and filters |
| "Silent clamping when over max is an internal detail." | It is contractual behavior that must disclose effective limit |
| "Retry empty pages until items appear." | Normal empty results are not infrastructure errors |

## 21. Acceptance Test Matrix

| Test | Expected Result Under Sample Contract |
| --- | --- |
| Omitted `limit` | Applies default 20 |
| `limit=1` | Valid, at most 1 item |
| `limit=100` | Valid, at most 100 items |
| `limit=101` | Rejected per reject policy, never clamped silently |
| `limit=0` / `limit=-1` | Validation error |
| `limit=abc` / `limit=` | Parse/validation error |
| `limit=10&limit=20` | Rejects duplicate scalar |
| `offset=-1` | Error since offset must be non-negative |
| `offset=0, limit=10` on 23 items | Returns 10, `hasNext=true` |
| `offset=10, limit=10` on 23 items | Returns 10, `hasNext=true` |
| `offset=20, limit=10` on 23 items | Returns 3, `hasNext=false` |
| `offset=30, limit=10` on 23 items | Returns `200`, `items=[]`, `hasNext=false` |
| 20 total items, page 2 has 10 items | `hasNext=false` despite full page |
| 0 total items | `200`, `items=[]`, `returnedCount=0` |
| Filter matches 0 items | `200`, `items=[]`, not `404` |
| Nonexistent parent ID | `404` per parent-resource policy |
| Invalid signature / wrong-filter cursor | Explicit error, never empty result |
| Expired cursor | Machine-readable error prompting restart |
| Requested page size != effective limit | Metadata reflects actual applied limit |
| 2 items with identical `createdAt` | Tie-breaker ensures deterministic order |
| Record inserted between offset pages | Consistency test reveals duplicate/omission behavior |
| Count not computed | Never returns fake `totalCount=0` |
| Unauthorized user | Never leaks items, counts, or out-of-scope cursors |
| Too-frequent requests | `429` per rate limit, client honors retry |
| `503` error response | Client performs bounded retry rather than treating as end-of-list |

## 22. Self-Check Questions

**Question 1.** A collection has 23 items, `limit=10`, `offset=20`. How many items does the server return and what is `hasNext`?

**Answer:** Returns 3 items; `hasNext=false` assuming static data and no further matching items.

**Question 2.** A collection has exactly 20 items and `limit=10`. Page 2 returns all 10 items. Is page 3 guaranteed to exist?

**Answer:** No. That can be a full final page. The server should check via `limit+1` lookahead, accurate counting, or equivalent and return `hasNext=false`.

**Question 3.** A client sends `limit=500`, while the server allows at most 100. What are the two main policies?

**Answer:** Reject with a clear validation error, or clamp to 100 and publish **effective limit**. The contract must pick one policy and never change silently.

**Question 4.** `GET /orders?status=CANCELLED` matches zero items. Return `404` or `200`?

**Answer:** For a valid collection, normally return **`200 OK`** with `items: []` and metadata. `404` is generally for nonexistent or concealed resources, not filters returning 0 matches.

**Question 5.** A final cursor response has `items.length=10` and `nextCursor=null`. Should the client keep calling because the page is full?

**Answer:** No. Under a contract with `nextCursor=null` / `hasNext=false`, that is the final page despite having 10 items.

**Question 6.** Why can `ORDER BY created_at DESC` alone be insufficient for stable pagination?

**Answer:** Items can share timestamps. Add a unique tie-breaker such as `id DESC` and preserve that exact ordering across all pages.

**Question 7.** A client receives `200` `items: []` when actually passing an expired cursor. Should the server treat that as valid?

**Answer:** No. An invalid/expired cursor is a **request or session-state error** needing an explicit error code rather than masquerading as a final page.

**Question 8.** An API returns `totalCount=0` without actually counting. Why is that dangerous?

**Answer:** Clients assume zero items exist, stop paging, or misreport. Unknown counts must be represented differently from true 0.

**Question 9.** Why can offset pagination repeat items even when the client adds `offset += limit` properly?

**Answer:** Data can be inserted, deleted, or reordered between requests. Offset indexes a mutating set; consider cursors or snapshots to reduce that risk.

**Question 10.** A response has 0 items yet `hasNext=true`. What should the client do?

**Answer:** Check the contract. Under this lesson's illustrative design, that is an **anomaly** requiring bounded handling rather than infinite retries. In systems defining special empty-intermediate-page semantics, follow those rules with loop detection.

## 23. Checklist for Collection, Final Page, and Empty Results Design

- [ ] **Default limit, maximum limit, and valid ranges** are published.
- [ ] Contract explicitly chooses **reject** vs. **clamp** when clients exceed max.
- [ ] When clamping, responses expose **effective limit** or server-built `next` links.
- [ ] `limit=0`, negatives, floats, empty strings, duplicate scalars, and overflow are handled consistently.
- [ ] **Offset/page-number** vs. **cursor** is chosen cleanly without ambiguous mixing.
- [ ] Whether `page` is 0- or 1-based and `offset` is 0-based is clearly documented.
- [ ] Both partial final pages and **full** final pages emit accurate termination signals.
- [ ] `hasNext` is computed from properly filtered and authorized rows, never unauthorized items.
- [ ] `nextCursor`, `nextOffset`, and `Link` headers stay **consistent** with `hasNext`.
- [ ] Empty collections and past-the-end pages return **`200` + `items: []`** per contract rather than treating as errors.
- [ ] Nonexistent parents are distinguished from parents with empty child collections.
- [ ] Invalid/expired cursors return **distinct error codes**, never empty results.
- [ ] Whether `totalCount` is exact, estimated, or omitted is explicit; 0 never stands in for unknown.
- [ ] `totalPages` when `totalCount=0` follows a consistent rule.
- [ ] Sorting has a **stable tie-breaker**, keeping filters/sort fixed per traversal session.
- [ ] **Consistency** under inserts, deletes, and updates between pages is published.
- [ ] Full historical sync requirements use snapshots/watermarks/change feeds or reconciliation.
- [ ] Page size, filters, tenant, and permissions bind properly to cursors.
- [ ] Queries and counts use indexes and load bounds rather than loading everything into RAM.
- [ ] Caches, personal data, and `totalCount` never leak unauthorized data.
- [ ] OpenAPI, response examples, and contract tests cover **`200` empty page, `200` final page, cursor errors, and limit errors**.
- [ ] Clients never infer more pages solely from `items.length == limit` and never retry empty pages as errors.
- [ ] Changes to default/max limits, page numbering, or metadata are evaluated as **API compatibility changes**.

## 24. Key Takeaways

**A page is a slice of a collection, not a promise of `limit` items.** APIs must state **effective size limits**, **how the final page is signaled**, and **how empty results are represented** so clients never guess.

For standard collection endpoints, **`200 OK` + `items: []`** cleanly expresses a successful query with zero items. **The final page can be completely full**; therefore contractual `hasNext=false`, `nextCursor=null`, or absent `next` links are far more reliable than counting items on a page. **`404`** reflects resource identification/authorization, **`204`** carries no body, and **`206`** is not a default for JSON pagination.

In integration APIs, also document and test **sorting, filtering, counting, consistency, authorization, performance, caching, retries, and compatibility**. Then external systems know precisely when to keep fetching, when to stop normally, and when to fix requests or reconcile.

**Guidance references:** RFC 9110 (*HTTP Semantics*, GET and status codes); RFC 9111 (*HTTP Caching*); RFC 8288 (*Web Linking*, `next` relation); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1 (Parameters, schemas, and responses). All URIs, limits, IDs, and policies here are educational examples; validate against real contracts and workloads before production deployment.
