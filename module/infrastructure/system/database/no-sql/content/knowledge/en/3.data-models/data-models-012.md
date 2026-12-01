# Choosing a Model from Workload Needs Instead of Product Labels

In the NoSQL ecosystem, we often hear statements like “document databases are flexible,” “key–value is fast,” “wide-column scales well,” “graph databases excel at relationships,” or “NoSQL has no transactions.” Each statement may describe a common tendency, yet **none is sufficient to decide how data should be stored for a concrete application**. Two databases both labeled *document* can still differ dramatically in indexing, transactions, partition keys, consistency, replication, size limits, and cost. Conversely, a single product may support multiple access patterns normally associated with different model families.

A more effective design mindset starts from **system needs**: which actions users perform, how data relates, which business invariants must hold, which queries dominate load, how fast data grows, and what the team can reliably operate. Only then do you choose the **logical model**, **physical representation**, **access paths**, and finally the **concrete product**.

This lesson focuses on decision-making methodology within NoSQL databases, rather than ranking product labels as if one model were “best” for every situation.

## 1. Do Not Substitute Product Labels for Requirements

Suppose an engineering team is building a sales platform with these features:

- Look up order details by order ID.
- Display each customer's 20 most recent orders.
- Keep inventory counts accurate when many buyers order concurrently.
- Recommend products based on relationships among users, interests, and products.
- Generate revenue reports over time.

If you start with “the whole system should use a document database” because orders have JSON structure, many critical questions remain unanswered: which indexes do customer queries need, what atomic boundary protects inventory updates, will recommendation traversals perform well, and will reporting aggregations impact transactional traffic?

If you start with “graph databases handle relationships so use one for everything,” you likewise do not yet know whether reading orders by primary key or summing revenue is efficient and simple enough.

**A database family name is a hint about mental models; it does not prove a system meets a specific workload.** Every choice must be verified against actual access paths and guarantees.

### 1.1. Four Distinct Decision Layers

| Layer | Question | Example |
|---|---|---|
| **Business model** | Which entities, relationships, and invariants exist? | Orders contain line items; products have inventory; customers belong to tenants |
| **Data model** | How are those entities represented? | Order document; key–value session state; vertices/edges in a graph |
| **Physical access model** | How are records located, ordered, indexed, and partitioned? | Key **tenantId + orderId**, index **customerId + createdAt** |
| **Product / infrastructure capabilities** | What does the concrete system guarantee and limit? | Conditional writes, multi-item transactions, index types, replication, throughput, backups |

Choosing “document” at the data model layer **does not automatically select** indexes, isolation levels, or storage regions. Picking a product marketed as “multi-model” likewise **does not automatically guarantee** every model and query is equally optimal.

### 1.2. Separating Data Shape, Query Patterns, and Operational Constraints

An order can naturally be displayed as JSON, yet access requirements determine how it should be stored:

~~~json
{
  "orderId": "O-1042",
  "customerId": "C-27",
  "createdAt": "2026-11-14T08:00:00Z",
  "items": [
    {"sku": "SKU-1", "quantity": 2, "unitPrice": 150000},
    {"sku": "SKU-7", "quantity": 1, "unitPrice": 230000}
  ],
  "total": 530000
}
~~~

From that JSON alone, you cannot deduce:

1. Do users primarily read the **entire order** or only a few fields?
2. Is the **items** list bounded or growing without limit?
3. Can two processes concurrently modify **items** or **total**?
4. Do queries frequently search by **customerId**, **status**, or **createdAt**?
5. Could the partition key turn a massive customer into a hotspot?
6. Must data be served across multiple geographic regions, tenants, or systems?

A JSON-like shape describes only one record's structure—not enough to determine **access paths**, **transactions**, and **operability**.

## 2. Start with Workload: What Do Users and the System Actually Do?

**Workload** encompasses read/write operations, data volume, load distribution, and latency, consistency, and availability requirements. Data design must translate workload into measurable questions.

### 2.1. Write Access Patterns Before Choosing a Database

An access pattern answers: **who needs what data, using which known keys, with what filtering/sorting, at what frequency and freshness?**

Example:

| Code | Operation | Input data | Output | Frequency / requirement |
|---|---|---|---|---|
| A1 | View order details | **tenantId, orderId** | One order and its line items | High read volume, fast response |
| A2 | View customer history | **tenantId, customerId** | 20 newest orders, time-paginated | High read volume, stable ordering |
| A3 | Reserve stock | **sku, quantity, reservationId** | Reserved or out of stock | Contended writes; must never oversell stock |
| A4 | View pending queue | **tenantId, status, time** | Orders by status | Batch reads and updates |
| A5 | Recommend products | **userId** plus behavioral links | Ranked set of related products | Bounded latency; computation may be pre-processed |
| A6 | Monthly report | Time span, tenant, sales channel | Aggregations and groupings | Large volume; can be asynchronous |

Describing a system vaguely as “an order management app” invites gut-feel choices. Once A1–A6 are written down, you can evaluate each model along the **actual paths of those queries**.

### 2.2. Quantities That Separate Models

