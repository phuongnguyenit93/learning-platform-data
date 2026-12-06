# Selecting the Returned Dataset by Consumer Task

## 1. Why Can't We Simply Return "All Data"?

An e-commerce platform has millions of orders. Warehouse staff only need the 20 orders closest to their packing deadline; customer support agents want to find orders for a specific customer; accounting needs to reconcile all transactions within a period. All three parties use order data, yet **they do not need the same set of records, the same fields, the same ordering, or the same freshness**.

If `GET /v1/orders` returns every order, each client has to filter on its own, wasting resources and potentially exposing unauthorized information. Conversely, creating a separate endpoint for every screen without shared conventions makes the API hard to maintain. The solution is to **select the dataset based on the consumer task**, then design querying, representation, and pagination around that need.

This lesson belongs to the chapter **Designing Queries, Collections, and Pagination** in the `INTEGRATION_API_FUNDAMENTALS` module. Building an API foundation as a communication contract between systems means specifying request–response semantics, exchanged data, HTTP, error codes, security, reliability, performance, and compatibility. These factors are especially critical for collection APIs because a single request can touch a very large number of records.

**After this lesson**, you will be able to analyze a consumer task, design filter/search/sort/projection, choose offset or cursor pagination, publish limits and consistency guarantees, protect access control, handle errors, and test queries against a changing dataset.

## 2. Start from the Question: "What Does the Client Need to Decide?"

Instead of opening the database schema and picking `SELECT *`, ask the consumer the following:

| Design Question | Example: Packing Screen |
|---|---|
| Who is the consumer? | Warehouse staff authorized at `warehouse_9`. |
| What do they need to do? | Select orders about to miss their packing deadline. |
| Which set of records? | `CONFIRMED` orders belonging to authorized warehouses. |
| What ordering priority? | Earliest packing deadline first, with ID as a tie-breaker. |
| Which fields are needed per row? | `id`, `orderNumber`, `packageCount`, `packingDeadlineAt`, `status`. |
| When are full details needed? | Only when opening an order to view line items/address. |
| What is a reasonable volume? | 25 rows per page, not the entire history. |
| How fresh must the data be? | Near real-time; publish the lag if a read model is used. |
| Are complete, immutable results required? | Usually no for operational lists; yes for reconciliation. |

### Task Matrix Across Different Consumers

| Consumer Task | Returned Dataset | Required Output | Access Pattern |
|---|---|---|---|
| Operational inbox | Orders by status and warehouse scope | Short summary, task deadline | GET collection with filter, sort, page |
| Purchase history | Orders of the signed-in customer | Order number, total amount, status, date | Paginated GET collection |
| Customer support | Orders by code or authorized customer | Search results and detail link | Search/lookup |
| Single-order view | One specific ID | Line items, fulfillment, allowed actions | GET item |
| KPI dashboard | Groups of orders in a time range | Count, total amount, ratio | Aggregate/read model |
| Accounting reconciliation | Settled transactions in a period | Complete records as of a cutoff point | Export job/snapshot |
| System synchronization | Records changed since a checkpoint | ID, version, change type | Change feed |

**A good API does not maximize the number of fields in a response; it optimizes for the valid decisions the client needs to make.**

## 3. A Collection Resource Is a Semantic Set

An endpoint might publish:

```http
GET /v1/orders?status=PENDING&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

This request means "retrieve at most 20 pending orders **within the scope the caller is authorized to view**." It does not mean retrieving 20 orders across the entire database and then filtering permissions on the client.

Distinguish between:

```text
GET /v1/orders
GET /v1/orders/o_204
```

- **Collection:** discover, search, filter, sort, and paginate multiple elements.
- **Item resource:** the address of an individually identified order, suited for details or published business operations.
- **Summary representation:** contains the fields needed for a list; not all fields of the item.

If order `o_204` transitions from `PENDING` to `SHIPPED`, it disappears from the `status=PENDING` set, **which does not mean the order was deleted**. A record may also be absent due to permissions, read-replica lag, another filter, or because it resides on a subsequent page.

A collection does not have to map directly to a single table. The backend may use an index, read model, or aggregated view as long as the API advertises the true meaning of the data and its authoritative source.

## 4. Filters Must Accurately Describe the Task Dataset

**Filtering** selects records matching structured conditions: status, customer, warehouse, time range, or business values.

Example:

```http
GET /v1/orders?status=PENDING&createdFrom=2026-11-01T00%3A00%3A00Z&createdBefore=2026-11-27T00%3A00%3A00Z&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

