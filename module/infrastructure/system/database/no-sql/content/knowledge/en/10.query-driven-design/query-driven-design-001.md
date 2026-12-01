# Gathering and Classifying Access Patterns Comprehensively

In NoSQL database design, the question **"what entities and attributes does the data consist of?"** is necessary but not sufficient. A storage model is only truly suitable when it serves the operations the system must perform: reading a product by ID, listing a customer's latest orders, searching by keyword, reserving inventory, updating payment status, aggregating daily metrics, or deleting data whose retention period has expired.

Those operations are called **access patterns**. The ability to gather and classify access patterns comprehensively is the foundation of **query-driven / query-first design**: instead of creating data structures first and hoping the DBMS can answer every question, we determine **what needs to be read/written, under what conditions, how often, within what latency, and with what guarantees**, and only then evaluate keys, partitioning, indexes, and data representations.

Especially for certain NoSQL models such as key–value and wide-column, the access paths designed upfront have a very strong impact on performance. However, **query-driven design is not exclusive to NoSQL**; relational databases, document DBMSs, graph DBMSs, and search engines also require workload analysis. The difference lies in query flexibility, API constraints, and the cost of adding secondary data structures.

## 1. What is an access pattern, and how does it differ from a query?

An **access pattern** is how an actor or process uses data to achieve a goal, along with the request shape and operational constraints. It can be a **read**, **write**, **conditional update**, **delete**, **relationship traversal**, **search**, **aggregation**, or **data synchronization**.

For example:

> "A customer views their own 20 most recent orders, sorted by creation time descending; the first page must respond quickly and must not display anyone else's orders."

This is a clearer access pattern than saying "we need to query the orders table" because it already reveals:

- **Actor:** authenticated customer.
- **Target:** orders belonging to that customer.
- **Inputs:** customer identity, optionally a cursor for subsequent pages.
- **Filters:** customer's orders; access-control constraint.
- **Ordering:** creation time descending plus a stable tiebreaker key.
- **Result size:** 20 orders/page.
- **Non-functional requirements:** latency, freshness, pagination, and security.

From here, we can evaluate structures that can support it: an index on `(customerId, createdAt)`, a partition key by customer with clustering by time, or a dedicated **read model** serving the order history screen.

### One endpoint does not necessarily correspond to one access pattern

For example, `GET /products` may have variants:

~~~text
GET /products?category=book&sort=price_asc
GET /products?category=book&minPrice=100000&maxPrice=500000
GET /products?search=nosql
GET /products?brand=A&color=blue&sort=popular
~~~

These variants may require different access paths: equality filtering by category, price range, full-text search, multi-condition combinations, and sorting by popularity. Lumping them all into one "product list" row hides design costs and constraints.

Conversely, **multiple endpoints can share the same access pattern**. For example, the web screen and mobile app both fetch order details by `orderId`, with the same authorization constraints and the same consistency level. We can describe one access pattern and record its consuming channels.

## 2. What does "comprehensive" mean when inventorying access patterns?

**Comprehensive** does not mean listing every possible parameter value: there is no need to create a separate row for each `customerId` or each day. The goal is **not missing distinct operation shapes in how data is accessed, updated, distributed, and kept correct**.

An inventory is considered sufficient to begin design when it covers:

1. **All critical business flows**, not only end-user pages.
2. **All access roles**: customers, operations staff, administrators, partners, internal services, and automated jobs.
3. **Significant query condition variants**: read by ID, equality filter, range filter, sorting, search, pagination, aggregation, multi-hop traversal.
4. **Write and state-transition operations**: create, update, upsert, conditional update, batch, delete, TTL.
5. **Unfavorable scenarios**: retried requests, late-arriving data, concurrent writes, very large payloads/records, network disconnects, recovery, and backfill.
6. **Off-hot-path requirements**: reporting, data export, admin search, auditing, data retention/deletion, and schema migration.
7. **Load volume and distribution**: average volume, peak, read/write ratio, growth, hot keys/hot partitions.
8. **Consistency level, latency, and access-control scope** per operation, rather than a single system-wide assumption.

This is a **versioned, continuously updated** catalog. It is impossible to guarantee that all future requirements are already known. We need to record **open assumptions** and how the catalog is updated when new features arise.

## 3. Information sources for gathering access patterns

You should not just ask one developer "what will the application query?" and treat the resulting list as complete. Different sources see different parts of the workload.

| Source | Access patterns commonly uncovered | Questions to ask |
| --- | --- | --- |
| **User journeys / user stories** | Detail views, lists, filters, cart, progress tracking | Where does the user start, what do they do next, and what results do they need to see? |
| **Screens and API contracts** | Filter parameters, ordering, pagination, response size | How many ways can the same API be called? Is there free-text search? |
| **Business rules** | Conditional updates, invariants, idempotency | What must never go wrong when two requests arrive at the same time? |
| **Events and sync pipelines** | Consumers, read models, search indexes, retries, replays | Where is a source change propagated? |
| **Batch, cron, ETL, and reporting** | Range scans, large aggregations, exports, archiving | When does the job run, and what deadline must it finish by? |
| **Production systems** | Actual queries, latency, hot keys, peak traffic | What access shapes do logs and traces show? |
| **Operations / support teams** | Manual lookups, data fixes, incident investigation | When a complaint arrives, by what criteria do staff look up information? |
| **Security / data governance** | Permission checks, per-tenant deletion, retention, audit | Whose data may be viewed, and under what requests can it be deleted? |
| **Product roadmap** | Upcoming filters, experimental features | What queries are likely to appear in the next 6–12 months? |

