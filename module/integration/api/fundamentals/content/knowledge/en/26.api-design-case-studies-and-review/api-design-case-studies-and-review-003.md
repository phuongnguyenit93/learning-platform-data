# Designing Query APIs with Filtering, Pagination, and Result Limits

## 1. Scenario: An Endpoint Returning Valid JSON Can Still Return the Wrong Dataset

An order-processing platform serves three consumers: a storefront app looking up store orders, warehouse staff fetching packing lists, and a reconciliation system aggregating periodic data. Initially the API exposes:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

[
  {"id":"ord_101","status":"READY"},
  {"id":"ord_102","status":"PACKING"}
]
```

Once order volume hits millions, the team adds `status`, `warehouseId`, `createdFrom`, `limit`, and `cursor`. The new release still returns `200 OK` with schema-valid JSON, yet incidents start piling up:

- Users in tenant B receive a few orders belonging to tenant A.
- Clients fetching "page 2" see an order duplicated from page 1 despite no network error.
- When multiple orders share the same `createdAt`, several orders are skipped.
- `limit=100000` overloads the database and gateway.
- A client switches `status` while reusing an old cursor and receives inexplicable results.
- Reconciliation assumes `hasMore: false` means it fetched **all** orders, while the query silently stopped at an internal cap.
- The app adds `sort=customerEmail` and inadvertently leaks sensitive data ordering.
- Origin API and SDK both compute "total orders", yet one counts before authorization and the other after.

**A list API does not merely promise a JSON array.** It promises **the right dataset** matching authorized scope, filter predicates, ordering, page size, continuation semantics, and published resource bounds.

The lesson **"Designing Query APIs with Filtering, Pagination, and Result Limits"** belongs to the **Comprehensive Case Studies and API Contract Review** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module builds foundations for designing APIs as **communication contracts between systems**, spanning request–response models, exchanged data, HTTP semantics, errors, versioning, compatibility, security, reliability, and performance. This lesson weaves those decisions into a single implementable and verifiable query API case study.

**Learning outcomes:**

1. Analyze consumer query needs and select appropriate filters, search, sorting, and projections.
2. Design a GET collection contract with clear **defaults, result limits, pagination, and validation errors**.
3. Build **cursor/keyset pagination** with total ordering, authorization protection, and query binding.
4. Choose appropriate consistency/snapshot guarantees when the dataset mutates between pages.
5. Review caching, privacy, abuse prevention, performance, and operational observability for queries.
6. Produce OpenAPI 3.1 specs, safe SQL/pseudocode, contract test matrices, and review criteria.

## 2. Analyzing Consumers Before Choosing Endpoints

Multiple workflows may call one API while needing **different datasets**.

| Consumer | Real question to answer | Required query capabilities |
| --- | --- | --- |
| Warehouse staff | "Latest READY orders at warehouse wh_17?" | `status`, `warehouseId`, chronological order, moderate page size |
| Customer support | "Orders for customer cust_42 in the last 30 days?" | Authorized `customerId`, time range, newest results |
| Operations manager | "How many SHIPPED orders per day?" | Aggregate endpoint/report, never download all orders to count client-side |
| Reconciliation batch | "Export all orders from last month as a snapshot?" | Export job, snapshot/filter semantics, pagination or file |
| Mobile app | "20 recent orders for the signed-in user?" | Lightweight projection, small cap, stable cursor |

If a warehouse worker only needs 20 orders to pack, returning 10,000 orders for client-side filtering wastes bandwidth and risks leaking out-of-scope data.

### 2.1. Intake design questions

- Who **owns the data**; are tenant/user derived from credentials or query params?
- Do consumers need **list summaries** or full resources?
- Must queries return stable results while records are inserted, updated, or deleted?
- Is filtering exact match, range-based, prefix text, or full-text search?
- Which sorts are genuinely needed? Can one consistent default order serve?
- What are maximum result volumes, per-item sizes, and expected call frequencies?
- Do clients read a single page, traverse several pages, or export everything?
- Does sensitive data require restricting search, filter, or sort permissions?
- Can consumers handle cursors, invalid/expired cursor errors, and mutating datasets?
- Must the system guarantee **snapshot** results or is a live feed acceptable?

### 2.2. Design goal: purposeful queries over "query everything"

Good design exposes **sufficient query expressiveness for supported workflows**, rather than turning the API into open SQL over the Internet. Every filter and sort needs clear semantics, validation, index/performance budgets, and access checks.

## 3. From Requirements to a GET Collection Contract

Choose the endpoint:

```http
GET /v1/orders?status=READY&warehouseId=wh_17&createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-12-01T00%3A00%3A00Z&sort=-createdAt,-id&limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

Response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "ord_410",
      "status": "READY",
      "warehouseId": "wh_17",
      "createdAt": "2026-11-25T10:30:00Z",
      "totalAmountMinor": 125000,
      "currency": "VND"
    },
    {
      "id": "ord_409",
      "status": "READY",
      "warehouseId": "wh_17",
      "createdAt": "2026-11-25T10:15:00Z",
      "totalAmountMinor": 97500,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 2,
    "hasMore": true,
    "nextCursor": "cursor_example_page_2"
  }
}
```

`nextCursor` here is a **placeholder value** for readability; production must generate opaque tokens protected per policy. Example data is synthetic, using no real tokens or customer names.

### Initial chosen contract

| Aspect | Illustrative decision | Rationale |
| --- | --- | --- |
| Collection | `GET /v1/orders` | Reads resource collection with no business side effects |
| Authorization | Bearer auth + tenant/object-level access | Prevents callers from reading across warehouses |
| Filters | `status`, `warehouseId`, `customerId`, `createdFrom`, `createdBefore` | Serves concrete tasks |
| Sort | `-createdAt,-id` default | Newest first with unique tie-breaker |
| Page size | Default 50; range 1 to 200 | Bounded payloads with hard cap |
| Pagination | Cursor, no offset exposed | Fits mutating datasets and scale |
| Response | `items` + `page` | Explicit continuation state |
| Consistency | Live keyset over committed reads visible at query time | Makes no false snapshot promise |
| Full-text search | Not opened on this endpoint yet | Avoids uncontrolled semantics and cost |
| Total count | `totalCount` omitted by default | Avoids expensive counts and leaks |
| Cache | `private, no-store` for user-scoped data | Prevents unintended storage |
| Bulk export | Dedicated workflow | Avoids forcing list endpoints to act as batch exports |

These caps are **hypothetical illustration parameters**, not universal standards.

## 4. Determining the Correct Result Set: Authorize First, Filter Second

Conceptually:

```text
S = All orders in the system
A = Orders the caller is authorized to read
F = Orders matching business filters
R = Orders in A ∩ F
P = A page selected from R in the published order
```

The result returned to the client is `P` — **never** selecting a page from `S` and then stripping orders outside `A`.

### Logical sequence

```mermaid
flowchart TD
    A[Request + credential] --> B[Authenticate and authorize collection access]
    B --> C[Derive tenant/object/field scope]
    C --> D[Validate filter, sort, limit, cursor]
    D --> E[Build authorized filtered query]
    E --> F[Apply deterministic order]
    F --> G[Apply cursor boundary and page limit + 1]
    G --> H[Project allowed response fields]
    H --> I[Build page metadata, return response]
```

In real implementations, validation and authorization may span layers; the invariant is **never letting out-of-scope data enter pagination or count construction**.

### Anti-example

```text
Wrong:
  SELECT all orders ORDER BY created_at DESC LIMIT 50
  filter unauthorized tenant in application memory

Consequences:
  - Users can receive empty pages despite valid orders on later pages.
  - hasMore and cursor are computed over unauthorized rows.
  - totalCount can disclose another tenant's scale.
  - Preventing leaks via logs/cache becomes very difficult.
```

**Limits and pagination must apply to the authorization-filtered set**, or use an equivalent mechanism proven to yield the exact same result.

## 5. Designing Typed, Task-Driven Filters

Query parameters in this example:

| Parameter | Type / semantics | Rule |
| --- | --- | --- |
| `status` | Single enum value `READY, PACKING, SHIPPED, CANCELLED` | Exact match; unknown values rejected |
| `warehouseId` | Authorized warehouse ID | Exact match; never disclose out-of-scope warehouses |
| `customerId` | Customer ID | Allowed only when caller has customer-lookup permission |
| `createdFrom` | Inclusive RFC 3339 timestamp | `createdAt >= createdFrom` |
| `createdBefore` | Exclusive RFC 3339 timestamp | `createdAt < createdBefore` |
| `sort` | Allowlisted string, default `-createdAt,-id` | Never accepts arbitrary SQL expressions |
| `limit` | Integer, default 50, max 200 | Never silently clamped |
| `cursor` | Server-issued opaque token | Bound to scope/filter/sort and TTL |

### 5.1. Exact match vs. text search

`status=READY` is an exact enum match. `customerName=an` could mean substring, prefix, case-insensitive, or full-text; left unspecified, consumers cannot predict matches. Name search likely belongs on `/orders/search` with dedicated semantics and stricter authorization.

### 5.2. Half-open time intervals

Use:

\[
createdAt \in [createdFrom,\ createdBefore)
\]

Example:

```text
createdFrom   = 2026-11-01T00:00:00Z  (inclusive)
createdBefore = 2026-12-01T00:00:00Z  (exclusive)
```

Adjacent periods never overlap on boundaries, provided clients and the server agree on timezone and precision.

### 5.3. Avoid `createdBefore=2026-11-30 23:59:59`

Timestamps can carry microseconds or nanoseconds, causing records after `23:59:59` to be skipped. **Exclusive upper bounds** eliminate that bug.

### 5.4. Dates and timezones

A query for "orders on Nov 27 in Vietnam" is not automatically equivalent to `2026-11-27T00:00:00Z` through the next UTC day. Convert the business-timezone day into UTC bounds, accounting for DST if applicable. Servers should accept RFC 3339 timestamps with explicit offsets, or define local date + timezone as distinct filters.

### 5.5. Capping time windows

You can enforce a cap such as `createdBefore - createdFrom <= 90 days` for interactive queries, directing longer spans to the export workflow. **This is an API policy** that must be published and tested, never silently truncated.

## 6. Combining Filters and Handling Empty Values

Suppose the request is:

```http
GET /v1/orders?status=READY&warehouseId=wh_17&createdFrom=2026-11-01T00%3A00%3A00Z HTTP/1.1
```

The contract should state:

```text
status = READY
AND warehouseId = wh_17
AND createdAt >= 2026-11-01T00:00:00Z
AND order is within the caller's authorized scope.
```

If the API later supports multiple statuses:

```http
GET /v1/orders?status=READY,PACKING HTTP/1.1
```

publish that `status=READY,PACKING` means **status in set** rather than a literal string, specifying whitespace, duplicates, and max element count. Do not silently accept comma-separated lists if the schema specifies a single enum.

### 6.1. Omitted filters and empty values

- `status` omitted: no status filter within permitted scope.
- `status=`: invalid input if the contract requires a non-empty enum.
- `status=null`: literal string `"null"`, not JSON `null`.
- `status=READY&status=PACKING`: require an explicit policy; this example **rejects duplicate singular parameters**.
- `status=ready`: rejected if enum is case-sensitive; do not silently lowercase unless documented.
- Unknown query keys: reject per policy rather than silently ignoring critical typos.

### 6.2. When filters match zero records

A valid request with zero matches returns `200 OK` with:

```json
{"items":[],"page":{"limit":50,"hasMore":false,"nextCursor":null}}
```

Do not return `404` simply because a valid collection query yields zero items. `404` applies to missing resources or routes; the collection resource itself exists.

### 6.3. Separating filter errors from unauthorized access

An unauthorized `warehouseId` can yield empty results or a permission/not-found error per published security policy. Never return messages revealing "this warehouse exists under another tenant" when the caller lacks permission to know.

## 7. Do Not Turn the Query API into Client-Controlled SQL

Map parameters via an explicit allowlist:

```text
Allowed filters:
  status, warehouseId, customerId,
  createdFrom, createdBefore