- **Record count and size:** 100,000 vs. 10 billion records, average size and maximum record size.
- **Key distribution:** number of distinct key values (*cardinality*), hot tenants or SKUs, load skew.
- **Read/write ratio:** read-heavy with rare updates, or continuous ingestion of millions of events?
- **Query shapes:** known ID, ordered lists, multi-dimensional filters, multi-hop relationship traversals, full-text search, columnar aggregations.
- **Target latency:** average differs sharply from p95/p99; a query that looks fast in a tiny test may fail at peak hours.
- **Data freshness:** must reads see just-written updates immediately, or can they lag by seconds/minutes?
- **Write contention:** how many writers mutate the same entity, and are there invariants needing atomic protection?
- **Data lifecycle:** retention, TTL, deletes, archiving, backfills, schema evolution.
- **Tenant and geographic scope:** shared vs. isolated data, single-region vs. multi-region placement.
- **Operational capability:** team expertise, monitoring tools, backup/restore, incident response.

More important than **aggregate throughput** is **how throughput is distributed**. A system handling 20,000 requests/second spread across millions of keys differs fundamentally from 20,000 requests/second contending on a single key.

### 2.3. Identify Invariants Before Duplicating Data

Example invariants:

1. Two concurrent orders for the same SKU must never drive **available stock negative**.
2. Retrying a timed-out request must not create two orders or reserve stock twice.
3. Order totals and line items must stay consistent under business rules.
4. An order may transition only along valid state transitions.

These invariants govern **aggregate boundaries**, **transactions**, **conditional writes**, **idempotency**, and model selection. A design that reads fast yet cannot uphold mandatory invariants is unsuitable.

## 3. Reading the True Meaning of Each Model Family

The families below describe **typical characteristics**, not rigid limits across all products. One system may support multiple representations and access styles.

### 3.1. Key–Value: Direct Access When the Key Is Known

**Idea:** each key maps to a value. Values can be simple scalars or complex objects depending on the technology.

~~~text
key:   session:S-100
value: { "userId": "U-10", "expiresAt": "..." }

key:   inventory:SKU-1
value: { "available": 12, "version": 7 }
~~~

**Fits when:**

- Most operations know the exact key to read or write.
- Data has a simple lifecycle: sessions, caches, feature flags, ID lookups.
- Updating a value by key, optionally paired with TTL or conditional writes if supported.

**What to verify:**

- Can you search by attributes inside values?
- Is ordered listing/pagination supported, or only individual key lookups?
- Do very large values make reads/writes expensive?
- Are atomic operations, conditional writes, or per-key increments available?
- If you need “all sessions of one user,” what auxiliary structure must be maintained?

Never assume “key–value is always fastest.” Key lookups can be fast, yet if the main workload filters across multiple attributes without native indexing, the application must add extra structures, round trips, or services.

### 3.2. Document: Working with a Group of Structured Attributes

**Idea:** a document holds fields, nested objects, and arrays; the unit of read/write is typically tied to the document.

~~~json
{
  "productId": "P-100",
  "name": "Water bottle",
  "attributes": {
    "material": "steel",
    "volumeMl": 500,
    "colors": ["blue", "black"]
  }
}
~~~

**Fits when:**

- Attributes are nested and vary across object types.
- Parts of an entity are usually read or updated together.
- Queries target fields inside documents via supported indexes.
- Embedded data has bounded size and matching lifecycle.

**What to verify:**

- Do indexes on nested fields, arrays, composite filters, and sorts satisfy real queries?
- What are document size limits and the cost of updating large documents?
- How strongly are single-document atomic updates and multi-document transactions guaranteed?
- Could arrays grow unboundedly or become write-contention hotspots?
- How do cross-collection lookups work and what do they cost?

**Embedding is not always better than referencing.** Embedding a bounded list of line items is often convenient; embedding millions of comments into an article document turns size, pagination, and write contention into severe problems.

### 3.3. Wide-Column / Partitioned-Row: Grouping Data by Key and Access Order

**Idea:** design data around a partition key and clustering/sort keys; rows are organized to serve queries by key group and sort order.

~~~text
partition key: (tenantId, customerId, monthBucket)
sort key:      (createdAt DESC, orderId)
data:          orderId, status, total
~~~

**Fits when:**

- The query set is relatively well-defined upfront.
- Many related records must be fetched within a specific partition and order.
- High write throughput distributes well across partition keys.
- Dedicated tables or copies can be designed for critical query patterns.

**What to verify:**

- Are queries without the partition key efficiently supported?
- Could partitions grow oversized or hot?
- Are multiple tables duplicating the same data required for multiple access paths?
- What limits apply to conditional writes, cross-partition transactions, and secondary indexes?
- Adding buckets/shards helps writes, yet how much harder do multi-partition reads become?

The *wide-column* label does not guarantee identical syntax, transaction models, or partition limits across systems. For some products, key design matters far more than the model family name.

### 3.4. Graph: Relationships and Traversals as Primary Access Targets

**Idea:** represent vertices, edges, and properties; queries focus on how entities connect to one another.

~~~text
(User U-10) --FOLLOWED_BY--> (User U-11)
(User U-11) --LIKES-------> (Product P-100)
(Product P-100) --IN_CATEGORY--> (Category C-2)
~~~

**Fits when:**

- Core queries traverse multi-hop relationships, such as friends of friends or connected clusters.
- Traversal depth or direction varies per question.
- Answers depend on connection topology, not merely simple attribute filters.

**What to verify:**