### Gather via journeys, not just entity lists

Consider the **order checkout** flow:

~~~text
Customer opens cart
    │
    ├── Read cart by cartId
    ├── Read prices/promotions for SKUs
    ├── Check and reserve inventory
    ├── Create order
    ├── Request payment
    ├── Receive payment result (may retry)
    ├── Update order status
    ├── Emit OrderPaid event
    ├── Send notification
    └── Update revenue report
~~~

If you only write "read/write Order", you miss many critical access patterns: multi-SKU reads, remaining-quantity checks, conditional updates, duplicate callback handling, event consumption, and derived-data updates.

### Do not forget exception paths

A business flow must also be examined when:

- A user retries an action due to a timeout.
- A payment gateway sends a callback twice.
- An order is refunded days later.
- An event arrives after a report has already been finalized.
- One customer has millions of records instead of a few dozen.
- An export job requires data spanning multiple partitions or days.
- A user switches tenant/login context and the system must isolate permissions.

These cases may not change endpoint names, but they change **write guarantees, identification schemes, partitioning, or historical lookup requirements**.

## 4. A systematic gathering process

A seven-step process can be used, repeated for each subsystem.

### Step 1 — Identify business boundaries

First list the main object groups and data flows:

~~~text
Catalog Subsystem:
  Product, Category, Brand, SearchIndex

Checkout Subsystem:
  Cart, Order, OrderItem, InventoryReservation, Payment

Customer Subsystem:
  Customer, Address, Session

Analytics Subsystem:
  OrderPaid event, DailyRevenue, ProductViewMetric
~~~

This list is only for finding **where access activity happens**; it is not the final schema. Do not lock the design into one collection/table per entity before understanding the queries.

### Step 2 — List users and processes

For each subsystem, record **who or what performs operations**:

~~~text
Customer UI          → read products, place orders, view history
Seller dashboard     → update products, view shop orders
Support tool         → find orders by code, email, status
Payment callback     → confirm payment, prevent duplicates
Search indexer       → receive product changes, build indexes
Analytics ETL        → read events, generate reports
Retention job        → delete/archive expired data
~~~

This is how you uncover **off-end-user-path access patterns** that development teams easily overlook.

### Step 3 — Translate each action into data operations

Ask for each action:

- Read or write? New insert, partial field update, or full replacement?
- Is the ID/primary key known at access time?
- Which fields are filtered on, and with what operators?
- Is sorting, pagination, or top-N required?
- Does one action read or write multiple entities?
- After a write, which parts must be visible immediately and which can lag?

For example, "staff view undelivered orders for the week" becomes:

~~~text
Input: tenantId, warehouseId?, status in {PAID, PACKING},
       createdAt in [start, end)
Filter: tenant + status + time range, optionally by warehouse
Sort: createdAt ascending
Return: orderId, customer, total, status, createdAt
Page: 50 rows/page, stable cursor
~~~

It is different from "customer views 20 most recent orders" even though both read order data.

### Step 4 — Separate significant query shapes

For example, a category screen has:

~~~text
P1: category = X ORDER BY price ASC
P2: category = X AND brand = Y ORDER BY price ASC
P3: category = X AND price BETWEEN a AND b ORDER BY price ASC
P4: keyword full-text AND category = X ORDER BY relevance
~~~

If the difference is only `category = books` vs. `category = phones`, that is usually **one pattern with different parameter values**. If the operators, sort order, or full-text search requirements differ, it may require **a different pattern**, because the access path and cost differ.

"Gathering comprehensively" does not mean turning every combination of 20 filters into millions of rows. You need to describe **meaningful query shapes** and the most important combinations; for truly arbitrary filtering, explicitly record it as a high-flexibility access pattern requiring an appropriate solution and documented limits.

### Step 5 — Add load and correctness requirements

Do not stop at `WHERE` and `ORDER BY`. Ask about frequency, size, peak load, response-time constraints, freshness, late-arriving data, and write conflicts.

### Step 6 — Consolidate into a shared access catalog

Each pattern needs a **stable ID**, an owner, a priority level, and a verification status. Different teams can use a shared template; this prevents a pattern from existing only in the head of whoever builds one screen.

### Step 7 — Validate with stakeholders

Cross-check the catalog against user journeys, API contracts, event diagrams, scheduled jobs, security rules, and existing telemetry. Each pattern should have a responsible person confirm: "yes, this operation exists or is in scope for development."

**The ultimate goal of the process is a document for making modeling decisions**, not a file listing current SQL statements.

## 5. What information should an access pattern card contain?

An **access pattern card** should be detailed enough that two different designers envision the exact same query and operational constraints.

| Information group | Suggested fields | Reason |
| --- | --- | --- |
| **Identification** | ID, name, subsystem, owner, status | Easy referencing and change tracking |
| **Business context** | Actor, trigger, scenario, criticality | Understand why the operation exists |
| **Operation type** | Point read, range read, search, aggregate, insert, conditional update, delete, replay | Identify the problem class |
| **Input keys** | Tenant ID, user ID, entity ID, time range, cursor | Assess partition-targeting capability |
| **Conditions** | Equality, range, IN, prefix, full-text, geo, graph traversal | Assess indexes and query structure |
| **Result** | Returned fields, record count, top N, ordering, pagination | Avoid reading excessive data |
| **Load** | Reads/sec, writes/sec, peak, burst, per-key distribution, growth | Assess throughput and hot partitions |
| **Timing** | p95/p99 latency, job deadline, timeout | Assess SLOs |
| **Correctness** | Atomicity, consistency, write conditions, duplicate handling, late-arriving data | Preserve business invariants |
| **Security** | Tenant scope, authorization checks, sensitive data | Prevent cross-user data leakage |
| **Lifecycle** | Retention, TTL, archive, delete, backfill | Know when data expires or needs reprocessing |
| **Assumptions** | Authoritative source, dependencies, unclear limits | Keep uncertainties visible |

