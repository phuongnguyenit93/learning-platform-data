# Reducing Call Counts Through Task-Oriented Design and Appropriate Granularity

## 1. One Screen, 42 Requests: Is the Problem Only Network?

Suppose a warehouse management app needs to display **20 orders ready for packing**, each showing order number, package count, deadline, and status. The screen also shows the recipient's name and warehouse name.

A client currently executes:

```text
1 GET /v1/orders?status=READY&limit=20

20 GET /v1/orders/{orderId}/customer
20 GET /v1/orders/{orderId}/warehouse

1 GET /v1/me/permissions

Total: 42 HTTP requests to render one screen.
```

You could optimize by opening parallel requests, enabling HTTP/2, or placing a CDN in front, yet if every order still requires fetching two related resources, the app continues spending logical connections, CPU, authentication, logging, quotas, and backend query trips. This is a symptom of an API with **too many round trips (*chatty API*)**.

One team proposes solving it by returning all order data, customer details, warehouse details, invoices, payments, and shipping history in one giant response. Request count drops, yet byte size, processing latency, data exposure risk, and server complexity rise.

**The right problem is not "how to force everything into one request at any cost," but "how to provide the right representation so a consumer can complete a task with suitable total cost and complexity."**

This lesson belongs to the **Performance, Caching, and Resource Utilization** chapter of `INTEGRATION_API_FUNDAMENTALS`. The module builds the foundation of API design as a **communication contract between systems**: request–response, exchanged data, HTTP, errors, versioning, security, reliability, performance, and compatibility. Every one of these concerns surfaces when deciding how to aggregate data, choose granularity, and design an API serving multiple consumers.

**After this lesson**, you can:

1. Spot request waterfalls, N+1 requests, and **overfetching/underfetching**.
2. Move from a **consumer task** to appropriate summary, detail, projection, expansion, and composite representations.
3. Weigh **batching, aggregates/read models, Backend for Frontend (BFF)**, and caching without turning the API into an unbounded query engine.
4. Design pagination, size bounds, per-resource authorization, error semantics, and consistency when combining data.
5. Measure total latency, bytes, backend fan-out, and cost per task rather than counting HTTP requests alone.
6. Write tests preventing cross-tenant leaks, batch partial-failure bugs, stale cache issues, and schema compatibility breaks.

## 2. Start from What the User Needs to Accomplish

Never design a collection API simply by mapping tables `orders`, `customers`, `warehouses`, and `order_items` straight to endpoints and leaving every client to assemble the same screen itself.

For a consumer, clarify:

| Question | Example Packing Task |
|---|---|
| **Who is the consumer?** | Warehouse staff assigned to an authorized warehouse |
| **What decision must be made?** | Pick orders nearing their deadline to start packing |
| **Which record set?** | `READY` orders in the permitted warehouse, 20 rows at a time |
| **Detail level on the list?** | Order number, authorized display name, package count, deadline, status |
| **Info needed when opening a row?** | Line items, packing instructions, authorized delivery address |
| **Does data change rapidly?** | Status and deadlines can change continuously |
| **Is an exact total count needed?** | Usually only whether a next page exists, not a full COUNT |
| **Consistency requirements?** | The list may lag slightly; starting packing must re-verify |
| **Expected load?** | Hundreds of staff refreshing, scrolling, and opening details |
| **Privacy risks?** | Do not expose phone numbers or payment details unnecessarily |

**The goal is a dataset shaped around the valid actions the client must perform**, not dumping everything the service owns.

### Matrix of Tasks Using the Same Data

| Task | What Data Is Needed? | Suggested Interaction |
|---|---|---|
| List of orders to process | 20 order summaries, package counts, warehouse name | GET collection with tailored summary |
| Open single order details | Order, item lines, permitted shipping details | GET item/detail |
| Look up multiple selected IDs | 30 specific order summaries | Bounded batch lookup if needed |
| Status dashboard | Counts/totals by group and time window | Aggregate/read model |
| Export reconciliation ledger | Full period result set with snapshot | Export job and download resource |
| Sync changed orders | Changes since checkpoint | Change feed/webhook + detail query as needed |
| Pay for an order | Payment creation intent and reconcilable result | Command API with idempotency, not just bundled GET |

Different rows do not need to share the same endpoint, schema, or freshness guarantee.

## 3. Why Does Call Count Affect Performance?

Each request can incur:

- Transit time for the request to reach gateway/service and the response to return.
- Routing, authentication, authorization, tracing/logging, rate-limit checking.
- Database/cache queries or upstream calls.
- JSON encoding/decoding, compression/decompression, and memory allocation.
- Risks of timeouts, retries, and state changes across separate calls.

One request does not mean one new TCP/TLS round trip: HTTP/2 or HTTP/3 can multiplex many HTTP requests over suitable connections. **However, server-side logical operations and total fan-out do not vanish merely by changing protocols.**

### 3.1. Critical-Path Cost, Not Just Request Count

If 40 calls run **sequentially**, total latency approaches the sum of individual call latencies plus client work. If many calls run **in parallel**, elapsed time is shaped by the critical path, concurrency limits, tail latency, and shared bottlenecks.

Illustrative example only:

```text
Scenario A: 20 detail GETs sequentially, 80 ms each
→ these GETs alone can take roughly 20 × 80 ms = 1,600 ms

Scenario B: same 20 GETs in parallel capped at 5 concurrent
→ at least multiple waves; total time is not simply 80 ms

Scenario C: one summary GET returning the fields the UI needs
→ cuts request count, though still depends on size, DB query, and cache
```

**These numbers are not real benchmarks.** You cannot conclude a composite endpoint is faster simply because HTTP call count dropped; internally it might fan out into 40 upstream calls.

### 3.2. Total Cost Measurement Model

One perspective:

```text
Task latency = time UI has enough data for the user to act
             - time UI started fetching data

Task cost = client/network bytes + API compute + upstream calls
          + DB/IO + cache/storage usage + retry/operational cost
```

For each task, measure **response times at percentiles, request count, bytes, backend query count, error rate, and data freshness**, rather than reporting only "cut 42 requests down to 1."

## 4. Spotting Request Waterfalls and N+1

**N+1 requests** occur when fetching a list of N items and then calling one or more APIs for each item.

```mermaid
sequenceDiagram
    participant UI as Warehouse UI
    participant API as Orders API
    participant C as Customers API
    UI->>API: GET /orders?limit=3
    API-->>UI: [o1, o2, o3]
    UI->>C: GET /customers/c1
    C-->>UI: customer c1
    UI->>C: GET /customers/c2
    C-->>UI: customer c2
    UI->>C: GET /customers/c3
    C-->>UI: customer c3
    Note over UI,C: 1 list request + N per-item requests
```

