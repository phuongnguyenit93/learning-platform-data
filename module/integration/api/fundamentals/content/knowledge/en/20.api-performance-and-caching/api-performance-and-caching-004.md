# Balancing Request Batching with Load Limits and Error-Handling Complexity

An order management screen needs to display the status of 40 orders, item counts per order, and shipping status. The simplest approach is 40 calls to `GET /v1/orders/{id}`, followed by calls to the shipping service. The frontend team suggests replacing them with a single `POST /v1/orders:batchGet`. HTTP round trips drop sharply, yet if the batch API reads 40 orders, checks permissions on each, makes 40 calls to another service, and builds a huge response, **backend load does not shrink automatically**.

Another scenario is even more delicate: a staff member wants to cancel 30 orders at once. Among those 30 orders, some belong to another unauthorized scope, some have already shipped, and some are currently being processed by another worker. Should the API **cancel all or cancel none**, or **cancel valid ones and report per-item errors**? If the network drops after 20 orders are canceled, how will the client know which orders to retry?

**Request batching is an API contract choice to cut exchange overhead—not a guarantee that work becomes cheaper, faster, or produces a single success outcome.** Sound design balances overhead reduction, execution load, network cost, resource limits, reliability, authorization, and error-handling complexity.

This lesson belongs to the **Performance, Caching, and Resource Utilization** chapter of `INTEGRATION_API_FUNDAMENTALS`. The module builds the foundation of API design as a communication contract between systems, from request-response and HTTP data through errors and compatibility, while weighing security, reliability, performance, and integration needs.

Endpoints, thresholds, and outcomes in this lesson are **illustrative policies**, not mandatory HTTP limits. In production design, measure traffic, SLOs, resource types, query costs, and consumer behavior before picking batch sizes or status codes.

## 1. "Request Batching" Can Mean Several Things

Do not use the word *batch* loosely for every multi-item technique; they differ in semantics and error handling.

| Pattern | Example | Goal | Key Decisions |
|---|---|---|---|
| **Multiple independent HTTP requests** | 40 calls to `GET /orders/{id}` | Simple; per-request errors stay independent | Overhead, concurrency, rate limits |
| **Batch read** | `POST /orders:batchGet` with 40 IDs | Read multiple resources in one exchange | Per-ID permissions, misses, result mapping |
| **Bulk mutation** | `POST /orders:bulkCancel` with 30 IDs | Execute multiple state-changing operations | Atomicity, partial failure, idempotency |
| **Composite request** | One request bundling mixed-method subrequests | Cut round trips and orchestrate steps | Ordering dependencies, sub-errors, auth, budget |
| **Aggregation/BFF** | `GET /order-dashboard` returning mixed data | Tailored to one screen's needs | Fan-out, caching, tail latency |
| **Data-layer batching** | `SELECT ... WHERE id IN (...)` | Cut internal N+1 queries | Indexing, IN list size, sorting |
| **Asynchronous job** | `POST /bulk-operation-jobs` | Decouple large work from short HTTP requests | Job status, progress, result retrieval |
| **HTTP/2 multiplexing** | Concurrent GETs over one connection | Cut connection overhead and transport parallelism caps | Preserves single-GET semantics |

**Never equate "HTTP batching" with "database batching."** A request with 40 IDs might run as one efficient query or 40 inefficient RPCs. Conversely, 40 HTTP GETs might be cached and multiplexed over one HTTP/2 connection without changing the API contract.

## 2. Identify the Optimization Problem Before Choosing Batching

The same advice "batch it to make it faster" can stem from different bottlenecks:

- **Round-trip latency:** each call waits on the network before sending the next.
- **Connection/TLS overhead:** opening new connections or failing to reuse connections.
- **HTTP/header overhead:** each request repeats headers, auth, tracing, and routing.
- **API gateway quotas:** request-count limits may be tight relative to business effect.
- **N+1 database/RPC calls:** backend calls dependencies item by item.
- **Serialization/payload:** duplicated data or bloated total responses.
- **Frontend orchestration:** juggling many promises, partial states, and retries.
- **Backend CPU/IO:** heavy scans, joins, aggregates, authorization, and downstream calls.

Batching often helps with certain overheads, yet **never erases the underlying business work**. If one order requires an expensive calculation, batching 100 orders still requires 100 calculations.

### Questions to Ask First

1. How many requests occur today, and are they **sequential or parallel**?
2. Is the bottleneck **network round trips**, database, downstream services, or payload?
3. Can results be cached or processed independently?
4. Do you need **all results at once**, or can the UI render progressively?
5. Does batching worsen **partial failures, timeouts, permissions, and retries**?
6. Under overload, do you need to limit **request count** or **work units**?

Without answering these, cutting HTTP request counts may improve one chart while worsening p99 latency or database load.

## 3. Basic Example: 40 GETs vs. One Batch Read?

An application needs the status of 40 orders for display.

### Approach A — 40 Independent GETs

```http
GET /v1/orders/ord_001 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json
```

And similarly for `ord_002` ... `ord_040`. Pros:

- Easy to understand, test with cURL, and cache per URI/ETag.
- Each request has its own status, timeout, and retry.
- One failing order does not force the other 39 to fail.
- Results can render progressively, or concurrently when transport supports it.

Cons:

- Sequential calls pay many round-trip penalties.
- Unbounded parallel calls risk bursts and quota hits.
- Repeated headers/auth checks, request logs, and gateway overhead.
- Can still cause N+1 if the backend calls downstreams per request.

### Approach B — One Batch Read

```http
POST /v1/orders:batchGet HTTP/1.1
Content-Type: application/json
Accept: application/json
Authorization: Bearer <token>

{
  "ids": ["ord_001", "ord_002", "ord_003", "ord_040"],
  "fields": ["id", "status", "updatedAt"]
}
```

Suppose the server returns a list mapping each ID:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "results": [
    {"id":"ord_001","status":200,"data":{"id":"ord_001","status":"draft"}},
    {"id":"ord_002","status":200,"data":{"id":"ord_002","status":"shipped"}},
    {"id":"ord_003","status":404,"error":{"code":"RESOURCE_UNAVAILABLE"}},
    {"id":"ord_040","status":200,"data":{"id":"ord_040","status":"confirmed"}}
  ]
}
```

This is a **custom batch contract**, not an HTTP-defined structure. HTTP `200` indicates **the outer request was processed per contract**, while `results[].status` is an API-defined **per-item logical status code**. Clients must inspect both layers.

### How Do Value and Cost Shift?

Batching cuts HTTP trips from 40 to 1, yet the server still must:

- Authenticate the caller and **authorize each order individually**.
- Load the data (one `WHERE id IN (...)` query vs. many queries).
- Return a matching entry for each ID, including missing or unauthorized ones.
- Bound ID count, payload bytes, and query cost.
- Define error semantics when only some items fail.
- Handle a larger response and one overarching timeout.

You must optimize the **internal execution path**, not just wrap a controller endpoint around a loop.

## 4. Latency Analysis: Fewer Round Trips, Higher Server Work

A rough model:

```text
Sequential individual requests:
T_seq ≈ N × (network_overhead + server_work_per_item)

Parallel individual requests with max concurrency C:
T_par ≈ ceil(N/C) × (network_overhead + server_work_per_item)
         + scheduling/contention effects

One batch:
T_batch ≈ network_overhead + batch_parse/auth/aggregation_overhead
          + batch_server_work(N) + serialization
