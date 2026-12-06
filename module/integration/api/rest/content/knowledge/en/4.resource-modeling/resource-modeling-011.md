# Trade-offs Between API Granularity, Round Trips, and Client Coupling

## 1. Why Is Granularity an API Contract Decision?

In the **Resource Modeling** chapter of the **INTEGRATION_API_REST** module, we have focused on expressing domain concepts as resources. When turning that model into an API, the next question arises: how much information should a single request provide or modify?

Suppose an application needs to render an order detail page. The page needs order info, line items, buyer name, and shipping status. You can design many small resources for clients to stitch together, or provide an aggregated resource containing most required data. Both choices can use resource-based URIs, HTTP methods, and clear status codes; the difference lies in the costs and responsibilities each side carries.

**API granularity** expresses the scope of data or business behavior covered by one interaction. Fine-grained APIs split interactions into small pieces; coarse-grained APIs bundle many pieces into a single contract. This is a design spectrum, not two mutually exclusive categories.

This lesson helps you:

- Distinguish granularity of resources, data representations, and write operations.
- Estimate impacts on round trips, payload sizes, and inter-request dependencies.
- Identify client coupling to business structures and server-side implementation details.
- Choose among independent resources, embedding, expansion, composite resources, and BFFs.
- Keep HTTP contracts, authentication, authorization, error handling, and testability clear as granularity changes.

## 2. Three Dimensions of Granularity to Separate

### 2.1. Resource Granularity

Resource granularity answers: **which objects have identity, meaning, and lifecycles worth exposing in the API?**

Example:

```text
/orders/o_1042
/orders/o_1042/items/i_1
/shipments/s_208
```

A shipment can change delivery address, status, and tracking code along its own lifecycle. Giving a shipment its own URI has value even if it also appears inside an aggregated order representation.

Conversely, a field like `postalCode` is usually just part of an address. There is no need to create `/orders/o_1042/shipping-address/postal-code` simply because that column can be accessed in the database. Split something into a resource only when business meaning, access permissions, lifecycle, or usage patterns are clear enough.

**Database tables do not directly dictate public resources.** One resource can draw from multiple tables; one table can contribute to multiple representations.

### 2.2. Representation Granularity

The exact same order resource can have a minimal representation or a richer representation:

```http
GET /orders/o_1042 HTTP/1.1
Accept: application/json
```

```json
{
  "id": "o_1042",
  "status": "CONFIRMED",
  "total": { "amountMinor": 15900000, "currency": "VND" },
  "customerId": "c_17",
  "shipmentId": "s_208"
}
```

Here `amountMinor` is an integer in the smallest currency unit defined by the contract; the example uses VND, where the unit is dong.

If clients frequently need the buyer's name and a brief shipping status, the server can embed those summaries in the representation. This does not require deleting the independent URIs for customer or shipment.

Separating the two questions avoids a false conclusion: "to reduce requests, everything must be merged into one giant resource." Often, keeping clean resources while tuning representations is enough.

### 2.3. Write Operation Granularity

Write granularity answers: **at what scope should a business request succeed or fail?**

For example, creating an order with initial line items is normally one single business intent:

```http
POST /orders HTTP/1.1
Content-Type: application/json

{
  "customerId": "c_17",
  "items": [
    { "productId": "p_10", "quantity": 2 },
    { "productId": "p_11", "quantity": 1 }
  ]
}
```

Splitting this into "create empty order", "add first line", and "add second line" forces clients to handle half-built states if the third request fails. Some systems intentionally support draft orders this way, yet that must be a deliberate business model.

Combining changes into one HTTP request also **does not automatically create an atomic transaction** across inventory, payment, and shipping. Transaction scopes, intermediate states, and compensation mechanisms still require separate design.

## 3. One Order Page, Three Design Approaches

### Option A: Client Stitches Small Resources

```text
GET /orders/o_1042
GET /orders/o_1042/items?limit=20
GET /customers/c_17
GET /shipments/s_208
```

Clients must know how to obtain IDs, call order, and merge data. If `customerId` and `shipmentId` only become known after fetching the order, those two requests cannot start immediately.

The advantage is fetching data on demand and caching independently. An app needing only order status does not download line items or shipping details.

The trade-off is that clients manage more loading states, errors, retries, and permissions. If every client duplicates the same stitching logic, business knowledge gets copied into multiple places.

### Option B: Base Resource with Controlled Embedding

