# Pagination Metadata, Next Links, and Termination Conditions

## 1. Goal: clients traverse the entire collection without skips or infinite loops

A REST API may manage millions of orders, products, or events. If **GET /api/orders** always returned the entire dataset, responses would become huge, wasting bandwidth, memory, and latency while overloading the database. Therefore, APIs commonly return data in **pages (pagination)**.

However, **splitting results into pages is not enough to form a safe, usable contract**. Clients must be able to answer three questions:

1. **What is the current page?** How many items were actually returned, what limit applied, and which filters and ordering were used?
2. **How do I continue?** Is there a next-page URL, a cursor, or a page number the client can use without guessing?
3. **When must I stop?** Which signal marks the final page, even when the number of items returned equals the page size?

The lesson **“Pagination Metadata, Next Links, and Termination Conditions”** belongs to the **Collection Queries** chapter of the **INTEGRATION_API_REST** module. Learners design resource/URI contracts, query parameters, JSON responses, and HTTP headers; practice testing with Java/Spring; and analyze mutating datasets, authorization, caching, OpenAPI, and traceability.

**Core principle:** The server must emit **explicit navigation and termination signals**; clients must never treat "received `limit` items" as proof that another page exists.

## 2. Mental model: collection, page, and traversal

Suppose a collection consists of all orders a tenant is permitted to view. A query might look like:

~~~http
GET /api/orders?status=PAID&limit=2 HTTP/1.1
Host: api.example.test
Accept: application/json
Authorization: Bearer <access-token>

~~~

The request states the client wants orders with status **PAID**, up to **2 items per page**. The server might respond:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Link: </api/orders?status=PAID&limit=2&after=c_v1_a91>; rel="next"

{
  "data": [
    {"id": 109, "status": "PAID", "createdAt": "2026-11-18T10:07:00Z"},
    {"id": 108, "status": "PAID", "createdAt": "2026-11-18T10:06:00Z"}
  ],
  "page": {
    "limit": 2,
    "returned": 2,
    "hasNext": true,
    "nextCursor": "c_v1_a91"
  },
  "links": {
    "self": "/api/orders?status=PAID&limit=2",
    "next": "/api/orders?status=PAID&limit=2&after=c_v1_a91"
  }
}
~~~

**All URIs, cursors, and order values here are illustrative.** `c_v1_a91` is just a placeholder string; clients must treat real cursors as **opaque tokens** and never attempt to decode or edit them.

Distinguish three layers of information:

- **`data`**: the actual resources belonging to the current page.
- **`page`**: metadata explaining the applied limit, returned item count, next-page signal, and continuation cursor.
- **`links` or HTTP `Link` header**: navigation pointers to the next page that clients can follow directly.

An API can use body links, the HTTP `Link` header, or both. When providing both, **they must describe the exact same next page**. Derive URLs from one shared builder instead of computing two out-of-sync versions.

### Concepts not to confuse

| Concept | Meaning | Note |
|---|---|---|
| **Collection** | Set of resources under permissions and filters | Not implicitly every row in the database |
| **Page** | A subset returned by one collection query | Bounded, ordered, and scoped |
| **Page size/limit** | Max items per response | May differ from actual returned count |
| **Offset** | Number of items skipped before taking a page | Simple, yet problematic on large or mutating sets |
| **Cursor** | Server-issued continuation bookmark | Should be opaque, bound to query and scope |
| **Next link** | URL to fetch the next page | Should carry all required query parameters |
| **End-of-collection** | No further pages under current snapshot/query rules | Does not imply the collection will never receive new data |

## 3. Metadata to include, consider, and avoid overpromising

There is no single mandatory JSON pagination schema across all REST APIs. However, stable contracts commonly include:

| Field | Example | Necessity | Notes |
|---|---|---|---|
| `limit` | `20` | Recommended | **Actual limit enforced by server**, not just what the client asked for |
| `returned` | `18` | Recommended | Must equal the number of items in `data` |
| `hasNext` | `true` | Very helpful | Server-determined boolean signal |
| `nextCursor` | `"c_v1_..."` | When using cursors | `null` or omitted when no further page exists per contract |
| `links.self` | `"/api/orders?limit=20"` | Helpful | URL representing the current query |
| `links.next` | `"/api/orders?limit=20&after=..."` | Very helpful | Complete URL for the next step; `null` when stopping |
| `page` / `offset` | `3` / `40` | When using offset | Must state whether `page` is 0-based or 1-based |
| `totalItems` | `12840` | Optional | COUNT can be costly, mutable, and needs accuracy disclosures |
| `totalPages` | `643` | Optional | Meaningful only when both total and page size are well-defined |
| `snapshot` or `asOf` | Data version marker | Situational | Publish only if the server genuinely enforces the stated semantics |
| `sort`, `filters` | `createdAt:desc,id:desc` | Helpful for debugging | Must never expose internal conditions or out-of-scope data |

Metadata **must reflect the data actually returned**. If a client requests `limit=1000` while the API caps at 100, the server must choose one clear policy:

- **Reject with 400 Bad Request** stating the max bound; or
- **Clamp to 100** and return `page.limit=100`, documenting the clamping behavior.

Never return at most 100 items while reporting `limit=1000`, as clients will miscalculate page counts or timings.

### `totalItems` is not mandatory for pagination

Counting an entire table under complex filters can cost more than fetching the page itself. On large or continuously changing datasets, `totalItems` can also go stale immediately after calculation.

Reasonable options:

1. **Omit total**; clients traverse via `hasNext`/`next`.
2. Return **exact total under a snapshot** when business needs truly require it and the system guarantees it.
3. Return an **estimated total** clearly marked `estimatedTotal` or `totalIsEstimate`, never masquerading as exact.