`status`, `createdFrom`, `createdBefore`, and `limit` are **parameters defined by this example API**, not mandatory default names in HTTP.

Every filter should document:

1. Name, value type, enum values, and format; whether it is case-sensitive.
2. Operator: equals, in-set, greater than, less than, or time range.
3. How multiple filters combine: AND, OR, or another rule.
4. Default value when the parameter is absent; how that differs from an empty value.
5. How multiple values are passed and how duplicate parameters are handled.
6. Timezone, precision, and inclusivity of time boundaries.
7. Complexity limits: number of values, length, and time span.
8. Authorization to use the condition, especially for sensitive fields.
9. Error codes when a filter is unsupported or has the wrong type.

### Time Ranges Should Use Explicit Boundaries

A contract may specify:

```text
createdFrom   → createdAt >= submitted timestamp
createdBefore → createdAt <  submitted timestamp
```

This is a half-open interval `[from, before)`, which prevents miscounting when timestamp precision varies. If a consumer wants "all orders on Nov 26 in local time," the timezone must be defined and converted properly to offset/UTC timestamps. Do not rely implicitly on whatever timezone the server happens to run in, as that is hard to test.

### Repeating a Parameter Does Not Automatically Mean OR

These two syntaxes are not equivalent by default:

```text
?status=PENDING&status=CONFIRMED
?status=PENDING,CONFIRMED
```

One API might use repeated parameters and define them as OR; another uses a comma-separated list. Choose one convention, document it in OpenAPI, and test it through the gateway, because libraries may take the first value, the last value, or build an array.

### Missing Value Differs from Null and Empty String

When `assignedTo` is an assignee ID:

- Omitting the filter: returns both assigned and unassigned orders.
- `assignedTo=emp_8`: selects orders belonging to that employee.
- `assignmentState=UNASSIGNED`: selects unassigned orders, if the API supports it.

Do not assume `assignedTo=` means `IS NULL` unless the contract specifies it. For integers, `limit=0` also differs from omitting `limit`.

## 5. Search Differs from Filtering and ID Lookup

**Filtering** is typically based on structured predicates such as `status=PENDING` or `customerId=c_17`. **Search** may handle keywords, accent folding, prefixes, typos, multiple fields, and relevance ranking.