If each order also fetches a warehouse, the pattern becomes `1 + 2N`. As N grows with page size, calls scale linearly even though the UI only needs a couple of fields from the related objects.

### 4.1. Do Not Fix N+1 on the Frontend Only

Even when the UI receives a single response:

```text
GET /v1/warehouse-work-queue?limit=20
```

the backend might quietly execute:

```text
1 orders query
20 customer queries
20 warehouse queries
= 41 DB queries
```

This is **N+1 database queries** or backend fan-out, which does not disappear by merging HTTP responses. You need batch lookups, joins/read models, dataloaders, or queries optimized for the data source and permissions.

### 4.2. Measure in the Right Places

- Client: HTTP request count, request waterfall, bytes, time-to-interaction.
- Gateway: request rate, tail latency, cache hits, throttling.
- API: request tracing, downstream calls per request.
- DB: query count, index usage, scanned rows, lock contention.
- Related services: fan-out, p95/p99, and overload when many screens open concurrently.

## 5. Granularity Is a Contract Decision

A **fine-grained API** exposes small/individual resources with clear responsibilities, though clients may need many calls. A **coarse-grained API** bundles larger data/actions into one call, reducing overhead at the cost of higher payload weight and coupling.

| Option | Benefits | Risks |
|---|---|---|
| Small per-resource endpoints | Clear reuse, authorization, and per-item caching | Clients need many round trips |
| Summary collection | Enough data for lists, bounded page size | Need to decide which summary fields are useful |
| Item detail | Details evolve independently | Only suited after user selects an item |
| Bounded expansion/include | Cuts calls for commonly needed relations | Body size and query complexity can grow |
| Batch lookup | Multiple items by ID in one request | Partial failures, per-item quotas, complex caching |
| Composite endpoint/BFF | Tailored to a specific workflow | UI coupling and multi-service orchestration |
| Aggregate/read model | Returns KPIs aligned with decisions | Freshness, update lag, and consistency |
| Export/asynchronous | Fetches bulk volumes without holding HTTP open | Needs status, permissions, retention, and file download |

**No single granularity fits all consumers.** The aim is **just enough** requests to complete the task, not one mega-endpoint serving every screen and all data.

## 6. Summary and Detail: Enough for the List, Deep When Needed

A collection returning only `id` and `status` may starve the UI. A collection embedding all order lines, notes, payments, and addresses is bloated.

### 6.1. List Contract

```http
GET /v1/warehouse-work-queue?status=READY&sort=packingDeadlineAt,id&limit=2 HTTP/1.1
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
      "id": "ord_401",
      "orderNumber": "WEB-401",
      "status": "READY",
      "warehouse": {
        "id": "wh_9",
        "displayName": "Kho Quận 7"
      },
      "recipientDisplayName": "Nguyễn A.",
      "packageCount": 2,
      "packingDeadlineAt": "2026-11-27T12:00:00Z",
      "_links": {"self": "/v1/orders/ord_401"}
    },
    {
      "id": "ord_402",
      "orderNumber": "WEB-402",
      "status": "READY",
      "warehouse": {
        "id": "wh_9",
        "displayName": "Kho Quận 7"
      },
      "recipientDisplayName": "Trần B.",
      "packageCount": 1,
      "packingDeadlineAt": "2026-11-27T12:10:00Z",
      "_links": {"self": "/v1/orders/ord_402"}
    }
  ],
  "page": {
    "limit": 2,
    "nextCursor": "opaque-example-token",
    "hasMore": true
  }
}
```

This is an **illustrative application schema**, not a mandatory HTTP format. The list supplies **the fields needed to choose work**, avoiding full addresses or sensitive customer information.

### 6.2. When Opening Details

```http
GET /v1/orders/ord_401 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "id": "ord_401",
  "orderNumber": "WEB-401",
  "status": "READY",
  "warehouseId": "wh_9",
  "items": [
    {"sku":"sku_19","quantity":2,"packingType":"FRAGILE"},
    {"sku":"sku_31","quantity":1,"packingType":"STANDARD"}
  ],
  "shipping": {
    "recipient": "Nguyễn A.",
    "address": "Address returned only to users authorized to pack the order"
  }
}
```

In practice, shipping fields must undergo object-, tenant-, and field-level authorization. Showing a placeholder string here does **not** imply everyone viewing the summary can view full addresses.

### 6.3. Why Is This Better Than "Return Everything"?

Users may scan 100 rows yet open details for only 3. Returning 100 full-detail records transfers lots of unused data. Separating summary and detail keeps list responses light, lets distinct parts be cached appropriately, and narrows data exposure.

## 7. Resource Modeling: When to Group, When to Split?

Sub-resources deserve separation when they have distinct lifecycles, permissions, versions, or access patterns. Still, **not every field needs its own endpoint**.

Example:

```text
GET /v1/orders/ord_401
GET /v1/orders/ord_401/status
GET /v1/orders/ord_401/amount
GET /v1/orders/ord_401/currency
GET /v1/orders/ord_401/customer-name
```

If clients always need status, amount, and currency to render a row, splitting every field into a separate GET is overly fine-grained. Cohesive, tightly related attributes of an order representation belong together.

Conversely:

```text
GET /v1/orders/ord_401
GET /v1/orders/ord_401/shipments/shp_99
GET /v1/orders/ord_401/refunds/ref_17
```

Shipments and refunds can be standalone resources because they have separate workflows, access controls, and states—there is no need to embed all of them in every order GET.

**Balancing principle:** define resource boundaries by business semantics, then provide summary, expansion, or composite representations when consumers routinely need coordinated data.

## 8. Sparse Fieldsets: Fetch Only Needed Fields

An API may let clients request a subset of fields:

