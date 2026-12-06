# Partition Keys, Clustering Keys, and Model-Supported Queries

## 1. The Cassandra Mindset: Start with Queries, Not an ERD

Suppose a Java service must serve these requirements:

1. Fetch the **20 most recent events** for order `O-1024` belonging to tenant `T-01`.
2. Fetch events for that order **within a time range**.
3. Look up an event by its **unique ID**.
4. List the **newest orders for a customer** by month.
5. Find all `PAYMENT_FAILED` events across the entire system.

In a relational database, you might design a fairly normalized table and add indexes for each query. With **Apache Cassandra**, the right starting point is usually **query-first modeling**: each table is designed to efficiently serve one specific *query shape* or small family of shapes. This is because Cassandra distributes rows by **partition key**, while **clustering columns** order rows *within the same partition*. There is no global order across all partitions.

This lesson belongs to the **Cassandra Foundations** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module. The module explores Java access to NoSQL models—document (MongoDB), key–value (Redis), wide-column (Cassandra), and graph (Neo4j)—covering drivers, indexing, reads/writes, consistency, transactions, scaling, and error handling. The focus here is **partition keys, clustering keys, and the queries that the chosen keys actually support**; other stores appear to clarify data-source ownership and read-model responsibilities.

**After this lesson, you will be able to:**

- Distinguish **CQL primary key**, **single/composite partition key**, **clustering column**, and **regular column**.
- Read `PRIMARY KEY (a,b,c)` vs. `PRIMARY KEY ((a,b),c)`, identifying data placement and read ordering.
- Write `CREATE TABLE`, `INSERT`, and `SELECT` suited for partition-based, clustering-prefix, and range queries.
- Recognize queries requiring wide scans, `ALLOW FILTERING`, fan-out, or a separate read-model table.
- Design bucketing to avoid hot/oversized partitions while understanding the cost of reading across buckets.
- Use Java Driver 4.x to prepare queries, bind parameters, configure consistency/page size, iterate pages, and handle errors.

## 2. Four Concepts to Distinguish

| Concept | Role in CQL | Question it answers |
|---|---|---|
| **Partition key** | Determines partition/token and how data is distributed and replicated | Which **storage group** does the row belong to? |
| **Clustering columns** | Determines remaining row identity and ordering *within a partition* | How are rows **ordered inside the group**? |
| **PRIMARY KEY** | Consists of partition key plus all clustering columns; uniquely identifies a row | How do we identify **one specific row**? |
| **Regular columns** | Hold non-key data | What payload should be returned once a row is found? |

A CQL table has **one PRIMARY KEY definition**, though the partition key may contain **multiple columns**, followed by **multiple clustering columns**. With `PRIMARY KEY ((tenant_id,order_id),event_ts,event_id)`:

- The partition key is the pair **`(tenant_id,order_id)`**.
- The clustering columns in order are **`event_ts`, `event_id`**.
- The full primary key consists of **all four values**; two distinct events on the same order at the same timestamp can still differ by `event_id`.
- Columns like `event_type` and `payload_json` do not directly participate in partition selection or sorting.

~~~mermaid
flowchart TD
    Q["SELECT by tenant_id + order_id"] --> H["Hash partition key → token"]
    H --> N["Replica set / nodes owning token range"]
    N --> P["Partition: T-01 / O-1024"]
    P --> A["event_ts=11:04, event_id=e3"]
    P --> B["event_ts=11:02, event_id=e2"]
    P --> C["event_ts=10:59, event_id=e1"]
    D["Clustering order DESC applies only inside partition"] --> P
~~~

This diagram is a **logical model**, not a fixed physical disk layout. Cassandra uses the partitioner/tokens and replication to determine which replicas store the data. Never assume a partition always resides on just one physical machine; it has replicas determined by replication factor and topology.

## 3. PRIMARY KEY Syntax: Parentheses Define Partition Boundaries

### 3.1. Three Definitions That Look Similar but Behave Very Differently

~~~sql
-- A: one partition per tenant_id; no clustering.
PRIMARY KEY (tenant_id)

-- B: tenant_id is the partition key; order_id and event_ts
-- are two clustering columns.
PRIMARY KEY (tenant_id, order_id, event_ts)

-- C: (tenant_id,order_id) is a composite partition key;
-- event_ts is a clustering column.
PRIMARY KEY ((tenant_id, order_id), event_ts)
~~~

| Definition | Partition key | Clustering columns | Consequence |
|---|---|---|---|
| `PRIMARY KEY (tenant_id)` | `tenant_id` | None | One identifying row per tenant in that table |
| `PRIMARY KEY (tenant_id, order_id, event_ts)` | `tenant_id` | `order_id`, `event_ts` | **All orders of a tenant** share one partition; can grow massive |
| `PRIMARY KEY ((tenant_id,order_id),event_ts)` | `tenant_id + order_id` | `event_ts` | Each **order within a tenant** gets its own partition |

**Classic mistake:** a developer intends to partition by two columns but writes `PRIMARY KEY (tenant_id,order_id,...)` without **double parentheses** for a composite partition key. When a tenant has millions of orders, a partition keyed solely by `tenant_id` can become huge and hot.

### 3.2. Token Hashing Does Not Create Lexicographical Order by Tenant or Order

Cassandra hashes the partition key value using the partitioner to compute a token. Two lexicographically adjacent IDs are **not guaranteed to be adjacent** on the token ring. Consequently, "all orders with order_id from O-100 to O-200" is **not directly supported via a partition-key range scan** the way a range works on a clustering column.

Partition keys work best when you can **specifically identify** a single partition or a small set of partitions to query. The `token(...)` function can serve token-range scans in maintenance jobs or distributed workers, but it is **not a business-range search index**.

## 4. Designing an Order-Event Table

Suppose the business needs order history newest first, with an event ID to deduplicate and distinguish same-timestamp events.

~~~sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    source_version bigint,
    payload_json text,
    PRIMARY KEY ((tenant_id, order_id), event_ts, event_id)
) WITH CLUSTERING ORDER BY (
    event_ts DESC,
    event_id DESC
);
~~~

**Reading the DDL in order:**

1. The pair `(tenant_id,order_id)` identifies **one partition**. Orders with identical IDs across different tenants remain isolated.
2. `event_ts` is the first clustering column, sorted **descending**.
3. `event_id` is the second clustering column; it differentiates rows at the same timestamp and yields deterministic ordering on ties.
4. `event_type`, `source_version`, and `payload_json` are regular columns. You cannot filter on them efficiently **just because they are declared in the table**.
5. `timestamp` has millisecond precision in BSON/CQL timestamp-style; `event_id uuid` serves as an independent tie-breaker—**never implicitly assume a random UUID reflects creation time**.