Never force a multi-billion-row event log to run **COUNT(*)** on every page request just to display "Page 1 / 1,283,916".

## 4. Representing next-page links: JSON body and HTTP Link

### Links in JSON

A common layout:

~~~json
{
  "data": [{"id": 109}, {"id": 108}],
  "page": {
    "limit": 2,
    "returned": 2,
    "hasNext": true
  },
  "links": {
    "self": "/api/orders?limit=2",
    "next": "/api/orders?limit=2&after=c_v1_a91"
  }
}
~~~

Body links are convenient for JavaScript/Java SDKs to read directly from JSON. When adopting hypermedia formats like HAL or a custom JSON profile, field names differ; standardize the **media type and schema** instead of mixing conventions.

### HTTP Link header via Web Linking

HTTP defines the **Link** header for relational links. Following RFC 8288 conventions, relation type **`next`** points to the next resource in a navigation sequence:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </api/orders?limit=2&after=c_v1_a91>; rel="next"
Link: </api/orders?limit=2>; rel="first"

{"data":[{"id":109},{"id":108}]}
~~~

A **relative URI** inside `Link` resolves against the response's target URI. **Absolute URIs** are fine too, provided reverse proxies, trusted hosts, and HTTPS consistency are handled properly. Never blindly copy untrusted `Host` or `X-Forwarded-Host` headers into link URLs, as attackers could poison links to point at malicious domains.

Relations APIs commonly consider:

- **`self`**: current resource/representation.
- **`next`**: next page in the traversal sequence.
- **`prev`**: previous page when determinable.
- **`first`**: first page.
- **`last`**: final page when genuinely identifiable.

Do not force `last` or `totalPages` into cursor APIs where determining the last page would require scanning the entire collection. Backward `prev` under keyset also requires its own strategy rather than trivially inverting the current cursor.

### Browsers and CORS

For cross-origin frontends, responses carrying `Link` headers must respect CORS. If browser JavaScript needs to read the **Link** header, the server may need:

~~~http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: Link
Vary: Origin
~~~

If the API exposes `links.next` in JSON, JavaScript can read the body once CORS permits the response. **CORS is not authorization**; every subsequent page must still enforce permissions independently.

### Should you pick one or both?

| Option | Pros | Trade-offs |
|---|---|---|
| Body `links.next` only | Easy for SDKs/SPAs parsing JSON | Header-only clients do not see the link |
| HTTP `Link` only | Standard Web Linking, slimmer JSON bodies | Clients need header parsing; browsers need CORS expose |
| Both body and Link | Supports diverse clients | Must share one generator and test for consistency |

In this lesson's exercise, we choose **body `links.next` as the primary interface** and the **Link header as a matching supplemental signal**.

## 5. Termination conditions: the contract must be unambiguous

A sequential client can get termination checks wrong. Agree on an explicit contract:

> **If `links.next` is non-`null`, another page can be requested. If `links.next` is `null` and `page.hasNext=false`, traversal has reached the end of the result set under current query semantics.**

The contract should require `page.hasNext` and `links.next` to **always stay consistent**. With the `Link` header, emit `rel="next"` only when a next link exists; the final page **must not advertise `next`**.

### Four boundary cases to verify

| Case | `data` | `hasNext` | `links.next` |
|---|---|---|---|
| Empty collection | `[]` | `false` | `null` |
| Fewer than limit items, no more data | `[...]` | `false` | `null` |
| Full page with more items ahead | Exactly `limit` items | `true` | Next-page URL |
| Full page that **is the last page** | Exactly `limit` items | `false` | `null` |

**The final case is where bugs happen most often.** If a collection has exactly 40 items and `limit=20`, page 2 contains 20 items yet **no third page exists**. Clients must never infer from `data.length === limit` that another page exists.

### Why isn't `data.length < limit` reliable?

On static data where the server always fills pages, a short page usually indicates the end. Yet that is an **implementation-dependent heuristic**, not a reliable contract:

- The server might apply **post-query authorization** or filter out invalid rows, producing a short page even while more items remain.
- Page size might be dynamically capped or governed by another policy.
- The backend might paginate across multiple shards/sources, emitting partial batches per source.
- Some APIs intentionally return partial pages to stay within processing-time budgets.

Clients should rely strictly on **server-published `next` links / `hasNext`**, never array length heuristics. If an API uses a different contract, document it explicitly and test edge cases.

### Should you return 404 or 204 when pages run out?

For valid collection queries, **200 OK** with `data: []`, `hasNext: false`, and `next: null` is standard and ergonomic. **404 Not Found** applies when a resource or path does not exist, not as the default representation for an empty list. **204 No Content** fails when the contract requires a JSON metadata body signaling termination.

**206 Partial Content** is not the default status for `limit`/`cursor` pagination; 206 belongs to HTTP Range semantics. Regular paginated JSON responses properly return **200 OK** even though they contain only a slice of the collection.

## 6. How does the server determine `hasNext` without COUNTing everything?

For queries with a deterministic order, a standard technique is **fetching one extra item**:

1. Client requests `limit=N`.
2. Server queries up to **N+1** items within the matching filter, permission scope, and sort order.
3. If **N+1** items return, send only the first **N** items and set `hasNext=true`.
4. If **at most N** items return, send all of them and set `hasNext=false`.
5. Build the next cursor, if any, from **the last item actually returned to the client**, never item N+1.

~~~text
queryLimit = requestedLimit + 1
rows = loadInStableOrder(queryLimit, filters, authorizedScope, cursor)
hasNext = (rows.size > requestedLimit)
visibleRows = rows.take(requestedLimit)