Example template card:

~~~yaml
id: ORD-R-02
name: "Get latest orders of one customer"
actor: "Authenticated customer"
trigger: "Open purchase history"
operation: "Range/paginated read"
sourceOfTruth: "Order service"
inputs:
  required:
    - tenantId
    - customerId
  optional:
    - pageCursor
filters:
  equality:
    - tenantId
    - customerId
sort:
  - "createdAt DESC"
  - "orderId DESC (stable tiebreaker)"
output:
  fields: [orderId, createdAt, status, totalAmount, currency]
  pageSize: 20
  pagination: "Cursor/keyset"
load:
  readRate: "TBD: average and peak separately"
  largestCustomerOrderCount: "TBD"
latency:
  targetP95Ms: 200
consistency:
  requirement: "A newly created order should appear promptly"
security:
  boundary: "Only orders owned by authenticated customer in tenant"
priority: P0
owner: "Checkout team"
openQuestions:
  - "How stale can the history screen be after checkout?"
  - "Do cancelled or refunded orders remain visible?"
~~~

The numbers in the card are **illustrative assumptions**, not an actual company's SLO. The `TBD` field helps distinguish **unmeasured** information from confirmed information, instead of silently treating unknown parameters as zero.

## 6. Classifying by operation: read, write, data maintenance

This is the first classification axis because each group imposes very different requirements on the storage model.

### 6.1. Read groups

| Group | Access shape | Example | Key question |
| --- | --- | --- | --- |
| **Point lookup** | Find one record by ID/key | Fetch product by `productId` | Is the key known or looked up via another attribute? |
| **Batch key lookup** | Find a known set of keys | Fetch details of 30 SKUs in cart | Are there batch/multi-key/same-partition limits? |
| **Range query** | Find records over a range | Device events from 10:00–11:00 | Are partition key and clustering/range keys suitable? |
| **Filtered list** | Filter by multiple attributes | Orders with `status=PAID` in a shop | Is there a suitable index/filter or does it scan? |
| **Sorted top N** | Fetch first N ordered records | Customer's 20 newest orders | Is the ordering supported by index/clustering? |
| **Full-text search** | Keyword/semantic text search | Search products containing "NoSQL" | Are inverted/text indexes and language analyzers available? |
| **Aggregation** | Group and compute | Daily revenue | Computed directly or using derived data? |
| **Graph traversal** | Traverse multi-hop relationships | Indirect prerequisite courses | Which node to start from, and how many hops? |
| **Time-series query** | Fetch/aggregate by time windows | 15-minute average temperature | Resolution, timestamps, buckets, late-arriving data? |
| **Export/scan** | Read large data volumes in batches | Export monthly order history | Can it scan/paginate over a stable range? |

A single pattern can carry **multiple labels**, such as "range query + sorted top N" or "full-text + filtered list". Do not force each query into only one category if doing so hides execution requirements.

### 6.2. Write groups

| Group | Example | What to determine |
| --- | --- | --- |
| **Create/insert** | Create cart or order | Is the ID unique, can creation be retried/duplicated? |
| **Upsert** | Update device status | If the key does not exist yet, is creating it valid? |
| **Partial update** | Rename product | Can one field be updated while preserving others? |
| **Conditional update** | Deduct stock if sufficient | At what scope is the condition checked atomically? |
| **Multi-entity transaction** | Create order and update line items | Which changes must succeed or fail together? |
| **Counter/accumulator** | Increment view count | Does it avoid lost updates and handle duplicates? |
| **Append-only event** | Write `OrderPaid` | Event ID, ordering, duplicate delivery, and retention? |
| **Bulk ingest** | Import millions of readings | Batch writes, peak rate, idempotency? |
| **Delete/expire** | Delete expired sessions or data | Physical/logical delete, TTL, secondary indexes, and replicas? |
| **Rebuild/backfill** | Rebuild search index | Duplicate delivery, ordering changes, and cluster load impact? |

A common mistake is gathering only `SELECT` queries and ignoring writes. Yet **partition keys**, **atomic update units**, and **data replication cost** must be designed upfront for both reads and writes.

## 7. Classifying by filter shape and access path

Queries that look similar in the UI can differ drastically from the DBMS perspective.

### 7.1. Reading by known key

~~~text
GetProduct(productId)
GetCart(cartId)
GetOrder(tenantId, orderId)
~~~

These are usually easy patterns to support with key–value, document, or primary-key-indexed RDBMS tables. However, if `orderId` is only unique **within a tenant**, then `tenantId` is also part of the business identifier; it cannot be omitted if doing so risks looking up the wrong order.

### 7.2. Equality filtering and access within a group

~~~text
ListOrders(customerId = C42)
ListOrders(status = PAID)
ListOrders(tenantId = T17, status = PAID)
~~~

These three shapes are not equivalent. If a wide-column table is partitioned by `customerId`, listing orders by customer can be efficient, whereas listing all `PAID` orders of a tenant without knowing the customer may have to read many partitions.