In Cassandra, key definitions and clustering order must be right **before loading data**. Changing the primary key or `CLUSTERING ORDER BY` later generally requires a **new table + migration**, not a simple column-option alteration.

### 4.1. Sample Data

~~~sql
INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id,
     event_type, source_version, payload_json)
VALUES (
    'T-01', 'O-1024', '2026-11-29T11:04:00Z',
    00000000-0000-4000-8000-000000000003,
    'OrderPaid', 3, '{"status":"PAID"}'
);

INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id,
     event_type, source_version, payload_json)
VALUES (
    'T-01', 'O-1024', '2026-11-29T11:02:00Z',
    00000000-0000-4000-8000-000000000002,
    'OrderCreated', 2, '{"status":"PENDING"}'
);
~~~

These UUIDs and timestamps are illustrative. In a real system, `event_id` must be generated stably from the **event's identity** before publishing/retrying; if retries mint new IDs, one event becomes two rows, duplicating the timeline.

## 5. Queries This Table Design Supports Well

### 5.1. Listing the Newest Events in a Partition

~~~sql
SELECT event_ts, event_id, event_type, source_version
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
LIMIT 20;
~~~

This is the **primary query shape**: specify the entire composite partition key, read in declared clustering order, and stop after 20 matching rows. Without a limit, or if the partition accumulates large amounts of data/tombstones, cost can still grow significantly.

### 5.2. Reading Within a Time Range for One Order

~~~sql
SELECT event_ts, event_id, event_type
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
  AND event_ts >= '2026-11-01T00:00:00Z'
  AND event_ts <  '2026-12-01T00:00:00Z';
~~~

Because the partition is pinned, a range predicate on the **first clustering column** `event_ts` selects a contiguous slice within the partition. This is exactly the query pattern to plan for when choosing clustering keys.

### 5.3. Reading One Exact Event by Full Key

~~~sql
SELECT event_type, payload_json
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
  AND event_ts = '2026-11-29T11:04:00Z'
  AND event_id = 00000000-0000-4000-8000-000000000003;
~~~

This statement specifies the entire PRIMARY KEY. If an API **only knows event_id** without tenant/order/time, this table **has no direct lookup path by event_id**. A separate `event_by_id` table may be needed if that query is important.

### 5.4. Ordering by Clustering Order

~~~sql
SELECT event_ts, event_id, event_type
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
ORDER BY event_ts DESC, event_id DESC
LIMIT 20;
~~~

Under this design, the ordering matches the declared clustering order. Cassandra supports forms of `ORDER BY` **constrained by the defined clustering columns, sequence, and direction**; it does not allow arbitrary sorting on any regular column like a general-purpose SQL reporting engine.

## 6. Query Matrix: Is There an Access Path?

For `order_events_by_order`:

| Requirement | Example predicate | Assessment | Solution |
|---|---|---|---|
| 20 newest events of an order | `tenant_id=? AND order_id=? LIMIT 20` | **Good** | Single-partition read in clustering order |
| Events in a month for an order | Full partition key + `event_ts` range | **Good if partition size is managed** | Bounded clustering range scan |
| Find event by full key | Partition + `event_ts=? AND event_id=?` | **Good** | Direct primary-key access |
| Only tenant, no order ID | `tenant_id=?` | **Incomplete composite partition key** | Table keyed by tenant/bucket or bounded partition set |
| Only order ID | `order_id=?` | **Missing tenant scope** | Must know tenant or add controlled lookup |
| Find all `OrderPaid` events | `event_type=?` | **Not directly supported by these keys** | Design table by event type/bucket; evaluate SAI per case |
| 20 newest events system-wide | `ORDER BY event_ts DESC LIMIT 20` | **No global order across partitions** | Separate read model, bounded top-k fan-out |
| Sort by payload/amount | `ORDER BY payload_json` | **Incompatible with clustering order** | Change model/read model; do not force cluster-wide sort |
| Filter by customer and date range | `customer_id=? AND event_ts...` | **Wrong partition key** | Create query table keyed by customer |
| System-wide count per request | `SELECT COUNT(*)` without partition | **Unsuitable for hot paths** | Counter/precomputed aggregation with clear rules |

**Rule of thumb:** neither an index nor a different consistency setting can turn any arbitrary column into a clustering column. If the business frequently queries in a different way, design **another read path**.

## 7. Clustering Prefix and Predicate Boundaries

Within a partition, clustering columns are ordered as declared: `event_ts` first, then `event_id`. Predicates normally need to select **a contiguous slice along the clustering order**.

~~~text
Partition (T-01,O-1024):
  (11:04, e3) → OrderPaid
  (11:04, e1) → NoteAdded
  (11:02, e2) → OrderCreated
  (10:59, e4) → AddressChanged
~~~

Examples:

| WHERE | Meaning / caveat |
|---|---|
| Full partition key | Read one partition in clustering order |
| Full partition key + `event_ts=?` | Group of events at one timestamp, possibly differing in event ID |
| Full partition key + `event_ts>=?` | Contiguous clustering slice |
| Full partition key + `event_ts=? AND event_id=?` | One specific row |
| Full partition key + **only** `event_id=?` | Skips clustering prefix; not a natural query |
| Full partition key + range on `event_ts` plus arbitrary `event_id` filter | May be rejected by CQL or lack an efficient query-shape path; check tuple restrictions/version |

**Do not write a query assuming Cassandra will devise a scan plan across all rows like SQL.** CQL restricts partition/clustering selection specifically to prevent accidental cluster-wide queries. For unsupported queries, adjust the model or introduce a new table.

### 7.1. Clustering Tuple Queries

Cassandra supports certain relational comparisons on clustering column tuples, such as `(c1,c2) > (?,?)`, subject to CQL rules and capabilities. This is an advanced tool for slicing clustering ranges—**not a license to arbitrarily filter non-key columns**. If using tuples for keyset pagination, verify **clustering direction, data types, bounds, and behavior on duplicate timestamps** in your target Cassandra version.

## 8. ORDER BY Only Makes Sense Along Clustering Order

In many RDBMSs, `ORDER BY arbitrary_field` can rely on an index or sort operator. Cassandra is optimized to read **an already-ordered partition**:

- `ORDER BY` operates on **clustering columns**; allowed sorts depend on the column sequence and direction defined in `CLUSTERING ORDER BY` (or its exact reverse).
- There is no global index providing `ORDER BY event_ts DESC` across all partitions.
- Changing the primary sort from time to `event_type` is not just changing the SELECT clause; it usually requires a different table.
- When querying multiple partitions, **never assume** you get a globally sorted stream with single-partition performance, even when certain `IN` queries are permitted.

