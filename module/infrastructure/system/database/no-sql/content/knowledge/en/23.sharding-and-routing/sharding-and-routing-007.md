# Single-Shard Queries vs. Multi-Shard Queries

## 1. Opening Problem: Same Orders Table, Why Do Two Queries Cost Vastly Different Amounts?

Suppose an e-commerce platform has **120 million orders** distributed across **12 shards**. The system must serve two features:

1. Customers opening the **“My Orders”** page.
2. Administrators viewing **“All paid orders in the last 24 hours”**.

Two illustrative queries:

~~~javascript
// Query A: cares only about one specific tenant.
db.orders.find({
  tenantId: "tenant-7",
  status: "PAID"
});

// Query B: does not specify a tenant.
db.orders.find({
  status: "PAID"
});
~~~

If the collection is sharded by `tenantId` and routing rules can deduce placement from an equality predicate on the shard key:

- Query A can be a **targeted query**, routed to **one shard**.
- Query B generally must be sent to **many shards**, because `PAID` orders can reside on any shard.

Do not jump to “A is fast and B is slow”. A can still be slow if that tenant is huge or lacks a supporting index; B can run efficiently if each shard processes in parallel using a good index. However, B adds **fan-out, gathering, aggregation, sorting, and result-consistency management**.

**Lesson focus:** understand when a NoSQL system can route a request to one shard, when it must query multiple shards, how costs and guarantees differ, and how to design shard keys and access patterns to avoid unnecessary fan-out.

### 1.1. Learning Objectives

After this lesson, readers will be able to:

1. Distinguish **logical partition**, **physical shard**, **replica**, and **router/coordinator**.
2. Identify the conditions that allow a query to **target** one or a few shards.
3. Understand **scatter–gather**, **partition pruning**, fan-out, and result merging.
4. Analyze latency, network, CPU, I/O, memory, and tail-latency costs.
5. Understand how `ORDER BY`, `LIMIT`, aggregates, pagination, and counts work across multiple shards.
6. Evaluate shard keys, composite keys, hashed keys, range keys, time buckets, and hotspots.
7. Read MongoDB sharding, Cassandra partition keys, DynamoDB Query/Scan, Redis Cluster hash slots, and Elasticsearch routing examples accurately.
8. Design Java APIs that turn access patterns into well-routed queries.
9. Recognize differences in consistency, transactions, failovers, and secondary indexes under fan-out.
10. Build performance benchmarks and operational checklists based on **actual shards contacted**, not query names.

---

## 2. Terminology Before Comparing

| Term | Meaning in This Lesson | Do Not Confuse With |
|---|---|---|
| **Logical partition** | Group of data sharing a logical partition key | Does not always sit on one physical machine |
| **Shard** | Data/infrastructure unit distributed under the system's sharding model | Need not have only one replica |
| **Shard key** | Attribute determining sharding location/scope | Does not automatically serve as an index for every filter |
| **Partition key** | Key governing data distribution in Cassandra/DynamoDB and similar systems | Syntax/semantics differ across products |
| **Routing key** | Info helping the router decide where to send a request | Not proof of authorization |
| **Router / coordinator** | Component deciding which nodes/shards to ask and merging results | Need not store all data itself |
| **Targeted query** | Query narrowed upfront to a small set of shards | Does not default to one RPC or one physical node |
| **Scatter–gather** | Sending a query to multiple shards and merging results | Does not always scan every record |
| **Partition pruning** | Eliminating partitions/shards that cannot contain matching results | Depends on key layout and filter expressions |
| **Replica** | Copy of the same shard/partition | Adding replicas does not increase logical shard count |
| **Fan-out** | Number of query branches sent to shards/partitions/nodes | Not always equal to total cluster shards |
| **Hot shard** | Shard receiving disproportionately high load or data | Can happen even on single-shard queries |

### 2.1. A Shard Is Not Necessarily One Machine

One shard can have multiple replicas. One physical node can host data from multiple logical partitions or shards. The system can relocate shards during rebalancing.

~~~mermaid
flowchart LR
    C["Client"] --> R["Query router"]
    R --> S1["Shard 1"]
    R --> S2["Shard 2"]
    R --> S3["Shard 3"]
    S1 --- S1b["Replica 1B"]
    S2 --- S2b["Replica 2B"]
    S3 --- S3b["Replica 3B"]
~~~

This diagram is **conceptual**: in some DBMSs, the coordinator contacts replicas per read consistency; in others, it picks one copy of each shard to execute the query. Never treat this diagram as a protocol spec for every NoSQL engine.

### 2.2. Naming Depends on the Product

- MongoDB uses **shard keys**; `mongos` routes via chunk placement metadata.
- Cassandra uses **partition keys** to determine responsible replicas.
- DynamoDB uses **partition keys** in the data model while managing physical storage partitions internally.
- Redis Cluster routes by **hash slots**.
- Elasticsearch/OpenSearch uses **primary shards**, replica shards, and **custom routing**.

Thus, “single-shard query” is a general model. To state exactly how many nodes it hits, inspect the **query plan and contract of the specific product**.

---

## 3. How Does Sharding Work?

Suppose the application has orders:

~~~text
tenant-1 -> 12,000 orders
tenant-2 -> 25,000 orders
tenant-3 ->  9,000 orders
...
tenant-7 -> 80,000 orders
~~~

A placement strategy by `tenantId` might distribute:

~~~text
Shard A: tenant-1, tenant-7, ...
Shard B: tenant-2, tenant-8, ...
Shard C: tenant-3, tenant-9, ...
~~~

The router needs a rule:

\[
\text{targetShard}=f(\text{shardKey},\text{metadata/topology}).
\]

The function `f` may rely on hashing, range/chunk mappings, partition tokens, or routing tables. It is not always computed via simple modulo; during rebalancing, physical locations can shift.

### 3.1. Hash Sharding

Illustrative example:

\[
\mathrm{bucket}=\mathrm{hash}(\mathrm{tenantId})\bmod S
\]

where \(S\) is the bucket count in a simplified model.

Pros:

- Tends to disperse distinct keys fairly evenly when input distribution fits.
- Equality predicates on the full hash key are usually easy to target.
- Avoids certain hotspots caused by sequential keys.

Trade-offs:

- Adjacent original key ranges do not stay contiguous.
- Queries over a range of original keys may hit many shards.
- One ultra-hot key remains hot even if its hash spreads **distinct keys** evenly.
- Naive modulo does not reflect chunk/token/placement mechanics in real products.

### 3.2. Range Sharding

Example:

~~~text
Shard A: orderId [0000..2999]
Shard B: orderId [3000..5999]
Shard C: orderId [6000..8999]
~~~

Pros:

- Range queries on the key benefit from **partition pruning**.
- Useful for time-based or ID-interval workloads.

Trade-offs:

- Ascending `orderId`/timestamps pile new writes onto the trailing shard.
- Skewed range distributions cause uneven data and load.
- Queries on non-shard-key attributes still scatter.

### 3.3. Composite Shard Keys

Logical key examples:

~~~text
(tenantId, orderMonth)
(tenantId, bucketId)
(region, productId)
~~~

Benefits: serves queries scoped by tenant, month, or bucket.

However, **filtering on part of a composite key** does not guarantee targeting a single shard. Behavior depends on field order, hash/range semantics, chunk placement, and the query planner.

For instance:

~~~text
Query tenantId = tenant-7, orderMonth = 2026-11
  -> can route narrowly.

Query tenantId = tenant-7, without orderMonth
  -> may need multiple buckets/shards.

Query orderMonth = 2026-11, without tenantId
  -> may require wide fan-out.
~~~

You cannot deduce merely from two field names that every query with `tenantId` hits one physical shard.

---

## 4. Targeted Queries: When the Router Knows Where to Ask

A **targeted query** carries predicates sufficient for the router to narrow execution to one or a few shards that could hold matching results.

Example with a single-field hashed shard key `tenantId`:

~~~json
{
  "tenantId": "tenant-7",
  "orderId": "order-9001",
  "status": "PAID",
  "createdAt": "2026-11-14T08:00:00Z"
}
~~~

Query:

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  status: "PAID"
});
~~~

If `tenantId="tenant-7"` maps to one shard in the active layout, the router does not need to broadcast to all shards.

### 4.1. Targetability Depends on the Shard Key

Key questions:

- Does the filter constrain the **exact shard-key fields**?
- Is the constraint equality or range?
- Are all required composite-key components present?
- Is the filter in a form the planner can prune on?
- Is routing metadata up to date?
- Are rebalancing or migrations requiring extra coordination?

Do not merely ask: “Is `tenantId` in the `WHERE` clause?”

### 4.2. Targeted Does Not Mean Fast Without Indexes

Suppose `tenant-7` holds 50 million Orders on one shard.

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  status: "PAID"
});
~~~

Without a supporting index, the targeted shard still scans huge numbers of records. A query hitting 1 shard can be slower than a query hitting 8 shards where each uses an efficient index.

Measure at least **two independent dimensions**:

1. **Routing:** how many shards are touched?
2. **Execution:** on each shard, how many records/index keys are read and how much I/O is consumed?

### 4.3. Targeted Can Mean a Few Shards, Not Strictly One

For a ranged shard key on order date:

~~~text
Shard A: months 01-04
Shard B: months 05-08
Shard C: months 09-12
~~~