```http
GET /v1/orders?status=READY&fields=id,orderNumber,status,packingDeadlineAt&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

`fields` is an **API-defined example parameter**, not a built-in HTTP standard.

The benefit is fewer **returned bytes** and avoiding unneeded data at the client. However, if the backend still fetches all relations before filtering the JSON, DB/upstream calls will not drop.

### What a Projection Contract Must Answer

- Which fields are selectable, and which are always returned (`id`, `type`, version)?
- What is the default when `fields` is omitted?
- Are fields outside the allowlist rejected or ignored?
- Is `fields=` (empty) valid?
- Does a user lacking permission for a field get `403` or a response omitting the field per policy?
- Are nested field paths supported, and to what depth?
- When the same URI uses different projections, how are cache keys and ETags computed?
- Does adding/removing fields in the default view affect older clients?

### Do Not Let Projection Bypass Authorization

A client sends:

```text
fields=id,status,customerPhone,paymentCardDetails
```

The server must enforce **field-level authorization** and restrict sensitive data; knowing a field name or having permission to view an order does not grant access to every attribute.

## 9. Bounded Include: Cutting Round Trips for Common Relations

When clients need an order along with part of its warehouse info, the API can support:

```http
GET /v1/orders/ord_401?include=warehouse HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

The response can embed a warehouse summary instead of forcing a separate GET:

```json
{
  "id": "ord_401",
  "status": "READY",
  "warehouseId": "wh_9",
  "warehouse": {
    "id": "wh_9",
    "displayName": "Kho Quận 7"
  }
}
```

**An `include` convention is not a built-in feature of REST or HTTP.** If supported, you must:

1. Maintain an allowlist of relation names, such as `warehouse`, `summaryItems`.
2. Limit expansion count and **depth**, disallowing unbounded cycles.
3. Limit child item counts, response size, and query cost.
4. Check object-level and field-level authorization on **every embedded resource**.
5. Define semantics when a relation is missing, unauthorized, or its upstream temporarily fails.
6. Handle cache variation and conditional validators for the resulting representation.
7. Measure backend fan-out to avoid "fewer client GETs, more server queries."

### Why Unbounded Include Is Dangerous

```text
include=customer.orders.items.product.supplier.orders...
```

A data graph with cycles or high fan-out can trigger thousands of queries, massive bodies, and data-leak surfaces. Never allow arbitrary depth/relationships just because one use case wants a warehouse name.

## 10. Batch Lookup: Multiple IDs in One Request

A UI has 30 selected orders and needs to refresh their status badges. Instead of 30 GETs, the API can offer a bounded **batch lookup** in one call.

Example choice using `POST` to pass an ID list in the request body:

```http
POST /v1/orders/batch-lookup HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Content-Type: application/json
Accept: application/json

{
  "ids": ["ord_401", "ord_402", "ord_403"],
  "fields": ["id", "status", "packingDeadlineAt"]
}
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "results": [
    {"id":"ord_401","status":"OK","item":{"id":"ord_401","statusValue":"READY"}},
    {"id":"ord_402","status":"OK","item":{"id":"ord_402","statusValue":"PACKING"}},
    {"id":"ord_403","status":"NOT_AVAILABLE"}
  ]
}
```

This is a **custom contract**. `POST` is used because inputs may exceed convenient query-string lengths; **`POST` is not automatically safe or idempotent in HTTP, and caching differs from GET**. The API should document batch-lookup as logically read-only and not rely on default GET caching. For small ID sets, `GET /orders?ids=...` can also work if URL/semantics are clear.

### 10.1. Batch Bounds Must Be Defined

- Maximum IDs, total body bytes, ID length, duplicate IDs?
- Do results preserve input order?
- Return one result per input or only found items?
- Are missing items and unauthorized items distinguished?
- If one item fails, does the whole batch fail or just that item?
- How much parallelism can the server use, and what is the overall timeout?
- Is quota counted per batch or per **item/cost unit**?
- Does the batch share a single snapshot, or can items reflect different moments?

### 10.2. Never Let Responses Reveal Unauthorized Data

A batch may contain IDs across tenants. For IDs the caller cannot read, the API may return the same `NOT_AVAILABLE` status as "non-existent" to avoid leaking existence. **Never return a forbidden item** simply because it sits alongside valid IDs.

### 10.3. HTTP 200 and Per-Item Errors

A `200 OK` on a batch lookup may mean only **the batch request was processed per schema**, not that every item succeeded. Using `results[]` with per-item statuses defined by contract is a clean choice. `207 Multi-Status` comes from WebDAV and **is not mandatory for every batch API**; avoid using it merely because a batch holds multiple results unless you explicitly design and document its semantics.

## 11. Batch Writes Are Harder Than Batch Reads

Combining 10 read-only GETs is fundamentally different from combining 10 inventory adjustments.

Example:

```http
POST /v1/stock-adjustment-batches HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: stock-adjust-batch-771
Content-Type: application/json

{
  "adjustments": [
    {"sku":"sku_19","delta":-2},
    {"sku":"sku_31","delta":-1}
  ]
}
```

Before choosing a batch write, define:

- **Atomicity:** all-or-nothing, or can individual items succeed independently?
- **Authorization:** is the caller permitted for each SKU/warehouse?
- **Validation:** does one invalid item fail the batch or only that item?
- **Concurrency:** can the same SKU be updated concurrently by another batch?
- **Idempotency:** will retrying after a timeout deduct stock twice?
- **Ordering:** does item order affect the outcome?
- **Status/recovery:** how does the client inspect per-item outcomes after a lost response?
- **Bounds:** could oversized batches hold long locks, bloat transactions, or time out?

### 11.1. Two Different Semantics

| Batch Mode | Semantics | Consequences |
|---|---|---|
| **Atomic all-or-nothing** | One transaction/coordination scope; on error, no item commits within the guaranteed boundary | Easier to reason about, yet can increase lock contention and cost; hard to guarantee atomically across external systems |
| **Partial success** | Some items commit while others fail | Must return per-item results, support reconciliation, and ensure non-duplicating retries |

**Never advertise a batch as atomic if it calls multiple external services without a genuine distributed transaction.** When atomicity is infeasible, document partial effects and how clients recover.

### 11.2. Idempotency Must Bind to Batch Intent

If a batch commits its first item and the response drops, a client retrying with a new key could deduct stock twice. You need an idempotency key/fingerprint for the whole batch or per-item IDs per contract, along with a result store and reconciliation path for mid-flight errors.

## 12. Composite Endpoints and Backend for Frontend (BFF)

A dashboard often needs data from several bounded contexts:

```text
Orders Service: orders awaiting work
Warehouse Service: warehouse name / capacity
Permissions Service: actions allowed for user
```

Instead of having the frontend call every service over the network, a **composite endpoint or BFF** aggregates what the task requires:

```http
GET /v1/warehouse-dashboard?warehouseId=wh_9&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Accept: application/json
```