### 7.3. Range filtering, ordering, and limits

~~~text
ListOrders(
  tenantId = T17,
  customerId = C42,
  createdAt in [2026-11-01, 2026-12-01),
  sort = createdAt DESC,
  limit = 20
)
~~~

A properly ordered composite index or clustering key usually supports filtering and time-ordered reads. If the requirement changes to sorting by `totalAmount DESC`, the old access path is not necessarily suitable anymore.

### 7.4. Multi-attribute or full-text search

~~~text
SearchProducts(
  keyword = "laptop mỏng nhẹ",
  brand in [A, B],
  price in [10000000, 20000000),
  sort = relevance DESC
)
~~~

This is not a point lookup. You must examine text search capability, faceted filtering, ranking, pagination, and index freshness. A pure key–value store does not inherently search arbitrary values inside payloads; a dedicated search engine or separate read model may be needed.

### 7.5. Relationship traversal

~~~text
FindAllPrerequisiteCourses(courseId, maxDepth = 5)
~~~

If the domain has many interconnected paths and frequent multi-hop queries, a graph model may be considered. However, you still need to know which node to start from, depth limits, and branching factor; "needs a graph" is not enough to evaluate performance.

### 7.6. Arbitrary-filter queries

If users can combine 30 attributes with various operators and sort orders, you cannot assume a single index optimizes everything. The access pattern catalog must state **which combinations must be fast**, **which combinations may run slowly/async**, and **which combinations are unsupported**.

Do not turn "needs flexible filtering" into an unbounded requirement. It must be clarified with:

- The list of fields and operators actually needed.
- Common combination patterns and high/low selectivity fields.
- Required sort orders.
- Returned record counts and page limits.
- Acceptable latency, freshness, and cost.

## 8. Classifying by consistency and business invariants

A fast query that returns inappropriate data can be more dangerous than a slow query.

| Requirement group | Example | Design impact |
| --- | --- | --- |
| **Strong/authoritative read** | Reading remaining stock to confirm a sale | Must identify the authoritative source and write conditions |
| **Read-after-write** | Right after creating an order, opening details must show it | Must know where data was written and the read-after-write mechanism |
| **Eventual consistency** | Product search index updates with a few seconds of lag | Must declare/measure lag and handle stale results |
| **Conditional atomic update** | Only decrement stock when sufficient | Condition check and update must coordinate safely |
| **Idempotent operation** | Payment callback arrives multiple times | Request/event identification and duplicate handling |
| **Multi-record invariant** | Order and payment must remain business-consistent | Evaluate transactions or distributed workflows |
| **Audit/history** | View who changed price and old price | History logging, retention, and read permissions |

### A pattern must specify "read immediately from where"

For example:

~~~text
Checkout:
  Order service stores PAID status as the authoritative source.
  Search index and revenue reports update from events.

Pattern A:
  Customer opens order details right after payment.
  Requirement: accurate status per Order service.

Pattern B:
  Admin views hourly revenue statistics.
  Requirement: lag allowed within a defined threshold.
~~~

Two patterns may read information from the same orders yet **differ in consistency level and latency targets**. Do not let a potentially lagging projection drive fulfillment decisions or payment confirmation if the business does not allow it.

Furthermore, do not assume every NoSQL DBMS lacks transactions or every RDBMS gives global consistency to every query. Actual guarantees depend on the DBMS, deployment topology, configuration, and transaction scope.

## 9. Classifying by load, size, and distribution

This is the part most often missed if the development team only interviews for functional requirements.

### 9.1. Separate average and peak rates

Suppose a system has **1,200,000 product-detail views per day**. The average rate is approximately:

~~~text
1,200,000 / 86,400 ≈ 13.9 reads/second
~~~

If peak hours are 20 times higher than the average, the rate can be around **278 reads/second**. This is an **illustrative assumption**, not a measured forecast.

Writing only "1.2M reads/day" is not enough to choose a storage system. You need to add:

- Average/peak RPS and burst frequency.
- Response size, record count, and bytes read per request.
- Cache hit/miss read counts if caching is used.
- Filter selectivity: 0.1%, 10%, or 90% matching records.
- Daily data growth and data lifecycle.
- Read/write ratio by entity type.

### 9.2. Skewed distribution can matter more than total volume

For example, a system has one million products, yet 90% of views concentrate on one thousand hot products. Dividing total reads by one million `productId`s will underestimate the load on hot keys.

Similarly, one tenant may have 500 orders/day while the largest tenant has 500,000 orders/day. With partitioning by `tenantId` alone, **the largest tenant** can drive hot-spot issues or unbounded partition growth.

You should collect:

~~~text
Per-tenant: count, rps, peak rps, top 10 tenants
Per-key: top read keys / write keys
Per-customer: orders count distribution
Per-device: event rate, payload size, late arrival rate
Per-query: p50, p95, p99 latency and scanned/returned ratio
~~~

It is not necessary to measure every metric for every pattern at the very start, but **distribution assumptions** must be explicitly documented.

### 9.3. Metric sources

- Existing traces/query logs: frequency by endpoint or query shape.
- APM/metrics: latency, errors, retries, calls per second.
- Business metrics: active users, orders/day, products/shop, cart size.
- Batch jobs: records per processing window, scheduled spikes.
- Product forecasts: launch events, promotional campaigns, new tenant onboarding.

When no system is running yet, record **estimates with sources and ranges**, then plan to measure during pilot deployment. Do not turn guesses into hard facts in the documentation.

## 10. Classifying by data scope and access safety