```http
GET /v1/orders?q=WEB-204&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

If `q` is supported, the contract must answer:

- Does it search `orderNumber`, customer name, notes, or which specific fields?
- Does it use exact match, prefix, substring, Vietnamese tokenization, or fuzzy search?
- Are results ordered by relevance or time? What is the tie-breaker?
- What is the maximum lag of the search index, and what does "not found" mean?
- Are there query length limits, rate limits, and permissions on the searched fields?

When the consumer knows the **exact ID**, GET item is usually more appropriate than search. When it knows a **business code** that may collide across tenants/stores, a lookup endpoint must have a clear uniqueness scope. Searching by customer name can return multiple people with the same name; never pick the first record and issue a write command blindly.

**Not finding a record in a lagging search index does not prove the record does not exist in the authoritative source.** Before an important business operation, the system owning the data must still verify the actual state.

## 6. Sorting Is Essential for Correct Pagination

A collection query without a published order is difficult to navigate reliably. For a most-recent list:

```text
sort=-createdAt,-id
```

As an example convention, `-` denotes descending. If two records share the same `createdAt`, the `id` field acts as a **tie-breaker**, establishing a deterministic order for a given data state.

| Consumer Task | Useful Order | Issues to Handle |
|---|---|---|
| Recent orders | `createdAt DESC, id DESC` | Timestamps may collide. |
| Orders near SLA | `packingDeadlineAt ASC, id ASC` | Deadline may be null. |
| Reconciliation transactions | `settledAt ASC, id ASC` | Needs an authoritative settlement timestamp. |
| Keyword search | Relevance then ID or secondary key | Relevance scores/index may change. |
| Update history | `updatedAt DESC, id DESC` | Modified records move within the set. |

Sort fields must come from an **allowlist**. Never interpolate a client's `sort` value directly into a SQL column name or query expression. The contract must specify direction, nulls first/last, format, and the error when a field is disallowed.

**A tie-breaker guarantees a deterministic order at a single point in time; it does not create a snapshot.** Records whose `updatedAt`, priority, or status changes—or that are deleted—between requests can still appear in or shift out of pages. For tasks requiring a complete scan at a fixed point, a snapshot or watermark is required.

## 7. Summary, Detail, and Projection to Return Just Enough Data

A screen showing 20 orders usually only needs order number, timestamp, status, and amount. Returning full addresses, sensitive details, line items, and transaction histories for every order is **overfetching**.

### A Summary Collection Response

```http
GET /v1/orders?status=PENDING&sort=-createdAt,-id&limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {
      "id": "o_303",
      "orderNumber": "WEB-303",
      "createdAt": "2026-11-26T09:30:00Z",
      "status": "PENDING",
      "totalAmount": 420000,
      "currency": "VND",
      "_links": {"self": {"href": "/v1/orders/o_303"}}
    },
    {
      "id": "o_302",
      "orderNumber": "WEB-302",
      "createdAt": "2026-11-26T09:30:00Z",
      "status": "PENDING",
      "totalAmount": 250000,
      "currency": "VND",
      "_links": {"self": {"href": "/v1/orders/o_302"}}
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-example-cursor",
    "hasMore": true
  }
}
```

`_links` and `page` are **schemas defined by this illustrative API**, not default HTTP JSON formats. `nextCursor` is an opaque token; the client **must not assume any internal structure for the token**.

When opening an order, the client calls `GET /v1/orders/o_303` to receive the detailed representation with the fields it is authorized to access. Separating summary from detail reduces bandwidth and limits data exposure.

### Optional Projection

An API may allow:

```http
GET /v1/orders?status=PENDING&fields=id,orderNumber,status,createdAt&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

`fields` is an application convention, not a standard HTTP parameter. If supported, you must define:

- The allowlist of fields and permissions for viewing each field.
- Minimum fields always returned so the client can identify records.
- What happens when a requested field does not exist.
- How the response schema varies with projection.
- Limits on field count and relationship expansion depth.

A fixed summary endpoint can be easier to maintain than an overly flexible projection system. **Do not add flexibility beyond consumer needs.**

## 8. Overfetching and Underfetching: Finding the Balance

**Overfetching:** returning unnecessary data, increasing bandwidth, latency, and privacy risk.

**Underfetching:** returning too little, forcing the client to send N+1 requests to render a single screen.

| Design | Benefits | Risks |
|---|---|---|
| List returns IDs only | Small response | 20 orders require 20 GETs to fetch summaries. |
| List returns full detail objects | Fewer extra calls | Large body, easy leakage of sensitive data, hard to cache. |
| Summary list + item link | Balances UI needs and clarity | Extra request when viewing details. |
| Bounded `include=items` | Fits screens needing line items | Depth, performance, and variant schema risks. |
| Dedicated read model | Optimizes a specific decision | Must manage consistency and permissions of aggregated sources. |

A good rule is to **return enough for the consumer to decide the next step**, then allow loading deeper details when actually needed. Cases requiring large datasets or data spanning multiple services should be considered as dedicated aggregation/read tasks.

## 9. Pagination Is Part of the API Contract

A collection can contain millions of records. The API must publish **page size, ordering, continuation mechanism, default values, consistency level, and handling of invalid/expired pages**.

| Model | Illustrative Parameter | Best Suited For | Limitations |
|---|---|---|---|
| **Offset** | `?limit=20&offset=40` | Small sets, UI jumping to arbitrary pages | Large offsets can be slow; inserts/deletes shift pages. |
| **Page number** | `?page=3&pageSize=20` | Traditional numbered-page UIs | Usually offset-based; must define 0- or 1-based indexing. |
| **Cursor/keyset** | `?limit=20&cursor=...` | Large sets, sequential traversal with deterministic sort | Token bound to filter, sort, permissions; hard to jump to arbitrary pages. |
| **Snapshot + cursor** | `?snapshot=...&cursor=...` | Reconciliation or scanning a fixed set | More complex with storage/state/TTL overhead. |
| **Change feed** | `?since=checkpoint` | Change synchronization | Not equivalent to a list of current state. |