```json
{
  "workQueue": [
    {
      "orderId": "ord_401",
      "orderNumber": "WEB-401",
      "deadlineAt": "2026-11-27T12:00:00Z",
      "packageCount": 2
    }
  ],
  "warehouse": {
    "id": "wh_9",
    "displayName": "Kho Quận 7"
  },
  "capabilities": {
    "canStartPacking": true
  },
  "generatedAt": "2026-11-27T09:00:00Z"
}
```

A **BFF** serves the needs of a specific client family (web/mobile), yet should not merely mirror every screen widget into an endpoint changing weekly without a versioning/ownership strategy.

### 12.1. Who Owns the Meaning of the Data?

A BFF can *compose* data; order state transitions and business authorization still belong to **the authoritative services**. Never let the BFF become a "source of truth" merely because it combines responses.

### 12.2. Backends Must Avoid N+1

A BFF should call supported batch, aggregate, or read-model APIs; if it makes 1 + 2N upstream GETs, mobile request count drops while backend load remains unreduced.

### 12.3. Composite Does Not Mean All Fields Come from the Same Instant

Orders and Warehouse may read from different snapshots or replicas. `generatedAt` only states when the response was assembled—it **does not prove all sections share one snapshot**. If business logic requires strong consistency, design an explicit mechanism or expose per-source freshness.

## 13. Aggregates and Read Models for Summary Questions

A management dashboard only asks:

```text
How many READY orders today?
How many orders missed SLA?
Total packages to pack per warehouse?
```

Poor design:

```text
GET /orders?limit=10000
→ Client downloads all 10,000 orders and counts, groups, and sums locally.
```

Task-oriented design:

```http
GET /v1/warehouse-metrics?warehouseId=wh_9&from=2026-11-27T00%3A00%3A00Z&before=2026-11-28T00%3A00%3A00Z HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

```json
{
  "warehouseId": "wh_9",
  "asOf": "2026-11-27T09:00:00Z",
  "metrics": {
    "readyOrders": 84,
    "overdueOrders": 7,
    "packagesToPack": 121
  }
}
```

An aggregate/read model can use indexes, materialized views, or event pipelines. It cuts bytes and client query loops, yet requires defining:

- The **authoritative source** and how metrics are aggregated.
- Time filters, timezones, and inclusive/exclusive bounds.
- Maximum/committed update lag.
- Tenant/permission scope when counting.
- How late-arriving updates, cancellations, or status transitions are reflected.
- Differences between estimated metrics and exact reconciliation numbers.

**Fast display KPIs do not replace closed ledgers/snapshots** when financial accuracy is required.

## 14. Search, Filtering, and Pagination Prevent Bulk Refetches

A client needing "the 20 orders with earliest deadlines in warehouse wh_9" should not download 500 orders and filter locally.

```http
GET /v1/orders?status=READY&warehouseId=wh_9&sort=packingDeadlineAt,id&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
```

The server must apply:

1. Authentication and **authorization scope** (tenant/warehouse/resource).
2. Permitted filters.
3. Allowlisted sorting with a stable tie-breaker.
4. Contract pagination **after authorization**.
5. Suitable summary fields.
6. Navigation metadata, such as `hasMore`/`nextCursor`.

### 14.1. Page Size Is a Bound, Not an Infinite Lever

Setting `limit=100000` reduces HTTP requests yet increases memory, query latency, network load, and timeout risk. Choose page size by consumer behavior and SLOs with clear defaults/maxima; for large sets, use cursors, snapshots, or exports as needed.

### 14.2. Cursors Do Not Automatically Create Snapshots

Cursor/keyset pagination tracks a position, avoiding offset-shift issues on inserts/deletes, yet records changing status or sort keys can still move across pages. To **read an entire consistent set at one point in time**, use snapshots or checkpointed sources.

### 14.3. Exact totalCount Is Not Always Necessary

Infinite-scroll UIs often only need `hasMore`. Running `COUNT(*)` over huge datasets or complex permission filters can be expensive; if reporting totals, define scope, timing, and accuracy.

## 15. Caching Reduces Actual Calls to Origin

When clients repeat the same GET for unchanged data, valid caching cuts backend requests. Yet **caching does not replace task-oriented response design**: a cached 10 MB JSON file still requires downloading and decoding if the client lacks an appropriate local copy.

Two scenarios must be distinguished.

### 15.1. Fresh Cache: May Need No Network Request

The server publishes a reusable public response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=300
ETag: "catalog-v17"

{"items":[{"sku":"sku_19","name":"Hộp đựng A"}]}
```

Within its freshness window and matching key/request rules, a cache can serve the representation without hitting the origin. This is a **public catalog** example; never copy this `public` policy onto private user data.

### 15.2. Revalidation: Saves Bytes, Not Always HTTP Calls

When cached data goes stale, a client can send:

```http
GET /v1/catalog HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v17"
```

