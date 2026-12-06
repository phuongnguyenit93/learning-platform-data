# Designing Aggregated APIs and the Risks of Multi-Service Dependencies

An e-commerce app needs to display order details: order ID, customer, payment status, inventory reservation status, and estimated delivery time. This information may reside across **four different systems**. If the client calls each service individually, it must know multiple APIs, multiple permissions, multiple error types, and join the data itself. A common solution is building an **aggregation/composition API**: the client calls one endpoint, and the aggregating backend calls the downstream sources and returns a unified representation.

That solution makes the integration experience look simpler, yet **it does not eliminate dependencies—it moves them behind a new boundary**. If Orders responds fast while Payment times out, what should the aggregated API return? If Inventory just updated while Delivery still uses a stale snapshot, is the representation still trustworthy? If one service operates at 99.9% availability, what happens when the endpoint requires all four services to succeed together? If a client sends 100 requests/second, how much does backend traffic increase?

This is the lesson **"Designing Aggregated APIs and the Risks of Multi-Service Dependencies"** in the **Designing APIs at Multi-System Boundaries** chapter of module `INTEGRATION_API_FUNDAMENTALS`. This module builds the foundation of designing APIs as **communication contracts between systems**: from request–response, HTTP, and exchange data to errors, versioning, compatibility, security, reliability, and performance. Therefore, this lesson goes beyond assembling JSON; we examine how to **make architectural decisions and publish an operable contract**.

After this lesson, you will be able to:

1. Distinguish aggregated APIs from API Gateways, Backends for Frontends (BFF), orchestration, and read model/materialized view patterns.
2. Evaluate when an aggregated endpoint genuinely serves client needs.
3. Estimate the impact of **fan-out**, latency, availability, and correlated failures.
4. Design data-return rules when one or more downstream services fail or slow down.
5. Resolve questions of data consistency, authoritative sources, and freshness.
6. Define boundaries for authentication, authorization, tenants, PII, and logging when an API aggregates data.
7. Establish appropriate deadlines, concurrency limits, caches, batching, retry budgets, and observability.
8. Write contracts, test matrices, and runbooks for an endpoint aggregating multiple services.

## 1. What Problem Does an Aggregated API Solve?

Suppose a client needs an "Order Details" page. The data is scattered:

| System | Authoritative data | Hypothetical endpoint |
| --- | --- | --- |
| Orders | Order ID, line items, order status | `GET /orders/{id}` |
| Payments | Payments, refunds | `GET /payments?orderId={id}` |
| Inventory | Reservations by SKU | `GET /reservations?orderId={id}` |
| Delivery | Carrier, ETA | `GET /deliveries?orderId={id}` |

Without an aggregated API, the client might call four endpoints. With an aggregated API:

~~~http
GET /v1/order-summaries/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "payment": {"state": "paid"},
  "inventory": {"state": "reserved"},
  "delivery": {"state": "in_transit", "eta": "2026-12-02T10:00:00Z"}
}
~~~

The client only needs to understand **one purpose-built representation**. The aggregating backend handles communicating with the services, mapping data, resolving schema differences, timeouts, and permissions.

### Do Not Confuse Aggregation with Data Replication

An aggregated API may **call services per request**, **read caches**, **read a prebuilt read model**, or combine these approaches. Each strategy carries different latency and consistency characteristics. The word "aggregation" alone does not specify where the data comes from or how fresh it is.

## 2. Architecture: Before and After Aggregation

### Client Calls Multiple Services Directly

~~~mermaid
flowchart LR
    C["Partner Client"] --> O["Orders API"]
    C --> P["Payments API"]
    C --> I["Inventory API"]
    C --> D["Delivery API"]
~~~

Pros: the client can call only the sources it needs and independently control partial retries/caching. Cons: the client is coupled to multiple contracts, multiple auth points, and must handle each source's states.

### Aggregated API Sitting in the Middle

~~~mermaid
flowchart LR
    C["Partner Client"] --> A["Order Summary API"]
    A --> O["Orders"]
    A --> P["Payments"]
    A --> I["Inventory"]
    A --> D["Delivery"]
~~~

Pros: simplifies the client interface, centralizes mapping policies, caching, and dependency control. Cons: one external request can trigger multiple internal requests, making latency and failure domains more complex.

**An aggregated API is a trade-off about where complexity lives**, not a magical transformation that reduces total system errors.

## 3. Distinguishing Aggregation, Composition, and Orchestration

Terms often overlap, but separating them by responsibility is useful:

| Concept | Common meaning | Example |
| --- | --- | --- |
| **Aggregation** | Combining data from multiple sources into one representation | Order overview page |
| **Composition** | Combining capabilities/data from multiple services into a use-case-oriented API | Profile API combining account, preferences, and entitlements |
| **Orchestration** | Coordinating multi-step conditional workflows, potentially with side effects | Confirm order → reserve stock → capture payment |
| **API Gateway** | Entry point: routing, authentication, rate limiting, edge policies | Route `/v1/orders` to Orders |
| **BFF** | Backend optimized for one client category | Mobile BFF returning lean payloads |
| **Read model/materialized view** | Aggregated data updated prior to read requests | Dashboard reading an event-driven projection |

An endpoint that only returns read data from multiple sources is typically aggregation. An endpoint triggering a **chain of write commands across multiple services** enters orchestration, demanding idempotency, workflow state, compensation, and reconciliation unlike read-only composition.

### Do Not Turn the Gateway into a Catch-All for Business Logic

A gateway can handle routing and shared policies; placing complex domain-joining logic inside gateway configurations makes testing, rollback, and authorization hard. Whenever aggregation carries real business semantics, give it a **clearly owned component/service** rather than hiding that logic in routing rules.

## 4. When Is an Aggregated API Worth Building?

Positive signals:

- **Clear use case:** a screen or workflow consistently needs the exact same set of data.
- **Multiple clients duplicate joining logic:** turning the mapping into one contract eliminates duplication.
- **Network round trips are costly:** mobile or distant partners benefit from fewer external calls.
- **Internal sources should not be exposed directly:** clients should see only a vetted business projection.
- **Centralized access control is needed:** a single service enforces use-case-level policies.
- **Internal caching/batching can optimize traffic:** reducing fan-out rather than merely shifting it.
- **Data contracts are organized by purpose:** the endpoint has clear semantics and versioning.

For example: every time a B2B dashboard opens, it needs order status, payment status, and ETA. Clients have no reason to know internal service names or each domain's join IDs directly.

### When to Consider Other Options

If clients only rarely need Payment info, forcing **every request** to wait on Payment makes the endpoint slower and more fragile. If the data requires real-time consistency while sources offer no consistent snapshot, live aggregation cannot solve it on its own. If a request asks for 100 product details, looping over individual product API calls triggers massive fan-out.

**The right question is not "should we use aggregation?" but "which use case justifies trading multiple dependencies for a single aggregated contract?"**

## 5. Define Product Boundaries Before Writing the Endpoint

A solid aggregated API clarifies:

1. **Who uses it?** Mobile, partner ERP, internal dashboard, or batch system.
2. **What decision does it support?** Status display, reconciliation, operations, or billing.
3. **Which data is essential?** Without it, the response has no value.
4. **Which data is supplemental?** Can be absent, stale, or replaced with a labeled placeholder.
5. **Freshness requirements?** Real-time, seconds, minutes, or periodic snapshot.
6. **Latency budget?** How long users wait; target p95/p99.
7. **Minimum availability?** Are partial responses allowed?
8. **Permissions and data scopes?** Which tenants/roles see which fields.
9. **What to do on failure?** Retry, stale cache, degrade, or fail closed.
10. **Who owns the contract?** Does the aggregated API owner coordinate with source services?

If an endpoint is for **display**, a labeled stale ETA may be acceptable. If it drives **refund decisions**, stale payment state can cause financial loss; in that case, re-verify against the authoritative source before acting.

## 6. Fan-Out: One Request Can Become Many Requests

Calling one endpoint does not mean the system executes only one call.

~~~text
Client → GET /order-summaries/{id}
            ├─ Orders GET
            ├─ Payments GET
            ├─ Inventory GET
            └─ Delivery GET

1 client request → 4 upstream requests
~~~

At 300 requests/second to the aggregator, with each request calling all four upstreams, the **average total outbound call volume** is roughly:

~~~text
300 × 4 = 1,200 upstream calls/s
~~~

Each upstream receives about 300 calls/s without caching or batching. That number can climb further due to retries, dynamic fan-out, event lookups, or cache misses.