- How many hops do queries traverse, and how high is the branching factor?
- Do vertices with massive edge counts (*supernodes*) create hotspots?
- How is the graph partitioned, and how many network hops cross machines?
- Are aggregations and ID lookups efficient?
- Must multiple vertices/edges update transactionally?

Do not conclude “the app has customer–order relationships so it needs a graph.” Almost every app has relationships; a graph becomes a serious candidate only when **relationship traversal is the central workload**.

### 3.5. Other Capabilities: Search, Time-Series, Vector, Analytics

Many workloads fall outside the four classic labels:

| Capability | Typical query shape | What to verify |
|---|---|---|
| **Full-text search** | Keyword text search, relevance, ranking | Tokenization, language handling, index refresh lag, tenant filters |
| **Time-series** | Readings by device and time window; downsampling | Ingest rate, retention, bucketing, compression, range queries |
| **Vector / similarity search** | Items nearest to an input embedding | Recall/latency, metadata filters, embedding updates, model versions |
| **Columnar analytics / OLAP** | Wide row scans, attribute grouping, large aggregations | Scan cost, compression, batch/stream ingest, freshness |
| **Spatial / geospatial** | Nearby points, within polygon, distance queries | Spatial indexes, cell granularity, post-query exact filtering |

These may be **separate storage engines**, **specialized data models**, or **features inside an existing database**. Distinguish “needing query capability X” from “requiring a brand-new database labeled X.”

## 4. Why Labels Are Insufficient: One Product Can Have Many Capabilities

Three sources of confusion arise when choosing technology from labels:

1. **A model family only describes the design center.** A document database may offer search indexes, aggregations, or references. A key–value store may support structured data types and atomic operations. Concrete capabilities vary by product.
2. **Marketed capabilities have boundaries.** “Supports transactions” varies in item count, isolation, region scope, size limits, and cost. “Supports indexes” does not reveal which filter/sort combinations work well.
3. **Access paths determine physical behavior.** Under the same document label, a design querying exact keys with right indexes runs smoothly; one scanning most of a collection on every request fails under load.

For example, given two systems both called document databases, when you need:

~~~text
Retrieve the 20 newest orders of tenant T-1, customer C-7,
status CONFIRMED, paginated after timestamp K
~~~

you must answer at the concrete product level:

- Is there an index matching both filters and sort order?
- How does index key order affect the query and selectivity?
- Does the query target one partition or fan out across many partitions?
- Does the cursor maintain stable ordering when multiple orders share a timestamp?
- How many index writes does a single status update trigger?
- Are reads guaranteed to see the latest write, or do replicas/indexes lag?

Only after answering these questions can you meaningfully compare two options.

**Evaluate based on verified behavior and limits of the DBMS under your target deployment configuration**, rather than labels, marketing, or toy demos with a handful of records.

## 5. Modeling Data Around Access Patterns

### 5.1. One Business Entity May Need Multiple Representations

For orders, an authoritative source model might be:

~~~json
{
  "tenantId": "T-1",
  "orderId": "O-1042",
  "customerId": "C-7",
  "createdAt": "2026-11-14T08:00:00Z",
  "status": "CONFIRMED",
  "items": [
    {"sku": "SKU-1", "quantity": 2, "unitPrice": 150000},
    {"sku": "SKU-7", "quantity": 1, "unitPrice": 230000}
  ],
  "total": 530000,
  "version": 3
}
~~~

If the detail screen knows **tenantId + orderId**, reading one document by key is a clean path. Yet to display **a customer's 20 newest orders**, the application needs an index or a specialized dataset:

~~~text
OrdersById
  key = (tenantId, orderId)
  value = fullOrder

OrdersByCustomer
  partition = (tenantId, customerId, monthBucket)
  sort = (createdAt DESC, orderId)
  value = { orderId, status, total }
~~~

**OrdersByCustomer** is a *read model* serving list queries, not necessarily the authority for status mutations. When order status changes, this copy must also be updated via internal indexes, matching transactions, or an event pipeline.

Maintaining extra copies lowers read cost in some workloads while increasing:

- Storage footprint and write cost.
- Places to monitor for stale or missing data.
- Migration, deletion, and recovery effort.
- Risk of users seeing stale status under asynchronous updates.

**A data model optimized for one query may shift costs onto other queries and operations.**

### 5.2. Embed or Reference? Base It on Lifecycle and Update Boundaries

Compare two relationship types:

**Order → line items.** Line items are typically read with the order, bounded in size, and must preserve purchase-time prices. Embedding inside the order document can be very convenient.

**Product → millions of views.** View events grow continuously, are queried chronologically or analytically, and are never all needed when displaying a product page. Embedding all views inside the product document bloats the document and causes heavy write contention. Storing events separately keyed by **productId + timeBucket + eventId** or sending them to an ingest/analytics system is far more sensible.

| Criterion | Prefer embedding when… | Prefer referencing / splitting when… |
|---|---|---|
| Read pattern | Parts are nearly always fetched together | Parts are read, filtered, and paginated independently |
| Size | Small or strictly bounded | Unboundedly growing or very large |
| Updates | Shared lifecycle, atomic updates needed | Multiple independent writers |
| Relationships | Sub-part clearly belongs to one owner | Many owners reference shared data |
| Snapshots | Historical snapshot must stay immutable | Shared master data updates centrally without mass duplication |
| Contention | Low contention on one document | Heavy concurrent writes hitting one hot document |