Classifying by feature is not enough; you must know **which dataset a query is allowed to see**.

For example:

~~~text
GET /orders/{orderId}

Insufficient:
  orderId = O1008

Needed:
  authenticatedCustomerId = C42
  tenantId = T17
  order must belong to C42 and T17
~~~

A pattern should document:

- **Identity and tenant scope**: which user, which shop, which organization.
- **Authorization condition**: owner, role, resource-level permissions.
- **Returned fields**: certain attributes are only for staff or partners.
- **Query quotas**: export limits, rows/page, rate limits.
- **Retention and deletion requirements**: whether caches, indexes, replicas, or history exist.

Putting `tenantId` into a key or partition key must never be treated as sufficient to prevent cross-tenant access. That is **data organization**, whereas authentication and authorization must be enforced in the application and appropriate DBMS/infrastructure layers.

An administrative task like "find order by customer phone number" may be called rarely, yet carries high data-exposure risk and requires a different index from finding an order by `orderId`. Therefore, administrative patterns must still be recorded in the catalog.

## 11. Complete example: access pattern catalog for an e-commerce marketplace

Suppose an application has multiple **shops/tenants**, customers buy products and track orders, staff process orders, and the system generates reports. This is a **hypothetical** business model to illustrate how to inventory patterns.

### 11.1. Customer and staff read group

| ID | Access pattern | Inputs/filters and ordering | Output | Primary category |
| --- | --- | --- | --- | --- |
| **CAT-R-01** | View product details | `tenantId + productId` | One product with detailed attributes | Point read |
| **CAT-R-02** | Browse category | `tenantId + categoryId`, price ascending, cursor | 20 products/page | Filtered/range + sorted top N |
| **CAT-R-03** | Search products | Keyword + category/price/brand, relevance ranking | 20 results + total/facets if needed | Full-text search |
| **CART-R-01** | View cart | `customerId/cartId` | Line items and subtotal | Point read / embedded read |
| **ORD-R-01** | View order details | `tenantId + orderId`, auth check | Status and line items | Point read |
| **ORD-R-02** | View customer's latest orders | `tenantId + customerId`, `createdAt DESC` | 20 orders/page | Ordered range read |
| **ORD-R-03** | Shop views orders to process | `tenantId + shopId + status`, `createdAt ASC` | 50 orders/page | Filtered list |
| **SUP-R-01** | Support searches orders by email/phone | Contact info + time range, auth check | Matching order list | Secondary lookup / admin search |
| **ANL-R-01** | Daily revenue | `shopId + date range` | Total amount/order count per day | Aggregate/time-series |

### 11.2. Write, event, and operations group

| ID | Access pattern | Input conditions/invariants | Primary category |
| --- | --- | --- | --- |
| **CAT-W-01** | Create/update product | Unique ID; valid attribute types; version on edit | Insert/conditional update |
| **CART-W-01** | Add SKU to cart | Increment quantity without losing concurrent updates | Partial update/counter |
| **INV-W-01** | Reserve inventory | Reserve only if sufficient; prevent duplicate request processing | Conditional atomic update |
| **ORD-W-01** | Create order | Idempotency key, price snapshot at checkout, line items | Transactional create |
| **PAY-W-01** | Confirm payment | Callbacks may duplicate/arrive late, valid state transition | Idempotent state transition |
| **EVT-W-01** | Write/emit `OrderPaid` | Event ID, ensure committed effects are not dropped | Append/event delivery |
| **ANL-W-01** | Update daily revenue | Avoid double-counting, handle refunds and late arrivals | Derived data update |
| **OPS-R-01** | Export monthly orders | Filter by tenant/date, paginate full dataset | Batch/export scan |
| **OPS-W-01** | Delete expired sessions/data | Retention policy, TTL, replicas, and indexes | Delete/expire |
| **OPS-W-02** | Rebuild search index | Read source, reindex, reconcile progress, catch up updates | Backfill/rebuild |

This catalog does not just list "products", "orders", "customers". It describes **the concrete ways data is accessed and changed**, including operational paths and derived data.

### 11.3. Deep dive into patterns easily conflated

**CAT-R-01 and CAT-R-02** both read products, but do not share the same access path. A document accessed by ID can fit CAT-R-01; CAT-R-02 needs to look up products by category, sort by price, and paginate. With a document DBMS, a compound index on the queried fields may be considered; with a pure key–value store, a separately maintained lookup structure may be needed.

**ORD-R-02 and ORD-R-03** both read orders, yet one groups by customer and time descending, while the other groups by shop/status and time ascending. A wide-column table partitioned by customer **does not automatically** make shop/status queries efficient. Multiple read models or a DBMS with suitable secondary query mechanisms may be required.

**ORD-W-01 and PAY-W-01** cannot be summarized simply as "write order". Creating an order and confirming payment have different invariants; a duplicate callback must not lead to double payment or double inventory deduction. You must define idempotency keys, state-transition conditions, and transaction scope.

**ANL-R-01** can tolerate data lagging by a few minutes and use an aggregated table, whereas payment status in **ORD-R-01** may need to come from an authoritative source. Putting both into a shared collection without documenting freshness requirements is a design risk.

## 12. Translating access patterns into NoSQL modeling questions

Once you have the catalog, do not immediately pick a DBMS. First analyze each pattern by **access path and data unit**.