```http
GET /orders/o_1042?include=customer-summary,shipment-summary HTTP/1.1
Accept: application/json
```

`include` in the example is a custom convention of this API. The contract must declare supported values; HTTP does not standardize this expansion syntax or behavior.

The server returns the order plus two compact summaries. Long line-item lists remain accessible through a paginated collection. Clients cut request counts without forcing the server to dump full customer profiles or shipping histories.

### Option C: Composite Resource Serving a Stable Need

```http
GET /orders/o_1042/summary HTTP/1.1
Accept: application/json
```

This is an order summary representation designed for a clear set of read needs. This resource can act as a read model assembled from multiple sources.

The name `summary` does not automatically make the design good. Its value comes from the contract: which fields appear, who can view them, how stale data may be, when a response counts as complete, and when it must fail.

Avoid naming `/orders/o_1042/mobile-screen-v7` just to mirror a transient layout if the contract is shared long-term. Inside a dedicated mobile BFF, UI-tailored shaping can be acceptable, provided ownership and usage scope are clear.

| Aspect | Small resources, client stitches | Controlled embedding | Composite resource |
| --- | --- | --- | --- |
| External request count | Usually higher | Reduced for embedded parts | Usually low for the targeted need |
| Over-fetched data | Can be low | Depends on chosen `include`s | Can be high if misused |
| Partial reuse | Strong when parts are independent | Preserves separate URIs | Needs design to stay general enough |
| Caching | Easy to isolate per resource | More cache variants | Policy depends on underlying sources |
| Data assembly | Mostly client responsibility | Server handles embedded parts | Server or BFF handles assembly |
| Availability | Parts can fail individually | Depends on embedding policy | Needs clear partial-failure policy |
| Contract evolution | Risk of exposing internal links | Must stabilize embedded shapes | Hides internal changes better |

## 4. How Round Trips Affect Latency

### 4.1. Measure Dependency Chains, Not Just Endpoint Counts

For a sequential request chain, a simple estimate is:

```text
T_total ≈ Σ (RTT + processing time + payload transfer time)
```

RTT is network round-trip time. This model supports initial reasoning and omits connection setup, queuing, resource contention, or retries.

For independent concurrent requests, group completion time approaches the slowest request plus coordination overhead. When dependencies exist, look at the **longest-duration path across dependent steps**.

Suppose, purely for illustration:

- Mobile-to-API RTT is 80 ms.
- Each small request takes 20 ms to process.
- Payload transfer time and other overhead are ignored temporarily.
- Data is uncached.

Then:

| Execution style | Illustrative latency |
| --- | --- |
| Four sequential requests | `4 × (80 + 20) = 400 ms` |
| Four independent concurrent requests | Around `100 ms` given sufficient resources |
| Fetch order, then three remaining concurrently | Around `100 + 100 = 200 ms` |
| Single summary, server aggregates in 50 ms | Around `80 + 50 = 130 ms` |

These numbers are not performance promises. If the server aggregates sequentially across slow dependencies, a summary endpoint can be slower than concurrent client calls.

HTTP/2 or HTTP/3 reduces transport overhead and multiplexes requests over one connection. They do not eliminate dependency waits when a client needs an ID from request one before issuing request two.

### 4.2. Fewer External Requests Does Not Mean Less Internal Work

A single summary request can still fan out:

```mermaid
flowchart LR
    C[Client] -->|One request| A[Order summary API]
    A --> O[Order data]
    A --> U[Customer summary]
    A --> S[Shipment summary]
```

The client sees one request, yet the server still coordinates multiple sources. If each source calls further downstream dependencies, load and failure risk have simply shifted server-side.

Therefore measure both layers:

- External: requests per user task, bytes transferred, time to render, completion rate.
- Internal: query count, downstream call count, wait time, cache hit rate, timeouts, and resource utilization.

An endpoint accepting multiple IDs is not automatically efficient either. If the server loops over each ID and runs a separate query, the N+1 problem persists behind a single client request.

### 4.3. Large Payloads Also Have Costs

Embedding all line items, product photos, buyer profiles, and shipping histories cuts request count while increasing:

- Transmission time on slow networks.
- JSON parsing cost and memory footprint on client devices.
- Server query and serialization work.
- Bytes re-fetched whenever only one small piece changes.
- Risk of leaking unnecessary fields to callers.

Request count and byte count are two distinct metrics. One 2 MB response is not automatically better than three requests totaling 30 KB.