### 8.1. Why Is a Single `event_ts` Clustering Key Insufficient?

If two events on the same order share the same millisecond timestamp and the key is only `((tenant_id,order_id),event_ts)`, they have the **exact same full primary key**. The second `INSERT` will **upsert** the same row instead of creating a second event. Add `event_id` as a second clustering column to distinguish them—and keep that event ID **stable across retries**.

### 8.2. Does Another Sort Direction Require Another Table?

If an API only needs to read the **same clustering columns in reverse**, Cassandra can support the corresponding reverse order. However, if you want to sort by **another column** such as `total_amount DESC` or `event_type`, changing the query's sort clause usually will not work. Consider a separate table/materialized projection and evaluate consistency when replicating writes.

## 9. Partition Key: Distribution, Size, and Hotspots

An **evenly distributed** partition key does not automatically guarantee a healthy system: you must also inspect **rows per partition, bytes/partition, write rate, and read traffic**.

### 9.1. Too Coarse: All Tenant Data in One Partition

~~~sql
-- UNSUITABLE example when each tenant has very high order volume.
CREATE TABLE order_events_bad (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_type text,
    PRIMARY KEY (tenant_id, order_id, event_ts)
);
~~~

Because the partition key is only `tenant_id`, a large tenant can create an **extremely wide partition**, straining the replicas owning that token. Querying one order must traverse the logical clustering of `order_id + event_ts` inside the tenant partition instead of jumping straight to one order's partition. Some queries might still run, but this design causes **load skew and difficult lifecycle management** as data grows.

### 9.2. Too Fine: One Partition per Row

~~~sql
-- Fails to co-locate an order's events in the same partition
-- for sequential chronological reads.
PRIMARY KEY ((tenant_id, order_id, event_id))
~~~

Here, every single event has its own partition key. To view an order's full timeline, the application cannot read a single partition in clustering order; it would have to already know the event IDs or query another lookup table.

**Choose partition granularity around common queries**: group rows frequently read together, while bounding group size under real load.

### 9.3. Selectivity Is Not the Only Concern

| Partition key option | Advantage | Risk |
|---|---|---|
| `tenant_id` | Tenant-wide queries touch close to one partition | Hot/ultra-wide partition for large tenants |
| `(tenant_id,order_id)` | Efficient single-order timeline reads | An order with unbounded history can still grow huge |
| `(tenant_id,order_id,day_bucket)` | Caps growth per bucket where suitable | Multi-day history reads require fan-out |
| `(tenant_id,customer_id,month_bucket)` | Customer orders by month, preserving time order | Multi-month queries require merging |
| `(tenant_id,event_type,date_bucket)` | Look up events by type within a date range | Very hot event types can still skew load |

For an application, **multiple focused tables are better than one "do-it-all" table**. Measure success not by minimizing table count, but by **partitions touched per query, partition sizes, and maintainability of read models**.

## 10. Bucketing: Bounding Long-Lived Partitions

Suppose an order accumulates millions of events from a workflow or telemetry system. `(tenant_id,order_id)` can still produce an oversized partition. One solution is **time bucketing**:

~~~sql
CREATE TABLE order_events_by_order_day (
    tenant_id text,
    order_id text,
    day_bucket date,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    source_version bigint,
    PRIMARY KEY (
        (tenant_id, order_id, day_bucket),
        event_ts,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_ts DESC, event_id DESC
);
~~~

Here, the entire triple `(tenant_id,order_id,day_bucket)` forms the partition key. Events for the same order on the same day share a partition; the next day moves to another partition.

### 10.1. Querying a Single Bucket

~~~sql
SELECT event_ts, event_id, event_type
FROM order_events_by_order_day
WHERE tenant_id = 'T-01'
  AND order_id = 'O-1024'
  AND day_bucket = '2026-11-29'
LIMIT 20;
~~~

Reading a multi-day timeline requires knowing which days/buckets to scan, issuing a **bounded** set of requests, and merging results by timestamp + event ID in the application. Cassandra does not sort across buckets as if they were a single partition.

### 10.2. Choosing Bucket Size with Measurements

- One event per minute → roughly 1,440 events/day for an active order.
- One event per second → roughly 86,400 events/day.
- One event per millisecond → roughly 86.4 million events/day, where **even a daily bucket can still be too large**.

These numbers are only illustrative calculations of **theoretical record counts**, not partition-size benchmarks. Actual size depends on payload, columns, tombstones, TTL, compaction, and workload. When designing, measure **high-percentile bytes/partition and rows/partition**, not just averages. Under extreme load, use hourly buckets or controlled sharding, accepting the need for fan-out/merge.

### 10.3. Buckets Must Be Derived Consistently

Time buckets must explicitly standardize on UTC or a specific business timezone. If Java writes an event under `2026-11-30` local time while the API computes UTC bucket `2026-11-29`, queries can **hit the wrong partition** even though the event exists. Store timestamps as `Instant`, compute buckets using a documented convention, and test day/month boundary timestamps.

If hash sharding replaces or supplements time bucketing, you must store or deterministically compute the shard key at read time. Randomly splitting across too many shards forces "20 newest" queries to hit every shard, negating the benefit of a single-partition lookup.

## 11. Designing Another Table for Another Query

New query: "20 newest orders for customer C-71 in November 2026, tenant T-01." The timeline table keyed by order ID **cannot directly serve** this query. Design a separate read table:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id text,
    month_bucket int,
    created_at timestamp,
    order_id text,
    status text,
    total_amount decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

### 11.1. Query Matching the Keys

~~~sql
SELECT created_at, order_id, status, total_amount
FROM orders_by_customer_month
WHERE tenant_id = 'T-01'
  AND customer_id = 'C-71'
  AND month_bucket = 202611
LIMIT 20;
~~~

**Key points:**

- The full partition key is tenant + customer + month.
- Ordering within the partition is `created_at DESC,order_id DESC`.
- `month_bucket` is part of the **partition key**, not a range-queryable column like a clustering column.
- Viewing 3 months requires specifying 3 buckets and merging in controlled order—there is no automatic global ORDER BY.

### 11.2. How Should Data Across Both Tables Stay Synchronized?

~~~mermaid
flowchart TD
    CMD["Order command / authoritative source"] --> SRC[("MongoDB orders or owner service")]
    SRC --> E["Outbox event: OrderCreated/OrderUpdated"]
    E --> CON["Idempotent projector"]
    CON --> A[("Cassandra order_events_by_order")]
    CON --> B[("Cassandra orders_by_customer_month")]
    CON --> R[("Redis cache")]
    CON --> N[("Neo4j graph")]
~~~

A service might choose Cassandra as the **authoritative source** for another use case, but in this context MongoDB owns orders while Cassandra serves as the read model/timeline. **Never perform dual writes to MongoDB + Cassandra in the same method and call it a cross-store transaction.** Use outbox/CDC, event IDs, source versions, and idempotent projections when reliability is required.

Duplicating data across Cassandra tables adds write and reconciliation costs, but delivers predictable reads for specific query shapes. Do not update tables along uncoordinated, independent paths and assume they will remain consistent.

### 11.3. Lookup by Event ID

If the application must query by `(tenant_id,event_id)` **without knowing order/time**, add a locator table:

~~~sql
CREATE TABLE event_locator_by_id (
    tenant_id text,
    event_id uuid,
    order_id text,
    event_ts timestamp,
    PRIMARY KEY ((tenant_id, event_id))
);
~~~

~~~sql
SELECT order_id, event_ts
FROM event_locator_by_id
WHERE tenant_id = 'T-01'
  AND event_id = 00000000-0000-4000-8000-000000000003;
~~~

The application can then fetch the full event from `order_events_by_order` using its full key. The locator table must stay synchronized with the same **source event identity**. If strong consistency across multiple tables or sources is required, design appropriate protocols, reconciliation, and idempotency; never assume two separate `INSERT`s are atomic.

## 12. ALLOW FILTERING, Secondary Indexes, and Storage-Attached Index (SAI)

### 12.1. Do Not Treat ALLOW FILTERING as an "Optimization Switch"

A query missing its partition key:

~~~sql
-- Not a query shape designed for this table.
SELECT *
FROM order_events_by_order
WHERE event_type = 'OrderPaid'
ALLOW FILTERING;
~~~

`ALLOW FILTERING` permits queries that Cassandra otherwise rejects for requiring overly broad filtering/scanning. **Permitting execution does not mean efficient execution or stable latency.** As data grows, scanning many partitions and discarding most rows causes heavy read amplification, timeouts, and cluster strain.

Adding a condition to `WHERE` does not magically create an index access path on that field in Cassandra.

### 12.2. Can Indexes Replace a New Read Table?

Cassandra offers indexing mechanisms depending on version/deployment, such as secondary indexes and **Storage-Attached Index (SAI)** in Cassandra 5.x. Indexes can assist certain queries on regular columns, provided you verify:

1. The deployed Cassandra version **actually supports that index type** and the corresponding data type/operator.
2. Whether the query has reasonable selectivity or matches a massive set.
3. Whether arbitrary `ORDER BY` is required? **Indexes do not create global clustering order.**
4. Whether tenant scope, ranges, pagination, and consistency integrate properly.
5. Whether write amplification, compaction, rebuild, storage, and operational costs of the index are acceptable.

**Pragmatic rule:** when a query drives a core business flow at high frequency, prefer designing partition/clustering **naturally around that query**; indexes are bounded supplements, not replacements for understanding primary keys.

### 12.3. The Mistake of "Adding LIMIT 20 to ALLOW FILTERING"

~~~sql
SELECT *
FROM order_events_by_order
WHERE event_type = 'OrderPaid'
LIMIT 20
ALLOW FILTERING;
~~~

Capping the number of rows **returned** does not prove the server only reads 20 rows. If matching records are rare and scattered widely, the cluster still does extensive work to gather enough matches. Design a proper read path keyed by `event_type`/date bucket or an aggregated read model.

## 13. IN, Multi-Partition Scans, and the Global Top-N Problem

Under certain conditions, CQL allows `IN` on supported key components, including partition key components in specific positions. It does not turn multiple partitions into **a free globally sorted range**.

An example that may be permitted subject to CQL rules:

~~~sql
SELECT event_ts, event_type
FROM order_events_by_order
WHERE tenant_id = 'T-01'
  AND order_id IN ('O-1024', 'O-1025');
~~~

This query touches **two composite partition key values**. If the list held 10,000 order IDs, fan-out, latency, and response size would behave very differently from two partitions.

**Avoid huge `IN` lists just to dodge proper table design.** A table keyed by customer/month serves "20 newest orders for a customer" with one partition query, whereas thousands of lookups by order ID + merge waste resources and jeopardize p99 latency.

### 13.1. What About the 20 Newest Events Across an Entire Tenant?

`order_events_by_order` is ordered within **each order**, not across the tenant. Options:

- Create a table keyed by `(tenant_id,day_bucket)` + `event_ts,event_id` if daily event volume and hot-partition risk allow.
- If a tenant is too large, split into multiple buckets/shards and perform **bounded fan-out + k-way merge** in the application or a read service.
- Use a dedicated search engine or aggregation pipeline for arbitrary analytical queries.

Reading 20 rows from 100 partitions and merging is still not guaranteed to be cheap; measure partition/chunk counts, concurrency, memory, and timeouts.

## 14. LIMIT, Paging State, and Pagination APIs

### 14.1. LIMIT Is Not Page Size

| Concept | Semantics |
|---|---|
| `LIMIT 20` in CQL | Caps the total number of rows returned for a SELECT per CQL semantics |
| Driver page size 50 | Target number of rows per **network page**; a hint, not a strict guarantee |
| Paging state | Opaque token allowing resumption of a result set where it paused |
| Clustering ORDER BY | Row order **within the designed partition** |
| Offset/`SKIP 100000` | Not a native, cheap offset-pagination primitive in Cassandra |

For example, fetching the 20 newest events only needs `LIMIT 20`. When timelines span many pages in a UI, use **driver paging** or a tested cursor built on clustering keys.

### 14.2. Opaque Paging State Must Be Protected

- Never guess or tamper with paging state coming from clients.
- Bind paging tokens to **query shape, tenant, permissions, filters, and page size**; prevent clients from reusing another tenant's token.
- Tokens may depend on driver/protocol version and data state; implement expiration and invalid-token handling.
- Paging does not imply an immutable snapshot if rows are inserted, updated, or deleted while paging.
- Do not log raw paging states to public logs, as they can leak query structure/metadata.

With Java Driver 4.x, the synchronous API can **automatically fetch the next page when the iterator finishes the current page**; the async API returns `AsyncResultSet` and requires calling `fetchNextPage()` explicitly. Never iterate an entire result set assuming page size caps **total** rows.

### 14.3. Keyset Cursors on Clustering Columns

A UI requesting the next page after `(event_ts,event_id)` must use predicates reflecting **exact tuple ordering**. Filtering solely by `event_ts < lastTimestamp` can **skip events sharing the same timestamp**. Use paging state or tuple restrictions validated against clustering direction and CQL version, with deterministic tie-breaking. Never carry SQL-style `OFFSET` semantics into Cassandra.

## 15. TTL, Tombstones, and Hidden Costs of Partition Reads

### 15.1. Why Can a Partition Read Be Slow Even with the Exact Key?

Cassandra relies on an LSM architecture with memtables/SSTables, compaction, and tombstones representing deletions and expirations. A partition containing many deleted or TTL-expired rows can force queries to scan past **tombstones** before finding live rows.

Suppose an order partition keeps 10 years of data with heavy daily TTL expiration:

- `LIMIT 20` may examine far more than 20 storage entries.
- Tombstone scanning, compaction backlogs, and partition size can inflate tail latency.
- Expired data can remain physically on disk per tombstone/compaction rules after logical TTL expiry.

### 15.2. Tying TTL and Bucketing to Query Lifecycle

~~~sql
INSERT INTO order_events_by_order
    (tenant_id, order_id, event_ts, event_id,
     event_type, source_version)
VALUES (?, ?, ?, ?, ?, ?)
USING TTL 2592000;
~~~

`USING TTL 2592000` is an example 30-day expiration in seconds. Never apply TTL to audit timelines that must be retained long-term just to save disk space. Establish retention per business/legal rules and build reads compatible with expired data.

Lifecycle-aligned bucketing helps curb oversized partitions; compaction strategies like **TimeWindowCompactionStrategy** can benefit time-series workloads with appropriate TTLs, but only adopt them after understanding window sizes, late writes, tombstones, and read patterns. **Compaction cannot fix a bad partition key.**

### 15.3. Do Not Treat COUNT(*) as a Free Metadata Counter

`SELECT COUNT(*)` over large row sets can force the database to process substantial data—it is not equivalent to reading an always-available metadata count. For frequently displayed aggregates, maintain a summary table/read model with clear update and idempotency rules rather than counting across the cluster per HTTP request.

## 16. Same-Primary-Key INSERTs, Uniqueness, and Conditional Updates

In Cassandra, `INSERT` generally has **upsert** semantics and does not throw a duplicate-key exception when a primary key already exists:

~~~sql
INSERT INTO event_locator_by_id
    (tenant_id, event_id, order_id, event_ts)
VALUES (
    'T-01',
    00000000-0000-4000-8000-000000000003,
    'O-1024',
    '2026-11-29T11:04:00Z'
);
~~~

Resending with the same `(tenant_id,event_id)` typically writes/updates the row's cells per timestamp semantics rather than creating a second row or raising a MongoDB-style unique-index error.

### 16.1. When Create-If-Absent Is Needed: LWT

~~~sql
INSERT INTO event_locator_by_id
    (tenant_id, event_id, order_id, event_ts)
VALUES (
    'T-01',
    00000000-0000-4000-8000-000000000003,
    'O-1024',
    '2026-11-29T11:04:00Z'
)
IF NOT EXISTS;
~~~

This is a conditional **lightweight transaction (LWT)** returning `[applied]`. If `[applied]=false`, the row already existed or the condition failed; that is a **conditional business outcome**, not an infrastructure timeout. LWT carries coordination overhead, so avoid using it on every write merely to get "insert-only" syntax.

LWT protects the **supported conditional/partition scope** of an operation; it does not create a cluster-wide unique constraint on an arbitrary regular column. To enforce unique email per tenant, design a reservation table with the right primary key, owner, and consistency protocol.

### 16.2. Event Identity and Deduplication

To prevent duplicate timeline entries when a relay resends events:

- Events must carry a **stable** `event_id` determined before retries.
- Partition/clustering keys must ensure the same event maps to the **exact same full primary key** across inserts.
- Consumers must decide whether duplicate events should be ignored, updated, or flagged as errors based on payload/version.
- If an upsert hits the same key with a different payload, merely "having no duplicate row" does not prove correctness; add validation, checksums, or version guards.

`event_ts` is typically **domain event time**, not Cassandra's internal last-write-wins write timestamp. Never conflate the two when handling out-of-order events.

## 17. Java Driver 4.x: Connecting, Prepared Statements, and Partition Queries

Java Driver 4.x provides APIs such as `CqlSession`, `PreparedStatement`, `BoundStatement`, `ResultSet`, and `AsyncResultSet` under `com.datastax.oss.driver.api...`. From 4.18 onward, the driver is maintained by the Apache Software Foundation; verify library compatibility with your Cassandra server and framework before selecting a dependency.

### 17.1. Create One Session for the Service Lifecycle

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

// Sample configuration for testing against a local Cassandra instance.
// datacenter1 and keyspace demo must match the actual cluster.
try (CqlSession session = CqlSession.builder()
    .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
    .withLocalDatacenter("datacenter1")
    .withKeyspace("demo")
    .build()) {
    System.out.println("Cassandra session ready");
}
~~~

This snippet is a **test-environment program fragment**, not a complete production configuration. In a real Spring/Java service:

- Reuse **`CqlSession`** across the application lifecycle; never open a new session per request.
- Configure contact points, local datacenter, TLS/credentials/authorization, timeouts, consistency, metrics, and policies per deployment.
- Pull secrets from environment/secret managers; never hardcode passwords in source code.
- For managed Cassandra services using a secure connect bundle, follow the provider/driver connection mechanism instead of assuming localhost.
- Session/driver load balancing and token-aware routing rely on metadata and routing keys; queries providing the **full partition key** enable more efficient routing.

### 17.2. Prepared Statement for the Primary Query

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

record OrderEvent(
    Instant eventTime,
    UUID eventId,
    String eventType,
    long sourceVersion
) {}

final class CassandraOrderEventReader {
    private final CqlSession session;
    private final PreparedStatement latest;

    CassandraOrderEventReader(CqlSession session) {
        this.session = session;
        this.latest = session.prepare(
            "SELECT event_ts, event_id, event_type, source_version " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ? LIMIT ?"
        );
    }

    List<OrderEvent> latestEvents(
        String tenantId, String orderId, int limit
    ) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }

        BoundStatement statement = latest.bind(
            tenantId, orderId, limit
        ).setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM
        ).setPageSize(100);

        ResultSet rs = session.execute(statement);
        List<OrderEvent> result = new ArrayList<>();
        for (Row row : rs) {
            result.add(new OrderEvent(
                row.getInstant("event_ts"),
                row.getUuid("event_id"),
                row.getString("event_type"),
                row.getLong("source_version")
            ));
        }
        return List.copyOf(result);
    }
}
~~~