Examples like `limit=20` and max 100 are merely **illustrative choices**, not universal HTTP standards. A contract might define:

```text
limit: integer from 1 to 100
default limit: 20
default sort: -createdAt,-id
cursor: opaque string issued by server
```

Never let `limit=0` or negative values silently trigger an unbounded query. If the client requests beyond the maximum, there should be clear validation/errors or a published clamping rule.

### Page Metadata

```json
{
  "items": [],
  "page": {
    "limit": 20,
    "nextCursor": null,
    "hasMore": false
  }
}
```

When a collection exists but has no matching items, it typically returns **`200 OK` with `items: []`**. Do not use `404` merely because a filter matched zero records.

`206 Partial Content` **is not the default status code for a JSON page**. Status `206` belongs to HTTP range semantics, whereas normal application pagination uses `200` with contract-defined metadata.

## 10. Offset: Records Can Repeat or Be Skipped

Suppose a page holds 2 orders:

```text
Time T1: o_303, o_302, o_301, o_300, o_299

GET ?limit=2&offset=0
→ o_303, o_302
```

A new order `o_304` is inserted at the top before the next call:

```text
Time T2: o_304, o_303, o_302, o_301, o_300, o_299

GET ?limit=2&offset=2
→ o_302, o_301
```

The client receives `o_302` again. Conversely, if a record on the previous page is deleted or leaves the filter criteria, the client can skip a record. Offset is a coordinate based on **current position**, not the permanent position of an ID.

Offset can still fit relatively static tables or screens where refreshing is acceptable. For continuously changing lists where users scroll across many pages, consider cursor pagination.

## 11. Cursor/Keyset: Continuing After a Recorded Position

With sort `createdAt DESC, id DESC`, the server can produce a cursor containing or binding the tuple of the last item on the page, query conditions, and token verification data.

First page:

```http
GET /v1/orders?status=PENDING&sort=-createdAt,-id&limit=2 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```json
{
  "items": [
    {"id":"o_303","createdAt":"2026-11-26T09:30:00Z"},
    {"id":"o_302","createdAt":"2026-11-26T09:30:00Z"}
  ],
  "page": {
    "nextCursor": "opaque-next-page-token",
    "hasMore": true
  }
}
```

The client fetches the next page with the **exact cursor**, without crafting tokens itself:

```http
GET /v1/orders?status=PENDING&sort=-createdAt,-id&limit=2&cursor=opaque-next-page-token HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

A logically equivalent keyset query in the backend might be:

```sql
SELECT id, created_at, status, total_amount
FROM orders
WHERE tenant_id = :authorized_tenant
  AND status = :status
  AND (
    created_at < :cursor_created_at
    OR (created_at = :cursor_created_at AND id < :cursor_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :limit_plus_one;
```

**The SQL above is illustrative pseudocode**. Production use requires access control, proper indexes, ID type handling, and filters. `tenant_id` must be derived from the authenticated identity—never trust a caller-supplied parameter.

### Cursors Must Have Usage Rules

- Which filter, sort, permission scope, and tenant is the token valid for?
- Does it expire, and what error is returned upon expiration?
- How does the server sign/verify tokens to prevent tampering?
- If the client changes filters while paging, must it restart from page 1?
- If the resource at the cursor anchor is deleted, can traversal still continue?
- If the caller's permissions change between pages, is authorization re-checked?

A cursor is **opaque**; do not put unprotected secrets inside the token, and do not treat possessing a cursor as authorization to read data.

### Cursors Do Not Automatically Create a Snapshot

When a new order is inserted **before** the already-traversed position, keyset usually avoids duplicate records caused by offset shifting. However, an older order changing status, changing sort key, being deleted, or changing permissions can still be skipped or appear unexpectedly. If the job requires the entire set as of a single point in time, you must use a **snapshot, watermark, or immutable data source**.

## 12. Total Count and Whether You Need to Know "How Many in Total"

A UI may only need to know **whether another page exists**, rather than the exact total row count across the entire set.