## 5. What Does Client Coupling Include?

### 5.1. Coupling to Data Structures and Relationships

Clients need `order.customerId` to fetch the customer. That is normal coupling when the relationship is a stable part of the domain.

Problems arise when clients must understand internal chains like:

```text
order -> fulfillmentPlanId -> warehouseReservationId
      -> shipmentDraftId -> shipmentId
```

If these steps merely reflect server implementation details, clients are coupled to internal structure. One server refactor of fulfillment workflows can force every client to update even though the need "view shipping progress" never changed.

A composite resource can hide that chain and provide a stable `shipmentSummary`. In exchange, the server assumes responsibility for maintaining that aggregation.

### 5.2. Coupling to Sequencing and Business Rules

When clients must deduce "an order can be cancelled if state is A, no shipment B exists, and payment is not in C," business logic risks being duplicated across web, mobile, and integrations.

APIs can expose states or action hints to guide UIs, yet **the server must recheck conditions upon receiving write requests**. An enabled Cancel button does not guarantee the order remains cancellable seconds later.

Never reduce requests by letting clients compute official totals, decide permissions, or infer completion status from scattered fragments. Those decisions require authoritative server-side evaluation.

### 5.3. Coupling to Release Schedules and Contracts

One giant shared DTO introduces new coupling: every app waits on the same backend team to add a field, or a change serving one app forces another app to download unused data.

Low coupling does not mean clients know nothing about the domain. The goal is for clients to rely on **a necessary, stable contract**, not on how the server splits tables, services, or internal orchestration.

Adding fields is usually easier to keep compatible than changing field meanings, though only safe when clients ignore unknown fields. Changing data types, currency units, `null` meanings, or dropping fields remains a notable contract change.

## 6. Techniques for Tuning Granularity and When to Use Them

### 6.1. Keep Independent Resources When Independent Needs Exist

Dedicated resources fit when a piece of data:

- Has independent identity and lifecycle.
- Is accessed directly by multiple flows.
- Has different permission or cache policies from the rest.
- Can grow large or require dedicated pagination.

For instance, `/orders/o_1042/items?limit=20` suits orders with many lines. Never force every status check to return an unbounded line collection.

Embedded relationships can still offer a few preview items, provided the contract clarifies it is a preview, whether it is truncated, and how to reach the full collection.

### 6.2. Embed Summaries Frequently Read Together

Embedding works well when data is small, co-read frequency is high, and bounds are clear:

```json
{
  "id": "o_1042",
  "status": "CONFIRMED",
  "customerSummary": {
    "id": "c_17",
    "displayName": "Nguyễn An"
  },
  "links": {
    "items": "/orders/o_1042/items?limit=20",
    "shipment": "/shipments/s_208"
  }
}
```

`customerSummary` is an API-owned summary contract, not an auto-serialized full customer entity. `displayName` might be current profile data or a checkout snapshot; choose and document clearly because the two meanings differ.

Links help clients locate related resources without constructing every URI manually. Links still need documented relations and schemas; adding `links` does not magically eliminate all coupling.

### 6.3. Expansion and Field Selection

An API may support:

```text
GET /orders/o_1042?include=shipment-summary
GET /orders/o_1042?fields=id,status,total
```

Both query parameters are conventions that need strict definitions. To keep them from turning into an uncontrolled query language, the contract should specify:

- Allowed `include` and `fields` names.
- Limits on nesting depth, expansion count, and response size.
- Handling of unsupported names, such as `400 Bad Request` with a clear error.
- Base schema, expanded schemas, and meaning of omitted fields.
- Permission checks for every requested section.

Caches and application layers must distinguish query variants. Only normalize `fields` or `include` order in cache keys if the contract defines order as semantically irrelevant.

### 6.4. Composite Resources and BFFs

An aggregated read model helps when multiple clients repeatedly need the same data bundle or business calculation. For example, a summary can return order status, authoritative total, and brief shipment info.

**BFF — Backend for Frontend** — is a backend layer serving one group of client experiences. A BFF can orchestrate underlying APIs, pick fields, and apply timeout policies tailored for web or mobile.

A BFF lightens clients yet adds another component to operate, test, and evolve. Never let a BFF redefine pricing rules or authorization contrary to authoritative services. Moving orchestration to a BFF pays off only when ownership, contracts, and responsibility boundaries are clear.

### 6.5. Batching Solves Call Count, Not Resource Modeling

