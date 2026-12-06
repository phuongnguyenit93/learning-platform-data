# Distinguishing GetItem, Query, and Scan

## Learning Objectives

After this lesson, you will be able to:

- Distinguish **`GetItem` retrieving a single exact item by full primary key**, **`Query` reading an item collection by partition key and sort key range**, and **`Scan` traversing table or index data**.
- Explain partition keys, sort keys, tables, GSI/LSI, and how an **access pattern** determines the read API.
- Design `KeyConditionExpression`, `FilterExpression`, `ProjectionExpression`, `Limit`, `ExclusiveStartKey`, and `ConsistentRead` without confusing them as equivalent cost-optimization tools.
- Interpret `Count`, `ScannedCount`, `ConsumedCapacity`, and `LastEvaluatedKey` to spot queries returning few items while reading too much.
- Use **AWS SDK for Java 2.x** to perform all three read types, paginate within budgets, and handle throttling, timeouts, and missing keys.
- Recognize when to use `BatchGetItem`, `TransactGetItems`, a GSI, an access-pattern-specific table, or another search/analytics service.
- Test correctness, pagination, consistency, tenant authorization, hot keys, and cost before deployment.

## 1. Problem Statement: Same "Find Data" Request, Three Very Different Behaviors

The **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module explores NoSQL access in Java across MongoDB, Redis, Cassandra, and Neo4j; the **DynamoDB** chapter extends that perspective to a managed key-value/document store where key and index design determine read efficiency.

Suppose an order service has three endpoints:

1. `GET /orders/o-117`: read the exact order `o-117` of the current tenant.
2. `GET /orders?status=PAID&limit=20`: list the 20 newest PAID orders of the tenant.
3. A periodic admin job summarizing every item in a table to verify a migration.

Although all three are "reading data", the appropriate execution paths differ markedly:

| Need | Preferred Option | Core Condition |
| --- | --- | --- |
| Know the **full primary key** of a single item | `GetItem` | Key includes partition key, plus sort key if the table has one |
| Know the partition key and want an **ordered sequence of items** | `Query` | Equality on partition key; sort key condition if needed |
| Must **traverse part or all of a table/index** | `Scan` | Plan read capacity consumption, pagination, and checkpointing |
| Know multiple independent primary keys | `BatchGetItem` | Does not replace `Query`, has limits and `UnprocessedKeys` |
| Search by attributes outside keys/indexes | Design a GSI/read model/search | Do not assume `FilterExpression` acts as an index |

> **Main rule:** start with **"which keys are already known at read time?"**, not with "how many records are returned?". A `Scan` returning 5 items can still read huge amounts of data.

### 1.1. Visual Decision Guide

~~~mermaid
flowchart TB
    A[Java client wants to read data] --> B{Full primary key known?}
    B -->|Yes, one item| G[GetItem: read one exact item]
    B -->|No| C{Equality partition key of table or index known?}
    C -->|Yes| Q[Query: range within one item collection]
    C -->|No| D{Repeated access pattern?}
    D -->|Yes| I[Design GSI or read-pattern table]
    D -->|No, bounded batch task| S[Bounded Scan with checkpoints]
~~~

The diagram is a design guide, not an algorithm that turns `GetItem` into `Query`. When a request supplies multiple exact keys, the `BatchGetItem` branch must also be considered.

### 1.2. DynamoDB Is Not a SQL Table Where Any WHERE Field Works Equally

In an RDBMS, a query might look like:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
~~~

To run efficiently, a relational database needs matching indexes. DynamoDB also requires **access path design**; the difference is that `Query` requires equality on the partition key of the **chosen table or index**. You cannot move predicates on regular fields into `KeyConditionExpression` expecting the engine to build an index automatically.

## 2. Table Keys and Illustrative Data Model

### 2.1. Two Forms of Primary Key

| Table Form | Key | Using `GetItem` |
| --- | --- | --- |
| Simple primary key | `PK` (partition key) | Must know `PK` |
| Composite primary key | `PK` + `SK` (sort key) | Must know **both `PK` and `SK`** |

With a composite key, multiple items can share the same `PK`, while each `(PK, SK)` pair is unique:

~~~text
PK                 SK              status    createdAt
TENANT#shop-a      ORDER#o-117     PAID      2026-11-28T10:20:00Z
TENANT#shop-a      ORDER#o-118     NEW       2026-11-29T09:10:00Z
TENANT#shop-a      ORDER#o-119     PAID      2026-11-29T09:30:00Z
TENANT#shop-b      ORDER#o-117     NEW       2026-11-29T08:00:00Z
~~~

In the example, table `Orders` has String key attributes named **`PK`** and **`SK`**. Uppercase names are a design convention, not a DynamoDB requirement.

### 2.2. A Full Key Identifies One Item

~~~json
{
  "PK": {"S": "TENANT#shop-a"},
  "SK": {"S": "ORDER#o-117"}
}
~~~

This pair identifies exactly one item. `"ORDER#o-117"` alone is insufficient because it can exist across multiple tenants. `PK="TENANT#shop-a"` alone is insufficient when the table has a sort key.

**Item absence differs from connection errors.** A `GetItem` that finds no key returns a successful response without `Item`; network/permission/throttling failures raise corresponding exceptions.

### 2.3. Item Collections and Sort Key Order

Items sharing the same partition key form an **item collection**. `Query` on `PK = TENANT#shop-a` reads that item collection ordered by the table/index `SK`.

In the example, `SK` holds the ID, so:

~~~text
ORDER#o-117
ORDER#o-118
ORDER#o-119
~~~

are sorted by **ID string**, **not automatically by `createdAt`**. To get "20 newest orders", you must build a time-ordered sort key or another index, rather than flipping `scanIndexForward(false)` and assuming it sorts chronologically.

### 2.4. Sort Key Type Determines Sort Order

`Query` orders by sort key:

- **Number** sort key: numeric order.
- **String** sort key: UTF-8 byte order; case-sensitive and character-sensitive.
- **Binary** sort key: binary order per corresponding semantics.

For timestamps in String keys, normalize to a single timezone/precision/format, e.g., `2026-11-29T09:30:00.000Z`; do not mix `2026-11-29T9:30Z` and `2026-11-29T09:30:00Z` if you expect lexicographic order to match chronological order.

### 2.5. Primary Key Does Not Mean an Entire Tenant Is One Physical Partition

DynamoDB distributes and dynamically adjusts underlying data placement. A **logical partition key** is the API boundary for queries and item collections; it is not a rigid promise that every tenant item stays forever on a single physical node.

Even so, a hot `PK` with concentrated reads/writes still requires examining **hot keys/throughput distribution**, adaptive capacity, and workload partitioning. Never design `PK="ALL"` for all entities just so every query has a PK condition.

## 3. `GetItem`: One Item, One Full Primary Key

### 3.1. API Contract

On table `Orders(PK, SK)`, request:

~~~json
{
  "TableName": "Orders",
  "Key": {
    "PK": {"S": "TENANT#shop-a"},
    "SK": {"S": "ORDER#o-117"}
  },
  "ConsistentRead": true,
  "ReturnConsumedCapacity": "TOTAL"
}
~~~

`GetItem` has no `KeyConditionExpression`, `FilterExpression`, `ScanIndexForward`, or pagination. It reads **one item by key**.

### 3.2. When to Use It?

- Fetching a profile's current version by known ID.
- Checking an idempotency receipt item by primary key.
- Fetching a cache/config record with known namespace and ID.
- Returning order details by tenant and order ID.
- Reading a newly written item when strong consistency on the base table is required by contract.

Example:

~~~text
API caller -> authenticated tenant shop-a, orderId o-117
Adapter -> PK=TENANT#shop-a, SK=ORDER#o-117
DynamoDB GetItem -> item or no Item
Mapper -> DTO or NotFound
~~~

### 3.3. When Not to Use `GetItem`

| What You Know | What You Want | Why Not GetItem |
| --- | --- | --- |
| Only `PK` of a table with `SK` | All tenant orders | Missing full sort key |
| `status=PAID` | All PAID orders | Specific primary keys unknown |
| 20 distinct order IDs | Bulk load | Consider `BatchGetItem` or bounded parallel GetItem |
| `createdAt` in a range | Chronological listing | Needs Query with matching key schema |
| `orderId` without knowing tenant | Table-wide lookup | Needs a distinct unique access path; never scan production |

**You cannot run `GetItem` on a GSI.** `GetItem` reads from the **base table using the table's primary key**. To look up by a GSI key, use `Query` with `IndexName`.

### 3.4. `ProjectionExpression` Limits Payload, Not Per-Field RCU

