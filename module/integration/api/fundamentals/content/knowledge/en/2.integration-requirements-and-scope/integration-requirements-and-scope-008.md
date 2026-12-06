# Choosing API Granularity Around Actual Caller Tasks

## Learning Objectives

After this lesson, you can:

- Explain **API granularity** and why endpoint count, network round trips, and returned data scope shape the integration experience.
- Distinguish **too fine-grained**, **too coarse-grained**, and APIs designed around a **meaningful caller task**.
- Starting from an actual consumer journey, determine required data, operation boundaries, latency, consistency, and permissions before finalizing endpoints.
- Weigh resource-oriented APIs, task-oriented APIs, data aggregation, batching, pagination, and asynchronous processing.
- Evaluate designs across scalability, security, reliability, contract evolution, and operational cost.

## 1. What Is API Granularity?

In integration design, **API granularity** is how business capabilities and data are divided into units of interaction used by callers. Each unit may be a request–response call, an RPC method, or submitting a job and retrieving results later. An overly fine-grained API forces callers to stitch together many tiny calls; an overly coarse-grained API bundles unrelated responsibilities or dumps excessive data.

For instance, a customer opens an **order details** screen. The screen needs the order ID, status, line items, total amount, and shipping info. Users do not care how many database tables or services store those fields. If the API forces the client to call `getOrderStatus()`, `getOrderItems()`, `getShippingAddress()`, `getShipmentState()`, and `getOrderTotals()` separately and assemble them locally, the server's data-boundary logic leaks into the client.

Conversely, if `GET /v1/customers/{id}/everything` always dumps all orders, every payment, access logs, risk profiles, and warehouse details, the order screen downloads unnecessary data and risks exposing sensitive fields. A suitable API might be **one order-detail response containing fields needed for the task**, leaving supplementary data accessible via dedicated resources or operations.

### 1.1. API Contracts Must Start with Caller Needs

A sound **communication contract** answers:

1. **Who is calling?** Internal app, partner, mobile client, or another service? What permissions does the caller hold?
2. **What do they want to accomplish?** View a list, look up details, confirm payment, reserve stock, or submit a processing job?
3. **What outcome is sufficient?** Which fields are needed immediately, and which belong only in drill-downs?
4. **When is the result needed?** Is there an interactive deadline, or can work finish asynchronously?
5. **What if part of it fails?** Are partial results or cached data acceptable? Does the operation require atomicity?
6. **Where does data ownership lie?** Which data source holds authority to confirm business facts?

Granularity is a decision **about contract boundaries**, not merely whether a URL is short or long. Two APIs with the exact same endpoint count can differ dramatically in the number of requests required to finish a task.

## 2. Three Granularity Levels Viewed Through One Task

Suppose a customer support app needs to open order `ord_2048` and show its status, total amount, purchased items, and estimated delivery date.

### 2.1. Too Fine-Grained: Many Calls for One Task

```http
GET /v1/orders/ord_2048/status
GET /v1/orders/ord_2048/total
GET /v1/orders/ord_2048/items
GET /v1/orders/ord_2048/shipment
GET /v1/orders/ord_2048/customer
```

Likely drawbacks:

- The client must orchestrate multiple requests; if run sequentially, latencies add up.
- The client must join responses and handle partial failures across calls.
- Two reads taken at different moments may observe inconsistent states—for instance, updated order status paired with stale shipping data.
- Changing internal storage layouts can force many clients to rewrite assembly logic.

**Not every small endpoint is wrong.** Small endpoints are useful when they serve an independent, reusable task or carry distinct permissions, change frequencies, and cache policies. The issue is the **cost to complete an actual task**.

### 2.2. Task-Appropriate: Right Data and Right Scope

```http
GET /v1/orders/ord_2048 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ord_2048",
  "status": "shipped",
  "total": {"amount": 425000, "currency": "VND"},
  "items": [
    {"sku": "BOOK-01", "name": "Sach API", "quantity": 1,
     "lineTotal": {"amount": 425000, "currency": "VND"}}
  ],
  "shipment": {
    "status": "in_transit",
    "estimatedDeliveryDate": "2026-12-02"
  }
}
```