If unchanged and valid:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v17"
Cache-Control: public, max-age=300
```

The client/cache reuses the stored representation, saving download bytes. Still, a request reaches the server to revalidate, so **`304` mainly saves bandwidth and body processing, not HTTP request count**.

### 15.3. `no-cache` Differs from `no-store`

- `Cache-Control: no-store`: caches must not store the request/response per directive rules; suitable for preventing retention of sensitive content.
- `Cache-Control: no-cache`: caches **may store** the response but must revalidate with the origin before reusing the representation.
- `Cache-Control: private`: response is for private caches, not shared caches per semantics.
- `max-age`: indicates freshness lifetime under HTTP caching rules.

The name `no-cache` is misleading: it **does not mean "do not store in cache."** To protect sensitive data, pick appropriate directives and access controls.

## 16. Cache Keys, Permissions, and Data Variants

Two requests:

```text
GET /v1/orders?status=READY&limit=20
GET /v1/orders?status=SHIPPED&limit=20
```

do not return the same representation. Adding `fields` or `include` changes the response too. Cache keys must reflect everything affecting data:

- URI and query params: filters, sort, page/cursor, fields, include.
- Request headers driving variants per `Vary`, e.g., `Accept-Language` when advertised.
- User, app, tenant, and authorization scope per cache design.
- Data/representation version when using validators.
- Revocation/invalidation policy when permissions or data change.

### Cross-Tenant Cache Risk

A cache keying only on `GET /v1/orders?limit=20` while ignoring tenant can serve tenant A's list to tenant B. That is a severe data leak, even when status codes are 200 and the app authenticates callers.

Responses holding private data typically need `Cache-Control: private` or `no-store` depending on sensitivity; shared caches have special rules for requests carrying `Authorization` per RFC 9111. **Never assume a cache automatically partitions by tenant if key configs or headers are wrong.**

### ETags Must Also Follow Representations

The `ETag` for a list summary with `fields=id,status` must not be assumed to match a representation with `include=customer`. When representations differ, validators and conditional requests must reflect those differences per HTTP caching semantics.

## 17. Preventing Duplicate Concurrent Requests: Coalescing and Client Caches

Suppose a UI has three widgets all needing the current user's profile. If each sends:

```http
GET /v1/me/profile HTTP/1.1
```

at render time, the server receives three identical requests within milliseconds.

**Request coalescing / in-flight deduplication** lets multiple callers within the same app share **one in-flight promise/request** when credentials, URI, method, and semantically equivalent parameters match.

```text
Widget A ─┐
Widget B ─┼── shared in-flight GET /me/profile ──> API
Widget C ─┘
```

Safeguards needed:

- Never mix requests across **different user/tenant/token contexts**.
- One widget canceling must not abort the shared request while other widgets still need it.
- Failure retries should follow a shared policy instead of each subscriber triggering separate retry storms.
- Invalidate caches when profile or permissions change.
- Do not retain responses containing PII longer than policy allows.

Coalescing eliminates duplicate requests **within the same client/app instance**; it differs from multi-tier HTTP caching and does not optimize backend DB queries on its own.

## 18. BFFs and GraphQL Do Not Automatically Eliminate Backend Fan-out

Some apps use GraphQL so clients request exact fields, or a BFF to combine multiple REST resources. These patterns **can** cut calls between client and API gateway, yet carry three risks:

1. BFF/GraphQL resolvers execute **N+1 queries** per item.
2. Dynamic queries request overly deep or wide relation graphs.
3. Object/field authorization gets skipped because services trust that the gateway authenticated the user.

### Example of a Deceptively Expensive Query

```graphql
query WarehouseQueue {
  orders(status: READY, limit: 20) {
    id
    orderNumber
    warehouse { displayName }
    items { sku quantity }
  }
}
```

One GraphQL HTTP request does not equal one DB query. Efficiency requires batch resolvers/dataloaders, query cost/depth limits, per-object authorization, and backend metrics.

### When Are BFF/GraphQL Unnecessary?

If one collection summary GET already serves the task cleanly and works for multiple clients, adding an orchestration layer only adds latency, failure points, and operational cost. **Architectural complexity must justify itself with measured gains.**

## 19. Minimize Call Count Without Creating "Giant" Responses

Aggregation follows a **cost curve**:

| Aggregation Level | Desired Result | Risks |
|---|---|---|
| Too fine | Clear individual resources | High network/request overhead, waterfalls |
| Task-aligned | Few calls, modest responses | Requires agreeing on summaries/relations |
| Too coarse | Looks "one-shot" | Overfetching, memory spikes, timeouts, parser CPU, complex auth |
| Unbounded | Client asks for arbitrary graphs/sets | Uncontrolled DoS/cost, hard-to-meet SLOs |

Set clear bounds:

- Default/max page size.
- Max batch items and total bytes.
- Max include depth/relation count.
- Max response bytes or related resources.
- Max query cost and execution duration.
- Bounded downstream concurrency.
- Per-hop and overall request deadlines.

If the dataset is genuinely huge, the answer is not raising `limit` infinitely, but controlled **streaming, export jobs, or checkpoints**.

## 20. Freshness and Consistency When Combining Data

A composite API might return:

```json
{
  "order": {
    "id": "ord_401",
    "status": "READY",
    "asOf": "2026-11-27T09:00:00Z"
  },
  "inventory": {
    "sku": "sku_19",
    "availableQuantity": 7,
    "asOf": "2026-11-27T08:59:50Z"
  }
}
```

Components can originate from **two systems or caches with different lag**. Bundling them into one JSON payload does not create **a shared transaction or snapshot**.

Options include:

- **Eventual consistency:** expose lag and `asOf` timestamps where appropriate.
- **Read-your-writes** for flows that must reflect the user's own latest write.
- **Snapshots/watermarks:** for reports or full scans.
- **Authority check before writes:** UI summaries can be stale; the authoritative service re-verifies version/state.
- **ETag/If-Match:** protect updates against lost updates; never treat cache freshness as a concurrency lock.

### A Screen Can Tolerate Lag; Business Commands Cannot

An order list may display `READY` from an unsynced read model, yet `POST /orders/ord_401/start-packing` must verify status and authorization against the **authoritative source**—never execute based solely on a snapshot the UI read seconds earlier.

## 21. When Not to Bundle Operations

Cutting request counts must never erase important business boundaries:

- **Different permission levels:** viewing orders and viewing sensitive payment data should not always be returned together.
- **Different freshness profiles:** static catalogs cache long, inventory changes rapidly; bundling can ruin cache efficiency.
- **Different lifecycles:** file uploads, job statuses, and report outputs need separate states and retention.
- **Independent write side effects:** creating an order, paying, and shipping should not become one "mega POST" without clear workflows/compensation.
- **Data rarely used together:** eagerly loading all relations increases overfetching.
- **Unreliable external sources:** a composite waiting synchronously on all upstreams turns one minor outage into a full-screen failure.

An API can return a **minimal summary** for the main screen and **links to separate resources** for secondary steps. Intentional separation sometimes beats bundling.

## 22. Partial Failures and Multi-Source Aggregation

A composite endpoint calls Orders, Warehouse, and Permissions. If the Warehouse API slows down, the server must decide:

- Fail the entire request?
- Return the order list without warehouse display names?
- Return a cached value with freshness metadata?
- Return a `partial` state clearly reporting the missing piece?

**Never fabricate dummy values as accurate data when a source fails.**

A **contractual partial-success** response might look like:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id":"ord_401","status":"READY"}
  ],
  "meta": {
    "completeness": "PARTIAL",
    "unavailableSections": ["warehouseDisplayNames"]
  }
}
```

Here `200` is chosen because **the composite request returns an interpretable schema**, while missing data is explicitly flagged via `completeness`. Another API may fail completely if missing sections make the result unusable; define that boundary clearly.

**Never use `206 Partial Content` for business-level partial JSON.** `206` carries HTTP byte-range semantics; `207 Multi-Status` is not mandatory for composites/batches outside explicitly designed contexts.

### 22.1. Fallbacks Must Fail Safely

If Permissions Service times out, **never default to `canStartPacking=true`**. Fail closed, hide action buttons, or let the authoritative business API decide when invoked. Descriptive data (warehouse name) has different fallback rules than authorization decisions.

### 22.2. Timeouts and Bulkheads