| Metadata | Benefits | Costs and Risks |
|---|---|---|
| `hasMore` and `nextCursor` | Fits infinite scroll, fast "load more" | Does not indicate total count. |
| Exact `totalCount` | Displays total and page count if needed | Count queries can be expensive and may not match the same snapshot as items. |
| `approximateCount` | Efficient for large dashboards | Must be explicitly documented as approximate; never use for reconciliation. |
| Aggregate endpoint | Computes counts/totals by group | Requires clear data source, lag, and calculation definitions. |
| Export/snapshot | Complete set at a finalized cutoff | Requires background processing and result storage. |

If `totalCount` is included, specify **which filters/permissions it counts over**, whether hidden states are included, freshness, and consistency guarantees. Do not let an ORM automatically inject an expensive `COUNT(*)` into every GET just because a response template has a total field.

## 13. Access Control and Data Minimization

Filtering by tenant, warehouse, or authorized customer list must happen in the **logical query before pagination**. Common mistake:

```text
Fetch 20 orders system-wide → filter permissions in service/UI → 3 orders remain
```

This is not "the user's 20 most recent orders" and can leak the count or ordering of unauthorized data. Better:

```mermaid
flowchart TD
    A[Collection request] --> B[Authenticate and determine permissions]
    B --> C[Validate filter/sort/projection allowlist]
    C --> D[Apply tenant and permission scope + filters]
    D --> E[Sort and paginate]
    E --> F[Select authorized fields]
    F --> G[Return response and navigation metadata]
```

Some sensitive fields should neither be returned **nor allowed in filters or sorts** if counts or ordering could infer them. For instance, `?customerEmail=...` could be abused to probe other people's transactions.

Apply the following:

- Object- and tenant-level authorization, not just checking token validity.
- Allowlists for filter/sort/projection fields; never turn arbitrary strings into SQL.
- Parameter binding and limits on query length, predicate count, and complexity.
- Rate limits and safeguards against overly heavy queries.
- Data minimization: do not send addresses/phone numbers if the table only needs codes and statuses.
- Do not put tokens or secrets into URLs/query strings that may appear in logs.

For sensitive or highly complex filters, a search endpoint using a POST body may fit the contract, though POST **does not inherently carry GET's safe/idempotent and caching semantics**, so its behavior must be clearly documented.

## 14. Dataset Consistency and Freshness

A dashboard might tolerate a few seconds of lag; a financial reconciliation workflow requires a finalized data cutoff and cannot drop transactions.

Distinguish the sources:

- **OMS:** authoritative source for order status.
- **Search index:** optimized for search, may consume events and update with lag.
- **Analytics warehouse:** serves periodic aggregations on a sync schedule.
- **Replica:** serves reads, may lag behind primary.

If the search index still shows an order as `PENDING` even though the OMS has transitioned it to `SHIPPED`, the client must not conclude that cancellation is still valid solely from the listed row. **Write commands must re-verify business state against the authoritative source.**

For reconciliation, define:

- Is data grouped by `createdAt`, `paidAt`, or `settledAt`?
- Which timezone defines the time range?
- Do late-arriving records belong to this period?
- Is there a snapshot ID, watermark, or checkpoint locking the result set?
- In which report are refunds/cancellations occurring after the cutoff reflected?

You cannot guarantee a "complete set for the period" merely with `limit=100` and a cursor if records are still arriving late or mutating.

### Change Feeds Differ from Collection Paging

A client syncing **all changes** cannot simply repeat `GET /orders?sort=-createdAt`: recently updated older orders and deleted records may go undetected. It needs a change feed with a cursor/checkpoint, version, event type, and tombstones where appropriate. Relying solely on timestamps can miss concurrent changes sharing the same timestamp precision; a reliable tie-breaker or sequence is required.

## 15. HTTP Semantics, Caching, and Collection Query Errors