```

These formulas are **simplified** and not exact forecasts: caches, keep-alive, HTTP/2 multiplexing, connections, load, and tail latency alter outcomes.

### Illustrative Arithmetic Example

Assume each round trip adds ~40 ms, server work per ID takes 8 ms, ignoring queueing:

| Approach | Approximation | Ideal Result |
|---|---|---:|
| 40 sequential GETs | `40 × (40 + 8)` ms | 1,920 ms |
| 40 GETs, 8 concurrent | `5 × (40 + 8)` ms | 240 ms |
| 1 batch, linear 40-ID processing | `40 + 40×8 + overhead` | ~360 ms if overhead is 0 |
| 1 batch, set-based DB query | `40 + batch_query_cost + overhead` | Must **measure empirically** |

These are **hypothetical** numbers. They show **batching can beat sequential calls, yet does not automatically beat bounded parallel GETs**, especially if the batch runs items sequentially or blocks on one slow item.

### Tail Latency and "Stragglers"

When a batch responds only after every item finishes:

\[
T_{\text{batch}}\approx\max(T_1,T_2,\ldots,T_N)+T_{\text{aggregate}}
\]

This applies when items run in parallel; if sequential, time nears the sum. **One slow item holds back the entire batch**, worsening screen p99 even though request count fell.

If the UI benefits from progressive rendering, multiple GETs, streaming, or smaller batches may fit better.

## 5. Do Not Forget HTTP/2, HTTP/3, and Connection Reuse

Historically, a major reason to batch was avoiding extra connections and round trips. **HTTP/2 multiplexing** and HTTP/3 streams transmit multiple streams over fewer connections, cutting several transport overheads.

That does not make batching obsolete:

- Every request still traverses auth, routing, rate limits, and app handlers.
- Browsers/servers still cap concurrent streams, connections, and flow control.
- 40 requests can still mean 40 DB reads or 40 downstream RPCs.
- TLS, DNS, and connection reuse depend on real deployment topology.
- A batch can optimize set-based queries better than isolated GETs.

**Base decisions on measurements in your actual protocol and infrastructure**, not an outdated assumption that "every GET opens a TCP connection."

### Comparison

| Factor | Multiple GETs over HTTP/2 | One Batch POST |
|---|---|---|
| Transport concurrency | Multiplexed streams | Single HTTP request |
| Per-URI caching | Natural | Requires custom design |
| Per-item status | Independent HTTP statuses | Must live inside response body |
| Per-item retry | Simpler | Client/server must select subset |
| Total payload | More headers | Lower header overhead |
| Backend batch query | Not automatic | Opportunity to optimize |
| Authorization | Per endpoint/resource | Must check per item |
| Partial failure | Natural | Needs explicit conventions |
| Timeout | Per request | Often all-or-one response |

## 6. Distinguish Batch Read, Bulk Mutation, and Composite

**Batch read** groups read requests, typically without business side effects:

```json
{"ids":["ord_1","ord_2","ord_3"]}
```

**Bulk mutation** groups state-changing commands:

```json
{
  "action": "cancel",
  "orderIds": ["ord_1","ord_2","ord_3"]
}
```

**Composite request** combines heterogeneous, potentially dependent suboperations:

```json
{
  "requests": [
    {"id":"a","method":"GET","path":"/v1/customers/cus_17"},
    {"id":"b","method":"GET","path":"/v1/orders?customerId=cus_17"}
  ]
}
```

Composites introduce extra risks: **which methods/paths are permitted**, execution order, dependencies, fan-out, permissions, and whether one subrequest can reference another's output. Without a real need for composites, an API **should not** let clients embed "arbitrary HTTP requests inside JSON."

### Never Infer Atomicity from Endpoint Names

- `batchGet`: typically independent per-item results.
- `bulkCancel`: may be atomic or partial; must state explicitly.
- `batchTransactions`: the name hints at transactions yet **proves nothing** across DBs/services.
- `composite`: certainly does not guarantee subrequests succeed together.

**Atomicity is a specific contractual promise**, not a property bestowed by the word *batch*.

## 7. Designing Limits: Max Items Is Necessary, Not Sufficient

An API enforcing `maxBatchSize = 100` can still receive crushing requests:

- 100 simple indexed ID lookups.
- 100 orders, each expanding 200 line items and 30 payments.
- 100 search queries using regexes or aggregates.
- 100 refunds sent to an external payment provider.
- 100 report files requiring compression and export.

**Item count does not capture total cost.** Layered limits are needed:

| Boundary | Example Policy | Why |
|---|---|---|
| Item count | 1–50 IDs/batch read | Cap oversized payloads/work |
| Request bytes | ≤ 64 KiB | Protect parser/memory |
| ID length | ≤ 128 chars/ID | Block extreme inputs |
| Unique IDs | ≤ 50 | Bound DB IN clauses / fan-out |
| Expand | Disallowed in batches, or max 1 relation | Limit nested data |
| Total nested rows | ≤ 500 | Prevent cardinality explosion |
| Estimated cost | ≤ 1,000 units | Block expensive combinations |
| Response bytes | ≤ 1 MiB | Protect gateway/serializer |
| In-flight work | ≤ 8 concurrent child ops | Prevent downstream storms |
| Deadline | e.g., 2 seconds for batch read | Protect SLOs |
| Concurrent batch jobs | Per-tenant quota | Prevent noisy neighbors |

All figures are **hypothetical lesson examples**, not recommendations to copy verbatim. When batches mix operations of widely varying cost, use a **weighted cost budget**, not item count alone.

## 8. Load Limits Must Count Units of Work

If a system rate-limits at "100 requests/minute" and each batch holds 50 operations, a client can push **5,000 operations/minute** while staying under the request cap. This is not necessarily wrong if the API intentionally discounts batches, yet **it must never be an accidental loophole**.

Example quota:

```text
HTTP request budget:       100 requests/minute
Item processing budget:  1,000 work units/minute
One cheap read item:          1 unit
One expanded read item:       5 units
One expensive update:        20 units
Concurrent bulk operations:   2 jobs
```

On receiving a batch of 50 expanded items:

```text
estimatedCost = 50 × 5 = 250 work units
```

The API checks both request budget **and** cost budget before admitting work. When actual runtime cost exceeds estimates, runtime deadlines, concurrency limits, and DB resource caps act as the next line of defense.

### Hard Limits and Cost-Based Limits

- **Hard limits:** ID count, byte limits, nested filter depth, list length.
- **Cost model:** per-item characteristics, field selection, expand, joins, downstream calls.
- **Runtime protection:** timeouts, memory/response caps, connection pools.
- **Rate/concurrency budgets:** total work per caller, tenant, and system-wide.
- **Backpressure:** reject excess work when capacity runs out instead of queueing indefinitely.

**No single limit replaces the others.** Estimates can drift due to data growth or slow downstreams.

## 9. Separating Batch Errors: Envelope vs. Per-Item Failures

One of the hardest aspects of batching is having **two result layers**:

1. **Envelope/request-level result:** did the API understand, authenticate, parse, and accept the batch?
2. **Item-level result:** did each resource/operation succeed, fail, get rejected, or remain in progress?

### Envelope Failure

Example malformed body:

```http
POST /v1/orders:batchGet HTTP/1.1
Content-Type: application/json

{"ids":"not-an-array"}
```

Response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/invalid-batch",
  "title":"Invalid batch request",
  "status":400,
  "code":"INVALID_BATCH_REQUEST",
  "detail":"ids must be an array."
}
```

This means **the whole request could not be processed per contract**. Do not return `200` with 50 fake item errors when the outer JSON itself is invalid.

### Item-Level Failure

When the body is valid and the server processes IDs, one missing item **need not fail all other items** if the contract allows partial results.

```json
{
  "results": [
    {"requestId":"a","resourceId":"ord_1","status":200,
      "data":{"id":"ord_1","status":"confirmed"}},
    {"requestId":"b","resourceId":"ord_2","status":404,
      "error":{"code":"RESOURCE_UNAVAILABLE"}},
    {"requestId":"c","resourceId":"ord_3","status":403,
      "error":{"code":"ACTION_NOT_ALLOWED"}}
  ],
  "summary":{"succeeded":1,"failed":2}
}
```

`results[].status` is a **batch API convention**, not real independent HTTP response codes. Clients must read its meaning from the contract. Where resource existence must be concealed, `403` and `404` can both be **mapped to 404** for the caller to avoid leaking unauthorized object existence.

## 10. 200, 207 Multi-Status, or Another HTTP Code?

No single mandatory HTTP status exists for all JSON batch responses. Common choices:

| HTTP Status | When Reasonable | Must Clarify |
|---|---|---|
| **`200 OK`** | Batch was processed and response carries per-item results, including partial failures | `200` **does not mean every item returned 200** |
| **`207 Multi-Status`** | Expressing multiple statuses with multistatus semantics | Originates from **WebDAV**; must document representation and check client/tooling support |
| **`201 Created`** | Created a **batch/job resource** | Does not assert individual mutations finished |
| **`202 Accepted`** | Accepted for asynchronous processing | Must offer status resource or post-check |
| **`400 Bad Request`** | Malformed batch envelope/syntax/format | No operations executed per policy |
| **`401/403`** | Batch authentication or permission denied | Does not replace per-item authorization |
| **`413 Content Too Large`** | Request body exceeds size limit | Stop parsing/processing |
| **`429 Too Many Requests`** | Caller exceeded quota | Backoff/`Retry-After` per contract |
| **`503 Service Unavailable`** | System overloaded or temporarily unavailable | Avoid retry storms; consider uncertain outcomes |

### Note on 207

`207 Multi-Status` was defined in WebDAV to return multiple status records. Some JSON APIs adopt 207 by custom convention, yet **do not assume every SDK, proxy, or HTTP client automatically understands your `results` schema**. If choosing 207, explicitly document media type, schema, and error handling—do not treat 207 as a magic solution to partial failure.

**A `200` contract with clear per-item results is often simpler to adopt**, especially when batching is a custom application command. What matters most is not "which status is cleverest," but **consistency and accurate consumer handling**.

## 11. Partial Success: Responses Must Support Reconciliation

A bulk-cancel batch with three items:

```http
POST /v1/orders:bulkCancel HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json
Idempotency-Key: bulk-cancel-742

{
  "items": [
    {"requestId":"a","orderId":"ord_1"},
    {"requestId":"b","orderId":"ord_2"},
    {"requestId":"c","orderId":"ord_3"}
  ]
}
```

Assuming **partial processing** policy, the server responds:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "batchId":"batch_742",
  "mode":"PARTIAL",
  "results":[
    {"requestId":"a","orderId":"ord_1","outcome":"SUCCEEDED",
     "httpStatus":200,"newStatus":"cancelled"},
    {"requestId":"b","orderId":"ord_2","outcome":"FAILED",
     "httpStatus":409,"error":{"code":"ORDER_ALREADY_SHIPPED"}},
    {"requestId":"c","orderId":"ord_3","outcome":"FAILED",
     "httpStatus":404,"error":{"code":"RESOURCE_UNAVAILABLE"}}
  ],
  "summary":{"total":3,"succeeded":1,"failed":2}
}
```

Embedded `httpStatus` fields are **descriptive data conventions**, not real HTTP responses. Clients correlate items by `requestId` or `orderId` per the published schema.

### Minimum Contract Rules to Define

- Does `results` contain **one entry per input item** or only processed items?
- Is **input order** preserved?
- Are duplicate IDs processed once or returned twice?
- If an item hasn't started before timeout, is its status `NOT_ATTEMPTED` or `UNKNOWN`?
- When one item fails, do subsequent items continue?
- When an item is unauthorized, are its ID and error detail returned or masked?
- Does retrying the batch re-execute already-succeeded items?
- If the response is lost, where can the client look up results via `batchId`?

**Never rely solely on `failed: 2` in a summary**: clients need to know exactly which two items failed and why, or have an endpoint to query per-item state.

## 12. All-or-Nothing: Atomicity Requires Clear Boundaries

Another API may require an **atomic batch**: if any order cannot be canceled, **none are canceled**.

Same request shape, with body specifying:

```json
{
  "mode":"ATOMIC",
  "items":[
    {"requestId":"a","orderId":"ord_1"},
    {"requestId":"b","orderId":"ord_2"},
    {"requestId":"c","orderId":"ord_3"}
  ]
}
```

If `ord_2` has already shipped, the response might be:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/batch-not-committed",
  "title":"Batch operation could not be committed",
  "status":409,
  "code":"BATCH_ATOMIC_ABORTED",
  "violations":[
    {"requestId":"b","code":"ORDER_ALREADY_SHIPPED"}
  ],
  "committed":false
}
```

**The `committed:false` guarantee must be genuine**: for instance, changes live within **a single transaction** in one database and roll back on error. If a batch calls three external services lacking a shared transaction, **never advertise all-or-nothing** merely because the code uses `Promise.all` or a `rollback()` helper.

### Pros and Trade-offs

| Atomic | Partial |
|---|---|
| Consumers get a clear "all or nothing" invariant | Valid items finish even if some fail |
| Can use one DB transaction where suitable | Often executes as independent transactions |
| One failing item aborts the whole batch | Clients must process per-item outcomes |
| Lock contention/deadlocks rise with large batches | Can leave heterogeneous intermediate states |
| Demands airtight error handling and rollback | Demands per-item idempotency and reconciliation |
| Unsuitable for irreversible external side effects | Fits bulk operational tasks with selective retries |

**Choose atomicity from business requirements.** "Cancel 30 orders" usually comprises 30 independent business actions; "transfer between two accounts" holds a synchronized invariant. No single default fits every batch.

## 13. Transactions, Locks, and Concurrent Modification

An atomic batch might verify permissions/state and begin writing, while another worker simultaneously changes an order's state. Checking outside the transaction and writing later leads to corrupted results.

Conceptual SQL example:

```sql
BEGIN;

-- Attempt to set new status only for orders matching tenant,
-- permission, and allowed starting state.
UPDATE orders
SET status = 'cancelled',
    revision = revision + 1
WHERE tenant_id = :authorized_tenant_id
  AND id = :order_id
  AND status = 'draft'
  AND revision = :expected_revision;

-- If affected rows mismatch expectations or an item fails,
-- ROLLBACK the entire batch.
-- If all succeed, COMMIT.
COMMIT;
```

This is **not a complete atomic batch implementation**; it omits multi-item handling, detailed authorization, transaction isolation, locking, outbox, and affected-row checks. You need to:

- Use multi-row updates or lock resources in a deterministic order to minimize deadlocks.
- Enforce **full authorization and business invariants** per resource.
- Verify exact affected row counts before committing.
- Use optimistic concurrency (ETag/revision) or appropriate locking.
- Write outbox events inside the transaction where needed.
- Never hold DB transactions/locks across slow external RPCs.
- Return accurate errors on abort without claiming partial success that didn't happen.

When transactions span multiple databases or PSPs, evaluate sagas/compensation and non-reversible failures. **A saga is not equivalent to an atomic rollback.**

## 14. Duplicate Inputs and Result Mapping: Don't Lose Track of Requests

Batch inputs can repeat IDs:

```json
{
  "items":[
    {"requestId":"x1","orderId":"ord_1"},
    {"requestId":"x2","orderId":"ord_1"}
  ]
}
```

For a **batch read**, you might read `ord_1` once and return **two correlated results**, or reject duplicates per contract. For a **bulk cancel**, repeating the same ID can conflict with business logic or act as an internal retry: define behavior explicitly.

### Three Options

1. **Reject duplicates:** simple; return `400 DUPLICATE_BATCH_ITEM` before processing.
2. **Deduplicate execution + preserve mapping:** process the resource ID once and return results for every corresponding `requestId`.
3. **Allow independent operations:** only when the domain assigns distinct meaning to two operations on the same resource, each needing its own ID.

Never silently drop duplicate IDs and return a shorter array if clients correlate results by index.

### Using `requestId`

Per-item `requestId` is only a **client correlation key**—not necessarily an idempotency key and never an authorization token. It should be unique within a batch when used for mapping. Validate length and characters to avoid injection or high metric cardinality.

## 15. Per-Item Authorization and Tenant Isolation

Holding the `orders:read` scope does not grant permission to read every order. If a batch includes:

```json
{"ids":["ord_own","ord_same_tenant_other_user","ord_other_tenant"]}
```

the API must check **action + resource + tenant + ownership/relationship** on every ID—not merely authenticate one token on the batch envelope.

**Wrong:**

```typescript
// Wrong pseudocode: route-level permission only.
requireScope(actor, "orders:read");
return db.orders.findMany({ id: { in: request.ids } });
```

