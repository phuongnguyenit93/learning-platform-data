# Multi-Query Overhead and Detecting N+1 Access Patterns in Spring Data Couchbase

An endpoint listing 50 orders may return accurate results instantaneously when tested with two records. In production, however, response time grows sharply with order count: one query fetches the order list, then each order triggers another query for the customer, another for shipments, and sometimes multiple queries for each shipment's events. That is the classic **N+1** pattern—often associated with ORMs, yet equally common in **Spring Data Couchbase** applications using KV, repositories, `CouchbaseTemplate`, SQL++, `@N1qlJoin`, or reactive APIs.

N+1 is not solely about "too many SQL++ statements." A KV document read is still I/O; `findById` inside a loop still incurs network and KV Service cost; a `LAZY` association still has to fetch data when a getter is touched. Conversely, some endpoints intentionally execute a bounded set of lookups and outperform a massive JOIN. What matters is **how access counts scale with root entity count**, how much each call costs, and whether the API contract holds.

This lesson belongs to the **Relationships and JOINs** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer using document mapping, repositories, `CouchbaseTemplate`, and SQL++ queries, alongside bucket/scope/collection layout, indexes, TTL, CAS, transactions, and reactive API choices to preserve performance, consistency, and operability.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Define N+1 across both **SQL++ queries** and **KV lookups**, distinguishing logical operations, physical round trips, and documents read.
2. Spot N+1 in service loops, repositories, `@N1qlJoin` `IMMEDIATE`/`LAZY` associations, JSON serialization, and reactive `flatMap`.
3. Model latency, network, Query Service/KV Service, Index Service, CPU/memory, and payload-byte costs; explain why raising concurrency does not eliminate N+1.
4. Set up per-request telemetry: counting queries/lookups, classifying statements, attaching trace/correlation IDs, and measuring p50/p95/p99 and fan-out.
5. Use `EXPLAIN`, Query Profile, and indexes to distinguish **one slow query** from **one fast query called far too many times**.
6. Choose DTOs/projections, ID/field JOINs, key-set `IN` queries, concurrency-bounded KV lookups, embedding, or denormalized read models based on data and workload.
7. Avoid optimization bugs: wrong-level pagination, 1:N row multiplication, inner-join data loss, duplicate references, tenant leaks, stale GSIs, and stale caches.
8. Design a benchmark proving reduced access counts while preserving business outputs.

## 2. Running Scenario: Order, Customer, Shipment, and Event

Assume the `commerce` bucket contains:

```text
commerce
├── crm
│   └── customers
└── sales
    ├── orders
    ├── shipments
    └── shipment_events
```

An Order in `commerce.sales.orders`:

```json
{
  "_class": "salesOrder",
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "customerId": "customer::TENANT-A::42",
  "customerCode": "C-42",
  "status": "PAID",
  "createdAt": "2026-11-20T08:15:00Z",
  "total": 1500000,
  "items": [
    { "sku": "SKU-42", "quantity": 2, "unitPriceAtPurchase": 350000 },
    { "sku": "SKU-18", "quantity": 1, "unitPriceAtPurchase": 800000 }
  ]
}
```

Customer in `commerce.crm.customers`:

```json
{
  "_class": "customer",
  "tenantId": "TENANT-A",
  "customerCode": "C-42",
  "displayName": "Nguyen An",
  "accountStatus": "ACTIVE"
}
```

Shipment in `commerce.sales.shipments`:

```json
{
  "_class": "shipment",
  "tenantId": "TENANT-A",
  "orderId": "order::TENANT-A::1001",
  "trackingNumber": "TRACK-7001",
  "state": "IN_TRANSIT",
  "shippedAt": "2026-11-21T08:00:00Z"
}
```

Event in `commerce.sales.shipment_events`:

```json
{
  "_class": "shipmentEvent",
  "tenantId": "TENANT-A",
  "shipmentId": "shipment::TENANT-A::S-7",
  "eventType": "PACKAGE_DISPATCHED",
  "eventTime": "2026-11-21T08:00:00Z"
}
```

The application exposes these APIs:

| API | Expected Output | Pagination Unit |
| --- | --- | --- |
| `GET /orders` | 20–50 recent Orders, Customer name | Order |
| `GET /orders/{id}` | One Order, Customer, a few Shipments | One Order |
| `GET /orders/{id}/shipments` | Shipments of an Order | Shipment |
| `GET /shipments/{id}/events` | 50 newest Events | Event |

`items` are **embedded inside Order**, so reading one Order by ID already retrieves its items without querying a separate collection. By contrast, `customerId` and `orderId`/`shipmentId` are **reference IDs pointing to independent documents**. That is where loop-based relationship reading easily creates N+1.

## 3. What Is N+1 in a Document System?

### 3.1. Operational Definition

A basic N+1 pattern:

1. **One operation** fetches a list of N root entities.
2. For **each entity**, the application executes **one additional operation** to fetch the related entity/relationship.
3. Total underlying read operations hover around **1 + N**, before accounting for deeper levels.

```mermaid
flowchart TD
    A["GET /orders — one request"] --> B["Query fetching N Orders"]
    B --> C1["Order 1 → read Customer"]
    B --> C2["Order 2 → read Customer"]
    B --> C3["Order 3 → read Customer"]
    B --> C4["..."]
    B --> CN["Order N → read Customer"]
    C1 --> D["Assemble DTO and return result"]
    C2 --> D
    C3 --> D
    CN --> D
```

If each Order also reads Shipments and each Shipment reads Events, operation counts multiply across levels. For N Orders, averaging M Shipments each, with each Shipment querying Events:

```text
1 Orders query
+ N queries fetching Shipments
+ (N × M) queries fetching Events
--------------------------------
Logical total ≈ 1 + N + N×M
```

This is a **model** for spotting fan-out, not a literal prediction of physical network requests. Frameworks may use varied queries, caches, batching, prepared plans, or repeated KV operations; always measure in practice.

### 3.2. N+1 Still Exists When Child Reads Use KV

`CouchbaseRepository.findById(...)` typically reads a document by ID over KV. If a service calls `findById` 50 times to load 50 Customers, it may emit zero extra SQL++ queries while still performing **50 logical KV lookups**.

Telemetry that counts only SQL++ while ignoring KV can falsely report "no N+1."

### 3.3. N+1 Does Not Mean Every Multi-Get Is a Bug

On a page of 20 Orders and 20 distinct Customers, issuing 20 concurrency-bounded KV GETs might meet SLAs better than a JOIN query scanning many documents. Key questions:

- Are we **forced to read extra data** on endpoints that do not need Customer?
- Does operation count grow linearly with Orders, or are keys batched/deduplicated?
- Can the exact dataset be fetched in one or a few queries at lower total cost?
- Are we hitting concurrency, network, pool, timeout, or service resource limits?
- As page size or concurrency increases, do p95/p99 latencies stay stable?

Thus, identifying N+1 is an **access-pattern diagnosis**; whether to refactor or keep bounded lookups depends on workload and measurements.

## 4. Cost Model: Call Counts, Latency, and Fan-Out

### 4.1. Sequential Cost

Suppose an endpoint has:

- `T_root`: Order query duration.
- `N`: number of Orders to enrich.
- `T_lookup`: average duration of one Customer lookup.
- `T_map`: DTO assembly/serialization duration.