### Fan-Out Becomes Dangerous Inside Loops

~~~text
GET /customer-dashboards/{customerId}
→ Fetch 100 orders
→ For each order, call Payment + Delivery

1 + 100 × 2 = 201 upstream calls for one request
~~~

This is the **N+1 request problem**. Even though the client sees one endpoint, the backend generates hundreds of calls and pushes heavy load onto Payments/Delivery.

**Do not use "fewer client requests" as the sole metric; measure total requests, wait times, payload sizes, and resource usage across the entire chain.**

## 7. Sequential Latency: The Sum of Hops Can Exceed the Deadline

If the aggregator calls sequentially:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Aggregator
    participant O as Orders
    participant P as Payments
    participant I as Inventory
    participant D as Delivery
    C->>A: GET summary
    A->>O: GET order
    O-->>A: 40 ms
    A->>P: GET payment
    P-->>A: 120 ms
    A->>I: GET reservation
    I-->>A: 90 ms
    A->>D: GET ETA
    D-->>A: 160 ms
    A-->>C: JSON response
~~~

Counting upstream hops alone, sequential time is roughly:

~~~text
T_upstreams ≈ 40 + 120 + 90 + 160 = 410 ms
T_client = T_gateway + T_aggregator + T_upstreams + T_network/serialize
~~~

This is illustrative, not a live benchmark. Actual latency includes pool acquisition, DNS/TLS when needed, network transit, deserialization, and shifts under queueing.

### Do Not Sum Individual Service p99s and Call It the Chain's p99

Quantiles of a sum of random variables **do not equal the sum of quantiles** in general; dependence/correlation between hops heavily influences the result. To know real p95/p99, measure from the client with realistic data, concurrency, and retries. Summing averages also cannot substitute for tail-latency verification.

## 8. Parallel Calls: Shrinking the Critical Path Without Eliminating Tail Latency

If Payment, Inventory, and Delivery are independent after fetching `orderId`, they can run in parallel:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as Aggregator
    participant O as Orders
    participant P as Payments
    participant I as Inventory
    participant D as Delivery
    C->>A: GET summary
    A->>O: GET order
    O-->>A: Order + IDs
    par Independent requests
        A->>P: GET payment
        P-->>A: Payment
    and
        A->>I: GET reservation
        I-->>A: Inventory
    and
        A->>D: GET delivery
        D-->>A: Delivery
    end
    A-->>C: Compose and return
~~~

If upstreams take 120, 90, and 160 ms respectively, the parallel phase approximates the **slowest leg** plus overhead:

~~~text
T_parallel ≈ max(120, 90, 160) + overhead
           ≈ 160 ms + overhead
~~~

However:

- The slowest leg dictates the critical path when waiting for all results.
- High concurrency can increase queueing downstream.
- 100 concurrent aggregate requests generate 300 nearly simultaneous child requests.
- A single hanging upstream can drag the entire response to timeout.
- Not every call is independent: you might need the order first to obtain payment IDs.
- Reading multiple systems concurrently does not yield a **shared transactional snapshot**.

**Parallelize when dependencies allow, with concurrency limits and a plan for timeouts/partial failures.**

## 9. Availability of a Dependency Chain

Suppose an endpoint succeeds only when **all four** services succeed. As a rough screening calculation, assuming **independence** and a 99.9% within-deadline success probability for each service in the same window:

~~~text
P(all succeed) = 0.999^4 ≈ 0.996006
               ≈ 99.6006%
~~~

This is an **illustrative model**, not a universal formula for real systems. Watch the underlying assumptions:

- Probability must represent **request success within the defined deadline**, not merely status-page uptime.
- Services can suffer **correlated failures** due to shared DBs, regions, networks, DNS, identity providers, or deployments.
- Retries/caching/fallbacks alter outcome probabilities.
- A request may call only a subset of upstreams based on data.
- Slow performance and timeouts can cause failures even while an upstream reports "available."

If all dependencies share one network zone, an outage can fail **multiple services simultaneously**; multiplying independent probabilities no longer applies.

### Design Lesson

**The more mandatory dependencies sit on the critical path, the harder it is to achieve a high SLO**, unless you isolate failures, cache, support minimal/degraded results, or adjust the contract.

## 10. Classify Mandatory Fields vs. Supplemental Fields First

An endpoint `GET /order-summaries/{id}` may include:

| Component | Role | If source fails |
| --- | --- | --- |
| `orderId`, `orderStatus` | Core, from Orders | Cannot identify order; never return a fake summary |
| `payment.state` | Essential if goal is payment decisions | Fail or return explicit unconfirmed state, depending on use case |
| `inventory.state` | Critical for shipping confirmation | May require failing closed when making decisions |
| `delivery.eta` | Supplemental for display | May return unavailable or labeled stale cache |
| `loyalty.points` | Non-essential supplement | Can be omitted or shown as "unavailable" |
| `audit.lastCheckedAt` | Quality metadata | Should reflect when data was actually gathered |

### Do Not Apply One Partial-Success Policy to Every Field

For a customer support screen, a missing ETA might not block viewing order info. For approving shipment or issuing a refund, unverified inventory/payment state may **mandate halting**. This is a business decision; schemas do not determine it automatically.

Good design documents **per-field or per-group quality of service**, rather than assuming "API returns 200 so everything is accurate."

## 11. Designing the Contract When a Downstream Service Fails

Suppose Orders, Payments, and Inventory succeed, while Delivery times out. There are at least three options:

**Option A — all-or-nothing.** The entire endpoint fails because the contract promises all components completely. The client receives an error with a general cause and request ID, not a misleadingly complete-looking representation.

**Option B — explicit partial success.** The client receives order/payment/inventory alongside an unavailable status for Delivery. The contract must define the missing section as **unknown**, not "no delivery exists."

**Option C — controlled fallback.** The API serves a cached ETA with `staleAt`/`observedAt` if policy allows. The client sees stale data along with its quality level.

### Decision Matrix

| Use case | Payment fails | ETA fails | Suggested policy |
| --- | --- | --- | --- |
| Read-only dashboard | Show labeled "unknown" if safe | Can omit or serve stale | Partial response |
| Refund | Never conclude unpaid | Does not affect main decision | Fail closed on payment state |
| Fulfillment | Must verify stock/payment conditions | Can wait or degrade per operation | Evaluate business invariants |
| Reconciliation report | Cannot exclude from totals as zero | Can record a gap | Job/snapshot/reconciliation |
| Public info page | May omit payment details | Optional ETA | Minimize sensitive fields |

No single status code substitutes for deciding **what missing data means**.

## 12. Representing Partial Data Without Misleading Clients

An aggregated response can give each `section` its own status:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "completeness": "partial",
  "sections": {
    "payment": {
      "availability": "available",
      "data": {"state": "paid"},
      "observedAt": "2026-11-27T10:00:00Z"
    },
    "inventory": {
      "availability": "available",
      "data": {"state": "reserved"},
      "observedAt": "2026-11-27T10:00:01Z"
    },
    "delivery": {
      "availability": "unavailable",
      "data": null,
      "reasonCode": "UPSTREAM_TIMEOUT"
    }
  },
  "requestId": "req_aggr_820"
}
~~~

This is an **intentionally designed illustrative contract**, not a universal standard format for all APIs.

Pros of the envelope:

- Clients distinguish `unavailable` from "no resource exists."
- Partial display works without miscalculating totals.
- Provides a home for `observedAt` and stable `reasonCode`.
- Easy to test, log, and monitor partial-response rates.

Cons:

- More complex representation than a flat object.
- SDKs/consumers must handle extra state checks.
- Can leak upstream health models into the public contract.
- Without strict rules, clients might still ignore `completeness` and misinterpret data.

### Do Not Treat `null` as a Sufficient Answer

`delivery: null` could mean "not yet shipped," "no delivery applicable," or "could not read." Explicitly model **absence/null/unknown/not-applicable**; otherwise, aggregation accidentally erases business distinctions.

## 13. Choosing HTTP Status Codes When Aggregation Only Partially Succeeds

Some guiding principles:

- **`200 OK` with a body explicitly marked partial** makes sense when the endpoint's contract is a "best-effort overview" and the core portion remains valuable.
- **`502 Bad Gateway`** is typically appropriate when the API acts as a gateway/proxy and receives an invalid response from upstream, per HTTP semantics.
- **`503 Service Unavailable`** fits when the aggregating service is temporarily unable to serve the request.
- **`504 Gateway Timeout`** fits when a component acting as a gateway/proxy fails to receive a timely upstream response.
- **`404 Not Found`** applies if the aggregated resource truly does not exist or is hidden at the core source per policy.
- **`403 Forbidden`** applies when the caller lacks permission; never mask it as "partial" if doing so leaks unauthorized data.
- **`429 Too Many Requests`** applies when API rate limits are exceeded per policy.
- **`202 Accepted`** applies when a request is accepted for asynchronous processing—**never** as a way to say a GET assembled half its data.

