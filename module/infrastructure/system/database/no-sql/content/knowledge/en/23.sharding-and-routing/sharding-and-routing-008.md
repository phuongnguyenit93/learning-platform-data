# Cost of Result Gathering, Sorting, and Cross-Shard Aggregation

## 1. Opening Scenario: One Simple Query That Touches the Whole Cluster

An e-commerce application stores orders in a NoSQL system split across multiple **shards**. Each shard holds a subset of orders. The admin UI requests:

> “Display the 20 newest orders across all customers, ordered by creation time descending.”

Conceptual command:

```javascript
db.orders.find(
  { status: "PAID" }
).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

If `status` is not a predicate that can route to a narrow set of shards, the database may have to dispatch the query to **many shards**:

```text
Client
   |
   v
Query router
   |------> Shard 1: filter and fetch candidate records
   |------> Shard 2: filter and fetch candidate records
   |------> Shard 3: filter and fetch candidate records
   |------> Shard 4: filter and fetch candidate records
   |
   v
Gather candidates
Sort to establish global order
Return the 20 newest records
```

The user wants only **20 rows**, yet the system may read indexes, send RPCs, process results, and hold memory across the **entire cluster**. If the same query also asks for `COUNT(DISTINCT userId)` or `GROUP BY productId ORDER BY revenue DESC`, aggregation costs can grow far larger.

That is the core lesson: **sharding distributes data and write load, yet queries needing a global view can incur cross-shard gathering, sorting, and aggregation costs**.

Never conclude “more shards always makes every query faster”. Sharding helps **certain access paths**, while introducing **network fan-out, merging, coordination, memory pressure, and tail latency** for operations that combine data.

## 2. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **targeted single-shard queries** from **multi-shard fan-out queries**.
2. Describe the **scatter–gather** model and where CPU, RAM, I/O, and network costs arise.
3. Understand why global **`ORDER BY + LIMIT`** needs a merge step, and when local top-K works.
4. Explain why **large `OFFSET`** and multi-shard pagination are typically expensive or unstable.
5. Correctly compute **`SUM`, `COUNT`, `AVG`, `MIN`, `MAX`, `DISTINCT`, percentiles, and top groups** over partitioned data.
6. Separate aggregations pushable to shards from those forcing coordinators to hold large state.
7. Recognize **data skew, hot groups, disk spilling, stragglers, and p99 amplification**.
8. Design shard keys, indexes, read models, and APIs for critical queries.
9. Read corresponding execution plans/metrics in MongoDB, Elasticsearch/OpenSearch, Cassandra, DynamoDB, and Redis Cluster.
10. Specify **snapshot, consistency, missing-data, and partial-result** rules in cross-shard reports.

## 3. Agreed Terminology

| Term | Meaning |
| --- | --- |
| **Shard / partition** | A slice of data distributed per a partitioning rule |
| **Shard key / partition key** | Field or tuple influencing data placement and routing |
| **Router / coordinator** | Component receiving queries and dispatching to relevant shards |
| **Targeted query** | Query routable to few shards |
| **Scatter–gather** | Sending a request to multiple shards and gathering results to combine |
| **Fan-out** | Number of shards/sub-branches participating in one query |
| **Merge sort** | Combining locally sorted streams into global order |
| **Partial aggregation** | Computing local aggregate state before merging |
| **Final aggregation** | Combining shard states into the final result |
| **Shuffle / exchange** | Moving data between workers to regroup by a new key |
| **Top-K** | Taking the top `K` items under a defined ordering |
| **Cardinality** | Count of distinct keys/groups |
| **Skew** | Heavily uneven data or load distribution across shards/groups |
| **Spill** | Writing intermediate state from memory to storage |
| **Read model / projection** | Data pre-organized for a specific read path |
| **Watermark / revision** | Marker indicating up to what point data has been processed |

Across systems, “shard” and “partition” do not always map 1-to-1 to physical machines. For instance, DynamoDB's logical partition differs from physical storage internals in the managed service. Never assume a `Query` on one logical partition is always a single RPC to one machine.

## 4. Three Types of Access Paths

### 4.1. Targeted Routing to One Shard or Narrow Set

Suppose data is partitioned by `tenantId`:

```text
tenantId = T01 -> Shard A
tenantId = T02 -> Shard C
tenantId = T03 -> Shard B
```

Query:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID"
});
```

can be **targeted** by shard key depending on sharding config. Filtering/sorting/limiting within this tenant generally avoids reading every shard.

### 4.2. Multi-Shard Queries That Can Prune

If the shard key uses time ranges or a composite prefix, some range predicates hit only a subset of shards.

For example, a `(region, month)` design may query only shards holding the requested region/month when routing metadata and filters align.

Never assume every range query scatters cluster-wide; nor assume a secondary index tells the router which shard holds data without shard-key information.

### 4.3. Cluster-Wide Scatter Queries

```javascript
db.orders.find({
  status: "PAID"
});
```

If `status` cannot identify owning shards, the coordinator may send the query to every relevant shard.

**An index on `status` on each shard** speeds up local filtering, yet **does not reduce the number of shards contacted**. These are two separate optimization axes:

- **Shard targeting:** reduces participating shards.
- **Local access paths:** reduces work inside each shard.

## 5. Scatter–Gather Architecture

Conceptual execution plan:

```mermaid
flowchart TD
    C["Client request"] --> R["Router / coordinator"]
    R --> Q1["Shard 1: filter / local index"]
    R --> Q2["Shard 2: filter / local index"]
    R --> Q3["Shard 3: filter / local index"]
    R --> Q4["Shard 4: filter / local index"]
    Q1 --> G["Gather / merge"]
    Q2 --> G
    Q3 --> G
    Q4 --> G
    G --> F["Final sort / group / limit"]
    F --> O["Client response"]
```

Depending on the engine and query plan, the coordinator layer can:

- Merge sorted streams.
- Perform final aggregation.
- Need to wait for all shards before emitting certain results.
- Run part of a pipeline on shards and the remainder on a merger.
- Assign one shard as merger instead of doing everything on the router.
- Use multi-stage distributed execution engines with exchanges.

**The diagram does not claim every product funnels all raw data to one central router.** What matters is **where data must meet to compute the global result**.

### 5.1. Latency of Fan-Out Queries

Let:

- `S`: shards contacted.
- `T_i`: time for shard `i` to return its required results.
- `T_merge`: merging and final compute time.
- `T_route`: routing/communication overhead.

For a query that must **await all shards**:

\[
T_{\text{query}}
\approx
T_{\text{route}}+\max(T_1,T_2,\ldots,T_S)+T_{\text{merge}}
\]

This is an intuitive model. In many engines, streaming and merging overlap with RPCs; read quorums, retries, or pagination complicate the critical path.

Key point: **global queries are typically governed by the slowest branch**, not the average shard time.

### 5.2. More Shards and Tail-Latency Amplification

Suppose each shard independently finishes within a deadline with probability `p=0.99`.

A query needing all `S` shards has:

\[
P(\text{all shards meet deadline})=p^S
\]

With `S=20`:

\[
0.99^{20}\approx 81.8\%
\]

A single shard hitting 99% within deadline **does not mean** a 20-shard fan-out hits 99%. Independence is illustrative; in reality, shards correlate through shared networks, disks, coordinators, or overload.

### 5.3. Fan-Out Multiplies Other Costs

Each queried shard adds:

- CPU for parsing, planning, and execution.
- Local index seeks and storage reads.
- Network requests and responses.
- Memory buffers, heap, and GC.
- Active connections and awaiting threads/futures.
- Retries on timeouts.
- Merge state on the coordinator.

Thus high shard fan-out impacts not only response latency, but also **total cluster compute cost**, especially when many users scatter concurrently.

## 6. Modeling Data Volume Gathered

Let:

- `S`: shard count.
- `M_i`: candidate records returned from shard `i`.
- `b`: average projected record size in bytes.
- `M = Σ M_i`: total candidates.

If all candidates travel to one merger, transferred payload is roughly:

\[
B_{\text{network}} \approx b\sum_{i=1}^{S}M_i
\]

Illustrative example:

```text
12 shards
Each shard returns 5,000 records
Each returned record is ~500 bytes
```

Total candidates:

\[
M=12\times5,000=60,000
\]

Raw payload volume:

\[
B\approx60,000\times500=30,000,000\text{ bytes}
\]

That is roughly **30 MB (decimal)**, excluding network protocols, serialization, metadata, and compression.

If the final result needs only 20 records, check whether **filtering, projection, local top-K, and query routing** were properly pushed down to shards.

### 6.1. Projection Cuts Bytes, Not Necessarily Read CPU

Instead of fetching whole documents:

```javascript
db.orders.find(
  { status: "PAID" },
  {
    _id: 1,
    tenantId: 1,
    createdAt: 1
  }
);
```

Projections shrink network transfer and merger RAM. Yet if the index is not covering, the shard may still fetch full documents to evaluate predicates or extract fields. Inspect the query plan and documents examined.

### 6.2. Predicate Pushdown

Filters can execute on each shard before returning results:

```text
Filter status=PAID
Project orderId, createdAt
Local sort
Local limit
Send candidates
```

Shards ship far less data. For global aggregations, however, some steps can only be pushed partially; never push down transformations in ways that alter semantics.

## 7. Global Sorting Is Not Concatenating Per-Shard Sorts

Suppose each shard returns orders sorted by timestamp descending:

```text
Shard A:  99, 90, 70
Shard B: 100, 80, 60
Shard C:  98, 95, 65
```

Simply concatenating the three lists:

```text
99, 90, 70, 100, 80, 60, 98, 95, 65
```

is not globally sorted.

For accurate `ORDER BY createdAt DESC`, merge them:

```text
100, 99, 98, 95, 90, 80, 70, 65, 60
```

### 7.1. K-Way Merge

If each shard streams records **sorted by the exact same comparator**, the coordinator uses a priority queue/heap:

1. Take the head element from each shard.
2. Pick the globally leading element.
3. Emit that element.
4. Pull the next element from that element's shard.
5. Repeat until enough results are emitted.

For `S` sorted streams and `N` merged elements, merge compute is roughly:

\[
O(N\log S)
\]

with heap state `O(S)`, excluding network buffers, document payloads, and shard work.

If the engine must **sort unsorted data** on the coordinator, cost spikes alongside memory pressure and disk spills.

### 7.2. Conditions for Correct Merging

- Every shard uses the **exact same sort order** and comparator.
- Sort values have uniform semantics, including nulls/missing fields and collation.
- A **unique, deterministic tie-breaker** separates identical timestamps.
- `createdAt` types never vary across shards.
- Local-only scores are never merged as global scores when scoring differs across shards.
- Interleaved writes/updates/deletes across pages respect the consistency model.

Timestamps are rarely unique. Include a stable ID:

```javascript
.sort({ createdAt: -1, _id: -1 })
```

The exact comparator must run on **every** shard and the merger.

## 8. `ORDER BY + LIMIT` Can Push Top-K Down to Shards

If you need only the **20 newest records** cluster-wide and each shard is sorted by the global comparator, ask each shard for its **top 20**, then merge to pick the global top 20:

```text
12 shards × 20 candidates/shard = up to 240 candidates
Merger picks final 20 results
```

Compared to shipping 60,000 records above, network transfer drops dramatically.

### 8.1. Why Is Local Top-K Enough for Global Top-K?

Under an **identical total order across all shards**, suppose record `x` is not in its owning shard's top K. Then at least K records on that same shard rank ahead of `x`.

Therefore `x` cannot belong to the global top K: that single shard already holds K better records.

Hence **every shard's local top-K contains all candidates needed for global top-K**, provided:

- Each record belongs to one shard in the queried set.
- The comparator defines a global total order.
- Filters run before limiting with identical semantics.
- No subsequent group/aggregate step alters rankings.
- No snapshot skew puts shards on incompatible timestamps.

### 8.2. Local Top-K Is Not Always Safe

Never apply this argument blindly when:

- **Top-K by total revenue per product** must sum the same product's revenue across shards.
- **Search relevance scores** depend on per-shard statistics.
- **`DISTINCT` / `GROUP BY`** precedes ranking.
- Ordering uses a field recomputed on the merger.
- Shards answer from different times when a consistent snapshot is needed.
- Authorization filters run **after** local top-K, dropping candidates and leaving too few results.

Local top-K on raw sorted fields and **top-K after aggregation** are two distinct problems.

## 9. When Local Top-K After `GROUP BY` Gives Wrong Answers

Suppose you want the product with the **highest total purchases system-wide**.

Data sits across two shards:

```text
Shard A:
  Product X: 50 purchases
  Ten products A1..A10: 60 purchases each

Shard B:
  Product X: 50 purchases
  Ten products B1..B10: 60 purchases each
```

`A1..A10` appear only on A; `B1..B10` appear only on B.

If each shard sends only its **local top 10 products**, Product X (`50`) misses both shards' top 10. The merger never receives Product X and may not even know it exists.

Yet **X's global total is 100**, beating every A/B product at `60`. X is the true global #1.

### 9.1. Conclusion

- **Top-K raw records after local sort** can push down under a shared comparator.
- **Top-K groups after global aggregation** cannot safely truncate to local top-K when groups span shards.

Some systems use **candidate overfetching**, error bounds, or heavy-hitter sketches for approximations. Know the accuracy guarantees and algorithm conditions; never label approximations exact.

### 9.2. Partitioning by Group Key Changes the Problem

If all events for Product X partition by `productId`, all purchases of X live inside one logical partition/shard by design.

Then the local group result is already X's complete sum, making global top-K easy. However, a mega-popular product becomes a **hot partition**.

This is the classic trade-off between **colocating data to simplify aggregation** and **spreading load to prevent hotspots**.

## 10. `OFFSET` Across Multiple Shards

An API:

```text
GET /orders?offset=100000&limit=20
```

wants to skip the first 100,000 records in a **global order**.

With offset pagination, the coordinator cannot identify the 100,001st record without examining enough preceding candidates.

In a `top-(offset + limit)` model, each shard may hold/send up to:

\[
K_{\text{local}}=100,000+20=100,020
\]

before the merger extracts this page's 20 items. Some engines optimize specific cases, yet **large offsets generally scale work linearly with page depth**.

### 10.1. Why Asking Each Shard for `LIMIT 20` Is Wrong

Suppose the 100,000 newest records all sit on Shard A. If A returns only 20 records, the coordinator has no way to locate the global 100,001st record.

With offsets, exact global pagination must account for **every skipped record**, not only the requested page size.

### 10.2. Offsets Also Drift Under New Writes

Page 1 is read at `t1`. Before Page 2, new orders arrive at the top of the list:

```text
T1: Page 1 = records 1..20
T2: Three new records insert at the top
T3: Offset 20 -> repeats some records from Page 1
```

Deletes and sort-key updates can also cause skipped records.

**Offset pagination over mutable data never guarantees duplicate-free, gap-free traversal**, even on an unsharded database.

## 11. Cursor/Keyset Pagination for Global Ordering

Instead of “skip 100,000 records”, the client asks:

> “Fetch the 20 records following the last item of the previous page in the defined order.”

With comparator:

```text
createdAt DESC, _id DESC
```

Page 1 returns a cursor:

```json
{
  "lastCreatedAt": "2026-11-14T09:30:00Z",
  "lastId": "O1001"
}
```

Conceptual MongoDB query:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID",
  $or: [
    {
      createdAt: {
        $lt: ISODate("2026-11-14T09:30:00Z")
      }
    },
    {
      createdAt: ISODate("2026-11-14T09:30:00Z"),
      _id: { $lt: "O1001" }
    }
  ]
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

This assumes `_id` is a string comparable under the chosen collation. For `ObjectId` or other types, cursors must serialize/restore the **exact data type**. Inspect actual query plans/indexes for `$or` conditions.

### 11.1. What Should a Cursor Carry?

Depending on the API:

- Values of **all sort keys** from the last record.
- A unique tie-breaker.
- Scope filters and access permissions.
- Version/snapshot token if cross-page stability is required.
- For manual multi-shard merging: per-shard stream cursors or a coordinator-managed token.
- Cursor TTL and schema version.

Protect cursors against tampering if they embed internal details, tenant IDs, or permissions. Never expose shard topology or secrets directly to clients unnecessarily.

### 11.2. Cursors Do Not Create a Snapshot

Keyset pagination avoids large offsets and reduces repeats from new items arriving at the head, yet records **changing sort keys or being deleted** between pages still cause anomalies.

If business rules require “export an exact snapshot of all orders at one point in time”, use snapshots/PIT or watermarked/transactional reads per engine capabilities, not cursors alone.

### 11.3. Paginating When Mergers Combine Shards

A coordinator merging sorted streams may track per-stream cursors and a global frontier. To resume the next page, the system must know:

- Which shard emitted which records.
- Which records were prefetched yet not emitted.
- Whether any shard was missed due to timeout.
- Whether snapshots/route maps changed.

A simple client cursor holding only `lastCreatedAt` can lack tie-breakers or state needed in custom designs. **Never assume every distributed pagination mechanism matches single-table keyset pagination.**

## 12. Java Example: Merging Multiple Sorted Lists

The code below illustrates **K-way merging** at the application layer. Assume each shard returned a small list sorted by `createdAt DESC`, then `id DESC`.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

record Order(String id, Instant createdAt) {}

record CursorItem(int shard, int position, Order order) {}

public class MergeOrders {
    static final Comparator<Order> NEWEST_FIRST =
        Comparator.comparing(Order::createdAt).reversed()
            .thenComparing(Order::id, Comparator.reverseOrder());

    static List<Order> topK(
            List<List<Order>> sortedShards,
            int limit) {

        PriorityQueue<CursorItem> heap =
            new PriorityQueue<>(
                (a, b) -> NEWEST_FIRST.compare(
                    a.order(), b.order()
                )
            );

        for (int shard = 0; shard < sortedShards.size(); shard++) {
            if (!sortedShards.get(shard).isEmpty()) {
                heap.add(new CursorItem(
                    shard, 0, sortedShards.get(shard).get(0)
                ));
            }
        }

        List<Order> result = new ArrayList<>();

        while (!heap.isEmpty() && result.size() < limit) {
            CursorItem current = heap.poll();
            result.add(current.order());

            int nextIndex = current.position() + 1;
            List<Order> sameShard = sortedShards.get(current.shard());

            if (nextIndex < sameShard.size()) {
                heap.add(new CursorItem(
                    current.shard(),
                    nextIndex,
                    sameShard.get(nextIndex)
                ));
            }
        }

        return result;
    }
}
```

Preconditions:

- Every input list is sorted by the **exact same comparator**.
- Records/IDs are not improperly duplicated across shards.
- The comparator defines a strict total order.
- Inputs represent states consistent with the contract.
- Each shard supplies enough candidates for `K`.

This is an **algorithm illustration**. In production, do not hand-build mergers if the database/search engine already handles it; account for memory, streaming, backpressure, cursors, and per-shard errors.

## 13. Distributed `GROUP BY`: Compute Locally, Then Combine

Now replace record fetching with a revenue query:

> “What is the total daily revenue per `categoryId` across the entire system?”

A distributed pipeline might organize as:

```mermaid
flowchart TD
    Q["Group by categoryId"]
    Q --> S1["Shard 1: partial group"]
    Q --> S2["Shard 2: partial group"]
    Q --> S3["Shard 3: partial group"]
    S1 --> M["Merge states by categoryId"]
    S2 --> M
    S3 --> M
    M --> F["Final SUM/AVG/COUNT"]
    F --> R["Result"]