There is no universal rule like “in NoSQL embed everything” or “always normalize.” The decision follows directly from actual operations.

### 5.3. Choose Partition Keys by Load Distribution, Not Field Names

Suppose event data uses the key:

~~~text
partition key = tenantId
sort key = timestamp
~~~

For tenants with even load and bounded volume, tenant-scoped queries are convenient. Yet if the largest tenant drives 70% of traffic, that key becomes a hotspot.

An alternative:

~~~text
partition key = (tenantId, dayBucket, shardNo)
sort key = (timestamp, eventId)
~~~

Adding day buckets and shards spreads writes, yet querying a week of history must touch multiple buckets/shards and merge results. You must design cursors, global ordering, and shard-count evolution.

Thus, model selection does not stop at “wide-column vs. document”; even within the same product, a **different partition key strategy** can make a bigger difference.

## 6. Business Invariants and Transactions Determine Data Boundaries

A common design mistake is picking storage locations for every entity first, and only thinking about multi-entity updates afterward.

### 6.1. Contended Inventory Case

Suppose **SKU-1** has 5 units left; two buyers simultaneously order 4 and 3 units. If both processes read “5 available” and subtract in application code, total reserved stock can exceed real inventory.

Safe stock reservation requires rules like:

~~~text
reserve(sku, quantity, reservationId):
    if reservationId has been processed:
        return priorResult

    atomically, if available >= quantity:
        available = available - quantity
        register reservationId and quantity
        return RESERVED

    return INSUFFICIENT_STOCK
~~~

This is **business-level pseudocode**, not a universal database API. Checking availability and decrementing stock must be protected within an atomic boundary genuinely supported by the DBMS. If reservations live in another record, ensure an appropriate mechanism or redesign the representation.

This can be implemented via **conditional updates**, **compare-and-set**, supported-scope transactions, or a different inventory ownership structure. First lock down the **invariant** “never reserve beyond available stock,” then check whether the product has mechanisms to enforce it.

### 6.2. One Document Is Not Always One Complete Business Operation

Orders and inventory may sit across two boundaries:

~~~text
Order(O-1042)
    status = PENDING
    items = [...]

Inventory(SKU-1)
    available = 5
~~~

Creating an order and reserving stock are two operations requiring coordination. You cannot assume a **single-document transaction** automatically protects both **Order** and **Inventory**.

Handling options include:

- **Multi-item transactions** if the DBMS supports the required scope, isolation, and cost for your workload.
- **Sagas** with states PENDING, RESERVED, CONFIRMED, CANCELED, paired with compensating actions on failure.
- **Outbox / event log** atomically attached to the source update to reliably emit downstream work, paired with idempotent consumers.

Choosing a saga means accepting intermediate states, retries, timeouts, reconciliation, and compensation. A screen may show PENDING while stock is being reserved; the UI and API must represent that state accurately.

### 6.3. Read Consistency Is Not Write Atomicity

Keep three properties distinct:

- **Atomicity:** changes within a transaction either all take effect or none do.
- **Isolation and concurrency control:** whether concurrent writes can cause lost updates, write skew, or other anomalies, and how they are prevented.
- **Read consistency:** whether queries read freshly written data, a snapshot, or stale data from replicas/indexes.

A system with atomic single-key writes that reads from a lagging replica can still serve stale results. A system with multi-document transactions lacking a matching index can still serve list queries far too slowly. **The model must satisfy both correctness and access paths.**

### 6.4. There Is No “Free” Transaction

Whenever an operation touches multiple keys or partitions, ask:

1. Does the system support transactions at that exact scope?
2. What are the isolation level and conflict behavior?
3. What are the limits on item count, size, and transaction duration?
4. Are cross-region transactions feasible within latency budgets?
5. When a client times out, how does it determine whether the transaction committed?
6. Are retries safe without repeating side effects?

Do not decide based on an “ACID” checkbox on a feature sheet. Concrete limits directly dictate how aggregates and partitions must be split.

## 7. Comparing Models by Need Category

The following table is a **question-oriented decision guide**, not an absolute ranking. A product with the right indexes, transactions, query engine, or extensions can handle patterns outside its label's textbook niche.

| Dominant need | Candidates worth evaluating | What must be proven |
|---|---|---|
| Lookup by known key, predictable latency | Key–value, document, systems with fast primary-key lookup | p95/p99 by value size, hot keys, TTL, and consistency |
| Read/write a nested entity | Document or matching aggregate store | Document size limits, atomic updates, indexes, growth bounds |
| Ordered list by a grouping key | Wide-column / partitioned-row, document with compound index | Partition/sort keys, cursors, pagination, key skew |
| Variable multi-hop relationship traversal | Graph or specialized relational projection | Traversal depth and breadth, supernodes, partitioning cost |
| Time-ordered event ingestion | Time-series, wide-column, log/event store | Write rate, retention, bucketing, time-range scans |
| Free-text search | Search engine / index or DB with full-text index | Relevance, language analyzers, index lag, permission filters |
| Large aggregations over many rows | Analytical/columnar engine, precomputed projections | Scan cost, ingest lag, backfills, required freshness |
| Embedding nearest-neighbor lookup | Vector index / search | Recall, latency, metadata filters, index updates |
| Flexible multi-condition queries | Document / relational / search per index and planner | Index coverage, selectivity, sorting, pagination, write cost |
| Multi-entity transactions with strict invariants | System with matching transactions; remodel aggregates | Isolation, transaction scope, contention, and operations |