### Do Not Default to `206 Partial Content` for Aggregation Errors

`206 Partial Content` belongs to HTTP **range requests**, returning partial representations matching `Range` and `Content-Range` headers. It is **not** a generic status code for "Payments timed out while Orders succeeded."

`207 Multi-Status` originates from WebDAV with specific semantics; avoid using it casually just to bundle multiple HTTP upstream results. If a contract relies on `207`, document it thoroughly and verify client/tooling support.

### Do Not Mirror Every Upstream Error Code Verbatim

Payments returning `404` because an internal payment record has not been created yet does not mean the **order summary** does not exist. The aggregated API must **translate errors according to public resource semantics**. An error map should define which causes are valid data-not-found vs. dependency failures.

## 14. Resource Not Found Differs from Source Unavailable

For example, Payments returns:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://payments.internal/problems/not-found","status":404}
~~~

Possible interpretations:

1. The order never had a payment → `payment.availability="not_applicable"` or appropriate business state.
2. The payment record is being created asynchronously → `payment.availability="pending"`.
3. The aggregator used the wrong payment ID → mapping/integration bug, not "customer unpaid."
4. The caller/internal identity lacks permission to read the payment so the source masked it with `404` → authorization issue, never turn into "unpaid."
5. Payment service is down and a proxy wrongly returned `404` → fix operations/upstream contract.

**Never treat a single upstream status as business truth.** Cross-check the core source, permissions, correlation IDs, and workflow state before deciding the output.

### Client-Facing Error Body

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 5
X-Request-Id: req_aggr_820

{
  "type": "https://api.example.com/problems/summary-temporarily-unavailable",
  "title": "Unable to build order summary at this time",
  "status": 503,
  "code": "SUMMARY_UNAVAILABLE",
  "requestId": "req_aggr_820"
}
~~~

`code` and `requestId` are **application extensions** within Problem Details. Never expose internal URLs, access tokens, or Payments/Inventory stack traces to external callers.

## 15. Same Response Does Not Mean Same Point in Time

Aggregation executes multiple parallel GETs:

~~~text
10:00:00.050 Orders: status=confirmed, version=7
10:00:00.120 Payments: state=paid, version=12
10:00:00.180 Inventory: state=reserved, version=6
10:00:00.230 Delivery: state=in_transit, version=3
~~~

Sources can mutate **while the aggregator is reading**. A single response can combine states that **never coexisted at any single instant**.

For example, Orders transitions to `cancelled` right after the aggregator reads it; Payments records a refund just before the aggregator calls it; Inventory releases the reservation at yet another moment. The combined response could look like:

~~~json
{
  "orderStatus": "confirmed",
  "payment": {"state": "refunded"},
  "inventory": {"state": "released"}
}
~~~

It looks contradictory, yet may simply reflect **multiple snapshots from different instants**, or a workflow bug worth investigating.

### Consistency Levels to Distinguish

- **Best-effort current reads:** data fetched near-current without a global snapshot.
- **Per-source consistency:** each source guarantees its own representation via its ETag/version.
- **Bounded staleness:** data may lag up to a published limit.
- **Watermarked read model:** projection computed up to a defined event/sequence watermark.
- **Globally consistent snapshot:** exists only if the architecture genuinely supports multi-source snapshot/transaction protocols; never infer it from parallel calls.

**The contract must state the real guarantee level.** A single JSON object does not create atomicity across multiple systems.

## 16. Authoritative Sources and Disagreement Resolution Rules

One field may appear in multiple places. For instance, `paymentStatus` shows up in an Orders cache, the Payments source, and an Analytics projection. Specify clearly:

| Field | Authoritative source | Allowed copies/lag |
| --- | --- | --- |
| Order lifecycle | Orders | Search index/ERP may lag |
| Payment ledger state | Payments/Ledger | Orders only stores a reference summary |
| Inventory reservation | Inventory | Orders may store reservation ID |
| Delivery tracking | Delivery/Carrier adapter | Dashboard cache for display |
| Partner-visible entitlement | Authorization policy | Never trust caller-supplied headers |

### Do Not Pick Whichever Source "Responds First" as Truth

If Payments takes 250 ms while the Orders cache responds in 20 ms, using the Orders cache to return `paid` is safe only when **the contract allows that freshness**. When approving a refund, ledger state may need direct verification from the authoritative source.

### Reconciliation Differs from HTTP Error Parsing

A Payments `503` response does not prove a payment is `failed`. It only means **status could not be fetched from the source**, so business state must be unknown/pending verification per policy—never auto-converted to a business failure.

## 17. Designing Identifiers and Relational Joins

Aggregators often join by ID:

~~~text
Order ord_517
  paymentIntentId = payint_41
  reservationId   = res_83
  deliveryId      = del_29
~~~

Not every system uses `orderId` as a direct lookup key. Agree on:

- Is the relationship one-to-one or one-to-many between order and payments?
- Can one order have multiple refunds?
- Can one order split into multiple shipments?
- Can one reservation span multiple line items?
- Are identifiers globally unique or tenant-scoped?
- Does a null ID mean not yet created, not applicable, or missing data?
- When a source record is deleted, how must the aggregator represent it?
- Which internal IDs must stay private?

### One-to-Many Relationships

An order may have two captures and one refund. If the aggregator blindly picks `payments[0]` in arbitrary response order and concludes "paid," that is a business bug.

A clearer schema:

~~~json
{
  "orderId": "ord_517",
  "paymentSummary": {
    "capturedAmountMinor": 350000,
    "refundedAmountMinor": 100000,
    "currency": "VND",
    "asOf": "2026-11-27T10:00:00Z"
  }
}
~~~

These numbers are illustrative. Rules for net amounts, currencies, partial refunds, and settled states must be defined by Payments/Ledger; never sum event lines across mismatched scopes or units.

## 18. Aggregated APIs Should Not Become Network Database Joins

A problematic design pattern:

~~~text
GET /customer-dashboards/{id}
  → GET 50 orders
  → for each order:
      GET customer
      GET payment
      GET delivery
      GET inventory
  → merge into 50 rows
~~~

With four calls per order, the second step alone fires roughly 200 upstream requests. Looping over the network instead of local joins causes:

- High tail latency and connection pool exhaustion.
- Cache misses and retries amplifying load.
- Lack of snapshot consistency across the 50 orders.
- Difficulty mapping partial failures per row.
- Inflated log/trace/billing volumes.
- Cascading failure risk when Payments slows down.

### Options to Reduce Call Volume

- **Bulk endpoints:** `POST /internal/payments/batch-lookup` if the provider supports it with clear semantics.
- **Collection queries:** fetch payments for a bounded set of order IDs.
- **Dataloader-style batching:** coalesce lookups per request and scope.
- **Read models/projections:** pre-build summaries from domain events.
- **Client selection:** request only the sections actually displayed.
- **Pagination:** never return 10,000 orders in one response.

Do not invent a batch GET with a request body unless your infrastructure explicitly supports it; using POST for query operations under a clear contract is fine, provided cache and idempotency semantics are addressed.

## 19. Caching Reduces Dependencies but Requires Explicit Semantics

One way to shrink fan-out is caching selected sections:

~~~text
GET order → fresh from Orders
GET payment → fresh from Payments
GET delivery ETA → cache 30 seconds
GET loyalty points → cache 5 minutes
~~~

Caching improves latency and cuts load, yet raises questions:

- Does the cache key include tenant, principal/entitlements, locale, API version, and relevant query params?
- Does the TTL match field sensitivity?
- Is there invalidation when critical states change?
- May stale data ever drive financial decisions?
- Does shared caching preserve field-level authorization?
- Can cache stampedes crash upstreams when entries expire together?
- Do responses set `Cache-Control`, `Vary`, and ETags matching the representation?
- Can `stale-while-revalidate` be served per published policy?

### Warning About Cached `null`

If Payments fails during a cache miss, never store `payment.state=null` for long as a business conclusion. Distinguish **negative caching for genuinely non-existent resources** from **failures reaching the source**; TTLs and invalidation differ.

### Cache Security