**Right in principle:**

```typescript
requireScope(actor, "orders:read");
const authorizedScope = deriveScopeFromVerifiedActor(actor);
const rows = await queryOrdersWithinScope(request.ids, authorizedScope);
return mapResultsByInputId(rows, request.ids, {
  hideUnauthorizedExistence: true,
  allowedFieldsOnly: true
});
```

This remains pseudocode; `deriveScopeFromVerifiedActor` must rely on verified memberships/permissions, never raw `tenantId` from the client body. For assignment-based policies, queries must enforce those relationships.

### Do Not Leak Resource Existence

If `ord_other_tenant` exists yet the caller lacks permission, a `403` confirms it exists. Where existence must be hidden, return `RESOURCE_UNAVAILABLE` indistinguishable from a non-existent item.

Beyond body fields, watch for:

- Aggregate `count` revealing how many IDs were valid.
- Response ordering or processing timing acting as a side channel.
- `expand` subresources also requiring per-field/child permissions.
- Caches never leaking entries across tenants or users.
- Batch exports never escalating to a DB-wide service account.

**Batching does not reduce the number of authorization decisions required across distinct objects.** Policy checks can be batched for efficiency, yet semantics must stay intact.

## 16. Idempotency and Retries: Batch Layer and Item Layer

Retrying a batch **can duplicate effects** when a response is lost after some items already committed.

Suppose a partial bulk cancel runs:

```text
Item A: committed cancelled
Item B: committed cancelled
Item C: calling downstream
HTTP response: timeout
Client: doesn't know which items completed
```

If the client resends **the entire batch as a new command**, A and B may be reprocessed, emit duplicate webhooks, or error with "already cancelled." Critical operations need **stable logical identities**.

### Two Identity Layers

- **Batch idempotency key:** identifies resubmissions of the same logical batch for replay/reconciliation.
- **Per-item operation ID:** identifies individual business effects when items can replay separately, guarding against duplicates across different batches.

Example:

```http
POST /v1/orders:bulkCancel HTTP/1.1
Idempotency-Key: bulk-cancel-intent-742
Content-Type: application/json

{
  "items":[
    {"operationId":"cancel-ord1-attempt1","orderId":"ord_1"},
    {"operationId":"cancel-ord2-attempt1","orderId":"ord_2"}
  ]
}
```

**`operationId` must represent a business intent**, not be regenerated on every retry. Actions already idempotent at the domain level may not need separate per-item keys, yet still need a contract and terminal-state inspection.

### Retry Rules

1. **Keep the same batch `Idempotency-Key` and fingerprint** when retrying the same logical batch.
2. Given partial results, clients can retry **only retryable items** while keeping old operation IDs—which may be a **new batch** with a new batch key and subset if the contract permits.
3. On timeouts/`5xx`, **never assume zero items committed**.
4. For partial actions calling PSPs/downstreams, track `UNKNOWN`/reconciliation states.
5. When batch idempotency records expire past TTL, **domain uniqueness** must still guard effects.
6. Never blindly retry `403`, `404`, `422`, or permanent business conflicts.
7. Apply backoff/jitter, deadlines, and retry quotas to avoid amplifying load.

**Batch idempotency keys do not replace domain unique constraints or state machines.**

## 17. Item Outcomes: SUCCEEDED, FAILED, NOT_ATTEMPTED, and UNKNOWN

An integer `results[].status` alone may not describe states inside a long-running batch.

| Outcome | Meaning | Client Action |
|---|---|---|
| `SUCCEEDED` | Item completed as promised by the operation | Do not resubmit as a new operation |
| `FAILED` | Definite failure outcome established | Inspect error code; fix/retry only if appropriate |
| `NOT_ATTEMPTED` | Server knows for certain item execution never started | Safe to resubmit per policy |
| `IN_PROGRESS` | Item is still executing | Poll/wait; do not spawn a new operation |
| `UNKNOWN` | Server/client cannot confirm whether external effect occurred | Reconcile by operation ID; do not blindly retry |

### Never Mark UNKNOWN as FAILED Just for Display Convenience

If a payment provider times out after receiving a request, the API **cannot know** whether the refund succeeded. Labeling it `FAILED` and retrying with a new key can refund twice. Batches with external side effects need a **pending-verification state**, even after the outer HTTP request finishes.

### Per-Item Results Are Long-Term Contracts

If clients branch on `operationId`, `code`, and `outcome`, keep their semantics and compatibility stable like any primary API. Never base error logic on human-readable `message` strings that may be translated.

## 18. Deadlines, Timeouts, and Batch Cancellation

A 50-item batch can stall if one item hangs on a dependency. Multiple deadline tiers apply:

- Caller/gateway **HTTP request deadline**.
- Service **batch execution deadline**.
- **Per-item timeout** or time slice.
- **Downstream call deadline** and circuit breakers.
- **Queue/job deadline** for async processing.

### Flow Diagram

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Batch API
    participant P as Policy/data store
    participant D as Downstream
    C->>A: POST batch (40 IDs) + deadline
    A->>A: Parse, authorize batch envelope, check cost
    A->>P: Load/authorize items within scope
    loop Process with bounded concurrency
      A->>D: Suboperation + remaining deadline
      D-->>A: Success/error/timeout
    end
    alt All complete before deadline
      A-->>C: 200 + results per item
    else Timed out / uncertain external outcomes
      A-->>C: Policy-defined partial result or job status
      Note over C,A: Never blindly label unanswered items as FAILED
    end
```

Once an HTTP response begins streaming, the server **cannot change the HTTP status code** on late errors. Design framing/error semantics upfront, or use a job API when execution can run long.

### Cancellation Does Not Mean Rollback

Caller disconnects can cancel **unstarted** work, yet committed operations or sent PSP commands cannot undo themselves. If all-or-nothing sits inside an uncommitted DB transaction, rollback is feasible; for partial external work, use reconciliation or domain-permitted compensation.

## 19. Internal Execution: Avoid 1 Batch = 100 Concurrent RPCs

A controller might receive a batch and run:

```typescript
// WRONG when item count is large and downstream lacks headroom.
const results = await Promise.all(
  request.ids.map(id => callDownstreamForOrder(id))
);
```

With 500 IDs, `Promise.all` fires 500 nearly simultaneous operations, exhausting connection pools or blowing downstream quotas. **One HTTP request does not mean the backend executes one unit of work.**

### Bounding Concurrency

One approach:

```typescript
type ItemResult = {
  requestId: string;
  outcome: "SUCCEEDED" | "FAILED";
  data?: unknown;
  error?: { code: string };
};