Querying months `10–11` hits only C, while months `08–10` hits B and C. Both benefit from **partition pruning**, even though one query touches more than one shard.

### 4.4. Do Not Overlook Replicas

A query logically targeting one shard can still involve multiple replicas for consistency; e.g., Cassandra `LOCAL_QUORUM` reads multiple replicas for **one partition**.

Distinguish:

- Number of **logical partitions/shards** targeted.
- Number of **replicas** contacted.
- Number of **RPCs** and coordinator stages.

---

## 5. Scatter–Gather: When Many Shards Must Be Queried

If a filter omits the shard key, the router may not know which shards hold matches.

~~~javascript
db.orders.find({
  status: "PAID"
});
~~~

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as Query router
    participant A as Shard A
    participant B as Shard B
    participant D as Shard C

    C->>R: Find status=PAID
    R->>A: Execute local filter
    R->>B: Execute local filter
    R->>D: Execute local filter
    A-->>R: Local results
    B-->>R: Local results
    D-->>R: Local results
    R->>R: Merge / sort / aggregate
    R-->>C: Global result
~~~

Steps:

1. **Scatter:** dispatch the query to shards potentially holding data.
2. **Local execution:** each shard runs filters, indexes, aggregations, or sorts locally.
3. **Gather:** return records or partial results to the coordinator.
4. **Merge:** combine partials into the final logical result.
5. **Respond:** stream/paginate back to the client per consistency policy.

### 5.1. Scatter Does Not Automatically Mean a Full Table Scan

If `status` is well indexed on every shard, each shard uses its local index to locate matches. The query fans out to 12 shards yet **does not read all 120 million documents**.

The reverse also holds: without an index, all 12 shards scan massive records at huge cost.

### 5.2. Fan-Out Does Not Always Equal Total Cluster Shards

Routers can prune irrelevant shards via:

- Equality or range predicates on the shard key.
- Daily/monthly partitions/buckets.
- Routing metadata.
- Queries over a small known set of tenants/keys.
- Engine-supported index-level or partition-level pruning.

Measure **actual shards contacted**, never defaulting to total cluster shard count.

### 5.3. When Scatter–Gather Is Necessary

Some use cases are inherently global:

- Total revenue across all tenants.
- Top 100 best-selling products system-wide.
- Keyword search across all authorized tenants.
- Cross-region fraud detection.
- Enterprise-wide monthly reports.
- Administrative or offline analytics.

The goal is not to **ban all multi-shard queries**, but to place them on appropriate infrastructure, schedules, and resource budgets.

---

## 6. Comparing Targeted vs. Scatter–Gather

| Criterion | Targeted Query | Multi-Shard Query |
|---|---|---|
| Routing | Usually pinpoints shard from key/metadata | Must dispatch to multiple candidate shards |
| Branch count | Typically low | Scales with shards/buckets contacted |
| Network | Fewer exchange endpoints | Many RPCs and partial result transfers |
| Query planning | Narrow coordination scope | Needs scatter/merge and sometimes multi-stage plans |
| Local indexes | Still crucial | Crucial on **every shard** |
| Latency | Less exposed to other slow shards | Often dictated by the slowest awaited branch |
| Aggregations | Often computed locally | Must combine partial states |
| Global sorting | Easier if all data is local | Requires merge sort / top-K |
| Pagination | Local cursors/indexes simpler | May require multi-cursor/merge state |
| Failures | Target shard outage affects request | Any single shard failure affects global result |
| Consistency | Narrower scope | Global snapshots/watermarks harder |
| Capacity | Hot shard can bottleneck | Coordinator, network, and many shards bear load |
| Typical tuning | Indexes, keys, avoiding hot keys | Pruning, pre-aggregation, bounded fan-out |
| Cost | Depends on data inside target shard | Depends on total reads and merge overhead |

**There is no rule “1 shard is always better than 2 shards”.** The right answer depends on access patterns, indexes, data volume, and SLOs.

---

## 7. Cost Model and Tail Latency

Suppose a request targets \(S\) shards running in parallel.

A simplified model:

\[
T_{\text{query}}
\approx
T_{\text{route}}
+
\max_{i=1..S} T_{\text{shard},i}
+
T_{\text{merge}}
+
T_{\text{network}}.
\]

This is an **intuitive model**, not an exact formula for every engine. Under concurrency caps, multi-round scatters, or streaming pipelines, latency also depends on scheduling, queues, and batch counts.

### 7.1. Why Wait for the Slow Shard?

If a request requires **complete results**, the coordinator cannot finish while any required shard is still pending.

Example:

~~~text
Shard A:  8 ms
Shard B: 12 ms
Shard C: 35 ms
Shard D: 10 ms

Coordinator needs results from all four shards.
~~~

Running in parallel, local execution waits near the slowest branch (**35 ms**), plus routing/merge/network overhead.

If the query contract allows partial results or approximate answers, behavior differs; document this explicitly to users.

### 7.2. Tail Latency Grows with Fan-Out

Suppose each shard independently responds within 100 ms with 99% probability. If **all 12 shards** are needed:

\[
P(\text{all shards under 100 ms})
\approx0.99^{12}
\approx0.886.
\]

Roughly **88.6%**, no longer 99%, under independence and identical distribution assumptions.

This is an illustrative calculation. In real systems, shard latencies correlate via shared networks, disks, GC, coordinators, or overload; never treat this number as a production SLA.

### 7.3. Parallelism Can Increase Throughput

A multi-shard query can finish faster than a huge single-shard scan because shards utilize independent CPU and I/O resources concurrently.

Yet that does not make it “cheap”: aggregate I/O and interference with other tenants still rise.

### 7.4. Coordinator Overhead

The coordinator may need to:

- Buffer intermediate results.
- Merge by sort key.
- Aggregate partial states.
- Track multi-shard cursors.
- Retry failed branches.
- Maintain session/consistency metadata.
- Allocate memory for group-by or distinct.

Under concurrent global queries, **the coordinator bottlenecks** even before individual shards saturate.

### 7.5. Measure by Request Class

Differentiate:

~~~text
GET /orders/me         -> usually narrow target
GET /orders/search     -> may target a subset
GET /admin/all-orders  -> usually fan-out
GET /analytics/revenue -> belongs on a separate read model/OLAP store
~~~

Separate SLOs prevent optimizing the wrong critical path.

---

## 8. Shard Keys and Access Patterns: Decide Upfront

A good shard key must reflect **the questions the application needs to answer**, not just evenly divide bytes.

### 8.1. Start from the Query List

Example:

| Query | Frequency | Tenant-Scoped? | Target Latency |
|---|---|---|---|
| Orders of one customer in tenant | Very high | Yes | Low p99 |
| Order details by ID | High | Yes with good API design | Low p99 |
| Weekly report within tenant | Medium | Yes | Seconds acceptable |
| Top products across all tenants | Low | No | Batch/analytics |
| Lookup by payment ID | Medium | Maybe not | Needs index or lookup table |
| Find orders on a day globally | Low/medium | No | Accept fan-out or read model |

Choose a shard key giving **the most important queries** clean routing. No single shard key makes arbitrary queries single-shard.

### 8.2. Shard Key `tenantId`

Pros:

- Per-tenant queries target easily.
- Easy to enforce tenant boundaries in APIs.
- Good locality for intra-tenant operations.

Cons:

- Huge/hot tenants cannot spread load if all tenant data is pinned to one shard.
- Lookups by `orderId` without `tenantId` may scatter.
- System-wide queries fan out.

### 8.3. Hashed `orderId` Shard Key

Pros:

- Disperses writes across many order IDs.
- Lookups by `orderId` target one shard when full key is present.
- Avoids hotspots from sequential order IDs.

Cons:

- `GET /tenants/{id}/orders` lacks `orderId` and may fan out.
- Per-tenant/time reports lose locality.
- Range queries on `orderId` no longer route contiguously.

### 8.4. Composite Key `tenant + bucket`

Example:

~~~text
tenantId = tenant-7
bucket = 2026-11
orderId = order-9001
~~~

Benefits:

- Queries for a tenant + month hit a relatively narrow scope.
- Bounds partition/bucket size.
- Fits time-series or order-history data.

Trade-offs:

- Querying 24 months hits up to 24 logical buckets.
- A super-hot tenant within one month can still be a hotspot.
- Knowing only `orderId` without `bucket` requires finding the bucket or a lookup index.
- One logical bucket does not necessarily equal one physical shard on every engine.

### 8.5. Do Not Pick Solely for High Cardinality

High cardinality aids dispersion, yet verify:

- Is per-key request rate skewed?
- Which records must queries group together?
- Can one partition grow too large?
- Are transactions needed across a group of records?
- Does the client know the shard key at request time?
- Does the key mutate over time?
- How many global search/secondary indexes are needed?
- How do routing and migration behave as shard count grows?

**A shard key is simultaneously a load-distribution decision and a routing-capability decision.**

---

## 9. MongoDB: Targeted Queries vs. Scatter–Gather

A MongoDB sharded cluster typically uses `mongos` to route to shards via the **shard key and chunk placement metadata**.

### 9.1. Orders Collection Example

Suppose documents look like:

~~~json
{
  "_id": "order-9001",
  "tenantId": "tenant-7",
  "customerId": "customer-42",
  "status": "PAID",
  "totalVnd": 750000,
  "createdAt": "2026-11-14T08:00:00Z"
}
~~~