If `org_a` and `org_b` collide on an internal `orderId` or cache keys omit tenant scope, responses can leak data across organizations. A cache is an **authorized data boundary**, not merely a performance optimization.

## 20. Aggregating Large Datasets: Pagination and Payload Limits

An endpoint returning a dashboard of 1,000 orders, each with payment transactions and tracking events, can produce huge responses.

A suitable contract:

~~~http
GET /v1/customer-order-overviews/cus_104?limit=50&cursor=opaque_1 HTTP/1.1
Accept: application/json
~~~

~~~json
{
  "data": [
    {
      "orderId": "ord_517",
      "status": "confirmed",
      "paymentSummary": {"state": "paid"},
      "deliverySummary": {"state": "in_transit"}
    }
  ],
  "nextCursor": "opaque_2",
  "hasMore": true
}
~~~

### Multiple Sources with Different Pagination Models

If Orders uses cursors while Delivery uses offsets and Payments has multiple transactions, the aggregator cannot simply "fetch page 1 everywhere and zip by index" while guaranteeing correctness. You need **source-of-truth ordering**, join keys, snapshot markers, or a read model.

Decisions to publish:

- Which source defines the driving collection (e.g., Orders)?
- What are the default sort/filter and tie-breaker?
- Is the opaque cursor bound to tenant, filter, sort, and version?
- When data mutates between pages, can items repeat or drop?
- When one section of a row fails, does the whole page fail or only that row turn partial?
- Maximum limits on page size, nested expansions, timeouts, and cost.
- If cross-page completeness and consistency are required, is there a snapshot/export job?

**Collection aggregation is typically harder than single-resource aggregation**, because fan-out scales with row count alongside page-boundary consistency issues.

## 21. Authentication at the Aggregator Is Not Enough for Data Authorization

Clients call the aggregator with one credential:

~~~http
GET /v1/order-summaries/ord_517 HTTP/1.1
Authorization: Bearer <client-access-token>
~~~

Yet the aggregator may use **service-to-service credentials** to call Payments, Inventory, and Delivery, holding broader read privileges than the client. This creates a **confused deputy** risk: a privileged component fetches data on a caller's behalf without verifying whether the caller is actually authorized to view that data.

A control chain:

1. Gateway/aggregator validates token issuer, audience, expiration, and binding if applicable.
2. Determine principal, tenant, and permission scopes from a **trusted context**.
3. Verify the caller is authorized to view order `ord_517` itself.
4. For each sensitive section, verify **field/object-level authorization**.
5. Backend calls upstreams with service identity and passes claims/delegation per policy.
6. Never return everything the service token can read to the client.
7. Apply output filtering/redaction and scope caches by principal/scope.
8. Audit who requested data, which sections were granted, and denial reasons at an appropriate level.

### Never Trust Client-Supplied Tenant IDs as Proof of Authority

~~~http
GET /v1/order-summaries/ord_517 HTTP/1.1
X-Tenant-Id: org_b
Authorization: Bearer <token-of-org_a>
~~~

If the aggregator trusts `X-Tenant-Id: org_b` and calls Payments with a broad service token, `org_a` can view `org_b`'s data. Tenants must come from the **verified token/authorization context**, never an arbitrary header.

### Do Not Blindly Forward Bearer Tokens

Forwarding client tokens directly upstream can mismatch audience/scope or leak tokens in logs; use delegation/token exchange or trusted propagation per your IAM architecture. Even when using service tokens, **preserve the original principal's permissions** when deciding what data to return.

## 22. Permission Errors on One Section Are Not Just "Slow Service"

Suppose a caller can view the order but not payment information. The aggregated API must decide upfront:

- **Omit** the payment section per projection/permission contract.
- **Mark as restricted** if disclosing the section's existence is allowed.
- **Reject the entire request** if the endpoint's purpose requires payment access.
- **Expose separate endpoints/projections** for different permission tiers, if suitable.

Never return `payment.availability="unavailable"` with `reasonCode="UPSTREAM_TIMEOUT"` when the real cause is denied permission; that misleads operations and triggers pointless client retries.

Conversely, overly detailed errors like "Payment pay_881 belongs to tenant org_b" leak metadata. **What is disclosed about authorization failures also requires review.**

### Cross-Tenant Authorization Test Cases

| Principal | Order | Payment | Expected |
| --- | --- | --- | --- |
| Reader org_a | Order org_a | Payment org_a, granted | Sees appropriate projection |
| Reader org_a | Order org_b | Payment org_b | Denied/hidden without leaking data |
| Reader org_a without payment scope | Order org_a | Payment org_a | Unauthorized fields omitted |
| Admin org_a | Order org_b | Payment org_b | Never crosses tenants just for being org_a admin |

Every test must verify **no sensitive data leaks in bodies, headers, caches, or logs**, not just the HTTP status.

## 23. Overall Request Deadlines Must Be Budgeted Across the Dependency Path

Suppose a client sets a 1,000 ms deadline for a summary call. If the aggregator spends 900 ms waiting on Orders and then gives Payments another 900 ms timeout, total latency far exceeds the client's budget.

One strategy:

~~~text
Client deadline: 1000 ms
Gateway/network budget: 100 ms
Aggregator processing + serialization: 100 ms
Remaining upstream time budget: 800 ms

Orders: max 200 ms
Payment/Inventory/Delivery: run in parallel within remaining budget
Return/cancel before client deadline
~~~

These numbers are **illustrative only**. Appropriate deadlines depend on network conditions, error rates, latency distributions, and contract SLOs.

### Propagate Deadlines Instead of Resetting Them Arbitrarily

An SDK or service can propagate remaining deadlines through the request context. At each step:

~~~text
remaining = min(local_cap, parent_deadline - now)
if remaining <= 0:
    stop starting new work
~~~

This is **pseudocode**, not a standard library API. When the client cancels a request, the aggregator should cancel unnecessary upstream calls if the protocol/driver supports it; avoid letting wasted work tie up connection pools.

### Account for Pool Wait and Queueing Time

A 300 ms upstream timeout is frequently misunderstood when an HTTP client spends 500 ms waiting for a connection pool before starting the 300 ms read timeout. Measure and bound **connection acquisition, connect, TLS, read, and total call duration** per your HTTP client library.

## 24. Retries Can Multiply Fan-Out and Cause Cascading Failures

Suppose the client retries the aggregation endpoint 3 times. Each aggregation request calls 4 upstreams. The aggregator itself retries each upstream up to 2 times:

~~~text
One logical client request
→ up to 3 aggregate attempts
→ 4 upstreams per attempt
→ up to 2 upstream attempts per source

3 × 4 × 2 = 24 outbound attempts
~~~

This is a **rough upper bound for a simplified model**, not every request creates 24 calls. Yet it illustrates **retry amplification**.

If an upstream is already overloaded, immediate retries worsen the outage.

### Designing a Retry Budget

- Retry only errors likely to be transient per contract.
- Use backoff with jitter and caps.
- Honor `Retry-After` when valid, without extending past the total deadline indefinitely.
- Limit which layers are allowed to retry; avoid independent retries across client, gateway, aggregator, and SDK simultaneously.
- Enforce retry budgets per request/tenant/upstream.
- Skip retrying a source when data is purely supplemental and fallback suffices.
- For write operations, retry only with safe idempotency/reconciliation.
- Track metrics for retry attempts and request amplification.

### Hedged Requests Also Have a Cost

Sending a duplicate request to another replica to reduce tail latency can help read-only/idempotent calls when infrastructure and providers permit. However, hedging **multiplies load**, risking slowing down both replicas, and is unsafe for non-idempotent writes. Do not enable it by default for every upstream.

## 25. Circuit Breaker, Bulkhead, and Fallback: Three Distinct Mechanisms

| Mechanism | Goal | Example |
| --- | --- | --- |
| **Circuit breaker** | Stop/reduce calls to a failing dependency per policy, probing recovery carefully | Payments keeps timing out; fail fast temporarily |
| **Bulkhead** | Isolate resources so one dependency's load/failure cannot exhaust all capacity | Separate pool and max concurrency for Delivery |
| **Fallback** | Return a **business-permitted** alternative value/representation | Cached ETA with timestamp and stale label |
| **Timeout/deadline** | Prevent unbounded waiting | Each call uses only remaining budget |
| **Load shedding** | Reject excess load before total system collapse | Return `503`/`429` per policy |

### Circuit Breakers Do Not Turn Errors into Valid Data

When the Payments circuit opens, never default to `payment.state="unpaid"`. That is a false inference. Return `unavailable` if the contract permits, or fail the whole endpoint if payment state is mandatory.