// Pseudocode: mapLimit requires a concurrency-bounded worker pool
// supporting deadlines/cancellation and collecting results by requestId.
async function processBatchRead(
  actor: Actor,
  items: Array<{ requestId: string; orderId: string }>
): Promise<ItemResult[]> {
  validateItemCount(items, 1, 50);
  validateUniqueRequestIds(items);

  const scopedOrders = await batchLoadAuthorizedOrders(actor, items);
  return mapLimit(items, 8, async item => {
    const order = scopedOrders.get(item.orderId);
    if (!order) {
      return {
        requestId: item.requestId,
        outcome: "FAILED",
        error: { code: "RESOURCE_UNAVAILABLE" }
      };
    }
    return {
      requestId: item.requestId,
      outcome: "SUCCEEDED",
      data: projectFieldsByPermission(actor, order)
    };
  });
}
```

This is **architectural illustration**, omitting helpers, error handling, and real backpressure. For pure DB batch reads, **one set-based query** plus projection is cheaper than per-item RPCs. When calling downstreams, prefer **downstream batch APIs** if genuinely efficient, or enforce concurrency bounds and bulkheads.

### Key Rules

- Bound both **concurrent batches** and **concurrent item operations**.
- Propagate remaining deadlines downstream.
- Do not grant fresh per-item retry budgets if total load needs a cap.
- Use semaphores/bounded queues to prevent memory blowups.
- Never hold DB locks across slow external calls.
- Measure real cost and tune max concurrency around saturation.

## 20. Database Batch Queries: Optimization Opportunities and Traps

Reading a batch by ID can become:

```sql
SELECT id, status, updated_at
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND id IN (:id_list);
```

This is **illustrative SQL**, not directly runnable across every driver (list binding syntax varies). You must:

- Bind parameters safely; never concatenate raw ID strings into SQL.
- Enforce tenant/authorization predicates inside the query.
- Cap ID counts and list sizes so DB query plans stay manageable.
- Inspect indexes and execution plans.
- SQL results are **not guaranteed in `id_list` order**; map back to request IDs.
- Batch-load relations to avoid N+1 without joining multiple 1:N tables that multiply rows.
- Control read isolation/snapshots if consumers require point-in-time consistency.

### Consistency Across Items

A batch GET may read `ord_1` at 10:00:00 and `ord_2` at 10:00:01 if split across queries. It **is not automatically an atomic snapshot**. If consumers genuinely need a logical snapshot, the contract must specify transaction isolation, read timestamps, or versions.

Conversely, a single DB query **never guarantees cross-microservice consistency**. Never promise a "simultaneous snapshot" merely because calls were combined into one HTTP request.

## 21. Response Size, Pagination, and Streaming

A batch can be small on input yet huge on output. For example, 50 orders × 100 line items + images:

```text
50 parent orders
× 100 child items
= 5,000 child objects
+ nested shipping/payment metadata
```

This inflates serialization time, RAM, bandwidth, and timeout exposure.

### Sensible Design

- **Field selection** for needed attributes only.
- Bound `expand` and nested collections.
- Enforce max response bytes or max child item counts with clear overflow semantics.
- Paginate root collections and nested collections where needed.
- Never inline large binary blobs when dedicated download endpoints exist.
- Compress responses when helpful after measuring compression CPU and latency.
- For massive outputs, consider streaming or async exports with **well-designed framing and error protocols**.

**Never silently truncate lists without metadata.** If a batch requests 50 IDs and returns 30 without explaining the other 20, clients cannot tell errors, skips, missing items, or expirations apart.

## 22. Caching: Batching Can Break GET Cache Benefits

A single-resource GET leverages URIs and ETags:

```http
GET /v1/orders/ord_1 HTTP/1.1
If-None-Match: "ord1-rev7"
```

If unchanged and authorized, the server replies:

```http
HTTP/1.1 304 Not Modified
ETag: "ord1-rev7"
Cache-Control: private, max-age=30
```

Batch POSTs usually **lack equivalent out-of-the-box caching** per order; cache keys must cover ID sets, ordering, field selection, tenant, permissions, versions, and freshness. Even the same 20 IDs in a different order yield distinct cache keys unless canonicalized.

### Strategies

| Approach | Benefit | Trade-off |
|---|---|---|
| Per-resource GET with ETag | Independent caching/validation | More HTTP calls |
| Custom batch GET with per-item ETags | Preserves per-item conditional logic if defined | More complex contract |
| Server-side per-ID caching | Batch handler still hits internal cache | Must isolate by tenant/permissions and invalidate |
| Whole-batch caching | Good hit rate when ID sets repeat | Huge cardinality across ID combinations |
| BFF/materialized view for dashboards | Pre-shaped data per use case | Update lag and invalidation |
| No caching for private data | Lowest leak risk | Higher backend load |

**Never key cache solely by `/orders:batchGet`** when responses depend on body/credentials. For personal order data, `Cache-Control: private, no-store` reduces risk; internal caches still need proper **scope/permission versions** and revocation handling.

### Batching and Conditional Requests

An outer `If-None-Match` does not express per-order validators. If conditional batch reads are needed, define clearly:

- Does each item carry an `etag` or `resourceVersion`?
- How do clients submit validators?
- When one item changes and others don't, what does the response look like?
- Must permissions be checked before returning not-modified?
- How is an outer batch ETag computed?

Sometimes **keeping individual GETs over HTTP/2 is simpler and more accurate**.

## 23. Fan-out, N+1, and BFF: Where Does Batching Actually Help?

A `GET /dashboard` endpoint might aggregate:

```mermaid
flowchart TD
    C["Client"] --> B["Dashboard BFF"]
    B --> O["Orders service"]
    B --> P["Payments service"]
    B --> S["Shipping service"]
    O --> DB[("Orders DB")]
    P --> PS[("Payments DB")]
    S --> SP[("Shipping DB")]
```

A BFF cuts frontend requests and centralizes orchestration/caching. Yet **if the BFF calls 30 orders × 3 services = 90 RPCs**, the bottleneck merely moved from client to backend.

### Mitigations

1. **Call downstream batch APIs** where services provide genuinely efficient set operations.
2. **Bounded concurrency** and per-service circuit breakers.
3. **Timeouts/deadlines** propagated across services.
4. **Bulkheads** so slow shipping does not take down every dashboard.
5. **Field projection** and read models to avoid calling unneeded services.
6. **Partial degradation** if allowed by the use case: return orders while flagging missing shipping status cleanly.
7. **Resource/tenant-scoped caching** where valid.
8. **Track fan-out factor** and downstream attempts per root request.

**Bundling at the edge without internal bounds creates "single large requests" that overload systems and complicate debugging.**

## 24. Batching Is Not a Rate-Limit Bypass

Some consumers bundle requests to "avoid 429s." When each batch contains 100 heavy operations, the API should meter quotas by **actual work cost**, preventing callers from bypassing limits inside an envelope.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15

{
  "type":"https://api.example.test/problems/work-budget-exceeded",
  "title":"Work budget exceeded",
  "status":429,
  "code":"WORK_BUDGET_EXCEEDED"
}
```

Here `429` means the caller exceeded its work quota—distinct from `422 QUERY_COMPLEXITY_LIMIT_EXCEEDED` when a single batch **permanently violates size/cost policy**.

Never tell a client to wait 15 seconds and resend **the exact same batch that exceeds `maxItems`**; structural violations require **splitting or simplifying**, not waiting.

### Cumulative Load

A 50-item batch does not cost 1 unit merely for being one HTTP request. You can balance batch efficiency and fairness via:

```text
cost(batch) = fixed_request_overhead
            + sum(item_cost)
            + aggregation_cost
            + expected_downstream_cost
```

This formula is a model, not a standard. For operations with financial impact or fixed downstream quotas, enforce **operation-specific quotas** alongside cost points.

## 25. When Batches Need Asynchronous Jobs

Updating 10,000 orders or exporting 2 million records **does not belong** inside a huge `maxBatchSize` over a multi-minute HTTP connection.

An alternative design:

```http
POST /v1/order-bulk-jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>
Idempotency-Key: bulk-job-2026-11-27-a

{
  "operation":"cancel",
  "items":[{"operationId":"cancel-ord-1","orderId":"ord_1"}],
  "mode":"PARTIAL",
  "notifyOnCompletion":true
}
```

When creating a job resource:

```http
HTTP/1.1 201 Created
Location: /v1/order-bulk-jobs/job_742
Content-Type: application/json

{
  "id":"job_742",
  "status":"queued",
  "statusUrl":"/v1/order-bulk-jobs/job_742"
}
```

When merely accepting work without exposing a created resource per design, `202 Accepted` also works. Contracts must tell clients where to track status.

### Job Lifecycle

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING
    RUNNING --> COMPLETED
    RUNNING --> PARTIALLY_COMPLETED
    RUNNING --> FAILED
    QUEUED --> CANCELLED
    RUNNING --> CANCEL_REQUESTED
    CANCEL_REQUESTED --> CANCELLED
    CANCEL_REQUESTED --> PARTIALLY_COMPLETED