If lookups run **sequentially**, a rough estimate is:

```text
T_request ≈ T_root + N × T_lookup + T_map
```

**Illustrative** example (not measured data): `T_root = 12 ms`, `N = 40`, `T_lookup = 4 ms`, `T_map = 8 ms`:

```text
T_request ≈ 12 + 40 × 4 + 8 = 180 ms
```

Even when each lookup takes just a few milliseconds, total latency can blow the API budget. Networking, connection scheduling, and synchronization mean real numbers do not add linearly.

### 4.2. With Bounded Concurrency

Allowing up to `C` concurrent active lookups brings the lookup phase closer to:

```text
T_lookup_phase ≈ ceil(N / C) × T_lookup
```

for uniform work without resource contention. This is **only an intuitive model**; in reality, lookups have varying p95 tails, network/KV queues can saturate, and Query Service contention grows with concurrency.

Even if wall-clock latency drops, **the operation count remains N**. Raising `C` does not turn 40 requests into 1; it shifts cost from **sequential waiting** to **concurrent load** on the application, KV/Query Services, and network.

### 4.3. Cost Is Not Just Round Trips

| Component | Example in N+1 | Consequence |
| --- | --- | --- |
| Network | N request/response round trips | Framing overhead, RTT, queuing, retransmissions |
| KV Service | N GETs by ID | Higher QPS/CPU across distributed nodes |
| Query Service | N SQL++ queries per `orderId` | Parse/plan/cache, scheduling, execution, result handling |
| Index Service | N index scans per parent/business key | Entries scanned, CPU/memory/disk, contention |
| Application | N DTO mappings, reactive callbacks/subscriptions | CPU, allocations, GC, context propagation |
| Serialization | Unexpected association getter calls | Late data loads, bloated responses |
| Distributed system | A few high-tail-latency lookups | Stretches overall request p95/p99 |

A low-latency query repeated 100 times still consumes cluster capacity; conversely, a combined JOIN lowers round trips yet can generate huge intermediate rows, `Fetch`es, or sorts. Measure both sides.

### 4.4. Tail Latency Matters More Than Averages

Across 100 lookups, the chance of hitting at least one slow lookup rises dramatically compared to a single lookup—especially when the endpoint waits for **all** results before responding. Track **end-to-end request p95/p99**, not just `avg query duration`.

Never multiply one lookup's p95 by N to predict request p95. Skewed distributions, dependencies, and scheduling break naive math; use formulas only to spot risk and **measure on live workloads**.

## 5. N+1 in Synchronous Java Services: The `findById` Loop

### 5.1. Readable Code That Emits Many KV GETs

Given repositories:

```java
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface SalesOrderRepository
        extends CouchbaseRepository<SalesOrder, String> {}

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {}
```

Service:

```java
public List<OrderRow> listRecentOrders(String tenantId) {
    List<SalesOrder> orders = findRecentOrders(tenantId);

    List<OrderRow> rows = new ArrayList<>();
    for (SalesOrder order : orders) {
        Customer customer = customerRepository
            .findById(order.getCustomerId())
            .orElse(null);

        rows.add(new OrderRow(
            order.getId(),
            order.getOrderNumber(),
            customer == null ? null : customer.getDisplayName()
        ));
    }
    return rows;
}
```

This is an **abbreviated service example**; `findRecentOrders`, `OrderRow`, and getters are project-defined. If the root query returns 50 Orders, this emits **one Order query plus 50 KV GETs**. Even if all 50 Orders belong to the same Customer, it still calls GET 50 times unless effective deduplication/caching exists.

### 5.2. Re-Reading the Same Customer Is Not Automatically Cached

Do not assume Spring Data Couchbase maintains a Hibernate-style request-scoped persistence context with an identity map caching repeated `findById` calls. Custom service or SDK caches may exist, but you must verify their configuration and scope; the safe default during code review is **every call may hit infrastructure**.

### 5.3. Quick Patterns to Spot During Code Review

Look for:

```text
for (Order order : orders)
    customerRepository.findById(...)

orders.stream()
    .map(order -> customerRepository.findById(...))

orderIds.forEach(id ->
    shipmentRepository.findByOrderId(id))

flatMap(order ->
    reactiveCustomerRepository.findById(order.customerId))
```

Seeing a loop does not automatically mean a bug. Check **N size**, whether the inner call performs I/O, caching/deduplication, and the endpoint's goal. Looping over embedded `OrderItem`s **does not create N+1** if no storage call happens inside.

## 6. N+1 via Derived Repository Queries on a Child Collection

Not every relationship stores child IDs for KV lookups. With independent `orders` and `shipments`:

```java
public interface ShipmentRepository
        extends CouchbaseRepository<Shipment, String> {

    List<Shipment> findByTenantIdAndOrderId(
        String tenantId, String orderId
    );
}
```

Code:

```java
for (SalesOrder order : orders) {
    List<Shipment> shipments = shipmentRepository
        .findByTenantIdAndOrderId(
            order.getTenantId(), order.getId()
        );

    // Assemble Shipment into OrderDetail DTO.
}
```

With 50 Orders, this can issue **50 SQL++ queries** scanning `shipments` per `orderId`, plus one root query. Even when every SQL++ query hits a great index, repeated planning/execution/network overhead adds up.

Candidate index for the child query:

```sql
CREATE INDEX ix_shipments_tenant_order
ON `commerce`.`sales`.`shipments`(
    `tenantId`,
    `orderId`
);
```

An index makes **each Shipment lookup faster**. It **does not eliminate the loop's lookup count**. When plans use indexes and per-query latency is low yet the endpoint stays slow, suspect application-layer N+1.

## 7. `@N1qlJoin`: Both IMMEDIATE and LAZY Can Create Heavy Load

In Spring Data Couchbase versions supporting ANSI associations, `@N1qlJoin` is declared on fields using `lks`/`rks`:

```java
import java.util.List;
import org.springframework.data.couchbase.core.query.FetchType;
import org.springframework.data.couchbase.core.query.N1qlJoin;

@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

### 7.1. IMMEDIATE Can Load Unneeded Relationships

`FetchType.IMMEDIATE` is the default per Spring Data Couchbase docs for `@N1qlJoin`. When a query fetches 50 Orders, the framework may materialize associations immediately along supported mapping paths, even if a list API only needs ID/status.

Impacts to verify:

- Are extra queries/lookups fired while loading Orders?
- Does the number of materialized Shipments fit the endpoint?
- Does a small Order page balloon into a massive object graph?
- Do nested associations get triggered accidentally?

**Never assert IMMEDIATE always emits exactly N SQL++ queries.** How Spring Data loads associations depends on version, access path, and query generation. Count operations **at runtime**.

### 7.2. LAZY Defers Loading, Yet Does Not Auto-Batch

`FetchType.LAZY` loads associations upon first field access. Example:

```java
List<SalesOrder> orders = repository.findRecentOrders("TENANT-A");