```

Instead of shipping individual orders, shards emit **partial aggregates** per `categoryId`.

### 13.1. `SUM` and `COUNT`

Example:

```text
                 Shard A   Shard B   Shard C
category C01      120       80        30
category C02       50       20        10
```

Merger computes:

```text
C01 = 120 + 80 + 30 = 230
C02 =  50 + 20 + 10 = 80
```

`SUM` and `COUNT` over disjoint datasets combine cleanly from partial sums/counts, provided:

- Each item belongs to the exact target scope.
- Nothing is double-counted by retries or data duplication.
- Filter and timezone semantics match.
- Currency units and numeric types match.
- No required shard is missing.

### 13.2. `MIN` and `MAX`

These combine via:

\[
\min(\min_A,\min_B,\min_C)
\]

or:

\[
\max(\max_A,\max_B,\max_C)
\]

because these operators are associative and commutative. However, if you need the **full record accompanying the min/max**, carry the identifier or an `argmin`/`argmax` state with a tie-breaker; sending a bare number is insufficient.

### 13.3. `AVG` Cannot Average Local Averages

Suppose:

```text
Shard A: count=100, sum=500 -> avg=5
Shard B: count=1, sum=100   -> avg=100
```

Wrong:

\[
(5+100)/2=52.5
\]

Right:

\[
AVG=\frac{500+100}{100+1}
=\frac{600}{101}\approx5.94
\]

Thus the partial state for `AVG` must carry **`(sum, count)`**:

```json
{
  "group": "C01",
  "sum": 600,
  "count": 101
}
```

The merger sums the parts and divides at the end. Averaging local averages holds only in special cases such as equal group sizes.

### 13.4. `COUNT` with Joins/Duplicates Needs Data Rules

If an event appears on multiple shards via replicated caches or re-ingestion, you cannot blindly sum counts from every source and call it logical event count.

Know whether shards are **disjoint partitions** of the counted set or copies of the same data. A replication factor above 1 **never means** summing every replica into report totals.

## 14. Which Aggregations Merge from Small States?

| Operation | Typical Partial State | Mergeability | Watch Out For |
| --- | --- | --- | --- |
| `SUM(x)` | Local sum | Simple | Overflow, decimals, units |
| `COUNT(*)` | Local count | Simple | Duplicates, filters |
| `MIN(x)` | Local min | Simple | Nulls and comparators |
| `MAX(x)` | Local max | Simple | Nulls and comparators |
| `AVG(x)` | `(sum, count)` | Simple with proper state | Never average averages |
| Exact `COUNT(DISTINCT x)` | Distinct set / exact structure | Can be very expensive | Must deduplicate across shards |
| Exact median/percentile | Full distribution or sufficient order structure | Hard to keep state small | Never average percentiles |
| Approx. cardinality | HLL sketch | Algorithmically mergeable | Has error bounds |
| Approx. quantile | Quantile sketch / t-digest per engine | Approximately mergeable | Error and tail bias |
| Top frequent items | Candidate counts / heavy-hitter sketch | Approximable | Local top-K can drop winners |
| Collect all values | List of values | Potentially unbounded | Memory/network explosion |

**Core insight:** an aggregation saves network bandwidth when it has a **compact intermediate state and mathematically sound merge**. Not every aggregation has this property.

### 14.1. Associative, Commutative, Idempotent

Useful properties:

- **Associative:** grouping order does not alter the result (e.g., exact integer sums).
- **Commutative:** merge order does not alter the logical result.
- **Idempotent:** re-applying identical data does not alter the result.

`SUM` is generally **not idempotent** on duplicate events. Also remember floating-point rounding makes computer addition not strictly associative. For money, use decimals/integer minor units and guard overflow and rounding.

## 15. Cross-Shard `COUNT DISTINCT`

Suppose we want active users system-wide:

```text
Shard A: U1, U2, U3
Shard B: U2, U3, U4
Shard C: U3, U4, U5
```

Local distinct counts:

```text
A = 3
B = 3
C = 3
```

Summing them (`9`) is **wrong** because `U2`, `U3`, and `U4` span multiple shards.

Global distinct set:

```text
{U1, U2, U3, U4, U5}
```

Correct answer = **5**.

### 15.1. Exact Solutions

Options:

- Send user IDs or hashed IDs to a dedup/merge layer.
- Run a distributed shuffle by `userId` so all records for a user meet in one group.
- Partition by `userId` so each user belongs to one shard for counting scopes, if access patterns allow.
- Maintain a summary table with uniqueness enforcement and consistent updates.

Exact cost typically scales with **distinct value count**, not just shard count.

### 15.2. Approximate Distinct via HyperLogLog

**HyperLogLog (HLL)** stores a compact sketch estimating cardinality. Compatible sketches merge to estimate unions.

Pros:

- Cuts network transfer dramatically.
- Great for high-cardinality analytics/telemetry.
- Suitable when statistical error bounds are acceptable.

Limits:

- Does not yield the list of distinct users.
- Not exact.
- Must track precision, error models, and cross-version/library merge compatibility.
- Unsuitable when a distinct count drives billing invoices or strict legal quotas.

Never present an approximate cardinality in UI as an exact count without disclosure.

## 16. Percentiles, Medians, and Histograms

A common question:

> “What is the P95 latency of all requests across every shard?”

**Never average local P95s.**

Simple counterexample:

```text
Shard A: 1,000 requests, latency mostly 10 ms
Shard B:    10 requests, latency mostly 1,000 ms
```

Each shard's P95 reflects neither sample weights nor the combined distribution. Averaging the two P95s yields a nearly meaningless number.

### 16.1. Exact Calculation

Exact percentiles require enough global distribution data: raw values, high-resolution histograms, or order-selection structures pinpointing exact ranks.

Data must combine under the chosen percentile semantics (e.g., nearest-rank vs. interpolation).

### 16.2. Approximate Calculation

Use quantile sketches like t-digest, KLL, or engine-native sketches, and merge when algorithms permit.

Document:

- Error bounds or observed accuracy.
- Sketch size.
- Merge semantics/version.
- Outlier handling.
- Time bounds and missing samples.

### 16.3. Histograms Can Be Easier to Merge

If every shard shares **identical bucket boundaries**, add per-bucket counts to build a global histogram. Percentiles derived from finite-resolution histograms remain **estimates**.

## 17. High-Cardinality `GROUP BY` and Memory Pressure

A query:

```text
GROUP BY userId
```

over 100 million events with 20 million distinct `userId`s generates **millions of aggregate states**.

Even if each shard ships partial aggregates, the coordinator may hold groups or shuffle vast state:

\[
Memory_{\text{groups}}
\approx
G\times b_{\text{state}}
\]

where `G` is distinct groups and `b_state` is bytes per state, excluding hash-table, object, allocator, and serialization overhead.

### 17.1. Memory Example

If 1 million groups average 100 bytes of raw state:

\[
1,000,000\times100=100,000,000\text{ bytes}
\]

Roughly **100 MB of raw state**, before overhead. Object/hash-table overhead can multiply real RAM usage substantially.

### 17.2. When Hash Aggregation Exceeds RAM

The engine may:

- Spill intermediate partitions to disk.
- Run external sorts followed by streaming aggregation.
- Add exchange stages.
- Reject the query due to memory caps.
- Trigger heavy GC pauses or severe slowdowns.

Never assume spilling always works automatically: depending on database, version, and stage, it may require explicit flags or hit hard limits.

### 17.3. High-Cardinality Groups Have No Arbitrary Safe Local Limit

With millions of `GROUP BY userId` groups, putting `LIMIT 100` on each shard **before final aggregation** can drop users whose per-shard contribution is modest yet globally top-ranked.

Always check **whether limits apply before or after grouping** and verify candidate-selection correctness.

## 18. `ORDER BY` on Aggregates Does Two Types of Work

Example:

```sql
SELECT categoryId, SUM(amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY categoryId
ORDER BY revenue DESC
LIMIT 10
```

This SQL illustrates semantics; not every NoSQL engine supports this syntax.

A valid plan usually needs:

1. Filter qualifying orders.
2. Compute partial `SUM` per shard.
3. Merge `SUM` by `categoryId` globally.
4. Sort **merged groups** by `revenue`.
5. Return the top 10 groups.

Difference from `ORDER BY createdAt LIMIT 10` on raw records: **the `revenue` sort key is known only after all contributions for the same category meet**.

### 18.1. When Filters Can Push Down to Shards

Predicate:

```text
WHERE status='PAID'
```

can run before `GROUP BY` on each shard.

Predicate:

```text
HAVING SUM(amount) > 1000000
```

normally requires inspecting the post-merge sum. Only push filters to shards via provably equivalent semantic transformations, not merely to shrink data.

### 18.2. Local Partial `SUM` Can Push Down

Instead of sending all orders, shards send:

```json
[
  {"categoryId":"C01","sumAmount":100000},
  {"categoryId":"C02","sumAmount":80000}
]
```

The merger sums by category. Transfer scales with local group count rather than raw order count.

Still, if every shard holds huge numbers of distinct groups, network and memory remain heavy.

## 19. Data Skew and Oversized Groups

Real data distributions are rarely flat:

```text
Shard A:  1 million records
Shard B:  1 million records
Shard C:  1 million records
Shard D: 30 million records
```

If a query awaits all four, Shard D dictates total latency.

### 19.1. Types of Skew

- **Storage skew:** one shard holds far more bytes.
- **Read skew:** one shard receives more queries.
- **Write skew:** one partition key gets hammered continuously.
- **Aggregation skew:** one group key (e.g., hot product) has massive records.
- **Network skew:** one shard sits in a distant region or lossy route.
- **Compute skew:** one shard scans/filters far more data due to distribution.

### 19.2. Hot Groups After Shuffle

Even if raw events spread evenly, `GROUP BY productId` funnels most rows to the worker handling one super-hot product.

If events for Product P form 50% of the log, shuffling by `productId` overloads P's worker while others sit idle.

### 19.3. Partial Aggregation Helps Skew Without Removing All Limits

If each shard pre-aggregates `(productId, sum, count)`, shuffled records for P drop sharply.

Still:

- One shard may process huge input volume locally.
- `collect all values` groups have no compact state.
- Joins on hot keys can explode output size.
- Distinct group counts can still be enormous.

### 19.4. Salting/Sharding Group Keys

One way to split a hot key adds a bucket/salt:

```text
P#0, P#1, P#2, P#3
```

Then aggregate per bucket and merge into Product P at the end.

This splits write and partial-aggregate load, **adding another merge layer**. When invariants like non-negative inventory or exact uniqueness apply, bucketing also needs proper arbitration; salting is a distribution trick, not a correctness guarantee.

## 20. Distributed Joins and Data Movement Cost

An analytics request:

> “Total revenue by customer segment, joining Orders with Customers.”

If orders shard by `orderId` while Customers shard by `customerId`, matching rows sit on different shards.

### 20.1. Co-Located Joins

If both sides partition by compatible join keys and sit on the same shard/partition, joins execute mostly locally.

### 20.2. Broadcast Joins

If one table is small (e.g., a small category lookup table), ship copies to workers scanning the large table.

Cost is modest when small and rarely changing, yet consumes RAM/network and needs lookup version consistency.

### 20.3. Repartition/Shuffle Joins

For two large non-colocated datasets, the engine repartitions one or both by join key:

```text
Orders sharded by orderId
Customers sharded by customerId
        |
        v
Shuffle by customerId
        |
        v
Join partitions
```

This can trigger **all-to-all network exchanges**, inflating transfer and intermediate state.

### 20.4. Denormalization and Pre-Joining

In operational NoSQL, embed `customerSegment` on the order or maintain a segment-oriented read model. Trade-offs:

- Duplicate data.
- Stale attributes when segments change.
- Requires update/rebuild/CDC pipelines.
- Must decide whether historical figures reflect segment at purchase time or current segment.

**Denormalization avoids query-time join costs by shifting cost to writes, sync pipelines, and semantic definitions.**

## 21. MongoDB Sharding: Query Targeting and Merge Pipelines

MongoDB is an example of a document database splitting collections across shards. For sharded collections, routers use the shard key and routing metadata to pick target shards.

Suppose sharding by `tenantId` with a history index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

Targeted tenant query:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

When the query supplies sufficient shard-key predicates, contacted shards shrink. The compound index supports local reads, though exact plans depend on shard key, index selectivity, collation, and version.

### 21.1. Queries Omitting Tenant Scatter

```javascript
db.orders.find({
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

Since `status` does not target shards, the router fans out. Good per-shard indexes still do not remove the need to ask many shards for global top 20.

### 21.2. Global Aggregation Pipelines

```javascript
db.orders.aggregate([
  {
    $match: {
      status: "PAID",
      createdAt: {
        $gte: ISODate("2026-11-01T00:00:00Z"),
        $lt: ISODate("2026-12-01T00:00:00Z")
      }
    }
  },
  {
    $group: {
      _id: "$categoryId",
      revenue: { $sum: "$amountVnd" },
      orderCount: { $sum: 1 }
    }
  },
  { $sort: { revenue: -1, _id: 1 } },
  { $limit: 10 }
]);
```

Lacking `tenantId`, this touches many shards. An engine may split the pipeline into:

```text
Shard side:
  Match
  Partial group
  Output partial states

Merge side:
  Final group
  Sort by total revenue
  Limit 10
```

**Do not treat this exact split as mandatory across all versions and pipelines.** MongoDB applies stage-specific rules and optimizations; inspect actual plans via `explain`.

### 21.3. Inspecting `explain`

```javascript
db.orders.explain("executionStats").aggregate([
  { $match: { status: "PAID" } },
  { $group: {
      _id: "$categoryId",
      total: { $sum: "$amountVnd" }
  }},
  { $sort: { total: -1 } },
  { $limit: 10 }
]);
```

Depending on version, output shows:

- Participating shards.
- Shard-side vs. merger-side stages.
- Index scans, collection scans, and examined counts.
- Sort/group stages.
- Disk spilling (`usedDisk`) or memory metrics if exposed.
- Execution timing and document counts per stage.

Never deduce full cost from a single stage name; read the actual execution plan on your deployment.

### 21.4. `$sort` and `$limit`

With a matching index, the engine leverages index order without a full in-memory sort per shard. Without an index, sorting blocks and burns RAM/disk.

A pipeline like:

```javascript
[
  { $match: { status: "PAID" } },
  { $sort: { createdAt: -1, _id: -1 } },
  { $limit: 20 }
]
```

has better optimization opportunities than:

```javascript
[
  { $group: { _id: "$categoryId", total: { $sum: 1 } } },
  { $sort: { total: -1 } },
  { $limit: 20 }
]
```

because in the second pipeline `total` is known only after grouping.

### 21.5. `$facet`, `$lookup`, and `$unwind`

These stages can balloon intermediate state or record counts:

- `$facet` runs multiple sub-pipelines over the same input with its own resource limits.
- `$lookup` introduces join-like work whose locality depends on shard keys and version.
- `$unwind` multiplies output documents across array elements.

Never assume `allowDiskUse` or adding RAM fixes a fan-out pipeline misaligned with access patterns. Review stages, indexes, shard targeting, and data scope.

### 21.6. Tenant Shard Keys Have Trade-Offs

Putting all orders of `T01` on one shard makes `T01` history reads easy. Yet if `T01` is huge, it causes:

- Hot shards.
- Skewed data sizes.
- Throughput ceilings for large tenants.
- Global queries still scattering.

Compound/bucketed keys or dedicated tenant partitions help, while altering query routing and cross-shard aggregations. **No shard key optimizes every query.**

## 22. Elasticsearch/OpenSearch: Distributed Search and Top-K

Elasticsearch/OpenSearch splits indices into shards and distributes searches across them. An index-wide search typically has phases like:

```text
Query phase:
  dispatch query to relevant shards
  shards compute top-hit/aggregation candidates
  coordinator merges rankings

Fetch phase:
  retrieve documents/source for selected hits
```

Details vary by version, query type, replication, and optimizations.

### 22.1. `from`/`size` and Deep Pagination

Example:

```json
{
  "from": 10000,
  "size": 20,
  "query": {
    "term": {
      "status.keyword": "PAID"
    }
  },
  "sort": [
    { "createdAt": "desc" },
    { "orderId.keyword": "desc" }
  ]
}
```

For deep pages, shards must maintain candidate queues of size **`from + size`**, inflating heap and network. Elasticsearch enforces defaults like `index.max_result_window` (commonly 10,000 in typical configs); check your actual setting instead of assuming all clusters match.

Never raise deep-pagination limits massively as a default performance “fix”.

### 22.2. `search_after` and Point-in-Time

For multi-page traversal:

- Use a deterministic sort.
- Grab the `sort` tuple from the last hit on the page.
- Pass it into `search_after`.
- Use **PIT (Point-in-Time)** when a consistent view across pages is needed per product support.
- Include a unique/stable tie-breaker per contract.

Conceptual example:

```json
{
  "size": 20,
  "sort": [
    { "createdAt": "desc" },
    { "orderId.keyword": "desc" }
  ],
  "search_after": [
    "2026-11-14T09:30:00.000Z",
    "O1001"
  ]
}
```

`search_after` values must match the exact **types and order of sort values** returned in responses. PIT can leverage internal tie-breakers where appropriate; never fabricate fake IDs.

### 22.3. Relevance Scores Across Shards

Sorting by `_score` is trickier than timestamps:

- Each shard computes scores using local statistics and scoring rules.
- Merging hits by score is valid only under the **scoring semantics of the chosen query mode**.
- Modes like `dfs_query_then_fetch` gather distributed term statistics before scoring, adding network work.
- Rescoring phases can reorder top candidates.

Never apply the “local top-K with shared global comparator” proof if shard scores are not yet comparable on a single scale per your contract.

### 22.4. `terms` Aggregations and Top-Bucket Accuracy

A `terms` aggregation:

```json
{
  "size": 0,
  "aggs": {
    "top_categories": {
      "terms": {
        "field": "categoryId.keyword",
        "size": 10
      }
    }
  }
}
```

collects candidate buckets per shard and merges. Depending on settings, local bucket trimming can introduce **errors in global doc counts / top terms**.

Version-specific parameters/metrics to check:

- `shard_size`.
- `doc_count_error_upper_bound`.
- `sum_other_doc_count`.
- `show_term_doc_count_error`.
- Ordering by count or sub-aggregations.
- Bucket/cardinality memory limits.

Raising `shard_size` improves accuracy in many cases at higher network/memory cost, without guaranteeing exactness for every ordering mode.

### 22.5. Composite Aggregations for Iterating Many Buckets

When **paginating across a huge set of group keys** rather than fetching top popular buckets, composite aggregations with `after_key` suit better than giant `terms` aggregations, within engine feature limits.

Distinguish:
- **Paginating buckets by key**.
- **Top-K buckets by post-aggregation metric**.
- **Paginating hits**.

Each has different execution plans and limits.

### 22.6. `track_total_hits`

A query needing 20 hits may not need an exact count of all matching documents. `track_total_hits` lets you configure total-hit tracking depending on configuration.

Never confuse “first 20 hits” with “exact count of 47 million hits”; full counting adds cost, especially on broad queries.

## 23. Cassandra: Partition-Local Queries and Global Query Limits

Cassandra optimizes for **partition-key** lookups and **clustering-column** ordering inside a partition.

Example:

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    order_day date,
    created_at timestamp,
    order_id text,
    status text,
    amount_vnd bigint,
    PRIMARY KEY ((tenant_id, order_day), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Query:

```sql
SELECT order_id, created_at, amount_vnd
FROM orders_by_tenant_day
WHERE tenant_id = 'T01'
  AND order_day = '2026-11-14'
LIMIT 20;
```

aligns cleanly with partition key `(tenant_id, order_day)` and clustering order.

### 23.1. Multi-Day Lists Require Merging

If the UI wants the top 20 orders for `T01` over 30 days, the app queries multiple daily partitions:

```text
T01#2026-11-01 -> local sorted list
T01#2026-11-02 -> local sorted list
...
T01#2026-11-30 -> local sorted list
                    |
                    v
             K-way merge
```

Each partition is sorted locally, yet **there is no automatic global ordering across 30 partitions**. An API layer merges by `createdAt`/`orderId` and tracks per-partition cursors.

### 23.2. Cassandra `ORDER BY` Is Not Arbitrary Global Sorting

CQL `ORDER BY` is constrained by the primary/clustering key and query rules. You cannot expect:

```sql
SELECT * FROM orders_by_tenant_day
ORDER BY amount_vnd DESC;
```

across all tenants/days to behave like an arbitrary distributed SQL engine.

### 23.3. `ALLOW FILTERING` Does Not Replace Access-Pattern Design

Forcing broad filters or scans processes huge data without offering efficient global grouping/ranking. Use:

- Query-driven tables.
- Appropriate secondary indexes if supported for your workload.
- Materialized/projected views.
- External analytics engines for system-wide reports.

Never treat Cassandra as an ad-hoc `GROUP BY + ORDER BY` warehouse simply because it is distributed.

### 23.4. Giant Partitions Hurt Too

Stuffing every year of a tenant's history into one partition reduces queried partition count, yet creates huge partitions, compaction/repair pressure, heavy reads, and hotspots.

Bucketing by day/month/tenant and merging candidates is usually the better trade-off depending on traffic.

## 24. DynamoDB: `Query`, `Scan`, GSIs, and Multi-Key Gathering

DynamoDB models access around **partition keys** and optional **sort keys**; it does not provide a table-wide SQL `GROUP BY` engine like a data warehouse.

### 24.1. Querying by Partition Key

Suppose table:

```text
PK = TENANT#T01#DAY#2026-11-14
SK = 2026-11-14T09:30:00Z#ORDER#O1001
```

Reading recent orders for one partition key:

```text
KeyCondition:
  PK = TENANT#T01#DAY#2026-11-14

ScanIndexForward = false
Limit = 20
```

This leverages sort-key ordering inside one logical partition key—not a table-wide `ORDER BY createdAt` across all PKs.

### 24.2. Many Days, Many Partition Keys

For a monthly top 20, the app queries multiple daily partition keys and merges:

```text
Query day1 -> 20 candidates
Query day2 -> 20 candidates
...
Merge -> top20
```

Account for day count, per-Query latency, concurrency, pagination tokens, and read load. A month spanning dozens of partitions fans out.

### 24.3. `Scan` and Parallel `Scan`

`Scan` traverses wide table/index ranges. `TotalSegments` and `Segment` split work into parallel scan workers within API support.

Parallel `Scan` **boosts throughput**, yet consumes full read capacity and competes with transactional workloads. It does not turn an unmodeled query into a targeted `Query`.

### 24.4. `FilterExpression` Does Not Always Reduce Reads

In DynamoDB `Query`/`Scan`, `FilterExpression` applies **after** items are read per API rules; filtering neither turns `Scan` into a partition-key lookup nor reduces consumed read capacity accordingly.

`Limit` and page sizes reflect items evaluated, so responses can return `LastEvaluatedKey` even when few filtered items return. Paginate per contract—never assume “fewer than `Limit` means done”.

### 24.5. GSIs Support Alternate Paths at a Cost

A GSI like:

```text
GSI1PK = STATUS#PAID#2026-11
GSI1SK = createdAt#orderId
```

serves status/month listings far better than table-wide `Scan`. However:

- Concentrated partition keys create hotspots.
- Incurs storage and write/index maintenance costs.
- GSIs update eventually.
- Requires bucketing if volume or load exceeds one logical group.
- Bucketing a GSI across `N` buckets forces the API to query and merge `N` lists.

**GSIs trade write/storage cost for reduced read scatter.**

### 24.6. Large Aggregate Reports

DynamoDB excels at designed access patterns; table-wide `GROUP BY`, percentile, and `DISTINCT` reports usually fit better by:

- Maintaining properly guarded aggregate items / read models.
- Streaming changes to an analytics store.
- Exporting data to object storage / a warehouse.
- Computing batch results against explicit snapshots/watermarks.

Never rely on `Scan` over a production table as the default for multi-million-record reporting.

## 25. Redis Cluster: Hash Slots and Multi-Key Aggregation

Redis Cluster distributes keys across **hash slots**. Multi-key commands succeed only when keys satisfy command/version slot rules.

Example:

```text
orders:T01:2026-11-14 -> slot S1
orders:T01:2026-11-13 -> slot S2
orders:T02:2026-11-14 -> slot S3
```

Unioning three sorted sets directly fails if keys sit in different slots.

### 25.1. Hash Tags

Redis Cluster supports hash-tag syntax to share slots:

```text
orders:{T01}:2026-11-13
orders:{T01}:2026-11-14
```

This enables same-slot multi-key commands where supported. Yet putting every key of one tenant under one tag concentrates load/bytes on one slice of the cluster.

**Colocation enables local aggregation while risking hotspots.**

### 25.2. Application-Level Merging

When data must span slots, the application can:

1. Read top candidates from each sorted set.
2. K-way merge by score and tie-breaker.
3. Return global top K.
4. Track cursors/versions if paginating.

Never scan the entire Redis keyspace per request for system-wide reports. For exact, durable analytics, Redis may not be the right primary store.

### 25.3. Redis Does Not Guarantee Cross-Slot Snapshots

Reading two separate hash slots can observe two different moments in time. If global snapshots or cross-cluster multi-key transactions are required, check actual guarantees and consider other architectures.

## 26. Time-Based Group-By: Buckets and Rollups

Common reports:

```text
Hourly revenue over 30 days
Product views over 7 days
Order counts by status/region per minute
```

Instead of scanning raw events every time a dashboard opens, maintain **rollup records**:

```json
{
  "bucketHour": "2026-11-14T09:00:00Z",
  "tenantId": "T01",
  "categoryId": "C01",
  "paidOrderCount": 830,
  "revenueVnd": 128000000
}
```

### 26.1. Rollups Shift Cost from Reads to Writes

Pros:

- Dashboards read far fewer documents.
- Cuts fan-out and groups to merge.
- Indexes align directly with queries.
- Time-series render fast.

Trade-offs:

- Every event updates aggregates.
- Duplicate event retries double-count unless guarded.
- Late events must update older buckets.
- Corrections, refunds, and deletes need compensating updates.
- Metric-definition changes require backfills/rebuilds.
- Async rollups lag.

Never label an eventually consistent rollup “instant exact revenue” without guarding source and pipeline consistency.

### 26.2. Idempotent Aggregation

An event:

```json
{
  "eventId": "E1001",
  "orderId": "O1001",
  "type": "ORDER_PAID",
  "amountVnd": 450000
}
```

may be redelivered. A consumer doing only:

```text
INCREMENT paidOrderCount
ADD amountVnd
```

on every delivery double-counts duplicates.

You need:

- Event-ID deduplication within retention.
- Checkpoints/offsets committed alongside side effects.
- Atomic/transactional updates or reconciliation.
- Clear versioning/corrections.
- Out-of-order event handling rules.

### 26.3. Watermarks

A dashboard may state:

```text
Revenue projection currently complete through:
2026-11-14T09:55:00Z
```

Watermarks need clear semantics: **seeing one recent timestamp does not prove no older event is still in flight**. Design event-time/processing-time rules, allowed lateness, and completeness guarantees.

### 26.4. Report Snapshots

If monthly reports must reconcile with accounting, define cutoffs, timezones, late corrections, refunds, and snapshots. Real-time dashboards and closed-period financial reports may require **two distinct sources/aggregation pipelines**.

## 27. Avoid Cluster-Wide `COUNT(*)` on Every Page Load

Pagination APIs often return:

```json
{
  "items": ["...20 orders..."],
  "total": 128005433,
  "page": 1,
  "pageSize": 20
}
```

To compute exact filtered `total` cluster-wide, the database runs a second **COUNT** query that cannot be answered from the page's 20 items alone.

Across shards, `COUNT(*)` reads/counts/merges matching items on every shard; with `DISTINCT` or joins it is far costlier.

### 27.1. API Design Alternatives

- Omit exact `total` when unnecessary.
- Return `hasNextPage` by fetching `K+1` items via cursor.
- Return explicitly labeled approximate counts.
- Return cached/rollup counts with a timestamp/watermark.
- Compute exact counts via separate async jobs/reports when business demands it.
- Return counts only within a targeted tenant/partition.

Never fabricate `total` from one shard or unfiltered collection stats.

### 27.2. `COUNT` Under Active Writes

Even an exact cross-shard count needs a **snapshot scope** to match the items page strictly. If count and items execute at different instants, concurrent writes/deletes make them disagree.

APIs should clarify “as of when `total` was computed” when discrepancies matter to users.

## 28. Consistency of Cross-Shard Aggregations

Sorting and aggregation carry more than compute cost—there is **partial-result consistency**.

Suppose transferring 100 units from A to B:

```text
Shard 1: Account A already debited 100
Shard 2: Account B not yet credited 100 at read time
```

A cross-shard sum over balances observes an intermediate state without snapshot/transaction semantics.

### 28.1. Strong Single-Shard Reads Do Not Equal a Global Snapshot

Shards may be read at different times:

```text
Read Shard 1 at T1
Read Shard 2 at T2
```

Each read is consistent within its key/partition, yet the combined report **is not a consistent cut** at one point in time.

### 28.2. Mechanisms to Consider

- Engine-supported snapshot reads/transactions at required scope.
- Point-in-time search or report snapshots where offered.
- Event logs + watermarks + cut-off materialized aggregates.
- Financial ledgers and period-close rules.
- Consistent exports to analytics storage.
- Explicit `PENDING` states or `asOf` timestamps on reports.

### 28.3. Stale vs. Partial Are Different

- **Stale:** reflects an earlier point in time, yet complete as of that point per contract.
- **Partial:** missing one or more shards/branches due to timeouts/errors.
- **Approximate:** produced by estimation algorithms with error bounds.
- **Inconsistent snapshot:** shards read at incompatible points in time.

Never lump these four states under “slightly delayed data” when they impact business decisions.

## 29. Partial Results: When One Shard Fails to Respond

Suppose a revenue report needs 12 shards, and Shard 7 times out. Two main choices exist:

1. **Fail:** return an error or in-progress status because exact data is unavailable.
2. **Partial response:** return partial results explicitly noting missing shards and uncertainty bounds.

Never silently return:

```json
{"revenueVnd": 900000000}
```

as the exact global total while a shard is missing.

### 29.1. Labeled Partial Response

Custom architecture example:

```json
{
  "complete": false,
  "participatingShards": 11,
  "expectedShards": 12,
  "asOf": "2026-11-14T10:00:00Z",
  "partialRevenueVnd": 900000000,
  "missingShardIds": ["shard-07"]
}
```

Avoid leaking internal infrastructure to public clients unnecessarily; keep shard IDs in privileged telemetry while returning `INCOMPLETE` in public APIs.

### 29.2. You Cannot Guarantee Exact Top-K When a Shard Is Missing

An unresponsive shard could hold the #1 global record. You have no basis to pick an exact global top 20 from 11/12 shards and claim “these are the 20 newest records system-wide”.

If partial lists are acceptable, label them clearly. For permissions, finance, and audits, fail-closed or mark reports incomplete.

### 29.3. Deadlines and Work Cancellation

A fan-out query can hit its API timeout while shards keep working, causing:

- Wasted CPU/I/O.
- Growing queues.
- Retry storms.
- Lingering background load after clients disconnect.

Check engine cancellation/backpressure/query timeouts, propagate deadlines across app layers, and bound concurrency.

## 30. Tuning Shard Keys Around Critical Query Sets

Shard-key selection cannot look solely at write distribution. List core queries:

```text
Q1: List orders for a tenant over time
Q2: Lookup order by ID
Q3: Per-tenant revenue dashboard
Q4: Platform-wide top products
Q5: Historical reports by region/month
```

### 30.1. Tenant-Based Shard Key

Pros:

- Q1/Q3 are targeted or colocated.
- Easy tenant authorization and group residency.
- Keeps a tenant's orders/read models close.

Cons:

- Massive tenants become hot shards.
- Q4 still requires cross-shard aggregation.
- Bare `orderId` lookups may need route maps or extra keys.

### 30.2. Hashed `orderId` Shard Key

Pros:

- Distributes writes and `orderId` point lookups.
- Prevents piling new orders onto one shard when IDs distribute well.

Cons:

- Per-tenant lists may scatter.
- Grouping by tenant or category merges many shards.
- Time-range scans target poorly without another dimension.

### 30.3. Compound/Bucketed Shard Key

Example:

```text
(tenantId, monthBucket, hashSuffix)
```

Balances tenant/month queries with dispersion, yet check routing when queries supply only a prefix or omit bucket/suffix.

More buckets mean more logical partitions to merge on reads; too few buckets create hotspots. There is no universal magic bucket count.

### 30.4. Choice Matrix

| Shard Key | Favored Queries | Queries Paying Scatter/Merge |
| --- | --- | --- |
| `Tenant ID` | Per-tenant lists, intra-tenant aggregates | Global metrics, hot tenants |
| `Order ID` hash | Order point lookups, write dispersion | Tenant timelines, global time sorts |
| Time bucket | Targeted time ranges | Multi-bucket queries, hot latest bucket |
| `Region + tenant` | Regional/tenant reads and writes | Global rankings, cross-region reports |
| `Product ID` | Per-product aggregates | User/order history; hot products |

Benchmark against your **actual query mix and tenant distribution**. Optimizing Q1 while breaking Q2/Q3 can worsen the whole system.

## 31. CQRS and Read Models for Global Queries

Not every global query belongs directly on transactional shards.

Suggested architecture:

```mermaid
flowchart LR
    API["Order write API"] --> DB[("Transactional shards")]
    DB --> OUT["Outbox / CDC"]
    OUT --> Q["Durable event pipeline"]
    Q --> SEARCH[("Search/read index")]
    Q --> AGG[("Aggregate read model")]
    Q --> LAKE[("Analytics warehouse")]
    ADMIN["Admin dashboard"] --> SEARCH
    ADMIN --> AGG
    REPORT["Scheduled report"] --> LAKE
```

### 31.1. Benefits

- Transactional writes are shielded from global grouping queries whenever dashboards open.
- Search indexes serve relevance, full-text, and top hits.
- Aggregate read models serve precomputed metrics.
- Warehouses handle huge scans, joins, and `GROUP BY`s on fitting engines.
- Retention, indexing, and bucketing can be tuned per workload.

### 31.2. Costs

- Eventual consistency between source and projections.
- CDC, replay, and schema-evolution overhead.
- Idempotency and event ordering.
- Backfilling when adding new metrics.
- Source reconciliation.
- Propagating deletes, TTLs, and tombstones across every projection.

A read model pays off when it genuinely slashes scatter/compute cost for frequent queries; never build a projection just to replace an already-fast indexed single-shard query.

### 31.3. Source of Truth vs. Read Models

If a read model says `available=5`, never grant a reservation from that eventual figure when the authoritative source already has `available=1`.

Read models display, suggest, and filter candidates; invariant decisions must check the authoritative source via transactions or conditional operations.

## 32. Where Do Indexes Help in the Pipeline?

A local index helps:

- Filter matching records quickly.
- Return pre-sorted data in index order.
- Avoid document fetches via covering indexes.
- Shrink the record count entering post-filter grouping.
- Speed up targeted range scans.

Yet indexes do not automatically:

- Eliminate querying all shards when the shard key is missing.
- Create global cross-shard sort order when each shard has only local order.
- Compute exact `COUNT DISTINCT` when identical keys span shards.
- Enforce multi-shard consistent snapshots.
- Turn full-table grouping into `O(1)`.

### 32.1. Indexes and Sort Orders Must Match

MongoDB example:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

For query:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

When equality prefixes and sort directions align, the index supports both filtering and sorting. Using a different collation or an unindexed sort expression forces expensive in-memory/disk sorts.

### 32.2. Secondary Indexes Do Not Replace the Shard Key

If a collection shards by `tenantId` yet a query filters only:

```javascript
{ status: "PAID" }
```

even with an index on `status`, the router still dispatches to many shards. Solve targeting separately.

## 33. Measuring and Reading Execution Plans

Cross-shard query tuning must start from measured facts, not a hunch that “the database has lots of nodes”.

### 33.1. Minimum Questions per Query

1. How many shards participate?
2. Why did the query target those shards?
3. How many records were scanned/examined on each shard?
4. How many records were returned from each shard?
5. Is there a local index sort?
6. Is there a blocking sort on the merger?
7. Is group state/cardinality huge?
8. Is there a shuffle/network exchange?
9. How many bytes cross between stages?
10. Are there spills, GC pauses, or queuing?
11. Which shard drives p95/p99 divergence from p50?
12. Is one shard/partition hot or skewed?
13. How many responses time out or return partial?
14. Does pagination use offsets or cursors?
15. Do results require exact snapshots or permit eventual/approximate answers?

### 33.2. Layer-by-Layer Observability

| Layer | Metrics or Evidence |
| --- | --- |
| Router | Fan-out, route misses, targeted shard count |
| Shard | Local plan, index hits, docs examined, CPU, I/O |
| Coordinator | Merge duration, heap, group states, spills |
| Network | Bytes sent, RTT, retries, egress |
| Request | End-to-end p50/p95/p99, deadline misses |
| Storage | Disk pressure, cache hit rate, compaction/GC |
| Read model | Lag, pending events, corrections/replays |
| Consistency | Snapshot/revision mismatches, missing shards |
| Cost | Resource per query, cross-region transfers |

Always compare identical query shapes and data distributions. A query on 10,000 staging records does not represent 100 million production records.

### 33.3. Shard Fan-Out Metric

A valuable metric:

```text
shards_contacted_per_request
```

Group by API endpoint. If `GET /orders/{id}` should be a point lookup yet routinely contacts 30 shards, the routing key or lookup design is broken.

### 33.4. Record Amplification

Measure:

\[
A_{\text{records}}
=
\frac{\text{records examined or transferred}}
{\max(1,\text{records finally returned})}
\]

Returning 20 records after reading millions shows massive amplification. Note this is just an indicator: a table-wide `GROUP BY` returning 10 groups **legitimately reads millions of records** without pre-aggregation.

Never “optimize” by dropping records and returning wrong totals.

## 34. Benchmarking Options Fairly

Compare three ways to serve order lists:

**Option A:** Cluster-wide scan/aggregate on every call.

**Option B:** Each shard index-sorts and ships local top 20; merger picks global top 20.

**Option C:** Maintain a pre-built global read model.

Comparison:

| Criterion | A | B | C |
| --- | --- | --- | --- |
| Read cost | Very high | Depends on fan-out and local indexes | Lower when access pattern fits |
| Write cost | Minimal projection work | Minimal projection work | Higher due to read-model updates |
| Freshness | Per source read contract | Per source read contract | Often eventual |
| Accuracy | Exact with matching snapshot | Exact top-K if assumptions hold | Depends on pipeline & watermarks |
| p99 latency | Sensitive to scans/shards | Sensitive to shard count & stragglers | Sensitive to indexes & lag |
| Operations | Fewer pipelines | Tune indexes/router | CDC/rebuilds/reconciliation |
| Risks | Production overload | Fan-out, cursors | Stale projections or dropped events |

Never declare C superior solely for speed; on endpoints needing transactional freshness, an eventual read model fails business needs.

### 34.1. When Benchmarking

Hold constant:

- Dataset size and group-key distribution.
- Shard count and topology.
- Document/projection sizes.
- Indexes and shard keys.
- Filter selectivity.
- Read concern / consistency level.
- Concurrency and client region.
- Warm vs. cold cache state.
- Spill settings and memory caps.
- Exact vs. approximate definitions.
- Timeout/error rates.

Inspect **tail latency, bytes transferred, shard CPU, and memory**, not just requests/second.

## 35. Real-World Application: Designing a “Top Products in 24 Hours” Page

Requirement:

```text
Return the 10 highest-revenue products
over the last 24 hours
across the entire platform.
```

Orders are sharded by `tenantId` to optimize per-tenant queries.

### 35.1. Direct Approach

Across all shards:

1. Filter paid orders in the last 24 hours.
2. Group by `productId`, `SUM` revenue.
3. Merge partial sums.
4. Sort completed groups.
5. `Limit 10`.

Pros: fewer pipeline components. Cons: each request scans many orders/shards and merges many groups.

### 35.2. Common Mistake

Having each shard return its local top 10 products by revenue to the coordinator. This **can drop the global winner** if a product has moderate revenue on every shard yet the highest combined sum.

If using approximate candidates, measure and disclose error bounds—never call it exact unless algorithmically guaranteed.

### 35.3. Rollup Approach

Every payment emits an idempotent event:

```json
{
  "eventId": "PAY-O1001-1",
  "productId": "P100",
  "amountVnd": 450000,
  "paidAt": "2026-11-14T09:30:00Z"
}
```

A read model maintains:

```text
(productId, hourBucket) -> revenueSum
```

Top-10 queries sum 24 hourly buckets per relevant product or consult a controlled materialized leaderboard.

Must handle:

- Refunds, chargebacks, and corrections.
- Late payment events.
- Duplicate deliveries.
- Timezone and window boundaries.
- Missing data during consumer lag.
- Tie-breaking and rebuilds from source.
- Deleted products or category changes.

### 35.4. Returning a Watermark to the Dashboard

Display:

> “Data updated through 09:55 UTC; statistics may lag.”

Ensure the watermark genuinely proves pipeline completeness up to that instant, not merely the timestamp of the newest observed event.

## 36. Real-World Application: Per-Tenant Activity Feed

Requirement:

```text
GET /tenants/T01/activity?limit=50
```

Putting all `T01` events on one hot partition makes queries trivial yet concentrates writes.

Bucketed design:

```text
PK = T01#2026-11-14#bucket0
PK = T01#2026-11-14#bucket1
PK = T01#2026-11-14#bucket2
PK = T01#2026-11-14#bucket3
```

Each bucket sorts by timestamp/ID. The API queries each bucket for top-50 candidates, then K-way merges.

### 36.1. Trade-Offs

- More buckets: better write dispersion, higher read fan-out and merge cost.
- Fewer buckets: narrower reads, higher hot-partition risk.
- Cursors must maintain global order and may carry per-bucket continuation tokens.
- Spanning more days/weeks multiplies queried partitions.
- Reading multiple buckets is not automatically an atomic snapshot.

This cleanly illustrates how **sharding to scale writes creates gathering costs on reads**.

## 37. Security and Tenant Isolation During Merging

A cluster-wide query touches multi-tenant data. Filtering permissions **after** merging risks:

- Transferring unauthorized data over the network.
- Holding sensitive documents in coordinator memory.
- Returning fewer than `topK` items if `limit` ran before authorization filtering.
- Leaking metadata via counts, timing, or query diagnostics.

### 37.1. Push Authorization Filters Down Properly

If a user may read only tenant `T01`:

```javascript
db.orders.find({
  tenantId: "T01",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: -1
}).limit(20);
```

Take `tenantId` from the server's authenticated context, never trusting arbitrary client input. The tenant predicate acts as both a **security boundary** and a query-targeting filter.

### 37.2. Never Limit Before Filtering Permissions

Wrong in custom designs:

```text
Fetch global top 20 ignoring permissions
Filter out unauthorized records
Return the remaining 3 records
```

If you must return the top 20 **within the user's authorized scope**, filter before selecting top 20 or use a verified refill strategy that leaks nothing.

### 37.3. Partial Results Must Not Leak Internals

Public APIs can report `complete: false` or “report updating”, while restricting shard IDs/hostnames to privileged logs. Never embed internal routing details in unprotected cursors.

## 38. When to Use a Dedicated Analytical Engine?

A transactional NoSQL store excels at:

```text
GetOrderById
ListOrdersForTenant
GetInventoryForSku
UpsertUserPreferences
```

Whereas queries like:

```text
Join multiple large tables
GROUP BY 10 million keys
ORDER BY SUM(...) DESC
COUNT DISTINCT hundreds of millions of IDs
System-wide P95 latency across many dimensions
```

fit far better on:

- Analytical columnar stores.
- Distributed SQL engines.
- Search/aggregation engines.
- Batch/stream processing + rollups.
- Data warehouses/lakehouses.

Not because “NoSQL is weak”, but because **engines optimize for different access patterns and physical cost models**.

### 38.1. Never Move Data Without a Consistency Contract

When exporting to analytics:

- What is the source of truth?
- Can CDC drop or duplicate events?
- How do schemas evolve?
- How do deletes and TTLs propagate?
- Can you replay/backfill?
- At what cutoffs is data locked?
- Are reports exact or approximate?
- What are RPO/RTO and access controls?

Cutting query cost must never compromise correctness on critical business reports.

## 39. Workflow for Optimizing a Cross-Shard Query

### Step 1 — Write the Query Contract

```text
Operation:
Filter:
Sort comparator + tie-breaker:
Page size:
Exact / approximate:
Snapshot requirement:
Maximum allowed staleness:
Deadline:
Tenant/authorization scope:
```

### Step 2 — Check Shard Key and Query Targeting

Does the query carry enough shard-key predicates to route? Are there matching ranges/prefixes? Must all shards be contacted?

### Step 3 — Diagram the Plan

Mark:

```text
Local scan/index
Local filter
Local sort
Local aggregate
Network transfer
Merge/shuffle
Final aggregate
Final sort
Limit/page
```

### Step 4 — Estimate Intermediate Data

Shards, records/shard, bytes/record, group cardinality, state memory, network bytes, and spill risk.

### Step 5 — Decide Valid Pushdowns

- Filter before grouping.
- Projections.
- Local top-K when raw records share a comparator.
- Partial `SUM`/`COUNT`/`AVG` states.
- Partition pruning predicates.

Never push arbitrary local limits ahead of global group top-K.

### Step 6 — Check Distribution and Hotspots

Does any shard, tenant, partition, product, or category dominate data or load?

### Step 7 — Optimize Pagination

For deep pages, prefer cursors/keysets/PIT over huge offsets. Drop exact total counts from interactive responses if unneeded.

### Step 8 — Evaluate Read Models

If the same global aggregation runs constantly, evaluate rollups, materialized views, or warehouses. Define lag, idempotency, repair, and rebuilds.

### Step 9 — Benchmark and Measure per Layer

Read `explain`, measure network bytes, shards contacted, merge memory, spills, p95/p99, and error/partial rates under realistic skew.

### Step 10 — Document Failure and Consistency Behavior

On shard timeout, fail or return partial? Is there a snapshot? Can reads be stale? How do retries and cancellation work?

## 40. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| “Sharding always speeds up queries.” | Global queries add fan-out and merge costs |
| “Having an index avoids asking many shards.” | Local indexes and shard targeting are distinct |
| “Returning 20 rows reads only 20 rows.” | May examine vast candidates/groups |
| “Sorting each shard makes the cluster sorted.” | Needs K-way merge under a unified comparator |
| “Global top 20 = concatenate local top 20s.” | Must merge, not concatenate |
| “Local top-K by group suffices for global top-K.” | Groups can accumulate across shards |
| “Huge `OFFSET` is fine if `LIMIT=20`.” | May process `offset + limit` candidates |
| “A cursor is always a snapshot.” | Cursors resume order without freezing mutations |
| “Global `COUNT DISTINCT` = sum of local distincts.” | Keys appearing across shards double-count |
| “Global `AVG` = average of local `AVG`s.” | Must weight via total sum divided by total count |
| “Cluster P95 = average of shard P95s.” | Needs distribution data or valid quantile sketches |
| “Summing partial `SUM`/`COUNT` is always exact.” | Requires disjoint inputs, dedup, and valid snapshots |
| “All aggregations merge from tiny states.” | Exact distinct/collect/quantiles can be huge |
| “Adding RAM fixes any `GROUP BY`.” | Skew, network, I/O, and missing targeting remain |
| “Cassandra `ORDER BY` works on any partition.” | CQL restricts sorting to primary/clustering keys |
| “DynamoDB `FilterExpression` targets `Scan`.” | Filters never replace key-condition routing |
| “DynamoDB GSIs give strong reads.” | GSI reads are eventual |
| “Redis Cluster allows any cross-slot multi-key command.” | Subject to hash-slot and command restrictions |
| “Elasticsearch `terms` top buckets are always exact.” | Shard trimming can introduce error bounds |
| “A shard timed out, yet totals remain exact.” | Missing shards distort totals |
| “Strong reads on every shard = global snapshot.” | Needs snapshot cuts or transaction semantics |
| “A 30-second cache is real-time metrics.” | Must track lag and event completeness |
| “Rollups don't need idempotency.” | Duplicate events double-count |
| “Pinning every tenant to one shard is optimal.” | Causes hot shards and imbalance |
| “Exact counts are free once items are fetched.” | Counting can be a costly second query |

## 41. Practice Exercises

### Exercise 1 — Basic Fan-Out

A `status=PAID` query hits 16 shards. Each shard returns 2,000 records of ~300 bytes each.

**Question:** Roughly how many records and raw payload bytes reach the merger without a local limit?

**Hint:** 32,000 records; ~9,600,000 bytes, excluding protocol overhead.

### Exercise 2 — K-Way Merge

Three shards sorted descending:

```text
A: 90, 70, 50
B: 95, 65, 40
C: 88, 80, 20
```

**Question:** What is the global top 5?

**Hint:** `95, 90, 88, 80, 70`. Not concatenation.

### Exercise 3 — Local Top-K on Raw Records

20 shards need global top 10 by `(createdAt DESC, uniqueId DESC)`, with each record on one shard.

**Question:** Does asking each shard for top 10 supply enough candidates for an exact global top 10 under a consistent comparator?

**Hint:** Yes. Any record outside its shard's local top 10 already has at least 10 records ahead of it on that shard.

### Exercise 4 — Local Top-K After Grouping

Product X has 50 purchases on Shard A and 50 on Shard B. Each shard has ten other products with 60 purchases local to that shard.

**Question:** Why can taking local top-10 products drop the global winner?

**Hint:** Product X is trimmed locally, yet its global total is 100 vs. 60 for the others.

### Exercise 5 — Large `OFFSET`

An API requests `offset 50,000, limit 20`.

**Question:** Why is fetching 20 records per shard insufficient for an accurate page? At most how many candidates per shard might a simple model inspect?

**Hint:** Must account for the preceding 50,000 items; in a local `top-(offset + limit)` model, up to 50,020 candidates per shard.

### Exercise 6 — Cursors and Tie-Breakers

Two orders share `createdAt`. The cursor stores only timestamp.

**Question:** What is the pagination risk?

**Hint:** Items can repeat or disappear across pages; use a unique tie-breaker and consistent comparator.

### Exercise 7 — Multi-Shard `AVG`

Shard A has 100 records, `SUM=500`. Shard B has 1 record, `SUM=100`.

**Question:** What is global `AVG`? Why not `(5 + 100) / 2`?

**Hint:** `(500 + 100) / (100 + 1) ≈ 5.94`. The shards have unequal weights/counts.

### Exercise 8 — `DISTINCT`

Shard A holds users `U1, U2, U3`; Shard B holds `U2, U3, U4`.

**Question:** What is the cluster-wide distinct count?

**Hint:** 4, not 6.

### Exercise 9 — Exact or Approximate?

A dashboard needs unique active users across 500 million events, tolerating small statistical error.

**Question:** What structure cuts network transfer, and what must be disclosed?

**Hint:** HLL / compatible sketch; disclose approximation, precision/error model, and watermark.

### Exercise 10 — P95

Shard A has 10,000 fast requests; Shard B has 10 very slow requests.

**Question:** Can you average A's P95 and B's P95 to get system-wide P95?

**Hint:** No. Requires distribution data or mergeable quantile sketches.

### Exercise 11 — MongoDB Targeting

Collection sharded by `tenantId`. Query A filters `tenantId=T01`; Query B filters only `status=PAID`.

**Question:** Which query targets fewer shards? Is an index on `status` on every shard enough to keep B from scattering?

**Hint:** A. Local indexes do not fix routing when the shard key is missing.

### Exercise 12 — MongoDB `GROUP BY`

A pipeline `$group`s by category, `$sort`s by total revenue, and `$limit 10`.

**Question:** Why can't you push `$limit 10` to each shard before the final group?

**Hint:** Contributions for a category span shards; local trimming can drop the global winner.

### Exercise 13 — Elasticsearch Pagination

A query runs `from=100000, size=20` across 30 shards.

**Question:** What issues arise, and what technique suits multi-page traversal?

**Hint:** Candidate heap/network growth, deep-pagination limits, shifting data; consider `search_after` with stable sorting and PIT as needed.

### Exercise 14 — Elasticsearch `terms` Aggregation

A top-10 `terms` aggregation reports unexpected counts when terms span shards.

**Question:** Which parameters/stats should you inspect?

**Hint:** `shard_size`, error upper bound, other doc count, ordering, bucket limits, and query version.

### Exercise 15 — Cassandra Partitions

A Cassandra table has `PK=(tenantId, day)` clustered by `createdAt`.

**Question:** For a tenant's top 20 over a whole month, can you just `ORDER BY` one partition?

**Hint:** Must query multiple daily partitions and merge, or maintain a dedicated read model.

### Exercise 16 — DynamoDB `Scan`

A 50-million-item table is queried via `Scan` with `FilterExpression` `status=PAID`, returning 20 results.

**Question:** Does the filter ensure only 20 items are read?

**Hint:** No. Filtering runs post-read per API semantics; use `Query`/GSI aligned with access patterns or a read model.

### Exercise 17 — Redis Cluster

Two sorted sets reside in different hash slots.

**Question:** Can you run arbitrary multi-key union commands across them? What trade-off do hash tags carry?

**Hint:** No. Hash tags colocate keys yet risk hotspots if overused.

### Exercise 18 — Tail Latency

20 independent shards each meet a deadline 99% of the time. A query waits for all 20.

**Question:** Approximately what is the probability all 20 finish on time?

**Hint:** `0.99^20 ≈ 81.8%` under independence.

### Exercise 19 — Missing Shards

A total-revenue report across 12 shards misses one shard's response.

**Question:** Can you return the sum of 11 shards as an exact global total?

**Hint:** No. Return an error/pending state or a clearly labeled partial result with missing scope.

### Exercise 20 — Snapshots

A report reads Shard A at 10:00 and Shard B at 10:03 during a balance transfer.

**Question:** Does each read being individually consistent guarantee a consistent total?

**Hint:** No. Requires snapshots/consistent cuts, ledgers, or proper report watermarks.

### Exercise 21 — Rollup Idempotency

An `ORDER_PAID` event is delivered twice on consumer retry, and the read model runs `SUM += amount` each time.

**Question:** What bug occurs and how do you guard against it?

**Hint:** Double-counting; requires event-ID dedup / transactional updates and reconciliation.

### Exercise 22 — Hot Tenants

Shard key is `tenantId`. The largest tenant drives 70% of requests.

**Question:** What are the pros and risks of colocating all of that tenant's orders on one shard?

**Hint:** Lists/groups within the tenant are targeted, yet create a hot shard; evaluate bucketing/dedicated owners/read models.

### Exercise 23 — `GROUP BY` After Filtering

Need revenue of `PAID` orders for the month.

**Question:** Which stages push down to shards, and which wait until after the final merge?

**Hint:** `PAID`/time matching, projection, and partial `SUM` push down; global sort by total revenue and global `limit` wait until after final aggregation.

### Exercise 24 — Designing a Pagination API

An order history endpoint returns `items`, `hasNextPage`, and `totalExact` across 64 shards.

**Question:** Which field can trigger heavy extra work? How might you redesign the response?

**Hint:** `totalExact` can force a full filtered count; use `K+1` for `hasNextPage` and approximate/async counts if business allows.

### Exercise 25 — Comparing Two Architectures

A team considers running `$group` across all shards on every request vs. maintaining a materialized revenue model from CDC.

**Question:** Compare read cost, write cost, lag, rebuilds, idempotency, and exactness requirements.

**Hint:** Materialized models cut read compute yet add pipelines, lag, and reconciliation; decide based on the metric contract.

## 42. Conclusion

**The cost of gathering, sorting, and aggregating across shards** is unavoidable in distributed NoSQL design. Sharding splits data and scales many operations, yet queries demanding **global ordering, global counts, exact distincts, percentiles, or top groups** must touch multiple shards, await slow branches, and process large intermediate state.

For **`ORDER BY + LIMIT` on raw records under a uniform comparator**, local top-K plus K-way merging works very well. For **top-K after `GROUP BY`**, exact distincts, or quantiles, different state and algorithms are required; arbitrary local truncation yields wrong answers. Deep offsets, shard skew, and inconsistent snapshots compound the challenge.

Sustainable design **minimizes contacted shards via shard keys and access patterns, tunes local indexes and projections, pushes down only provably equivalent steps, uses cursors for pagination, precomputes read models for repetitive reports, and measures real fan-out/network/merge/p99**. Finally, always state clearly whether results are **exact, approximate, stale, or partial**, and define shard-failure behavior. Performance optimizations only matter when **ordering, math, and business invariants** remain intact.