With a collection sharded by **hashed shard key `tenantId`**:

~~~javascript
// Illustrates sharding configuration command.
// Use only after planning indexes, data,
// MongoDB version, and cluster topology.
sh.shardCollection(
  "shop.orders",
  { tenantId: "hashed" }
);
~~~

This illustrates schema setup. Configuring a real sharded collection requires checking index prerequisites, uniqueness, shard-key rules, existing data, and MongoDB version behavior. Never run examples blindly in production.

### 9.2. Query with Full Shard Key: Can Target One Shard

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  status: "PAID"
});
~~~

With equality on the **full single-field hashed shard key**, the router pinpoints the shard owning that key value.

### 9.3. Query Missing Shard Key: Usually Scatters

~~~javascript
db.orders.find({
  status: "PAID"
});
~~~

Since `status` does not determine shard placement, the router typically dispatches to all shards that might hold matches.

### 9.4. Compound Index for Local Execution

Even when the router targets the right shard, an index is needed for local filtering/sorting:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
~~~

Example:

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  status: "PAID"
})
.sort({
  createdAt: -1,
  _id: -1
})
.limit(50);
~~~

Indexes help the shard filter and return results in order efficiently. Inspect actual execution plans, selectivity, cardinality, and index usage rather than guessing solely from field order.

### 9.5. Using `explain` to Observe Routing

~~~javascript
db.orders.find({
  tenantId: "tenant-7",
  status: "PAID"
}).explain("executionStats");
~~~

And:

~~~javascript
db.orders.find({
  status: "PAID"
}).explain("executionStats");
~~~

Depending on MongoDB version and plan shape, output shows participating shards, documents/index keys examined, merge stages, and execution statistics. **Explain JSON structure varies across versions and plans**; aim to verify **targeted vs. scatter and actual work done**, rather than hardcoding a single explain field name.

### 9.6. Range Queries on a Hashed Shard Key

~~~javascript
db.orders.find({
  tenantId: { $gte: "tenant-1", $lt: "tenant-9" }
});
~~~

Do not assume a range query on raw tenant values targets a contiguous slice of shards when the key is hashed. Hashing preserves equality routing, not original range order.

### 9.7. An Oversized Tenant

Sharding solely by `tenantId` concentrates every Order of a massive tenant under one shard-key value, creating hotspots or limiting load splitting in certain layouts.

An alternative includes `orderId`, time buckets, or virtual buckets in the shard key. Then queries specifying only `tenantId` **may touch multiple shards**. That is the practical trade-off between **locality and dispersing hot tenants**.

### 9.8. Updating Multiple Documents/Shards

MongoDB supports transactions within eligible scopes and topologies, including certain cross-shard cases, with higher cost/limits than single-document writes. Never equate “targeted query” with automatic atomicity across multi-document updates or aggregations.

---

## 10. Cassandra: Partition Keys Dictate the Access Path

Cassandra is built around **partition-key** access. Schema design must begin with the queries to serve.

### 10.1. Table by Tenant and Month

~~~sql
CREATE TABLE orders_by_tenant_month (
  tenant_id text,
  order_month text,
  created_at timestamp,
  order_id text,
  customer_id text,
  status text,
  total_vnd bigint,
  PRIMARY KEY (
    (tenant_id, order_month),
    created_at,
    order_id
  )
) WITH CLUSTERING ORDER BY (
  created_at DESC,
  order_id ASC
);
~~~

In this table:

- The partition key is **`(tenant_id, order_month)`**.
- Clustering columns are **`created_at`, `order_id`**.
- Rows for one tenant and month group into the same **logical partition**.
- Putting month in the partition key bounds partition size over time.

### 10.2. Querying One Partition

~~~sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_tenant_month
WHERE tenant_id = 'tenant-7'
  AND order_month = '2026-11'
LIMIT 50;
~~~

Both partition-key components are supplied, so Cassandra identifies the responsible replica set. The query may be served by one or multiple replicas depending on consistency level.

**One logical partition does not mean one RPC or one physical machine**, especially when `LOCAL_QUORUM` contacts multiple replicas.

### 10.3. Clustering-Column Ranges

~~~sql
SELECT order_id, created_at, status, total_vnd
FROM orders_by_tenant_month
WHERE tenant_id = 'tenant-7'
  AND order_month = '2026-11'
  AND created_at >= '2026-11-10T00:00:00Z'
  AND created_at <  '2026-11-15T00:00:00Z';
~~~

Once the full partition key is provided, the query slices a clustering-key range inside the partition.

### 10.4. Querying 12 Months

Requirement:

~~~text
Show the 50 newest orders
of tenant-7 over the last 12 months.
~~~

With this schema, the app typically reads multiple `order_month` partitions and merges results. You cannot omit `order_month` from the partition key and expect Cassandra to optimize a table-wide query automatically.

A bounded fan-out strategy across 12 partitions:

~~~text
P1 = (tenant-7, 2026-11)
P2 = (tenant-7, 2026-10)
...
P12 = (tenant-7, 2025-12)
~~~

Since rows sort newest first, the app can query the newest month and walk backward only until 50 orders are gathered per exact ordering rules—often avoiding all 12 queries when 50 orders already exist in the current month.

Yet for a **full-period global aggregate**, you must inspect all relevant partitions or maintain a summary/read model.

### 10.5. Never Use `ALLOW FILTERING` to “Patch” a Mismatched Schema

Queries missing the partition key or lacking index support can scan huge data and hit CQL restrictions.

`ALLOW FILTERING` does not make cluster-wide scans cheap; it merely enables certain filters at potentially steep cost. Build dedicated query tables, materialized views, or search/analytics layers instead of forcing an OLTP table to serve every ad-hoc query.

### 10.6. Cassandra Has Multiple Replicas per Partition

With `RF=3` and `CL=LOCAL_QUORUM`, a single-partition query still coordinates multiple replicas in the local DC. **Partition routing scope** and **replica consistency** are two separate axes.

### 10.7. A Second Table for Another Query

If an API often looks up Orders by `order_id`, add another query table:

~~~sql
CREATE TABLE order_by_id (
  order_id text PRIMARY KEY,
  tenant_id text,
  order_month text,
  status text,
  total_vnd bigint
);
~~~

This is **query-driven denormalization**. The system must manage multi-table updates and cross-table consistency via proper workflows. A separate table speeds up `order_id` lookups without making multi-partition table updates atomic like a single SQL transaction.

---

## 11. DynamoDB: Key-Based `Query` vs. Table-Wide `Scan`

DynamoDB uses a **partition key** and optional **sort key** as the primary key of a table/index.

### 11.1. Key Design by Tenant and Month

Logical schema example:

~~~text
PK = TENANT#tenant-7#MONTH#2026-11
SK = ORDER#2026-11-14T08:00:00Z#order-9001
~~~

Items sharing a PK are ordered by sort key for chronological queries.

### 11.2. `Query` with Key Condition

Illustrative AWS SDK for JavaScript v3:

~~~javascript
import { QueryCommand } from "@aws-sdk/lib-dynamodb";

const result = await documentClient.send(
  new QueryCommand({
    TableName: "Orders",
    KeyConditionExpression:
      "PK = :pk AND SK BETWEEN :start AND :end",
    ExpressionAttributeValues: {
      ":pk": "TENANT#tenant-7#MONTH#2026-11",
      ":start": "ORDER#2026-11-01",
      ":end": "ORDER#2026-11-30~"
    },
    ScanIndexForward: false,
    Limit: 50
  })
);
~~~

This snippet relies on lexicographically ordered string sort keys with consistent timestamp/ID formatting. In production, carefully verify exact range bounds, timezones, and pagination; `~` is just an illustrative upper-bound character, not a universal pattern for every schema.

Key point: `Query` requires partition-key equality, focusing on a **logical item collection**. DynamoDB manages internal physical partitions/splits; **do not assume one PK permanently equals one physical shard**.

### 11.3. Querying Across Multiple Months

To fetch 12 months, the app issues multiple `Query` calls across distinct PKs. You can stop early when the access pattern permits, or merge top-K across months when exact global ordering is required.

At scale, bound fan-out and handle **one or more `LastEvaluatedKey` tokens**, rather than assuming one `Query` response holds all data.

### 11.4. `Scan` with Filter

~~~javascript
import { ScanCommand } from "@aws-sdk/lib-dynamodb";

const result = await documentClient.send(
  new ScanCommand({
    TableName: "Orders",
    FilterExpression: "#s = :paid",
    ExpressionAttributeNames: {
      "#s": "status"
    },
    ExpressionAttributeValues: {
      ":paid": "PAID"
    }
  })
);
~~~

`Scan` reads broadly across the table and **filters only after reading**. `FilterExpression` does not turn it into a key-based `Query`, nor does it reduce consumed read capacity like a targeted index.

Never use `Scan` on high-volume, low-latency request paths merely because few items survive the filter.

### 11.5. GSIs for Alternate Access Patterns

To look up Orders by payment ID or status, a Global Secondary Index provides a separate access path.

However:

- A GSI maintains its own key and storage/access layout.
- GSIs offer **eventual-consistent reads**, not strongly consistent reads like the base table.
- A GSI with a low-cardinality partition key like `status` creates hot keys when `PAID` dominates.
- Querying a GSI by `status` does not make global aggregates cheap when the value matches huge datasets.