This is an **illustrative example**. The API supplies enough information for the client to render a common screen in a single call, while withholding internal fields such as cost prices, fraud scores, or carrier tokens. Response size, max line items, and shipment details should be bounded by explicit contract rules.

### 2.3. Too Coarse-Grained: "Fetch Everything" or "Do Everything"

Consider a `GET /v1/customers/{id}/full-history` that always returns thousands of orders and full nested details just for a screen needing the latest order. This inflates payloads, wastes bandwidth, complicates pagination, obscures field-level permissions, and couples the response to many backend systems.

Another variant is a "mega-operation" endpoint that simultaneously alters orders, deducts inventory, charges payment, books shipping, and sends emails without publishing transaction boundaries or partial-failure states. Bundling steps into one call does not make them **atomically succeed together**.

| Dimension | Too Fine-Grained | Task-Appropriate | Too Coarse-Grained |
| --- | --- | --- | --- |
| **Requests per task** | Potentially many | Few enough to complete the job | Few, though one request may trigger unneeded work |
| **Payload** | Small per call; high header/connection overhead | Needed fields, bounded | Prone to surplus or sensitive data |
| **Caller burden** | Must stitch state and business logic | Consumes a meaningful contract | Forced dependency on unrelated fields/responsibilities |
| **Contract evolution** | Many small integration points | Stable boundaries aligned to needs | Single change can impact many consumers |
| **Errors and reliability** | Many failure points while assembling | Explainable error scope | Vulnerable to every dependency bundled into the call |

## 3. Gathering Needs Before Picking Endpoints

To choose granularity, start from the **consumer journey**. A screen or business step can be a helpful starting point, yet not every screen warrants its own endpoint: look for **stable, shared tasks**.

### 3.1. Mapping Tasks and Data

Example e-commerce needs:

| Consumer and Task | Data Needed Immediately | Data That Can Wait | Constraints |
| --- | --- | --- | --- |
| **Mobile:** open 20 recent orders | ID, timestamp, total, status per order | Item details, shipping scan log | Small single page; owner-only access |
| **Mobile:** open one order | Items, prices, total, status, delivery summary | Full tracking scan events | Authorized read; fast response |
| **CS agent:** inspect shipping history | Chronological delivery events | Invoices and payment records | Staff permissions; paginated if many events |
| **Warehouse service:** reserve order stock | Order ID, SKU, quantity; reservation outcome | UI/customer details | Concurrency control, idempotency, reservation expiry |
| **Shipping partner:** push status update | Assigned shipment ID and new status | Cost prices, order risk score | Partner authorization; webhook/callback auth if applicable |

This table points toward distinct **contract shapes**: lists return summaries, order details return task-relevant fields, event logs form paginated sub-resources, and stock holds form controlled side-effecting commands.

### 3.2. Adding Quantitative and Business Constraints

Before merging or splitting requests, clarify:

- **Cardinality:** max line items per order; how many orders per customer; max items per batch?
- **Usage profile:** call rate, consumer count, payload sizes, peak traffic, p50/p95/p99 latency distributions.
- **Data freshness:** is a 30-second cache acceptable, or must reservation status reflect live source state at decision time?
- **Consistency:** which fields must reflect a single coherent business state? Are snapshots or single-source transactions needed?
- **Permission boundaries:** which fields belong strictly to staff, partners, or account owners?
- **Dependencies:** which backing systems supply data? Can partial results return if a dependency is down?
- **Evolvability:** which consumers deploy on independent schedules; which changes require advance notice?

An API contract is a **commitment to data semantics and behavior**, not a mirror of database tables. Asking these questions prevents both leaking storage structure and over-bundling.

## 4. Designing Read APIs: Summaries, Details, and Extended Data

A pattern effective across many systems separates **summary lists**, **single-resource details**, and **on-demand extended data**.

### 4.1. Lists: Return Just Enough to Choose an Item

```http
GET /v1/orders?status=shipped&limit=20 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
```

```json
{
  "items": [
    {
      "id": "ord_2048",
      "createdAt": "2026-11-26T08:15:00Z",
      "status": "shipped",
      "total": {"amount": 425000, "currency": "VND"}
    },
    {
      "id": "ord_2047",
      "createdAt": "2026-11-25T09:00:00Z",
      "status": "shipped",
      "total": {"amount": 99000, "currency": "VND"}
    }
  ],
  "nextCursor": "cursor_example_2"
}
```