nextCursor = null
if hasNext:
    lastVisible = visibleRows.last
    nextCursor = encodeOpaqueCursor(
        sortKey = (lastVisible.createdAt, lastVisible.id),
        filters = filters,
        scope = authorizedScope,
        version = cursorVersion
    )

return {
    data: visibleRows,
    page: {
        limit: requestedLimit,
        returned: visibleRows.size,
        hasNext: hasNext,
        nextCursor: nextCursor
    },
    links: {
        next: nextCursor == null ? null : buildNextUrl(nextCursor, filters)
    }
}
~~~

This is **pseudocode**, not a drop-in library. `rows.size > N` is accurate only when the query **already applies full scope, filters, and visibility predicates** before overfetching. Filtering permissions after fetching N+1 rows can produce wrong `hasNext` values and short pages that hide real records.

### Exact multiple of page size example

If the result set has exactly 4 records and `limit=2`:

- Page 1: queries up to 3 records, gets 3 → returns 2, `hasNext=true`.
- Page 2: queries up to 3 records from cursor, gets only 2 → returns 2, `hasNext=false`.

The client stops cleanly after **two pages** without issuing a third request just to receive an empty array.

### Correctness with specialized backends

If an underlying store provides only its own next-page API, continuation token, or post-filtering mechanism, the server can expose the backend's token/flag instead of forcing N+1. **Do not force N+1 at all costs**: the goal is a reliable termination signal, not mandating one internal algorithm.

## 7. Offset pagination: understandable metadata with known limits

With `page` and `size`:

~~~http
GET /api/orders?status=PAID&page=2&size=20 HTTP/1.1
Host: api.example.test

~~~

Assuming **0-based page numbering**, the server queries:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT :size_plus_one OFFSET :page_times_size;
~~~

Here `size+1` determines `hasNext` without requiring a total count. The next-page URL can be `?page=3&size=20&status=PAID`.

### When does offset fit?

- Relatively small datasets or rare mutations during traversal.
- UIs needing numbered pages 1/2/3 and direct page jumps.
- Requirements needing `totalItems` or `totalPages` whose cost has been measured.

### Limitations of offset

Suppose page 1 returns IDs `[109,108]` newest → oldest. Before the client calls `OFFSET 2`, a new order `110` arrives at the top. The order becomes `[110,109,108,...]`; `OFFSET 2` can return `108` again. **Cross-page duplicates** occur even though each page's SQL is valid.

Conversely, when early rows are deleted or change rank, offset can **skip** unread records. Deep OFFSETs can also incur heavy scan/skip overhead on many databases.

Offset is not always wrong: it works well for many small admin views. Yet for **large, continuously updated feeds**, prefer keyset/cursor pagination.

## 8. Keyset/cursor pagination: continuing from a sort boundary

**Keyset pagination** fetches the next page using **the sort-key values of the previous page's final item**, rather than counting skipped rows. For orders sorted by:

~~~sql
ORDER BY created_at DESC, id DESC
~~~

we use the full key pair **`(created_at, id)`**. Because `created_at` can tie, `id` acts as a **unique tie-breaker** ensuring deterministic ordering. `id` must have a type and comparison order compatible with the DB; here it is an integer.

### First-page query

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

### Next-page query