```

This is an illustrative state machine; it does not imply **cancellation rolls back already-committed items**. For partial operations, terminal state must tell the truth—e.g., `PARTIALLY_COMPLETED` alongside per-item results.

### Jobs Also Need Limits

- Max item count/job and total item bytes.
- Concurrent running job quota per tenant.
- Worker pool concurrency, resource budgets, deadlines.
- Idempotency for job creation and per-item business effects.
- Authorization on job status and artifact downloads.
- Result retention/expiry and auditing.
- Webhooks if supported, with stable event IDs and signatures.
- Paginated result endpoints or file downloads when outputs are large.

**Async does not magically make work use fewer resources; it paces execution and decouples job lifetimes from short HTTP requests.**

## 26. Choosing Batch Size: Don't Just Maximize Throughput

Too-small batches save little overhead. Overly large batches risk:

- Higher p99 latency and tail stragglers.
- Swollen RAM/response buffers and GC pauses.
- DB lock, connection, and worker contention.
- Timeouts forcing retries of giant payloads.
- Hard-to-reconcile failures with many `UNKNOWN` items on disconnect.
- Difficulty isolating noisy tenants/callers.

### Size Testing

Test sizes such as `1, 5, 10, 25, 50` items and measure:

| Metric | What It Evaluates |
|---|---|
| Median/p95/p99 latency | UX and tail behavior |
| Items/s throughput | Real efficiency |
| HTTP requests/s | Whether overhead dropped |
| Downstream calls/item | Whether N+1 was eliminated |
| DB rows examined and lock wait | Query cost |
| CPU/heap/response bytes | Resource consumption |
| Per-item failure rate | Partial error impact |
| Timeout/retry rate | Reliability |
| Authorization denials | Proper access enforcement |
| Cache hit rate | Lost caching benefits |
| 429/503 and queue wait | Saturation/fairness |

**Optimal batch size depends on workload.** Consider a smaller default than maximum so clients can tune within published bounds based on measurements. Never raise max batch size without checking p99 and stability during downstream slowdowns.

## 27. Protocol Safety: Multi-ID GET, Batch Read POST, and Caching

Batch reads are logically **read-only**, yet often use `POST` due to long ID lists. Consequences:

- In HTTP, **GET is safe and idempotent**; `POST` lacks both properties **by default method semantics**, even when implemented read-only.
- Some intermediaries/SDKs auto-retry or cache only GETs; batch-read POSTs need explicit rules.
- Avoid huge query strings on GET; servers/gateways may reject with `414 URI Too Long`.
- POST batch reads lack shareable URLs and standard conditional GET caching.
- Ensure read-only POSTs cause **zero business side effects** like mutating order state just to record usage stats.
- Browser CORS preflight and security behavior can differ by method/headers/body.

### Options Example

```http
GET /v1/orders?ids=ord_1,ord_2,ord_3 HTTP/1.1
Accept: application/json
```

or:

```http
POST /v1/orders:batchGet HTTP/1.1
Content-Type: application/json

{"ids":["ord_1","ord_2","ord_3"]}
```

Both can be valid APIs. Choose based on ID count, cacheability, tooling, URI length, auth, and failure contracts. **Never use POST merely to "dodge" URL length limits while ignoring load, caching, and idempotency risks.**

## 28. Composites: Subrequest Dependencies Complicate Failures

A composite workflow might:

1. Create a customer.
2. Create an order for that new customer.
3. Send a notification.

If the client sends JSON containing three dependent subrequests, the server must decide:

- Run sequentially or in parallel?
- How does step B reference outputs from step A?
- If A succeeds and B fails, does C run?
- If the whole composite times out, where are per-step states queried?
- Does creating a customer roll back if a later step fails?
- Does authz on later steps cover newly created resources?
- Does retrying the composite with the same idempotency key guarantee no duplicate customer/order?

An explicit **workflow with a state machine / job resource** is usually clearer than **JSON carrying arbitrary HTTP requests**, especially with side effects. Batching reduces round trips; it does not replace a defined transaction/saga model.

### Anti-Pattern: Generic HTTP Tunnel

```json
{
  "requests": [
    {"method":"POST","path":"/admin/refunds","body":{"amount":100000}},
    {"method":"DELETE","path":"/v1/users/u17"}
  ]
}
```

Letting clients pick arbitrary paths/methods inside a batch can create **authorization bypasses, internal SSRF, request smuggling, or routing vulnerabilities** unless every real endpoint's policies are strictly re-enforced. Without a compelling product need, prefer **operation-specific batch APIs** with strict schemas and allowlists.

## 29. Security and Privacy in Batching

Beyond per-item authorization, batching introduces specific threats:

- **Enumeration:** probing hundreds of IDs in one call to discover which exist.
- **Cross-tenant data leaks:** batch query omitting the tenant filter.
- **Mass assignment:** bulk PATCH letting callers overwrite system/ownership fields.
- **Mixed-identity execution:** server takes a multi-tenant list and executes under a broad service token.
- **Cache poisoning/leaks:** keys missing body/query scope/permissions.
- **Payload abuse:** deeply nested JSON, thousands of IDs, or expensive regexes/filters.
- **Amplified downstream workload:** one request triggering 100 RPCs or 100 DB transactions.
- **Error side channels:** per-item errors revealing an unauthorized order is `shipped` instead of masking existence.
- **PII/logging:** logging entire lists of order/customer IDs without retention bounds.
- **Webhook/job access:** guessable batch result URIs relying solely on `batchId`.

### Controls

1. Authenticate and authorize access to the batch envelope.
2. Authorize **every resource and action** within the verified tenant.
3. Validate per-item schemas, field allowlists, and aggregate bounds.
4. Enforce rate/weighted quota/concurrency caps per caller/tenant.
5. Minimize error disclosure for unauthorized items.
6. Partition caches by permissions, tenant, and representation.
7. Handle idempotency and concurrency per domain semantics.
8. Never log tokens, PII, or sensitive raw bodies.
9. Restrict access and retention on job/artifact results.
10. Verify proxies/intermediaries and subrequest authorization if applicable.

**A single token on a batch does not mean that token is authorized for every resource inside the batch.**

## 30. Decision Flow Before Processing a Batch

```mermaid
flowchart TD
    A["Receive batch request"] --> B{"Valid body/format/size?"}
    B -->|No| C["400 / 413 with Problem Details"]
    B -->|Yes| D["Authenticate actor, check batch permission"]
    D --> E{"Rate/cost/concurrency budget available?"}
    E -->|No| F["429 / 503 / policy error"]
    E -->|Yes| G["Validate item IDs, paths, duplicates"]
    G --> H{"Mode ATOMIC or PARTIAL?"}
    H -->|ATOMIC| I["Validate whole batch + transaction boundary"]
    H -->|PARTIAL| J["Bound concurrency, process items independently"]
    I --> K{"Can all commit?"}
    K -->|No| L["Rollback; batch error per contract"]
    K -->|Yes| M["Commit + results"]
    J --> N["Per-item outcome + idempotency"]
    M --> O["Return response / store batch status"]
    N --> O
```

This is a conceptual flow. Feasibility and permission checks should execute **without leaking unauthorized information**. For atomic batches, never create side effects before securing the transaction/compensation boundary; for partial batches, persist outcomes safely for post-timeout reconciliation.

## 31. TypeScript Example: Pre-Execution Cost Bounds

```typescript
type BatchReadItem = {
  requestId: string;
  orderId: string;
  expand?: Array<"items" | "shipments">;
};

type BatchReadRequest = {
  items: BatchReadItem[];
};

const POLICY = {
  maxItems: 50,
  maxExpandRelations: 1,
  maxEstimatedCost: 200,
  maxConcurrency: 8
} as const;

function estimateCost(items: BatchReadItem[]): number {
  let cost = 5; // Fixed request overhead, illustrative only.
  for (const item of items) {
    cost += 1;
    if ((item.expand ?? []).length > POLICY.maxExpandRelations) {
      throw queryError("EXPAND_LIMIT_EXCEEDED");
    }
    for (const field of item.expand ?? []) {
      cost += field === "items" ? 3 : 5;
    }
  }
  return cost;
}