| Pattern characteristic | Design question | Direction to explore |
| --- | --- | --- |
| Point read with known key | Is the ID/partition key known from the request? | Key–value / document / primary-key table |
| Reading an entire entity with nested fields | Are the fields always read and updated together? | Document embedding or monolithic value design |
| Sorted range within a group | Do group and order fit partition/clustering or a compound index? | Wide-column, compound index, ordered read model |
| Filtering on multiple optional attributes | Which fields are filtered frequently; is keyword search needed? | Document/RDBMS index, search engine |
| Multi-hop relationship traversal | What are the depth, edge types, direction, and branching factor? | Property graph, recursive queries, or projections |
| Continuous time-series writes | What are event time, buckets, retention, and write rate? | Time partitioning, time-series store, wide-column |
| Frequently viewed aggregates | Does scanning the source meet SLOs? | Materialized view, rollup, analytics read model |
| Multi-entity writes with constraints | How atomic and isolated must they be? | Transactions and domain consistency |
| Multiple read paths on the same data | Can data be duplicated/projected, and how much lag is acceptable? | Secondary index, CQRS, materialized views |

### Example of query-driven modeling in wide-column

Suppose `ORD-R-02` requires a customer's 20 most recent orders. A query-oriented table in Apache Cassandra might look like:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    bucket_month text,
    created_at timestamp,
    order_id text,
    status text,
    total_vnd decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

This is a **CQL example**, not a mandatory choice. `tenant_id + customer_id + bucket_month` is the composite partition key; `created_at` and `order_id` are clustering columns. Querying for one customer in one month has a clear access path, but if the history page needs data across multiple months, the application must query the relevant buckets and merge/paginate correctly.

**ORD-R-03** ("orders to process by shop and status") is still unsolved by this table because `customer_id` is missing. The access pattern catalog surfaces that need **before locking the schema**.

### Example of indexing in a document DBMS

For `CAT-R-02`, an index considered in MongoDB:

~~~javascript
db.products.createIndex({
  tenantId: 1,
  categoryId: 1,
  price: 1,
  _id: 1
});

db.products.find({
  tenantId: "T17",
  categoryId: "books",
  price: { $gte: 100000, $lt: 500000 }
}).sort({ price: 1, _id: 1 }).limit(20);
~~~

This example illustrates the relationship between **filter conditions**, **return order**, and **field order in the index**. Whether the DBMS chooses this index and meets the SLO depends on data volume, selectivity, the query optimizer, and the actual execution plan. Full-text search patterns may still need other indexes/features.

### New access paths can create derived data

~~~text
         Order service: authoritative orders
                        │
               OrderChanged events
                        │
          ┌─────────────┼────────────┐
          ▼             ▼            ▼
  orders_by_customer  orders_by_shop  daily_revenue
     (read model)       (read model)   (aggregate)
          │             │            │
      ORD-R-02       ORD-R-03       ANL-R-01
~~~

If this model is used, **maintenance patterns** must be added to the catalog: writing projections, handling duplicate events, rebuilding after failures, measuring sync lag, and reconciling against the source. Listing only read patterns while ignoring the cost of maintaining derived data makes model evaluation overly optimistic.

## 13. Pagination, sorting, and result limits are part of the pattern

"List customer's orders" is not enough. You need to know:

- Does one page have 20, 50, or 1,000 records?
- Is an exact total count required?
- Sort by `createdAt`, `updatedAt`, order amount, or status?
- Can page 10,000 be loaded?
- Can new data be inserted while the user is paginating?
- Must the cursor preserve ordering and tenant access-control boundaries?

### Offset vs. cursor/keyset pagination

For continuously growing data, a query like:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 'C42'
ORDER BY created_at DESC
LIMIT 20 OFFSET 100000;
~~~

can become increasingly expensive as offset grows, depending on the DBMS and execution plan. It can also encounter issues when records are added or deleted while the user switches pages.

A **cursor/keyset** pagination model typically uses stable sort fields, such as the pair `(createdAt, orderId)`. Conceptually:

~~~text
Page 1: newest 20 orders, sorted by (createdAt DESC, orderId DESC)
Cursor: last (createdAt, orderId) from page 1
Page 2: next 20 orders older than cursor
~~~

Cursor selection must match DBMS semantics, handle concurrent data changes, and ensure another tenant's permissions are never encoded into or exposed via the cursor. An API may also need a watermark/snapshot when users require an immutable list throughout an export session.

**An index alone does not replace pagination requirements.** Returning one million rows in a single request can still fail latency and memory limits, even if initial lookup is fast.

## 14. Classifying by lifecycle: real-time, near-real-time, and batch

Access patterns also need to be classified by **execution cadence** and **acceptable completion time**.

| Cadence | Example | Focus |
| --- | --- | --- |
| **Synchronous per request** | View order details, confirm stock reservation | Low latency, data guarantees, and clear timeouts |
| **Near-real-time asynchronous** | Update search index from ProductChanged | Consumer lag, event ordering, retries |
| **Time-windowed** | Aggregate sensor data per minute | Event time, late-arriving data, watermarks |
| **Scheduled batch** | End-of-day revenue, monthly export | Throughput, processing window, checkpoints/restart |
| **Ad-hoc operational** | Backfill, reindex, data recovery | Unexpected peak load, not breaking online SLOs |

A system can have **the same dataset accessed at multiple cadences**. For instance, the orders dataset has synchronous point lookups, near-real-time read models, month-end batch exports, and quarterly retention jobs. Each type needs its own evaluation criteria.

For batch jobs, "process 20 million records" is not enough; you must know **when it runs**, **whether it can impact online traffic**, **resumability after failure**, and **whether a consistent point-in-time snapshot is required**.