**Note:** SQL/relational is also a valid candidate whenever workloads require flexible joins, multi-entity constraints, or complex transactions. Studying NoSQL does not mean every problem requires NoSQL. Sometimes the least complex solution is keeping an existing system that already meets requirements.

## 8. Case Study: One Application, Different Workloads

Returning to our sales platform: it handles **orders, products, behavioral history, recommendations, and reports**. Rather than picking one label upfront, we analyze each workload.

### 8.1. Orders: Aggregate by orderId

**Need:** fast order-detail reads; line items and totals consistent at creation; purchase-time prices preserved.

**Candidate design:** an order document containing line items; key **tenantId + orderId**. Detail screens read directly. An index or **OrdersByCustomer** read model can serve lists.

**What to verify:** could documents hit size limits, how does versioning protect concurrent order updates, and do list indexes fit sorting/pagination?

**Why not choose just for JSON:** if line-item lists grow unboundedly or concurrent processes must update individual lines independently, embedding all lines in one order document may no longer fit.

### 8.2. Inventory Reservation: Atomic Write Boundary per SKU

**Need:** concurrent buyers must never drive stock negative; retried requests must not decrement twice.

**Candidate design:** an authoritative inventory record per SKU with conditional updates and idempotent `reservationId`; or transactions when multiple SKUs must be reserved together.

**What to verify:** flash-sale contention, hot-SKU throughput, deduplication mechanics, expiration states, and reconciliation.

**Why not choose by label:** key–value, document, or other models can all work if writes execute within the right atomic boundary. What decides is proven concurrency correctness.

### 8.3. Behavioral History: Time Partitioning and Retention

**Need:** continuous ingestion of **view**, **click**, and **add_to_cart** events; recent history per user; daily rollups; deletion or archiving after retention expires.

**Candidate design:**

~~~text
Event:
  tenantId
  eventId
  userId
  eventType
  timestamp
  productId

Partition / access path candidate:
  (tenantId, userId, dayBucket) + (timestamp, eventId)
~~~

If the main workload is global reporting and massive ingest, an event stream feeding an analytical store may be better than sharing the transactional order path.

**What to verify:** peak ingest rate, hot users/tenants, scan ratios, retention, compression, backfills, and index overhead.

### 8.4. Product Recommendations: Relationships, Precomputation, and Online Queries

**Need:** suggest similar or frequently co-purchased items; relationships might include:

~~~text
User --> VIEWED --> Product
User --> BOUGHT --> Product
Product --> IN_CATEGORY --> Category
Product --> SIMILAR_TO --> Product
~~~

At least three approaches exist:

1. Compute recommendations in batch and store **RecommendationsByUser(userId)** for fast key-based API reads.
2. Use a graph when business rules need flexible online multi-hop traversals.
3. Use vector similarity when semantic embedding proximity dominates, paired with permission and metadata filters.

The exact same “recommendations” feature can use different serving models. If the API simply needs 10 precomputed suggestions in milliseconds, a key–value/document read model can serve well even if offline computation uses graphs or vectors.

**What to verify:** online traversal hops, recommendation refresh latency, recall/quality, tenant quotas, and pipeline operability.

### 8.5. Reporting: Separate Analytics from the Transactional Path When Needed

**Need:** monthly revenue totals by region, sales channel, and status; reading many months of data.

If every report scans millions of transactional documents, fetches full payloads, and aggregates in app code, it can overload the cluster and slow down checkout.

Options include:

- Daily tenant-scoped summary tables updated from order events.
- Analytical/columnar engines built for wide scans and aggregations.
- Materialized views if supported by the DB with acceptable freshness.

This does not mean every small app needs a data warehouse. At small scale, an aggregation over a proper index may suffice. **Scale and SLOs dictate when to separate.**

### 8.6. Data-Flow Diagram Driven by Needs

~~~mermaid
flowchart TD
    API["Transactional API"]
    API --> O["OrdersById<br/>Order details"]
    API --> I["InventoryBySku<br/>Conditional update"]
    O --> EVT["Change events with durable publishing"]
    EVT --> OC["OrdersByCustomer<br/>Order list"]
    EVT --> AN["Analytics / aggregation<br/>Revenue"]
    EVT --> BE["Behavioral events / recommendations"]
    BE --> REC["RecommendationsByUser<br/>Fast read serving"]
    API --> OC
    API --> REC
~~~

This diagram shows **data roles**, not necessarily six separate products. One system may fulfill multiple roles; multiple systems may also collaborate. Whenever events must fire after source data commits, design an outbox, CDC, or equivalent mechanism rather than assuming two independent writes always succeed together.

## 9. The Real Cost of a Model Choice

Evaluating purely on single-query speed is insufficient. Many designs trade read cost for writes, storage, operational complexity, or stale-data risk.

### 9.1. Read Amplification and Write Amplification

**Read amplification:** to answer one request, how many records, index entries, partitions, and network round trips must the system perform?

For example, finding the 20 newest orders:

- Index matching key and order: reads a narrow index slice and the required documents.
- No suitable index: may scan huge numbers of orders, then filter and sort.
- Sharded data: may read many shards, merge, and paginate.

**Write amplification:** how many actual writes does one business change trigger?

Confirming one order may update the source record, a status index, a customer index, an event log, and a read model. Without measuring, an “ultra-fast read” design can spike write throughput and cloud bills.

### 9.2. A Conceptual Cost Formula

~~~text
Approximate total operational cost
  query read and compute cost
  + write and index maintenance cost
  + storage for base data, replicas, and indexes
  + network transfer and replication
  + backups, restores, monitoring
  + sync, migration, and incident engineering effort
~~~

This is a comparison framework, not a vendor billing formula. Data models must be evaluated on **total system cost**, not isolated local read speed.

### 9.3. Hot Keys, Hot Partitions, and Data Skew

Suppose one tenant drives 70% of writes, funneling all its events into one partition key. Even with spare cluster capacity, that hot partition hits throughput caps or latency spikes.

Mitigations include time buckets, sharding, or isolating large tenants onto dedicated resources. Every change adds trade-offs: tenant-wide queries must merge across partitions, and data migration and pagination become more complex.

Therefore, evaluate models under **realistic load skew**, not just flat requests/second.

### 9.4. Consistency and Replicated Data

If order lists update asynchronously from the source, a user may successfully place an order yet not immediately see it in their history. That can be **projection lag**, not necessarily lost data.

Specify:

- Which screens require **read-your-writes**?
- Which data may lag, and by how much at most?
- How do you detect missing records in read models?
- If events arrive duplicated or out of order, do consumers enforce idempotency / version checks?
- After restoring from backups, is there a projection-rebuild mechanism?

Read-model consistency is a **product and operational requirement**, not merely an attribute of the NoSQL label.

## 10. Team Skills and Operations Are Also Model-Selection Criteria

A model may look ideal on paper yet mismatch the team's operational capacity. For instance, adopting a dedicated graph database for a rarely used relationship report adds ongoing security, backup, monitoring, CI/CD, upgrade, and on-call burden.

Practical questions:

| Aspect | What to specify |
|---|---|
| **Operations** | Managed vs. self-hosted; handling failovers, upgrades, scaling |
| **Reliability** | Backup/restore, RPO/RTO, replication, chaos testing node/region loss |
| **Security & tenancy** | Per-tenant permissions, data controls across indexes, caches, exports |
| **Observability** | p95/p99, hot partitions, throttling, conflicts, index lag |
| **Schema evolution** | Backfills, versioning, growing document sizes, changing partition keys |
| **Data residency** | Allowed regions, replicas, logs, backups, retention policies |
| **Cost & staffing** | Team fluency, documentation, training, long-term maintenance |

If an existing database's indexes satisfy the workload, that can be far simpler than adding a specialized store. Conversely, if a core workload cannot sustainably meet SLOs on the current system, splitting out a dedicated read model or specialized store brings clear benefits.

### 10.1. Avoid Forcing One Database Everywhere by Inertia

Using one technology helps operations: fewer connections, fewer systems to monitor, less syncing. Yet cramming full-text search, analytics, graph traversals, and OLTP onto one access path can make every model hard to tune.

**Polyglot persistence** uses multiple stores matched to each need; it carries its own costs:

- Syncing and handling missing or lagging data.
- Defining the authoritative source of truth.
- Propagating deletes/updates across all projections.
- Enforcing tenant permissions and sensitive-data policies across stores.
- Operating multiple technologies, backups, and versions.

Do not adopt polyglot persistence just for shiny labels. Each added store must serve a requirement important enough to justify its coordination overhead.

## 11. Selection Workflow Applicable to Real Projects

### Step 1: Inventory Access Patterns and Priorities

From users, APIs, and background jobs, document each operation:

~~~text
Operation:
Input keys:
Filter / sort / pagination:
Result size:
Read or write frequency:
Peak and skew:
Consistency requirement:
Latency SLO:
Data growth / retention:
~~~

Do not list only APIs. Ingestion jobs, syncs, searches, reports, and cleanups often drive the majority of load.

### Step 2: Diagram Data and Invariants

Identify entities, relationships, keys, and authoritative sources; mark mutations requiring atomicity. Flag bounded one-to-many, unbounded one-to-many, and many-to-many relationships.

Example:

~~~text
Order --contains--> OrderItem (usually bounded)
Customer --places--> Order (can grow unboundedly)
OrderItem --references--> Product (shared)
Inventory --tracks--> SKU (contended updates)
User --interactsWith--> Product (high-volume, fast-growing events)
~~~

This is the business model; no commitment to document, graph, or wide-column is needed yet.

### Step 3: Propose Two or Three Physical Data Options

You do not need to prototype every product. For each candidate, sketch:

- Primary key, partition key, sort key.
- Indexes and read models.
- Number of write targets on create/update/delete.
- Atomic operations or workflows protecting invariants.
- Queries requiring scans, fan-out, or multi-hop traversals.
- Tenant partitioning, retention, and recovery.

If any query lacks a clear access path, refine the model before benchmarking.

### Step 4: Build a Trade-Off Matrix

Example for “customer order history”:

| Criterion | A: Document + index | B: Customer-keyed table / read model | C: Key-only orders + scan |
|---|---|---|---|
| Latest orders by customer | Depends on index/filter/sort | Can optimize by key and ordering | May scan huge amounts of data |
| Extra cost on order write | Index maintenance | Extra copy / projection write | Minimal extra writes |
| List freshness | Depends on index semantics | Synchronous or asynchronous by design | Reads source directly |
| Growth and hot tenants | Check partitioning/indexes | Design buckets/shards and fan-out | Scan cost grows rapidly |
| Operational effort | Manage indexes | Manage events/rebuilds/reconciliation | Simple initially, risky at scale |

This table does not declare A or B an automatic winner. It frames hypotheses to test.

### Step 5: Verify Capabilities of the Concrete DBMS

Read documentation for the **exact version, configuration, and deployment mode**. Items to confirm typically include:

1. Do queries/indexes actually support the required filters, sorts, and pagination?
2. Limits on record size, partitions, transactions, and throughput?
3. Post-write consistency, replica mechanics, index updates, and failover?
4. Atomic conditional updates, compare-and-set, isolation under concurrency?
5. Partitioning mechanics, auto-scaling, throttling, and hot partitions?
6. Backup/restore, schema changes, data export, and migration?
7. Region/data placement, security, and billing model?

**Never base a design on an unverified product feature.** Features sharing the same name can carry very different constraints.

### Step 6: Run a Proof of Concept with Representative Load

A minimal PoC should exercise operations A1–A6 with realistic data sizes and distributions:

- Populate enough tenants and records to expose index/partition issues.
- Simulate hot users or SKUs, not merely uniform random keys.
- Run key lookups, paginated list queries, and contended updates concurrently.
- Measure **p50, p95, p99**, throughput, errors/throttling, CPU/I/O, request units, or equivalent metrics.
- Test retries, timeouts, duplicate requests, failovers, and replica lag.
- Estimate storage and write amplification from indexes, read models, and backups.

A benchmark inserting 1,000 records, reading one ID, and reporting “2 ms” proves nothing for hundreds of millions of records and multi-tenant skew.

### Step 7: Document Decisions with Review Triggers

Example:

~~~text
Decision:
  Use an Order document keyed by (tenantId, orderId);
  add a read model keyed by (tenantId, customerId, createdAt)
  if existing indexes fail to meet SLO A2.

Assumptions:
  Each order has a bounded number of line items.
  The system supports atomic operations within the Order boundary.
  Order history may lag up to the agreed threshold.

Watchpoints:
  Order-detail p99, order-list p99, index/projection lag,
  write conflicts, hot tenants, and write cost.

Review triggers:
  SLO breaches, a tenant exceeding load thresholds,
  changes in transactional or storage requirements.
~~~

A strong decision records **why it is right today and when to revisit it**, rather than treating a technology label as permanent dogma.

## 12. Decision Tree: Starting from Questions

The diagram below guides need-based questioning. It **does not replace product comparisons**, since a single system may satisfy multiple branches.

~~~mermaid
flowchart TD
    W["Which workload matters most?"] --> Q{"Primary query?"}
    Q -->|Primary key known| KV["Evaluate key–value / primary-key lookup"]
    Q -->|Read nested aggregate| DOC["Evaluate document / aggregate"]
    Q -->|Ordered list by group and time| COL["Evaluate partition + sort/index"]
    Q -->|Multi-hop link traversal| GRAPH["Evaluate graph / traversal"]
    Q -->|Search, vector, heavy aggregation| SPEC["Evaluate specialized index or engine"]
    KV --> C["Verify invariants, consistency, partitioning, SLOs"]
    DOC --> C
    COL --> C
    GRAPH --> C
    SPEC --> C
    C --> P{"Meets real-world bounds?"}
    P -->|Yes| TEST["PoC with representative load and failures"]
    P -->|No| ALT["Adjust access path, model, or candidate"]
    ALT --> Q
    TEST --> DEC["Select option with acceptable cost/operations"]
~~~

In practice, a system often has **multiple equally critical workloads**. Apply the workflow to each workload, then decide between one system with multiple indexes/read models versus multiple specialized systems.

## 13. Common Mistakes When Choosing by Label

### 13.1. “If it uses JSON, pick a document database”

JSON is a common API wire format, not a storage requirement. The same JSON can live in documents, key–value values, relational rows, or event streams. Focus on **read/write patterns** and invariants rather than payload syntax.

### 13.2. “If there are relationships, pick a graph database”

Every domain has relationships. Graphs shine when **link traversal** is central; fetching orders by `customerId` can be simpler with an index or key partitioning.

### 13.3. “Wide-column scales infinitely just by adding machines”

Scalability still depends on partition keys, write distribution, node limits, replication, and query patterns. One hot key can bottleneck even when the cluster has spare capacity.

### 13.4. “Document databases are schemaless”

Applications still rely on data contracts, validation, indexes, and compatibility rules. Adding fields or changing shapes leaves old and new records coexisting; migration and backfill strategies are still required.

### 13.5. “NoSQL never supports transactions”

Transaction capabilities vary by product and configuration. Some systems support multi-record transactions; others focus on single-record/single-partition atomicity. Check exact scope and semantics.

### 13.6. “Picking a multi-model technology solves everything”