**Notes:**

1. `LIMIT ?` bounds the maximum rows allowed by the application; Java validates the bound so an HTTP caller cannot request 1 million rows.
2. The partition key **includes both `tenant_id` and `order_id`** in the prepared statement. The query shape is directly supported by the table.
3. Because the table uses `CLUSTERING ORDER BY (event_ts DESC,event_id DESC)`, reading the latest events does not require an explicit `ORDER BY` when consuming the declared order.
4. `setPageSize(100)` is a **page size hint**, not a total row count; here total rows are capped by `LIMIT ≤ 100`.
5. `LOCAL_QUORUM` is an **illustrative configuration choice**; verify real replication factor, datacenter, and consistency SLOs.
6. The code assumes `source_version` is non-null and of type bigint. If legacy records lack the field, the adapter needs schema validation/conversion instead of trusting `getLong(...)` blindly.

### 17.3. Driver 4.x Statements Are Immutable

~~~java
BoundStatement statement = latest.bind(tenantId, orderId, 20);

// RIGHT: retain the returned new instance.
statement = statement.setPageSize(20);

// WRONG: the call below does not mutate the original statement.
// statement.setPageSize(20);
~~~

Many builder/modifier methods in Java Driver 4.x return a **new statement** instead of mutating in place. Ignoring the return value silently drops timeout, consistency, or page-size overrides. This is especially dangerous if a service assumes it raised CL when it is actually still using the default profile.