### 200 Response for an Empty Collection

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [],
  "page": {
    "limit": 20,
    "nextCursor": null,
    "hasMore": false
  }
}
```

`404` is typically used when the target URI resource is not found, not because a filter returned 0 rows. Of course, authorization policies may deliberately conceal resource existence; that must follow security policy.

### Typical Error Statuses

| Status | Example | Client Behavior |
|---|---|---|
| `400 Bad Request` | Malformed sort/filter/cursor syntax | Fix query or restart pagination. |
| `401 Unauthorized` | Missing or invalid authentication | Re-authenticate. |
| `403 Forbidden` | Not authorized for query or sensitive filter | Do not vary parameters to probe around permissions. |
| `404 Not Found` | Collection/route does not exist or is concealed | Verify URI and permissions. |
| `409 Conflict` | Snapshot/cursor no longer valid per API policy | Refresh the query. |
| `410 Gone` | Snapshot confirmed to have expired | Start a new snapshot if permitted. |
| `422 Unprocessable Content` | Syntactically valid query violating business rules | Adjust filters/limits. |
| `429 Too Many Requests` | Querying too frequently | Back off, honor `Retry-After` if present. |
| `503/504` | Service or gateway unavailable | Bounded retry for GET, observe health. |

For an expired cursor, an API may choose `400`, `409`, or `422` per its contract; **there is no single universal mandatory status**. Provide deterministic errors and recovery guidance rather than forcing the client to decode tokens.

Example RFC 9457 Problem Details:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/invalid-query",
  "title": "Invalid collection query",
  "status": 400,
  "detail": "The requested sort field is not supported.",
  "invalidParams": [
    {"name":"sort","reason":"Use createdAt, updatedAt or orderNumber."}
  ]
}
```

`invalidParams` is a custom extension member, not a required field of RFC 9457.

### Caching and Query Variants

GET is cacheable under HTTP rules, though private collections typically require `Cache-Control: private` or `no-store` depending on sensitivity. Cache keys must distinguish query parameters and variants: `status`, `fields`, `limit`, `cursor`, `Accept`, `Accept-Language` when applicable, plus user/tenant context per design. `ETag` helps revalidate a single representation; **it does not guarantee pages belong to the same snapshot**. When an order changes status, multiple cached collections may need invalidation.

## 16. Query Cost Limits and Reliability

A collection API allowing arbitrary filters, arbitrary sorts, and unlimited page sizes can be exploited to trigger very expensive queries. Bounds must match defined needs.

An example contract:

```text
default limit: 20
max limit: 100
supported sorts: createdAt, updatedAt, orderNumber
max search time range: 90 days for applicable roles
max q length: 200 characters
cursor: valid only with the initiating filter/sort
```

These are **hypothetical parameters**, not universal standards. Such limits let the backend select indexes and protect latency. Avoid full-set counts or unindexed sorts just because a client wants an extra metadata field.

Monitor:

- p95/p99 latency by query shape, actual page size, and detail-open rate after listing.
- Cache hit/miss, CPU/IO, expensive count queries, and `429` rates.
- Cursor errors, throttled queries, and duplicate/skipped counts in concurrency tests.
- Unnecessary response bytes and N+1 request counts.
- Search/read-model lag relative to the authoritative source.

**Good performance must go hand-in-hand with accurate and safe results.** Returning 20 system-wide orders and then filtering down to 3 is not a valid optimization for a task asking for 20 orders the caller is allowed to see.

## 17. When to Have Dedicated Aggregate, Export, or Task-Specific Read-Model Endpoints?

Do not create a separate URL for every UI page, yet do not turn `GET /v1/orders` into an unbounded query language either.

| Need | Typically Suitable Option |
|---|---|
| List of a few dozen records to act on | GET collection with filter/sort/page |
| View data for a single order | GET item by ID |
| Keyword search and multiple criteria | Search endpoint with explicit semantics |
| KPIs by group or status | Aggregate endpoint or read model |
| Export full reconciliation dataset | Export job, snapshot, and download |
| Continuous change synchronization | Change feed/checkpoint |

Example export request:

```http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Idempotency-Key: export-orders-2026-11-store9

{
  "settledFrom": "2026-11-01T00:00:00Z",
  "settledBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

If processed asynchronously:

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{"operationId":"op_901","status":"PENDING"}
```

Using `Location` as the status URL in a `202` response is an **API convention**, not a mandatory HTTP mechanism for all `202` responses. The status endpoint must indicate `PENDING`, `SUCCEEDED`, or `FAILED`; the file is downloaded via an authorized link with a published retention window. If the export-creation POST commits but the response is lost, the idempotency key/operation lookup keeps the client from creating duplicate jobs.

## 18. Describing the Contract in OpenAPI

An abbreviated **OpenAPI 3.1** snippet:

```yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
paths:
  /v1/orders:
    get:
      summary: List orders by authorization and conditions
      parameters:
        - in: query
          name: status
          required: false
          schema:
            type: string
            enum: [PENDING, CONFIRMED, SHIPPED]
        - in: query
          name: sort
          required: false
          schema:
            type: string
            enum: ["-createdAt,-id", "createdAt,id"]
            default: "-createdAt,-id"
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
          schema:
            type: string
          description: Opaque token tied to the original filter, sort and access scope
      responses:
        "200":
          description: Result page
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
                      required: [id, orderNumber, createdAt, status]
                      properties:
                        id:
                          type: string
                        orderNumber:
                          type: string
                        createdAt:
                          type: string
                          format: date-time
                        status:
                          type: string
                  page:
                    type: object
                    required: [limit, hasMore]
                    properties:
                      limit:
                        type: integer
                      nextCursor:
                        type: [string, "null"]
                      hasMore:
                        type: boolean
        "400":
          description: Invalid query
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden
        "429":
          description: Rate limit exceeded
```

This example is **not production-complete**: you must add security schemes, exact summary schemas, detailed errors, and documentation on consistency, limits, cursors, and rate limits. `default` in the schema is an annotation; the server must enforce defaults according to the contract rather than assuming a validator fills them in.

## 19. Testing Collection Queries Across Edge Cases

Contract tests must verify **the exact record set and permissions** alongside status codes and JSON schemas.

| Scenario | Expectation |
|---|---|
| User authorized only for warehouse A, omits warehouse filter | Receives only warehouse A data. |
| User A sends `warehouseId=B` | Cannot bypass permissions; rejected or scoped per contract. |
| Filter `status=PENDING` | Every item belongs to the valid set at the source within committed freshness. |
| Timestamp right on `createdFrom`/`createdBefore` boundary | Included/excluded accurately per the half-open interval. |
| Omitting `limit` | Published default applied. |
| `limit=0` or exceeding max | Error or published handling rule, never an unbounded query. |
| Colliding timestamps | Sort has tie-breaker, returns deterministic order. |
| Invalid sort field | Structured error, no arbitrary SQL generation. |
| Empty result set | `200` + `items: []` with appropriate metadata. |
| Cursor from filter A used with filter B | Rejected from misuse; returns recoverable error. |
| Tenant A cursor used in tenant B | No data or permission leakage via token. |
| Tampered/expired token | Not accepted as proof of permission. |
| Record inserted at top between two requests | Behavior matches committed cursor/offset semantics. |
| Record changes status/sort key between two requests | Does not promise snapshot if none exists; consistency level clearly handled. |
| Summary missing or leaking fields | UI gets needed data; no sensitive data exposed. |
| `totalCount` (if present) | Matches scope, filters, permissions, and committed point in time. |
| Two users from different tenants sharing URL | Shared cache does not mix data. |
| Search index lag | Write actions re-verify state at authoritative source. |
| Export after lost response | Retry with same idempotency key does not unintentionally create a new job. |

### curl Examples

```bash
curl -i --max-time 10 \
  -H 'Accept: application/json' \
  -H 'Authorization: Bearer <test_token>' \
  'https://api.example.test/v1/orders?status=PENDING&sort=-createdAt,-id&limit=20'
```

When fetching the next page, encode query parameters safely:

```bash
curl -i --max-time 10 \
  -H 'Authorization: Bearer <test_token>' \
  --get \
  --data-urlencode 'status=PENDING' \
  --data-urlencode 'sort=-createdAt,-id' \
  --data-urlencode 'limit=20' \
  --data-urlencode 'cursor=<opaque_cursor_from_previous_response>' \
  'https://api.example.test/v1/orders'
```

`example.test` is an example domain only. In real environments, use safe test credentials and assert results against purposeful fixtures; `items.length <= limit` is not enough to prove the right records or permissions were enforced.

## 20. Case Study Exercise: Order Dashboard and Reconciliation

A retail platform has five million orders and three consumers:

- **Warehouse staff:** 25 `CONFIRMED` orders in their warehouse, prioritizing earliest packing deadlines, needing order number and package count.
- **Support agents:** look up by order number or a selected customer; view 30-day history and open details when needed.
- **Accounting:** export all orders settled in the month for reconciliation, requiring zero missing or duplicate records.