## 15. Prioritizing patterns without forgetting rare cases

Not all patterns are equally critical. Three priority levels can be used:

| Level | Meaning | Example |
| --- | --- | --- |
| **P0 — Must satisfy** | Essential business path, strict correctness/latency requirements, or high risk | Payment, stock reservation, authorized order read |
| **P1 — Important & frequent** | Core user experience, significant load, performance must be designed | Catalog browsing, search, order history |
| **P2 — Infrequent or async-capable** | Can be served by jobs/reports with different latency thresholds | Large exports, historical analytics |

This is an **illustrative hierarchy**; each team may use a different convention. Do not classify a pattern as P2 merely because it is called infrequently: a rare legal deletion query or incident recovery operation can still be **critically important** and must remain in design scope.

An evaluation rubric can also consider:

~~~text
Priority ≠ requests/second metric alone

Priority must weigh simultaneously:
  - Damage if incorrect or unavailable
  - Frequency and number of affected users
  - Latency/SLO and completion deadlines
  - Difficulty of changing the model later
  - Authorization, personal data, and legal risks
  - Peak load and hot-partition risk
~~~

The goal is not to discard infrequently used patterns, but to **decide which patterns need a direct access path from the start**, which can use jobs, search stores, or supplemental read models, and which can accept higher latency.

## 16. Assumptions to verify before locking the model

A useful access-pattern inventory always distinguishes:

- **Verified:** has an accepted API or user story, and real logs/load data.
- **Agreed but unmeasured:** has business requirements and expected numbers, not yet tested.
- **Assumption to validate:** e.g., "most customers have fewer than 100 orders" without confirming data.
- **Undecided:** e.g., retention policy, multi-filter search capability, or acceptable search-index lag.

Examples of open questions:

~~~text
ORD-R-02:
  - How many orders/customer does the largest tenant have?
  - Can customers filter by status?
  - Do we need to read the entire 5-year history?
  - How soon after checkout must the order appear in history?

CAT-R-03:
  - Does "search" mean prefix, full-text, or semantic search?
  - Are facets, result counts, or keyword suggestions needed?
  - How stale can prices in the search index be?

INV-W-01:
  - How many locations/warehouses exist?
  - Can one product reserve stock across multiple warehouses at once?
  - How are multiple requests with the same idempotency key handled?
~~~

Do not choose partition keys, indexes, or transaction models based on unclear answers presented as established facts.

## 17. Reconciling the catalog against real workloads

For systems that already have data, the initial catalog should be verified using operational evidence:

1. **Group logs by query shape**, not by individual parameter values. For instance, all `GET /orders/{id}` calls may form one shape.
2. **Inspect slow and frequent queries**, not just top queries by RPS. A rarely run query that scans millions of records can still impact the cluster.
3. **Cross-check with journey traces** to see how many services one user action calls and how many sub-queries it generates.
4. **Find workloads absent from APIs**, such as message consumers, cron jobs, exports, migrations, and operational tools.
5. **Measure key data distribution**, identifying hot groups/tenants, maximum element counts, and time spans.
6. **Measure per-pattern latency by percentile**, combined with peak load, result size, and errors.
7. **Track post-release changes**, adding new patterns and updating old assumptions.

For example, if telemetry shows `GET /products` has 80% of requests sorting by price and 20% sorting by popularity, those two shapes should be documented separately even though the UI displays them on the same catalog screen.

There is no need to turn this step into a full benchmark suite while still gathering requirements; the goal is **capturing characteristics and sufficient evidence to design properly**. Detailed benchmarking and evaluation happen during solution selection/validation.

## 18. Common gaps when gathering access patterns

| Gap | Consequence | Remedy |
| --- | --- | --- |
| Listing only entities and CRUD | Important filter/sort queries remain unknown | Record query shapes per action |
| Listing only customer-facing screens | Misses admin, batch, reindex, retention | Inventory all actors and jobs |
| Merging all variants of an endpoint into one row | Hides distinct indexing and query needs | Separate shapes with different access paths |
| Treating "flexible queries" as a complete requirement | Index/search scope remains undefined | List fields, operators, sorts, and required combinations |
| Recording reads without writes | Ignores contention, transactions, and write amplification | Add all create/update/delete paths and derived updates |
| Capturing only average QPS | Misses peaks, bursts, and hot keys | Gather load distribution and extreme cases |
| Omitting authorization checks | Design risks reading wrong tenant or sensitive data | Attach boundaries and permissions to patterns |
| Omitting data freshness | Uses eventual read models for decisions needing immediate accuracy | Classify authoritative sources and allowed lag |
| Omitting pagination/sorting | Queries have indexes yet fail user experience | Specify ordering, top N, cursor, and result sizes |
| Ignoring late-arriving data and retries | Duplicate writes, wrong reports, missing results | Document idempotency, event time, watermarks, and replay |
| Picking a DBMS first and rewriting requirements to fit | Obscures true business needs | Keep the initial inventory independent of physical design |
| Not updating the inventory after new features ship | Schema/indexes gradually fail to serve the workload | Version the catalog and review on API changes |

## 19. Practice exercises

### Exercise 1 — Separate access patterns from one screen

An "Orders" screen has three tabs: **All**, **Shipping**, **Cancelled**; a month filter; and sorts by newest order. Do the following:

1. Name the distinct query shapes.
2. Identify required customer/tenant parameters.
3. Document filter conditions, ordering, and pagination for each shape.
4. Distinguish which `status` variants can share the same index and which require further evaluation.