~~~json
{
  "ProjectionExpression": "#st, #v",
  "ExpressionAttributeNames": {
    "#st": "status",
    "#v": "version"
  }
}
~~~

Projection shrinks returned data, conversion overhead, and network transfer. For `GetItem` on a table, **read capacity is billed by the size of the item read**, not scaled down proportionally by returned attribute count. Never assume fetching two fields from a 400 KB item only costs 10 bytes.

### 3.5. `ConsistentRead` on `GetItem`

The default is **eventually consistent**. Set `ConsistentRead=true` to request a **strongly consistent read on the base table** per DynamoDB semantics.

Strong reads typically cost more read capacity than eventual reads for the same data. A strong read does not lock the item afterward or stop another writer from modifying it immediately; conditional updates require `ConditionExpression` on writes or an appropriate transaction.

## 4. `Query`: By Partition Key, Optional Sort Key Range

### 4.1. Mandatory Condition

`Query` requires **equality with a partition key value** of the table or index:

~~~text
#PK = :pk
~~~

If the table has a sort key, one condition may be added:

~~~text
#PK = :pk AND begins_with(#SK, :prefix)
#PK = :pk AND #SK BETWEEN :from AND :to
#PK = :pk AND #SK >= :min
~~~

Supported sort key operators include equality, comparisons `=`, `<`, `<=`, `>`, `>=`, `BETWEEN`, and `begins_with` for applicable data types. `begins_with` does not apply to Number sort keys.

### 4.2. Querying All Orders of a Tenant

~~~json
{
  "TableName": "Orders",
  "KeyConditionExpression": "#pk = :pk AND begins_with(#sk, :orderPrefix)",
  "ExpressionAttributeNames": {
    "#pk": "PK",
    "#sk": "SK"
  },
  "ExpressionAttributeValues": {
    ":pk": {"S": "TENANT#shop-a"},
    ":orderPrefix": {"S": "ORDER#"}
  },
  "Limit": 25
}
~~~

This is a bounded read path into the tenant's item collection. **It is not guaranteed to return 25 items**, due to fewer matching rows, page size caps, or filters if present.

If `SK` only holds `ORDER#<id>`, results are ordered by ID, not creation time. For newest-first ordering, design a different sort key or a dedicated GSI.

### 4.3. Range Query on Sort Key

Another telemetry read table:

~~~text
Table: ReadingsByDeviceDay
PK = TENANT#factory-a#DEVICE#pump-07#DAY#2026-11-29
SK = TS#2026-11-29T08:30:00.000Z#EVENT#e-117
SK = TS#2026-11-29T08:31:00.000Z#EVENT#e-118
~~~

Query:

~~~text
#PK = :deviceDay AND #SK BETWEEN :start AND :end
~~~

With uniformly formatted timestamp prefixes, `BETWEEN` finds a time-ordered slice **within a single logical partition**. Note that `BETWEEN` is inclusive on both ends; if business logic needs `[from, to)`, can you combine range operators like CQL? No: DynamoDB `KeyConditionExpression` supports only **one** condition on the sort key; you cannot write `#SK >= :from AND #SK < :to` like SQL. You can craft key bounds to use `BETWEEN` or read a slightly wider range and exclude at the application layer with explicit limits.

### 4.4. `ScanIndexForward=false` Reverses Sort Key Order

~~~json
{
  "ScanIndexForward": false
}
~~~

This parameter retrieves sort keys in **descending order**; use it to fetch newest items **when the sort key properly encodes time**.

`ScanIndexForward` does not mean "sort by a `createdAt` field outside the key". It does not apply to `Scan`.

### 4.5. `KeyConditionExpression` vs `FilterExpression`

`KeyConditionExpression` determines the candidate item set read via the **table/index key**. `FilterExpression` only discards items **after DynamoDB has read the items in the query range**.