for (SalesOrder order : orders) {
    int shipmentCount = order.getShipments().size();
    // Build DTO.
}
```

With 50 Orders, the service touches 50 separate associations. Even if each association fetches once per entity instance per API semantics, **50 associations can still trigger many data reads**.

LAZY answers **"when to load?"**; N+1 asks **"how many loads occur for N parents?"** The two are related, not identical.

### 7.3. `@N1qlJoin` Creates No Foreign Keys, Cascades, or Batch Guarantees

An `on` annotation declares field-matching criteria; it does not automatically:

- Enforce unique `orderNumber` on Order or a single Customer.
- Delete Shipments when an Order is deleted.
- Update multiple documents transactionally.
- Coalesce 50 associations into one query across every usage.
- Cap results to 20 Shipments per Order.

When child pagination or a slim DTO is needed, explicit queries are far clearer than unbounded association lists.

## 8. "Hidden" N+1 in Serialization, Mappers, and Logging

An endpoint that looks like it returns only 20 Orders:

```java
@GetMapping("/orders")
public List<SalesOrder> listOrders() {
    return orderRepository.findRecentOrders("TENANT-A");
}
```

If returning raw entities with lazy `getCustomer()` or `getShipments()` getters, the JSON serializer can **invoke those getters**, triggering association loads after the controller method returns. Look at where N+1 hides:

| Location | What Happens | Why It Is Missed |
| --- | --- | --- |
| Repository | Root query fetches Orders quickly | Timing repository alone looks fine |
| Mapper | DTO mapper invokes Customer getter | I/O occurs inside mapping code |
| Jackson or other serializer | Traverses entity getters | Queries run outside obvious data-access code |
| `toString()` / debuggers | Prints every field including associations | Adding logs silently degrades performance |
| GraphQL / UI resolvers | Each node resolves children independently | Queries grow with nodes and depth |

### 8.1. Never Use Entities as the Default API Contract

List DTO:

```java
public record OrderListRow(
    String orderId,
    String orderNumber,
    String status,
    long total
) {}
```

Return only fields the endpoint requires, touching zero associations. If a list API needs Customer names, **explicitly choose** batching, JOINs, or a read model rather than letting a serializer walk getters.

### 8.2. Tests Must Cover Serialization

A benchmark that calls `repository.find...` and stops the timer misses lazy loading during DTO mapping or serialization. Measure from **HTTP request arrival** to **completed response**, tracing all data-access operations throughout that entire span.

## 9. Reactive `flatMap`: Avoid the Myth That "Parallel Means No N+1"

Reactive example:

```java
Flux<OrderWithCustomer> rows = ordersFlux.flatMap(
    order -> customerRepository.findById(order.getCustomerId())
        .map(customer -> new OrderWithCustomer(order, customer)),
    8
);
```

This illustrates `ordersFlux`, `customerRepository`, and an application DTO. The concurrency limit `8` caps active inner publishers; it **does not turn N `findById` calls into one read**.

### 9.1. Core Issues with Reactive N+1

- **Total I/O:** can still equal N KV GETs or N SQL++ queries.
- **Concurrency:** if set too high, pressure spikes on KV/Query Services and network.
- **Ordering:** `flatMap` may emit results out of input Order sequence.
- **Partial errors:** one failed lookup can fail the flux or trigger fallbacks depending on code.
- **Cancellation:** client disconnects require proper operator/API propagation so backend work stops promptly.
- **Backpressure:** regulates demand, yet does not build indexes or deduplicate lookups.

### 9.2. When to Use `concatMap` or `flatMapSequential`?

`concatMap` preserves order by serializing lookups, increasing latency. `flatMapSequential` runs inner publishers concurrently while buffering to preserve emission order. Never pick an operator solely to "go faster"; evaluate **API ordering requirements**, concurrency bounds, memory, and p95 latency.

### 9.3. Lazy Getters Are Not Non-Blocking

With `@N1qlJoin(fetchType = LAZY)` on an entity, calling a getter inside a Reactor pipeline does not turn it into a non-blocking `Mono`/`Flux`. Verify your version's implementation; for true reactive I/O control, use explicit reactive repository/SDK queries and keep getters free of hidden I/O.

## 10. Multi-Level N+1: Order → Shipment → Event

Suppose a page holds N Orders, averaging M Shipments each:

```text
GET /orders
  ├─ 1 query: fetch N Orders
  ├─ N queries: fetch Shipments per Order
  └─ N×M queries: fetch Events per Shipment
```

If an events collection contains millions of documents, even well-indexed Event queries generate heavy Query/Index Service traffic.

### 10.1. Spotting Cascading Fan-Out

Inspect trace trees:

```text
http.server GET /orders
  couchbase.query orders_page                × 1
  couchbase.query shipments_by_order         × N
  couchbase.query events_by_shipment         × K
  response.serialize                         × 1
```

where K approaches total loaded Shipments. Do not stop at fixing Customer N+1 if Shipment/Event loops remain underneath.

### 10.2. Bound Depth per Endpoint

Order List pages do not need Events; Order Detail pages may need a few Shipments without needing the full timeline. Exposing `GET /shipments/{id}/events` as its own paginated, indexed endpoint **eliminates deep-level loading altogether**.

Trimming **returned data scope** usually yields bigger wins than tuning a multi-level JOIN tree the endpoint never needed.

## 11. Workflow for Detecting N+1 via Telemetry

### 11.1. Form Testable Hypotheses

A good hypothesis:

> For `GET /orders?size=N`, Customer lookup operations scale roughly linearly with N, even when distinct Customer count is much smaller than N.

Another hypothesis:

> `getShipments()` inside the DTO mapper triggers SQL++ after the root repository query has finished.

Verify these by **counting per-request operations** while varying N across runs. Do not extrapolate an app-wide bug from one random trace.

### 11.2. Attach a Request-Wide Correlation ID

At the HTTP/service layer, establish a consistent request/trace ID:

```text
traceId = 8f...      (random example)
route   = GET /orders
tenant  = TENANT-A   (authenticated)
pageSize= 50
```

Keep all data-access spans/metrics under that trace. With the Couchbase SDK, enable version-appropriate tracing/observability; SQL++ query options offer `clientContextId` to correlate query requests. Do not assume KV GETs carry `clientContextId` identically to SQL++: KV and Query Services expose distinct observability hooks.

**Data protection:** never log emails, tokens, raw bind parameters, or sensitive SQL++ into unauthorized telemetry stores. Mask or bound tenant/customer tags per security rules and metric cardinality limits.

### 11.3. Minimum Metrics to Record

| Per-Request Metric | Purpose |
| --- | --- |
| `orders.returned` | Root set size N |
| `customer.uniqueIds` | Count of distinct Customer IDs |
| `kv.get.count` | Number of GETs by ID |
| `sqlpp.query.count` | Number of SQL++ queries |
| `query.fingerprint.count` | How many times one query shape repeats |
| `shipment.lookup.count` | Child queries per Order |
| `data_access.total_duration` | Cumulative span time or access-phase duration |
| `http.duration` | Request p50/p95/p99 |
| `response.bytes` | Response payload size |

`data_access.total_duration` can represent **summed span duration**, which exceeds wall-clock time when I/O runs concurrently. Never sum concurrent spans and report the total as request wall time.

### 11.4. Fingerprints Instead of Logging Every Raw Query

Queries like:

```sql
SELECT ... FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = $tenantId AND s.orderId = $orderId;
```

vary in `orderId` yet share one **query shape/fingerprint**. Seeing one fingerprint appear 50 times with 50 `orderId`s in a single HTTP request strongly signals N+1.

Parameterize queries and label telemetry with **business operation names** like `shipments_by_order`. Never embed per-order IDs into metric names, which explodes metric cardinality.

## 12. From Traces to Conclusions: Many Repeats vs. One Slow Query

### 12.1. Two Distinct Failure Modes

| Observation | Likely Issue | Investigation Path |
| --- | --- | --- |
| 50 `by_orderId` queries, each a few ms | Per-parent N+1 | Batch/`IN`/JOIN or narrow fetch scope |
| One 2-second query scanning millions of entries | Poor index/predicate/plan | `EXPLAIN`, spans, Fetch, Query Profile |
| One JOIN returning 500,000 rows | Fan-out/cardinality | Adjust projection, pagination, query shape |
| Fast KV GET by ID repeated 100 times for same ID | Missing per-request dedupe | Deduplicate IDs or request-scoped cache |
| Flat query count yet huge response | Loading/nesting a giant array | Bound data, paginate child collection |
| Both rising query count and slow individual queries | N+1 plus missing indexes | Fix both access pattern and indexes |

The goal is not forcing `sqlpp.query.count` to 1 at any cost. One huge query with broken cardinality or bloated payloads can be worse than a few bounded queries.

### 12.2. A Directional Ratio

In benchmark reports, you can track:

```text
read_operations_per_root =
    (sqlpp.query.count + kv.get.count) / max(1, root_count)