~~~sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND (
       created_at < :cursor_created_at
       OR (created_at = :cursor_created_at AND id < :cursor_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
~~~

The **less-than** predicate matches the **DESC** ordering used here. Switching to ASC, changing keys, or adding NULL rules requires updating the cursor predicate accordingly. For dynamic multi-column/multi-direction sorting, **allowlist supported sort shapes** and construct the right keyset predicate for each; never interpolate untrusted column names from query strings into SQL.

### Traversal walkthrough

Suppose PAID records have ordering:

| Position | `created_at` (UTC) | `id` |
|---:|---|---:|
| 1 | 10:07 | 109 |
| 2 | 10:06 | 108 |
| 3 | 10:06 | 107 |
| 4 | 10:05 | 106 |
| 5 | 10:04 | 105 |
| 6 | 10:04 | 104 |
| 7 | 10:03 | 103 |

With `limit=3`:

1. **Page 1:** `[109,108,107]`; `hasNext=true`; cursor records `(10:06,107)`.
2. **Page 2:** `[106,105,104]`; `hasNext=true`; cursor records `(10:04,104)`.
3. **Page 3:** `[103]`; `hasNext=false`; `next=null`.

Records 107 and 104 are not lost on tied timestamps because `(created_at,id)` defines a total order over the dataset.

### How should cursors be designed?

A logical cursor might hold:

~~~json
{
  "v": 1,
  "lastCreatedAt": "2026-11-18T10:04:00Z",
  "lastId": 104,
  "sort": "createdAt:desc,id:desc",
  "filterHash": "sha256-of-canonical-filters",
  "scopeId": "tenant-27",
  "expiresAt": "2026-11-18T11:04:00Z"
}
~~~

This is an **illustrative logical payload**, not a token to return raw to clients. In practice, issue an **opaque, tamper-proof** token (e.g., URL-safe encoding with signature/HMAC, or a server-stored token); if carrying sensitive data, **encrypt**, because Base64URL and signatures **do not hide contents**.

Key fields:

- **Format version** to evolve cursor formats safely.
- **Last sort key** to resume on the exact next page.
- **Query fingerprint** (filters, sort, and result-affecting parameters) to reject cross-query cursor reuse.
- **Scope/tenant** with **per-request authorization checks**, never trusting tokens as access passes.
- **Expiration** to bound TTL, sessions, or snapshot lifetimes.
- **Snapshot marker** if the system truly guarantees traversal over a consistent data version.

A valid cursor from `status=PAID` must never silently apply to `status=CANCELLED`. The server can return **400 Bad Request** with problem type `invalid-cursor` or `cursor-query-mismatch`; expired cursors can return **400** or **410 Gone** per published contract. No single HTTP status is universally mandated for all cursor errors.

## 9. Mutating data during traversal: what does "end of pages" actually mean?

This nuance is often missed when designing collection APIs.

### Traversing a dynamic dataset

When page 1 is read, 100 orders exist. While the client reads subsequent pages:

- A new order is created.
- An order transitions from PAID to CANCELLED.
- An older order is deleted.
- A batch import backfills an order with an older timestamp.

Because **the result set mutated**, `hasNext=false` means **under the query and boundary currently applied by the server, no further pages existed at that moment**; it **does not claim the collection will permanently remain without new orders**.

Keyset avoids offset's positional-shift bugs, yet **does not automatically create a consistent snapshot**. A record inserted after page 1 with an older sort key can still appear on a later page; deleted records vanish mid-traversal.

### Three consistency commitments

| Model | Contract | Use case |
|---|---|---|
| **Live traversal / best effort** | Each page reflects currently visible data; no cross-request snapshot guaranteed | Feeds, UI lists, frequently updated data |
| **High-water mark** | Bounds results with a cutoff such as `createdAt <= asOf` | Shields traversal from new ascending-timestamp inserts; does not stop backfills/updates/deletes |
| **Fixed snapshot/version** | All pages query a frozen set or explicit data version | Exports, reconciliation, reports needing completeness/reproducibility |

**A high-water mark is not proof of a snapshot.** When backdating, updates, or deletes occur, adding `createdAt <= asOf` alone cannot guarantee an immutable record set.

For exact exports, build an **export job** over a physical snapshot, use an appropriately scoped/bounded MVCC snapshot, or persist a fixed ID manifest. Account for snapshot retention costs and timeouts; never hold database transactions open for hours across HTTP calls without evaluating impact.

### Total count and snapshots

If `totalItems=100` was computed on page 1, subsequent pages may not sum to 100 as data mutates. If a workflow must report "exported 100/100 accurately", use **snapshots and reconciliation**, not a separate total count.

## 10. Designing `next` links that preserve query semantics

Suppose a client calls:

~~~http
GET /api/orders?status=PAID&sort=createdAt:desc&limit=20 HTTP/1.1
Host: api.example.test

~~~

The next page must preserve **the exact same filters, sort order, and authorization scope**:

~~~text
/api/orders?status=PAID&sort=createdAt%3Adesc&limit=20&after=c_v1_next
~~~

If the server emits only `?after=c_v1_next` and drops `status=PAID`, the client can accidentally pull orders of other statuses. If the client swaps `sort` mid-way, the old cursor loses meaning.

### Link-generation principles

1. **Never force clients to manually append cursors to URIs.** Prefer directly callable `next` URLs.
2. **Preserve all filters and sorts affecting results**, properly percent-encoding query parameters.
3. **Never embed access tokens or secrets in URLs.** Clients send credentials via normal auth headers.
4. **Never let cursors alter authorization.** Every next-page call re-verifies tenant, resource, and permissions.
5. **Never build URLs from unverified Host headers.** For absolute links, use a configured trusted base URL or trusted proxy headers.
6. **Cap cursor and link lengths** to avoid URL truncation, log bloat, or gateway errors.
7. **Prevent cycles:** the next cursor must strictly advance in order or reflect an explicit backend continuation state.

### What if the user changes a filter mid-traversal?

A user might switch `status=PAID` to `status=SHIPPED` in the UI. The safe rule is **drop the old cursor and restart at page 1 of the new query**. The server must also reject a cursor mismatched against the current query rather than silently mixing results.

### Security limits on next links

When an SDK or backend automatically follows response URLs, validate **allowed base origins**; never forward `Authorization` headers to arbitrary hosts injected into `next`, as doing so leaks credentials. Treat API links as untrusted input to validate, especially behind reverse proxies or with third-party metadata.

## 11. HTTP statuses, caching, ETags, and collection permissions

### Appropriate HTTP statuses

| Situation | Recommended response |
|---|---|
| Valid page with data | **200 OK** with body data/metadata/links |
| Valid collection, empty | **200 OK** with `data: []`, `next: null` |
| `limit=0`, out of bounds, or invalid sort | **400 Bad Request** if API rejects invalid values |
| Malformed or query-mismatched cursor | **400 Bad Request** with structured error |
| Expired cursor | **400** or **410 Gone** per contract, with restart guidance |
| Unauthenticated | **401 Unauthorized** per HTTP auth scheme |
| Unauthorized for collection | **403 Forbidden** or **404** per non-disclosure policy |
| Rate limited while paging | **429 Too Many Requests**, optionally with `Retry-After` |
| System temporarily overloaded | **503 Service Unavailable** per error scope |

Never use **416 Range Not Satisfiable** to mean "end of offset/cursor pages" unless the API genuinely implements HTTP Range semantics. Never return **204** for empty pages when clients expect termination metadata in the body.

### Caching user-dependent results

The same `/api/orders?limit=20` URL returns completely different orders across tenants and authorization scopes. Therefore:

- For sensitive or rapidly changing data, **Cache-Control: private, no-store** is a conservative choice preventing stored copies; `no-store` alone already forbids storage.
- For controlled caching, design **cache keys**, per-user/tenant partitioning, proper `Vary`, TTLs, and invalidation rules. Never let shared caches serve one tenant's data to another.
- **ETags** can revalidate a page representation, yet remain valid only for **that exact URI, filter, sort, scope, and data version**. One page's ETag never guarantees multi-page snapshot consistency.

**Pagination and HTTP caching solve different problems.** A `next` link does not replace `ETag/If-None-Match`, and a `304 Not Modified` on the current page does not mean other pages haven't changed.

## 12. Java/Spring design: response envelope and Link header

The example below targets **Spring Framework 6 / Spring Boot 3** or equivalent stacks. It focuses on the **page contract** and **next-link generation**; the query layer remains responsible for tenant isolation, cursor verification, and fetching `limit+1` rows in deterministic order.

### Response types

~~~java
import java.time.Instant;
import java.util.List;

record OrderView(long id, String status, Instant createdAt) {}

record PageInfo(
        int limit,
        int returned,
        boolean hasNext,
        String nextCursor) {}

record PageLinks(String self, String next) {}

record OrderPage(
        List<OrderView> data,
        PageInfo page,
        PageLinks links) {}

// Reader component handles Principal authorization,
// cursor scope verification, stable sorting, and limit+1 query.
record PageSlice(List<OrderView> items, String nextCursor) {}
~~~

**Convention:** `nextCursor == null` indicates no further page; this comes from N+1 checking or the data source's continuation state, never from assuming `items.size() < limit` inside the controller.

### Illustrative controller

~~~java
import java.security.Principal;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.web.servlet.support.ServletUriComponentsBuilder;

@RestController
class OrdersController {
    private final OrderQueryService service;

    OrdersController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/api/orders")
    ResponseEntity<OrderPage> list(
            Principal principal,
            @RequestParam(defaultValue = "20") int limit,
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String after) {

        if (limit < 1 || limit > 100) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST,
                    "limit must be between 1 and 100");
        }

        PageSlice slice = service.findPage(
                principal, status, after, limit);
        boolean hasNext = slice.nextCursor() != null;

        var base = ServletUriComponentsBuilder.fromCurrentRequest()
                .replaceQueryParam("limit", limit);
        String self = base.build().encode().toUriString();
        String next = null;

        if (hasNext) {
            next = base.replaceQueryParam("after", slice.nextCursor())
                    .build().encode().toUriString();
        }

        OrderPage body = new OrderPage(
                slice.items(),
                new PageInfo(
                        limit, slice.items().size(),
                        hasNext, slice.nextCursor()),
                new PageLinks(self, next));

        var response = ResponseEntity.ok()
                .cacheControl(CacheControl.noStore());
        if (next != null) {
            response.header(
                    HttpHeaders.LINK, "<" + next + ">; rel=\"next\"");
        }
        return response.body(body);
    }
}
~~~