For instance, a feature needs statuses for a known list of orders:

```http
POST /order-status-queries HTTP/1.1
Content-Type: application/json

{
  "orderIds": ["o_1042", "o_1043", "o_1044"]
}
```

This is a design choice for a batch query, not a REST requirement. For small lists, a filtered GET collection may be simpler and leverage HTTP caching more easily. With POST, do not expect intermediary caches to reuse results like GET.

Batching requires ID count limits, per-object permission checks, per-item results, and partial-failure rules. Arbitrary batches mixing multiple write operations do not gain atomicity merely by sharing a payload.

## 7. Caching, Freshness, and Consistency When Combining Data

### 7.1. Components Often Change at Different Cadences

Product names change rarely; shipment statuses update frequently. When combined into one response, the response's cache policy must suit the data most sensitive to staleness within promised limits.

Separate resources allow different cache lifetimes per part. Composite resources usually need shorter lifetimes or reliable revalidation.

ETags can revalidate a representation:

```http
GET /orders/o_1042/summary HTTP/1.1
If-None-Match: "summary-v41"
```

The server returns `304 Not Modified` only if the validator still matches the exact chosen representation. If an embedded section changed in a way altering the representation, the old ETag is no longer valid.

`304` saves payload bandwidth when the client holds a usable copy; revalidation still consumes a round trip. Only fresh cached entries used directly avoid that round trip.

For user- or tenant-specific info, never let shared caches serve one caller's response to another. Choose HTTP headers and cache keys aligned with identity, permissions, and representation variants; changing granularity alone does not fix cache isolation.

### 7.2. One Response Does Not Guarantee an Atomic Snapshot

If order data is read at 10:00:00 and shipment data at 10:00:01, the summary can combine two parts from two instants. One HTTP request only describes wire transport; it does not prove data came from a single transaction.

Choose a commitment aligned with business needs:

- Read from a versioned read model with known update lag.
- Accept eventual consistency for non-critical sections.
- Read a consistent snapshot where the data store genuinely supports it.
- Keep business-critical fields at the authoritative source and handle state skew explicitly.

Fields like `observedAt` or `version` help only if the contract explains whether they cover the whole snapshot or individual sections. A response-generation timestamp does not prove every embedded piece was fresh at that instant.

## 8. Partial Failures, Timeouts, and Authorization

### 8.1. Distinguishing Required vs. Supplementary Data

For an order summary, suppose the order and authoritative total are required, while shipment summary is supplementary. When the shipment service is slow, the API may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
```

```json
{
  "order": {
    "id": "o_1042",
    "status": "CONFIRMED",
    "total": { "amountMinor": 15900000, "currency": "VND" }
  },
  "shipmentSummary": {
    "availability": "UNAVAILABLE",
    "data": null
  }
}
```

In this illustrative contract, `200` means the request successfully built a valid summary, and the schema permits the supplementary section to indicate unavailability. Clients can display order details alongside a notice that shipping info failed to load.

Never replace a dependency error with `shipmentStatus: "NOT_SHIPPED"`. "Not shipped" is a business state; "unable to fetch data" is a retrieval failure. Mixing them causes clients to draw false conclusions.

If required order or total data cannot be retrieved, return a proper error. Never send a success response missing fields the contract always requires. `503 Service Unavailable` can fit when the system temporarily cannot produce results; exact codes must align with API roles and error causes.

`206 Partial Content` is not meant to arbitrarily signal missing JSON sections caused by dependency errors; it belongs to HTTP range retrieval of representation bytes.

### 8.2. Budgeting Timeouts Across Dependencies

If target latency is 500 ms, you cannot grant every dependency 500 ms and call them sequentially. An aggregated endpoint needs a budget covering authentication, primary data, supplementary data, serialization, and headroom.

Parallel calls cut latency yet must cap concurrency. Multi-layer retries can amplify load right when downstreams are struggling; retries require budgets, caps, and clear eligibility rules. Write requests with unknown outcomes must never retry blindly on timeout.

Decide upfront: which sections may time out independently, which have approved fallbacks, and which fail the entire request.

### 8.3. Every Embedded Section Still Needs Authorization

Permission to view an order does not automatically grant permission to view full customer profiles, addresses, or payment histories. When embedding data, pick properly scoped DTOs and enforce permissions on both target objects and sensitive fields.

A contract policy might be:

- Caller lacks permission on order: return `403` or `404` per unified existence-hiding policy.
- Caller can view summary but not a sensitive section: omit that section or return a defined status without leaking forbidden data.
- Dependency unavailable: report retrieval error per contract, distinct from permission denial.

Never use `UNAVAILABLE` to mask permission denials. The server must also verify tenant ownership of every object; IDs flowing through the same summary do not prove they share a tenant.

## 9. Read Granularity and Write Granularity Can Differ

An API can return a rich summary on read while accepting only a narrow DTO on write:

```text
GET  /orders/o_1042/summary
POST /orders/o_1042/cancellations
```

`cancellations` models a cancellation request as a business resource when there is real identity, reason, or lifecycle. This is not a recipe for turning every verb into a new collection.

Do not send an entire summary response back in a PUT just to edit one attribute. That risks:

- Overwriting data the client does not own.
- Resubmitting read-only or stale fields.
- Forcing clients to understand many resources just to express a small intent.
- Creating mass-assignment vulnerabilities if the server binds blindly onto entities.

For writes, pick scope based on business invariants and data ownership. If creating an order with initial lines must succeed together in one database, the transaction must uphold that promise. If multiple systems are involved, the contract must describe intermediate states or tracking mechanisms.

When consolidating multiple write requests into one larger request, also define retry behavior. Idempotency keys can be supported under an application contract: same key, same caller scope, and same payload must follow published rules; reusing a key with another payload must be handled explicitly. Adding a header without persisting and verifying outcomes does not create idempotency.

For async workflows, `202 Accepted` only reports that processing was accepted. Clients need the documented tracking URI or mechanism to learn final outcomes, rather than inferring business success directly from `202`.

## 10. Illustrating Contract Structure in Java/Spring

The example below illustrates only DTO and orchestration boundaries. This is an excerpt; repositories, authentication, authorization, timeouts, exception mapping, and application config must be implemented in real systems. `record` syntax requires a Java version supporting records.

```java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record MoneyView(long amountMinor, String currency) {}