Allowed sort:
  "-createdAt,-id" (default)
  "createdAt,id"   (if explicitly supported)

Not allowed:
  sort=customerEmail
  where=status%3DREADY%20OR%201%3D1
  filter=arbitrary_sql_expression
  orderBy=someInternalDatabaseColumn
```

### 7.1. Why parameterized values alone are not enough

In SQL, **values** can bind as parameters, yet column names and sort directions must never be concatenated directly from user input. Map allowed field names to approved columns/expressions and build structured queries.

### 7.2. Permission to query a field differs from permission to view it

A consumer forbidden from viewing email addresses could still infer sensitive details via `customerEmail=...` filters or sorting by email. Field-level authorization must cover **filtering, searching, sorting, projection, counts, and error messages**, not only response bodies.

### 7.3. Block arbitrary probing of sensitive data

Filters can be abused as membership oracles — for instance, probing batches of email/phone IDs and distinguishing count=0 from count=1. Restrict queryable fields, purposes, quotas, and secure logging.

## 8. Deterministic Ordering So Pagination Never Skips

`ORDER BY created_at DESC` alone is insufficient. Multiple orders can share the exact same timestamp:

```text
ord_410 createdAt=2026-11-25T10:30:00Z
ord_409 createdAt=2026-11-25T10:15:00Z
ord_408 createdAt=2026-11-25T10:15:00Z
ord_407 createdAt=2026-11-25T10:15:00Z
```

If two requests hit different DB nodes, relative order among tied `createdAt` rows can shift. A cursor holding only a timestamp cannot distinguish `ord_409`, `ord_408`, and `ord_407`.

### Choosing a total order

```sql
ORDER BY created_at DESC, id DESC
```

Assuming `id` is unique and compares deterministically in the DB, `(created_at, id)` forms a distinguishing sort key. If text `id` collations vary, define stable comparison rules or use an appropriate technical tie-breaker key.

### Rules

- **Order must be deterministic** across the query scope.
- Include a unique tie-breaker.
- Cursors must encode enough position state to resume cleanly.
- If alternate sorts are permitted, every supported sort requires a tie-breaker and matching index/cost budget.
- Sorting by mutable fields (`status`, `updatedAt`) risks rows jumping across page boundaries; publish consistency expectations.

**Choose a useful default sort and keep it stable.** Do not force clients to understand meaningless internal columns, yet never promise "natural" database order.

## 9. Choosing Pagination: Offset or Cursor?

Two common approaches:

### 9.1. Offset / page number

```http
GET /v1/orders?limit=50&offset=5000 HTTP/1.1
```

Pros: easy for clients to grasp page 1, 2, 3; suitable for small, static, internal tables.

Cons: the DB may scan and discard many rows at deep offsets; inserts/deletes before the offset cause **duplicate or skipped results** across requests.

### 9.2. Cursor / keyset

```http
GET /v1/orders?limit=50&cursor=<opaque_cursor> HTTP/1.1
```

Pros: efficient with proper indexes; resumes from the last seen sort key instead of skipping N rows. Well suited to chronological feeds.

Cons: hard to jump directly to "page 17"; requires managing cursor lifecycle, expiry, filter binding, and consistency. Cursors do not inherently guarantee snapshots.

### Decision comparison

| Criterion | Offset | Cursor / keyset |
| --- | --- | --- |
| Arbitrary page jumps | Easier | Typically not direct |
| Large data, deep pages | Can be expensive | Usually good with aligned indexes |
| Concurrent inserts/deletes | Easily shifts positions | Less positional drift; does not eliminate all mutations |
| Sort requirements | Needs stable sort | Needs stable sort and seek bounds |
| Client style | Numbered-page UI | Feeds, infinite scroll, API integrations |
| Total page count | Needs accurate count | Typically no fixed page-number concept |
| Cursor security | Not needed | Requires token lifecycle and scope protection |

**Neither choice always wins.** This case chooses cursors because consumers traverse chronological lists over continuously mutating data.

## 10. Cursors Must Bind to Query State, Not Just Position

A valid cursor must hold enough state for the server to resume **position within the same result set**. Conceptually:

```json
{
  "version": 1,
  "queryFingerprint": "hash_of_normalized_filters_and_sort",
  "scopeBinding": "opaque_tenant_and_authorization_scope_binding",
  "last": {
    "createdAt": "2026-11-25T10:15:00Z",
    "id": "ord_409"
  },
  "issuedAt": "2026-11-27T08:00:00Z",
  "expiresAt": "2026-11-27T08:15:00Z"
}
```

**This JSON is conceptual only**, never sent raw as a public cursor. Production servers issue opaque, integrity-protected tokens (signed/MACed or referencing server state). Because **signing does not encrypt** payloads, keep sensitive data out or apply proper authenticated encryption.

### 10.1. What must a cursor bind to?

- API/contract version or token version.
- Normalized filter set.
- Sort order and tie-breaker.
- Tenant/principal scope per authorization policy.
- Last item's position on the page.
- Expiry and key ID/rotation metadata for signed tokens.
- Snapshot ID / high-water mark if the API promises snapshots.
- Optionally page-size policy if changing `limit` mid-traversal is disallowed.

### 10.2. Reject cursor reuse when filters change

```text
Page 1:
  status=READY, warehouseId=wh_17, limit=50
  → cursor K

Wrong Page 2:
  status=SHIPPED, warehouseId=wh_17, cursor=K

Expected:
  Reject cursor/query mismatch; never return a mixed dataset.
```

An API can require clients to resend filters/sort alongside the cursor, or encode the query inside the cursor and accept cursor-only next requests. **Pick one contract**; this example keeps query parameters identical (and `limit` unchanged for simplicity).

### 10.3. Cursors are not authorization tokens

Even when signed, the server must re-verify current permissions on every request. A previously issued cursor does not grant ongoing access after tenant membership is revoked.

## 11. Keyset Query: Fetching the Next Page in Descending Order

Assume this ordering:

```text
Page 1, limit=2:
  ord_410  2026-11-25T10:30:00Z
  ord_409  2026-11-25T10:15:00Z

Cursor after ord_409.

Page 2:
  ord_408  2026-11-25T10:15:00Z
  ord_407  2026-11-25T10:15:00Z