~~~text
KeyConditionExpression:
  #PK = :tenant
  AND begins_with(#SK, :order)

FilterExpression:
  #status = :paid
~~~

Suppose a tenant has 50,000 orders and only 200 are PAID. FilterExpression **does not create a status index**; the query may have to read massive numbers of orders in the item collection to find a handful of matches.

A filtered `Query` cannot place partition/sort key attributes in FilterExpression as a substitute for KeyConditionExpression; key conditions must go in the key condition part.

### 4.6. Querying a Table vs Querying a GSI

`Query` can target:

- **Base table**: uses the table's partition/sort key.
- **Global Secondary Index (GSI)**: uses the **GSI's** partition/sort key, passing `IndexName`.
- **Local Secondary Index (LSI)**: same partition key as the table, different sort key.

When targeting GSI `OrdersByTenantStatusCreated`, mandatory equality applies to the **GSI's partition key**, not the base table's `PK`.

### 4.7. Post-Read Filtering Does Not Enforce Authorization

If `PK="GLOBAL"` and the application runs:

~~~text
KeyCondition: PK = GLOBAL
Filter: tenantId = shop-a
~~~

then requests still scan across non-tenant data on the backend. This is an expensive access design, and IAM/authorization must be evaluated separately. Use **tenant-scoped keys/indexes** and design IAM aligned with tenant boundaries.

Never rely solely on a client-constructed `FilterExpression` to prevent cross-tenant reads; every input key, index, and cursor must be bound to the authenticated tenant.

## 5. `Scan`: Traversing a Table or Index Without a Partition Key

### 5.1. What Does Scan Actually Do?

`Scan` reads data from a **table or secondary index** by scanning through items, requiring no equality on a partition key. It can return items and/or attributes subject to filters/projections.

~~~json
{
  "TableName": "Orders",
  "FilterExpression": "#status = :paid",
  "ExpressionAttributeNames": {
    "#status": "status"
  },
  "ExpressionAttributeValues": {
    ":paid": {"S": "PAID"}
  },
  "Limit": 100
}
~~~

Crucially, `FilterExpression` runs **after reading**. Scanning 100 items and returning 1 item does not mean DynamoDB only incurred the cost of one item.

### 5.2. When Is Scan Acceptable?

- Infrequent admin jobs to **audit/migrate** an entire table.
- Backfilling a new read model/index with **checkpoints and throughput budgets**.
- Technical audits or batch data reconciliation.
- Very small/infrequent datasets where costs have been evaluated.
- Batch/analytics tasks allowed to run slowly or isolated from online request capacity.

Scan is **not automatically wrong**, yet it is unfit as the default implementation for an API like "20 newest tenant orders" on a large table.

### 5.3. Scan Has No Global Order for Page-Number Pagination

`Scan` provides no stable business ordering across the table; results are not guaranteed ordered by `createdAt`, `orderId`, or partition key. It does not accept `ScanIndexForward=false` to fetch newest items.

Therefore:

~~~text
Scan + Limit 20 + Java sort after response
~~~

only sorts the **20 scanned items**, not the top 20 across the whole table.

If an API promises "20 newest PAID orders", the solution is a time-ordered key/index and a matching `Query`.

### 5.4. `Scan`'s `FilterExpression` May Reference Key Fields

Unlike `Query`, a `Scan` filter may reference partition/sort key attributes. Still, filtering `PK = :pk` on Scan **does not turn it into a Query**. To read one item collection, switch to `Query`.

### 5.5. Parallel Scan

`Scan` supports:

~~~text
Segment = 0 ... TotalSegments-1
TotalSegments = N
~~~

N workers read distinct logical data segments, each maintaining its own `LastEvaluatedKey` and progress. This **can increase achievable concurrency/speed**, but can also spike read capacity consumption and throttle other traffic.

Cap `TotalSegments`, in-flight workers, read budgets, and checkpoints; do not spin up "100 workers" just because parallel scan exposes the parameter.

### 5.6. Strong-Read Scan Is Not a Snapshot

On supported tables/LSIs, `ConsistentRead=true` can request **strongly consistent reads of individual items**. However, **there is no snapshot isolation across an entire Scan**. Items can change while pages/segments are being read.

If an exact point-in-time report is needed, consider exports/snapshots or event/checkpoint pipelines rather than running a multi-page Scan and calling it an "ACID snapshot".

## 6. Full Comparison Table of the Three APIs

| Criterion | `GetItem` | `Query` | `Scan` |
| --- | --- | --- | --- |
| Starting point | **Full primary key** | **Partition key equality** of table/index | Table/index, no key needed |
| Items returned | 0 or 1 | 0..N, multi-page | 0..N, multi-page |
| Sort by sort key | Not applicable | Yes, asc/desc | No guaranteed global order |
| Sort key range | No | Supported conditions | Cannot be used as key range |
| FilterExpression | No | Yes, applied after key read | Yes, applied after scan read |
| ProjectionExpression | Yes | Yes | Yes |
| `Limit` | No | Caps items **evaluated** in page | Caps items **evaluated** in page |
| 1 MB page / `LastEvaluatedKey` | No | Yes | Yes |
| Querying GSI | No | Yes | Can scan a GSI |
| Strong read | Table | Table/LSI, **not GSI** | Table/LSI, **not GSI** |
| Endpoint by ID | Ideal | Usually overkill | Unsuitable |
| Listing item collection | No | Ideal if key designed well | Usually too costly |
| Full-table traversal job | No | Only if all PKs known and modeled differently | Suitable under load control |
| Broad load risk | Usually small per key | Single item collection can still be large/hot | Very high on large tables/indexes |

**Do not read the table above as an absolute cost guarantee**: a `GetItem` on a near-max-size item, a `Query` reading many MB across pages, or a `Scan` on a tiny table all have different cost profiles. Always measure `ConsumedCapacity` and latency.

## 7. The Biggest Trap: `Limit`, 1 MB, and Post-Read Filtering

### 7.1. `Limit=20` Does Not Mean "Return Exactly 20 Matching Items"

Per the API contract, `Limit` is **the number of items DynamoDB evaluates in a page before filtering**, not the number of post-filter items.

Suppose:

~~~text
Key condition selects 100 tenant orders.
Filter status = PAID.
Limit = 20.

Page 1:
  evaluates 20 orders
  only 2 PAID orders
  Count = 2
  ScannedCount = 20
  LastEvaluatedKey = present
~~~

The API cannot return "here are all 2 PAID orders" just because page 1 yielded 2 items. Many items remain unevaluated.

### 7.2. The 1 MB Cap Applies Before Filtering/Projection

Each `Query`/`Scan` response processes up to **about 1 MB** of data per page, or stops earlier if `Limit` applies.

A page can:

~~~text
Read/evaluate data up to page threshold.
Filter drops everything.
Items = []
Count = 0
ScannedCount > 0
LastEvaluatedKey still present.
~~~

**The proper stopping condition is when `LastEvaluatedKey` is absent**, not `Items.isEmpty()` or `Count==0`.

### 7.3. `LastEvaluatedKey` Does Not Prove the Next Page Has Matches

`LastEvaluatedKey` is a **continuation position**, not an assertion that "at least one more matching item remains". The next page might also be empty, or the scan range might end right after the page boundary.

To continue:

~~~text
Response.LastEvaluatedKey
        |
        v
NextRequest.ExclusiveStartKey
~~~

Loop until the continuation key is empty/absent. For frontend APIs, also enforce **page count/capacity/deadline limits** and return a cursor rather than scanning indefinitely to fill 20 items.

### 7.4. `Count` and `ScannedCount`

| Field | Meaning on One Response Page |
| --- | --- |
| `Count` | Items returned **after filtering** |
| `ScannedCount` | Items evaluated **before filtering** |
| `ConsumedCapacity` | Billed read capacity, if requested |
| `LastEvaluatedKey` | Continuation position for reading further |

Useful ratio:

\[
\text{filter yield} =
\frac{\text{Count}}{\max(1,\text{ScannedCount})}
\]

For instance, `Count=3`, `ScannedCount=500` signals high read amplification. It is not the sole metric: item size, page count, GSI projections, and latency also affect cost.

### 7.5. `ProjectionExpression` Cannot Rescue a Broad Scan

~~~text
Scan 50,000 large items
Projection returns only "orderId"
~~~

On a table, projection shrinks the returned payload yet **does not reduce capacity billed by the size of items read**. On a GSI, only projected attributes exist; index reads have their own size/capacity profile. On an LSI, requesting unprojected attributes can make DynamoDB fetch from the base table, adding read cost.

**Better strategy:** design keys/indexes so fewer items are read initially, then use projection to shrink returned bytes.

## 8. Read Consistency: Which Targets Support `ConsistentRead`?

### 8.1. Base Table, LSI, and GSI Differ

| Read Target | Eventually Consistent | Strongly Consistent |
| --- | --- | --- |
| Base table | Yes | Yes |
| Local Secondary Index (LSI) | Yes | Yes |
| Global Secondary Index (GSI) | Yes | **No** |
| DynamoDB Streams | Per stream semantics | Does not offer table-style strong reads |

`GetItem` reads only the base table. `Query` and `Scan` can read a base table or secondary index, but **never set `ConsistentRead=true` when querying/scanning a GSI** because the API rejects it.

### 8.2. When to Require Strong Consistency?

- Read-after-write needs to observe the new value of a table item within the consistency scope.
- Checking a table version/receipt before deciding the next step.
- Business logic cannot tolerate a temporarily stale copy for that specific read.

However, a strong read **does not hold a lock until an update**, so two requests can still read the same version and both write unless `ConditionExpression` on `UpdateItem` or a transaction is used.

### 8.3. GSI Lag and Its Consequences

Suppose:

~~~text
T0: Order o-117: status=NEW in table
T1: UpdateItem status=PAID on table succeeds
T2: Query GSI status=PAID may not yet see order
T3: GSI catches up, Query now sees order
~~~

GSIs update asynchronously under DynamoDB's mechanics. If an API relies solely on a GSI to approve an immediate financial transaction, it risks acting on stale state. Use **primary key + strong read/conditional write** when confirming authoritative state.

### 8.4. Global Tables and Multi-Region

In multi-Region setups, consistency also depends on the deployed **global tables mode** (e.g., eventual or multi-Region strong where supported), and cannot be inferred simply from placing `ConsistentRead=true` on requests in arbitrary topologies.

Document the actual Region, global table mode, and replication behavior. Avoid claiming "DynamoDB is always eventual across all Regions" or "a strong read in one Region automatically synchronizes all indexes/consumers".

## 9. Designing GSIs/LSIs to Turn Scans into Queries

### 9.1. Access Pattern to Support

With the Orders table:

~~~text
Base table:
  PK = TENANT#shop-a
  SK = ORDER#o-117
  status = PAID
  createdAt = 2026-11-28T10:20:00.000Z
~~~

To fetch "20 newest PAID orders in a tenant", querying `PK=TENANT#shop-a` + filtering `status=PAID` and sorting in Java is **not** a good index strategy.

Design a GSI:

~~~text
GSI name: OrdersByTenantStatusCreated
GSI partition key: GSI1PK
GSI sort key: GSI1SK

GSI1PK = TENANT#shop-a#STATUS#PAID
GSI1SK = CREATED#2026-11-28T10:20:00.000Z#ORDER#o-117
~~~

Query:

~~~text
IndexName = OrdersByTenantStatusCreated
KeyConditionExpression = GSI1PK = :tenantStatus
ScanIndexForward = false
Limit = 20
~~~

This turns a frequent filtered query into a **key-based GSI Query**, returning time-ordered results without scanning the entire tenant item collection.

### 9.2. A GSI Adds Write and Storage Costs

Benefits:

- Status/time queries have an explicit key.
- Top N capped via sort key.
- Few items read if well distributed.

Costs:

- Index entries/attributes must update when base items are written/modified.
- Consumes capacity and storage for the index.
- GSI updates can lag behind the table.
- Can create a hot GSI partition if one tenant/status gets heavy traffic.
- Returns only **projected** attributes, without automatically fetching unprojected fields.

### 9.3. When Status Changes

~~~text
Order o-117: NEW -> PAID
Old GSI1PK: TENANT#shop-a#STATUS#NEW
New GSI1PK: TENANT#shop-a#STATUS#PAID
~~~

Updating GSI key attributes on the base item causes DynamoDB to maintain the index per GSI semantics, yet **does not promise the GSI immediately reflects every acknowledged table write**.

Keep `version`/business state on the source item when clients must verify final state. Never treat temporary absence from a GSI as proof an order does not exist.

### 9.4. LSI vs GSI

| Property | LSI | GSI |
| --- | --- | --- |
| Partition key | Same as table | Can differ from table |
| Sort key | Differs from table sort key | Can differ |
| Creation time | Usually must be declared at table creation | Can be added to existing tables per workflow |
| Strong consistency | Available | No |
| Item collection limit | Special size limit on tables with LSIs | No equivalent LSI-style limit |
| Reading unprojected attributes | Can fetch from base table at extra cost | Cannot auto-fetch; must project or read base by key |

This is a design-level comparison. Quotas, index-addition rules, and capacity management vary by service/version; check documentation at deployment time.

### 9.5. A GSI Cannot Rescue a Query with an Unknown Partition Key

A GSI with `GSI1PK=TENANT#shop-a#STATUS#PAID` serves **a known tenant/status**. If an API needs "top 20 PAID orders **globally**", a tenant/status GSI will not directly satisfy it.

You can evaluate a dedicated time-bucketed/sharded table or aggregation for global dashboards, with explicit write amplification and consistency trade-offs. Never funnel all global transactions into a single hot GSI partition key `STATUS#PAID` without throughput analysis.

## 10. Read Capacity and Cost Model

### 10.1. RCU Measures Capacity, Not Returned Item Count

For standard reads, DynamoDB calculates read capacity from the size of data read in 4 KB units and the consistency mode, rounded per service rules.

Common mental model:

| Read on Item 4 KB or Smaller | Reference Capacity |
| --- | --- |
| Strongly consistent read | 1 RCU |
| Eventually consistent read | 0.5 RCU |
| Transactional read | 2 RCUs under corresponding model |

This illustrates unit sizing and read modes, **not an AWS price quote**. On-demand, provisioned, global tables, indexes, transactions, and item-size billing have detailed rules; never estimate production spend simply by multiplying every case by 0.5.

### 10.2. Why Do Low-Selectivity Filters Waste Capacity?

Suppose 10,000 items of ~2 KB each, eventual read:

~~~text
Read many items -> capacity charged for evaluated data.
Filter keeps 50 items -> only 50 items returned.
~~~

Read cost is not reduced to 50 items because most items were already read before filtering. For `Query`, optimize with key conditions or a GSI; for `Scan`, avoid scanning on hot paths architecturally.

### 10.3. `ConsumedCapacity` Is the Measurement Tool

Add:

~~~json
{
  "ReturnConsumedCapacity": "TOTAL"
}
~~~

or `INDEXES` when separating table vs index consumption. Compare `ConsumedCapacity`, `Count`, `ScannedCount`, latency, and throttling rates on responses. Never inspect only response size.

### 10.4. On-Demand Does Not Mean Unlimited

In on-demand mode, DynamoDB scales capacity flexibly with traffic, yet remains subject to service/account/table/index quotas, hot partition keys, burst behavior, and throttling. Full-table scans or a hot GSI key can still cause abnormal latency and cost.

In provisioned mode, configure appropriate capacity, autoscaling, and metrics. **Switching billing modes does not fix an access pattern that reads too many items.**

### 10.5. Cost on `IndexName`

`Query`/`Scan` with `IndexName` reads the target index; `ConsumedCapacity` reflects the index and any extra base fetches depending on index type. GSIs hold only projected attributes; needing unprojected details typically forces additional base-table reads by primary key, adding requests and capacity.

Before choosing `ProjectionType=ALL` on every GSI, weigh write amplification, storage, and real field needs; before picking minimal projections, calculate N+1 `GetItem` costs.

## 11. Java SDK 2.x: Client Initialization and `GetItem`

### 11.1. Dependency and Lifecycle

Examples use **AWS SDK for Java 2.x** (`software.amazon.awssdk.services.dynamodb`). Maven dependency:

~~~xml
<dependency>
    <groupId>software.amazon.awssdk</groupId>
    <artifactId>dynamodb</artifactId>
    <version>${aws.sdk.version}</version>
</dependency>
~~~

In real projects, manage the BOM/version in the build file and pin a tested version. `${aws.sdk.version}` is a Maven configuration placeholder, not a literal version you can use without defining it.

The AWS SDK uses the configured credential/region provider chain:

~~~java
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;

// Initialize once in the application lifecycle.
DynamoDbClient dynamo = DynamoDbClient.create();

// At end of lifecycle: close client to release resources.
dynamo.close();
~~~

Never create a new `DynamoDbClient` per HTTP request. Never hardcode access keys/secrets in source. With multiple AWS accounts or regional endpoints, explicitly configure region, credential source, timeouts, and IAM permissions.

### 11.2. Helper to Convert String to `AttributeValue`

~~~java
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

static AttributeValue s(String text) {
    if (text == null || text.isBlank()) {
        throw new IllegalArgumentException("Key value is blank");
    }
    return AttributeValue.builder().s(text).build();
}
~~~

`AttributeValue.s(...)` is for String attributes; Numbers require `.n("123")`—do not mix declared key types. A key with matching bytes but the wrong DynamoDB attribute type **is not the same key** in the schema/API.

### 11.3. `GetItemRequest` Reading by Table Key

~~~java
import java.util.Map;
import java.util.Optional;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.GetItemResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

record OrderSummary(String status, long version) {}

final class DynamoOrderLookup {
    private final DynamoDbClient dynamo;
    private final String tableName;

    DynamoOrderLookup(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    Optional<OrderSummary> get(
            String trustedTenantId, String orderId) {
        String pk = "TENANT#" + trustedTenantId;
        String sk = "ORDER#" + orderId;

        GetItemRequest request = GetItemRequest.builder()
            .tableName(tableName)
            .key(Map.of(
                "PK", AttributeValue.builder().s(pk).build(),
                "SK", AttributeValue.builder().s(sk).build()))
            .consistentRead(true)
            .projectionExpression("#st, #v")
            .expressionAttributeNames(Map.of(
                "#st", "status",
                "#v", "version"))
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL)
            .build();

        GetItemResponse response = dynamo.getItem(request);
        Map<String, AttributeValue> item = response.item();
        if (item == null || item.isEmpty()) {
            return Optional.empty();
        }

        AttributeValue status = item.get("status");
        AttributeValue version = item.get("version");
        if (status == null || version == null
                || status.s() == null || version.n() == null) {
            throw new IllegalStateException("Order schema mismatch");
        }

        return Optional.of(new OrderSummary(
            status.s(), Long.parseLong(version.n())));
    }
}
~~~

`Optional.empty()` only means **no item matched the key on this successful read**. If DynamoDB times out, throttles, denies permission, or rejects a key type, let the exception propagate or map it structurally; never turn infrastructure failures into not-found.

### 11.4. Protect Tenant and Key Construction

`trustedTenantId` must come from the **authentication/authorization context**, never trusting caller-modifiable `tenantId`. For concatenated keys, apply stable escaping/validation rules so `TENANT#a#b` cannot collide with IDs containing delimiter characters.

IAM and resource authorization must align: never pass arbitrary table names or primary keys from an HTTP request into a generic DynamoDB proxy with cross-tenant permissions.

### 11.5. Strong Read Does Not Turn an Endpoint into a Transaction

If an update follows:

~~~text
GetItem(version=7) strong
Java computes nextVersion=8
UpdateItem(version=8)
~~~

two Java instances can still read version 7 concurrently. To prevent lost updates, the write must use a **condition expression** such as `attribute_exists(PK) AND version = :expected` per schema/key, not just `ConsistentRead=true` on the initial read.

## 12. Java SDK 2.x: `Query` with Sort Key and Pagination

### 12.1. A Single Query Call Does Not Auto-Fetch Everything

The class below reads one **page** of tenant orders; `PK` and `SK` match section 2. This is an ID-ordered read path, **not ordered by createdAt**, because `SK` is still `ORDER#<id>`.

~~~java
import java.util.List;
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;
import software.amazon.awssdk.services.dynamodb.model.QueryResponse;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;

record RawQueryPage(
        List<Map<String, AttributeValue>> items,
        Map<String, AttributeValue> lastEvaluatedKey,
        int count,
        int scannedCount,
        double consumedUnits) {}

final class DynamoOrderPages {
    private final DynamoDbClient dynamo;
    private final String tableName;

    DynamoOrderPages(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    RawQueryPage queryTenantOrders(
            String trustedTenantId,
            Map<String, AttributeValue> exclusiveStartKey) {

        QueryRequest.Builder builder = QueryRequest.builder()
            .tableName(tableName)
            .keyConditionExpression(
                "#pk = :tenant AND begins_with(#sk, :orderPrefix)")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK"))
            .expressionAttributeValues(Map.of(
                ":tenant", AttributeValue.builder()
                        .s("TENANT#" + trustedTenantId).build(),
                ":orderPrefix", AttributeValue.builder()
                        .s("ORDER#").build()))
            .scanIndexForward(false)
            .limit(25)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (exclusiveStartKey != null
                && !exclusiveStartKey.isEmpty()) {
            builder.exclusiveStartKey(exclusiveStartKey);
        }

        QueryResponse response = dynamo.query(builder.build());
        double units = response.consumedCapacity() == null
                ? 0.0
                : response.consumedCapacity().capacityUnits();

        return new RawQueryPage(
            List.copyOf(response.items()),
            response.lastEvaluatedKey(),
            response.count(),
            response.scannedCount(),
            units);
    }
}
~~~

The snippet intentionally returns **one page**; the caller decides whether to continue with `lastEvaluatedKey`. In real applications, **never** accept `exclusiveStartKey` directly from arbitrary HTTP JSON. It must come from a verified cursor bound to `trustedTenantId`, index name, query conditions, sort direction, and deadline/expiry.

`List.copyOf(...)` holds only items returned in this page; map to DTOs after checking each `AttributeValue` has the expected type and schema. `consumedUnits=0` here can mean the response omitted capacity info; do not treat it as zero cost if production disables ReturnConsumedCapacity.

### 12.2. Continuing When Page Is Empty but Cursor Remains

With a filter:

~~~java
QueryResponse response = dynamo.query(request);

if (response.items().isEmpty()
        && response.lastEvaluatedKey() != null
        && !response.lastEvaluatedKey().isEmpty()) {
    // This may be a page where every item was dropped by the filter.
    // Do not conclude the query is out of data.
}
~~~

If an API requests up to 20 matching items, one approach is looping across **a bounded number of pages** until 20 are collected or the range ends; if the page/capacity budget is reached first, return the cursor and clear `hasMore` semantics.

Never let one request loop across thousands of pages just to collect 20 items under a low-selectivity filter. The sustainable solution is a **GSI with matching key conditions**.

### 12.3. Querying GSI by Status and Time

Using the GSI from section 9:

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.QueryRequest;

QueryRequest paidLatest = QueryRequest.builder()
    .tableName("Orders")
    .indexName("OrdersByTenantStatusCreated")
    .keyConditionExpression("#gpk = :v")
    .expressionAttributeNames(Map.of(
            "#gpk", "GSI1PK"))
    .expressionAttributeValues(Map.of(
            ":v", AttributeValue.builder()
                .s("TENANT#shop-a#STATUS#PAID").build()))
    .scanIndexForward(false)
    .limit(20)
    .build();
~~~

This example omits `ConsistentRead=true` because **GSIs only support eventual consistency**. `GSI1SK` is designed with a normalized timestamp so reversing sort key order retrieves newest first. Still handle cursors, projections, and post-write GSI lag.

### 12.4. Query Must Keep Equality on the Partition Key

Do not write:

~~~text
KeyConditionExpression: #status = :paid
~~~

when `status` is only a **regular attribute** of table `Orders`. Without an index keyed by `status` or composite tenant/status as partition key, that is not a valid `Query`.

Never catch `ValidationException` and automatically fall back to `Scan` in production: that hides schema bugs and can trigger huge bills.

### 12.5. GSI Results Do Not Replace the Authoritative Source

Suppose a user just paid and needs confirmation of order status:

~~~text
UpdateItem(table Orders, PK+SK) succeeds.
Query(GSI status=PAID) does not show o-117 yet.
~~~

This does not mean the order is unpaid. Read the source item by key via strong `GetItem` or rely on write/condition results per contract, rather than relying on an eventual list index to confirm sensitive actions.

## 13. Java SDK 2.x: Bounded and Checkpointed Scan

### 13.1. One Page of Scan

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ReturnConsumedCapacity;
import software.amazon.awssdk.services.dynamodb.model.ScanRequest;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

final class DynamoScanWorker {
    private final DynamoDbClient dynamo;
    private final String tableName;

    DynamoScanWorker(DynamoDbClient dynamo, String tableName) {
        this.dynamo = dynamo;
        this.tableName = tableName;
    }

    ScanResponse scanOnePage(
            Map<String, AttributeValue> checkpoint) {

        ScanRequest.Builder builder = ScanRequest.builder()
            .tableName(tableName)
            .projectionExpression("#pk, #sk, #st")
            .expressionAttributeNames(Map.of(
                "#pk", "PK",
                "#sk", "SK",
                "#st", "status"))
            .limit(100)
            .returnConsumedCapacity(ReturnConsumedCapacity.TOTAL);

        if (checkpoint != null && !checkpoint.isEmpty()) {
            builder.exclusiveStartKey(checkpoint);
        }

        return dynamo.scan(builder.build());
    }
}
~~~

**Warning:** `.limit(100)` limits items **evaluated in one page**, not the total items read by the whole job. `ProjectionExpression` shrinks the returned payload, without turning Scan into an index lookup.

### 13.2. A Worker Reading in Bounded Batches

~~~java
import java.util.Map;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;
import software.amazon.awssdk.services.dynamodb.model.ScanResponse;

void processUpToFivePages(
        DynamoScanWorker worker,
        Map<String, AttributeValue> initialCheckpoint) {

    Map<String, AttributeValue> checkpoint = initialCheckpoint;
    for (int i = 0; i < 5; i++) {
        ScanResponse page = worker.scanOnePage(checkpoint);

        for (var item : page.items()) {
            // Process each item via operation ID / idempotent sink.
            // Actual handler is supplied by the worker application.
            inspectAndReconcile(item);
        }

        checkpoint = page.lastEvaluatedKey();
        persistCheckpointAfterSuccessfulPage(checkpoint);

        if (checkpoint == null || checkpoint.isEmpty()) {
            break;
        }
    }
}
~~~

`inspectAndReconcile` and `persistCheckpointAfterSuccessfulPage` are **illustrative helpers** that the application must implement; this snippet will not compile standalone without defining those two functions. The technique shown is a **fixed page budget**, checkpointing only after successful processing, and resumability for the job.

If the worker crashes between writing to the sink and persisting the checkpoint, the page can be re-read and re-processed. Thus the sink must be **idempotent by item key/version/operation ID**, or use equivalent dedup/reconciliation. Never claim Scan is "exactly once".

### 13.3. Parallel Scan with Segments

~~~java
ScanRequest request = ScanRequest.builder()
    .tableName("Orders")
    .segment(2)
    .totalSegments(8)
    .limit(100)
    .build();
~~~

Worker for segment 2 of 8 total segments reads its share per DynamoDB's partitioning scheme. Each segment must persist its **own checkpoint** and keep the same `TotalSegments` for that job run.

Eight workers does not mean opening them from user HTTP API requests. This belongs in a batch workload with:

- Concurrency caps and read-capacity budgets.
- Backoff/jitter for throttling.
- Per-segment checkpoints.
- Stop/resume by deadline or operational schedule.
- Guards against overlapping job runs scanning the same data.
- Handling for data changes occurring mid-scan.

### 13.4. SDK Paginators Are Convenient and Dangerous

AWS SDK 2.x offers paginators for Query and Scan. For example:

~~~java
var pages = dynamo.scanPaginator(
    ScanRequest.builder()
        .tableName("Orders")
        .limit(100)
        .build());
~~~

This is a **lazy pagination abstraction**, yet iterating the whole paginator can keep reading page after page. Never put a table-wide paginator inside a controller and collect `.items()` into an unbounded list under the illusion that `.limit(100)` limits the whole job to 100 items.

For online APIs, prefer key/index `Query` with page cursors. For jobs, use paginators only with quotas, budgets, checkpoints/interrupts, and flow control.

## 14. Choosing `BatchGetItem` vs `TransactGetItems` for Multiple Keys

### 14.1. Multiple Independent Primary Keys Are Not One Partition Query

Suppose a cart holds:

~~~text
Order shop-a/o-101
Order shop-b/o-202
Order shop-c/o-303
~~~

These three items belong to three distinct partition keys. A normal `Query` specifies **one partition key equality** for one table/index per request; it does not replace `BatchGetItem`.

### 14.2. `BatchGetItem`

Suitable for fetching multiple items by **full primary key**:

- Subject to service quotas on item count and response size per batch.
- Response order is not guaranteed to match request key order.
- Some keys may return in `UnprocessedKeys` under throttling or limits.
- Must retry **only `UnprocessedKeys`** with backoff, rather than resending the entire batch and amplifying load.
- Can request strong reads per configured table as supported.

If the requirement is "find all PAID orders" without knowing specific keys, `BatchGetItem` **cannot filter by status**.

### 14.3. `TransactGetItems`

When multiple items must be read together as a transaction under DynamoDB consistency semantics, consider `TransactGetItems` and its limits/costs. It is not the default choice for large list APIs; it is meant for a bounded set of known primary keys within supported scope.

A DynamoDB transactional read **does not include** extra reads in Redis/MongoDB/Cassandra/Neo4j within the same ACID boundary.

### 14.4. Quick Comparison

| Need | Choose |
| --- | --- |
| One full key | `GetItem` |
| 30 full keys, independent | `BatchGetItem` |
| Multiple keys read under a transactional snapshot per contract | `TransactGetItems` |
| List within one partition ordered by SK | `Query` |
| Find all status=PAID via index keyed by status/tenant | `Query` GSI |
| Backfill all items | Bounded `Scan` or export pipeline |

## 15. Cursor APIs: Making Them Both Correct and Safe

### 15.1. Never Return Raw `LastEvaluatedKey` Unconditionally

A DynamoDB response can return:

~~~json
{
  "LastEvaluatedKey": {
    "PK": {"S": "TENANT#shop-a"},
    "SK": {"S": "ORDER#o-118"}
  }
}
~~~

Never pass an arbitrary Map to a public API and accept it back unvalidated. You must:

- Bind the cursor to the **authenticated tenant**.
- Bind the cursor to the **table/index name and query signature**.
- Record/verify **sort order, page size, filter, and schema version**.
- Enforce expiration and integrity protection (managed-key HMAC signature or server-side state).
- Avoid exposing sensitive details in the token; encrypt if the payload needs confidentiality.
- Define handling when a cursor is invalid, mismatched, or expired.

### 15.2. Illustrative Envelope

~~~json
{
  "v": 1,
  "query": "ordersByTenantStatusCreated",
  "tenant": "shop-a",
  "status": "PAID",
  "limit": 20,
  "descending": true,
  "expiresAt": "2026-11-29T11:00:00Z",
  "lastEvaluatedKey": {
    "PK": {"S": "TENANT#shop-a"},
    "SK": {"S": "ORDER#o-117"},
    "GSI1PK": {"S": "TENANT#shop-a#STATUS#PAID"},
    "GSI1SK": {"S": "CREATED#2026-11-28T10:20:00.000Z#ORDER#o-117"}
  }
}
~~~

This is an **internal payload illustration**, not a recommendation to return raw JSON to clients. When reading a GSI, the continuation key can include both index and base table key attributes needed to resume, per the real response. **Use the exact returned `LastEvaluatedKey`**; never invent or strip keys assuming only `PK/SK` matter.

### 15.3. Cursors Do Not Create a Fixed Snapshot

Between page 1 and page 2:

~~~text
Page 1: 20 PAID orders
An order changes PAID -> REFUNDED
A new PAID order is created
Page 2: queries onward from LastEvaluatedKey
~~~

Items can be added, deleted, or change index keys during pagination. Cursors **do not guarantee an immutable snapshot of the whole set**. If business logic requires a report exact as of time T, consider exports, event logs, snapshots, or watermark-frozen datasets.

### 15.4. `hasMore` Does Not Equal `items.size()==limit`

Never write:

~~~java
boolean hasMore = response.items().size() == requestedLimit;
~~~

to determine whether more data exists. With FilterExpression, item count can be below limit while a cursor remains. Use `LastEvaluatedKey` to check whether traversal should continue, while noting a cursor does not guarantee the next page contains matching items.

### 15.5. Filtered Queries and API Pagination

If `Count=0`, `ScannedCount=100`, and `LastEvaluatedKey` remains, the API has options:

1. Return `items=[]` with `nextCursor`, documenting that the caller should continue.
2. Read **a few additional pages within a bounded budget**, then return the cursor.
3. Prefer switching the access path to a suitable GSI/table if the pattern is frequent.

**Never silently conclude data not found** just because one page is empty.

## 16. Security: Tenant Isolation, IAM, and Cursors

### 16.1. Tenant Must Be in the Key Access Path

For Orders:

~~~text
Trusted tenant = shop-a
PK = TENANT#shop-a
SK = ORDER#o-117
~~~

Obtain `tenantId` from the security context/server policy, not an untrusted HTTP parameter. Validate `orderId` length, format, and escaping so input cannot alter key structure.

### 16.2. Never Let Public APIs Arbitrarily Choose TableName/IndexName

Anti-example:

~~~json
{
  "table": "AnyTable",
  "index": "AnyIndex",
  "filter": "any expression"
}
~~~

A generic DynamoDB proxy with broad permissions is easily abused to scan across tenant boundaries. Expose **intent-specific repository APIs** and fix table/index names via trusted configuration rather than accepting raw DynamoDB requests.

### 16.3. IAM Cannot Be Replaced by Application Filters

IAM policies can restrict actions and resources, and apply conditions on partition-key access in certain designs (such as `dynamodb:LeadingKeys` where compatible). However, GSIs, scans, or other access paths require separate enforcement review.

Therefore, tenant isolation needs defense in depth:

- Authentication/authorization in Java.
- Key design and cursor validation.
- Least-privilege IAM per table/index and pattern.
- Anomaly auditing/monitoring.
- Tests verifying cross-tenant data cannot be accessed.

### 16.4. Keep Sensitive Info Out of Metrics

Avoid using `PK`, `SK`, customer email, session token, or raw cursor as metric labels due to cardinality and privacy. Metrics should use `operation=GetItem/Query/Scan`, `tableAlias`, `indexAlias`, `outcome`, latency buckets, and throttling categories.

## 17. Error Handling, Retries, and Retry Storm Risk

### 17.1. Error Classification

| Case | Result/Exception | Meaning |
| --- | --- | --- |
| GetItem key missing | Response without Item | Not found within this read's scope |
| Query finds no items | `Items=[]` | No items in page or range; check cursor |
| Scan page empty | `Items=[]` | Page may have been filtered out; check cursor |
| Invalid KeyCondition | Validation error | Schema/logic bug; never auto-fallback to Scan |
| Table/index missing | `ResourceNotFoundException` | Deployment/migration/permission issue to investigate |
| AWS permission denied | Access denied | Never mask as not found |
| Capacity/hot key exceeded | Throttling exception/reason | Backoff + shed load + inspect hot key/index |
| Network/SDK timeout | No definite response | Reads may retry within limits; writes must handle unknown outcome |
| Stale GSI result | Valid response without latest update | Eventual consistency, not a service error |
| Invalid cursor | Validation/exclusive start issue | Return cursor error, do not silently scan from start |

### 17.2. SDK Has a Retry Policy; Applications Need an Overall Budget

The AWS SDK can retry transient/throttling errors per configuration. If Java wraps calls in:

~~~java
for (int attempt = 0; attempt < 10; attempt++) {
    try {
        return dynamo.query(request);
    } catch (RuntimeException e) {
        // Wrong: retries every error, including schema bugs.
    }
}
~~~

then actual request counts multiply by SDK retries, triggering a **retry storm** when a table throttles. You must:

- Know the configured SDK retry mode/max attempts.
- Use backoff with jitter and retry only eligible errors.
- Enforce an overall API/job deadline; stop once the caller gives up.
- Cap per-operation/per-tenant concurrency.
- Use circuit breakers and rate limiting when the backend degrades.
- Never retry ValidationException, permission denials, or schema-invalid queries.

### 17.3. Read Retries Differ from Write Retries

`GetItem`, `Query`, and `Scan` are reads and can normally retry on transient errors within deadline, though results can **differ between attempts** if items update concurrently. Do not confuse read retries with a snapshot.

If a worker runs `UpdateItem` and times out, the **write outcome may be unknown**. Retrying non-idempotent updates like counter increments or generating new event IDs risks double application. Use operation IDs, conditions/versions, and reconciliation where needed.

### 17.4. Throttling Can Occur Despite Remaining Table Capacity

A hot partition key or hot index key receiving most traffic can bottleneck under skewed distribution. In some topologies, raising total RCUs will not cure a hot key.

Inspect:

- Partition-key access skew and hot partitions.
- Size/cost of Query item collections.
- Scans/parallel Scans running alongside online traffic.
- GSI write/read hot keys.
- Metrics on throttling reasons and consumed capacity.

## 18. Redesigning an Endpoint Currently Using Scan

### 18.1. Initial Design

A Java service once wrote:

~~~text
GET /tenants/shop-a/orders?status=PAID&limit=20
    -> Scan Orders
    -> Filter tenantId=shop-a AND status=PAID
    -> take first 20
    -> sort createdAt DESC in Java
~~~

Problems:

- Scan traverses beyond the tenant's scope.
- Filter does not reduce capacity for read data.
- Taking the first 20 items before sorting **cannot find the global top 20**.
- `Limit=20` can return fewer than 20 after filtering even when tens of thousands of matches sit on later pages.
- As the table grows, cost scales with total data and can throttle other endpoints.

### 18.2. Switching to a Query-Driven GSI

Schema:

~~~text
Orders base:
  PK = TENANT#<tenant>
  SK = ORDER#<orderId>
  status, createdAt, version ...

GSI OrdersByTenantStatusCreated:
  GSI1PK = TENANT#<tenant>#STATUS#<status>
  GSI1SK = CREATED#<UTC timestamp>#ORDER#<orderId>
~~~

When creating/updating an order, the application/mapper must set `GSI1PK` and `GSI1SK` by status/createdAt. The GSI projects attributes the list endpoint needs, such as order ID, status, createdAt, and totalAmountMinor.

New API:

~~~text
GET /tenants/me/orders?status=PAID&limit=20
    -> Trusted tenant from principal
    -> Query IndexName=OrdersByTenantStatusCreated
       GSI1PK=TENANT#shop-a#STATUS#PAID
       ScanIndexForward=false
       Limit=20
    -> Return projected DTOs + signed nextCursor
~~~

GSI eventual consistency must be documented in the list API. When a user needs immediate authoritative state after payment, an ID-based `GetItem` reading the table provides the verification path.

### 18.3. Migrations Can Expose Missing Data While Building an Index

Changing access patterns requires:

1. Defining query shape, selectivity, SLO, and current Scan cost.
2. Finalizing GSI key schema, avoiding overly hot tenant/status keys.
3. Creating the GSI through operational workflows; monitoring build/backfill progress, capacity, and throttling.
4. Writing complete index attributes for existing and new items; ensuring index entries appear per key/sparse rules.
5. Comparing old/new outputs on representative datasets, especially order, pagination, and status changes.
6. Capped/sampled shadow reads so production load is not doubled.
7. Gradual traffic shift; watching `Count/ScannedCount`, consumed units, and p95/p99.
8. A **controlled** fallback while the index is not ready; never blindly fall back to a full-table Scan.
9. Removing legacy Scan code once data and query contracts are verified.

### 18.4. Avoiding an Overly Hot GSI Partition

If `shop-a` has millions of PAID orders and heavy top-N queries or status writes:

~~~text
GSI1PK = TENANT#shop-a#STATUS#PAID
~~~

can become a hot key. You may need **time buckets** or shards:

~~~text
GSI1PK = TENANT#shop-a#STATUS#PAID#MONTH#2026-11
~~~

However, querying "20 newest PAID across multiple months" will require scanning newer buckets first and then older ones as needed; multiple shards require top-N merging. This is the **write distribution vs read fan-out** trade-off. Do not pick buckets/shards by guesswork—measure the workload.

## 19. Observability: Proving the New Query Beats Scan

### 19.1. Minimum Metric Set

| Metric | Meaning |
| --- | --- |
| `operation` GetItem/Query/Scan | Access path breakdown |
| Latency p50/p95/p99 | User-facing and tail latency |
| `ConsumedCapacity` per request | Actual read cost |
| `Count`, `ScannedCount` | Selectivity and read amplification |
| `pagesPerRequest` | How many pages one request reads |
| `itemsReturned`/`itemsEvaluated` | Whether reads exceed returned output |
| Throttling count/reason | Load or hot key signals |
| Retry attempts | Amplified load during errors |
| Observed GSI read/update lag | Freshness of lists/indexes |
| API deadline exceeded | Whether multi-page reads breach SLO |
| Bytes in/out | Network/serialization cost |
| Partition-key skew by aggregate bucket | Spots hot tenants/keys without leaking PII |

Never report only "20 ms average API latency". An endpoint with 2-second p99 whenever Scan hits empty pages can still ruin user experience. Inspect latency by data size, tenant group, and scan selectivity.

### 19.2. Comparative Experiment

~~~text
Dataset:
  1,000,000 orders
  1,000 tenants, clear skew between large and small tenants
  2% PAID orders in the hard search group

Run A: Scan + FilterExpression
Run B: Query GSI by tenant/status/time

Measure:
  p95/p99 latency
  Count, ScannedCount
  consumed read capacity
  page count and timeouts
  item ordering/correctness
~~~

Evaluate with datasets growing over time, not just 100 test items. Remember a GSI query may temporarily differ from a table scan due to consistency modes; benchmarks must separate **correctness/lag** from **read cost**.

### 19.3. GSI Write Amplification Cost

GSIs accelerate reads while adding storage/update costs. If an endpoint runs once a month, a controlled batch scan may be cheaper operationally than maintaining an always-updated GSI; if an endpoint runs 1,000 times/second, a query-first index is usually worthwhile.

Do not create 20 GSIs just because an API has 20 filter combinations; group access patterns and measure usage, key distribution, item sizes, and update costs.

## 20. Testing with DynamoDB Local and Integration Environments

### 20.1. What Should Unit Tests Cover?

Without calling real AWS, test:

- Principal `shop-a` builds `PK=TENANT#shop-a`.
- `GetItem` includes both `PK` and `SK`, never omitting sort keys.
- `Query` sets key conditions and `IndexName` matching the pattern.
- GSI requests do not set `ConsistentRead=true`.
- Query validation errors never auto-fallback to Scan.
- Tampered or cross-tenant cursor tokens are rejected.
- Empty pages with `LastEvaluatedKey` do not terminate read loops.
- Max pages/limits/deadlines are enforced before issuing more requests.

Mocks do not verify real 1 MB page boundaries, RCUs, or GSI lag; those belong to other test tiers.

### 20.2. Integration Testing on DynamoDB Local

DynamoDB Local can verify basic key/query/filter/pagination behaviors and AWS SDK mappings. However, it is **not identical** to the managed DynamoDB service regarding capacity/throttling, IAM, scaling, and GSI operations; validate SLOs and permissions in an appropriate AWS environment.

A test matrix:

| Scenario | Expected |
| --- | --- |
| GetItem with full PK+SK | Returns exact item |
| GetItem missing SK on composite key | Validation error, returns no other item |
| GetItem non-existent key | Empty item response |
| Query same PK with 3 SKs | Correct SK order |
| Query reversed `ScanIndexForward` | Reversed order |
| Query missing PK equality | Validation error |
| Query sort range with normalized timestamps | Accurate range results |
| Query `status=PAID` via filter | `ScannedCount` can exceed `Count` |
| Query empty page from filter with LEK present | Pagination continues |
| GSI query PAID by time | Matches index keys |
| Query GSI with ConsistentRead=true | Rejected as unsupported |
| Scan with filter | Does not default to GetItem-level read cost |
| Parallel scan with per-segment checkpoints | Cursors not shared across segments |
| Cursor token from another tenant | Rejected by application |
| Item changes between two pages | Contract does not promise snapshot |
| Timeout/throttling | Not mapped to not-found |
| Table/index migration and backfill | No missing required items before cutover |

### 20.3. Cursor Edge-Case Test Is Crucial

A simulated case:

~~~text
Page 1:
  Count = 0
  ScannedCount = 5
  LastEvaluatedKey = { PK=TENANT#shop-a, SK=ORDER#o-105 }

Page 2:
  Count = 2
  ScannedCount = 5
  LastEvaluatedKey = empty
~~~

The application must continue past page 1 or return a valid cursor for the caller; never return `404 Not Found` and drop the position, because page 2 holds matching items.

### 20.4. Load Testing in an Isolated AWS Environment

Integration/load test environments need:

- Dedicated account/Region/tables under granted permissions.
- Clearly skewed data distribution (large tenants, rare statuses, hot IDs).
- Query/Scan read capacity budgets to avoid unexpected bills or throttling.
- Observability for capacity, latency, throttling, and GSI lag.
- Never scan entire production tables just to benchmark.
- Never delete (`DeleteTable`) or wipe shared data for test cleanup.

## 21. Scenario Exercise: Multi-Tenant Order Screen

A Java system serves 500 shops and 15 million orders:

~~~text
Orders table:
  PK = TENANT#<shopId>
  SK = ORDER#<orderId>
  status
  createdAt
  version
  totalAmountMinor
~~~

Requirements:

1. View order `o-117` details for the current shop.
2. List 20 orders of the current shop by `orderId`, no status filter.
3. List the 20 newest `PAID` orders by `createdAt`.
4. Fetch details for 30 known order IDs from a list.
5. Audit all legacy items in a single migration pass.
6. After payment, users must see the **authoritative state** immediately.
7. A `Query` with `FilterExpression` returns `Items=[]`, `ScannedCount=20`, and `LastEvaluatedKey` present.
8. An 8-segment Scan job crashes when 3 segments are partially complete.
9. A large tenant causes a hot GSI partition key.
10. A user tampers with the cursor to switch tenants.

### 21.1. Choose the API

| Requirement | API/Design |
| --- | --- |
| (1) By order ID and tenant | `GetItem` with both `PK` + `SK` |
| (2) Item collection list by orderId | `Query` by `PK`, `begins_with(SK, ORDER#)` and cursor |
| (3) Status + createdAt | `Query` on GSI with tenant/status partition key, time sort key |
| (4) 30 exact keys | `BatchGetItem`, handling `UnprocessedKeys` |
| (5) Full-table traversal | Checkpointed, rate-limited batch `Scan` job |
| (6) Confirm newly written order | Strong `GetItem` on base table or conditional write result; not lagged GSI |
| (7) Empty page with LEK | Continue / return cursor, do not treat as end |
| (8) Job crash | Save cursor **per segment**, idempotent sink, resume |
| (9) GSI hot key | Measure load, consider time buckets/shards/another read model |
| (10) Tampered cursor | Reject via token validation, tenant binding, integrity protection |

### 21.2. Explanation Questions

1. Why does `GetItem` reject `PK` alone when a table has `SK`?
2. Can `Query` find all `status=PAID` items if status is only a regular attribute?
3. Does `FilterExpression` reduce RCUs proportionally to post-filter items?
4. Why is `LIMIT 20` + Scan + Java sort not equivalent to the table-wide top 20?
5. Why does `Query` on `Orders(PK, SK=ORDER#id)` not automatically return newest by createdAt?
6. What does a page with `Count=0`, `ScannedCount=50`, and `LastEvaluatedKey` present indicate?
7. Why can a Query on a GSI not use `ConsistentRead=true`?
8. Does `ProjectionExpression` make a table GetItem charge RCUs as if the item had only 2 fields?
9. Why does adding a GSI both help reads and raise write cost?
10. When do you need `BatchGetItem` instead of a single `Query`?
11. Does Scan with `ConsistentRead=true` produce a consistent table snapshot across pages?
12. Why can parallel Scan throttle user `GetItem` requests?
13. Why must a cursor be bound to the tenant and query signature?
14. Does `dynamo.queryPaginator(...)` mean an HTTP request will only read 20 items?
15. Can increasing read capacity fix a poorly designed partition key?

### 21.3. Suggested Answers

- **Q1:** composite primary keys require both partition and sort keys to identify one exact item.
- **Q2:** status cannot be a key condition if not in a key/index; filters drop post-read. Efficiency requires an appropriate GSI/table.
- **Q3:** no. Capacity is billed by data read/evaluated before filtering.
- **Q4:** Scan has no global sort by createdAt; Java sorts only fetched items, not the entire table.
- **Q5:** the sort key is order ID; `ScanIndexForward=false` only reverses ID order.
- **Q6:** the page may have been completely filtered out, while the query range is not finished; continue using `ExclusiveStartKey`.
- **Q7:** GSIs support eventual consistency only.
- **Q8:** no; projection shrinks payload, not table read capacity calculation based on returned fields.
- **Q9:** indexes have storage, write/update maintenance, and capacity costs, and index updates can lag.
- **Q10:** when fetching multiple distinct exact primary keys, including across different partition keys, in a batch.
- **Q11:** no. Strong read is a per-item read guarantee at read time, not a whole-Scan snapshot.
- **Q12:** shares capacity/throughput budgets or creates hot partitions/read surges affecting online traffic.
- **Q13:** prevents reusing another tenant's/filter's cursor and stops tampering or out-of-scope reads.
- **Q14:** no. A paginator can keep fetching pages if the caller iterates it completely, even when Limit is set per page.
- **Q15:** no. Higher capacity does not turn a scan into a key lookup; hot keys, cost, and SLOs remain problematic.

### 21.4. Code Improvement Exercise

Initial code:

~~~java
ScanRequest request = ScanRequest.builder()
    .tableName("Orders")
    .filterExpression("#st = :paid")
    .expressionAttributeNames(Map.of("#st", "status"))
    .expressionAttributeValues(Map.of(
        ":paid", AttributeValue.builder().s("PAID").build()))
    .limit(20)
    .build();

var result = dynamo.scan(request);
// Anti-example: sorts only the read items by createdAt.
return result.items().stream()
    .sorted(java.util.Comparator.comparing(
        item -> item.get("createdAt").s()))
    .toList();
~~~

Replace it with:

1. A GSI keyed by `tenant/status` and time sort, projecting fields needed by the list DTO.
2. `QueryRequest` targeting `IndexName`, GSI partition key equality, and `ScanIndexForward=false`.
3. A response containing `items`, `nextCursor`, and eventual consistency metadata.
4. Tests for GSI query, pagination, duplicate/out-of-order updates, and unauthorized tenant cursors.
5. Strong `GetItem` as the verification path for a specific item after sensitive changes.

Key takeaway: **change the data access path**, rather than just tuning Java `stream().sorted()`.

## 22. API Selection Checklist Before Code Review

1. **Full primary key of a single item known?** Use `GetItem`.
2. **Multiple full primary keys known?** Consider `BatchGetItem`/`TransactGetItems`.
3. **Want a list/range within one partition key?** Use `Query` with valid key conditions.
4. **Need sorting by createdAt?** Ensure the table/GSI sort key actually encodes the timestamp.
5. **Frequent filter outside keys?** Consider a GSI/table tailored to the query pattern.
6. **Never use Scan as a substitute for a missing index** on hot paths.
7. **Reading a GSI?** Do not enable `ConsistentRead=true`.
8. **Need read-after-write on the source item?** Use a strong read on the table or write response data.
9. **Reading multiple pages?** Must handle `LastEvaluatedKey`/`ExclusiveStartKey`.
10. **Empty page while cursor remains?** Do not stop or claim not-found.
11. **`Limit` caps evaluated items per page**, not total matching items.
12. **`ProjectionExpression` shrinks payload**, not per-field capacity on base table items.
13. **Measure `Count`, `ScannedCount`, `ConsumedCapacity`**, and latency.
14. **If Scan is necessary**, cap pages, segments, concurrency, and capacity.
15. **Multi-page Scan is not a snapshot**, even with strong item reads.
16. **Cursors are protected** by tenant/query/index/sort/expiry.
17. **IAM and tenant key scoping** do not rely on caller-supplied FilterExpressions.
18. **Never auto-fallback failing Queries to Scan** to hide schema mismatches.
19. **Understand SDK retries**, enforce deadlines/backoff, and prevent retry storms.
20. **Measure hot partitions/GSI keys**, not just aggregate capacity.
21. **Check GSI projections** before incurring N+1 `GetItem` calls.
22. **Test on DynamoDB Local and an appropriate AWS environment**, never equating one to the other for performance/quotas.
23. **Migrate read models/indexes safely** with backfills, cutovers, and validation.
24. **When coordinating multiple NoSQL stores**, explicitly state the authoritative source and projection lag—never fake cross-store transactions.

## Conclusion

In DynamoDB, **`GetItem`**, **`Query`**, and **`Scan`** are not three names for the same search command. **`GetItem`** reads one item by **full primary key**; **`Query`** reads an ordered slice within a **table or index partition key**, optionally constrained by sort key; and **`Scan`** traverses a table or index and should generally be reserved for bounded jobs, batches, or migrations. `FilterExpression`, `Limit`, and `ProjectionExpression` shape responses, yet **never turn a broad read into a cheap lookup**. In Java, use the proper AWS SDK 2.x APIs, paginate with `LastEvaluatedKey`, monitor `Count/ScannedCount/ConsumedCapacity`, request strong consistency only where supported, protect tenants and cursors, and design GSIs/tables from **access patterns** before raising timeouts or read capacity. A resilient endpoint not only returns accurate data on small tables, but also **reads the right scope, bounds cost, and behaves consistently as data, traffic, and topology grow**.

## Official References

- [DynamoDB GetItem API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_GetItem.html): primary key, `ConsistentRead`, projection, and response.
- [DynamoDB Query API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Query.html): key conditions, filters, `Limit`, `LastEvaluatedKey`, and result counts.
- [DynamoDB Scan API Reference](https://docs.aws.amazon.com/amazondynamodb/latest/APIReference/API_Scan.html): traversal, filtering, pagination, and parallel Scan.
- [DynamoDB read consistency](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/HowItWorks.ReadConsistency.html): table/LSI/GSI, consistency, and multi-Region.
- [AWS SDK for Java 2.x DynamoDB examples](https://docs.aws.amazon.com/sdk-for-java/latest/developer-guide/java_dynamodb_code_examples.html): official Java samples per API.
- [DynamoDB Query pagination](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Query.Pagination.html): empty pages still carrying continuation keys.