## 18. Writing Events from Java and Protecting Identity

Prepared inserts keep queries stable and avoid CQL concatenation from untrusted data:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.Instant;
import java.util.UUID;

final class CassandraOrderEventWriter {
    private final CqlSession session;
    private final PreparedStatement insert;

    CassandraOrderEventWriter(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO order_events_by_order " +
            "(tenant_id, order_id, event_ts, event_id, " +
            "event_type, source_version, payload_json) " +
            "VALUES (?, ?, ?, ?, ?, ?, ?)"
        );
    }

    void append(
        String tenantId,
        String orderId,
        Instant eventTime,
        UUID eventId,
        String eventType,
        long sourceVersion,
        String payloadJson
    ) {
        session.execute(insert.bind(
            tenantId,
            orderId,
            eventTime,
            eventId,
            eventType,
            sourceVersion,
            payloadJson
        ));
    }
}
~~~

In Java Driver 4.x, standard codecs map CQL `timestamp` ↔ Java `Instant` and CQL `uuid` ↔ Java `UUID`. Verify driver version and actual schema types. When calling `append` again:

- Pass the **same event ID and event time** for the same business event.
- Avoid minting a new ID or timestamp on each retry, which creates extra rows.
- If the event already exists with a different payload, treat it as a data/ownership conflict rather than merely "an idempotent insert."
- Account for TTL/retention and event source-versioning.

`session.execute` returning success confirms the result under the configured consistency/write policy; it does not mean MongoDB, Redis, or Neo4j projections have all committed together.

## 19. Async Paging and Avoiding Loading Entire Timelines into the JVM

Java Driver 4.x provides **`AsyncResultSet`**. In the async API, `currentPage()` holds only the current page; to continue, the application must invoke `fetchNextPage()`.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.function.Consumer;

final class AsyncEventScan {
    private final CqlSession session;
    private final PreparedStatement byOrder;

    AsyncEventScan(CqlSession session) {
        this.session = session;
        this.byOrder = session.prepare(
            "SELECT event_ts, event_id, event_type " +
            "FROM order_events_by_order " +
            "WHERE tenant_id = ? AND order_id = ?"
        );
    }

    CompletionStage<AsyncResultSet> firstPage(
        String tenantId, String orderId
    ) {
        return session.executeAsync(
            byOrder.bind(tenantId, orderId).setPageSize(50)
        );
    }

    CompletionStage<Void> processPages(
        AsyncResultSet page, Consumer<Row> rowHandler
    ) {
        for (Row row : page.currentPage()) {
            rowHandler.accept(row);
        }
        if (!page.hasMorePages()) {
            return CompletableFuture.completedFuture(null);
        }
        return page.fetchNextPage()
            .thenCompose(next -> processPages(next, rowHandler));
    }
}
~~~

**This is a skeleton illustrating the paging mechanism**—it lacks total page limits, deadlines, backpressure for heavy processing, or error/retry handling. In production:

- Never use it to scan full history on every HTTP request.
- Offload heavy processing away from driver I/O threads (use an executor if needed).
- Stop after a contracted number of rows/pages instead of walking an unbounded partition to the end.
- For multi-page APIs, store **opaque paging state** tied to query + tenant + permissions, without treating multi-page results as an immutable snapshot.
- In reactive facades, never block I/O threads with `get()`/`join()` or synchronous Cassandra calls inside heavy callbacks.

### 19.1. Why Not Use LIMIT Like a Page Size?

If a CQL query specifies `SELECT ... LIMIT 20`, whether the driver page size is 5 or 50, **total** rows will not exceed 20 per query semantics. If a query omits `LIMIT` and sets page size 20, the synchronous iterator can **keep fetching page after page** until the end; page size alone does not protect an API from accidentally reading an entire partition.

## 20. Consistency, Replication, and Interpreting Query Results

Partitions are replicated per the replication strategy/factor. **Consistency level (CL)** specifies how many replicas must respond per operation without changing partition keys or clustering order.

| Concept | Effect | Does not solve |
|---|---|---|
| `LOCAL_ONE` | Reads from a single replica in local DC, typically lower latency | Does not guarantee newest data after failover/concurrent writes |
| `LOCAL_QUORUM` | Requires local DC quorum per policy | Does not turn Cassandra into a cross-store ACID transaction |
| `EACH_QUORUM`/other CLs | Enforces wider coordination per replication/topology | Does not fix a primary key that fails to support the query |
| `LOCAL_SERIAL`/`SERIAL` | Serial consistency for suitable LWT conditions | Does not turn every write into an LWT |

Choosing CL requires weighing **replication factor, network topology, freshness SLOs, and availability**. Simplifying with quorum formulas helps reasoning, but does not replace testing write/read timestamps, concurrent updates, repair, failover, and LWT semantics.

### 20.1. "Not Found" Does Not Always Mean "Absent at Source"

If Cassandra is a read model receiving events from MongoDB, a full-key query returning **0 rows** could mean:

- No valid event existed for that order at the source.
- The consumer has not processed the event yet (projection lag).
- The event expired via TTL or was deleted under retention.
- The query computed the wrong day/bucket or tenant scope.
- The read path has not yet observed the write under the consistency policy.

Do not conclude an Order does not exist from a Cassandra timeline miss when the MongoDB Order Service remains authoritative. If an API specifies `minVersion`, wait, fall back, or return a pending status per contract.

### 20.2. LWT and Retries After Timeout

`IF NOT EXISTS` can return `[applied]=false` if a row or condition already exists. That is a **conditional result**. By contrast, if the statement was sent and the client timed out, **no outcome was confirmed**; the server may already have applied the mutation. Retry using the same event ID/key and read back state or a command receipt when verification is needed.