### 11.6. Pagination Details and Processing Limits

A `Query`/`Scan` response can paginate at service size limits (in DynamoDB, per-page data read limits apply before filtering) and returns `LastEvaluatedKey` to continue. `Limit` caps **items evaluated**, not guaranteed items returned after filtering.

Never treat returning fewer items than `Limit` as proof of completion if `LastEvaluatedKey` is still present.

### 11.7. Strong Reads Do Not Equal a Global Snapshot

Base-table `GetItem`/`Query` can request `ConsistentRead: true` where supported. That does not turn a loop of 12 `Query` calls across PKs or regions into an atomic global snapshot.

---

## 12. Redis Cluster: Hash Slots and Multi-Key Boundaries

Redis Cluster distributes keys across **16,384 hash slots** per Redis Cluster hashing rules; slots are assigned to nodes.

### 12.1. A Key Has a Deterministic Slot

~~~text
Key: order:9001
Hash slot: CRC16(key) mod 16384
~~~

A topology-aware Redis Cluster client routes commands by slot and handles redirects when placement shifts.

### 12.2. Hash Tags to Colocate Keys in One Slot

Keys:

~~~text
{tenant-7}:orders:9001
{tenant-7}:orders:9002
{tenant-7}:orders:index
~~~

share `{tenant-7}`, so they hash by `tenant-7` per hash-tag semantics, allowing valid Redis Cluster multi-key operations in one slot.

**This is a locality strategy**, yet it can create a **hot slot** if all keys of a massive tenant pile onto one node.

### 12.3. Cross-Slot Multi-Key Operations

For instance, `MGET` or a Lua script referencing keys in different slots can be rejected by Redis Cluster with `CROSSSLOT` depending on command rules.

Redis Cluster does not execute arbitrary distributed transactions/aggregations across all slots like a SQL engine. The application or query layer must fan out and merge when reading keys spanning slots.

### 12.4. `MOVED` and `ASK`

When cluster topology changes, clients can receive `MOVED` or `ASK` redirects per Redis Cluster protocol, requiring client routing-cache updates.

Never hardcode node IDs from hashes and bypass redirects; use a compliant Redis Cluster client.

### 12.5. Durability and Consistency Are Separate Questions

Routing a key to the right slot does not mean:

- Replicas have received the write.
- AOF has fsynced.
- Reads from replicas are fresh.
- Multi-key workflows are atomic across slots.

Routing answers “where to send”; durability/replication/atomicity address different guarantees.

---

## 13. Elasticsearch/OpenSearch: Routing and Search Fan-Out

Elasticsearch/OpenSearch typically searches across an index's **primary shard groups** and combines results from participating shards. A search can fan out to many shards and merge partial results.

### 13.1. Default Index Query

~~~http
GET /orders/_search
Content-Type: application/json

{
  "query": {
    "term": {
      "status.keyword": "PAID"
    }
  },
  "size": 20
}
~~~

This query may search many shards of `orders`, depending on index topology, alias/filters, and query planner. The shards searched need not include every replica copy; search uses one eligible copy per shard group.

### 13.2. Custom Routing When Indexing and Searching Align

When documents were **indexed with routing key `tenant-7`**, queries can pass matching routing:

~~~http
GET /orders/_search?routing=tenant-7
Content-Type: application/json

{
  "query": {
    "bool": {
      "filter": [
        { "term": { "tenantId.keyword": "tenant-7" } }
      ]
    }
  },
  "size": 20
}
~~~

Routing can shrink the shard set searched per index rules. However:

- Routing **must match how documents were indexed**, or results will be missed.
- Some partitioned-routing modes still target multiple shards.
- `routing=tenant-7` **is not an authorization check**; filters and authz remain mandatory.
- An overly hot tenant can create a shard hotspot.
- Check exact version and index configuration details.

### 13.3. Search Engines Do Not Replace Source Transactions

A document recently committed in the source DB may not yet appear in the search index due to CDC/indexing lag or refresh intervals.

Stale search results reflect **index freshness**, not necessarily a failed source write.

### 13.4. Multiple Shards and Top-K

A top-20 search gathers candidates across multiple shards and merges by score/sort. Resource cost depends on shard count, hit counts, scoring, aggregations, and engine config. Never assume returning 20 hits means the engine read only 20 documents.

---

## 14. Global `ORDER BY` and `LIMIT`: You Cannot Grab Any 20 Rows

Query:

~~~sql
SELECT *
FROM Orders
WHERE status = 'PAID'
ORDER BY createdAt DESC, orderId DESC
LIMIT 20;
~~~

If data spans 8 shards, each shard holds items from different timestamps. For **global top 20**, the coordinator cannot take 20 rows from a single shard.

### 14.1. K-Way Merge

Suppose each shard filtered and sorted by the same total order:

~~~text
Shard A: [99, 94, 70, ...]
Shard B: [98, 95, 90, ...]
Shard C: [97, 93, 89, ...]
~~~

Merged:

~~~text
Global: [99, 98, 97, 95, 94, 93, 90, 89, ...]
~~~

A heap-based k-way merge costs roughly:

\[
O(K\log S)
\]

for the first `K` results across `S` sorted streams, excluding local sort/filter and disk/index read cost.

### 14.2. Is Fetching Top-K from Each Shard Enough?

Given the **same filter**, the **same deterministic total ordering**, and each shard returning its **complete local top K**, every record in the global top K is guaranteed to appear in its owning shard's top K.

Thus you can do:

~~~text
S=12 shards
K=20
Each shard sends at most 20 candidates.
Coordinator merges up to 240 candidates -> global top 20.
~~~

This reduces network transfer, yet **does not mean each shard read only 20 records**. Each shard may still use indexes or scan many records to find its valid top K.

### 14.3. Need a Deterministic Tie-Breaker

If multiple Orders share `createdAt`, sorting only by `createdAt DESC` yields unstable ordering across requests.

Add a unique/total-order tie-breaker, e.g.:

~~~text
ORDER BY createdAt DESC, orderId DESC
~~~

where supported. Across distributed shards, every shard must share the exact same comparator; never rely on local insertion order as a tie-breaker.

### 14.4. `LIMIT` Does Not Replace Proper Filtering

If a filter is applied **after** shards truncate to top 20, the global result can miss qualifying records. Planners must apply filters before sorting/truncating.

### 14.5. Deep `OFFSET` Is Very Expensive

Example:

~~~text
OFFSET 500000 LIMIT 20
~~~

Coordinators must process huge candidate streams before discarding the prefix. Fan-out and sort memory spike.

Prefer **keyset pagination**, cursors, or `search_after` with stable ordering, per database support.

---

## 15. Cross-Shard Pagination

Suppose a client fetches two pages of 20 Orders each. Page 1 and Page 2 occur at different points in time.

### 15.1. `OFFSET` Pagination on Mutating Data

~~~text
T1: Page 1 fetches records 1..20.
T2: 3 new Orders are inserted at the top of the list.
T3: Page 2 uses OFFSET 20.
~~~

Page 2 may repeat records already seen on Page 1 or skip others, depending on ordering and mutations.

This happens on a single shard too, but across shards **multiple cursors and merge state** make it harder to reason about.

### 15.2. Keyset Pagination

Using sort order:

~~~text
createdAt DESC, orderId DESC
~~~

Page 1 returns a cursor:

~~~json
{
  "lastCreatedAt": "2026-11-14T08:00:00Z",
  "lastOrderId": "order-9001"
}
~~~

The next page filters for “strictly smaller than the returned sort-key pair” under descending order:

~~~text
createdAt < lastCreatedAt
OR (createdAt == lastCreatedAt AND orderId < lastOrderId)
~~~

This is a logical template; exact syntax depends on DBMS/indexes. Validate cursor integrity, tenant scope, sort/filter version, and expiration.

### 15.3. Keyset Pagination Does Not Create a Snapshot

If records update/delete or insert between pages, keyset pagination avoids some `OFFSET` drift yet **does not guarantee all pages share one snapshot**.

If a report requires consistency at `T0`, use snapshots, read timestamps, or DBMS point-in-time mechanisms, usually at higher cost.

### 15.4. Multi-Shard Cursors

A coordinator may need to track:

- Position on each shard.
- Global last sort key.
- Query/filter.
- Topology version.
- Snapshot/consistency context.
- Which shards are exhausted.

Never pass a bare `page=2` and assume global order stays immutable.

---

## 16. `COUNT`, `SUM`, `AVG`, `GROUP BY`, and `DISTINCT`

Distributed aggregations typically run in two phases: **partial aggregation per shard** and **merge at the coordinator**.

### 16.1. `COUNT`

Each shard counts locally:

~~~text
A:  120 records
B:   80 records
C:  200 records
~~~

Coordinator sums:

\[
COUNT_{\text{global}}=120+80+200=400.
\]

This is exact when shards hold disjoint records, run identical filters, and share a valid snapshot/time scope.

If reads hit shards at different instants during concurrent writes, the total may not correspond to **a single global snapshot**.

### 16.2. `SUM`

Each shard computes a local sum and the coordinator adds them:

\[
SUM_{\text{global}}=\sum_{i=1}^S SUM_i.
\]