### Bulkheads Prevent Cascading Failures

If Delivery starts taking 3 seconds and the aggregator shares 100 worker threads across everything, concurrent requests can tie up all threads, slowing down **Orders-only** flows too. Capping concurrent Delivery calls and isolating pools keeps core use cases running.

### Circuit Thresholds Must Be Measured

There is no universal threshold like "always open for 30 seconds after 5 errors." Tune observation windows, minimum request volume, probe capacity, and open durations to match load and SLOs. A misconfigured circuit breaker can block an already-recovered dependency for too long.

## 26. Backpressure and Quotas at the Aggregated API

With fan-out, inbound rate limits should reflect **downstream cost**, not just raw HTTP request counts from clients.

Consider endpoints:

~~~text
GET /order-summaries/{id}             → low cost, 4 upstream calls
GET /customer-overviews?limit=100     → high cost, potentially 100+ lookups
POST /rebuild-customer-view           → resource-heavy job
~~~

If all three share a flat quota of 1,000 requests/minute, a partner can saturate capacity using heavy operations without tripping the request count limit.

### Guardrails to Consider

- Page size and nested expansion limits.
- Concurrency limits per tenant, operation, and upstream.
- Cost units for large queries where appropriate.
- Queues/bulkheads with bounded waiting.
- Separate quotas for live reads vs. backfills/rebuilds.
- Caching/batching to cut average cost.
- Return `429` or `503` with appropriate retry guidance rather than exhausting resources.

**Cost limits must be measured and tested**, not merely written down as wishful numbers in OpenAPI.

## 27. Backend for Frontend and GraphQL: Client-Driven Options

### BFF

A mobile BFF can return a lean payload:

~~~json
{
  "orderId": "ord_517",
  "headline": "In transit",
  "eta": "2026-12-02T10:00:00Z"
}
~~~

Whereas a partner ERP needs:

~~~json
{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "payment": {"state": "paid"},
  "inventory": {"state": "reserved"},
  "delivery": {"state": "in_transit"}
}
~~~

Splitting BFFs reduces overfetching and keeps client-specific logic out of a universal aggregator. However, multiple BFFs risk duplicating mapping/auth policies if poorly structured.

### GraphQL

A query can select specific fields:

~~~graphql
query {
  order(id: "ord_517") {
    id
    status
    payment { state }
    delivery { eta }
  }
}
~~~

GraphQL lets clients pick shapes, yet **does not automatically solve N+1, latency, authorization, cost limits, or consistency**. Unbatched resolvers calling per-record sources can trigger worse fan-out than a purpose-built REST endpoint. You still need dataloaders/batching, field-level auth, query complexity limits, and deadline controls.

### No Free Lunch

REST aggregation, BFFs, and GraphQL are all ways of placing client-facing boundaries; choose based on **query patterns, security, caching, SDKs, operations, and domain ownership**, not tech trends.

## 28. Materialized Read Models: Moving Fan-Out Off the Critical Path

Instead of having GET call four services live, a projection worker can consume events to build `OrderSummaryReadModel`:

~~~mermaid
flowchart LR
    O["Orders Events"] --> Q["Event Stream"]
    P["Payments Events"] --> Q
    I["Inventory Events"] --> Q
    D["Delivery Events"] --> Q
    Q --> W["Projection Worker"]
    W --> M[("Order Summary Read DB")]
    C["Client"] --> A["Summary API"]
    A --> M
~~~

### Benefits

- Read paths typically query a single datastore.
- Tail latency depends far less on live upstream health at request time.
- Easier to optimize queries/pagination/indexes for dashboards.
- Batching and precomputation cut costs for read-heavy clients.

### Costs

- **Eventual consistency:** projections can lag behind sources.
- **Event loss/replay:** requires outboxes, checkpoints, dedup, and recovery.
- **Ordering:** requires resource versions/sequences and reconciliation.
- **Schema evolution:** event types/fields can change.
- **Backfills:** rebuilding projections from snapshots/change feeds.
- **Authorization:** projections combine multi-domain, multi-tenant data and need strict access control.
- **Storage/operations:** adds another datastore and pipeline to maintain.

### Watermarks and Freshness

When an endpoint reads from a projection, expose `asOf` or `sourceWatermarks` where feasible so clients understand update currency. Never claim "real-time" if the read model lags.

## 29. When an Aggregated Endpoint Writes Data: Do Not Mistake It for a Distributed Transaction

A "Confirm Order" request might trigger:

~~~text
1. Orders transitions pending → confirming
2. Inventory reserves stock
3. Payments captures funds
4. Delivery creates shipment
5. Orders transitions to confirmed
~~~

If step 3 succeeds and step 4 fails, you cannot simply return `500` and assume the entire transaction rolled back. Individual systems may have committed independently.

### Requires Explicit Workflow/Orchestration

- State machine/job ID tracking progress.
- Idempotency key for the same intent.
- Durable outbox/event delivery.
- Per-step retries with explicit budgets and error classifications.
- Feasible compensations (release reservation, refund) **which do not mean absolute undo**.
- Reconciliation to detect cross-service state drift.
- Separating HTTP acknowledgment from business completion.

An API can return:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-confirmation-jobs/job_781
Content-Type: application/json

{
  "jobId": "job_781",
  "status": "queued"
}
~~~

`202` only acknowledges the job; the client tracks the terminal outcome. If the contract promises synchronous execution, ensure enough guarantees to report success without creating ambiguous outcomes. **Read aggregation and write orchestration have vastly different risk profiles** and must not share naive error handling.

## 30. OpenAPI Excerpt for an Aggregated API with Partial Metadata

An abbreviated OpenAPI 3.1 specification:

~~~yaml
openapi: 3.1.0
info:
  title: Order Summary Integration API
  version: 1.0.0
servers:
  - url: https://api.example.com

components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    SectionPayment:
      type: object
      required: [availability]
      properties:
        availability:
          type: string
          enum: [available, unavailable, restricted, not_applicable]
        data:
          oneOf:
            - type: object
              required: [state]
              properties:
                state:
                  type: string
            - type: "null"
        observedAt:
          type: string
          format: date-time
        reasonCode:
          type: string
    OrderSummary:
      type: object
      required: [orderId, orderStatus, completeness, payment]
      properties:
        orderId:
          type: string
        orderStatus:
          type: string
        completeness:
          type: string
          enum: [complete, partial]
        payment:
          $ref: '#/components/schemas/SectionPayment'
        requestId:
          type: string

paths:
  /v1/order-summaries/{orderId}:
    get:
      operationId: getOrderSummary
      summary: Read aggregated order summary
      description: >
        Data is aggregated from multiple sources.
        A 200 response may be partial if the core order remains valid.
        The availability field must be checked before reading data.
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Complete or partial summary per contract
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderSummary'
        '401':
          description: Missing valid credentials
        '403':
          description: Insufficient permissions
        '404':
          description: Order missing or not disclosed
        '429':
          description: Rate limit exceeded
        '502':
          description: Upstream communication error
        '503':
          description: Temporarily unavailable
        '504':
          description: Upstream timeout via gateway
~~~

This excerpt is **illustrative only**, omitting remaining sections, field-level auth, Problem Details, scopes, caching/ETag, retry policies, freshness SLAs, and error response schemas. Each provider must keep specs synchronized with runtime behavior and complete contract tests.

### OpenAPI Alone Does Not Guarantee "Accurate Partial Data"

A schema can verify that `availability` is a valid enum value, but it cannot verify that `payment.data` reflects an actually processed payment or that `observedAt` honors promised freshness. Business, source-integration, and observability tests are required.

## 31. Observability: Inspect Every Branch of the Fan-Out

An aggregated request can return `200` even when one section failed to load. Measuring only the **HTTP success rate of the aggregated endpoint** hides upstream failures and response degradation.

### Multi-Hop Tracing

~~~mermaid
flowchart TD
    A["Trace: GET summary req_aggr_820"] --> B["Span: authenticate / authorize"]
    A --> C["Span: GET Orders 35 ms"]
    A --> D["Span: GET Payments 140 ms"]
    A --> E["Span: GET Inventory 55 ms"]
    A --> F["Span: GET Delivery 300 ms timeout"]
    A --> G["Span: compose partial body"]
~~~

A useful trace lets you determine:

- Which branches ran, and how many times?
- Connection pool wait, network transit, and upstream processing time per branch?
- Any retries, hedging, open circuits, or cache hits?
- Was an error an upstream HTTP error, transport exception, or business state?
- Which version/timestamp did the final data belong to?
- Did the caller receive a complete, partial, or error response?
- Which authorization state hid a section?