`OrderQueryService` here is an **application business dependency**, not a built-in Spring class; it returns `PageSlice` and must verify `Principal`, filters, and cursors per policy. The snippet focuses on the controller and omits standalone database, security, and cursor-codec classes.

**Practical implementation notes:**

- Trust proxy headers only when **trusted forwarded headers** are explicitly configured; otherwise construct absolute URIs from a trusted configured base URL to prevent host poisoning.
- Test actual URL encoding with Unicode characters, `+`, `%`, or pre-encoded URLs; verify link construction behind your gateway.
- Map cursor errors to **Problem Details** rather than 500 exceptions.
- Never let the controller build SQL from `sort` or untrusted query strings.
- Map `Principal` to real authorized tenant/scope; **never use a client-supplied tenantId in place of authorization**.
- When `next=null`, omit the `Link` `rel="next"` header and keep `hasNext=false`.

### Keyset and N+1 reader service

The service layer can follow this pattern:

~~~text
findPage(principal, statusFilter, rawCursor, limit):
    tenant = resolveAuthorizedTenant(principal)
    filter = validateAndNormalize(statusFilter)
    cursor = decodeValidateAndBind(
        rawCursor, tenant, filter, fixedSort, currentUserScope)

    rows = database.query(
        tenant = tenant,
        status = filter,
        olderThan = cursor.lastKeyOrNull,
        orderBy = createdAt DESC, id DESC,
        limit = limit + 1)

    hasNext = rows.size > limit
    visible = rows.take(limit)
    next = hasNext
        ? signCursor(visible.last.key, tenant, filter, fixedSort)
        : null
    return PageSlice(visible, next)
~~~

For efficiency, consider an index on `tenant_id, status, created_at DESC, id DESC`, measured against your real DB and supported filters. Avoid blindly adding indexes for every combination since indexes add write and storage overhead.

## 13. OpenAPI 3.1 specification for metadata and next links

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /api/orders:
    get:
      summary: List orders by page
      parameters:
        - name: status
          in: query
          required: false
          schema:
            type: string
            enum: [PAID, SHIPPED, CANCELLED]
        - name: limit
          in: query
          required: false
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - name: after
          in: query
          required: false
          description: Opaque cursor from the previous page's next link
          schema:
            type: string
      responses:
        '200':
          description: Page of results, including an empty page
          headers:
            Link:
              description: Link with rel=next when a subsequent page exists
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Invalid limit, filter, or cursor
          content:
            application/problem+json:
              schema:
                type: object
        '401':
          description: Unauthenticated
        '403':
          description: Not authorized to access collection
        '429':
          description: Rate limit exceeded