Composites need upstream deadlines and concurrency bounds so they never hang indefinitely or open runaway calls. One slow source must not exhaust pools and stall every other request. Multi-layer retries can amplify load; apply separate retry budgets.

## 23. Long Tasks: Use Async Exports Instead of Client-Side Full Pagination

Accounting needs to export **millions of transactions** for a period. Do not make browsers fetch tens of thousands of pages and stitch CSVs when the requirement is a complete, timestamped, auditable dataset.

A possible protocol:

```http
POST /v1/order-exports HTTP/1.1
Host: api.example.test
Authorization: Bearer <access_token>
Idempotency-Key: export-orders-tenant9-2026-11-v1
Content-Type: application/json

{
  "settledFrom": "2026-11-01T00:00:00Z",
  "settledBefore": "2026-12-01T00:00:00Z",
  "format": "csv"
}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_901
Content-Type: application/json
Cache-Control: private, no-store

{"operationId":"op_901","state":"QUEUED"}
```

The client then polls status or receives a webhook and downloads the file once ready.

**Async jobs do not automatically reduce total HTTP requests**: polling can generate many calls. They prevent long-lived requests, decouple heavy processing from the UI, and support snapshots/downloads. Polling needs backoff, rate limits, and durable state. If the POST response drops, use a stable idempotency key to avoid duplicate jobs.

## 24. Never Trade Permissions and Safety for Fewer Calls

Bundling multiple resources in one request can cross authorization boundaries:

```text
GET /v1/orders?include=customers,payments,attachments
```

A caller permitted to read order summaries **is not automatically allowed to read payment info, attachments, or another user's records**. When bundling, the server must authorize **every embedded resource and field**.

### 24.1. Core Security Requirements

- Authentication and authorization by app/user/tenant.
- BOLA protection on every ID in batches and relationships.
- Field-level authorization for personal and financial details.
- Appropriate cache partitioning/`private`/`no-store`; never share one key across tenants.
- Never return full PII "just in case the UI needs it."
- Bound depth, batch size, query cost, and returned bytes.
- Rate limit by **cost** rather than counting a huge batch as one request.
- Protect against arbitrary client-driven SQL, filters, sorts, and field selectors.
- Audit sensitive export/batch operations.
- Protect tokens, URLs, traces, and logs from leaking data.

**The more data a bundled response contains, the stricter its authorization and access controls must be**—never skip them because it is "faster."

## 25. Compatibility Impacts When Changing APIs to Cut Calls

An API initially only exposed item/detail endpoints. Later, the team adds a summary collection or composite endpoint for a new client. This can be an additive, compatible change, yet verify:

- Can older clients continue using the old endpoints?
- Did default responses add/remove fields or change types?
- If switching from detail to summary, are older required fields missing?
- Does `include` alter semantics when new relations are added?
- Does batch lookup change ordering, missing-item handling, or partial errors?
- Do altered cache headers/ETags/TTLs affect the freshness consumers expect?
- Does a new read model have different lag than the legacy data source?
- Does the error contract distinguish full failures from partial component failures?
- Does rate-limiting change quota accounting when one request carries multiple items?

**Do not force older clients onto a "mega response"** merely to reuse an endpoint for a new client. Publish a versioned or opt-in endpoint/representation and preserve the old contract until migration completes.

## 26. Performance Metrics to Evaluate per Task

A before/after experiment should measure under equivalent load conditions.

| Metric | Why It Matters | Watch Out For |
|---|---|---|
| **Requests per completed task** | Real calls needed for the user to complete the action | Fewer calls yet missing data forcing reloads |
| **Time to useful UI** | When the user can act | Fast p50 API yet screen still blocks on secondary source |
| **p95/p99 task latency** | Tail latency and multi-service waterfalls | One slow upstream stalling the whole composite |
| **Bytes transferred/task** | Bandwidth, mobile data cost | One-shot response ballooning from 50 KB to 5 MB |
| **Backend calls/task** | Hidden API fan-out | 1 UI request triggering 100 backend queries |
| **DB queries and scanned rows** | Read-model/join/index efficiency | Bundled query causing full table scans |
| **Cache hit/revalidation rate** | Whether caches truly offload origin | 304 saves bytes yet leaves request count high |
| **Error/partial success rates** | API quality under upstream failures | One minor failure turning every request into 503 |
| **Tenant quota consumption** | Fairness and abuse resistance | 1,000-ID batch counted as 1 free request |
| **Memory/CPU per response** | JSON decoding, serialization, compression | Huge payloads causing GC pauses or OOM |
| **Freshness and correctness** | Business accuracy, especially when read models lag | UI shows READY when source is already SHIPPED |
| **Security findings** | Returned data matches permissions | Extra fields/relations leaking PII |

### 26.1. Benchmark Example: Do Not Extrapolate Beyond Measured Scope

Suppose an internal experiment on **the same dataset and load** yields:

| Metric | Old Design | New Design |
|---|---|---|
| UI calls to load 20-order list | 42 | 2 |
| Backend database queries per task | 41 | 5 |
| Total response bytes | 180 KiB | 55 KiB |
| p95 render time | 1,200 ms | 520 ms |
| Average endpoint CPU | 15 ms | 35 ms |

These are **hypothetical practice figures**, not universal benchmarks. The results show improved client latency and bytes even though endpoint CPU rose due to composition. Decide using SLOs, total load, cost, and correctness—not whichever single column looks prettiest.

### 26.2. Measure Both Cold and Warm Cache

A dashboard can load quickly on a warm cache yet crawl during mass cache misses after a deploy or TTL expiry. Test warm cache, cold cache, thundering herds, and upstream failures to evaluate stability.

## 27. Sample OpenAPI 3.1 Contract: Task-Oriented List

An abbreviated OpenAPI snippet describing summary responses and pagination:

```yaml
openapi: 3.1.0
info:
  title: Warehouse Work Queue API
  version: 1.0.0
paths:
  /v1/warehouse-work-queue:
    get:
      summary: Authorized packing work queue
      description: >
        Returns bounded order summaries for the authenticated caller.
        Scope and resource authorization are applied before pagination.
      parameters:
        - in: query
          name: status
          required: false
          schema:
            type: string
            enum: [READY, PACKING]
            default: READY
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
      responses:
        "200":
          description: A page of authorized summaries
          content:
            application/json:
              schema:
                type: object
                required: [items, page]
                properties:
                  items:
                    type: array
                    items:
                      $ref: "#/components/schemas/WorkItemSummary"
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
          description: Invalid filter/cursor
        "401":
          description: Unauthenticated
        "403":
          description: Forbidden
        "429":
          description: Rate limit exceeded
components:
  schemas:
    WorkItemSummary:
      type: object
      required:
        - id
        - orderNumber
        - status
        - packageCount
        - packingDeadlineAt
      properties:
        id:
          type: string
        orderNumber:
          type: string
        status:
          type: string
          enum: [READY, PACKING]
        packageCount:
          type: integer
          minimum: 0
        packingDeadlineAt:
          type: string
          format: date-time
        warehouse:
          type: object
          properties:
            id:
              type: string
            displayName:
              type: string
```