```

With `ORDER BY created_at DESC, id DESC`, the seek boundary is:

```sql
WHERE
  (
    created_at < :last_created_at
    OR (
      created_at = :last_created_at
      AND id < :last_id
    )
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

This snippet **illustrates only the cursor boundary**; real queries must also attach tenant/permission predicates, business filters, snapshot conditions, and parameterization.

### 11.1. Why less-than?

Under DESC sorting, items **after** the cursor have smaller sort keys. Under ASC sorting, the inequality flips. When sorting nullable fields or mixed directions, design seek predicates for total ordering with explicit null/collation behavior.

### 11.2. Fetching `limit + 1` to determine `hasMore`

With `limit=2`, fetch up to 3 rows:

- Return at most 2 in `items`.
- If a 3rd row exists, set `hasMore=true`.
- Build the cursor from **the last actually returned item**, not the 3rd row (which would otherwise be skipped).
- If no 3rd row exists, set `hasMore=false` and `nextCursor=null`.

**Never substitute `limit+1` for authorization.** Permissions must filter the set before applying page limits.

### 11.3. Empty page with `hasMore=true`?

When authorization filters run before pagination, running out of rows yields `items=[]` and `hasMore=false`. Post-fetch filtering that produces empty pages despite remaining rows indicates a broken design; never paper over it by looping across unauthorized pages.

## 12. `hasMore`, `nextCursor`, and `totalCount`: Distinct Meanings

Response:

```json
{
  "items": [],
  "page": {
    "limit": 50,
    "hasMore": false,
    "nextCursor": null
  }
}
```

Meaning of `hasMore=false` in this design: **no further items exist beyond the boundary in the result set observed by this query under the endpoint's consistency semantics**. It does not promise future orders will not be created.

### 12.1. `totalCount` is not mandatory

An exact count:

```json
{"totalCount": 1502387}
```

can trigger expensive full scans/aggregates, especially across permission joins, complex filters, or changing datasets. Here **we omit `totalCount` by default**. If UIs need counts:

- Provide a dedicated count endpoint with its own budget and permissions.
- Return an explicitly labeled approximate count.
- Use an async aggregate/report job.
- Compute exact counts against a designated snapshot when business rules demand accuracy.

### 12.2. Never compute `totalCount` before authorization

If a client may view 150 orders out of 1 million system-wide, `totalCount:1000000` leaks data. Counts must apply **authorized scope and filters**, or be omitted.

### 12.3. No "permanent last page" for live feeds

`hasMore=false` today does not prevent new orders tomorrow. Clients needing continuous incremental sync should use a contract-defined change feed, event stream, or webhook with watermarks/sequences rather than polling the list endpoint as an informal CDC protocol.

## 13. Lists Mutating Between Requests: Consistency Contracts Must Be Explicit

Order feeds rarely sit still. While a client reads page 1, new orders arrive, statuses change, or orders are cancelled.

### 13.1. New orders arrive ahead of the cursor

Suppose sort is `-createdAt,-id` and page 1 returned newest orders down to `ord_409`. Before page 2 is requested, `ord_411` is created with a newer `createdAt`.

```text
T1: page 1 → [ord_410, ord_409], cursor after ord_409
T2: create ord_411 (newer than ord_410)
T3: page 2 → [ord_408, ord_407]

ord_411 does not appear in the ongoing traversal.
```

That can be **acceptable for live forward pagination**. Clients wanting newer orders should **start a fresh query** or use a change feed, never expecting an existing cursor to walk backward to the head.

### 13.2. Orders change status after page 1 was read

If filtering `status=READY` and an order transitions `PACKING → READY` between pages, it may appear later even though it wasn't eligible earlier. Conversely, `READY → PACKING` can make it vanish from remaining pages.

**Positional cursor stability does not freeze set membership.** Especially when filtering by mutable statuses, clients must not assume "traversing all live pages" exports a point-in-time dataset.

### 13.3. Can the sort key itself mutate?

`createdAt` is generally immutable after creation, making it suitable for seek pagination. Sorting by `updatedAt` lets rows jump across cursor boundaries on edit, causing duplicates or omissions. If exposing `sort=-updatedAt,-id`, document expected drift or provide snapshots.

### 13.4. Offsets and cursors offer different guarantees

Offset pagination drifts when rows are inserted at the head; keyset paging reduces drift from pre-cursor inserts. Still, when rows are deleted, filters/sort keys mutate, or queries hit lagging replicas, keyset paging alone does not give strict historical snapshots.

## 14. Choosing Live, High-Water Mark, or Snapshot

Three models provide distinct guarantees:

| Model | Meaning | Best suited for |
| --- | --- | --- |
| **Live keyset** | Each page queries currently visible data, continuing past cursor position | List UIs, infinite scroll, feeds tolerant of mutation |
| **High-water bound** | Captures an upper key bound upfront to exclude newer records from the traversal | Blocking post-start inserts in certain append-only models |
| **True snapshot** | Every page reads a consistent logical version of the dataset | Reconciliation, exact exports, regulatory reports |

### 14.1. High-water marks do not create snapshots on their own

Suppose page 1 records `maxCreatedAt` and `maxId` to exclude newer orders. That blocks new inserts after the mark. Yet older orders can still change status from `READY` to `SHIPPED` or be deleted; later pages still shift.

**Closing the upper time bound does not freeze contents.** Evaluate whether filter/sort fields are immutable, whether mutations/deletions happen, and actual isolation levels.

### 14.2. True snapshots require supporting infrastructure

Design options include:

- Short-lived database snapshot/isolation tokens (watch long-running transaction costs).
- Materialized result sets or ID lists with TTL and authorization.
- Export jobs capturing point-in-time datasets into files or dedicated snapshot collections.
- Event-sourced/ledger projections queried at a specific version/watermark if supported.

Snapshots incur storage, version-retention, and expiry overhead. Never promise "zero omissions/duplicates across a period" using only a positional cursor.

### 14.3. Choice in this case study

`GET /v1/orders` uses **live keyset** for UI and interactive queries. The API publishes:

> Each page reflects orders within the caller's authorized scope visible at the time that page is queried. Cursors advance in `createdAt DESC, id DESC` order. Multi-page results do not form a consistent snapshot when orders are modified, deleted, or change status. For complete reconciliation exports, use the export workflow.

This is a **testable commitment**, far clearer than saying "stable pagination", which invites overinterpretation.

## 15. Cursor Tokens: Lifecycle, Security, and Documented Errors

Treat every cursor as **untrusted client input**, even when issued by your own server.

### 15.1. Error categories

| Case | Sample contract | Recovery path |
| --- | --- | --- |
| Unparseable / wrong version cursor | `400` + `INVALID_CURSOR` | Start a new query |
| Tampered cursor or bad signature | `400` + `INVALID_CURSOR` | Do not disclose token contents |
| Expired cursor | `400` + `CURSOR_EXPIRED` | Restart against current data |
| Valid cursor, mismatched filter/sort | `400` + `CURSOR_QUERY_MISMATCH` | Keep original filters or start new query |
| Cursor scope no longer authorized | `403`/`404` per privacy policy, or non-disclosing cursor error | Re-authenticate / update permissions if valid |

**Using `400` and these error codes is a contract choice**, not an HTTP standard rule for cursors. Another API might choose `422` consistently. Avoid misusing `410 Gone` for cursors as if they were deleted resource URIs unless the contract genuinely models them as resources.

### 15.2. Reference error

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-cursor",
  "title": "Pagination cursor is not valid",
  "status": 400,
  "code": "CURSOR_QUERY_MISMATCH",
  "detail": "Restart the query or reuse the original filters."
}
```

`code` and `invalidParams` are Problem Details extension members, not universal mandatory fields. Do not echo full URLs, bearer tokens, or raw customer identifiers in errors.

### 15.3. Token protection

- Never accept unauthenticated/unsigned cursors if tampering could alter `tenantId`, seek position, or scope.
- When using MACs/signatures, include key ID/version for rotation.
- Signing **does not hide contents** of plain base64 payloads; omit PII or apply proper encryption + integrity.
- Cap cursor length, payload depth, and verification cost.
- Never log raw cursor tokens; log error codes and safe hashes/correlation IDs if needed.
- Never grant access based on a valid cursor; reauthorize every request.
- Enforce real expiration and document restart behavior.
- Avoid binding cursors rigidly to client IP if it breaks mobile/roaming clients unnecessarily.

### 15.4. Binding cursors to queries

Here, clients must resend `status`, `warehouseId`, `createdFrom`, `createdBefore`, `sort`, and `limit` with identical normalized meaning. The cursor carries a fingerprint of that set; changing any condition that alters the dataset or seek semantics triggers a mismatch error.

## 16. Result Limits Are Contract Constraints and Resource Protections

In this case:

```text
limit omitted  → default 50
limit=1        → valid
limit=200      → valid maximum
limit=0        → 400 INVALID_LIMIT
limit=-5       → 400 INVALID_LIMIT
limit=201      → 400 INVALID_LIMIT
limit=abc      → 400 INVALID_LIMIT
limit=10.5     → 400 INVALID_LIMIT
limit=         → 400 INVALID_LIMIT
duplicate limit → 400 DUPLICATE_PARAMETER
```

Some systems **clamp** `limit=10000` down to 200, which can be valid if explicitly published. However, **never silently clamp** while echoing `limit=10000` in metadata so the client assumes it received everything requested. This case chooses to **reject** out-of-range values and document the max in docs/errors.

### 16.1. `limit` is a maximum item count, not a guaranteed count

`limit=50` means up to 50 items, not always 50. If 7 items remain past the cursor, return 7 with `hasMore=false`. Returning 0 items out of 50 candidates because post-pagination auth stripped all 50 is an implementation bug, not a valid empty page.

### 16.2. Layered limits

| Limit | Sample policy | Why |
| --- | --- | --- |
| Page size | `1..200`, default 50 | Bounds payload size and CPU |
| Interactive time range | Max 90 days | Prevents overly broad scans |
| Filter value count | If multi-select added, max 10 | Blocks query fan-out |
| Request URL length | Published gateway/environment cap | Prevents oversized query strings |
| Query execution deadline | e.g., 3 seconds at app layer | Prevents DB resource exhaustion |
| Response size budget | e.g., 1 MiB for list summaries | Protects network and clients |
| Rate limit | Per token/app/tenant and cost class | Fairness and abuse protection |
| Cursor TTL | e.g., 15 minutes | Bounds seek context lifetime |
| Export quota | Jobs and bytes per period | Keeps bulk extraction off GET |

Numbers are **hypothetical case parameters**, calibrated to actual workloads and consumers. If 200 items could exceed the byte budget, design **bounded item summaries**, projections, or lower caps; never truncate JSON mid-stream and report success.

### 16.3. Never silently stop at an internal cap and report "no more results"

If the backend caps traversal at 10,000 rows without documenting it, never return `hasMore=false` after row 10,000 while matching data remains. Return an explicit error/traversal limit, direct callers to the export workflow, or require tighter filters upfront.

### 16.4. Do not use `413` for "response too large"

In HTTP, `413 Content Too Large` applies to **request content** the server refuses to process. A backend guarding against oversized **responses** should enforce query/projection caps early and pick appropriate errors/policies rather than misusing `413`.

## 17. Item Size, Projections, and Extensible Fields

An order can contain hundreds of line items, addresses, payment metadata, and history. Returning full resources in collection GETs can push `limit=50` to several megabytes.

### 17.1. Summary representation for lists

```json
{
  "id": "ord_410",
  "status": "READY",
  "warehouseId": "wh_17",
  "createdAt": "2026-11-25T10:30:00Z",
  "totalAmountMinor": 125000,
  "currency": "VND"
}
```

Full order details belong on `GET /v1/orders/{id}` after authorization. Omit emails, shipping addresses, card details, and full line-item arrays from default collection summaries.

### 17.2. Should `fields`/`include` be supported?

Some APIs allow:

```http
GET /v1/orders?fields=id,status,createdAt&limit=50 HTTP/1.1
```

Supporting sparse fieldsets requires defining:

- Allowlist of selectable fields and per-field permissions.
- Whether structural or pagination fields can be omitted.
- Caps on field/expansion count, depth, and N+1 queries.
- How cache keys and ETags vary with projection.
- Whether cursors bind to projection and whether fields may change mid-traversal.
- Whether unknown fields are rejected or ignored.
- Whether nested resources can be included vs. requiring detail GETs.

**This case intentionally omits `fields` from v1** to avoid premature complexity. Add projections only when concrete consumer use cases and performance/security tests justify them — never "future-proof" by accepting arbitrary field names.

## 18. Designing SQL / Query Plans for Correctness and Performance

Illustrative SQL-like pseudocode (adapt per DB engine) when `warehouseId`, `status`, and time bounds are given:

```sql
SELECT
  o.id,
  o.status,
  o.warehouse_id,
  o.created_at,
  o.total_amount_minor,
  o.currency