function validateBatch(req: BatchReadRequest) {
  if (!Array.isArray(req.items) ||
      req.items.length < 1 ||
      req.items.length > POLICY.maxItems) {
    throw queryError("BATCH_SIZE_LIMIT_EXCEEDED");
  }

  const requestIds = new Set(req.items.map(x => x.requestId));
  if (requestIds.size !== req.items.length) {
    throw queryError("DUPLICATE_REQUEST_ID");
  }

  for (const item of req.items) {
    validateOrderId(item.orderId);
    validateAllowedExpand(item.expand ?? []);
  }

  const cost = estimateCost(req.items);
  if (cost > POLICY.maxEstimatedCost) {
    throw queryError("BATCH_COST_LIMIT_EXCEEDED");
  }

  return { cost };
}

async function batchRead(actor: Actor, req: BatchReadRequest) {
  authenticateAndAuthorizeBatch(actor, "orders.batchRead");
  const { cost } = validateBatch(req);
  await chargeCallerWorkBudget(actor, cost);

  // Enforce request byte limits and deadlines at middleware/gateway.
  // Scoped query must enforce resource authorization per order.
  const orders = await loadVisibleOrdersSetBased(actor, req.items);

  return mapResultsInInputOrder(req.items, orders, actor);
}
```

This is **pseudocode**; helpers, transaction/DB adapters, cancellation, and actual response serialization are omitted. Key points:

- Reject requests before touching the DB if hard limits or cost budgets are exceeded.
- `chargeCallerWorkBudget` needs atomic admission semantics so parallel requests cannot bypass quotas.
- `loadVisibleOrdersSetBased` must bind tenant/permission filters into the query.
- Outputs must map accurately by `requestId` and obey projection/field auth.
- Never treat `maxConcurrency: 8` as a guarantee that the DB runs only 8 queries; enforce execution-layer policies directly.
- Thresholds may differ by endpoint, tenant tier, and operation type.

## 32. Observability: Request Count Does Not Equal Work Count

Moving from 40 GETs to 1 batch POST cuts **request count 40×** in our example. Yet if DB work remains identical, dashboards tracking only HTTP requests will brag "97.5% optimized!" while database load hasn't budged.

### Metrics to Collect

| Metric | Meaning |
|---|---|
| `batch_requests_total` | Count of HTTP batch requests |
| `batch_items_received_total` | Count of input items |
| `batch_items_unique_total` | Unique items after deduplication (if applied) |
| `batch_items_succeeded_total` | Items processed successfully |
| `batch_items_failed_total` | Items with definite failure |
| `batch_items_unknown_total` | Items with uncertain outcome |
| `batch_size_histogram` | Batch size distribution |
| `batch_estimated_cost` | Estimated cost at admission |
| `batch_execution_ms` | p50/p95/p99 latency |
| `batch_response_bytes` | Output size |
| `downstream_calls_per_batch` | Detects fan-out / N+1 |
| `db_rows_examined_per_batch` | Scan volume |
| `batch_partial_success_ratio` | Share of mixed-outcome batches |
| `batch_timeout_total` | Batches exceeding deadline |
| `batch_retry_total` | Retried attempts |
| `work_budget_rejected_total` | Quota rejections |
| `bulk_jobs_queued/running` | Async backlog |
| `idempotency_replay_total` | Reconciled/replayed requests |

Metric names are **illustrative**, not strict standards. Avoid placing raw `orderId`, `requestId`, `Idempotency-Key`, unique tenant IDs, or sensitive bodies into **metric labels**. Instead use low-cardinality labels like size bucket, endpoint, operation type, and error code.

### Measure Both Cost and Experience

A batch can raise items/s throughput while delaying the *first* item because the client waits for all 40 items. For UIs, measure **time-to-first-useful-data** where relevant, not just total response latency.

## 33. Contract Testing and Fault Injection

### Test Matrix

| Scenario | Expectation |
|---|---|
| 1-item batch | Semantics consistent with single-item endpoint |
| Batch at max size | Completes within budget |
| Batch above max size | Clear envelope error; zero downstream execution |
| Body exceeds byte cap | `413`, no excessive parsing/allocation |
| Duplicate items | Follows reject/dedupe policy with accurate mapping |
| Duplicate `requestId` | Rejected if contract requires uniqueness |
| All items valid | Full `results` and accurate `summary` |
| One missing ID | Per-item 404 or policy equivalent |
| One unauthorized ID | Zero existence, tenant, or field leaks |
| Unparseable item | Per-item or whole-batch error per schema policy |
| Atomic batch with one invalid item | Rolls back all; `committed=false` genuinely upheld |
| Partial batch with one invalid item | Valid items still succeed |
| DB race changes state before commit | No invariant violation |
| Client timeout after partial commits | Reconcilable by batch/operation ID |
| Retry with same `Idempotency-Key` | Zero duplicated business effects |
| Retry with same key, different payload | Explicit conflict, no re-execution |
| Two batches, different keys, same resource/action | Domain uniqueness/state blocks double effect |
| Batch calls 50 downstream items | Concurrency cap respected |
| One downstream item hangs | Deadline/cancellation/partial outcomes behave properly |
| `429 Retry-After` | Client backs off without hot-retrying or splitting to evade quota |
| `503` after partial external work | Never guessed as `FAILED`; tracks `UNKNOWN`/reconcile |
| Stale item ETag | Precondition enforced per item/outer policy |
| Cross-tenant cursor/cache | Never serves unauthorized data |
| Partially completed async job | Accurate status + results + retention |
| Single-resource cache hit | Compare efficiency vs. batching |
| Parallel HTTP/2 GETs | Benchmarked against batching rather than assuming batch wins |
| Request with heavy nested fields | Cost model/output caps protect system |
| Authorization service timeout | Never default-allows the batch |

### Deliberate Fault Injection

1. Drop the response after 20/30 items commit.
2. Crash before recording per-item outcomes.
3. Crash after DB commit before publishing outbox.
4. Downstream timeout while one item's side effect is uncertain.
5. Rate limits firing when 100 batches arrive simultaneously.
6. One tenant sends giant batches alongside another tenant's small requests.
7. Serialization failure on item 50 after 49 succeeded.
8. DB plan flips so real cost exceeds estimate.
9. Actor permissions revoked mid-batch.
10. Retry after batch idempotency TTL expires.

Measure **actual business effects, completion time, quota usage, downstream calls, error records, and reconcilability**—do not just assert outer HTTP status `200`.

## 34. Common Anti-Patterns

| Anti-Pattern | Consequence | Replacement |
|---|---|---|
| Counting 1 batch = 1 work unit | Clients bypass quotas | Weighted cost/quota per item |
| Allowing 10,000 IDs just to cut requests | Timeouts, OOM, DB overload | Small batches or async jobs |
| `Promise.all` across all items | Downstream bursts | Bounded concurrency |
| Returning `200` and ignoring per-item status | Client thinks all succeeded | Explicit per-item results and summary |
| Returning `500` if one item fails | Hides successes, triggers dangerous full-batch retries | Partial contract or true atomic rollback |
| Promising atomicity across multiple PSPs | Side effects cannot roll back | Domain saga/reconciliation or partial mode |
| Batching solely to dodge `429` | Still drains capacity | Work budgets and fairness |
| Deduplicating by payload alone | Merges distinct valid intents | Business operation IDs |
| Generating fresh IDs on retry | Double effects | Stable idempotency keys |
| Checking auth once at batch entry | Cross-tenant data leaks | Per-item/field authorization |
| Returning results in arbitrary DB order | Client mis-maps IDs | Correlation via `requestId` |
| Silently dropping duplicate IDs | Broken correlation | Explicit duplicate policy |
| Unbounded response bytes | OOM/timeouts | Output caps / field selection |
| Path-only whole-batch cache keys | Leaks / body mismatches | Scoped caching or no caching |
| BFF turning 40 GETs into 120 RPCs | Hidden fan-out | Batch data access, read models, metrics |
| Conflating `FAILED` and `UNKNOWN` | Retrying external side effects twice | Reconciliation |
| Every item always waits on slowest item | Poor p99 UX | Smaller batches, streaming/jobs, or partial results |
| Composite acting as arbitrary HTTP proxy | Auth/routing bypass | Operation-specific allowlist |
| Skipping parallel HTTP/2 GET tests | Optimizing the wrong bottleneck | Benchmark alternatives |

## 35. Case Exercises

Assume an orders API specifies: batch read max 50 IDs, batch mutation max 20 operations; 200-unit cost budget, 64 KiB request byte limit; partial batch returns `200` with `results[]` keyed by `requestId`, atomic batch rolls back via single-DB transaction; per-order authz and per-tenant quotas. Numbers are for exercise purposes only.

**Q1.** A screen makes 40 sequential GETs. Frontend proposes batching. What should you measure beforehand to be sure batching improves UX?

**Q2.** A 50-ID batch triggers 50 simultaneous RPCs to the shipping service. Why can a single HTTP request still overload the system?

**Q3.** Client receives outer `200 OK`, yet `results[]` has three `404` items. Can it announce "all succeeded"?

**Q4.** A bulk cancel has 20 orders; one has shipped. When must the whole batch roll back, and when is partial success acceptable?

**Q5.** An API promises atomicity yet each item calls an independent PSP. Can an order-service DB transaction guarantee rollback across everything?

**Q6.** Two different `requestId`s both point to `ord_1` in a batch read. May the server return only a single entry for `ord_1`?

**Q7.** A batch contains `ord_tenant_A` and `ord_tenant_B` under a tenant A token. Is checking `orders:read` sufficient?

**Q8.** Client batch-cancels 10 orders; response drops after 7 cancel. How should the client retry given `Idempotency-Key` and per-item operation IDs?

**Q9.** An API uses `GET /orders?ids=...` but the URI grows too long and the gateway returns `414`. What options exist besides raising URI limits infinitely?

**Q10.** A 50-ID batch expands 1,000 line items per order. Is a 50-ID limit sufficient protection?

**Q11.** HTTP/2 multiplexes concurrent GETs and per-ID caching achieves a 90% hit rate. Will batch POST definitely perform better?

**Q12.** One item in a batch fails validation while 19 succeed. Backend wants to return `500` to "signal an error." What goes wrong?

**Q13.** Why doesn't `207 Multi-Status` automatically make a JSON batch standardized and effortless for every client?

**Q14.** A tenant sends 100 batches × 50 read items per minute while the quota only counts 100 HTTP requests. What is the risk?

**Q15.** A batch query returns orders reflecting slightly different instants between two items. Does this violate a default batch-read contract?

**Q16.** 10,000 orders must be updated within 30 minutes. Is raising `maxBatchSize` to 10,000 over one HTTP request a good choice?

**Q17.** The server completed a refund at the PSP yet lost the response. Should the item be `FAILED` or `UNKNOWN` before reconciliation?

**Q18.** A BFF shrinks 30 browser calls into one request, yet makes 90 internal RPCs. Where should you optimize?

**Q19.** Consumers need to update part of a list as soon as the first item arrives. How can a batch waiting for all 40 items hurt UX?

**Q20.** In a benchmark, requests/s drop 90%, items/s stay flat, DB CPU rises 25%, and p99 rises. Can you declare success based solely on requests/s?

### Answers and Explanations

1. Measure **round trips, sequential/parallel GETs, cache hits, HTTP version, p95/p99, backend work, and time-to-first-data**—not request count alone.
2. Because the batch creates **50-way fan-out**; you need bounded concurrency, rate/work budgets, and ideally downstream batching.
3. **No.** Outer `200` only means the batch envelope was handled per contract; the UI must inspect per-item results.
4. **Atomic** when business rules demand all-or-nothing inside a feasible transaction boundary. **Partial** when orders are independent and clients handle per-item outcomes.
5. **No.** A local order-DB transaction cannot roll back an independent PSP; design partial/saga/reconciliation or narrow the atomicity claim.
6. **Only if the contract permits deduplication and still returns mappings for both `requestId`s.** Otherwise reject duplicates or return full entries.
7. **No.** Enforce tenant, owner/assignment, and field permissions on **every order**.
8. Retry with **the same batch key/fingerprint** to replay/reconcile; if retrying a subset, preserve **per-item business operation IDs** per contract; never treat a timeout as all-failed.
9. Use a **well-specified POST batch read**, split into smaller GETs, or design a dedicated endpoint while keeping cost limits and caching considerations.
10. **No.** Add nested row caps, response byte limits, expand depth, cost budgets, and deadlines.
11. **Not necessarily.** Cached GETs + HTTP/2 multiplexing may win; benchmark with real traffic and cache ratios.
12. Clients may retry the entire batch and **duplicate already-committed effects**; return per-item failures in the envelope or perform a genuine atomic rollback.
13. `207` carries WebDAV origins/semantics; **custom JSON representations still need schemas and client agreement**.
14. Callers can consume **5,000 item operations** while quota sees 100 requests; add weighted work budgets.
15. **Not necessarily.** Batch reads do not guarantee cross-query/cross-service snapshots by default unless explicitly contracted.
16. **No.** Use an **async bulk job** with quotas, progress tracking, retries, item outcomes, and authorization.
17. **`UNKNOWN`** until confirmed by the PSP; never blindly retry a refund as a fresh operation.
18. Measure downstream fan-out and adopt **set-based batch queries, service batch APIs, caches/read models, and bounded concurrency**, not merely fewer frontend calls.
19. Increases **time-to-first-useful-data** and lets stragglers stall the whole batch; consider smaller chunks or well-specified streaming.
20. **No.** HTTP requests dropped while DB cost and p99 degraded; evaluate **item throughput, total cost, and SLOs**, not a single metric.

## 36. Checklist for Safe Batch API Design

- [ ] Bottleneck identified: round trips, request overhead, caching, N+1, or backend CPU/IO.
- [ ] Compared **bounded parallel GETs / HTTP/2 / batch / BFF / async jobs**.
- [ ] Clear distinction between **batch read**, **bulk mutation**, and **composite workflow**.
- [ ] Explicitly published **atomic vs. partial** mode; semantics never guessed from the word "batch."
- [ ] Envelope errors separated from **per-item results** with stable statuses and codes.
- [ ] Results correlate cleanly back to inputs via `requestId`/resource ID with clear ordering/duplicate rules.
- [ ] Hard limits enforced: item counts, request bytes, ID lengths, nesting depth, response bytes.
- [ ] **Cost-based quotas** account for item/expand/downstream costs, not HTTP request count alone.
- [ ] Concurrency bounds exist per batch and across all running batches/jobs.
- [ ] End-to-end deadlines, cancellation, resource caps, and downstream protections in place.
- [ ] Set-based DB queries used where appropriate; N+1 and unbounded fan-out eliminated.
- [ ] Per-item, per-field, tenant, and ownership authorization enforced without existence leaks.
- [ ] Duplicate-input handling and batch/item idempotency rules specified.
- [ ] Retries, timeouts, and `UNKNOWN` states never replay external business effects.
- [ ] Atomic batches use genuine transactions within provable boundaries; partial batches report clear per-item states.
- [ ] Large volumes routed to async jobs with proper status, result downloads, retention, and quotas.
- [ ] Per-resource caching/ETag/conditional semantics not accidentally sacrificed when bundling.
- [ ] Caches partition by body/tenant/permissions; path-only batch cache keys avoided.
- [ ] `429`/`503` and `Retry-After` distinguished from permanent policy violations.
- [ ] Composite requests (if supported) restricted to allowlisted operations without bypassing auth.
- [ ] Benchmarked p50/p95/p99, items/s, DB cost, downstream calls, cache hits, and response bytes.
- [ ] Tests cover partial failures, atomic rollbacks, duplicates, unauthorized items, concurrent edits, and crashes/timeouts.
- [ ] Compatibility documented when changing max sizes, response schemas, error codes, or modes.

**Conclusion:** Batching can cut network overhead and simplify some integrations, yet **fewer HTTP requests do not mean less load or fewer errors**. A well-designed batch bounds **item counts, total cost, concurrency, and output size**, while clearly specifying **envelope vs. per-item errors, partial success vs. atomicity, retries, and idempotency**. Target the true bottleneck, enforce per-resource authorization, leverage caching and HTTP multiplexing where they shine, and move massive workloads to async jobs. That way, batching improves experience while preserving correctness, operability, and contract reliability.