### Two-Tier Metrics

| Metric | Meaning |
| --- | --- |
| `aggregate_requests_total` | Total inbound requests to endpoint |
| `aggregate_success_full_ratio` | Ratio of complete responses |
| `aggregate_partial_ratio` | Ratio of responses missing some sections |
| `aggregate_failed_ratio` | Endpoint failure ratio |
| `aggregate_latency_p95/p99` | Latency from aggregator/client perspective |
| `fanout_calls_per_request` | Outbound calls per request |
| `upstream_latency_by_dependency` | Latency broken down by upstream |
| `upstream_timeout_rate` | Timeout and retry rates |
| `retry_amplification_ratio` | Outbound attempts / logical source calls |
| `circuit_open_time` | Duration dependency was tripped by circuit breaker |
| `bulkhead_rejections` | Calls rejected by concurrency caps |
| `cache_hit_ratio/stale_ratio` | Cache utilization and stale-data serving rates |
| `source_freshness_lag` | Age of data relative to authoritative source |
| `authorization_denials` | Denials by policy and operation type |

**A high `200` rate alongside rising `partial_ratio` is still a quality degradation** if users expect complete responses.

### Logs Must Restrict Sensitive Data

Do not log full JSON payloads from Payments, tokens, signed URLs, card numbers, or PII. Trace IDs, route templates, logical upstream names, and categorized error codes are usually enough for diagnosis. Avoid putting `orderId` or email addresses into metric labels due to high cardinality and privacy risks.

## 32. Aggregated Endpoint SLOs Cannot Simply Copy Upstream SLOs

An SLO might look like:

~~~text
GET /v1/order-summaries/{id}
- 99.5% of requests have core order and contract-compliant response
- p95 latency <= 450 ms at target load
- 99% of requests show complete sections when sources are healthy
- PII/tenant isolation: zero unauthorized access tolerated
~~~

All numbers above are **target examples**, not universal benchmarks. Real SLO design requires knowing the use case and load distribution.

### Define Denominators and Measurement Conditions

- Count only valid authenticated requests or also `401`?
- Does `404` for a non-existent order count as correct API behavior?
- Does `200 partial` count as success for the availability SLI?
- Do we distinguish partial due to missing permissions vs. partial due to timeout?
- Is latency measured at the client, gateway, or service?
- Are test traffic and health checks excluded?
- Does timing start at request arrival or connection pool acquisition?
- Is the deadline set by the client or enforced by the server?
- Are there separate SLIs for freshness/section availability?

An SLO stating only "API uptime 99.9%" fails to express the quality of a response assembled from multiple sources.

### Capacity Models Must Account for Burst Load

Example:

~~~text
Q = 200 requests/s
Average fan-out F = 4
Outbound calls/s ≈ Q × F = 800

If retry rate adds an average of 1.2 attempts/call:
Outbound attempts/s ≈ 800 × 1.2 = 960
~~~

This model assumes no caching, no batching, and equal cost per call. In practice, measure the **distribution of F, upstream mix, peak concurrency, cache misses, and retries**, not just averages.

## 33. Multi-Source Failure Test Matrix

An aggregated endpoint needs unit, integration, contract, and E2E/fault tests targeting **distinct goals**.

| Scenario | Required Evidence |
| --- | --- |
| Orders succeeds, all optional sources succeed | `completeness=complete`, valid schema |
| Orders 404 due to permissions/business state | Accurate public status, no calls leaking other sources |
| Orders times out | Fails per policy, no fabricated summary |
| Payments 503 (mandatory field) | Never interpreted as unpaid; accurate error/fallback |
| Delivery timeout (supplemental field) | Partial with accurate `reasonCode` |
| Delivery cache stale | Data age/`observedAt` accurate, staleness not hidden |
| Payment 404 when no record yet | Accurate business state, not baselessly defaulted to unpaid |
| Upstream returns schema-invalid JSON body | Classified as bad upstream response |
| An upstream returns `401/403` | No bad credential forwarding or metadata leak |
| Caller org_a requests order org_b | Zero cross-tenant leakage |
| Aggregator service token has broad permissions | Field-level auth still blocks unauthorized caller |
| One-to-many payments/refunds | Does not pick an arbitrary record |
| 100 rows triggering N+1 | Fan-out bounded/batched, p99 within budget |
| Upstream slower than deadline | Cancels/fails fast, does not hold pool indefinitely |
| Upstream 429 with Retry-After | Retry budget/backoff respected |
| Both client and aggregator retry | Does not amplify beyond cap |
| Circuit opens/closes | Fails fast and recovers controllably |
| Cache key missing tenant | Caught by tests before release |
| Event read model lags | Response states freshness, reconciliation exists |
| Schema adds optional field | Older SDKs/consumers keep working |
| Client cancels request | Does not leave outbound work running indefinitely |
| One upstream saturates pool | Bulkhead keeps other routes operational |
| Gateway returns 504 | SDK does not infer wrong business state |

### Unit vs. Integration vs. Contract vs. E2E

- **Unit:** data mapping, status classification, deadline slicing, fallback decisions, authorization policy logic.
- **Integration:** HTTP clients against fake/real test upstreams, timeouts/cancellations, connection pools, tenant cache keys, DB/read models.
- **Contract:** statuses/headers/schemas, `completeness`/`availability` and error semantics as published, older SDKs with new enums/fields.
- **E2E/fault:** full path through gateway–aggregator–sources with test resources, delaying one upstream and verifying client + business outcomes.

**Do not run only the four-upstream happy path.** Aggregation's true behavior shows up most clearly when one branch behaves abnormally.

## 34. Aggregated APIs Must Maintain Compatibility Over Time

An aggregator can hide internal service splits/merges, which is a benefit. Yet if the public representation leaks too many internal details, every source service change becomes a breaking change.

### Keep Public Contracts Business-Oriented

Instead of:

~~~json
{
  "paymentServiceV3Response": {"txn_state_code": 7},
  "inventoryCoreResponse": {"res_status": "R"}
}
~~~

use fields with published semantics:

~~~json
{
  "payment": {"state": "paid"},
  "inventory": {"state": "reserved"}
}
~~~

Mappings from internal codes to the aggregated API's domain vocabulary need an **owner**, versions, tests, and clear handling of unknown states.

### Risky Changes

- New enum states introduced upstream.
- Previously non-null fields becoming nullable/absent.
- Changing currency units or timestamp timezones.
- Switching Payment sources with non-equivalent mappings.
- Adding PII or sensitive fields.
- Changing default sections in ways that bloat payloads.
- Switching from live lookup to a read model with different freshness.
- Switching partial policy from all-or-nothing to best-effort.

A schema diff may report non-breaking when only an optional field is added, yet an older SDK can fail on strict deserialization or closed enum switches. Run **provider contract tests + consumer compatibility tests**, not just OpenAPI validation.

## 35. Rollout, Rollback, and Dependency Governance

Aggregation sits between clients and multiple independently deployed services. A change plan must account for:

1. **Contract owner:** who approves public schemas, partial/error policies, and versions.
2. **Source owners:** who owns SLAs, schemas, rate limits, and breaking-change notices for each upstream.
3. **Consumer inventory:** which SDKs/partners depend on the endpoint.
4. **Feature flags:** ability to toggle new sections per tenant/capability.
5. **Canary:** roll out to a small subset of requests first, watching error/latency/partial rates.
6. **Fallback boundaries:** on rollback, whether created data or projections remain compatible.
7. **Operational playbook:** how to handle upstream failures, open circuits, stale caches, and data mismatches.
8. **Deprecation:** when removing old sections, provide migration guides and timelines for consumers.
9. **Capacity agreement:** whether upstreams are aware the aggregator will increase fan-out/traffic.
10. **Data governance:** how long aggregated data from disparate permission domains may be stored/logged.

### A Small Rollout Is Not Fully Safe If Data Is Shared

Even at a 5% traffic canary, a shared read model or cache can store new payloads served to 100% of clients. Feature flags must isolate **cache keys, schema versions, and permissions** so client cohorts do not accidentally receive unsupported representations.

### Rollbacks Do Not Erase Side Effects

If aggregation is read-only, rollbacks are easier than write orchestration. If a new endpoint starts capturing money or reserving stock, rolling back code does not automatically undo transactions; recovery and reconciliation must follow contracts.

## 36. Decision Framework: Live Aggregation, Read Model, or Direct Client Calls?

When proposing a new aggregated endpoint, write a brief **Architecture Decision Record (ADR)** grounded in actual requirements.