A feature-rich product is not automatically optimal along every access path. Benchmark graph traversals, full-text search, aggregations, or transactions separately against realistic data.

### 13.7. “Adding indexes has no downsides”

Indexes increase write cost, storage footprint, and maintenance; they can slow bulk imports or high-churn updates. A low-selectivity index sometimes fails to speed up queries at all.

### 13.8. “If one workload is fast, the whole system is fast”

ID lookups may fly while sorted lists, pagination, hot SKUs, or reporting aggregations bottleneck. Evaluate all read/write paths side by side under load.

### 13.9. “Focus on queries now, worry about operations later”

A design spawning too many projections can be painful to reconcile and recover. Multi-region setups can create conflicts, spike replication costs, or violate data-residency policies. Operations are part of data modeling.

### 13.10. “Once a database is chosen, never revisit the model”

Workloads evolve with scale and new features. One tenant's growth or a new query pattern may demand changing partition keys, adding projections, splitting workloads, or changing stores. Decisions should include review triggers.

## 14. Practice Exercises

### Exercise 1. Comments Under Articles

A platform hosts many articles, some receiving millions of comments. Users typically view the 20 newest comments; authors can delete individual comments. Initially, the team proposes embedding all comments inside each article document because “documents fit nested data.”

Do the following:

1. List access patterns and document-growth risks.
2. Propose a partition/sort key to paginate comments.
3. Describe the hot-key impact of viral articles.
4. Distinguish correctness of comment deletion from comment-counter lag.

### Exercise 2. Friend Recommendations

A social app wants to find “friends of friends not yet connected to the current user,” prioritizing people with the most mutual friends. Average users have a few hundred connections, while some accounts have millions of followers.

Do the following:

1. Evaluate pros/cons of online graph traversal vs. precomputing recommendation sets.
2. Describe how supernodes affect queries.
3. Identify when relational tables/indexes also suffice.
4. Design a benchmark covering traversal depth and fan-out.

### Exercise 3. Sessions and Attribute Search

A system stores sessions by **sessionId**, yet operations needs to “find all expired sessions of a user,” paginated by time. The team proposes key–value because “reads are super fast.”

Do the following:

1. Identify the primary access path and the new access path.
2. Propose indexes, secondary key sets, or TTL mechanisms matching each requirement.
3. Explain how to clean up auxiliary entries when sessions expire or are revoked.
4. Clarify why fast `sessionId` lookups do not automatically solve `userId` queries.

### Exercise 4. Flash Sale

A ticketing app runs a single event receiving tens of thousands of requests/second with limited ticket inventory. The team proposes randomly sharding stock counts across shards so “distributed NoSQL handles it automatically.”

Do the following:

1. State the invariant that total reserved tickets must never exceed real inventory.
2. Propose a quota or controlled bucket-allocation mechanism.
3. Identify retry/idempotency issues and refunds when holds expire.
4. Describe how to measure throughput, conflict rate, and correctness before launch.

### Exercise 5. Reporting on a Transactional Database

A system stores 500 million orders; end-of-day jobs require revenue totals by region, category, and sales channel. Running an aggregation directly on the checkout store causes checkout p99 latency to spike.

Do the following:

1. Distinguish OLTP and OLAP workloads in this scenario.
2. Propose precomputed aggregations, read models, or a dedicated analytical store.
3. Explain how to sync changes, backfill, and reconcile figures.
4. Determine the true required data freshness to choose between batch and streaming.

### Exercise 6. Reading Product Feature Sheets

Two vendors both advertise “document model,” “ACID transactions,” “global replication,” and “automatic scaling.” Build a technical questionnaire for each vendor covering: transaction scope, isolation, replica consistency, compound filter/sort indexes, hot partitions, record limits, backups, data residency, and pricing.

Do not answer by guessing “which label is better.” For every proposal, state clearly **which path queries take**, **which mechanism protects invariants**, **where hot spots can emerge**, and **which metrics will validate the outcome**.

## 15. Checklist Before Finalizing a NoSQL Model

| Question | Expected evidence |
|---|---|
| Are dominant workloads documented? | Access pattern list with keys, frequencies, p95/p99 targets, and payloads |
| Are business invariants explicit? | Transaction boundaries, concurrent updates, and idempotency |
| Does every critical query have an access path? | Primary key, partition/sort key, indexes, read models, or traversals |
| Could data skew create hot keys? | Sample data and skew measurements across tenants/users/SKUs |
| Are secondary write and storage costs calculated? | Indexes, projections, replicas, logs, and backups |
| Are freshness requirements agreed upon? | Read-your-writes, replica/index lag, projection SLA/SLO |
| Are product capabilities verified? | Exact version docs and PoC testing critical limits |
| Can data be recovered and migrated? | Backup/restore drills, projection rebuilds, migration plan |
| Are per-tenant and regional operations covered? | Quotas, permissions, data placement, metrics, and runbooks |
| Does the decision include review triggers? | Thresholds for SLOs, load, cost, or changing business rules |

---

**Conclusion:** A well-grounded NoSQL model choice starts from **workload, invariants, access paths, and operability**, and only then checks concrete product guarantees and limits. Key–value, document, wide-column, graph, and specialized models are tools for specific sets of needs; their names never substitute for key design, load measurement, correctness protection, and testing on representative data.