```

This is **not a built-in Couchbase metric** and does not equate Query and KV costs. It simply highlights how operations scale with root count. Keep both operation counters separate so insight is not lost.

A clear N+1 shows **operation count growing near-linearly with N**, whereas good batching keeps query count tied to page count rather than Order count.

### 12.3. Measure Across Varying N

Test the same endpoint across page sizes:

| `N` | Operations Under N+1 (1 + N) | Operations Under Set-Based Query |
| --- | --- | --- |
| 1 | 2 | Typically 1–2 |
| 10 | 11 | Typically 1–2 |
| 50 | 51 | Typically 1–2 |
| 100 | 101 | Typically 1–2 |

This illustrates **logical operation scaling**, not benchmark results or a guarantee that batching always issues one physical request. Draw conclusions from empirical scaling curves.

## 13. `EXPLAIN` and Query Profile: Seeing Per-Query Cost

Suppose each Order triggers a Shipment lookup:

```sql
SELECT META(s).id AS shipmentId,
       s.trackingNumber,
       s.state
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = "TENANT-A"
  AND s.orderId = "order::TENANT-A::1001";
```

Run:

```sql
EXPLAIN
SELECT META(s).id AS shipmentId,
       s.trackingNumber,
       s.state
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = "TENANT-A"
  AND s.orderId = "order::TENANT-A::1001";
```

Candidate index:

```sql
CREATE INDEX ix_shipments_tenant_order
ON `commerce`.`sales`.`shipments`(
    `tenantId`,
    `orderId`
);
```

In the plan and profile:

- `IndexScan`/`IndexScan3`: which index does the optimizer choose?
- `spans`: do both equalities narrow scan ranges?
- `Fetch`: must full JSON be fetched for `trackingNumber`/`state`?
- Entries scanned, documents fetched, rows returned.
- `elapsedTime`/`executionTime` and per-operator timings in Query Profile.

If the plan is tight and each query returns two Shipments, yet an HTTP trace shows 100 identical queries, the root cause is **repetitive invocation**. Stop adding indexes when the access pattern itself is the bottleneck.

### 13.1. Root Query Plan Is Not Enough

When `@N1qlJoin(fetchType=LAZY)` or a mapper triggers follow-up queries, `EXPLAIN` on `SELECT orders` covers only the **root step**. Capture **association SQL++/KV operations** within the same trace to diagnose N+1.

### 13.2. Distinguish Index Readiness from N+1

An `online` index proves it is available, **not** that the optimizer picks it or that the service avoids loops. Verify metadata:

```sql
SELECT name, state, index_key, condition,
       bucket_id, scope_id, keyspace_id
FROM system:indexes
WHERE bucket_id = "commerce"
  AND scope_id = "sales"
  AND keyspace_id = "shipments";
```

Do not add extra indexes if the repeated query already has a solid plan; focus on cutting **call count**.

## 14. Fix A: Do Not Load Unneeded Data

Often the simplest, cheapest fix is: **if the endpoint does not need Customer/Shipments, stop fetching them**.

### 14.1. Slim List Projections

```sql
SELECT META(o).id AS orderId,
       o.orderNumber,
       o.status,
       o.createdAt,
       o.total
FROM `commerce`.`sales`.`orders` AS o
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT $limit;
```

DTO:

```java
public record OrderListRow(
    String orderId,
    String orderNumber,
    String status,
    java.time.Instant createdAt,
    long total
) {}
```

There is no `getCustomer()` or `getShipments()` getter for a serializer to trigger lazily. If using repository entities, verify mappings/projections actually avoid materializing unneeded link fields.

### 14.2. Separate List and Detail Endpoints

```text
GET /orders
    -> lightweight fields, do not load every relationship

GET /orders/{id}
    -> one Order + Customer + needed Shipments

GET /orders/{id}/shipments?limit=20
    -> bounded child list, paginated separately
```

A single endpoint assembling the entire object graph is rarely optimal: it forces small list views and giant timelines onto the same heavy load path.

## 15. Fix B: JOIN When Data Across Collections Is Required

### 15.1. When Order Holds Customer's Document ID

Fetch an Order page with current Customer names:

```sql
SELECT META(o).id AS orderId,
       o.orderNumber,
       o.status,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON KEYS o.customerId
WHERE o.tenantId = $tenantId
  AND o.status = $status
ORDER BY o.createdAt DESC
LIMIT $limit;
```

`ON KEYS o.customerId` uses the **document ID** to look up Customer. It needs no secondary index on `customerCode` in Customers just to fetch by ID. Orders still needs an index/scan path matching `tenantId/status/createdAt` when scanning many orders.

Use `LEFT JOIN` to keep Orders whose Customer is gone; DTOs/projections must handle absent or `MISSING` `customerName`. Verify tenant/authorization on the Customer: holding a document ID does not prove permission to read all its fields.

### 15.2. When Only a Business Key Exists

If Order stores `customerCode` matching Customer's field:

```sql
SELECT META(o).id AS orderId,
       o.orderNumber,
       c.displayName AS customerName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = $tenantId;
```

This is a **field-based ANSI JOIN**, which may need an index on `customers(tenantId,customerCode)` for index-join plans alongside the root query index. Ensure Customer key pairs are **unique per business rules**; duplicate keys multiply Orders into multiple rows.

### 15.3. JOIN Cuts Query Count Yet Does Not Guarantee Less Work

A SQL++ JOIN can:

- Scan many Orders or Customers without fitting indexes.
- Fetch many source JSON documents.
- Multiply rows on 1:N links or duplicate business keys.
- Sort/group large intermediate sets.
- Bloat responses by repeating Order fields.

Therefore, **never replace N+1 with a huge JOIN without checking cardinality, projections, and `EXPLAIN`**. With 50 Orders and 10,000 Shipments each, a flat JOIN emits hundreds of thousands of rows and breaks UI expectations.

### 15.4. `LIMIT` After a 1:N JOIN Is a Pagination Trap

```sql
SELECT META(o).id AS orderId, s.trackingNumber
FROM `commerce`.`sales`.`orders` AS o
JOIN `commerce`.`sales`.`shipments` AS s
  ON o.tenantId = s.tenantId
 AND META(o).id = s.orderId