This is an **illustrative page**. The server must scope orders by **caller identity and permissions**, validate `status`, cap `limit`, apply stable sorting, and define `nextCursor` behavior. Cursors should be opaque: clients must not parse or forge them. Under concurrent writes, contracts must specify pagination behavior and consistency.

When the list response already includes status and total, the client avoids 20 extra `/orders/{id}/total` calls just to render one page. This prevents the integration-layer **N+1 network requests** problem.

### 4.2. Details: Additional Fields When Users Actually Open an Item

`GET /v1/orders/{orderId}` can return line items, totals, and essential shipping details. **Infrequently viewed, potentially huge subsets**—such as logs of thousands of tracking scans—can live at `GET /v1/orders/{orderId}/shipment-events?limit=50`.

Split separately when data has lower read frequency, different permission scopes, unbounded size, or distinct update/cache patterns. Avoid an unbounded `include=everything` parameter letting clients pull arbitrary object graphs.

If supporting `fields` or `include` parameters, publish allowed values, cap depth and query cost, enforce **per-field and per-resource authorization**, and design cache keys carefully.

### 4.3. Distinguishing Aggregated Responses from Transactional Aggregates

A server can **aggregate read data** from orders, catalog, and delivery to cut client round trips. Yet a response assembled across three systems **does not automatically guarantee a consistent point-in-time snapshot**.

If order status and reservation status must align strictly to decide "eligible to confirm," design an authoritative business source, consistency checks, or an authoritative confirmation operation. Never infer "all fields sit in one JSON" means distributed ACID transactions.

## 5. Designing Write APIs Around Business Intent

For mutations, granularity must reflect **meaningful units of work and business invariants**.

### 5.1. Pure CRUD Is Not Always Enough

Suppose the UI has a **cancel order** action. A purely table-driven design might let the client call:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/json

{"status":"cancelled"}
```

Allowing callers to set arbitrary statuses puts business decisions in client hands: can a shipped order be canceled, when are refunds triggered, is held stock released, must partners be notified?

A **task-oriented cancellation** contract is clearer:

```http
POST /v1/orders/ord_2048/cancellations HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: cancel-2048-request-01

{"reason":"customer_requested"}
```

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/orders/ord_2048/cancellations/can_15

{
  "cancellationId": "can_15",
  "orderId": "ord_2048",
  "status": "accepted"
}
```

These endpoints, bodies, and statuses illustrate **one example design choice**, not the sole right way. `201` fits when a cancellation-request resource is created; `accepted` confirms intake under contract, **not necessarily that order cancellation is fully finalized**. If work finishes asynchronously, the API may choose `202 Accepted` with a tracking URI. If cancellation completes synchronously, it can return the canceled order state with an appropriate success code.

The server enforces eligibility, valid state transitions, concurrency, refunds, and retry safety. `Idempotency-Key` matters only when the server enforces deduplication, stores outcomes, and checks payload consistency; sending the header without server logic does nothing.

### 5.2. Picking Transaction Boundaries

A business command should enclose updates that **must be validated together**. For example, "reserve two items for an order" is usually **one multi-line reservation intent**, rather than the client calling per SKU and manually rolling back if the second SKU fails.

Even so, when logic coordinates inventory, payments, and shipping across independent systems, a single HTTP call does not turn the workflow into a cross-system **ACID transaction**. Define intermediate states, per-step error handling, compensations, reconciliation, and hold expirations.

| Task Type | Commonly Appropriate Granularity | Special Considerations |
| --- | --- | --- |
| Update account display name | `PATCH` resource or permitted fields | Permissions, validation, concurrent edits |
| Cancel an order | Business operation or cancellation-request resource | State rules, refunds, idempotency, uncertain outcomes |
| Reserve multiple lines for one order | Single order-level reservation command with line list | Atomicity within warehouse scope, contention, hold expiry |
| Export report taking minutes | Create job, then poll status | Deadlines, statuses, retries, download authorization |

### 5.3. When to Use Batching?