The Orders Service is the authoritative source; the Search Index lags by a few seconds. One team proposes providing `GET /orders?limit=5000000` and letting clients filter themselves.

**Answer the following:**

1. What record set, summary fields, and ordering does each consumer need?
2. Which tasks use GET collection; which use lookup, read model, or export job?
3. Why does a 5-million-row GET fail to satisfy strict reconciliation requirements?
4. When two orders share the same packing deadline, what tie-breaker is needed?
5. How can offset duplicate or skip items when a new order is inserted? What does a cursor help with, and what guarantee does it still lack?
6. When the Search Index does not yet show a newly created order, can you conclude the order does not exist?
7. At what stage must warehouse and tenant permissions be applied?
8. If a client sends `sort=creditCardNumber` or `limit=100000`, how should the contract handle it?
9. When accounting needs an exact record count, is `totalCount` alone enough to verify an export?
10. Name at least five contract tests covering correctness, security, and performance.

**Suggested Solution:**

- **Warehouse:** filter `status=CONFIRMED` and authorized warehouse, sort `packingDeadlineAt ASC, id ASC`; return `id`, `orderNumber`, `packageCount`, `packingDeadlineAt`, `status`; page size 25.
- **Support:** look up order number within a unique scope or filter by customer/time, return summary and authorized GET item link.
- **Accounting:** export job with snapshot/checkpoint and cutoff timestamp based on `settledAt`; return a tracking URL followed by an authorized result file.
- **Pagination:** offset easily shifts on inserts/deletes. Cursors reduce position shifting but do not automatically create a snapshot when statuses and sort keys mutate.
- **Freshness:** absence from the Search Index does not mean the Orders Service lacks the order.
- **Security:** enforce permissions in the logical query before sort/page; never allow filters or user codes to cross tenant boundaries.
- **Errors:** invalid parameters return `400` or `422` per contract; disallow sorting on secret fields.
- **Reconciliation:** requires a snapshot or watermark, late-arriving record rules, and finalized data—not just a count from a mutating set.

Extension exercise: create six orders with two colliding timestamps, define two pages with `limit=2`, and insert a new order after the first page. Write out the offset and cursor outcomes; propose a snapshot mechanism for cases requiring the complete set.

## 21. Pre-Release Checklist for a Collection API

- [ ] Consumer task is described in terms of specific decisions and goals.
- [ ] Record set, permission scope, and authoritative source are defined.
- [ ] Filter and search are distinguished, with schemas, operators, defaults, and limits.
- [ ] Time ranges specify timezone, precision, and boundary inclusivity.
- [ ] Sort uses an allowlist, tie-breaker, and null-ordering rules.
- [ ] Response provides a summary sufficient for the task without overfetching sensitive data.
- [ ] Detail/`include`/projection have permissions and bounds.
- [ ] Pagination defines default/max, cursor/offset, navigation, and expiration semantics.
- [ ] `totalCount` (if present) specifies accuracy, scope, and cost.
- [ ] Empty collection is distinguished from nonexistent resource; errors have a stable format.
- [ ] Caching, ETag, data minimization, and tenant permissions are controlled.
- [ ] Queries do not accept arbitrary client-constructed expressions or SQL.
- [ ] Query cost limits, rate limits, and real observability metrics are in place.
- [ ] Data used for write commands is verified against the authoritative source.
- [ ] Exports and change feeds are separated when collection paging does not fit.
- [ ] Contract tests cover concurrency, lagged data, cursors, permissions, and compatibility.

## 22. Conclusion

**The returned dataset must match the consumer's task**, rather than exposing every record and field the system can query. For every collection API, clarify *which records*, *visible to whom*, *which fields*, *in what order*, and *how many per call*.

Filters, search, sorting, summary/detail, pagination, and metadata are **part of the communication contract**. Offset is easy to understand but can duplicate or skip items when data changes; cursors work well for traversing a stable order but do not guarantee a snapshot on their own. For analytics, reconciliation, and change synchronization, design aggregates, exports, or change feeds with appropriate consistency guarantees and data cutoffs. Correctness, authorization, compatibility, and performance must all be tested together.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (GET, URI, status, representation); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (caching); [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986) (queries and encoding); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (navigation links); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (query/response schemas).