components:
  schemas:
    OrderPage:
      type: object
      required: [data, page, links]
      properties:
        data:
          type: array
          items:
            type: object
            required: [id, status, createdAt]
            properties:
              id:
                type: integer
                format: int64
              status:
                type: string
              createdAt:
                type: string
                format: date-time
        page:
          type: object
          required: [limit, returned, hasNext, nextCursor]
          properties:
            limit:
              type: integer
              minimum: 1
            returned:
              type: integer
              minimum: 0
            hasNext:
              type: boolean
            nextCursor:
              type: [string, 'null']
        links:
          type: object
          required: [self, next]
          properties:
            self:
              type: string
              description: URI reference of the current page
            next:
              type: [string, 'null']
              description: URI reference of the next page or null
~~~

This is an **illustrative contract profile**, not a mandatory REST format. If the API uses `cursor` instead of `after`, or returns `totalItems`, update documentation and tests together. Never declare `last` or `totalPages` when the backend cannot reliably provide them.

### Documentation must still explain

- Default order **`createdAt DESC, id DESC`** and tie-breaker rules.
- Whether out-of-bounds `limit` is **rejected or clamped**.
- That cursors are **opaque**, expire, bind filters/scope, and require restarting on error.
- That `links.next=null` **together with `hasNext=false`** is the termination signal.
- **Consistency** guarantees when rows are inserted/deleted/updated mid-traversal.
- Whether **snapshots/exact totals** exist, and rules for late-arriving records.
- Rate limits, caching, collection permissions, and required headers.

OpenAPI describes response shapes, yet does not replace **explicit prose describing traversal semantics**.

## 14. Safely traversing multiple pages on the client

### Overall flow

~~~mermaid
flowchart TD
    A["Start with collection URL + filters + limit"] --> B["GET and validate response"]
    B --> C{"HTTP success, valid schema?"}
    C -- "No" --> E["Handle 401/403/429/5xx/cursor error per contract"]
    C -- "Yes" --> D["Process current page data"]
    D --> F{"links.next != null?"}
    F -- "No" --> G["End traversal"]
    F -- "Yes" --> H["Check next URL, cycle guard, and budget"]
    H --> B
~~~

### Reference algorithm for SDKs

~~~text
url = "/api/orders?status=PAID&limit=100"
seenUrls = Set()
maxPages = 10_000
pagesRead = 0

while url != null:
    if pagesRead >= maxPages or url in seenUrls:
        fail("Pagination loop/budget exceeded")

    assertAllowedApiOrigin(url)
    seenUrls.add(url)

    response = authenticatedGET(url)
    if response.status == 429:
        obeyRetryAfterWithBackoffAndRetryBudget()
        continueWithSameUrl()
    if response.status is not 200:
        failOrRecoverAccordingToContract(response)

    page = parseAndValidateSchema(response.body)
    assert(page.page.returned == page.data.size)
    assert(page.page.hasNext == (page.links.next != null))

    for item in page.data:
        consume(item)

    pagesRead += 1
    url = page.links.next
~~~

**This is pseudocode**, not a complete SDK. If `consume(item)` has side effects, add idempotency or checkpoints so re-runs do not double-process. Before following any `next` URL, backend clients must verify **allowed scheme/host** and never leak tokens to unfamiliar origins. When the API emits relative URIs, resolve them safely against the configured base URL.

### Why include loop protection?

A server bug might emit the exact same `next` URL or a cursor that fails to advance. An SDK lacking page bounds could:

- Issue infinite requests, driving up costs and hitting rate limits.
- Duplicate data inside export files or reports.
- Block threads and exhaust memory.

Clients should maintain **seen cursor/URL sets, max pages, max items, overall deadline, retry budget**, and clear abort diagnostics. The server remains responsible for emitting valid next links; client limits are **defense in depth**, not an excuse for server bugs.

### What if a cursor expires mid-traversal?

The API should return a clear problem type like `cursor-expired` with restart instructions. Clients must never edit bytes inside a cursor to force continuation. For UI lists, start a fresh traversal and optionally notify the user data updated. For exports needing exactness, use a **snapshot or checkpointed export job**, never stitching the first half of an old traversal onto the second half of a new one and claiming completeness.

## 15. Testing with curl, Spring MockMvc, and mutating data

### Testing page 1 and Link headers

~~~bash
curl -i \
  -H 'Authorization: Bearer <test-token>' \
  'https://api.example.test/api/orders?status=PAID&limit=2'
~~~

When the response includes `next`, follow that exact URL for the next call; never synthesize `after` by counting items. In test environments, fix the dataset to verify `hasNext`, cursors, and ordering.

### Essential contract test matrix

| Scenario | Outcome to verify |
|---|---|
| Empty collection | 200, `data=[]`, `returned=0`, `hasNext=false`, `next=null` |
| Fewer than limit items | Emits no next link; metadata accurate |
| Exact `limit` items, **no more data** | **Must not** emit a next link despite full page |
| `limit+1` items exist | Page 1 has `limit` items and emits next |
| Multiple pages, tied timestamps | Traverses every ID exactly once on static dataset |
| Filter + sort + limit | Next link preserves all conditions |
| Client changes filter while keeping old cursor | Cursor mismatch error, never mixes datasets |
| `limit=0` or exceeds max | 400 or clamps per contract |
| Forged/invalid-signature cursor | Rejected, never 500 or leaks data |
| Expired cursor | Documented error with restart guidance |
| Tenant A presents Tenant B's cursor | Cannot read B's data |
| Unauthorized for subset of records | `hasNext` reflects only authorized visible records |
| Head insert between pages | Behavior matches live/snapshot commitment |
| Delete item between pages | Never claims snapshot guarantees if none exist |
| Proxy rewrites host/scheme | Next never leaks to foreign host; HTTPS preserved |
| CORS reading HTTP Link | Header exposed when frontend requires it |
| Client follows next through entire dataset | Terminates cleanly with zero loops |
| 429 mid-traversal | Client retries same URL with backoff, no duplicate side effects |