Watch out for numeric overflow, monetary precision, and currency conversion, not just sharding.

### 16.3. `AVG`

Never average local shard averages when shards have unequal record counts.

Wrong:

\[
AVG\ne\frac{AVG_A+AVG_B}{2}
\]

when A and B have different counts.

Right:

\[
AVG_{\text{global}}
=\frac{\sum_i SUM_i}{\sum_i COUNT_i}.
\]

Example:

~~~text
Shard A: 100 orders, avg=10
Shard B:  10 orders, avg=100
~~~

\[
AVG_{\text{global}}
=\frac{100\cdot10+10\cdot100}{110}
=\frac{2000}{110}
\approx18.18.
\]

Averaging the two local averages yields `55`, which is **wrong**.

### 16.4. `GROUP BY`

Each shard emits per-group partial states:

~~~text
A: status=PAID -> 150, CANCELLED -> 20
B: status=PAID ->  80, CANCELLED -> 30
~~~

The coordinator merges by group key. With **high group cardinality**, memory/network overhead rises sharply because many group buckets must be transferred rather than a few scalars.

### 16.5. `DISTINCT`

Exact global `DISTINCT` can require exchanging or deduplicating huge key sets when values repeat across shards.

Some engines offer approximate distinct algorithms like HyperLogLog to cut memory/network with a bounded **error margin**. Use only if business rules allow; transaction counts, money, or quotas generally need exact math.

### 16.6. Pre-Aggregation

For a common dashboard:

~~~text
Daily revenue per tenant
~~~

you can maintain an aggregate table:

~~~text
(tenantId, day) -> paidOrderCount, revenueVnd
~~~

updated as Orders change. This eliminates read-API fan-out, yet requires handling delayed updates, retried events, refunds, adjustments, idempotency, and freshness SLOs.

Never treat a materialized summary as a perfect snapshot simply because its key lookup is fast.

---

## 17. Joins and Cross-Shard Relational Queries

NoSQL favors access-pattern-aligned and denormalized data. When two collections/tables are sharded differently:

~~~text
Orders  sharded by tenantId
Users   sharded by userId
~~~

joining Orders with Users by `customerId` may require:

- Multiple round trips.
- Coordinator-side joins.
- Moving data between shards.
- Querying two separate systems.
- Read models holding snapshots of display fields.

### 17.1. Local Joins

If co-joined records are **colocated** by a matching key, joins become cheaper—provided the database supports joins/lookups and routing under that condition.

Never assume “both collections have `tenantId`” suffices for local joins if shard keys, chunk placements, or execution strategies differ.

### 17.2. Intentional Denormalization

Orders can embed:

~~~json
{
  "orderId": "order-9001",
  "tenantId": "tenant-7",
  "customerId": "customer-42",
  "customerDisplayNameAtPurchase": "An Nguyen",
  "totalVnd": 750000
}
~~~

Storing the name at purchase time can be domain-accurate (historical snapshot). If the latest name is needed instead, define how denormalized fields stay updated.

### 17.3. Multi-Shard Transactions

Some NoSQL databases support cross-shard transactions within defined limits, usually at higher cost than single-item operations. Never jump from “scatter–gather queries work” to “cross-shard transactions are automatic”.

### 17.4. When to Separate OLTP and OLAP?

If global queries, joins, and heavy aggregations continually compete for CPU/I/O with checkout paths, consider:

~~~text
Operational NoSQL (OLTP)
  -> CDC / event pipeline
    -> Analytics warehouse / OLAP / search read model
~~~

Accept and monitor lag and consistency differences between source and reporting. This is an architectural trade-off, not free.

---

## 18. How Does Single-Shard vs. Multi-Shard Consistency Differ?

When data spans shards, separate at least two layers:

1. **Replica consistency within one shard/partition.**
2. **Snapshot/transaction consistency across multiple shards/partitions.**

### 18.1. One Partition, Multiple Replicas

Cassandra querying one partition at `CL=LOCAL_QUORUM` contacts replicas in the local DC. It is one logical partition query, yet multiple replicas participate.

### 18.2. Multiple Shards Read at Different Times

Suppose a revenue dashboard sums:

~~~text
Shard A read at T1
Shard B read at T2
Shard C read at T3
~~~

During ongoing transactions, the result mixes instants without a global snapshot.

An arithmetically accurate global `SUM` **does not automatically represent a consistent point-in-time snapshot**.

### 18.3. Read-Your-Writes

If a user saves an Order on Shard A while the list screen reads from a search index or lagging replica, the new Order may not appear immediately.

Targeted routing to Shard A reduces complexity, yet RYW still requires **aligned read/write consistency policies and read paths**.

### 18.4. Cross-Shard Transactions

To deduct stock on Shard X and create an Order on Shard Y atomically, you need a **transaction protocol** covering both or a workflow with compensation/reconciliation. A scatter–gather `SELECT` does not create atomic writes.

### 18.5. Network Partitions and Partial Results

If 1 out of 12 shards fails to respond:

- Strong/global queries may need to fail or time out.
- Search UIs may accept partial hits if supported and clearly labeled.
- Financial reports must never silently drop the failed shard and report an incomplete sum as complete.

**Result completeness is part of the API contract.**

### 18.6. Durability Differs from Visibility

A write ACKed and journal-synced on Shard A per policy does not mean a global search index or Shard B reflects that version yet. Source durability and read-model freshness are separate questions.

---

## 19. Failure Modes: Multi-Shard Queries Have More Failure Points

Suppose a request needs 8 shards and one times out:

~~~text
Shard A: success
Shard B: success
Shard C: success
Shard D: timeout
Shard E: success
Shard F: success
Shard G: success
Shard H: success
~~~

### 19.1. Three Common Policies

**All-or-nothing read:** fail the request if any required shard is missing. Suits reports requiring completeness, at lower availability when a branch fails.

**Partial read:** return results from healthy shards alongside explicit metadata (`partial=true` or missing-shard info). Suits certain search or annotated dashboards, **not all business flows**.

**Retry/fallback:** retry the failing shard, try another replica, or wait. Can amplify latency and load if uncontrolled.

### 19.2. One Slow Shard Delays the Entire Request

Under fan-out, one shard undergoing compaction, GC, disk saturation, or cold caches induces global tail latency.

Monitor latency **per shard**, not only overall API p99.

### 19.3. Retry Storms

If all 12 shards are overloaded and clients retry the entire query after timeouts, every retry fires 12 more branches. Retry storms deepen outages.

Mitigations:

- Deadlines and retry budgets.
- Backoff with jitter.
- Circuit breakers.
- Fan-out/concurrency caps.
- Downstream branch cancellation on client timeout if supported.
- Caches/read models for hot queries.
- Never blindly retry non-idempotent writes.

### 19.4. Rebalancing and Placement Changes

When shards move, routing metadata can briefly go stale; routers/clients must handle protocol redirects/retries without losing or duplicating data.

Never hardcode static `tenantId -> hostname` tables in source code when the DBMS manages dynamic placement.

### 19.5. Quorums Are Not Single-Shard Only

Targeting one partition can still require a replica quorum. Querying many partitions can force the coordinator to run quorum reads **on every partition**, multiplying RPCs significantly.

Never equate `fanout=12 logical partitions` with `12 network requests` across all consistency modes.

---

## 20. Hot Shards: Even Single-Shard Queries Can Bottleneck

A common mistake is forcing **every record of one tenant** onto one shard for locality while ignoring massive tenants.

Example:

~~~text
Tenant A:    100 requests/sec
Tenant B:    200 requests/sec
Tenant C: 50,000 requests/sec
~~~

If all of Tenant C sits on one shard, that shard overloads while others sit idle.

### 20.1. Data Skew vs. Workload Skew

- **Data skew:** one shard holds significantly more data.
- **Workload skew:** one shard absorbs more requests/CPU/I/O.
- **Hot key:** one key or partition accessed disproportionately often.
- **Hot range:** a key interval (e.g., latest timestamps) absorbing writes.
- **Hot query:** an overused fan-out query loading many shards.

A system with evenly sized shards can still suffer severe workload skew.

### 20.2. Remediation Strategies

- Pick shard keys that distribute requests better.
- Use time buckets for large time-bounded datasets.
- Use virtual buckets or salting for ultra-hot tenants, with matching query/merge logic.
- Cache reads where staleness is acceptable.
- Pre-aggregate / maintain materialized views.
- Apply rate-limiting/fairness to heavy tenants.
- Offload analytics workloads from transactional paths.
- Repartition only after understanding migration contracts and costs.

### 20.3. Locality vs. Dispersion Trade-Off

Splitting Tenant C into 16 buckets:

~~~text
(tenant-C, bucket-0)
...
(tenant-C, bucket-15)
~~~

distributes writes more evenly. Yet “all Orders of Tenant C” now queries up to 16 logical buckets and merges.

There is no free lunch: **reducing contention generally raises group-query cost**.

### 20.4. Choosing Buckets from Needs

- Daily access patterns: bucket by day/month.
- Time-independent hot tenants: hash buckets can fit.
- Order-ID lookups needed: store or compute the bucket mapping.
- Frequent tenant-wide aggregates: maintain a summary table.

---

## 21. Bounded Fan-Out and Phased Querying

Not every multi-shard query must hit every shard upfront.

### 21.1. Query Newest First