Never add `ALLOW FILTERING` to "fix" a timeout caused by a bad partition key; changing consistency will not make a key-less query selective either.

## 21. Diagnosing Slow Queries and Checking Hotspots

### 21.1. Questions to Ask Before Optimizing Java

1. Does the query supply the **full partition key**? If composite, are all parts present with the right types?
2. How many partitions/buckets does it fan out to? Is one tenant/customer hotter than others?
3. Does the clustering restriction select a tight range or read nearly the whole partition?
4. How many rows/bytes are in the partition? Are there many tombstones/TTLs?
5. Do `LIMIT` and column projection shrink payloads? Is `SELECT *` accidentally pulling large JSON?
6. Are consistency, replica placement, compaction, GC, or network driving p95/p99?
7. Are connection pools, driver request timeouts, speculative execution, or retries amplifying load?
8. Was a data model built for a different query while code reused the existing table anyway?

### 21.2. A Testable "Query Budget" Template

~~~text
Endpoint: GET /orders/{id}/events?limit=20
Source role: Cassandra timeline projection
Partition key: (tenant_id, order_id)
Clustering: (event_ts DESC, event_id DESC)
Max partitions per request: 1
Max returned rows: 20
Max response size: configured
Read CL: per product policy, e.g. LOCAL_QUORUM
Timeout + p95/p99: measured under load
Paging: none for first page; opaque token if browsing history
Projection freshness: consumer lag / sourceVersion
~~~

These entries are **illustrative design contracts and limits**, not measured benchmarks. Even a "1 partition, LIMIT 20" query can run slowly if the partition is huge/tombstone-heavy or the Cassandra cluster is overloaded.

### 21.3. Useful Metrics

| Metric | Purpose |
|---|---|
| `cassandra_request_latency_p95/p99` | Latency by query shape and CL |
| `cassandra_request_timeout_total` | Distinguish read vs. write timeouts |
| `partition_size_p95/p99` | Catch partitions growing past expectations |
| `partition_rows_p95/p99` | Detect skewed distributions |
| `tombstone_scanned_total` or equivalent diagnostics | Spot read amplification |
| `query_partitions_touched` | Catch query-design fan-out |
| `projection_lag_seconds` | Avoid mistaking Cassandra misses for source absence |
| `lwt_not_applied_total` | Unmet conditions, kept distinct from network errors |
| `retry_attempts_total` | Spot retry storms |
| `driver_inflight_requests` | Pool capacity and backpressure |

Exact metric names depend on your framework, exporter, and observability stack; the table is a **recommended observability contract**. Never put raw `orderId`, `customerId`, or emails into metric labels. Use trace/correlation IDs and redacted logs for command-level investigation.

## 22. Testing Keys, Queries, Partitioning, and Error Handling

### 22.1. Integration Test Matrix

| Test case | What to prove |
|---|---|
| DDL `((tenant_id,order_id),event_ts,event_id)` | Full partition key includes both tenant and order |
| Two tenants sharing an order ID | Separate partitions / zero cross-tenant data mixing |
| Two events with identical timestamp, distinct UUID | Both rows persist with deterministic tie-break order |
| Full-partition-key query | Correctly reads one order's timeline |
| Range query on `event_ts` | Selects only the bounded time slice in the partition |
| Query by tenant only | Never assumed to hit a single partition |
| Query by `event_id` only | Requires an appropriate locator/read table |
| `ORDER BY event_type` | Not natively supported by clustering order |
| `LIMIT 20` vs. driver page size 5 | Total LIMIT not confused with network page size |
| UTC day bucket boundary | No lost events across midnight boundaries |
| Multi-bucket scan | Properly ordered merge, bounded fan-out |
| Duplicate event ID | Does not create two rows when full key matches |
| Second LWT `IF NOT EXISTS` | `[applied]=false` distinguished from timeout |
| TTL expiration / tombstones | Read-path latency and correctness verified |
| Timeout after applied insert | Preserves event ID and reconciles; no duplication |
| MongoDB committed, projection lagging | Does not return "Order not found" from Cassandra miss |
| Differing writer/reader CLs | Freshness expectations verified |
| 1,000 writes/s load on one order | Detects hot partition and triggers bucketing evaluation |

### 22.2. Do Not Rely Only on Unit Tests for CQL

Unit tests can verify Java builders attach tenant/order IDs and API limits, but they **do not prove real CQL is accepted by Cassandra** or that clustering order works as intended. Run integration tests against a cluster or test container matching your deployment version to verify:

- `CREATE TABLE` and query shapes are accepted by the server.
- Same-timestamp events, UUIDs, TTLs, and buckets read back accurately.
- Queries missing partition keys are rejected or routed to proper read paths.
- Prepared statements, page sizes, CLs, and `Instant/UUID` mappings behave properly.
- Latency under large datasets, tombstones, concurrent writers, and failover.

Never treat adding `ALLOW FILTERING` and seeing "the query runs on 100 rows" as meaningful performance validation when production holds millions of rows.

## 23. Query-First Design Exercises

**Context:** A Java Order Platform writes orders in MongoDB, caches short-lived data in Redis, syncs events via outbox to Cassandra timelines, and updates a Neo4j graph. Cassandra ingests roughly 20 million events/day across many tenants; some tenants are hundreds of times larger than small tenants. These numbers are **exercise assumptions**, not default capacity guidance.

### Exercise A — Reading PRIMARY KEY and Spotting Overly Wide Partitions

Given:

~~~sql
CREATE TABLE events_bad (
    tenant_id text,
    order_id text,
    event_ts timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY (tenant_id, order_id, event_ts, event_id)
);
~~~

**Question:** What is the actual partition key? If T-01 has 10 million events, how will they concentrate? Fix the schema so each order has its own partition, ordered newest first, without losing two events that share a timestamp.

### Exercise B — Choosing Supported Queries

Using `order_events_by_order`, classify these requests:

1. Fetch the 20 newest events for `(T-01,O-42)`.
2. Fetch events for that order from `2026-11-01` to `2026-11-30`.
3. Fetch all `OrderPaid` events for tenant `T-01`.
4. Find an event knowing only `event_id`.
5. Fetch the 50 newest orders for customer `C-71` in November.

**Task:** Which can use the current table, and which require another **query table** or validated index? Write CQL for (1) and (2), plus sample DDL for (5).

### Exercise C — Buckets Have a Cost

A massive order generates 120,000 events/day at 1 KiB/event average before overhead. One team proposes partition key `(tenant_id,order_id)`; another proposes `(tenant_id,order_id,day_bucket)`.

**Task:**