WHERE o.tenantId = $tenantId
ORDER BY o.createdAt DESC
LIMIT 20;
```

`LIMIT 20` caps **20 post-join rows**, not 20 distinct Orders. One Order with 20 Shipments fills the whole page. For a "20 Orders" API contract, **select 20 Orders first** and then fetch Shipments for those Orders, or use a controlled two-stage query/plan.

## 16. Fix C: One Child Query Over a **Key Set**

### 16.1. From N Queries to One `IN` Query

After fetching a 20-Order page, collect `orderId`s:

```text
orderIds =
  ["order::TENANT-A::1001",
   "order::TENANT-A::1002",
   "order::TENANT-A::1003", ...]
```

Instead of running 20 times:

```sql
WHERE s.orderId = $oneOrderId
```

run one query:

```sql
SELECT META(s).id AS shipmentId,
       s.orderId,
       s.trackingNumber,
       s.state,
       s.shippedAt
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = $tenantId
  AND s.orderId IN $orderIds;
```

`$orderIds` must be passed as an **array parameter** via the SDK/framework—never string-concatenated from user IDs.

Then group results by `orderId` in the service:

```java
Map<String, List<ShipmentRow>> byOrder = rows.stream()
    .collect(Collectors.groupingBy(ShipmentRow::orderId));

for (SalesOrder order : orders) {
    List<ShipmentRow> shipments = byOrder
        .getOrDefault(order.getId(), List.of());
    // Assemble DTO, preserving the selected Orders order.
}
```

This is sample service code; `ShipmentRow`, `rows`, and `orders` are application types/variables. Verify every returned Shipment shares the tenant and belongs to authorized order IDs.

### 16.2. Indexes and `EXPLAIN` for Set Queries

```sql
CREATE INDEX ix_shipments_tenant_order
ON `commerce`.`sales`.`shipments`(
    `tenantId`,
    `orderId`
);
```

Tenant equality plus membership in `orderId` may plan as multiple index scan spans or another strategy depending on version and array size. Check:

- Does the query pick the right index?
- Does an overly long `orderIds` array bloat payload or planning/execution cost?
- Should duplicate IDs be deduplicated before querying?
- Could huge Shipment counts overflow memory?

**Never turn an unbounded batch into a query with a million-element array.** Chunk by page size and resource thresholds with bounded concurrency; chunking into a few queries still beats N per-parent queries in most scenarios.

### 16.3. Do Not Apply a Global `LIMIT 20` When You Need 20 Shipments per Order

Query:

```sql
SELECT ...
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.orderId IN $orderIds
ORDER BY s.shippedAt DESC
LIMIT 20;
```

returns **20 Shipments total**, not 20 Shipments *per Order*. This is a very common bug when "batching" an endpoint that had per-parent limits.

If you genuinely need "the 20 newest Shipments for **each** Order," choose a different design:

- Paginate each child collection on demand per UI interaction instead of stuffing everything onto a list page.
- Use per-group window/aggregation capabilities if supported and verified in `EXPLAIN` on your SQL++ version.
- Execute bounded per-group/order queries with explicit concurrency and query budgets.
- Maintain a read model storing a capped `latestShipments` preview with an update policy.

Optimizing query count while silently changing "20 per Order" into "20 total" is a business bug, not a valid optimization.

### 16.4. Handle Empty Sets in `IN`

When a page has zero Orders:

- Skip running a pointless Shipment query.
- Return an empty list/DTO per contract.
- Never build `IN ()` via SQL++ string concatenation.

Sanitize and filter `null`s, duplicates, or cross-tenant IDs in the service before querying.

## 17. Fix D: Deduplication and Concurrency-Bounded KV GETs

When Orders hold `customerId` and many Orders share Customers:

1. Extract **distinct** Customer IDs from the page's Orders.
2. Drop blank values and verify IDs belong to the authorized tenant.
3. Read each Customer **once logically** per request with bounded concurrency.
4. Map by ID, handling missing or unauthorized Customers.

Example:

```text
50 Orders
  → 12 distinct Customer IDs
  → 12 concurrency-bounded KV GETs
  → 50 OrderWithCustomer DTOs
```

Compared to 50 repeated calls, this cuts I/O sharply whenever IDs repeat.

### 17.1. `findAllById` Is Not Guaranteed to Be One Physical Round Trip

A repository interface may expose `findAllById(ids)`. **Never** assume it translates to a single network call to Couchbase. Implementations may dispatch multiple underlying KV gets concurrently or sequentially depending on version and code path.

Measure **KV operation counts** and latency. "One Java method call" is not "one I/O operation."

### 17.2. Bounded Concurrency vs. Unbounded Caches

Keeping a request-scoped map from `customerId` to fetched results avoids re-reading identical IDs within one request. Sharing an application-wide or distributed cache is a much bigger decision:

- What are the TTL and eviction policies?
- When a Customer renames or is disabled, how is the cache invalidated?
- Do cache keys include tenant and authorization boundaries?
- Are negative results (not found) cached, and for how long?
- Across multiple service instances, how is consistency maintained?

Never slap an unbounded in-memory cache onto RAM to "solve N+1" without freshness, authorization, eviction, and observability rules.

### 17.3. Do Not Confuse Bulk KV with SQL++ Batch Queries

- **KV by ID:** fits a list of **document IDs**; may issue multiple physical GETs even under a single helper method.
- **SQL++ `WHERE field IN $ids`:** fits filtering many documents by a field like `orderId`; requires GSIs and matching plans.
- **SQL++ `JOIN ... ON KEYS`:** fits when the left side holds right-side document IDs; performs enrichment inside the Query Service.

No single approach wins everywhere. Compare query/GET counts, p95 latency, result bytes, and load across each service.

## 18. Fix E: Embedding and Denormalized Read Models

### 18.1. Embedding Small Data Sharing the Same Lifecycle

Orders embed `items`, so one `findById(orderId)` already loads the item array. When items are always read with the Order, stay bounded in size, and change with the aggregate, embedding eliminates separate item queries.

Never embed an ever-growing `shipmentEvents` list or million-element ID array into one document. That simply trades N+1 for **oversized documents, CAS contention, and heavy read/write overhead**.

### 18.2. Snapshots Differ from Current-Name Caches

An Order may contain:

```json
{
  "customerId": "customer::TENANT-A::42",
  "customerNameAtPurchase": "Nguyen An",
  "customerDisplayNameCache": "Nguyen An",
  "customerDisplayNameCacheVersion": 17
}
```

The two fields carry different meanings:

- `customerNameAtPurchase` is a **historical snapshot**; it should not change when Customer renames.
- `customerDisplayNameCache` is a **current-display copy**, requiring update, retry, and reconciliation policies.

If the Order List API only needs the buyer's name at purchase time, reading the snapshot eliminates Customer lookups entirely without violating domain rules. If it needs the current Customer name, enforce cache freshness rules.

### 18.3. Event-Driven Read Models Have Their Own Costs

A read model storing `OrderSummary` might contain:

```json
{
  "tenantId": "TENANT-A",
  "orderNumber": "ORD-1001",
  "status": "PAID",
  "customerName": "Nguyen An",
  "shipmentCount": 2,
  "lastShipmentState": "IN_TRANSIT",
  "sourceVersion": 17
}
```

Reads become lighter, while the system must manage:

1. Source of truth for every field.
2. Events/sync pipelines when Customer or Shipment changes.
3. Idempotency and late/duplicate/out-of-order events.
4. Backfill, reconciliation, and migration policies.
5. Acceptable lag and handling of temporarily stale read models.
6. TTL and personal-data deletion across every copy.

Never use denormalization to mask N+1 and then assume multi-collection data stays consistent automatically.

## 19. SQL++ JOINs, Batching, and Tenant Authorization

Fixing N+1 often spans multiple sources, so enforce permission boundaries strictly:

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = $tenantId;
```