record OrderCoreView(
        String id,
        String status,
        MoneyView total) {}

record ShipmentDataView(
        String shipmentId,
        String status) {}

enum ShipmentAvailability {
    AVAILABLE, NOT_CREATED, UNAVAILABLE
}

record ShipmentSection(
        ShipmentAvailability availability,
        ShipmentDataView data) {}

record OrderSummaryView(
        OrderCoreView order,
        ShipmentSection shipmentSummary) {}

interface OrderSummaryQuery {
    OrderSummaryView findForCurrentCaller(String orderId);
}

@RestController
@RequestMapping("/orders")
class OrderSummaryController {
    private final OrderSummaryQuery query;

    OrderSummaryController(OrderSummaryQuery query) {
        this.query = query;
    }

    @GetMapping("/{orderId}/summary")
    OrderSummaryView getSummary(@PathVariable("orderId") String orderId) {
        return query.findForCurrentCaller(orderId);
    }
}
```

The `OrderSummaryQuery` contract must ensure:

1. Identify caller and tenant from trusted authentication context; verify order read permission.
2. Fetch required order core from authoritative source; missing or unauthorized orders go to unified error handling.
3. Fetch only shipment fields permitted for the caller.
4. Enforce timeouts and distinguish `NOT_CREATED` from `UNAVAILABLE`.
5. Build DTOs matching the schema, never serializing persistence entities directly.

Section statuses carry invariants:

| `availability` | `data` | Meaning |
| --- | --- | --- |
| `AVAILABLE` | Must be non-null | Authorized shipment data was read successfully |
| `NOT_CREATED` | `null` | Confirmed no shipment exists yet |
| `UNAVAILABLE` | `null` | Supplementary section unreadable due to temporary outage |

The Java records above do not automatically enforce all these constraints. The service or factory assembling DTOs must guarantee them; OpenAPI schemas and contract tests must document the same meaning.

In production ORM usage, proactively use projections or explicit query strategies to avoid lazy loading during serialization. For multi-order collections, control N+1 queries and cap sizes rather than allowing unbounded expansion just to hit one external request.

A thin controller does not prove an endpoint is fast or safe. Design quality lies in the contract, queries, orchestration, and permission checks behind it.

## 11. Bringing Granularity Decisions into OpenAPI and Tests

Granularity helps only if clients understand exactly what data they receive. The contract must document:

- Required sections, optional sections, nullable fields, and meaning of omitted fields.
- Valid `include` or `fields` values and usage limits.
- Collection limits, pagination rules, and how to detect truncated previews.
- Currency units, timestamp meanings, versions, and promised consistency levels.
- Success responses, permission errors, not-found errors, rate limits, and unavailable dependencies.
- Supplementary section statuses and how clients can recover.

Never substitute a JSON example for a schema. If `shipmentSummary.data` is populated only when `availability` is `AVAILABLE`, the schema should express those variants and matching examples appropriately for the chosen OpenAPI version.

Valuable tests for granularity choices include:

| Scenario | What to verify |
| --- | --- |
| Complete summary | Required fields present, accurate total, authorized view |
| Shipment timeout | Partial-failure policy obeyed; never masquerades as `NOT_CREATED` |
| Required order unavailable | Never returns success with a contract-violating summary |
| Cross-tenant order access | No data leaked even when ID is known |
| Unsupported `include` requested | Error matches contract; no arbitrary querying |
| Large collection | Bounded, paginated, and free of unexpected N+1 queries |
| ETag revalidation | Embedded section change updates validator to reflect representation |
| Older client sees new field | Continues reading supported contract parts safely |

Performance tests must use realistic data sizes and distributions. A one-line order does not represent a thousand-line order; localhost does not represent mobile over high-RTT networks.

## 12. Decision Process Based on a Concrete Usage Flow

### Step 1: Identify Tasks and Truly Needed Data

Write clearly: "buyer opens detail page to see order status, total amount, and delivery progress." List fields required for initial paint; separate parts loadable later.

Never start with a goal of "exactly one endpoint." Heavy data not immediately visible may belong in an on-demand fetch.

### Step 2: Map Call Dependencies

Mark which requests are independent, which need IDs from earlier responses, which are cached, and which need refreshing. Calculate the latency-critical path under target user network conditions.

### Step 3: Define Business and Permission Boundaries

Identify authoritative sources for totals, statuses, and sensitive fields. Never let the desire to reduce requests blur tenant boundaries or move business decisions into clients.

### Step 4: Pick the Minimal Aggregation That Solves the Problem

If only the buyer's name is missing, a small embedded summary may suffice. If three apps repeat the same complex stitching, a shared read model makes sense. If each UI has vastly different needs, consider a BFF with bounded responsibilities.

Keep large collections paginated; keep resources with distinct lifecycles independently addressable.

### Step 5: Document Caching, Freshness, Errors, and Retries

Lock policies before implementation: what is mandatory, what can be absent on error, how stale data can be, which requests are retryable, and who owns recovery.

### Step 6: Measure and Adjust

Monitor requests and bytes per task, p50/p95/p99 latencies, completion rates, and partial failures. Measure fan-out, queries, cache hit rates, and server operating costs.

High percentiles expose slow experiences hidden by averages. However, never estimate an endpoint's p95 by mechanically summing dependency p95s; measure real flows because timing overlap and distributions are rarely that simple.

## 13. Signs Granularity Is Causing Problems

| Symptom | Possible cause | What to examine |
| --- | --- | --- |
| Clients chain many API calls just to fetch a few labels | Representations too thin or exposing internal links | Embed small summaries, return stable links, or add a read model |
| Every client duplicates the same status-merging rules | Business logic scattered | Move authoritative decisions to the backend |
| One request returns huge amounts of unused data | Representations too wide | Split collections, trim defaults, add controlled field selection |
| Summary fails often due to one auxiliary system | Required dependencies too broad | Define optional sections, timeouts, and contract fallbacks |
| Editing one field requires resending whole object graph | Write granularity mismatched with intent | Narrow write DTOs; align operations with business invariants |
| Few external requests yet DB overloaded | Hidden internal fan-out or N+1 queries | Measure downstream calls, optimize queries, cap expansions |
| One internal change forces every client to release | Contract exposes implementation structure | Stabilize resources and DTOs around domain needs |
| Composite endpoint leaks cross-tenant data | Authorization checked only at outer layer | Enforce checks on every embedded object and section |

There is no universal rule that smaller resources are more "RESTful" or fewer requests are always better. A composite resource can still have clear identity, representation, and HTTP semantics. A multi-resource API can also fit well when parts are used independently and stitching costs stay acceptable.

Good decisions are those justified by concrete usage flows, business boundaries, data contracts, and measurements. When tuning granularity, make explicit which responsibilities shift between client and server—and the cost of that shift.