**Hint:** you do not need one row per month. However, you must explicitly note that an unfiltered-by-status shape and a status-filtered shape may need different access paths; the impact depends on the DBMS and index key order.

### Exercise 2 — Spot flaws in a specification

A requirements document states:

~~~text
Feature: Product listing
Query: Get products
Load: High
Consistency: Normal
~~~

Point out at least six missing pieces of information.

**Hint:** category/tenant inputs, filters, sort order, results/page, peak QPS, p95 latency, freshness level, security, selectivity, data growth, and pagination rules.

### Exercise 3 — Classify read/write operations

Place the following operations into appropriate categories:

~~~text
A. GET product by ID
B. Search products by keyword and brand
C. Decrement stock only when available >= requested
D. Get last 100 temperature readings of one device
E. Replay OrderPaid events after consumer crash
F. Export all orders from one tenant for previous year
G. Update daily-revenue projection after payment
~~~

**Hint:** respectively, these can be point read, full-text/filter, conditional update, ordered range/time-series, replay/batch, export scan, and derived-data update. One operation may belong to multiple groups.

### Exercise 4 — Detect queries unsupported by the schema

A Cassandra table has partition key `(tenantId, customerId)` and clustering by `createdAt DESC`. The system already supports fetching order history by customer. Later, a new requirement appears:

> "Warehouse staff need the 50 newest orders in PACKING status for a shop."

Why is this a new access pattern worth recording separately? What questions should be asked before adding another table or index?

**Hint:** the query does not know `customerId`; you need to inspect distribution by shop, status, time, freshness requirements, access control, and how the read model updates when an order changes status.

### Exercise 5 — Estimate load properly

An application has 600,000 product reads per day. Should you take the average per second and treat it as the maximum load when selecting a DBMS? What factors can make actual peaks much higher?

**Hint:** no; consider peak hours, marketing campaigns, retries, cache misses, bots, hot products, bursts, and sub-queries per user action.

### Exercise 6 — Consistency conditions

Paid order status is written in the Order service, while reporting screens use an asynchronously updated search index. A user just paid and clicks "View order details", while a staff member views daily revenue.

Write **two access patterns** with read source, allowed freshness, handling when the projection lags, and consequences of reading from the wrong data source.

**Hint:** reading transaction details usually requires an authoritative source or a read-your-writes mechanism. Reporting may allow measured/displayed lag, depending on business requirements.

## 20. Final summary table template for design use

A minimal table can start with:

| ID | Actor/trigger | Type | Key/filter | Sort/page | Freshness & write conditions | Load/latency | Priority |
| --- | --- | --- | --- | --- | --- | --- | --- |
| CAT-R-01 | Customer views product | Point read | Tenant + productId | Single record | Display data may follow cache policy | Peak TBD, p95 TBD | P0 |
| CAT-R-02 | Customer browses category | Filtered range | Tenant + category + price | Price ASC, 20/page | Price/stock freshness to be defined | Peak TBD, p95 TBD | P1 |
| ORD-R-02 | Customer views history | Ordered range | Tenant + customer | CreatedAt DESC, 20/page | Must appear after checkout within threshold | Peak TBD, p95 TBD | P0 |
| INV-W-01 | Checkout reserves stock | Conditional write | Tenant + SKU + location | Not applicable | Do not over-deduct; prevent duplicate requests | Peak TBD, p95 TBD | P0 |
| ANL-R-01 | Seller views revenue | Aggregate | Shop + date range | By day | Bounded lag allowed | Job/read TBD | P1 |
| OPS-R-01 | Support exports data | Export scan | Tenant + date range | Paged/batch | Authorization and export snapshot point | Deadline TBD | P1 |

This table is an **index**. Important patterns should have detailed cards as in Section 5, because one short row cannot hold full business rules or workload details. In particular, every `TBD` cell must have an owner and verification deadline—it must not be treated as complete gathering.

When the catalog is used for design, you can add columns:

~~~text
ProposedAccessPath
  = Primary key / partition+clustering / secondary index
    / search index / graph traversal / materialized view

ProposedSource
  = Authoritative data / derived read model / cache

Evidence
  = Product requirement / API contract / observed metric / assumption

DecisionStatus
  = Draft / Agreed / Validated in workload test / Needs revision
~~~

These columns **should be added after understanding the patterns**, so the requirements catalog does not turn into a justification for a pre-selected technology.

## 21. Conclusion: inventory first, model second

Gathering and classifying access patterns is the work of translating **user and system needs** into a specification usable for database design. A good inventory answers:

1. **Who accesses the data and why?** Tie queries to journeys, APIs, events, jobs, and business responsibilities.
2. **In what shape is data read/written?** Keys, equality/range conditions, sorting, limits, pagination, aggregations, search, relationship traversal, or conditional updates.
3. **What is the load and how is it distributed?** Average, peak, hot keys, growth, result size, items per group.
4. **What guarantees are needed?** Latency, freshness, atomicity, duplicate-write prevention, access control, retention, and recoverability.
5. **What is still unknown?** Record assumptions, validators, and measurement plans so the model is not locked in on guesswork.

**Comprehensive does not mean describing every value or theoretical combination; comprehensive means not missing any access pattern that could change storage, indexing, partitioning, update-guarantee, or operational decisions.**

Once access patterns are clearly described, choosing among key–value, document, wide-column, graph, RDBMS, or specialized read models becomes an **evidence-based evaluation**. That is the foundation of *query-driven design* thinking in NoSQL.