`$tenantId` must come from an authenticated identity/context. If joining by business key `customerCode` without tenant checks, two tenants' data can collide.

### 19.1. JOIN Does Not Make Business Keys Unique

If a tenant has two Customers sharing `customerCode`, an ANSI JOIN produces two rows for one Order. When replacing N+1 with a JOIN, compare **distinct Order counts**, not just total rows. A fast query that duplicates Orders is a domain bug.

With `ON KEYS`, exact document IDs avoid multi-match business-key collisions, yet IDs can still be cross-tenant or missing and require authorization checks.

### 19.2. `LEFT JOIN` and Right-Side Filters

To keep Orders when Customers are absent or deleted, use left join with fallbacks. Never write:

```sql
SELECT META(o).id AS orderId, c.displayName
FROM `commerce`.`sales`.`orders` AS o
LEFT JOIN `commerce`.`crm`.`customers` AS c
  ON o.tenantId = c.tenantId
 AND o.customerCode = c.customerCode
WHERE o.tenantId = $tenantId
  AND c.accountStatus = "ACTIVE";
```

expecting all Orders to survive: `c.accountStatus` in `WHERE` eliminates unmatched Orders. If the domain wants **only ACTIVE Customers matched while keeping all Orders**, place the filter appropriately in `ON` and test `MISSING` behavior.

### 19.3. Never Batch Unauthorized Data

`orderIds` passed to `IN` must come strictly from Orders the caller is authorized to read. Never accept an arbitrary ID array from the client and fetch Shipments or Customers across tenants. Maintain **authorization checks on both sides** and apply collection-level RBAC.

## 20. Consistency, TTL, CAS, and Transactions When Changing Fetch Strategies

### 20.1. Two-Step Batches Observe Two Points in Time

Example:

1. At 10:00, the Order page query returns 20 IDs.
2. At 10:00:01, a new Shipment is created.
3. At 10:00:02, the batch Shipment query runs for those Order IDs.

The output includes the new Shipment even though Orders were read earlier. That is acceptable if the API expects current data, yet two independent queries **do not guarantee** a point-in-time transactional snapshot.

### 20.2. `NOT_BOUNDED` and `REQUEST_PLUS`

Global Secondary Indexes (GSIs) update asynchronously from KV mutations. For field-based SQL++ queries:

| Scan Mode | Consequence |
| --- | --- |
| `NOT_BOUNDED` | Does not wait for indexes to catch up; results may be temporarily stale |
| `REQUEST_PLUS` | Waits for indexes to catch up with relevant mutations at query time; may add latency |

Right after writing a Shipment via KV, `WHERE orderId = $id` may miss it under non-waiting modes. Never rely on a potentially stale list query as the sole source for sensitive authorization checks.

Enabling `REQUEST_PLUS` across **50 N+1 queries** compounds latency if every query waits separately. First fix the access pattern to match freshness needs; then benchmark the required consistency mode.

### 20.3. CAS Does Not Fix N+1, and N+1 Is Not a Transaction Problem

`@Version`/CAS detects concurrent overwrites on a single document. Transactions handle atomic multi-document writes within Couchbase/SDK capabilities. Neither **automatically merges** N `findById`/SQL++ calls into one query.

Conversely, batching 50 Shipment reads into one query does not make Order/Shipment writes atomic. Never drop write-path consistency checks because you optimized the read path.

### 20.4. TTL and Orphaned Associations

Expiring or deleting a Customer/Shipment does not automatically clean up references. Under inner JOINs, Orders missing Customers disappear; under caching, deleted Customers linger unless invalidated.

Explicitly decide:

- Keep Orders and fall back to stored snapshot names?
- Invalidate caches on deletion events?
- Suppress sensitive fields once access is revoked?
- Represent `null`/missing Customers cleanly in DTOs?
- Allow partial results during batch-by-ID reads?

An N+1 refactor that improves speed while breaking retention or authorization fails review.

## 21. Benchmarking Along Growth Curves, Not One Request

### 21.1. Build a Representative Dataset

At minimum, include:

- Small tenant: 10 Orders.
- Medium tenant: 1,000 Orders, 0–3 Shipments each.
- Large tenant: substantial Orders plus a few Orders with unusually many Shipments.
- Multiple Orders sharing one Customer to measure dedupe gains.
- Many distinct Customers to stress worst-case KV batching.
- Missing Customers, deleted Shipments, and cross-tenant data.
- Small and large embedded `items` arrays so payload-size network cost is not misread as N+1.

You do not need millions of documents if lab resources are tight; simulate **realistic distributions** within lab capacity.

### 21.2. Compare Approaches on the Same Endpoint

| Approach | Read Path | Metrics to Compare |
| --- | --- | --- |
| A — `findById` loop | Root Orders + per-Order Customer KV GET | KV count, p95, cache hit/dedupe |
| B — Derived query loop | Root Orders + per-Order Shipment SQL++ | Query count, IndexScan/Fetch, p95 |
| C — ANSI/lookup JOIN | One combined SQL++ query | Post-join rows, sort, Fetch, p95 |
| D — `IN` query on Order IDs | Root Orders + 1/few Shipment queries | Query count, response size, grouping |
| E — KV dedupe | Root Orders + distinct Customer IDs | Unique IDs, GET count, concurrency |
| F — DTO / read model | Lightweight `OrderSummary` query | Duplicated data, freshness, write cost |

Hold tenant, page size, sort order, dataset, and concurrency constant. **Verify result equivalence before comparing latency**.

### 21.3. Break Down Timing Components

Measure:

```text
T_http_total
  T_root_query
  T_related_data
  T_mapping_and_grouping
  T_serialization
  T_network_response
```

Spans overlap in concurrent or reactive code; do not add concurrent durations as if sequential when traces show overlap. Alongside request p95/p99, track Query/KV Service QPS and resource utilization under concurrent traffic.

### 21.4. Acceptance Criteria

A refactor should demonstrate:

1. Business-equivalent outputs, including missing Customers and 0/1/many Shipments.
2. Data-access counts that do not grow unexpectedly linearly with page size.
3. p95/p99 and error/timeout rates meeting SLAs under representative load.
4. No excessive growth in response bytes or scan/Join overhead.
5. Intact pagination, sorting, tenant/authorization, TTL, and freshness guarantees.
6. Acceptable write and Index Service cost for any new indexes.

"SQL++ count dropped from 51 to 1" is encouraging, yet inadequate if the JOIN emits 5,000 rows or drops Orders without Customers.

## 22. Catching N+1 Regressions Automatically in Tests

### 22.1. Counting Repository Calls in Unit Tests — Useful but Insufficient

In service unit tests, mocks can count:

```text
When loading 50 Orders:
  was customerRepository.findById(...) called 50 times?
  was shipmentRepository.findByTenantIdAndOrderId(...) called 50 times?
```

Mocks catch obvious loops, yet miss I/O triggered inside Spring Data mapping, SDK internals, lazy getters, or serialization. Pair them with integration tests and observability.

### 22.2. Integration Test: "N Grows, Queries Do Not Scale Proportionally"

Guard the pattern:

```text
N=5:
  data_access_operation_count = actual measured value

N=50:
  data_access_operation_count = actual measured value

ASSERT:
  Batch query count does not grow 10x
  when the design expects one batch query per page.
```

Exact thresholds depend on version, chunking, caching, and access paths. Avoid brittle assertions like "must equal exactly 2 queries" if the SDK runs metadata operations unrelated to domain scaling. Tag protected paths with **operation labels**.

### 22.3. Protect Serializers and GraphQL Resolvers

If an API returns lazy entities, tests must actually serialize responses or execute resolvers. Mocking controllers without serialization misses late-triggered N+1.

For endpoints with optional nested fields, test both **relation omitted by client** and **relation requested by client**. DataLoader/batch resolvers cut queries when multiple nodes share a Customer, while still requiring per-request/tenant cache isolation and consistency checks.

### 22.4. Per-Route Budgets

Define operational targets such as:

```text
route: GET /orders
page_size_max: 50
expected_data_access:
  root_query: 1 logical query
  related_query: 0..few, depending on projection
  KV GET: measured and bounded by unique IDs
```

This is an **internal telemetry convention**, not a default Couchbase or Spring Data setting. Budgets must be approved per workload and updated as endpoints evolve.

## 23. Safe Production Rollout for N+1 Refactors

### 23.1. Expand → Measure → Switch → Observe → Contract

```text
Keep existing read path + instrument
          |
          v
Identify repeated fingerprints and fan-out
          |
          v
Add needed indexes / batch queries / new DTO
          |
          v
Compare results and performance in staging
          |
          v
Canary via feature flag
          |
          v
Monitor p95/p99, Query/KV counts, and Index Service
          |
          v
Expand rollout, retire old read path/indexes when safe
```

### 23.2. Never Auto-Create Indexes Across Every Instance

If the new path needs a GSI on `shipments(tenantId,orderId)`, create and build it through authorized DDL pipelines, wait for `online`, and verify `EXPLAIN` before enabling code. Spring Boot instances must never race to run uncontrolled production DDL.

### 23.3. Watch New Load Shifted onto the Query Service

Replacing 50 KV GETs with one SQL++ JOIN reduces round trips while shifting work onto Query and Index Services. Check capacity, timeouts, CPU/memory, row counts, and concurrency under load.

If batch queries bloat payloads, revisit projections, per-parent limits, and page sizes. Never mask bottlenecks by extending timeouts indefinitely.

### 23.4. Rollbacks Must Still Preserve Correctness

During canary rollouts, old and new paths may use different scan consistencies. Before blaming "mismatched output as a bug," check concurrent writes, permissions, query timing, caching, and JOIN semantics. During rollback, keep new indexes if other queries or versions rely on them; DDL retirement is a separate step.

## 24. Common Symptoms and Diagnostics

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| p95 grows near-linearly with page size | One lookup/SQL++ per Order | Count trace ops, try JOIN or batching |
| Low SQL++ count, high KV GET count | N+1 by document ID | Deduplicate IDs, concurrency-bounded batching |
| Fast root repository query, slow HTTP response | Lazy getters, mappers, or serializers load afterward | Instrument full request, switch to DTOs |
| `@N1qlJoin(LAZY)` still emits N queries | Getters accessed across all N entities | Adjust fetch scope or use explicit queries |
| Reactive fast at low load, times out at high load | Excessive concurrent fan-out | Bound concurrency, cut lookup counts |
| Single SQL++ query slow with wide scan | Missing index or poor plan | `EXPLAIN`, `spans`, Query Profile |
| Switching N+1 to JOIN duplicates Orders | 1:N relationship or duplicate business keys | Paginate at root, check cardinality |
| Batch `LIMIT 20` returns children of only a few Orders | Global limit instead of per-parent limit | Design proper per-parent pagination |
| Same Customer fetched via KV GET 40 times | Missing ID deduplication | Request-scoped dedupe/cache |
| Cache lowers queries yet displays stale names | Weak invalidation/TTL/versioning | Add refresh policy and reconciliation |
| Flat query count, surging response bytes | JOIN/NEST returning excess fields | Slim projections, bound child sets |
| Newly written Shipment missing in batch query | Async GSI / scan consistency | Align consistency mode with SLA |
| Query works only when Customer exists | Inner JOIN drops orphan Orders | Use left join and fallbacks |
| Cross-tenant leak after batching | Missing tenant in `ON`/`WHERE` or unvalidated IDs | Add validation and authorization |
| Query count jumps after adding logging | `toString()` touches lazy getters | Never log full entity graphs |
| Order sequence lost after reactive `flatMap` | Inner publishers finish out of order | Preserve order or re-key by ID |
| New index does not speed up requests | N+1 loop still runs identical query count | Fix access pattern first |
| Unit tests miss N+1 | Mocks hide SDK/mapping/serialization I/O | Integration tests + request traces |
| Optimizer ignores new batch index | Mismatched predicates, index offline, other plan | Inspect `system:indexes` and `EXPLAIN` |
| Denormalized summary serves stale data | Asynchronous event sync | Define consistency, versions, and repair |

## 25. Hands-On Exercise: Detecting and Reducing N+1 with Evidence

**Environment:** A Spring Data Couchbase app with `commerce.sales.orders`, `commerce.sales.shipments`, and `commerce.crm.customers` in a lab. Create data and DDL strictly in authorized test environments; never alter or delete production data.

### Step 1 — Create the Dataset

Create:

- 50 Tenant A Orders distributed across 10 distinct Customers.
- 0–3 Shipments per Order, plus one boundary Order with 100 Shipments.
- One Order referencing a deleted Customer.
- One Order with embedded `items` and zero Shipments.
- One Customer sharing a `customerCode` in Tenant B to test tenant isolation.

Keep IDs and timestamps fixed across benchmark runs to avoid mutation noise while measuring.

### Step 2 — Write an Explicit N+1 Baseline

Hypothetical service:

```java
List<SalesOrder> orders = orderRepository
    .findByTenantIdAndStatusOrderByCreatedAtDesc(
        "TENANT-A", "PAID"
    );

for (SalesOrder order : orders) {
    customerRepository.findById(order.getCustomerId());
    shipmentRepository.findByTenantIdAndOrderId(
        "TENANT-A", order.getId()
    );
}
```

Record SQL++ query count, KV GET count, p50/p95/p99 HTTP latency, response bytes, and returned results. With 50 Orders, theoretical totals approach 1 Orders query + 50 Customer GETs + 50 Shipment queries; actual counts depend on framework/caching.

### Step 3 — Count by Fingerprint and Vary N

Run with page sizes 5, 10, 25, and 50. Fill out:

| Page Size N | SQL++ Query Count | KV GET Count | Distinct Customer IDs | p95 HTTP | Notes |
| --- | --- | --- | --- | --- | --- |
| 5 | Not measured | Not measured | Not measured | Not measured | |
| 10 | Not measured | Not measured | Not measured | Not measured | |
| 25 | Not measured | Not measured | Not measured | Not measured | |
| 50 | Not measured | Not measured | Not measured | Not measured | |