FROM orders AS o
WHERE o.tenant_id = :verified_tenant_id
  AND o.warehouse_id = :warehouse_id
  AND o.status = :status
  AND o.created_at >= :created_from
  AND o.created_at < :created_before
  AND EXISTS (
    SELECT 1
    FROM warehouse_access AS wa
    WHERE wa.tenant_id = o.tenant_id
      AND wa.warehouse_id = o.warehouse_id
      AND wa.principal_id = :verified_principal_id
      AND wa.can_read_orders = TRUE
  )
  AND (
    :first_page = TRUE
    OR o.created_at < :cursor_created_at
    OR (
      o.created_at = :cursor_created_at
      AND o.id < :cursor_id
    )
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_size_plus_one;
```

**This example is limited**: it assumes all filters are present and `warehouse_access` models permissions. Do not treat it as universally optimal or secure as written. In production:

- Assemble queries from allowlisted optional predicates instead of concatenating raw input.
- Bind values via parameters; never interpolate `status`/`warehouseId` as SQL expressions.
- Even with DB row-level security, enforce API policies and test actual execution paths.
- Evaluate indexes and query plans against realistic data distributions, not syntax alone.
- Derive tenant/principal strictly from trusted credentials.
- Reauthorize each request in case permissions change between pages.
- Verify column types, timezones, timestamp precision, and ID collations.

### 18.1. Aligning indexes with real queries

Suggested index for a frequent query shape:

```sql
CREATE INDEX idx_orders_tenant_wh_status_created_id
ON orders (
  tenant_id,
  warehouse_id,
  status,
  created_at DESC,
  id DESC
);
```

This is a **benchmark candidate**, not a silver bullet. When consumers omit `warehouseId` or `status`, this column order may not serve efficiently. Separate indexes for `customerId` workflows or stricter query-combination rules may be needed.

### 18.2. Permission joins and indexes

Filtering permissions across many-to-many tables can bloat query plans. Measure rows examined, join cardinality, page latency, and index selectivity on production-like data — **never drop permission filters for speed**.

### 18.3. Keyset paging is not automatically cheap

Unindexed text filters or computed sorts still scan heavily even with keyset cursors. Comparing offset vs. keyset without inspecting query plans is insufficient.

### 18.4. Avoiding N+1 response assembly

Fetching 50 orders and then running per-order queries for line items, customers, or warehouses spawns hundreds of round-trips. Keep collection summaries self-contained and bound/batch any allowed expansions.

## 19. Cursors and Nulls, Precision, and Collation

Designs that pass small tests can fail on edge cases.

### 19.1. Mismatched timestamp precision

If the DB stores microseconds while the cursor serializes timestamps to seconds, distinct rows collapse onto one boundary, causing skips or duplicates. Cursors must preserve **exact sort-key precision used in comparisons**, or use a monotonic tie-breaker with stable ordering.

### 19.2. Text ID comparisons

Lexical order for string IDs `ord_9` and `ord_10` differs from numeric order. That is fine if numeric order is not promised, provided the cursor and SQL apply the **exact same comparison/collation**. Never serialize string IDs and decode/compare under different rules.

### 19.3. Nullable sort fields

Sorting by `shippedAt` encounters `null` for unshipped orders. Define nulls-first/nulls-last explicitly and build seek predicates covering nulls accurately. `shippedAt < :last_shipped_at` alone breaks around nulls.

### 19.4. Locale-sensitive sorting

Sorting customer names under linguistic collations can shift across DB/ICU upgrades. For long-lived cursors or multi-region DBs, enforce consistent collations/indexes or disallow unstable sorts.

## 20. Never Conflate Search and Filtering

**Filtering** narrows results using typed predicates with exact semantics: `status=READY`, `warehouseId=wh_17`.

**Search** may rank by relevance, stem words, handle Vietnamese diacritics, tolerate typos, or match prefixes/substrings. Exposing `q=hang dep` requires defining:

- Tokenization, Unicode normalization, diacritic/case folding.
- Searched fields and field-level lookup permissions.
- Exact, prefix, substring, or relevance matching rules.
- Score sorting and tie-breaking for equal scores.
- Score/index stability during index updates.
- Whether cursors bind to index versions or search-after tokens.
- Search timeouts, query length caps, and dedicated quotas.
- Distinguishing zero matches from search-backend unavailability.

**In this case**, stick to GET collection with allowlisted filters and stable sorting without arbitrary `q`. When search is needed, design a dedicated contract and test relevance, privacy, and cursor behavior against the search index.

### 20.1. When to use POST search

Complex nested AND/OR trees, long ID lists, or sensitive query terms best kept out of URLs may warrant `POST /v1/orders/search` with a JSON body, validation, and separate limits. Note:

- POST search remains logically read-only if designed that way, yet HTTP `POST` is **not safe/cacheable like GET**.
- Do not expect intermediaries to cache POST search.
- Sensitive body data **can still leak into logs** if request-body logging is misconfigured.
- Cursors must bind to the full canonical query body and scope.
- Switching to POST does not fix missing indexes.

Do not switch to POST merely out of preference for JSON bodies when filters are simple and URLs stay clean.

## 21. HTTP Errors and Recovery Guidance for Query Consumers

An integration API must distinguish invalid client input from transient backend unavailability.

| Scenario | Sample contract status | Error code / recovery |
| --- | --- | --- |
| Non-integer `limit` or `> 200` | `400 Bad Request` | `INVALID_LIMIT`; use `1..200` |
| `createdFrom >= createdBefore` | `400` | `INVALID_TIME_RANGE` |
| Time range > 90 days | `400` | `TIME_RANGE_TOO_WIDE`; narrow range or export |
| `status` outside enum | `400` | `INVALID_FILTER_VALUE` |
| Unknown query parameter | `400` | `UNKNOWN_QUERY_PARAMETER` |
| Unsupported `sort` | `400` | `UNSUPPORTED_SORT` |
| Invalid signature / expired / mismatched cursor | `400` | `INVALID_CURSOR` / `CURSOR_EXPIRED` / `CURSOR_QUERY_MISMATCH` |
| Missing credentials | `401 Unauthorized` | Authenticate and send valid credentials |
| Unauthorized endpoint or scope | `403 Forbidden` or `404` concealment per policy | Leak no extra metadata |
| Quota exceeded | `429 Too Many Requests` | Backoff / respect `Retry-After` if present |
| Query backend overloaded / unavailable | `503 Service Unavailable` | Safe retry with backoff |
| Zero items match valid query | `200 OK`, `items=[]` | Normal outcome |
| Unchanged conditional GET cache | `304 Not Modified` when supported | Reuse scoped cached representation |

Rejecting invalid queries can alternatively use `422 Unprocessable Content`. This case **chooses `400`** for query validation; consistency matters more than arguing over a single mandatory code.

### 21.1. Clear field-level error example

```http
GET /v1/orders?limit=500 HTTP/1.1
Authorization: Bearer <access_token>
```

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-query",
  "title": "Invalid query parameter",
  "status": 400,
  "code": "INVALID_LIMIT",
  "invalidParams": [
    {
      "name": "limit",
      "in": "query",
      "reason": "Must be an integer between 1 and 200."
    }
  ]
}
```

`code` and `invalidParams` are RFC 9457 extension fields, not mandatory across all HTTP errors. Never echo full URLs, bearer tokens, or raw customer identifiers in errors.

### 21.2. Query timeouts must never return a fake `hasMore=false`

If the DB query times out, never return `200` with `items=[]`, which misleads clients into thinking zero orders exist. Return a documented failure/partial-outcome error without leaking SQL or internal structure.

### 21.3. Never use `206` to mean "one page of results"

Each paginated JSON page is a **contract representation of a query page**, not an HTTP byte-range transfer. Return `200 OK`, never `206 Partial Content` simply because `hasMore=true`. `206` belongs to Range request semantics.

## 22. Security and Privacy Across the Entire Query Path

Collection endpoints expose a broader leakage surface than single-resource `GET /orders/{id}`.

### 22.1. Object- and collection-level authorization

- Verify token `issuer`, `audience`, expiry, and scopes.
- Derive tenant from trusted credentials, never from query `tenantId`.
- Confirm caller access to the requested **collection**, warehouse, or customer scope.
- Apply authorization predicates in the DB/authoritative path prior to paging/counting.
- Re-check permissions on **every paginated request**; cursors are not access passes.
- If access is revoked between pages, subsequent requests must return zero unauthorized data.

### 22.2. Field-level authorization, search oracles, and count leaks

Even when `email` is absent from response bodies, filtering `email=secret@example.test` and returning 0 vs. 1 rows discloses **customer existence**. Sorting on sensitive fields likewise leaks relative ordering. Restrict filters, search, sorting, projections, and counts by permission.

### 22.3. Cursors, URLs, and logs

Query strings show up in browser histories, logs, analytics, proxies, and referrers. Never pass tokens, passwords, or unnecessary sensitive data in URLs. If searching PII is required, prefer a dedicated POST body endpoint with strict logging controls.

### 22.4. Cross-tenant pagination attacks

A tester may take tenant A's cursor and replay it with tenant B's credentials. The server must reject or safely isolate per policy — **never returning tenant A's next page**. Do not rely on cursor signatures alone; bind scope and reauthorize.

### 22.5. Mitigating query abuse

- Rate-limit by verified caller/app/tenant and endpoint cost.
- Throttle excessive concurrent heavy queries.
- Bound filter value counts, time windows, cursor sizes, and payload/response bytes.
- Disallow arbitrary filtering/sorting on unindexed or PII columns.
- Monitor query timeouts, rows examined, and hot partitions.
- Distinguish `429` quota throttling from `503` platform unavailability per contract.
- Prevent user A from exhausting a global limiter that starves tenant B.

## 23. Caching, ETags, and Pagination Variants

GET queries may use HTTP caching when policies allow. However, personal data and order statuses are generally unsuitable for shared caches.

Here the response uses:

```http
Cache-Control: private, no-store
```

`no-store` instructs HTTP caches not to persist the message; `private` reinforces classification, though `no-store` is the stronger storage restriction. Production settings depend on data classification and performance requirements.

### 23.1. Private caching with revalidation

Another endpoint could use `Cache-Control: private, no-cache` paired with proper ETags and conditional GETs:

```http
GET /v1/orders?status=READY&limit=50 HTTP/1.1
If-None-Match: "query-variant-v7"
Authorization: Bearer <access_token>
```

Authorize before returning `304`. ETags belong to the **selected representation**: filters, sort, cursor, projection, tenant/permissions, and data version all affect the representation. Never reuse one page's or user's ETag to issue a false `304` for another.

### 23.2. Cache keys must never drop query parameters

If a gateway caches by `/v1/orders` while ignoring `status`, `cursor`, `limit`, or authorization scope, it will serve wrong pages or leak cross-tenant data. Never assume adding `Vary: Authorization` alone solves custom caching; verify gateway/CDN behavior, especially for authenticated responses.

### 23.3. Never cache error responses carelessly

`401`/`403`/`404` responses change when permissions or resources change. Cache errors only with strict HTTP/privacy alignment so user A's authorization failure never breaks user B. For sensitive endpoints, `no-store` on error responses is a clean default.

## 24. When Users Need All Data, Do Not Abuse List Endpoints

A reconciliation consumer needs **all orders from last month**:

```text
GET /v1/orders?createdFrom=...&createdBefore=...&limit=200
→ loops thousands of pages
→ underlying data mutates
→ cursors occasionally expire
→ cannot prove period completeness
```

This signals the need for a **dedicated export workflow or bulk query**.

### Example workflow

```http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-intent-901
Content-Type: application/json

{
  "createdFrom": "2026-11-01T00:00:00Z",
  "createdBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_export_901
Content-Type: application/json

{"operationId":"op_export_901","state":"QUEUED"}
```

The consumer polls the operation, waits for `SUCCEEDED`, and downloads the file via an authorized/TTL-bounded URL per contract.

### Exports require a different contract than lists

- Defined snapshot or business watermark.
- Range validation, quotas, size limits, and concurrent-job caps.
- Idempotency/retries, deadlines, cancellation, and retention.
- Format/encoding, column schemas, and versioning.
- Authorization at job creation, status reads, and file download.
- Sensitive-data encryption if required, auditing, and expiry lifecycles.
- Row counts and checksums when reconciliation requires integrity checks.
- Never report `SUCCEEDED` before the file is finalized and downloadable.

**Page N of a live list is not a slice of a snapshot export.**

## 25. Guiding Consumers to Paginate Safely

A consumer might iterate like this:

```typescript
type Page<T> = {
  items: T[];
  page: {
    limit: number;
    hasMore: boolean;
    nextCursor: string | null;
  };
};

async function fetchAllVisiblePages<T>(
  fetchPage: (cursor: string | null) => Promise<Page<T>>,
  maxPages: number
): Promise<T[]> {
  const results: T[] = [];
  let cursor: string | null = null;

  for (let i = 0; i < maxPages; i++) {
    const response = await fetchPage(cursor);
    results.push(...response.items);

    if (!response.page.hasMore) {
      return results;
    }

    if (!response.page.nextCursor) {
      throw new Error("API contract violation: hasMore without cursor");
    }

    cursor = response.page.nextCursor;
  }

  throw new Error("Page budget exceeded; do not assume results are complete");
}
```

**This code illustrates small bounded traversal**, not a production export solution. Real consumers must also:

- Keep filters, sort, and limit identical across pages.
- Retry GETs with backoff/deadlines and handle authorization errors.
- Handle `CURSOR_EXPIRED` by restarting or using a dedicated workflow — **never blindly stitching two disjoint traversals**.
- Stop safely on quota/timeout and checkpoint if supported.
- Bound memory by streaming/processing pages instead of buffering everything in RAM.
- Deduplicate by resource ID when live lists allow drift, without claiming complete capture.
- Never trust cursors from untrusted sources, log them, or use them as credentials.
- Never treat live pagination as a guaranteed full export.

### 25.1. Guarding against stuck cursor loops

If a server bug returns the same `nextCursor` across pages with `hasMore=true`, SDKs can loop infinitely. Clients need page budgets/deadlines, and contract tests should catch non-advancing cursors. On live feeds, an item may legitimately reappear on edits, yet **repeatedly returning the exact same cursor without progress** indicates a bug.

## 26. OpenAPI 3.1 Specification: Complete Lesson-Level GET Collection Contract

A compact spec capturing all chosen decisions:

```yaml
openapi: 3.1.0
info:
  title: Orders Query API
  version: 1.0.0
  description: >
    Query authorized order summaries using allowlisted filters
    and opaque cursor pagination. Pages are live, not snapshots.
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    get:
      operationId: listOrders
      summary: Query orders the caller is authorized to read
      description: >
        Filters are combined with AND and authorization is applied
        before pagination. A live cursor does not guarantee a
        consistent snapshot across multiple requests.
        A time range, when used, must include both createdFrom
        and createdBefore and span at most 90 days.
      security:
        - bearerAuth: []
      parameters:
        - in: query
          name: status
          required: false
          description: Exact, case-sensitive status filter
          schema:
            type: string
            enum: [READY, PACKING, SHIPPED, CANCELLED]
        - in: query
          name: warehouseId
          required: false
          description: Filter to authorized warehouse
          schema:
            type: string
            minLength: 1
            maxLength: 128
        - in: query
          name: customerId
          required: false
          description: Requires authority to query customer scope
          schema:
            type: string
            minLength: 1
            maxLength: 128
        - in: query
          name: createdFrom
          required: false
          description: Inclusive RFC 3339 timestamp in a paired range
          schema:
            type: string
            format: date-time
        - in: query
          name: createdBefore
          required: false
          description: Exclusive RFC 3339 timestamp in a paired range
          schema:
            type: string
            format: date-time
        - in: query
          name: sort
          required: false
          description: Only the default stable ordering is supported
          schema:
            type: string
            enum: ["-createdAt,-id"]
            default: "-createdAt,-id"
        - in: query
          name: limit
          required: false
          description: Number of items per page, not total results
          schema:
            type: integer
            minimum: 1
            maximum: 200
            default: 50
        - in: query
          name: cursor
          required: false
          description: >
            Opaque, expiring token returned as nextCursor.
            Reuse with the same filters, sort and limit.
          schema:
            type: string
            minLength: 1
            maxLength: 4096
      responses:
        "200":
          description: >
            Authorized, filtered page ordered by createdAt DESC
            then id DESC. Empty collection yields an empty items array.
          headers:
            Cache-Control:
              description: Sensitive user-scoped results are not stored
              schema:
                type: string
              example: private, no-store
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/OrdersPage"
              examples:
                readyOrders:
                  summary: First page with a continuation cursor
                  value:
                    items:
                      - id: ord_410
                        status: READY
                        warehouseId: wh_17
                        createdAt: "2026-11-25T10:30:00Z"
                        totalAmountMinor: 125000
                        currency: VND
                    page:
                      limit: 2
                      hasMore: true
                      nextCursor: cursor_example_page_2
                empty:
                  summary: No matching orders
                  value:
                    items: []
                    page:
                      limit: 50
                      hasMore: false
                      nextCursor: null
        "400":
          description: Invalid filter, limit, sort, time range or cursor
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "401":
          description: Authentication required
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "403":
          description: Not authorized to query this scope
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "429":
          description: Contract-defined quota exceeded
          headers:
            Retry-After:
              description: Present when supported by throttling policy
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "503":
          description: Query service temporarily unavailable
          headers:
            Retry-After:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderSummary:
      type: object
      required:
        - id
        - status
        - warehouseId
        - createdAt
        - totalAmountMinor
        - currency
      properties:
        id:
          type: string
        status:
          type: string
          enum: [READY, PACKING, SHIPPED, CANCELLED]
        warehouseId:
          type: string
        createdAt:
          type: string
          format: date-time
        totalAmountMinor:
          type: integer
          minimum: 0
        currency:
          type: string
          pattern: "^[A-Z]{3}$"
      additionalProperties: true
    PageMetadata:
      type: object
      required: [limit, hasMore, nextCursor]
      properties:
        limit:
          type: integer
          minimum: 1
          maximum: 200
        hasMore:
          type: boolean
        nextCursor:
          type: [string, "null"]
          minLength: 1
      additionalProperties: false
    OrdersPage:
      type: object
      required: [items, page]
      properties:
        items:
          type: array
          maxItems: 200
          items:
            $ref: "#/components/schemas/OrderSummary"
        page:
          $ref: "#/components/schemas/PageMetadata"
      additionalProperties: false
    Problem:
      type: object
      required: [type, title]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        code:
          type: string
        invalidParams:
          type: array
          items:
            type: object
            properties:
              name:
                type: string
              in:
                type: string
                enum: [query]
              reason:
                type: string
      additionalProperties: true
```

### 26.1. Rules OpenAPI does not automatically enforce

The YAML above does not itself guarantee:

- Which tenant the token belongs to or which warehouses/customers it may read.
- Rejection of duplicate query parameters and unknown keys.
- Pairing of `createdFrom`/`createdBefore` and the 90-day max span.
- Rejecting out-of-range `limit` instead of framework auto-clamping.
- Cursor signing, 15-minute expiry, and query fingerprint binding.
- `hasMore` matching a `(limit+1)`th authorized row.
- Sort-key comparisons at accurate precision and collation.
- `200` returning authoritative data; backend errors never converted into empty arrays.
- Gateway/CDN rate limits and caching matching expectations.
- Queries not leaking PII into logs or metric labels.

These require **prose documentation, runtime code, and contract tests**. Schema keywords can express more constraints where suitable, yet OpenAPI cannot replace business and authorization logic.

### 26.2. A schema detail: `PageMetadata`

`nextCursor` allows `null`. When `hasMore=false`, the contract expects `nextCursor=null`; when `hasMore=true`, a token is required. JSON Schema `if/then` can express that coupling, or application tests can assert it directly. **Validating each field's type in isolation is not enough** to enforce the invariant.

### 26.3. Documented defaults must execute at runtime

`default: 50` and `default: "-createdAt,-id"` are schema hints. The server must actually apply 50 and that sort when omitted; code generators and validators handle `default` differently. Tests omitting `limit` and `sort` are mandatory.

### 26.4. Statuses 200/400/429/503 do not cover everything

A public edge can return `502`/`504`, or drop connections mid-flight. Consumers must handle unlisted HTTP/network failures gracefully, never treating a timeout as proof that pagination reached the end.

## 27. Provider Pseudocode: Input-to-Page Pipeline

Pseudocode intentionally highlighting trust boundaries:

```text
function listOrders(request):
    identity = authenticateBearer(request)
    authorize(identity, "orders:list")

    query = parseAndValidateQuery(
        allowedKeys = {
            status, warehouseId, customerId,
            createdFrom, createdBefore, sort, limit, cursor
        },
        rejectDuplicateScalarKeys = true,
        rejectUnknownKeys = true
    )

    limit = query.limit ?? 50
    requireIntegerInRange(limit, 1, 200)

    sort = query.sort ?? "-createdAt,-id"
    require(sort == "-createdAt,-id")

    if query.createdFrom or query.createdBefore:
        require(both present)
        require(valid RFC3339 timestamps)
        require(createdFrom < createdBefore)
        require(range <= 90 days)

    scope = deriveAuthorizedTenantAndResourceScope(identity)
    requireCanQueryFilters(scope, query)

    normalizedQuery = canonicalize(
        allowed filters, sort, limit,
        contract/version semantics
    )

    if query.cursor exists:
        state = decodeAndVerifyOpaqueCursor(query.cursor)
        requireNotExpired(state)
        requireMatchesQueryAndScope(state, normalizedQuery, scope)
        seek = state.lastSortPosition
    else:
        seek = none

    rows = db.query(
        tenantScope=scope.tenant,
        authorizedWarehouses=scope.allowedWarehouses,
        customerScope=scope.customerPolicy,
        filters=query.filters,
        seek=seek,
        sort=(createdAt DESC, id DESC),
        limit=limit + 1
    )

    hasMore = rows.count > limit
    visible = rows.take(limit)
    items = projectAuthorizedSummaryFields(visible, scope)

    nextCursor = null
    if hasMore:
        nextCursor = signOrStoreCursor(
            query=normalizedQuery,
            scope=scope,
            lastSortPosition=visible.last.sortKey,
            expiry=now + 15min
        )

    return 200 {
        items: items,
        page: {limit: limit, hasMore: hasMore, nextCursor: nextCursor}
    }
```

**This pseudocode is illustrative**, not runnable directly. A real implementation must handle:

- If `visible` is empty yet `hasMore=true`, that signals a data/filter/policy bug because no last item exists to derive a sort key.
- Enforce authorization **inside the DB query** or equivalent guarantee; post-fetch projection never substitutes for row-level authorization.
- If field-level permissions hide a required response field, define a distinct representation or reject rather than violating the schema.
- Query timeouts/cancellations and DB failures must never turn into `200 []`.
- Cursor signing failures must never emit `hasMore=true` with `nextCursor=null`.
- DB read consistency and replica routing must match the published live-paging contract.
- Correlation IDs/logs must not record raw cursors, tokens, or customer details.
- Handle unexpected DB enums/fields per contract version without crashing uncontrollably.
- Query builders must avoid interpolating raw field names into SQL.

### 27.1. Where contract requirements are verified

| Step | Essential assertion |
| --- | --- |
| Authentication | Token valid for API audience/issuer and unexpired |
| Authorization | Scope/tenant/object/field/filter permissions |
| Query parsing | Known keys, valid scalar/array types, duplicate policy |
| Business validation | Time ranges, status enums, filter combinations |
| Cursor verification | Integrity, expiry, binding, forward progress |
| Database selection | Auth scope and filters applied before limit |
| Ordering | Stable total sort, proper tie-breaker |
| Page generation | maxItems, limit+1, hasMore/nextCursor |
| Serialization | JSON schema, privacy, headers |
| Observability | Properly classified metrics/logs, no PII leaked |

## 28. Performance Budgets and Query Execution Plans

An API can satisfy its schema and leak zero data yet still fail consumers if each page takes 20 seconds.

### 28.1. Meaningful measurements

| Metric | Why needed |
| --- | --- |
| p50/p95/p99 latency at public edge | External latency seen outside the handler |
| Query execution time at database | Spots slow query plans |
| Rows examined vs. rows returned | Detects overly wide scans or inefficient permission filters |
| Buffer/cache hit, I/O | Explains system load |
| Index usage and sort spills | Verifies indexes serve both filter and order |
| Response bytes and items/page | Tracks page size vs. network cost |
| Cursor error rate | Reveals clients mishandling query/scope/TTL |
| `400` invalid filter/limit | Signals confusing docs or SDK usage |
| `429` and quota-cost | Abuse control and multi-client fairness |
| Timeouts / `503` | Capacity limits or dependency issues |
| Active query count | Prevents DB saturation |
| Count/export demand | Signals need for dedicated aggregate/batch endpoints |

### 28.2. Benchmark across four scenarios

1. **Common first page:** `status=READY&warehouseId=wh_17&limit=50`.
2. **Deep page:** cursor tens of thousands of items deep under the same filters.
3. **Sparse filter:** wide time window, few matches, complex permissions.
4. **High contention:** many clients querying the same warehouse at peak hours.

Benchmarking page 1 on a 100-row test database proves nothing. Test with production-like engines, indexes, tenant skew, concurrency, and gateway configs.

### 28.3. Do not optimize p95 by silently dropping hard queries

If product commits to complex filters over 90 days, yet the backend times out and the team silently narrows `createdFrom` to "last 7 days", that is a **breaking change**. Revisit task requirements, endpoint separation, and versioning/migrations instead of violating the contract to make dashboards look green.

### 28.4. Designing task-aligned SLOs

Example:

> At least 99% of valid within-quota GET collection requests return properly authorized, filtered, and ordered results within 700 ms at the public gateway over a rolling 30-day window.

Figures are **illustrative targets**. An SLI counting only HTTP `2xx` misses wrong ordering, authorization leaks, and stale data; add dedicated contract/synthetic correctness guardrails.

## 29. Evolving Filters, Sorts, Limits, and Responses Over Time

Because an API is an integration contract, analyze every change for compatibility.

| Change | Potential impact |
| --- | --- |
| Add new optional filter | Old clients ignore it, though old servers in rollouts reject new clients |
| Change default sort | Alters first page, order, and cursors; potentially breaking |
| Change default `limit` 50 → 100 | Changes bytes, latency, and UI paging |
| Lower max `limit` 200 → 100 | Existing clients requesting 200 fail |
| Change `createdBefore` from exclusive to inclusive | Duplicates boundary records; breaking semantics |
| Alter status enum or filter meaning | Clients receive different datasets |
| Add `totalCount` | Schema-additive, yet adds cost and PII/count risks |
| Change cursor encoding/validation | Old cursors rejected mid-rollout |
| Shorten cursor TTL 15m → 2m | Slow clients fail; requires notice |
| Add new sort field | Adds index, consistency, and security burden |
| Expose new PII field in item | Mandatory security review even if parsers tolerate it |
| Switch live paging to snapshot paging | Raises cost and shifts freshness/semantics |

### 29.1. Cursor versioning during rolling deployments

During a deployment running versions A and B side by side, a cursor issued by a new server can hit an old server. If the old server rejects the new token version, clients experience random failures.

Plan ahead:

- Explicit token versioning with decoders supporting prior versions over the overlap window.
- Or controlled sticky routing/feature gates that never mix data scopes.
- Published expiry and safe fallback.
- Key rotation/revocation policy for signing keys.
- Multi-instance and multi-region contract tests.

### 29.2. Never fix a broken deployed contract by editing docs after the fact

If v2 shipped with an unapproved default sort/limit change, do not simply rewrite OpenAPI to legalize it. Assess consumer impact, fix/rollback the code, or execute an approved migration.

### 29.3. Adding request parameters differs from adding response fields

Old clients reading item summaries usually ignore new response fields. Yet new clients sending a new filter to an old server receive **400 UNKNOWN_QUERY_PARAMETER**. Server-first rollouts or capability negotiation may be necessary.

## 30. Contract Test Matrix for Parsing and Filtering

Run these tests against real implementations wherever possible, not JSON schemas alone:

| # | Request / scenario | Expected result |
| --- | --- | --- |
| 1 | No filters, no sort/limit | Defaults to sort `-createdAt,-id`, limit 50 |
| 2 | `status=READY` | Only READY within authorized scope |
| 3 | `warehouseId=wh_17` | Only authorized warehouse returned |
| 4 | `customerId=cust_42` with permission | Exact customer scope, no leakage |
| 5 | `customerId` without permission | No data returned, existence concealed |
| 6 | Multiple filters | Proper AND semantics |
| 7 | `createdFrom` exact boundary | Includes record at exact start timestamp |
| 8 | `createdBefore` exact boundary | Excludes record at exact end timestamp |
| 9 | Adjacent time windows | Zero duplicate records across boundary |
| 10 | Missing one bound of pair | `400` per paired-time policy |
| 11 | `createdFrom >= createdBefore` | `400 INVALID_TIME_RANGE` |
| 12 | 91-day time range | `400 TIME_RANGE_TOO_WIDE` |
| 13 | Malformed timestamp/offset | `400` naming field; no silent timezone shift |
| 14 | Unknown status enum | `400 INVALID_FILTER_VALUE` |
| 15 | `status=ready` | Rejected (case-sensitive enum) |
| 16 | `status=` | Rejected (empty value) |
| 17 | `status=READY&status=PACKING` | Rejected (duplicate singular key) |
| 18 | `limit=0` | `400 INVALID_LIMIT` |
| 19 | `limit=1` | Max 1 item, accurate `hasMore` |
| 20 | `limit=200` | Max 200 items |
| 21 | `limit=201` or `limit=100000` | `400`, never silently clamped |
| 22 | `limit=abc` or decimal | `400`, no loose coercion |
| 23 | Duplicate `limit` | `400 DUPLICATE_PARAMETER` |
| 24 | `sort=-createdAt,-id` | Supported canonical ordering |
| 25 | `sort=customerEmail` | `400 UNSUPPORTED_SORT`, no leaks |
| 26 | Unknown `shipingStatus` | `400 UNKNOWN_QUERY_PARAMETER` |
| 27 | Zero matching items | `200` with `items=[]`, `hasMore=false` |
| 28 | Records sharing `createdAt` | Deterministic `id DESC` order |
| 29 | Wrong type persisted/serialized | Never silently returns `200` violating schema |
| 30 | Authorization before paging | No short pages or leaks from post-filtering |

### 30.1. Designing meaningful test fixtures

Seed synthetic data:

```text
tenant_A:
  wh_17: 8 READY, 4 PACKING, 3 SHIPPED
  wh_18: 6 READY
tenant_B:
  wh_99: 7 READY

Special cases:
  4 orders sharing createdAt with distinct ids.
  2 orders sitting right on createdFrom/createdBefore bounds.
  1 order belonging to an out-of-scope customer.
```

With `limit=2`, ensure at least three valid matches exist so `limit+1` and `hasMore` are exercised; never test pagination with only two matching records.

## 31. Contract Test Matrix for Cursors, Consistency, and Authorization

| # | Scenario | Expected result |
| --- | --- | --- |
| 1 | Page 1 with 3 matches, `limit=2` | Returns 2, `hasMore=true`, cursor from item 2 |
| 2 | Page 2 | Does not skip item 3 |
| 3 | Final page | `hasMore=false`, `nextCursor=null` |
| 4 | Cursor with unchanged filters | Server resumes cleanly from exact position |
| 5 | Reuse READY cursor with `status=SHIPPED` | `400 CURSOR_QUERY_MISMATCH` |
| 6 | Change warehouse/customer filter | Never mixes sets; mismatch |
| 7 | Change limit on next page | Rejected as mismatch in this example |
| 8 | Tampered signature/bytes in cursor | Error, zero data |
| 9 | Unsupported cursor version | Error with recovery guidance |
| 10 | Expired cursor | `CURSOR_EXPIRED`, restart per policy |
| 11 | Over-max-length cursor | Rejected cheaply before heavy work |
| 12 | Tenant A's cursor with tenant B's token | Never returns A's data |
| 13 | Caller permissions revoked between pages | Next page reauthorizes and blocks |
| 14 | Caller changes app/client scope | Cursor unusable outside scope |
| 15 | Insert order newer than cursor | Does not scramble subsequent pages |
| 16 | Order changes status mid-traversal | Matches live consistency policy; no false snapshot claim |
| 17 | Order deleted between pages | No crash; cursor resolves per policy |
| 18 | Multiple items share timestamp | No skips or duplicates from ties |
| 19 | Microsecond timestamps | Precision preserved in cursor |
| 20 | Collation/ID comparison varies across nodes | Detected or kept consistent by policy |
| 21 | Two API instances read same cursor | Identical semantics and token support |
| 22 | Rolling deploy of new token version | Old servers tolerate within documented overlap |
| 23 | DB replica lag | Does not promise stronger consistency than actual |
| 24 | Query backend timeout | Error returned; never fake `200 []` |
| 25 | Stuck cursor repeating same token | Contract test catches infinite loop |
| 26 | Page items > limit | Contract failure |
| 27 | `hasMore=true` with `nextCursor=null` | Contract failure |
| 28 | `hasMore=false` with non-null `nextCursor` | Contract failure in this case |
| 29 | Counts if added | Never leaks system-wide totals |
| 30 | Full export needing snapshot | Uses dedicated workflow, not live list |

## 32. Security and Abuse Testing: Don't Test Only Valid Data

Collection queries can be abused via ID probing, filter tampering, forged cursors, or forcing massive scans. Tests must inspect **both responses and side effects/telemetry**, not status codes alone.

| # | Input or condition | Expected result |
| --- | --- | --- |
| 1 | Missing or invalid token/credentials | `401` or policy-compliant auth rejection |
| 2 | Valid token lacking `orders:list` | `403`/policy; returns no page |
| 3 | Tenant B supplies tenant A's `warehouseId` | Returns no items or unauthorized metadata |
| 4 | Tenant A's cursor in session B | Cannot continue reading A's set |
| 5 | Permission revoked after page 1 | Page 2 reauthorizes rather than trusting old cursor |
| 6 | Unauthorized `customerId` filter | Cannot serve as a membership oracle |
| 7 | Sort/filter on undeclared PII column | Rejected without leaking info |
| 8 | `status=READY OR 1=1` | Never interpolated into SQL |
| 9 | Base64 cursor with spoofed tenant | Blocked by integrity check and authz |
| 10 | Deeply nested or huge cursor payload | Rejected at cap before resource exhaustion |
| 11 | Expensive filters or huge time range | Rejected or routed to export per contract |
| 12 | One caller fires heavy concurrent queries | Quotas/concurrency guards protect other callers |
| 13 | Cache key missing tenant/scope/cursor | Test catches cross-user response leakage |
| 14 | Conditional 304 after revocation | Cannot reuse prior permission |
| 15 | Raw URL containing customer data | Logging/analytics exclude sensitive scope |
| 16 | Invalid cursor error body | Never echoes token, signature details, or SQL |
| 17 | Same route across multiple versions | Metrics and API behaviors stay separated |
| 18 | Gateway limit differs from origin | Public contract verified at edge |
| 19 | Slow query execution cancelled | DB transactions/connections released promptly |
| 20 | Request flood triggering 429 | Does not exhaust quotas of other legitimate callers |

### 32.1. Where to authorize count or facet queries

If the API adds facets:

```json
{
  "items": [],
  "facets": {
    "READY": 205,
    "SHIPPED": 1904
  }
}
```

**facet counts are also data**. Compute them strictly over the authorized set so counts never reflect another tenant's orders. Hiding sensitive fields in `items` alone is insufficient.

### 32.2. Test with real caches and real cursors

Unit tests often inject a pre-authorized mock identity and miss gateway/cache bugs. Run integration tests through public routing using two synthetic tenants and real server-issued cursors, mutating credentials, filters, permissions, and conditional headers.

### 32.3. Never use real production data for security tests

Seed synthetic tenants and orders, clean up afterward, and never commit real emails or tokens into public fixtures. Any PII-shaped fixtures must use synthetic data per policy.

## 33. Load and Operational Testing: Correctness Under Scale

An endpoint that works on 10 rows can collapse at 1 million rows and 500 requests/second.

### 33.1. Scenarios and metrics to observe

| Scenario | What to observe |
| --- | --- |
| First page with common filters | p95 latency, index selectivity, rows examined |
| Keyset equivalent of page 1000 | Does latency stay flat or grow linearly with depth? |
| Zero-match filters | Execution time and scan cost |
| One warehouse holds 90% of orders | Hot partitions and index/lock contention |
| Multi-tenant concurrent queries | Fairness, isolation, and quotas |
| Repeated invalid cursors | Validation cost before DB and error rate |
| `limit=1` vs. `limit=200` | Response bytes, CPU, memory, tail latency |
| 50 concurrent expensive GETs | Pool saturation, cancellation, load shedding |
| DB failover / read-replica lag | Behavior matches consistency policy |
| CDN/gateway timeout | Clean error, never `200 []` or truncated page |
| Mixed-version deployment | Cursor compatibility and default filter behavior |
| Query cancellation | No leaked sessions/connections after request deadline |

### 33.2. Optimizations must preserve correctness and security

Never drop permission joins "to speed up the query", silently clamp `LIMIT 200` to `LIMIT 10` to improve p99, or serve from a shared cache lacking tenant isolation. Fast but contract-breaking is regression, not optimization.

### 33.3. Classifying errors by source

- `400 INVALID_FILTER`: DX/docs/client bug, not necessarily a provider outage.
- `429` above published quota: intended policy enforcement.
- `429` hitting valid callers below quota due to overload: consumer harm under SLO.
- `500/503`: provider failure for eligible requests.
- `200` with missing items, wrong order, or wrong tenant: **correctness failure** despite green status.

Group metrics by **route template, operation, region, result class, and release** — never put raw cursors, IDs, or query strings into metric labels.

## 34. End-to-End Contract Tests from the Consumer Perspective

Well-behaved clients traverse and consume results carefully.

### 34.1. Standard flow

```mermaid
sequenceDiagram
    participant C as Consumer
    participant G as API Gateway
    participant A as Orders API
    participant D as Orders DB
    C->>G: GET /orders?status=READY&limit=2
    G->>A: Authenticate and forward
    A->>D: Authorized + filtered + stable order, LIMIT 3
    D-->>A: 3 rows
    A-->>G: items 2 + hasMore + cursor
    G-->>C: 200 JSON page
    C->>G: GET same query + cursor
    G->>A: Reauthorize and verify token
    A->>D: Authorized seek after last item, LIMIT 3
    D-->>A: remaining rows
    A-->>G: 200 final page
    G-->>C: 200 items + hasMore=false
```

Across two pages, the consumer verifies:

1. All items belong to the caller's scope and filters.
2. Each page is sorted `-createdAt,-id`.
3. The combined sequence descends monotonically under the promised live consistency.
4. Zero duplicate IDs on a static fixture.
5. Every page satisfies `items.length <= limit`.
6. `hasMore` and `nextCursor` remain consistent.
7. No segment of a static fixture is skipped.
8. Changing tokens/permissions blocks unauthorized data.
9. Errors and timing obey the contract.
10. Clients never infer from `hasMore=false` that no future orders will arrive.

### 34.2. Testing static vs. mutating datasets separately

Against **static** fixtures, assert exact ID sequences with golden outputs. Against **live** mutating datasets, assert contract invariants (permissions, per-page ordering, cursor progression, consistency policy) rather than forcing false snapshot equality.

### 34.3. Catching frontend/SDK bugs

Common consumer mistakes:

- Reusing a cursor while forgetting to pass `status`/`warehouseId`.
- Switching from `status=READY` to `PACKING` without resetting the cursor.
- Assuming `items.length < limit` means last page despite `hasMore`.
- Treating `200 []` as "unauthorized" instead of a valid empty match.
- Infinitely retrying `400 INVALID_CURSOR` instead of restarting the query.
- Logging raw cursors into analytics or shareable public URLs.
- Stitching live pages together as a guaranteed reconciliation report.
- Buffering all items in RAM when users view one page at a time.
- Omitting request budgets when a buggy server repeats the same cursor.

**Integration quality is a shared responsibility of producer and consumer**, backed by a contract specific enough for independent testing.

## 35. Design Review: A Decision Record Template

Document consumer-facing choices in a **Decision Record**:

```text
Decision ID: ORDERS-QUERY-001
Context:
  - Warehouse UI needs recent authorized READY orders.
  - Customer support needs time-bounded lookup.
  - Monthly reconciliation requires a consistent export.

Decision:
  - GET /v1/orders with allowlisted filters.
  - sort=-createdAt,-id, deterministic tie-breaker.
  - Cursor keyset paging, limit default 50, max 200.
  - Cursor TTL 15m, query/scope binding, opaque and protected.
  - Live results: no full snapshot guarantee.
  - Count omitted by default.
  - Interactive time range max 90 days when provided.
  - Reconciliation uses a separate async export endpoint.

Alternatives:
  - offset/page number (easy UI, weak deep-page behavior)
  - unbounded GET list (not acceptable for size/security)
  - snapshot for every query (high cost for ordinary UI)
  - generic SQL-like query language (security/performance burden)

Risks:
  - status may change between pages
  - cursor expiry during slow client traversal
  - index needs vary by query shape
  - cross-tenant leakage if auth predicate is misplaced

Mitigations:
  - consumer docs, tests and explicit consistency policy
  - query-bound signed cursor and per-page reauthorization
  - load tests, index review, performance budget
  - export job for exact period reconciliation

Owner:
  Orders API product owner and implementation owner

Validation:
  OpenAPI, provider tests, consumer tests,
  authz tests, cursor race tests and edge smoke checks
```

Names and numbers are lesson assumptions. What matters is capturing **rationale, alternatives, risks, and verification** for each choice.

### 35.1. Reviewer questions

- Which user journeys are unsupported by the current filters?
- Should every field be searchable/sortable? Why or why not?
- How is deterministic ordering guaranteed on duplicate timestamps?
- Could cursors leak tenant/PII or act as credentials?
- Do `limit` and date ranges protect resources when joins and sparse filters combine?
- What happens when data mutates between two pages?
- When consumers need **every** record in a period, which workflow handles it?
- Can expired/invalid cursor errors be tested without guessing token internals?
- Do any supported consumers depend on an old default sort or page size?
- Do gateway/cache configurations alter the public contract?

## 36. Anti-Patterns: Bad Patterns and Fixes

### 36.1. Paginating before filtering permissions

```text
Wrong: SELECT global LIMIT 50 → filter tenant in memory.
Right: scope by trusted tenant/permissions → filter → order → LIMIT.
```

Consequence: short pages, broken next cursors, leaked counts.

### 36.2. Sorting only by timestamp

```text
Wrong: ORDER BY created_at DESC
Right: ORDER BY created_at DESC, id DESC
       with unique tie-breaker and matching seek predicate.
```

Consequence: items with matching timestamps are skipped or duplicated across pages.

### 36.3. Ignoring cursor mismatches

```text
Wrong: READY cursor reused with status=SHIPPED.
Right: verify normalized query fingerprint, scope and expiry.
```

Consequence: unpredictable pages, potential out-of-scope leakage.

### 36.4. Stopping at an internal limit while claiming end-of-list

```text
Wrong: hard stop after 10,000 items → hasMore=false despite remaining rows.
Right: explicit max traversal contract + error/continuation/async export.
```

Consequence: consumers believe data is complete when it was silently truncated.

### 36.5. Returning `200 []` on database timeout

```text
Wrong: catch all exceptions → return {items:[],hasMore:false}
Right: classify errors, return 503/appropriate failure with recovery.
```

Consequence: dashboards and reports silently miss orders with no error signal.

### 36.6. Counting before authorization

```text
Wrong: SELECT COUNT(*) FROM all_orders;
Right: COUNT only within authorized, filtered scope, or omit.
```

Consequence: leaks system-wide volumes and runs expensive queries.

### 36.7. Using one GET to stream every record

```text
Wrong: GET /orders?limit=1000000 returning GBs of data.
Right: interactive pagination; async export with snapshot if needed.
```

Consequence: timeouts, memory pressure, inconsistent traversal.

### 36.8. Accepting arbitrary filters and sorts

```text
Wrong: sort=<raw SQL expression>, filter=<JSON-to-SQL arbitrary tree>
Right: explicit allowlist, typed predicates, bounded query complexity.
```

Consequence: SQL injection, data probing, resource abuse.

### 36.9. Assuming cursor equals snapshot

```text
Wrong: "Using cursor guarantees no missing records during edits."
Right: document live/seek consistency; snapshot needs its own mechanism.
```

Consequence: inaccurate reconciliation when records change status or are deleted.

### 36.10. Measuring success solely by HTTP 200

```text
Wrong: 99.99% HTTP 200 means pagination contract is correct.
Right: test correctness, permissions, order, cursor and latency.
```

Consequence: a fast API returning the wrong dataset still passes metrics.

## 37. Synthesis Exercise: Reviewing Another Team's Query API

A team proposes replacing this lesson's API with:

```http
GET /v1/orders?tenantId=t_9&status=READY&sort=createdAt&limit=10000&page=5 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

Their design decisions:

1. Take tenant ID directly from query parameter `tenantId`.
2. SQL uses `SELECT *` because "clients can ignore fields they don't need."
3. Use `ORDER BY created_at DESC` with no tie-breaker.
4. Use `OFFSET page*limit` with 1-based pages, undocumented.
5. If `limit > 500`, clamp to 500 while echoing the client's requested value in metadata.
6. For unauthorized warehouses, fetch from DB first and filter in code.
7. Ignore unknown query parameters for "extensibility."
8. Return system-wide `totalCount` so the UI can compute page counts.
9. On DB timeout, return `200 {"items":[]}`.
10. Publicly cache every response for 60 seconds keyed by path alone.
11. Advise consumers to download all 1 million orders by looping page numbers.
12. Docs show only happy-path 200, omitting errors and freshness.
13. Allow `sort=customerEmail` with no permission check.
14. Measure request success ratio inside the app handler, ignoring gateway timeouts.
15. No tests for duplicate timestamps or mutating data between pages.
16. When bugs appear, plan to change default sort without bumping the API contract.

### Tasks

1. Identify **at least 12 design flaws**, grouped by security, data, HTTP, compatibility, performance, and reliability.
2. Redesign filters matching the three consumers in Section 2.
3. Explain why `ORDER BY created_at DESC` fails cursor pagination.
4. Write a sample request/response with `limit` and `nextCursor`.
5. Define boundary semantics for `createdFrom`/`createdBefore` using two timestamps.
6. Propose a policy for unknown, duplicate, and invalid query parameters.
7. If two tenants know the same warehouse ID, explain how permissions are checked prior to paging/counting.
8. Compare offset vs. keyset for deep page traversals.
9. Explain the difference between live pagination and snapshot export.
10. Write `limit+1` logic and identify which item produces the cursor.
11. State the error policy when a cursor expires or is paired with altered filters.
12. List indexes to benchmark and query shapes that may degrade.
13. Build a matrix of **at least 15 contract tests**, including security and concurrency.
14. Propose SLIs/SLOs with correctness guardrails.
15. Outline a rollout plan if existing clients already rely on `page=5`.

## 38. Suggested Solutions and Trade-Offs

### 38.1. First twelve findings to catch

- **Tenant ID from query:** untrusted; IDOR/BOLA risk. Derive from authenticated scope.
- **`SELECT *`:** unbounded payload sizes and broken field-level auth, leaking PII.
- **Missing tie-breaker:** nondeterministic ordering across equal timestamps.
- **Deep `OFFSET`:** costly scans and positional drift on inserts/deletes.
- **Silent clamping:** response metadata contradicts actual returned limit.
- **Post-LIMIT authz:** short pages and leaked counts/cursors.
- **Ignored unknown params:** typos silently run unintended queries.
- **System-wide `totalCount`:** leaks global scale and adds heavy queries.
- **Timeout turned into empty result:** dangerous false success.
- **Path-only shared cache:** leaks data across filters, tenants, and users.
- **List-looping 1M records:** fails both performance and export consistency.
- **Docs omit errors/limits:** consumers cannot recover cleanly.
- **Sorting by email:** leaks sensitive ordering info.
- **Handler-only metrics:** misses edge/gateway timeouts seen by users.
- **No mutation/tie tests:** pagination contract remains unproven.
- **Unreviewed default sort change:** breaks legacy SDKs/clients.

### 38.2. A more balanced design

```http
GET /v1/orders?status=READY&warehouseId=wh_17&createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-12-01T00%3A00%3A00Z&limit=50 HTTP/1.1
Authorization: Bearer <access_token>
```

```json
{
  "items": [
    {
      "id": "ord_410",
      "status": "READY",
      "warehouseId": "wh_17",
      "createdAt": "2026-11-25T10:30:00Z",
      "totalAmountMinor": 125000,
      "currency": "VND"
    }
  ],
  "page": {
    "limit": 50,
    "hasMore": false,
    "nextCursor": null
  }
}
```

A single-item response with `hasMore=false` is a **one-element fixture**, not representative of multi-page cases. Add a separate fixture returning `hasMore=true` with a usable cursor.

### 38.3. Choices and bounds must be justified

- **Default 50, max 200:** bounds size/CPU; validate with real workloads.
- **Single default sort:** simple and stable with unique tie-breaker.
- **Live cursor:** good for UIs; promises no snapshot on mutating data.
- **Async export:** solves exact period reconciliation with snapshots/retention.
- **No `totalCount`:** avoids cost and count leaks; add only for validated needs.
- **Strict request validation:** catches silent typos; consider legacy clients before tightening existing APIs.
- **Authoritative tenant scope:** enforce permissions inside DB queries and results.
- **Private/no-store cache:** safe default for personal data; optimize caching later only with proven isolation.

### 38.4. Compatibility if the API already exists

If clients already call `page=5`, you cannot abruptly drop `page` for `cursor` without a migration plan:

1. Maintain v1 offset under committed support over the transition window.
2. Introduce v2 cursors or an explicit opt-in capability.
3. Publish a migration guide with SDK examples using `nextCursor`.
4. Run consumer-driven contract tests for supported clients.
5. Track `page` vs. `cursor` usage via privacy-safe metrics.
6. Sunset v1 after the deprecation period per published policy.
7. Ensure equivalent data and security filters across both versions.
8. Never fall back by returning cursors without the old contract's required metadata.

**A design review must plan for existing consumers**, not only the team's target architecture.

## 39. Quality Review Rubric for Query API Design

A rubric for workshops or pre-implementation reviews:

| Evaluation area | Suggested weight | Required evidence |
| --- | ---: | --- |
| **Requirement fit and filter semantics** | 20 | Consumer journeys, typed filters, time boundaries, errors |
| **Authorization and privacy** | 25 | Trusted tenant scope, row/field/filter permissions, negative tests |
| **Pagination and consistency** | 20 | Stable sort, cursor binding/expiry, `hasMore`, live vs. snapshot |
| **Performance and limits** | 15 | Max size/range, indexes, query plans, quotas, load tests |
| **HTTP/OpenAPI contract and DX** | 10 | Spec, examples, errors, SDK guidance, backward compatibility |
| **Operations and testability** | 10 | Metrics/SLIs, synthetic tests, runbooks, rollout/rollback |
| **Total** | **100** | |

Weights are a **training aid**, not an industry standard. A design scoring 95/100 that **leaks tenant data** or leaves queries unprotected against abuse is still a **release blocker**; high doc scores never compensate for critical security flaws.

### Mandatory pass gates beyond score

- Zero unauthorized cross-tenant access.
- Filters, counts, and cursors cannot act as membership oracles outside policy.
- Zero SQL injection or arbitrary expression execution.
- No fake empty `200` on backend timeout.
- Cursors cannot be forged or swapped across scopes.
- Pagination preserves ordering, metadata, and limits.
- Recovery paths exist for expired/invalid cursors and migrations for breaking changes.
- Load tests prove supported queries operate within budget.
- Tests cover time boundaries, nulls, timestamp ties, and data mutations.
- Named owners exist for contract, quotas, security, and operations.

## 40. Pre-Release Checklist for Query APIs

- [ ] Consumer journeys defined by tasks, not merely "list everything."
- [ ] Collection endpoint uses method/URI aligned with read semantics.
- [ ] Filters allowlisted, typed, and authorized.
- [ ] AND/OR logic, exact/range/search semantics, and filter combinations documented.
- [ ] Time intervals specify inclusive/exclusive bounds and timezones clearly.
- [ ] Missing, empty, literal `"null"`, duplicate, and unknown query params have clear policies.
- [ ] Unfiltered default query has clear defaults/ranges and is benchmarked.
- [ ] Tenant/principal scope derived from authenticated credentials, never query/header overrides.
- [ ] Authorization applied prior to limit/pagination/count.
- [ ] Sensitive fields disallowed in filter/sort/count without authorization.
- [ ] Sorts allowlisted with unique deterministic tie-breakers.
- [ ] Cursors preserve full seek position and match DB collation/precision.
- [ ] Cursors are opaque, integrity-protected, expiring, and versioned.
- [ ] Cursors bound to filters, sort, tenant/scope, and page policy.
- [ ] Every cursor request re-authenticates and reauthorizes.
- [ ] Changing filters forces resetting the cursor.
- [ ] Default/max page sizes and out-of-range behavior defined.
- [ ] `limit+1` drives `hasMore`; cursor derives from last returned item.
- [ ] `hasMore`/`nextCursor` invariants tested, preventing infinite loops.
- [ ] Empty result returns `200 items=[]`, never misusing `404`.
- [ ] Never silently truncate results and claim end-of-list.
- [ ] `totalCount`, if present, stays within authorized/filtered scope with bounded cost.
- [ ] Live pagination clearly distinguished from snapshot/export.
- [ ] Dedicated snapshot/export workflow exists when full completeness is required.
- [ ] Query plans/indexes and permission joins benchmarked on large datasets.
- [ ] List items are bounded summaries, avoiding PII/large nested payloads by default.
- [ ] Caps exist for ranges, URLs, response bytes, query execution time, and concurrency.
- [ ] HTTP errors, Problem Details codes, and retry/backoff documented.
- [ ] Never misuse `206` for JSON pages or `413` for oversized responses.
- [ ] `Cache-Control`, cursor/filter cache keys, and authz verified at the edge.
- [ ] Gateway and origin enforce matching public-contract limits.
- [ ] OpenAPI 3.1 includes accurate schemas, examples, auth, parameters, and responses.
- [ ] Runtime validation enforces defaults rather than trusting schema `default` alone.
- [ ] Provider/consumer contract tests include negative and security cases.
- [ ] Fixtures include duplicate timestamps, boundary timestamps, and mutating data.
- [ ] Rolling deploy/versioning covers cursor token compatibility.
- [ ] Migration plan exists when changing offsets, default sort, limits, or semantics.
- [ ] Logs/metrics/traces omit raw tokens, cursors, and unnecessary PII.
- [ ] SLIs/SLOs and guardrails measure correctness and gateway errors, not just HTTP 200.
- [ ] Runbooks, owners, canary checks, rollback, and cursor-error recovery docs exist.
- [ ] All limits and trade-offs evaluated against concrete consumer tasks.

## 41. Key Takeaways

**Designing a query API means designing a contract over a dataset, not just a URL returning an array.** Consumers need to know **which set they may read, how filters narrow it, what order stays stable, how many items fit per page, and how to continue safely**.

Three core principles:

1. **Correct and secure before fast:** enforce tenant/object/field authorization before pagination and counts; never let filters, search, or sorting leak data.
2. **Clear pagination semantics:** sorts need unique tie-breakers, cursors bind to query/scope, result limits are explicit, and `hasMore`/`nextCursor` reflect truth.
3. **Never promise snapshots from live cursors:** data mutates between pages; when consumers need complete point-in-time data for reconciliation, provide a separate snapshot/export contract.

In HTTP, a valid query yielding zero rows still returns `200` with `items=[]`; invalid queries differ from query timeouts; pagination does not need `206 Partial Content`. For reliability and performance, `limit`, time ranges, quotas, indexes, cursor expiry, and retries are essential parts of the contract, not invisible implementation details.

Within `INTEGRATION_API_FUNDAMENTALS`, this case study brings together **data correctness, authorization, HTTP semantics, compatibility, performance, and operations** so query APIs serve concrete integration tasks and can be thoroughly reviewed and tested before release.

**References:**

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): GET, status codes, request targets, and conditional requests.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, private/no-store, validators, and shared caches.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): structured error types and extension fields.
- [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0.html): query parameters, schemas, responses, security, and examples.
- [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12): required/optional/null, arrays, enums, and validation.
- [OWASP API Security Top 10](https://owasp.org/API-Security/): Broken Object Level Authorization, unrestricted resource consumption, and API risks.
- [RFC 3339 — Date and Time on the Internet](https://www.rfc-editor.org/rfc/rfc3339): timestamp formats and offsets.
- [Google SRE Book — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): choosing SLIs/SLOs aligned with consumer needs to guide API operations.