If a client needs availability for 50 SKUs in one task, a **batch** endpoint collapses 50 calls into one:

```http
POST /v1/inventory/availability:batchGet HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"skus":["SKU-01","SKU-02","SKU-03"]}
```

```json
{
  "results": [
    {"sku":"SKU-01","available":true},
    {"sku":"SKU-02","available":false},
    {"sku":"SKU-03","available":true}
  ]
}
```

`POST` works well here to pass large ID lists or complex filters in the body; the `:batchGet` suffix is an **RPC-style convention**, not an HTTP/REST requirement. For tiny, simple queries, `GET` with query parameters can work too.

Batch contracts must specify **max items**, handling of duplicate/missing IDs, order preservation vs. keyed maps, partial errors, timeouts, per-SKU permissions, and load caps. A read batch **does not imply all items were snapshotted at the exact same instant**. For side-effecting write batches, document atomicity and partial-retry semantics explicitly.

## 6. Trade-Offs Across Performance, Reliability, and Operating Cost

### 6.1. Network Call Count and Latency

Suppose a screen needs 20 order summaries. Design A fetches 20 IDs then calls 20 detail endpoints; Design B returns summaries in one paginated call.

To illustrate the effect, assume **35 ms per network round trip**, excluding server processing:

- If 20 calls execute **sequentially**, round trips alone consume `20 × 35 = 700 ms` (excluding the initial ID list call).
- If 20 calls run **in parallel** with adequate resources, wall-clock time drops sharply; yet total requests, header overhead, gateway load, and rate-limit exposure still climb.
- If one list request returns all 20 summaries, client-observed round trips drop to **one**. The server may still fan out internally; actual net gains depend on execution and load testing.

These numbers are **educational assumptions**, not benchmarks or latency guarantees. Never multiply average call times to predict end-to-end p95/p99. Measure end-to-end journeys, per-task request counts, payloads, and dependency latencies in realistic environments.

### 6.2. Bundling Requests Can Widen Blast Radius

An "aggregate everything" API that synchronously calls 5 mandatory dependencies can time out whenever one minor dependency lags. When designing responses, classify which data is:

- **Mandatory** for a valid outcome; if missing, return an explicit error or status.
- **Gracefully degradable**; when missing, indicate clearly via `null`, sub-status fields, or a defined `warnings` structure so clients do not mistake outage for empty data.
- **Eligible for stale caching** within published bounds; never use stale cache to confirm balances or stock holds when live truth is required.

An aggregated endpoint can report per-section status, yet must not label the response "complete" while a mandatory section remains unfinished.

### 6.3. Payloads, Pagination, and Cost Bounds

Returning more data is not always better. Oversized payloads inflate bandwidth, JSON parsing CPU, memory, and cache footprint. Therefore:

- Lists enforce **item caps** and pagination.
- Resources with unbounded child arrays split them into paginated sub-collections or scoped queries.
- Aggregated views return only fields authorized for that consumer group; field selection never bypasses authorization.
- Avoid queries whose cost grows unbounded with `include`, `depth`, or `limit`; set hard ceilings and monitor.

### 6.4. Permission and Security Boundaries

If internal staff may view risk notes while customers must not, you **cannot** ship one shared response and rely on the customer UI to hide the field. Any data leaving the server is visible in network tabs and SDK traffic.

Use dedicated DTOs or consumer-specific resources/endpoints backed by **server-side authorization** by role, owner, and tenant. When a batch touches multiple objects, validate permissions on **every object**, not just endpoint access. A valid token never implies permission over every resource of that type.

## 7. Combining Resource-Oriented and Task-Oriented APIs

You need not choose dogmatically between "pure CRUD" and "one RPC per button." Strong contracts blend:

- **Stable read resources:** `GET /v1/orders`, `GET /v1/orders/{id}` for lookups and status reads.
- **Rule-governed business commands:** `POST /v1/orders/{id}/cancellations` or `POST /v1/inventory/reservations`.
- **Consumer-tailored surfaces:** a BFF (*Backend for Frontend*) or composition layer when web/mobile require different field shapes and latency budgets than B2B integrators.
- **Bounded batches:** grouping homogeneous queries/ops cleanly with explicit partial-error semantics.
- **Async jobs:** for long-running work, return intake ack, job ID, and lookup mechanism rather than holding connections open for minutes.