- Estimate raw daily data size before metadata/replication/compaction.
- Analyze hotspot/partition-size risk without bucketing.
- If an API reads the 20 newest events **across a day boundary**, what must the application do?
- Explain how to measure realistically before deciding between daily and hourly buckets.

### Exercise D — Commonly Confused Error Modes

1. Two `INSERT`s with the exact same full primary key.
2. `INSERT ... IF NOT EXISTS` when the row already exists.
3. Java Driver timeout after sending an insert.
4. Cassandra does not show an event even though MongoDB just committed.
5. Reader computes `day_bucket` in the wrong timezone.

**Task:** Distinguish **UPSERT**, **CONDITION_NOT_MET**, **UNKNOWN_OUTCOME**, **PROJECTION_LAG**, and **WRONG_PARTITION**. Never collapse all of them into 404 or "the database is slow."

### Exercise E — Java and Pagination

Write a `CassandraOrderEventReader` using `CqlSession`, `PreparedStatement`, the full composite partition key, and `LIMIT 20`. Then write an API to read multiple pages via `AsyncResultSet`. Explain:

- Why `setPageSize(20)` is not equivalent to `LIMIT 20`.
- Why paging state must be bound to tenant/filter/authorization.
- Why a timestamp-only cursor can miss events with identical timestamps.
- Why `BoundStatement` must capture the return value of `setPageSize`/`setConsistencyLevel`.

### Reference Answers

**A:** `PRIMARY KEY (tenant_id,...)` makes `tenant_id` alone the partition key. Fix it to `PRIMARY KEY ((tenant_id,order_id),event_ts,event_id) WITH CLUSTERING ORDER BY (event_ts DESC,event_id DESC)`. Two same-timestamp events with different `event_id`s remain two separate rows.

**B:** Queries 1–2 use one partition and a clustering range. Query 3 requires a table by event type and bucket or an index benchmarked for the workload. Query 4 needs a locator `(tenant_id,event_id)` if tenant is known; query 5 uses `orders_by_customer_month`.

**C:** 120,000 KiB/day is roughly 117 MiB/day raw data (before replication/overhead). Over months, an unbucketed order partition grows very large. Daily buckets cap each partition's boundary, but cross-day queries must identify relevant days and perform bounded merges. Measure p95/p99 rows/bytes/partition, write rates, tombstones, and real latency.

**D:** Same-key upsert does not automatically report duplicates; unapplied LWT returns `[applied]=false`; post-send timeouts represent unknown outcomes; projection lag differs from source absence; wrong bucket calculation queries the wrong storage location.

**E:** Prepared queries must supply both `tenant_id` and `order_id`, bind safely, and keep limit distinct from page size. Treat paging state as an **opaque token**, avoid arbitrary offsets, and prevent cross-tenant token reuse.

## 24. Cassandra Design Review Checklist

1. **Query inventory:** Have you listed every query shape with filters, sorts, limits, ranges, pagination, and frequency?
2. **Source of truth:** Is Cassandra the authoritative store or a projection from MongoDB/another service; is lag documented?
3. **PRIMARY KEY:** Did you verify the double parentheses of composite partition keys?
4. **Distribution:** Do tokens and partition keys avoid hot tenants, hot orders, and hot buckets?
5. **Partition size:** Have you estimated **high-percentile rows/bytes**, not just averages?
6. **Clustering:** Does column order match common equality/range filters and sorts?
7. **Tie-breaker:** Does the full primary key prevent overwriting same-timestamp events?
8. **Query support:** Does every query supply the full partition key or a verified index path?
9. **Anti-patterns:** Are there unmeasured `ALLOW FILTERING` clauses, global sorts, or massive `IN` lists?
10. **Multiple tables:** Which queries does duplicated data serve, and how is it synced/idempotent/reconciled?
11. **Bucketing:** Are day/month boundaries, timezones, fan-out, and merge strategies defined?
12. **TTL/tombstones:** Is there a plan for retention, reading older data, compaction, and timeouts?
13. **Consistency:** Do read/write CLs, replication factor, local DC, and LWT serial CL fit the contract?
14. **Concurrency:** Are upserts sufficient, or do you need `IF NOT EXISTS` and versioned/conditional updates?
15. **Driver:** Shared session, prepared statements, token-aware routing, and exact CQL/Java types?
16. **Paging:** CQL LIMIT separated from page size; paging tokens protected and page counts bounded?
17. **Retries:** Do post-timeout writes carry stable command/event IDs without duplicating side effects?
18. **Safety:** No PII/raw payloads in logs; queries always tenant-scoped and authorized before access?
19. **Observability:** Query p99, large partitions, tombstones, timeouts, fan-out, replica lag, and projection lag?
20. **Tests:** Query shapes, same-timestamp events, legacy schemas, concurrent writers, bucket boundaries, and real Cassandra integration tests?

## 25. Key Takeaways

In Cassandra, **PRIMARY KEY is not merely a uniqueness constraint**. Key structure is an architectural access decision: the **partition key** dictates which distribution group holds the data, while **clustering columns** govern row ordering **within the partition**. `PRIMARY KEY (a,b,c)` and `PRIMARY KEY ((a,b),c)` mean completely different things; choosing poorly can create massive partitions or strip primary queries of an efficient read path.

Design CQL from **real queries**: partition-key equality, clustering prefixes/ranges, compatible sorts, and bounded results. If an API needs to query by customer, event type, or global top-N, you typically need an **appropriate read table or index** rather than forcing `ALLOW FILTERING` onto an order-timeline table. Bucketing, denormalization, and fan-out all carry costs; measure partition sizes, tombstones, latency, and write amplification.

In Java, reuse **`CqlSession`**, rely on **prepared/bound statements**, declare CL and page sizes explicitly, preserve stable event identities, and avoid blind retries after timeouts. Cassandra has its own upsert, LWT, and consistency semantics—it is not a renamed MongoDB collection or Redis Sorted Set. A sound Cassandra model must **directly support its target queries, keep partitions within operational bounds, and explain why reads and writes remain correct as the distributed system scales**.

### Official References

- [Apache Cassandra — CQL Data Definition: Primary Key and Clustering Order](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/ddl.html)
- [Apache Cassandra — CQL Data Manipulation: WHERE, ORDER BY, LIMIT, ALLOW FILTERING](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/dml.html)
- [Apache Cassandra — Data Modeling: Introduction](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html)
- [Java Driver for Apache Cassandra 4.18 — Prepared Statements](https://apache.github.io/cassandra-java-driver/4.18.0/core/statements/prepared/)
- [Java Driver for Apache Cassandra 4.18 — Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/)
- [Java Driver for Apache Cassandra 4.18 — Async Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/)