### MockMvc example verifying the last page

This test is an **illustrative skeleton**: requires controller, test data, and fixture setup.

~~~java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
class OrdersPaginationContractTest {
    @Autowired MockMvc mvc;

    @Test
    void lastFullPageHasNoNextLink() throws Exception {
        // Fixture: dataset has exact 4 authorized records, limit=2,
        // and a valid cursor pointing to the start of page 2.
        String validSecondPageCursor = "fixture-cursor-page-2";

        mvc.perform(get("/api/orders")
                .param("limit", "2")
                .param("after", validSecondPageCursor))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.data.length()").value(2))
            .andExpect(jsonPath("$.page.returned").value(2))
            .andExpect(jsonPath("$.page.hasNext").value(false))
            .andExpect(jsonPath("$.links.next").value(
                    org.hamcrest.Matchers.nullValue()))
            .andExpect(header().doesNotExist("Link"));
    }
}
~~~

**Note:** `fixture-cursor-page-2` is test placeholder data, not a self-decoding production cursor. Real tests must **seed data, supply valid tokens/scopes, and mint cursors using the server's codec**. Under Spring Security, supply authentication/mock principals so requests do not stop at 401 before reaching the controller.

### Consistency tests

On a static dataset, assert **the union of all pages equals the exact filtered set**, with zero duplicate IDs and exact order. Under concurrent writes, test against your **specific commitment**:

- For **live traversal**, assert no 500s, no infinite loops, and no cross-scope leaks; acknowledge mutations that can alter results.
- For **snapshot** guarantees, assert output matches the frozen list/version even when rows are inserted, edited, or deleted in the source DB.

Never write a test asserting "keyset never skips or duplicates under concurrent updates" unless the system genuinely implements snapshots or versioned rules.

## 16. Design scenario: e-wallet transaction history

### Assumed context

An e-wallet app lets users view transaction history via:

~~~http
GET /api/transactions?from=2026-11-01&to=2026-11-18&limit=50 HTTP/1.1
Host: api.example.test

~~~

Volumes can be huge; users browse from mobile; new transactions keep arriving while users scroll. Users want recent transactions first, whereas reconciliation teams need an exact export of every transaction in a period.

### Separating two distinct needs

**In-app list:** use cursor/keyset sorted `occurredAt DESC, id DESC`, max 50 items/page, returning `hasNext` and `links.next`, scoped to the authenticated account. **Live traversal** is acceptable if docs note mutating data and the UI provides pull-to-refresh.

**Reconciliation export:** never call a live list API across all pages and assume it is a snapshot. Launch an **asynchronous export job** over a pinned dataset with `jobId`, snapshot/watermark/manifest, row counts, and checksums as needed; offer file download upon completion. Exported data must carry provable scope and version metadata.

### Metadata choices

| Field | Mobile list | Reconciliation export |
|---|---|---|
| `limit` | 50, capped per policy | Internal batch size, hidden from UI |
| `hasNext` / `next` | Required in chosen contract | Internal job checkpoint tokens |
| `totalItems` | Can omit | Published only after snapshot verification |
| `asOf` | Optional, must note limits | Backed by genuine snapshot/manifest |
| `status` | Transaction display status | Job status: PENDING/RUNNING/COMPLETED/FAILED |
| Authorization | Verified on every request | Verified on job creation and download; restrict download URLs |
| Audit | Appropriate access logging | Track job, requester, outcome, retention |

**Scenario takeaway:** the same collection may need **two query contracts**: one for interactive live browsing and one for reproducible exact results. Using one `next` cursor design for both leads to broken consistency promises.

## 17. Practice exercise and reference check

A product management API publishes:

- **GET /api/products?category=BOOK&limit=3**.
- Sorted **`createdAt DESC, id DESC`**, with unique integer `id`.
- Cursor is opaque, bound to `category`, sort, and tenant.
- Server uses **LIMIT N+1** to compute `hasNext`.
- In a test, the static BOOK set has seven IDs in order: **109, 108, 107, 106, 105, 104, 103**; IDs 108/107 share one timestamp, and IDs 105/104 share one timestamp.

### Questions

1. What are `data`, `hasNext`, and `next` on page 1, page 2, and page 3?
2. If the collection has **exactly 6 items** instead of 7, so page 2 has 3 items, should a page 3 link be emitted?
3. Write the JSON response for the **final page** per this lesson's contract, including `page` and `links`.
4. Write the keyset SQL query for the next page when the cursor holds `createdAt=10:04`, `id=104` under DESC/DESC order.
5. Can a client take a cursor from **category=BOOK** and send it with **category=TOY**? How must the server respond?
6. If a product with a timestamp newer than all existing products is inserted between page 1 and page 2, how do **offset** and **keyset** differ?
7. If exporting all products exactly as of inventory audit time, is **plain keyset** sufficient? What extra constraints or mechanisms are required?
8. Propose at least **six contract tests** and **four metrics** for this API.

### Suggested answers

**Question 1:** Page 1 returns `[109,108,107]`, `hasNext=true`, cursor from 107; page 2 returns `[106,105,104]`, `hasNext=true`, cursor from 104; page 3 returns `[103]`, `hasNext=false`, `next=null`. Pages 1 and 2 emit next links preserving `category=BOOK&limit=3` plus the new cursor.

**Question 2:** No. With 6 records, querying page 2 with `LIMIT 4` returns 3 rows, proving **`hasNext=false`** even though the page has all three items.

**Question 3:** Final-page body example:

~~~json
{
  "data": [{"id": 103, "category": "BOOK"}],
  "page": {
    "limit": 3,
    "returned": 1,
    "hasNext": false,
    "nextCursor": null
  },
  "links": {
    "self": "/api/products?category=BOOK&limit=3&after=c_v1_last",
    "next": null
  }
}
~~~

Omit **Link rel=next** in headers on this page. The cursor value in `self` is illustrative, unrelated to real production tokens.

**Question 4:** Keyset query:

~~~sql
SELECT id, category, created_at
FROM products
WHERE tenant_id = :tenant_id
  AND category = 'BOOK'
  AND (
    created_at < :cursor_created_at
    OR (created_at = :cursor_created_at AND id < 104)
  )
ORDER BY created_at DESC, id DESC
LIMIT 4; -- limit=3, fetch 1 extra
~~~

**Question 5:** Reject it. The cursor is valid only within the signed/bound category and scope. Return **400** with problem type **invalid-cursor** or **cursor-query-mismatch**, never mixing TOY and BOOK items.

**Question 6:** Offset can **duplicate** an item as row positions shift downward. Keyset resumes after the last seen key, preventing head-insert duplicates; however, it **does not provide a snapshot** under updates, deletes, or backfills.

**Question 7:** Insufficient. You need a **data snapshot, versioned export, fixed manifest, or equivalent** guaranteeing the exported set stays unchanged. Add row-count/checksum reconciliation and auditing if business rules demand it.

**Question 8:** Contract tests should cover: empty collection, fewer than limit, exact multiple of limit, N+1 edge, tied timestamps, changed filter mid-traversal, tampered/expired cursor, cross-tenant cursor, proxy host links, and client cycle detection. Metrics should track **p95/p99 query latency**, **pages/items returned**, **invalid/expired cursor rate**, **429 rate**, **database rows examined/index usage**, and **abnormal traversal rates**.

## 18. Common mistakes and pre-release checklist

| Anti-pattern | Consequence | Fix |
|---|---|---|
| Returning only `data` without `next`/`hasNext` | Clients guess from length and may loop forever | Publish official termination signals |
| Emitting next whenever `returned == limit` | Full final page emits a bogus next link | Overfetch N+1 or use proper continuation tokens |
| Building cursor from the N+1 row | Skips the extra row between pages | Build cursor from **the last returned item** |
| Sorting only by `createdAt` with tied timestamps | Duplicate or skipped records | Add a unique tie-breaker |
| Dropping filters/sorts on next page | Mixed results or wrong order | Generate URLs from unified query context |
| Unbound cursor missing tenant/scope | Risk of reading unauthorized data | Sign/bind cursor and check authorization per page |
| Treating Base64 decoding as security | Metadata leaks and unsigned token tampering | Use opaque integrity-checked tokens; encrypt if sensitive |
| Promising exact totals on live data | UI/exports misinterpret counts | Omit total, mark estimated, or use snapshots |
| Returning 206 for ordinary paginated responses | Confuses HTTP Range with pagination | Return 200 for standard collection pages |
| Returning 404 for empty collections | Clients mistake empty data for missing endpoint | Return 200 with empty body and metadata |
| Forgetting CORS expose for Link | Browsers cannot read HTTP Link header | Expose header when browser clients need it |
| Building absolute next URLs from untrusted Host | Host poisoning, info leaks | Use trusted base URL or relative links |
| Public caching on private collections | Cross-tenant data leaks | Scope Cache-Control and cache keys |
| Client blindly forwarding auth tokens to any next URL | Credential leakage to foreign origins | Verify scheme/origin before following |

### Technical checklist

- [ ] **Total, deterministic sort order** with a unique tie-breaker.
- [ ] `limit` has default, min/max bounds, reject/clamp rules, and accurate metadata.
- [ ] `data`, `returned`, `hasNext`, `nextCursor`, and `links.next` never contradict each other.
- [ ] Tested **empty**, **short**, **full with more**, and **full final** pages.
- [ ] Next links preserve **filter/sort/limit** without requiring clients to edit cursors.
- [ ] `rel="next"` in HTTP Link appears only when a next page exists; body and header agree.
- [ ] Cursors are **opaque, tamper-proof, query- and permission-bound**, with clear TTLs and error codes.
- [ ] Clients recognize **stop** conditions, guard against URL/cursor cycles, and cap total requests.
- [ ] Chosen **offset vs. keyset** based on data churn, random-jump needs, and performance.
- [ ] Never promised snapshots or exact totals without backing mechanisms.
- [ ] Every next-page request authenticates and authorizes; caches and URLs leak no data.
- [ ] Spring/gateway/CORS and OpenAPI match production behavior accurately.
- [ ] Contract tests cover **N+1**, tied timestamps, filter changes, expired cursors, cross-tenant tokens, and concurrent writes.
- [ ] Monitored latency, DB load, cursor errors, 429s, pages per traversal, and anomalous link patterns.

**Key takeaway:** a complete collection API does more than return an array and a limit. It clearly communicates **what was returned, how to continue, and when to stop**. Reliable `next` signals, deterministic ordering, query/permission-bound cursors, and honest consistency guarantees let clients traverse collections safely without guessing or crossing scope boundaries.

### Reference materials

- **RFC 8288 — Web Linking:** HTTP `Link` header and `next`, `prev` relations.
- **RFC 9110 — HTTP Semantics:** GET, status codes, response content, and HTTP headers.
- **RFC 9111 — HTTP Caching:** cache keys, cache controls, and contextual responses.
- **OpenAPI Specification 3.1:** query parameters, response schemas, and response headers.
- **Spring Framework / Spring MVC:** controller mappings, URI builders, and MockMvc testing.