If `shipments_by_order` SQL++ scales linearly with N, note the N+1 signature; if another query dominates cost, do not ignore it.

### Step 4 — Replace Shipment Queries with `IN`

```sql
SELECT META(s).id AS shipmentId,
       s.orderId, s.trackingNumber, s.state
FROM `commerce`.`sales`.`shipments` AS s
WHERE s.tenantId = $tenantId
  AND s.orderId IN $orderIds;
```

Create the index if absent:

```sql
CREATE INDEX ix_lab_shipments_tenant_order
ON `commerce`.`sales`.`shipments`(
    `tenantId`, `orderId`
);
```

Check `system:indexes`, wait for `online`, and run `EXPLAIN` plus Query Profile. Group Shipments by Order in Java. Compare outputs with the loop version, including Orders with zero Shipments and the 100-Shipment Order.

### Step 5 — Deduplicate Customer IDs or JOIN

Test two options:

1. Deduplicate the 50 Customer IDs across 50 Orders down to 10 distinct IDs, reading each logically once via concurrency-bounded KV GETs.
2. Use SQL++ `LEFT JOIN ... ON KEYS o.customerId` to return Orders with `customerName` for the whole page.

Compare p95, total GET/query counts, rows/bytes, and missing-Customer handling. If testing an ANSI join on `customerCode`, include tenant in `ON` and verify uniqueness.

### Step 6 — Test `IMMEDIATE`/`LAZY` Associations

If your Spring Data Couchbase version supports `@N1qlJoin`:

```java
@N1qlJoin(
    on = "lks.tenantId = rks.tenantId " +
         "AND lks.orderNumber = rks.orderNumber",
    fetchType = FetchType.LAZY
)
private List<Shipment> shipments;
```

Compare query counts when:

- Loading Orders **without** calling the Shipments getter.
- Loading Orders and calling the getter on one Order.
- Loading 50 Orders and calling the getter on all 50.
- Returning raw entities through the serializer vs. returning a list DTO.

Never guess exact query counts: record measurements from your running framework version.

### Step 7 — Verify Freshness and Correctness

After baseline benchmarks:

- Add a Shipment and compare `NOT_BOUNDED` vs. `REQUEST_PLUS` when fresh writes must appear.
- Delete a Customer and compare inner vs. left JOIN and fallback handling.
- Test a Tenant A Order sharing a business key with a Tenant B Customer to verify isolation.
- Check global `LIMIT 20` vs. limiting **per** Order.
- Verify Order IDs, Shipment counts, and Customer names match across approaches.

### Step 8 — Compile Final Results Report

| Approach | SQL++ Query Count | KV GET Count | Returned Rows | p95 HTTP | Correctness |
| --- | --- | --- | --- | --- | --- |
| N+1 loop | Not measured | Not measured | Not measured | Not measured | Not checked |
| `IN` query for Shipments | Not measured | Not measured | Not measured | Not measured | Not checked |
| KV Customer dedupe | Not measured | Not measured | Not measured | Not measured | Not checked |
| Lookup JOIN Customer | Not measured | Not measured | Not measured | Not measured | Not checked |
| List DTO, no associations | Not measured | Not measured | Not measured | Not measured | Not checked |
| LAZY, getter on all Orders | Not measured | Not measured | Not measured | Not measured | Not checked |

"Not measured" cells are placeholders for learners to complete; the table **does not claim a benchmark was already executed**.

## 26. Self-Check Questions

1. Why can N+1 occur even when there is no SQL++ JOIN at all?
2. How many logical KV operations can a service generate when loading 50 Orders and calling Customer `findById` in a loop?
3. Why does `findAllById` not guarantee a single physical network round trip?
4. Why does a great index fail to eliminate N+1 by itself?
5. Where is the sequential latency model `T_root + N × T_lookup` useful, and what are its limits?
6. Does reactive `flatMap` with concurrency 8 change lookup count, or only execution scheduling?
7. How do `FetchType.IMMEDIATE` and `LAZY` affect when associations load?
8. Why can serializers or `toString()` unexpectedly trigger queries?
9. Given `customerId`, when should you prefer KV/dedupe vs. `JOIN ... ON KEYS`?
10. Given only `customerCode`, what conditions must an ANSI JOIN enforce?
11. Why can a `LEFT JOIN` drop Orders when a right-side filter sits in `WHERE`?
12. How does `WHERE s.orderId IN $orderIds` reduce per-Order query count?
13. Why does `LIMIT 20` on an `IN` query not mean 20 Shipments **per** Order?
14. Why can `JOIN`ing an Order with multiple Shipments inflate `SUM(o.total)`?
15. When should you split a child collection, and when is embedding better?
16. How do request-scoped caches and app-wide caches differ in consistency risk?
17. What insights does Query Profile give beyond merely counting queries?
18. Does `REQUEST_PLUS` automatically solve multi-document transactions or Customer uniqueness?
19. Why can unit tests mocking repository methods miss N+1 in the SDK or serialization?
20. When rolling a refactor out to production, which metrics besides SQL++ query count must you monitor?

## 27. References and Version Notes

To verify observability APIs and tooling in a real system, consult official documentation for **the exact version** you deploy:

- [Spring Data Couchbase — Repositories](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository queries, ID access, and entity mapping.
- [Spring Data Couchbase — ANSI Joins](https://docs.spring.io/spring-data/couchbase/reference/couchbase/ansijoins.html): `@N1qlJoin`, `FetchType.IMMEDIATE`/`LAZY`, hints, and limitations.
- [Couchbase Java SDK — Querying](https://docs.couchbase.com/java-sdk/current/howtos/n1ql-queries-with-sdk.html): SQL++ query options, parameters, and execution.
- [Couchbase Server — EXPLAIN](https://docs.couchbase.com/server/current/n1ql/n1ql-language-reference/explain.html): SQL++ query plans and operators.
- [Couchbase Server — Indexes](https://docs.couchbase.com/server/current/learn/services-and-indexes/indexes/indexes.html): indexing system and access mechanics.

Observability APIs, Query Profile fields, operator names, tracing integrations, and lazy materialization behavior vary across Spring Data, Couchbase Server, and Java SDK versions. When this lesson says "measure runtime queries," verify **against your actual version stack** rather than assuming identical instrumentation or round trips everywhere.

## 28. Conclusion

**N+1 is an access-flow shape problem:** fetching N root entities triggers N related reads, which can multiply further down deeper levels. In Spring Data Couchbase, it appears in KV `findById` loops, derived SQL++ queries, `@N1qlJoin` associations, serializers, mappers, and reactive `flatMap`. Accurate diagnosis requires counting **both SQL++ and KV operations**, correlating them within a single request trace, checking p95/p99, and flagging repeated query fingerprints.

The cure is not always "replace everything with one JOIN." First, **stop loading relationships the endpoint does not need**; then evaluate ID deduplication, key-set queries, concurrency-bounded KV reads, ANSI/lookup JOINs, embedding, or read models. Always verify cardinality, pagination, tenant boundaries, missing data, TTL, CAS, transactions, and scan consistency. A successful N+1 fix **cuts redundant work, preserves business correctness, and keeps latency steady as both data volume and traffic grow**.