### Questions Before Choosing

1. How many clients need the exact same projection?
2. Are source calls sequential/dependent or parallelizable?
3. Which fields are mandatory vs. optional?
4. What are the target p95/p99 latency and availability?
5. How many upstream calls occur per request/page?
6. What level of data freshness and consistency is required?
7. Does the caller have permission for all sections, or does each section have distinct scopes?
8. Is batching/caching viable, and are cache keys tenant-safe?
9. Does it trigger cross-source side effects or only reads?
10. Do consumers need offline access, backfills, exports, or snapshots?
11. Which team owns the SLO and handles incidents when upstreams fail?
12. Are the costs of projection workers, event pipelines, and datastores worth the read-latency gains?

### Preliminary Selection Table

| Dominant Condition | Option to Consider | Trade-off |
| --- | --- | --- |
| One screen regularly needs 3–4 sources at moderate traffic | Live aggregation | Fast to build, coupled to upstream availability/latency |
| Multiple mobile clients with very different payload needs | Client-specific BFFs | Cuts overfetching, adds BFF maintenance overhead |
| Clients need arbitrary nested field selection | GraphQL + batching/cost controls | Flexible, prone to N+1 and complex auth |
| Large, frequent dashboard reads tolerating seconds of lag | Event-driven read model | Fast read path, must manage projection/consistency |
| Millions-of-records export with consistent snapshot | Async export job | Requires job state, retention, downloadable artifacts |
| Multi-system write transactions | Orchestration/saga | Needs idempotency, compensation, reconciliation |
| Simple data, few clients, stable source APIs | Controlled direct client calls | Fewer hops, clients must understand multiple contracts |
| Payment/Inventory must be exact before acting | Authoritative query or dedicated workflow | Potentially slower, preserves correctness |

No row is an absolute mandate. A system may combine a **read model for dashboards**, **live authoritative reads for monetary decisions**, and **async jobs for large reports**.

### Explicitly Document What Is *Not* Guaranteed

For example, the ADR should state: "The dashboard permits Delivery ETA lag up to X minutes, and this aggregated response must never be used to approve refunds." That sentence matters more than drawing another microservice box on a diagram.

## 37. Case Study: Order Overview Page Suffers Cascading Failure

**Context:** An ERP partner calls `GET /v1/order-summaries/{id}`. Initially each request sequentially calls Orders (40 ms), Payments (90 ms), Inventory (70 ms), and Delivery (150 ms) at an average load of 100 req/s.

### Initial Design

~~~mermaid
flowchart LR
    E["ERP 100 req/s"] --> A["Aggregator"]
    A --> O["Orders"]
    A --> P["Payments"]
    A --> I["Inventory"]
    A --> D["Delivery"]
~~~

Baseline numbers:

~~~text
Sequential upstream time: 40 + 90 + 70 + 150 = 350 ms
Fan-out per request: 4
Normal outbound calls: ~400 calls/s
~~~

During a traffic spike, Delivery slows down to around 2 seconds. The aggregator has no per-dependency concurrency limit, sharing a single thread pool for all requests. Clients receive no response within 1 second and retry, while the gateway also applies its own retry policy. Queues grow and connection pools saturate. Even though Orders and Payments are healthy, **both the aggregated endpoint and unrelated endpoints sharing the pool fail**.

### Five Root Causes

1. **Unnecessary mandatory dependency:** Delivery ETA was awaited just like payment status, despite being supplemental data.
2. **Sequential calls:** the slowest leg added directly onto all preceding legs.
3. **Retry amplification:** client, gateway, and aggregator multiplied outbound attempts.
4. **Missing bulkheads:** slow Delivery calls starved threads serving other requests.
5. **Lack of per-section observability:** dashboards only showed spiking `504`s without pinpointing Delivery as the culprit.

### Improved Design

- Orders is a **core dependency**: without a valid order, there is no summary.
- Payment is **mandatory on payment-decision screens**, though it may be masked/marked unknown on read-only dashboards under a dedicated contract.
- Delivery ETA is **optional** for dashboards; short timeout with cached fallback carrying `observedAt`.
- After Orders, call Payments/Inventory/Delivery in parallel within the **total deadline**.
- Enforce max concurrency and an isolated pool for Delivery.
- Remove duplicate retry layers and cap attempt budgets; clients retry only per contract.
- Use `completeness` and section `availability` so clients recognize partial data.
- Instrument fan-out, retry amplification, p95/p99, partial ratio, and freshness.
- For multi-order lists, use batching/read models rather than N+1 lookups.
- Test Delivery timeouts, stale caches, unknown payment states, and tenant permissions.

### Response When Delivery Misses the Deadline

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ord_517",
  "orderStatus": "confirmed",
  "completeness": "partial",
  "payment": {
    "availability": "available",
    "data": {"state": "paid"}
  },
  "delivery": {
    "availability": "unavailable",
    "data": null,
    "reasonCode": "UPSTREAM_TIMEOUT"
  }
}
~~~

This response is valid **only because the updated read-only dashboard contract explicitly declares partial responses**. A "payment clearance" endpoint must never adopt this degradation policy by default.

### Expected Results Under Re-Testing

- Delivery delays do not push every request past its deadline.
- Core Orders and Payments stay functional when the Delivery circuit opens.
- Outbound attempts remain within budget.
- Partial metadata accurately reflects missing ETAs.
- No PII/tenant leaks via cache fallbacks.
- Upstream traffic and tail latency are measured before/after under the same load profile.
- Existing consumers are tested against the updated representation prior to rollout.

**Lesson:** An aggregated API simplifies life for clients only when its design preserves reliability and data meaning; otherwise, it becomes a concentration point for failures and load.

## 38. Common Misconceptions

| Misconception | Why it is wrong | Correction |
| --- | --- | --- |
| "One API call is always faster" | Internally it can do sequential/N+1 fan-out | Measure total latency and outbound calls |
| "Aggregation reduces total system connections" | It only reduces client-side requests | Use batching/caching/read models |
| "Parallelizing everything is optimal" | Data dependencies and concurrent load spikes exist | Map DAG + concurrency limits |
| "Total p99 equals max upstream p99" | Tail correlation and queueing affect sums | Measure end-to-end p99 |
| "99.9%^4 is always the real availability" | Failures correlate and deadlines vary | Model with real empirical data |
| "Any upstream error must return 500" | Supplemental data can degrade | Separate core vs. optional |
| "Any upstream error can still return 200" | Core correctness could break | Fail closed when required |
| "Partial responses should use 206" | `206` is for HTTP byte ranges | Pick status/body per contract |
| "Missing payment data means unpaid" | Could be upstream timeout/forbidden | Unknown/unavailable ≠ business state |
| "Clients don't need to know a section failed" | Leads to bad decisions | Expose `availability`/`completeness` |
| "Parallel GETs yield a consistent snapshot" | Each source reflects a different instant | Define freshness/version/watermark semantics |
| "Fastest-responding service is source of truth" | Caches can be stale | Define authoritative owners |
| "Every order has one payment" | Multiple captures/refunds may exist | Explicit cardinality and join keys |
| "Service token has access so user can view" | Confused deputy/BOLA | Enforce caller object/field-level auth |
| "Cache key only needs orderId" | Missing tenant/scope/version causes leaks | Safe cache keys + privacy |
| "More retries mean higher reliability" | Retry storms/amplification | Budgets, backoff, single retry layer |
| "500 ms upstream timeout means 500 ms total" | Pool wait/serialization/network add up | Propagate total deadline |
| "Circuit breakers can return arbitrary fallback data" | Bad fallbacks lose money | Business-safe fallbacks only |
| "New endpoints through gateway need no quota" | Heavy fan-out hits shared pools | Cost/concurrency controls |
| "GraphQL solves N+1 automatically" | Resolvers still run per-record calls | Batching/query complexity limits |
| "Read models always return latest data" | Event pipelines have lag/gaps | Watermarks and reconciliation |
| "Orchestration is just joining data" | Involves side effects and partial commits | Sagas/jobs/idempotency |
| "OpenAPI passing means partial semantics are right" | Schemas don't check source truth | Contract + business tests |
| "GET summary 200 means all upstreams are healthy" | May be partial/cached | Section metrics and response flags |
| "Code rollback reverses payments" | External side effects already committed | Recovery/reconciliation |

## 39. Checklist for Designing an Aggregated API

### Contract and Business Logic