**This is a training example, not production-ready.** Production needs security schemes, quota rules, error bodies, max response bytes, sort/tie-breaker and cursor scope definitions, full schemas, caching/ETag policies, and freshness commitments. Schema defaults are descriptive; the server must enforce defaults itself rather than assuming a validator populates them.

### Written Contract Additions Needed

1. Which consumers and tasks are supported.
2. Intentional summary fields and links to fetch details.
3. Filter/sort/cursor/page-size semantics, bounds, and consistency.
4. Which relations are embedded, their sources/freshness, and partial-failure behavior.
5. Authorization scope per field, tenant, and batch item.
6. Cache directives, private/shared handling, invalidation, and ETag variation.
7. Quotas counted by requests and data cost.
8. Behavior when schemas evolve or new versions launch.

## 28. Contract and Cost Test Matrix

Tests must verify **lower cost without sacrificing data accuracy or permissions**.

| Scenario | Expectation |
|---|---|
| List 20 orders in authorized warehouse | Summary suffices for UI; no N GETs required for basic fields |
| Open one order | Fetches details for the selected order only, not pre-fetching 20 details |
| Page with identical timestamps | Deterministic sort/tie-breaker and cursor navigation |
| `limit` omitted | Applies default; never dumps full dataset |
| `limit` above max | Rejected/clamped per contract; no OOM |
| Only 3 authorized orders remain | Returns 3 permitted orders rather than fetching 20 globally and filtering |
| Tenant A/B share query URL | Zero cross-tenant bleed via cache or query authorization |
| User lacks permission for customer phone | Field not leaked via include/projection/detail |
| Unsupported include relation | Explicit error; graph not expanded arbitrarily |
| Include depth/count over limit | Blocked before query cost explodes |
| 20 orders sharing warehouse ID | Backend batches/joins instead of querying warehouse 20 times |
| Batch of 30 valid IDs | One bounded response with per-item mapping per contract |
| Batch with missing/cross-tenant IDs | No existence leaks; accurate per-item status |
| Batch with duplicate IDs | Follows clear dedup/order policy |
| Batch of 10,000 IDs | Quota/size bounds reject effectively; no RAM exhaustion |
| Batch write with one failing item | Atomic or partial results as promised, never silent partial commits |
| Retry batch write after timeout | Idempotency/ledger prevents duplicate writes |
| Tenant-scoped aggregate count | Never counts unauthorized data |
| Lagging dashboard read model | Exposes `asOf`/freshness policy; commands re-check authoritative source |
| Public catalog caching | Shared cache works per headers/representation |
| User A private cache | Never serves A's response to B, even on identical URIs |
| Valid conditional GET (`If-None-Match`) | `304` matching representation and permissions; never returned when changed |
| `no-store` response | Never stored/reused contrary to directive |
| 3 widgets fetch user profile concurrently | In-flight dedup cuts duplicate calls without mixing user contexts |
| Composite misses Warehouse source | Clear partial/fail policy; no fabricated data |
| Permissions source timeout | Sensitive actions never default-allowed |
| Very slow upstream | Enforces timeouts, bulkheads, and bounded fan-out |
| Slow-network UI | Total bytes reduced without unneeded mega responses |
| Mobile vs. web clients have different needs | Neither forced onto one giant shared schema |
| Multi-million record export | Uses async job/snapshot/download, not unbounded limits |
| Deep or high-fan-out GraphQL query | Depth/cost limits and backend batching enforced |
| Schema adds optional field | Older clients keep working per compatibility policy |
| Cold cache + high concurrency burst | No thundering herd / DB overload |
| Traces and metrics | Measure client calls, backend calls, bytes, p95/p99, errors, and caches |

### 28.1. Example curl Check for Summary List

```bash
curl -i --max-time 15 \
  -H 'Authorization: Bearer <test_token>' \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/warehouse-work-queue?status=READY&limit=20'
```

`example.test` is an illustrative domain. Never place production tokens in docs or logs. Beyond HTTP status, compare **authorized IDs, summary fields, response size, backend query counts, and render times**.

### 28.2. Comparing Before and After Cost on the Same Data

Benchmark setup example:

```text
Test dataset: 2,000 orders, 10 warehouses, 200 customers
Authorized scope: tenant_9, warehouse_9
UI task: render 20 closest-deadline orders

Before:
  Count outgoing HTTP requests
  Count backend SQL/downstream calls
  Record bytes and task latency p50/p95/p99

After:
  Repeat with same data, rate, concurrency and cache state
  Check returned IDs/fields/authz are equivalent
  Record same metrics and failure behavior
```

Never compare a cold-cache "before" against a warm-cache "after," or 100 concurrent users against 1 user, and credit the API design for the difference.

## 29. Case Exercise: Cutting 42 Calls While Keeping the Contract Accurate

A team builds a warehouse dispatch screen:

```text
GET /v1/orders?status=READY&limit=20        → 1 request
GET /v1/orders/{id}/customer-summary         → 20 requests
GET /v1/orders/{id}/warehouse-summary        → 20 requests
GET /v1/me/permissions                       → 1 request
------------------------------------------------------------
Total 42 requests
```

Current situation:

- The UI displays only order number, shortened recipient name, warehouse, package count, deadline, and permitted action buttons.
- Full addresses and line items are needed only when opening details.
- The backend runs `N+1` SQL queries even on an experimental composite endpoint.
- Users may view only assigned warehouses; a batch can contain IDs from unauthorized warehouses.
- Warehouse names barely change during the day, whereas order statuses change constantly.
- One group wants `include=all` and `limit=10000` for every client.
- The Permissions API occasionally times out; the team suggests "defaulting to user allowed."
- When trying GraphQL, the UI sends one request yet database queries jump from 41 to 120.
- Management needs SLA-overdue order counts; accounting needs full-period order exports.
- The response cache currently keys by URL alone, ignoring tenant partitions.

### Questions