```mermaid
flowchart TB
  M[Mobile App] --> B[BFF: data tailored for mobile journeys]
  P[Shipping Partner] --> A[Partner API: delivery contract]
  B --> O[Order API]
  B --> S[Shipping API]
  A --> S
  O --> I[Inventory API]
  O --> D[(Order Data)]
```

This diagram is **logical**, not dictating one process per box. A BFF cuts client round trips and shapes UI responses, yet it still manages timeouts, caching, quotas, permissions, and network dependencies. Do not move core order business rules or data ownership into a BFF just to serve a new screen.

### 7.1. API Boundaries Need Not Mirror Database Boundaries

A service may store orders across many tables while publishing **one coherent order resource**. Conversely, two systems owning distinct facts should never share write access to the same table merely to save a network call. Contracts hide storage internals while making **truth and mutation ownership** explicit.

### 7.2. Change Frequency Shapes Grouping

If delivery status updates every few seconds while line items rarely change, clients may benefit from a dedicated status endpoint or push channel. Re-fetching full order details repeatedly wastes resources and complicates caching. Conversely, splitting every field just because it "might change" creates excessive chatty calls.

Examine **actual usage patterns**: which fields are read together, which mutate independently, where load sits, whether caching applies, and whether operations carry distinct permissions.

## 8. A Practical Decision Process

A consistent workflow helps teams justify granularity choices:

| Step | Action | Concrete Output |
| --- | --- | --- |
| **1. List tasks** | Trace end-to-end scenarios per consumer cohort | Task list, actors, terminal outcomes |
| **2. Map data & authz** | Identify required/optional fields, owners, tenants, sensitivity | Per-task data map |
| **3. Set NFRs** | Define deadlines, freshness, traffic, sizes, fault tolerance | Latency budgets, consistency, quotas |
| **4. Propose API boundaries** | Pick read resources, business commands, composition, pagination, or batches | Sample requests/responses and error codes |
| **5. Analyze call paths** | Count round trips, sync/async dependencies, load, fallbacks | Expected calls, dependencies, failure points |
| **6. Check compatibility** | Audit per-field/resource authz, schemas, retries, versioning | Implementable, testable contract |
| **7. Measure & tune** | Run representative journeys and capture end-to-end metrics | Empirical evidence for merge/split choices |

### 8.1. Decision Guide: Merge or Split?

**Consider merging** when small items/tasks are routinely used together with compatible permissions and deadlines, or when client assembly causes excessive round trips and duplicated logic.

**Consider splitting** when a subset is huge, updates independently, requires pagination, or carries distinct permissions; when an optional dependency slows core paths; or when an action carries its own lifecycle and rules.

**Consider batching** when callers perform many **homogeneous** operations over known IDs/inputs. **Consider async jobs** when work runs long and users need not block on completion inside the initial HTTP call.

There is no magic rule like "more than three endpoints is wrong." Appropriate granularity flows from **task semantics and real measurements**, anchored in clear responsibility and data boundaries.

## 9. Design Scenario: Shopping Cart Screen

**Context:** A buyer opens a cart holding 12 items. The screen needs names, images, current prices, quantities, sellability status, and estimated total. When clicking "Checkout," the system must verify current prices and reserve stock per latest rules.

An overly fine-grained design forces the client to call per-product info, per-SKU price, per-SKU stock, and sum totals locally. An overly coarse design dumps full purchase history, saved payment cards, and every product variant just to show the cart.

**Reference design:** provide a read API for the **current cart** returning display-ready fields, e.g.:

```http
GET /v1/carts/current HTTP/1.1
Host: shop.example.test
Authorization: Bearer <user-access-token>
Accept: application/json
```

```json
{
  "cartId": "cart_91",
  "items": [
    {
      "sku": "SKU-01",
      "name": "But chi",
      "quantity": 2,
      "unitPrice": {"amount": 15000, "currency": "VND"},
      "availability": "available"
    },
    {
      "sku": "SKU-02",
      "name": "So tay",
      "quantity": 1,
      "unitPrice": {"amount": 45000, "currency": "VND"},
      "availability": "available"
    }
  ],
  "estimatedTotal": {"amount": 75000, "currency": "VND"},
  "quoteExpiresAt": "2026-11-27T10:15:00Z"
}
```