A 50-item Order history API:

~~~text
1. Query current month.
2. If 50 Orders found, stop.
3. Otherwise query prior month.
4. Continue up to a product-defined time bound.
~~~

If `createdAt` and partition buckets align chronologically, this cuts fan-out dramatically.

**Correctness requirement:** older buckets must never contain newer records than newer buckets under the sort key. If bucketed by ingestion date yet sorted by backfilled business event date, check carefully—never assume early stopping is safe blindly.

### 21.2. Querying an Explicit Set of Tenants

If the frontend supplies tenant IDs `{7, 8, 9}`, the router targets only shards hosting those three tenants instead of all shards.

When querying a set of keys, multiple keys may map to the same shard: physical fan-out can be smaller than logical key count.

### 21.3. Fan-Out Budgets

An API can enforce:

~~~text
maxShardsPerInteractiveQuery = 8
maxTimeRangeMonths = 6
maxReturnedRows = 100
deadlineMs = 500
~~~

These numbers are **design examples**, not universal defaults. For wider ranges, route to async reporting instead of choking interactive paths.

### 21.4. Progressive Results

For searches whose contract allows it, stream or display partial results labeled with completeness. Never present a partial top-20 as an exact global top-20 before global ranking finishes.

### 21.5. Fan-Out Concurrency Limits

If a backend concurrently runs 1,000 requests × 24 shards, branches multiply to 24,000. Cap concurrency at the API/coordinator to protect shards from collapse.

---

## 22. Java API Design: Always Pass the Routing Key When Possible

Suppose an API is:

~~~http
GET /tenants/{tenantId}/orders?status=PAID&limit=50
~~~

The backend extracts `tenantId` from the authenticated path, verifies authorization, and includes it in the DB filter.

### 22.1. MongoDB Java Driver Example

~~~java
import com.mongodb.client.FindIterable;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

public final class OrderQueries {

    private final MongoCollection<Document> orders;