- [ ] Target use case/client is clear; not created merely to hide microservice names.
- [ ] Data sources of truth/owners and identity joins are defined.
- [ ] **Core vs. optional sections** are classified per use case.
- [ ] Missing, unknown, not-applicable, restricted, and stale are never conflated.
- [ ] HTTP statuses, `completeness`, `availability`, and Problem Details have public semantics.
- [ ] `206 Partial Content` is not misused just because an upstream failed.
- [ ] Upstream `404`/`403`/`500` are never blindly mapped to the same public code.
- [ ] Freshness/consistency level, `asOf`/version/watermarks are documented where needed.
- [ ] Read-only summary caches are not used for financial actions requiring authoritative sources.
- [ ] Representations fit clients, with versioning and SDK/consumer compatibility.

### Reliability, Performance, and Security

- [ ] Fan-out counts per request and per page are bounded/measured.
- [ ] N+1 is avoided; prefer batching or read models for high traffic/volume.
- [ ] Parallel calls run only where the dependency DAG permits.
- [ ] Total deadlines propagate downstream instead of resetting per hop.
- [ ] Per-upstream caps, concurrency limits, cancellation, and bulkheads exist.
- [ ] Retry budgets, backoff, jitter, and `Retry-After` prevent uncontrolled amplification.
- [ ] Circuit breakers have measurable recovery policies.
- [ ] Cache keys and `Vary` isolate tenant, principal/scope, query, and version where needed.
- [ ] Cache/stale fallbacks are used only when business-safe.
- [ ] Caller authn, tenant isolation, and per-field authz are enforced.
- [ ] Aggregator never acts as a confused deputy using broad service tokens.
- [ ] Logs/traces exclude tokens, payment secrets, and unnecessary PII.
- [ ] SLOs cover latency, full/partial quality, freshness, and downstream load.

### Testing and Operations

- [ ] Tests cover core Orders source failure or not-found.
- [ ] Tests cover timeout, invalid body, and permission errors for every optional/mandatory upstream.
- [ ] Negative cross-tenant and restricted-field tests exist.
- [ ] Tests cover stale cache, wrong tenant cache keys, and invalidation.
- [ ] Tests cover multiple payments/refunds and accurate sorting/pagination.
- [ ] Tests cover retry storms, circuits, bulkheads, and client disconnect cancellation.
- [ ] Provider/consumer contract tests and old-SDK compatibility checks run on changes.
- [ ] Load/capacity tests verify fan-out and p95/p99 under realistic workloads.
- [ ] Metrics/traces break down per upstream and partial responses.
- [ ] Runbooks exist for upstream outages and recovery/reconciliation.
- [ ] Rollouts include canaries, feature flags, clear ownership, and rollback/data migration plans.

## 40. Scenario Self-Check Exercises

**Scenario A — Four mandatory upstreams.** Each upstream has a 99.9% success probability within the deadline, assuming independence. What is the approximate availability of the endpoint when all four are required?

**Hint:** `0.999^4 ≈ 99.6006%`. Independence and identical measurement definitions are critical assumptions; do not treat this as a real SLA forecast.

**Scenario B — Latency.** Orders 40 ms, Payments 120 ms, Inventory 90 ms, Delivery 160 ms. Compare sequential vs. parallel execution after obtaining order IDs.

**Hint:** Sequential upstream time is roughly 410 ms; independent parallel calls take close to 160 ms plus overhead. Real client latency must be measured.

**Scenario C — N+1.** A dashboard returns 100 orders and calls Payment and Delivery for each order. Roughly how many calls are made?

**Hint:** Around `1 + 100 × 2 = 201` outbound calls for one collection fetch without caching/batching.

**Scenario D — One slow dependency.** Delivery times out, yet the client only wants to display an ETA. Must it return `503`?

**Hint:** No; if ETA is optional and the contract allows partial/stale data, `200` with explicit metadata can work. Do not generalize to every use case.

**Scenario E — Unreadable payment.** The API returns `payment.state="unpaid"` because Payments returned `503`. What is the problem?

**Hint:** An infrastructure error was turned into a business state; return unknown/unavailable or fail closed depending on the goal.

**Scenario F — API uses `206` for a failed section.** Is this HTTP-compliant?

**Hint:** `206 Partial Content` is reserved for Range responses; choose a dedicated contract-defined partial model instead.

**Scenario G — Contradictory response.** Order confirmed while Payment refunded and Inventory released. Are all three services definitely broken?

**Hint:** No. Sources may have been read at different instants; check versioning/freshness, workflow logic, and reconciliation.

**Scenario H — Tenant header.** `org_a` sends `X-Tenant-Id: org_b`, and the aggregator calls Payment for `org_b` using its service token. What is the risk?

**Hint:** Confused deputy/BOLA. Tenant must come from a trusted identity context, alongside field-level authz and cache isolation.

**Scenario I — Shared cache.** The cache key is only `ord_517`, while IDs can collide across tenants. How to fix it?

**Hint:** Keys must include scope/tenant and all factors affecting the representation, or skip caching when unsafe.

**Scenario J — Multi-layer retries.** Client retries 3 times, aggregator calls 4 sources with 2 attempts each. What is the rough upper bound?

**Hint:** 24 outbound attempts per logical client request in that model; enforce budgets and avoid retry storms.

**Scenario K — Pool exhaustion.** Slow Delivery consumes all workers, breaking Orders-only APIs too. Which mechanism helps?

**Hint:** Bulkheads/concurrency caps, cancellation, and load shedding—not simply raising timeouts.

**Scenario L — GraphQL.** A query selects 100 orders and each payment resolver fires a GET. Did GraphQL eliminate N+1?

**Hint:** No. You still need batching/dataloaders, query cost controls, and pagination limits.

**Scenario M — Read model.** A projection stops updating for 5 minutes. Can HTTP `200` still be returned?

**Hint:** Depends on the freshness contract; expose `asOf`/lag, and degrade or fail if staleness exceeds thresholds for the use case.

**Scenario N — Cross-service writes.** Payments capture succeeds, then Delivery shipment creation fails. Does rolling back the HTTP request refund the payment?

**Hint:** Not automatically. Requires sagas/jobs, compensation, idempotency, and reconciliation.

**Scenario O — Payment 404.** The aggregator interprets it as an unpaid order. Is that always right?

**Hint:** No. The record might not exist yet, ID might be wrong, permissions might hide it, or an upstream bug occurred; map business state from authoritative sources.

**Scenario P — List pagination.** The aggregator fetches page 1 of Orders, Payments, and Delivery and zips by index. What is the risk?

**Hint:** Mismatched join keys and ordering, especially for one-to-many; join by IDs under consistent scopes/filters.

**Scenario Q — Valid API spec.** OpenAPI declares `completeness=partial`, yet the backend returns `payment.data` as definitively paid during a timeout. Schema tests pass. What is missing?

**Hint:** Business/contract scenario tests covering partial/error semantics and source truth.

**Scenario R — 5% Canary.** A cache is shared between canary and older clients; the new payload populates the old cache key. Is this safe?

**Hint:** Not by default. Separate representation/version/tenant/scope and test compatibility.

**Scenario S — Dashboard returns 200 while partial rate climbs.** Should the SLO be considered unaffected?

**Hint:** No; track a separate quality SLI/partial rate because `200` does not guarantee completeness.

**Scenario T — Architecture choice.** A dashboard frequently reads 10,000 orders, tolerates a few seconds of lag, and needs deep pagination. Live fan-out or read model?

**Hint:** A read model is worth considering to eliminate read-path fan-out; weigh the trade-offs of event pipelines, checkpoints, freshness, and reconciliation.

## Remember

**An aggregated API turns multiple internal contracts into a single client-oriented contract.** It can reduce network round trips, simplify clients, and centralize mappings/policies, yet it **increases a single request's exposure to multiple upstreams**. Fan-out, N+1 queries, tail latency, correlated outages, and retry amplification must be measured empirically rather than judged solely by external endpoint count.

Responsible design starts with **authoritative sources, mandatory vs. supplemental fields, freshness levels, and access control**. When upstreams fail, distinguish **business states from unavailable data**, returning structured partials only when the goal permits; avoid misusing `206`, turning a Payments `503` into "unpaid," or assuming assembled JSON forms an atomic cross-system snapshot.

Protect requests using **total deadlines, bounded concurrency, batching, tenant-scoped caching, retry budgets, circuit breakers, bulkheads, and per-branch observability**. High-volume dashboards may require read models; cross-service writes demand orchestration/sagas and reconciliation rather than simple aggregation. **Good cross-system API design does not hide risks—it turns those risks into explicit, testable, safely operable contracts.**