The sample displays 2 of 12 items for readability. If contracts permit huge carts, define item caps, pagination, or batch lookups. `estimatedTotal` and `availability` are **indicative quotes at read time**, not binding guarantees until checkout; `quoteExpiresAt` holds weight only if enforced by the server per contract.

At payment, the server receives a **checkout intent** (e.g., `POST /v1/checkouts` with an idempotency key), re-verifies prices, permissions, and stock holds, and returns confirmed results or a queryable pending status. Never trust the client to submit `estimatedTotal` and self-confirm payment.

**Benefit:** the cart screen gets everything in one read contract, while financial/inventory invariants reside in authoritative write operations. Merging reads never forces merging all writes into one unmonitorable mega-call.

## 10. Practice Exercises and Suggested Answers

**Exercise 1 — List design:** An app displays 30 orders with ID, status, and total. The current API returns 30 IDs, requiring 30 detail calls. Propose an improved contract and two metrics to measure the gain.

**Hint:** `GET /v1/orders?limit=30` returning summary items and a cursor; `GET /v1/orders/{id}` reserved for opening details. Measure round trips per screen load, end-to-end p95 latency, total bytes transferred, or gateway RPS. Never assume fewer calls automatically make the server faster—measure internal aggregation cost.

**Exercise 2 — Order placement:** The client currently calls `reserveSku(A)`, `reserveSku(B)`, `reserveSku(C)` and manually rolls back the first two if one fails. How would you adjust API boundaries?

**Hint:** Design one **order-and-lines reservation** command owned by the inventory service, defining all-or-nothing vs. partial outcomes, contention, hold TTL, idempotency, and reconciliation. If all three SKUs are mandatory, enforce atomicity **within the inventory service's control**. If spanning independent systems, document transaction limits and compensation plans.

**Exercise 3 — Splitting data:** Order details always load 5,000 shipping events, yet 95% of users never open the history tab. What would you change?

**Hint:** Keep summary delivery status in order details, and move full logs to a paginated, filterable `/shipment-events` endpoint. Fetch only when users open history, authorize by order, and measure load. Add caching or dedicated status updates if freshness permits.

**Exercise 4 — Data permissions:** `GET /v1/orders/{id}?include=finance,shipping` serves both customers and staff. A customer swaps `include=shipping` to `include=finance`. How should the system respond?

**Hint:** Server must verify identity, permission on `orderId`, and authorization for **each data section**. If `finance` is unauthorized, reject or omit per published contract—never rely on hiding UI toggles. Consider separate staff contracts if shapes or release cadences diverge widely.

## 11. Granularity Review Checklist

- Is the **end-to-end task of each consumer** documented before defining endpoints?
- How many **requests**, bytes, and **end-to-end** time does a common task take?
- Do responses contain surplus fields, unbounded arrays, or unnecessary sensitive data?
- Are callers forced to assemble business logic or manage transactions the server should own?
- Do write commands clarify **intent, state checks, atomicity, and retry/idempotency behavior**?
- Should subsets with different read rates, permissions, or caching needs be split?
- For batches, are **caps, partial errors, result ordering, and per-item permissions** defined?
- For aggregated responses, are **freshness, consistency, and mandatory/optional dependencies** clear?
- Are contracts in place for errors, timeouts, pagination, versioning, and compatibility tests for existing consumers?
- Were merge/split choices validated with **observation and load measurements** rather than gut feel?

## Summary

API granularity should emerge from **callers' actual tasks and business responsibilities**. Overly fine APIs multiply round trips, orchestration complexity, and client sync headaches; overly coarse APIs bloat payloads, tangle dependencies, and blur permission boundaries. Effective designs typically combine summary lists, bounded details, clear business commands, targeted batches, and async jobs for long work.

When treating APIs as **integration contracts between systems**, ensure every operation has stable semantics, crisp data authorization, predictable errors, and suitable response times. Ground final decisions in **consumer journeys, data ownership, consistency, security, reliability, performance, and cross-version compatibility**.