    public OrderQueries(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public FindIterable<Document> listPaidOrders(
        String authorizedTenantId,
        int requestedLimit
    ) {
        if (authorizedTenantId == null ||
                authorizedTenantId.isBlank()) {
            throw new IllegalArgumentException(
                "Tenant is required"
            );
        }

        int limit = Math.max(1, Math.min(100, requestedLimit));

        return orders.find(
                Filters.and(
                    Filters.eq("tenantId", authorizedTenantId),
                    Filters.eq("status", "PAID")
                )
            )
            .sort(
                Sorts.orderBy(
                    Sorts.descending("createdAt"),
                    Sorts.descending("_id")
                )
            )
            .limit(limit);
    }
}
~~~

This illustrates filters, sorts, and limits—not a production HTTP handler. If the collection is sharded by `tenantId` as in Section 9, this equality predicate lets the router narrow the target scope.

### 22.2. Never Accept Arbitrary Unchecked `tenantId`

Wrong:

~~~java
String tenantId = request.queryParam("tenantId");
// Used directly without authorization checks.
~~~

Better:

~~~text
authenticate request
authorize access to tenantId
use authorized tenantId as routing/filter key
~~~

**A routing key does not replace authorization.** An endpoint can be blazing fast while leaking another tenant's data if access checks are flawed.

### 22.3. Queries Without `tenantId` Belong on a Separate Endpoint

Example:

~~~http
GET /admin/reports/orders?from=...&to=...
~~~

Never share a single default handler where `tenantId` is optional, or a client bug turns a targeted query into a cluster-wide scatter.

Global APIs typically require:

- Dedicated admin permissions.
- Mandatory time ranges.
- Rate limits / concurrency budgets.
- Async mode for wide ranges.
- Fan-out and cost monitoring.
- Reading from analytics read models.

### 22.4. Do Not Guess Placement in Java

Instead of hardcoding `tenantId % 12` to target hostnames directly, use topology-aware drivers/routers when the DBMS manages sharding. If sharding at the app tier, build a versioned metadata/epoch service and migration protocol rather than a static modulo.

### 22.5. APIs Can Emit Query Diagnostics

Internally or in traces, record:

~~~json
{
  "queryClass": "TENANT_ORDER_HISTORY",
  "routingKeyPresent": true,
  "targetedShardCount": 1,
  "resultCount": 50,
  "durationMs": 24
}
~~~

This is **illustrative** metadata; actual shard counts must come from query plans/telemetry, never hardcoded to `1` just because `tenantId` was passed.

---

## 23. Indexes and Shard Keys Solve Two Different Steps

### 23.1. Shard Key Answers “Where?”

Routers use the shard key and metadata to decide which shards might hold matching records.

### 23.2. Indexes Answer “How to Find Inside the Shard?”

Once a request reaches a shard, local indexes support:

- Filtering by `status`.
- Time ranges.
- Sorting by `createdAt`.
- Lookups by `orderId`.
- Covering projections depending on the DBMS.

An index on `status` does not tell the router which shard holds that status when the shard key is `tenantId`.

### 23.3. Reading `explain` in Order

Inspect query plans sequentially:

1. **Shard targeting:** how many shards were contacted?
2. **Local execution:** did each shard use an index or scan, how many keys/docs were examined, and how many rows returned?
3. **Merge:** what work did the coordinator perform?
4. **Latency/cost:** slowest shard, network bytes, memory?
5. **Consistency:** which read concern / CL / read path applied?

### 23.4. Secondary Indexes Can Be Local or Global

Across systems:

- Local secondary indexes assist filtering within one partition.
- Global secondary indexes create separate distributed access paths.
- Search indexes may live in a separate engine.
- Materialized views may update eventually.

**Never conclude “an index exists so the query hits one shard”**, as that depends on index placement and product routing semantics.

---

## 24. Tuning Multi-Shard Queries by Workload Class

### 24.1. Interactive Queries

Prioritize:

- Filtering on shard/partition keys whenever possible.
- Fitting indexes.
- Small limits and stable cursors.
- Bounded time ranges.
- Clear timeouts.
- Avoiding unnecessary cross-tenant scans.
- Tracking p99 and shards contacted.

### 24.2. Dashboard Aggregates

Prioritize:

- Daily/hourly summaries.
- CDC/outbox pipelines to keep read models updated.
- Recomputing only affected data windows.
- Caching results when staleness is acceptable.
- Exposing freshness watermarks in responses.
- Reconciling duplicate or missed events.

### 24.3. System-Wide Search

Prioritize:

- Appropriate search engine.
- Tuned routing, aliases, and indexes.
- Clear global top-K and sorting.
- Capping complex query cost.
- Handling shard timeouts gracefully.
- Marking partial results where permitted.

### 24.4. Financial/Batch Reports

Prioritize:

- Explicit snapshots/watermarks.
- Idempotent exports.
- Complete data—never silently skipping failed shards.
- OLAP or data warehouses for heavy joins/aggregations.
- Numeric precision and reconciliation.
- Reporting exact snapshot/cutoff timestamps alongside outputs.

### 24.5. Admin Repairs/Audits

Prioritize:

- Explicit partition boundaries.
- Checkpointed batch scans.
- Throttling to protect OLTP paths.
- Auditing processed record counts.
- Retries and idempotency.
- Never assuming every batch covers the entire dataset atomically.

---

## 25. Migration and Changing the Shard Key

A shard key is not trivial to change in any DBMS. Even when resharding is supported, operations impact:

- Placement metadata.
- Network and disk I/O.
- Query routing.
- Concurrent read/write handling during transfers.
- Transaction/consistency behavior.
- Secondary indexes and CDC.
- Latency of hot tenants.
- Rollback/recovery if migration fails.

### 25.1. When Is Resharding Needed?

Signals:

- One shard consumes most CPU/I/O.
- A large tenant cannot distribute load.
- Targeted query share drops and fan-out climbs after product changes.
- Individual partitions grow oversized.
- Cross-shard transactions account for a high share.
- Current indexes cannot meet p99 SLOs.

### 25.2. Measure Before Migrating

Prior to resharding, measure:

1. Targeted vs. scatter query plans of top endpoints.
2. Top keys and request distributions.
3. Index selectivity and cache hit rates.
4. Size distribution per shard/partition.
5. Fan-out, p95/p99, and coordinator memory.
6. Cross-shard transaction frequency.
7. Whether a new read model solves the problem better than changing the source key.

### 25.3. Never Claim Resharding Makes Every Query Single-Shard

A new shard key optimizing query set A often makes query set B harder. Document trade-offs against **concrete access patterns**.

---

## 26. Worked Example: 120 Million Orders Across 12 Shards

Suppose:

~~~text
Total orders: 120,000,000
Shard count: 12
Average Orders if evenly split: 10,000,000/shard
Global top-K: K=25
~~~

### 26.1. Tenant Query with Matching Shard Key

~~~text
Targeted shards: 1
Local indexed candidates: 25
Global merge: no multi-stream merge needed
~~~

This is ideal; tenant heat/size, replica policies, and indexes still shape real behavior.

### 26.2. System-Wide Status Query

~~~text
Targeted shards: 12
Local top-K: up to 25/shard
Potential merge candidates: up to 12 x 25 = 300
Global result: 25
~~~

`300` is only the **candidate cap transferred for top-K merging**, not how many records each shard scanned/indexed locally.

### 26.3. Adding a Date Filter

Suppose monthly sharding/bucketing lets the router touch only 3 of 12 shards for a range. Fan-out drops from 12 to 3 if the planner/placement supports pruning.

However, if the shard key is hashed `tenantId` alone, filtering `createdAt`—even with an index—**does not cut shard count** when `tenantId` is absent.

### 26.4. If Each Shard Is Slow 1% of the Time

Assuming independence and a fixed latency threshold:

\[
P(\text{all 12 finish on time})=0.99^{12}\approx0.886.
\]

This illustrates tail amplification. Adding replicas or concurrency does not remove the bottleneck if the root cause is shared networking or coordinator saturation.

### 26.5. If One Shard Holds 50% of the Data

Despite 12 shards, work can suffer **data skew**:

~~~text
Shard 1: 60 million Orders
Remaining 11 shards: 60 million Orders total
~~~

Global queries get bottlenecked by Shard 1. Parallel fan-out does not help if the slowest shard carries half the dataset. Re-examine repartitioning, indexes, or summaries.

---

## 27. Building a Decision Table from Access Patterns

For each API, fill in:

| API | Routing Key Available? | Targeted or Multi-Shard? | Index? | Consistency? | Fallback |
|---|---|---|---|---|---|
| `GET /tenants/{id}/orders` | `tenantId` | Targeted if shard key aligns | `Tenant+time` | Per source | Error/retry |
| `GET /orders/{id}` | `orderId`, maybe `tenantId` | Depends on key design | Order ID lookup | Per business rule | Lookup table |
| `GET /admin/orders?status=PAID` | No | Multi-shard/read model | `Status+time` | Freshness policy | Async report |
| `GET /tenants/{id}/monthly-revenue` | `tenant+month` | One or a few buckets | Summary PK | Eventual/strong per source | Recompute |
| `POST /reservations` | `resourceId` | Needs authoritative point | Conditional update | Strong per invariant | Reject/unknown |
| `GET /search?q=...` | Unclear | Search fan-out | Search index | Eventual | Partial if allowed |

### 27.1. Mandatory Questions

- If only `orderId` is known while the shard key is `tenantId`, how does the API find the tenant?
- Can `tenantId` be supplied via an authorized path/header?
- Is an `orderId` lookup table/index required?
- Do report queries need real-time freshness?
- How many months are queried? Is fan-out bounded?
- Are there hot tenants or hot time buckets?
- Does the search index satisfy read-after-write needs?
- If one shard fails, is the API allowed to return partial results?

---

## 28. Monitoring and Observability

| Metric | Meaning |
|---|---|
| Shards targeted per query | Actual fan-out |
| Single-shard query ratio | Share of narrowly routed queries |
| Scatter–gather count/s | Cluster-wide query load |
| Documents/keys examined | Scan/index work |
| Returned rows / examined rows | Selectivity |
| Per-shard p95/p99 | Spot slow/hot shards |
| Coordinator CPU/memory | Merge overhead |
| Network bytes between shards | Inter-shard transfer cost |
| Query timeouts by shard count | Tail amplification |
| Partition size distribution | Skew and oversized-partition risk |
| Hot partition/key rate | Workload skew |
| Cross-shard transaction rate | Coordination cost |
| Deep-page pagination rate | Hard-to-optimize queries |
| Search/index lag | Read-model freshness |
| Replica lag, quorum errors | Consistency/availability |
| Rebalance/migration latency | Placement-change cost |
| Partial-result responses | Search/report completeness |
| Query cost by tenant | Fairness and capacity planning |

### 28.1. Logs Need Sufficient Context

A helpful trace:

~~~json
{
  "requestId": "trace-9001",
  "queryClass": "ORDER_HISTORY",
  "tenantScoped": true,
  "routingKeyUsed": true,
  "shardsContacted": 1,
  "rowsReturned": 50,
  "documentsExamined": 62,
  "durationMs": 26,
  "partialResult": false
}
~~~

This JSON is illustrative. In production, populate counts from trustworthy drivers/plans/telemetry—never hardcode `shardsContacted=1` based on developer assumptions.

### 28.2. Alert on Behavioral Regressions

An endpoint that previously hit 1 shard jumping to 12 shards after a release can spike latency and cost abruptly.

Changes that commonly break routing:

- Dropping a `tenantId` filter during a refactor.
- Rewriting filters into an `OR` that no longer constrains the shard key.
- Switching reads to another read model/index.
- Changing the shard key without updating APIs.
- Forgetting to pass bucket/month.
- Dropping an index supporting local sorting.
- Allowing unbounded search time windows.

Monitoring should alert on **routing regressions**, not merely CPU after the cluster is already overloaded.

---

## 29. Testing Query Routing in Permitted Environments

**Run controlled load tests only in authorized environments; never run cluster-wide scans or fault injection in production without approval.**

### 29.1. Preparing a Dataset

Example:

~~~text
12 shards
100 tenants
Normal tenant: 100,000 orders
Hot tenant: 5,000,000 orders
Orders have status, createdAt, orderId
Indexes supporting tenant/time queries
~~~

This is a hypothetical setup; choose sizes fitting your test environment.

### 29.2. Test A — Targeted Equality

~~~text
Filter: tenantId = tenant-7
Sort: createdAt DESC, orderId DESC
Limit: 50
~~~

Record actual shards contacted, scanned/index keys, p99, memory, and network bytes.

### 29.3. Test B — Missing Routing Key

~~~text
Filter: status = PAID
Sort: createdAt DESC
Limit: 50
~~~

Compare shard count, local index usage, merge work, and total cost.

### 29.4. Test C — Range Pruning

~~~text
Filter: tenant-7 and months 2026-09..2026-11
~~~

Measure which months/partitions are actually touched. Never assume 3 logical buckets literally equal 3 physical shards in every DBMS.

### 29.5. Test D — Skew

Route 60% of traffic to one tenant and observe:

- Which shard spikes in CPU/IOPS?
- Does query p99 degrade?
- Are there queues or throttling?
- Is a different bucket/shard key needed?

### 29.6. Test E — One Slow Shard

In staging, inject latency on one shard using approved tooling and measure:

- Global query p99.
- Partial-result policy behavior.
- Timeout/retry fan-out.
- Coordinator load.
- Ability to cancel in-flight requests/branches.

### 29.7. Test F — Pagination and Aggregates

- Query top 50, Page 2, and Page 3 while data is actively written.
- Check duplicates/skips against your contract.
- Compute `COUNT`/`SUM`/`AVG` across partitions and reconcile against an authoritative source.
- Verify output when one shard times out.
- If snapshots are required, test the engine's snapshot read API.

Test reports must state **exact scope and failure models**. One fast test run does not prove every future query will be fast.

---

## 30. Common Pitfalls

| Pitfall | Consequence | Accurate Understanding |
|---|---|---|
| “The document contains the shard key, so every query targets.” | Queries missing key predicates still fan out | Filters must let the router deduce placement |
| “One partition always equals one machine.” | Breaks with replicas/physical splits | Separate logical from physical |
| “Single-shard queries are always fast.” | Hot shards or missing indexes still crawl | Measure local execution cost |
| “Multi-shard queries always full-scan.” | Ignores local indexes and pruning | Fan-out differs from documents read |
| “Indexing `status` makes `status` queries single-shard.” | Local indexes do not replace shard keys | Check index placement and routing |
| “`LIMIT 20` means each shard reads 20 rows.” | Sorting/filtering may examine many more | Separate candidates from examined rows |
| “Per-shard `ORDER BY` equals global `ORDER BY`.” | Results lack global merge | Merge globally by a total order |
| “Global `AVG` = average of local `AVG`s.” | Wrong when shard counts differ | Sum of `SUM`s divided by sum of `COUNT`s |
| “One `Query` page returns everything.” | Ignores continuation tokens | Track cursors/`LastEvaluatedKey` |
| “`Scan` with `FilterExpression` is as cheap as `Query`.” | `Scan` reads widely before filtering | Use key/index designs fitting access patterns |
| “CQL `ALLOW FILTERING` fixes any schema.” | Large, unpredictable scans | Design query-driven tables |
| “MongoDB `status` filters auto-target.” | Not when the shard key is `tenant` | Inspect `explain` |
| “One DynamoDB PK is always one physical partition.” | Service manages internal partitions | Separate logical PK from physical storage |
| “Redis Cluster auto-scatters cross-slot `MGET`.” | Can fail with `CROSSSLOT` | Design slots or client fan-out |
| “ES query routing can differ from index routing.” | Missing results | Keep routing consistent |
| “Routing key equals access permission.” | Cross-tenant data leaks | Enforce authorization independently |
| “Keyset pagination is a snapshot.” | Concurrent edits still affect pages | Use snapshots/watermarks when required |
| “Targeted reads always give RYW.” | Replicas/caches can be stale | Configure read consistency explicitly |
| “12-shard fan-out is just 12 RPCs.” | Quorums/retries/merges multiply calls | Measure actual network calls |
| “7/8 shards responding is still a complete report.” | Inaccurate totals | Define completeness policies |
| “More shards always lowers latency.” | Merge overhead grows | Benchmark p99 and cost |
| “Hashed keys eliminate hot tenants.” | One hot key still concentrates | Use bucketing/escrow/read models |
| “Changing the shard key doesn't affect the app.” | Routing and query plans shift | Re-evaluate every access pattern |
| “Quorum means a cross-shard snapshot.” | Different consistency scopes | Separate per-partition vs. cross-partition |
| “Caches always reflect writes immediately.” | Read-model lag | Use watermarks, fallbacks, or invalidation |

---

## 31. Exercise 1: Classifying Routing Paths

A collection is sharded by **hashed key `tenantId`** across 8 shards.

For each query, classify as **potentially targeted** or **likely scatter**, and explain:

~~~javascript
// A
db.orders.find({ tenantId: "tenant-7" });

// B
db.orders.find({ status: "PAID" });

// C
db.orders.find({
  tenantId: "tenant-7",
  createdAt: { $gte: ISODate("2026-11-01") }
});

// D
db.orders.find({
  tenantId: { $gte: "tenant-1", $lt: "tenant-9" }
});

// E
db.orders.find({ _id: "order-9001" });
~~~

Follow-up questions:

1. Why does an index on `_id` not necessarily let the router target a shard when `_id` is not part of the shard key?
2. If `tenant-7` has 50 million orders, is Query A guaranteed to be fast?
3. What compound index suits C when sorting by `createdAt DESC`?
4. What tool reveals actual shard targeting?
5. If changing the shard key to hashed `orderId`, which queries improve and which degrade?

**Hint:** equality on the hashed tenant key can target; filters omitting the key usually scatter; ranges on pre-hash values lose contiguity.

## 32. Exercise 2: Cassandra Partition Keys

Schema:

~~~sql
CREATE TABLE orders_by_tenant_month (
  tenant_id text,
  month text,
  created_at timestamp,
  order_id text,
  amount bigint,
  PRIMARY KEY (
    (tenant_id, month),
    created_at,
    order_id
  )
);
~~~

Answer:

1. Does a query with only `tenant_id` identify **one partition**?
2. What about a query providing both `tenant_id` and `month`?
3. How does a range on `created_at` with a full partition key differ from a range on `month` missing `tenant_id`?
4. How must you query the last 12 months?
5. Why not rely on `ALLOW FILTERING` by default?
6. How many replicas can one partition read with `LOCAL_QUORUM` contact?
7. When a tenant reaches 20 million Orders/month, what schema/bucketing changes are needed?

## 33. Exercise 3: Calculating Latency and Candidate Counts

A global query:

~~~text
S = 12 shards
K = 25 records
Each shard returns its top K under the same total order.
Shards run in parallel.
~~~

Answer:

1. What is the maximum number of candidates the coordinator receives for top-K merging?
2. Can we conclude each shard read only `K` records?
3. If one shard takes 200 ms while 11 take 15 ms, and the global query needs all 12 shards, how is tail latency affected?
4. If one shard is missing, can you still return an exact global top 25?
5. Compute \(0.99^{12}\) and explain its meaning under independence.
6. If every shard has an index matching the sort key, what improves?

**Suggested answer:** up to \(12\times25=300\) candidates; local execution cost can be far higher; a result missing a shard cannot be called an exact global top 25 if the missing shard might hold leading records.

## 34. Exercise 4: Global Average

Three shards store order sales:

~~~text
Shard A: 100 orders, total 10,000,000 VND
Shard B:  20 orders, total  6,000,000 VND
Shard C:   5 orders, total  2,000,000 VND
~~~

Calculate:

1. `AVG` for each shard.
2. Exact global `AVG`.
3. Does the mean of the three local `AVG`s equal the global `AVG`?
4. If Shard C times out, can the report label the remaining figure as the system-wide average?
5. If shards are read at different times while new Orders arrive, what is needed for a consistent snapshot report?

**Hint:**

\[
AVG_{\text{global}}
=\frac{10,000,000+6,000,000+2,000,000}{100+20+5}
=\frac{18,000,000}{125}
=144,000\ \text{VND/order}.
\]

## 35. Exercise 5: Designing a Multi-Tenant Order API

Context:

~~~text
100,000 tenants
120 million Orders
20% of traffic comes from 10 massive tenants
90% of user queries ask for orders of one tenant
5% of queries look up by orderId
5% of queries are system-wide admin reports
Orders page p99 SLO: 200 ms
~~~

Tasks:

1. Propose and justify a shard/partition key.
2. How do you handle hot tenants?
3. When only `orderId` is known, how do you locate the tenant/bucket?
4. Which indexes/read models should be added for key queries?
5. Should system-wide reports run on OLTP or an analytics store?
6. When changing shard keys, which p99 SLOs risk shifting?
7. Should `tenantId` ever be optional on `/tenants/{id}/orders`?
8. Which metrics detect fan-out regressions?

There is no single right answer. Document **trade-offs across locality, load balance, read consistency, write throughput, and complexity**.

## 36. Exercise 6: Refining a Java Query Service

Prompt: build APIs:

~~~text
listOrders(tenantId, status, limit)
listOrdersAcrossTenants(adminQuery, limit)
~~~

Requirements:

- `tenantId` is authorized before querying.
- `listOrders` always includes the routing-key predicate.
- `limit` is capped at 100.
- Sort includes a unique tie-breaker.
- Deep offset pagination is disallowed by default.
- `listOrdersAcrossTenants` is restricted to admins.
- Admin queries require a time range and offer an async mode for wide ranges.
- Log actual shards contacted and local scanned records.
- Enforce deadlines and retry budgets.
- Partial results must be explicitly flagged if allowed by contract.
- Never return shard-incomplete results as a complete report.

Discuss: why does splitting these two methods/APIs prevent a refactor from accidentally dropping the shard key and triggering cluster-wide scatters?

## 37. Exercise 7: Time-Based Sharding

A telemetry system ingests 500,000 events/minute, stored by device and day:

~~~text
Partition key = (deviceId, UTC_DAY)
Clustering = eventTime
~~~

Queries:

1. 100 newest events today for one device.
2. 100 newest events over 30 days.
3. Total fleet events over 24 hours.
4. Find events with `errorCode=E42` across all devices.
5. Query a device without knowing timezone/date.

Analyze:

- Which queries target one partition?
- Which fan out across days or devices?
- Can oversized partitions happen with ultra-hot devices?
- Is a time bucket smaller than a day needed?
- Are separate indexes/read models/analytics needed for queries 3 and 4?
- How does the difference between **event time** and **ingestion time** affect latest-event query strategies?

---

## 38. Production Application Checklist

Before accepting a NoSQL query design, confirm:

1. **Access patterns:** which fields do users query most?
2. **Shard/partition key:** does it appear in a routable filter?
3. **Actual targeting:** how many logical shards does the query plan contact?
4. **Indexes:** do local filters, sorts, and projections have fitting indexes?
5. **Data distribution:** are shard/partition sizes skewed?
6. **Workload distribution:** are there hot tenants, hot keys, or hot ranges?
7. **Concurrency:** how many fan-out queries can run concurrently?
8. **Top-K:** does merging enforce a valid total order and tie-breaker?
9. **Pagination:** are cursors stable, and are snapshots provided if required?
10. **Aggregates:** are partial states merged with exact math?
11. **Completeness:** when a shard times out, does the API fail or return explicitly labeled partial results?
12. **Consistency:** do per-shard read policies satisfy read-your-writes or global snapshot needs?
13. **Durability:** under what policy are writes ACKed, and how do failovers impact them?
14. **Rebalancing:** how do routing metadata and clients handle shard moves?
15. **Authorization:** are tenant/routing keys authenticated and authorized?
16. **Cost:** total I/O, network bytes, coordinator CPU/memory, p99, and read units?
17. **Observability:** are actual shard counts captured in traces/metrics?
18. **Architecture tuning:** do we need new indexes, materialized views, or OLAP instead of resharding?
19. **Error budgets:** deadlines, retries, throttling, and async mode for wide queries?
20. **Validation:** tested with realistic skewed data and workloads in an approved environment?

## 39. Summary

**Single-shard queries** and **multi-shard queries** differ primarily in **routing precision** and **result-coordination cost**.

Core principles:

1. **Targeted queries** supply shard/partition keys or metadata so routers contact only shards that may hold matching data.
2. **Scatter–gather** queries multiple shards, runs local filtering/aggregation/sorting, and merges results.
3. **Shard keys and indexes play distinct roles:** keys tell *where*, indexes tell *how to search inside*.
4. **Single-shard does not mean automatically fast**, as hot keys, oversized partitions, or missing indexes still cause slowdowns.
5. **Multi-shard does not mean full scan**, as local indexes, partition pruning, and top-K bounds reduce cost.
6. **Global `ORDER BY`, `LIMIT`, `AVG`, `DISTINCT`, and pagination need exact merge logic**, never naive concatenation of per-shard slices.
7. **Tail latency and availability** depend on how many branches are awaited; one failing shard can leave global queries incomplete.
8. **Replica consistency and cross-shard snapshots are distinct questions**, just as source DBs and search/cache layers have independent freshness.
9. **Shard keys trade off locality against load dispersion:** optimizing per-tenant queries risks hot tenants, while bucketing forces tenant queries to fan out.
10. **Measure actual routing from query plans and telemetry**, rather than inferring performance from cluster shard count or database brand names.

**Key takeaway: “To keep NoSQL queries fast and accurate, design so the system knows where data lives; when querying multiple shards is unavoidable, actively bound fan-out, merge logic, completeness, and consistency.”**