1. Identify at least **six reasons** why "bundling everything into one request" can still perform poorly.
2. Propose a summary representation sufficient for the list screen and a detail endpoint when opening an order.
3. Compare two approaches: (a) extending the Orders collection with bounded expansion, vs. (b) a work-queue BFF/composite. Compare coupling and ownership.
4. How should the backend eliminate N+1 queries using batch lookups, joins, or read models?
5. Which fields can be cached longer? Should static warehouse names be mixed with dynamic order statuses in one shared public cache?
6. Why do `include=all` and `limit=10000` create performance, authorization, and caching risks?
7. When the Permissions API is unavailable, how should client and server handle sensitive action buttons?
8. To compute SLA-overdue order counts, should the browser download all orders? Propose an aggregate API.
9. To export all orders for reconciliation, should you paginate continuously or use an export job/snapshot? When does each fit?
10. Specify **at least 10 contract tests** and a before/after metrics table.
11. If request count drops yet p95 increases, where might the bottleneck be?
12. Which schema/cache policy changes need a backward-compatibility plan for older clients?

### Guided Solutions

- **(1)** One call does not guarantee fewer backend queries; oversized responses, deep fan-out, slow sources, broken caching, leaking unauthorized fields, stale aggregates, and bloated schemas are all risks.
- **(2)** Summary carries `id`, `orderNumber`, shortened `recipientDisplayName`, `warehouse.displayName`, `packageCount`, `packingDeadlineAt`, `status`, and detail link. Detail loads only when selected.
- **(3)** Collection summaries suit reuse across multiple clients; a BFF helps when a task truly spans multiple services, while keeping data ownership at authoritative services.
- **(4)** Multi-ID batch lookups, indexed joins, dataloaders, and bounded fan-out; measure SQL/downstream queries, not UI call counts alone.
- **(5)** Cache warehouse names/catalogs within appropriate scope; sensitive, fast-changing order statuses need a stricter policy. Never share a public cache across tenant data.
- **(6)** Limit 10,000 and unbounded graphs inflate queries/bytes and widen authorization leak surfaces; enforce max size/depth/cost.
- **(7)** Never default-allow. Fail closed for privileged actions or let the authoritative API re-evaluate when invoked.
- **(8)** Aggregate/read model returning counts by status, tenant, and `asOf`.
- **(9)** For complete point-in-time reconciliation, export jobs/snapshots fit best; pagination suits UI browsing and moderate sets.
- **(10)** Test complete/authorized summaries, cross-tenant batches, deep includes, pagination, cache keys, source failures, freshness, read models, detail loading, exports, and p95 metrics.
- **(11)** Composite waiting on slow upstreams, DB joins/full scans, cold caches, JSON serialization, lock contention, rate limits, and retry amplification.
- **(12)** Changes to default fields, response shapes, include semantics, cache/ETag, pagination, quotas, and partial errors all require notices/versioning per policy.

**Extension exercise:** Draw sequence diagrams for both designs: UI making 42 requests vs. UI calling one work-queue summary + one permissions request. Include backend SQL/downstream queries. Then build a cost table across 10, 100, and 1,000 concurrent users with warm/cold caches and a Warehouse Service timeout. Explain when you prefer **fewer requests** versus **splitting for fault isolation and cache efficiency**.

## 30. Checklist Before Shipping a Task-Optimized API

- [ ] Consumer task and the exact data needed for the current step are documented.
- [ ] Requests/task, waterfalls, p95/p99, bytes, backend calls, and cache behavior are measured.
- [ ] Summary collections provide enough data without forcing N GETs just to render a row.
- [ ] Details and sub-resources are separated when lifecycles/permissions differ.
- [ ] `fields`/projections (if supported) are allowlisted and field-authorized.
- [ ] `include`/expansions (if supported) enforce allowlists, max depth, max relations, and max cost.
- [ ] Batch lookups specify max IDs, ordering semantics, partial failures, and per-item auth.
- [ ] Batch writes define atomicity/partial-success/idempotency contracts without replaying side effects.
- [ ] BFFs/composites do not hide N+1 backend calls or bypass ownership boundaries.
- [ ] Aggregates/read models declare source, freshness, timezone, and tenant scope.
- [ ] Filters/sorts/pagination authorize before paging; limits cannot grow unboundedly.
- [ ] Caching distinguishes fresh reuse from `304` revalidation; `no-cache` differs from `no-store`.
- [ ] Cache keys/ETags partition by query, representation, and user/tenant permissions.
- [ ] Sensitive data is kept out of shared/public caches unless strictly permitted.
- [ ] Coalescing never mixes credentials/tenants and handles cancellation/retries cleanly.
- [ ] Composites enforce timeouts, bounded concurrency, and circuit breakers/retry budgets.
- [ ] Partial failures have clear semantics; permissions never default-allow on upstream errors.
- [ ] Stale data is never treated as proof for writes without revalidation.
- [ ] Async/exports are used when full extraction sets are too large for UI pagination.
- [ ] Changes to default shapes, fields, quotas, caching, or pagination have compatibility plans.
- [ ] Contract tests verify ID/tenant/field accuracy, backend cost, and real failure modes.
- [ ] Before/after benchmarks hold dataset, load, cache state, and success criteria constant.

## 31. Key Takeaway

**Reducing API call counts effectively starts by understanding the consumer's task and choosing the right granularity.** When a UI needs 20 summaries, return the fields needed to pick an action rather than forcing dozens of extra GETs or dumping full detail objects. Use bounded batch lookups for multiple IDs, composites/BFFs or read models across multiple sources, aggregates for KPIs, and export/snapshot jobs for massive datasets.

However, **fewer HTTP requests do not automatically make a system faster**: backends can still run N+1 queries, responses can bloat, caching can break down, multi-source data can drift inconsistently, and one failing upstream can break an entire composite. Always measure **task latency, bytes, backend fan-out, cache hits, resource usage, and correctness** under realistic load.

Finally, aggregating data **must never bypass tenant, object, and field authorization**. Summaries, expansions, batches, composites, and caches all need clear bounds and error contracts. Good design cuts round trips **where it counts**, preserves meaningful resource boundaries, publishes freshness, and lets clients complete tasks reliably without trading away security or compatibility.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (GET, representations, HTTP statuses, and conditional requests); [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111) (freshness, validators, Cache-Control, private/shared caches); [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288) (resource links); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (structured errors); [OpenAPI Specification](https://spec.openapis.org/oas/latest.html) (describing API requests/responses); [OWASP API Security Top 10](https://owasp.org/API-Security/) (BOLA, Broken Function Level Authorization, resource consumption).
