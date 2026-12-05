# Trade-offs Between Partition Read Count and Data Volume per Partition

In Apache Cassandra, choosing the **partition key** is a data access-path design decision. A key that groups too many records into one partition can cause oversized partitions, concentrated load, and unpredictable maintenance. Conversely, splitting data into too many tiny partitions can force an API request to access dozens or hundreds of partitions, raising query, result-processing, and pagination costs.

When working with **Spring Data Cassandra** via entity mapping, repositories, `CassandraTemplate`, and CQL, the application still has to choose a partitioning strategy tailored to the queries it serves. Repositories do not automatically resolve the trade-off between **partition width** and **the number of partitions a query must read**. This lesson focuses on quantifying, selecting a model, and expressing that decision in the application API.

## 1. Two kinds of cost to balance

A **partition** is a group of rows sharing the same partition key value. Cassandra uses the partition key to distribute and locate data across the cluster; rows within the same partition are organized by clustering columns. A query knowing the complete partition key generally has a more predictable read path than one needing to fetch data across many partitions.

| Characteristic | Fewer partitions, each large | Many partitions, each small |
| --- | --- | --- |
| Locating data | A request can read fewer partitions | Must identify and access multiple partition keys |
| Load spread | Easily concentrates load on a hot partition if key is too coarse | Can spread load better when keys are split appropriately |
| Size and lifecycle | Partitions tend to grow with data retention duration | Each partition is smaller, easier to bound scope |
| Time-based queries | Can read a range by clustering key inside one partition | Must traverse buckets overlapping the time window |
| Result sorting | Clustering order works within a single partition | Application must concatenate/merge when reading multiple partitions |
| Pagination | Can use paging state of a single partition query | Cursor must represent position across multiple partitions |
| Latency | Risks large partitions, hot partitions, tombstones | Coordination overhead and multiple reads, especially at p95/p99 |

Two misconceptions to avoid:

1. **A large partition does not mean every query scans the entire partition.** With appropriate clustering columns, Cassandra can read a narrow slice of rows. Still, extremely large partitions create risks around load distribution, operations, and less selective queries.
2. **A query reading multiple partitions is not necessarily slow.** A few small partitions can work very well. The issue arises when partition counts grow without bound over time, tenants, shards, or filters.

The goal is not minimizing either metric to an extreme, but keeping **partition size, partitions touched, and actual rows read** within controllable limits for the most critical queries.

## 2. Starting from queries instead of guessing buckets

Suppose a system stores events per tenant. The API requires:

- `GET /tenants/{tenantId}/events?limit=50`: view the newest events.
- `GET /tenants/{tenantId}/events?from=...&to=...`: view events within a time window.
- `GET /tenants/{tenantId}/events?from=...&to=...&cursor=...`: page through results incrementally.

Each record has `event_id`, `tenant_id`, `occurred_at`, `event_type`, and `payload`. Assume the system retains data for 30 days; a typical tenant generates 2,000 events/day, and a high-traffic tenant generates 500,000 events/day. Temporarily use **500 bytes of logical data per row** for rough calculation, excluding metadata, indexes, replication, compaction, or actual size variations.

Estimates for the high-traffic tenant:

| Aggregation window | Average event count | Estimated logical data volume |
| --- | ---: | ---: |
| 30 days | 15,000,000 | 7.5 GB |
| 1 day | 500,000 | 250 MB |
| 1 hour | Approx. 20,833 | Approx. 10.4 MB |
| 1 hour, evenly split across 4 shards | Approx. 5,208/shard | Approx. 2.6 MB/shard |

These figures are illustrative only: real traffic often has hourly spikes, uneven payloads, and tenants much larger than average. When evaluating a partition, rely on **reasonable peak values or high percentiles** of traffic, not solely the average across all tenants.

### Initial estimation formulas

With relatively steady writes, you can estimate:

\[
\text{Logical size/partition} \approx
\frac{\text{rows/sec} \times \text{seconds/bucket} \times \text{bytes/row}}{\text{shard count}}
\]

If an API must scan an entire time window:

\[
\text{Partitions to inspect} \approx
\text{buckets intersecting window} \times \text{shards/bucket}
\]

This is a design-guidance model, **not a latency prediction formula**. Latency also depends on rows returned, replica distribution, caches, tombstones, clustering range selectivity, concurrency, and cluster resource limits. There is no single fixed partition size or fan-out count safe for every Cassandra system.

## 3. Option A: partition by tenant, no time splitting

```sql
CREATE TABLE events_by_tenant (
    tenant_id uuid,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Querying a tenant's event list:

```sql
SELECT event_id, occurred_at, event_type, payload
FROM events_by_tenant
WHERE tenant_id = ?
LIMIT 50;
```

**Pros:** the API reads a tenant's events from one partition. Clustering order supports reading newest events first and constraining time ranges.

**Cons:** the tenant's partition grows with retained rows. For the large tenant in the example, 30 days already reaches ~7.5 GB of logical data in a single partition; if retention changes or traffic grows, the partition can grow substantially larger. Many concurrent requests querying this tenant converge on the replicas holding that partition.

This design may still fit if each tenant has little data, strict retention limits, and clearly bounded queries. Do not reject it merely because it is simple; nor accept it while ignoring size and load measurements on the largest tenant.

## 4. Option B: split partitions by time interval

Add `bucket_day` to the **composite partition key**:

```sql
CREATE TABLE events_by_tenant_day (
    tenant_id uuid,
    bucket_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, bucket_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

Here, `(tenant_id, bucket_day)` identifies the partition; `(occurred_at, event_id)` identifies row position **inside the partition**. `bucket_day` is the UTC date derived from `occurred_at`, not a Cassandra-generated column.

Reading one day:

```sql
SELECT event_id, occurred_at, event_type, payload
FROM events_by_tenant_day
WHERE tenant_id = ?
  AND bucket_day = ?
  AND occurred_at >= ?
  AND occurred_at < ?
LIMIT 50;
```

For the large tenant, a daily partition holds roughly one day's data instead of all 30 days. However, a query spanning **seven days** may have to read **seven partitions**; with hourly buckets, the same window could intersect **168 partitions**. Different partitions may sit on different replicas and are not automatically stitched by Cassandra into one globally sorted timeline.

### How should an API fetching the newest records read?

For `GET /tenants/{id}/events?limit=50`, the service can:

1. Determine the current bucket in UTC.
2. Read up to the 50 newest rows in that bucket.
3. If fewer than 50 are found and still within retention, read the preceding bucket; continue until enough rows are collected or the range ends.
4. Return `nextCursor` so the client continues paging from where it stopped.

If a tenant is frequently active, most requests touch only the latest bucket. If a tenant is quiet or filters into an older window, a request might probe several empty buckets. Hence, **the number of buckets potentially intersecting the query** is the fan-out budget to plan for; the actual buckets read for a single `LIMIT 50` fetch may be fewer.

### When to switch from daily to hourly buckets?

Hourly buckets reduce maximum expected partition size while increasing partition count for historical queries. From the example:

| Design | Logical data/partition for large tenant | Partitions for a query covering full 7 days |
| --- | ---: | ---: |
| `tenant_id` only, 30-day retention | Approx. 7.5 GB | 1 |
| `tenant_id + bucket_day` | Approx. 250 MB | 7 |
| `tenant_id + bucket_hour` | Approx. 10.4 MB | 168 |

Numbers apply to one tenant under steady-load assumptions. For queries capped at the 50 newest rows, actual partitions read are often fewer than the final column; for queries truly scanning all seven days of data, the partition count in the table is what to plan for.

Shrinking a partition from 250 MB down to ~10.4 MB can be worthwhile if the workload suffers from size/hot-partition issues. However, if APIs frequently read long histories, fanning out across 168 partitions for one tenant may be too expensive. Decide based on **the count, span, and frequency of each query type**, not solely on average size.

## 5. Option C: adding shards to relieve hot partitions

Time buckets can still overload when a tenant writes or reads heavily within the current bucket. In that case, split further using a deterministic shard, e.g.:

```sql
CREATE TABLE events_by_tenant_hour_shard (
    tenant_id uuid,
    bucket_hour timestamp,
    shard smallint,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, bucket_hour, shard), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC);
```

On write, the application computes `bucket_hour` in UTC and calculates `shard = stableHash(eventId) % 4`. The hash function and shard count must be consistent across writers and managed whenever the data layout changes.

**Benefit:** each hour has four partitions instead of one. If hashing distributes relatively evenly, each partition stores about one quarter of the events and write load can spread across multiple data locations.

**Cost:** an API fetching the latest events of the current hour must read **all four shards**, because the newest event could live in any shard. Results from each shard arrive sorted by `occurred_at`, yet the service must merge them into a single stream ordered by `(occurred_at DESC, event_id ASC)`. If a request spans seven days, fan-out can climb to `168 × 4 = 672` partitions under hourly buckets with four shards.

Simple example of merging:

```text
Shard 0: 10:07 E9, 10:03 E5, ...
Shard 1: 10:06 E8, 10:02 E4, ...
Shard 2: 10:08 E10, 10:04 E6, ...
Shard 3: 10:05 E7, 10:01 E3, ...

Globally merged result:
10:08 E10, 10:07 E9, 10:06 E8, 10:05 E7, 10:04 E6, ...
```

Points to note:

- Sharding by ID spreads writes but forces time-ordered queries to read multiple shards. If an endpoint only needs exact lookup by ID, you need the algorithm and enough inputs to recompute the shard, or maintain a separate ID lookup table.
- Shard counts should not be changed casually. Increasing from 4 to 8 while keeping old data requires the application to know which period used which scheme, or perform a controlled backfill/migration.
- Avoid firing unbounded concurrent queries. Cap concurrency, cap time ranges, and enforce timeouts; the more partitions queried simultaneously, the greater the tail-latency risk.
- Small partitions do not mean cheap reads when the API still aggregates many rows. If the returned result contains massive records, network transfer and merge overhead remain high.

## 6. Looking at total cost: fan-out, read amplification, and hot partitions

There is no exact latency formula derived solely from partition size, but you can use the following perspective to ask the right questions:

```mermaid
flowchart TD
    A[API read path] --> B{Can one partition serve it?}
    B -->|Yes| C[Measure partition size, write rate, and hot keys]
    B -->|No| D[Count buckets and shards to touch]
    C --> E{Is data/load overly concentrated?}
    E -->|Yes| F[Shrink bucket or add controlled shards]
    E -->|No| G[Keep model, measure p95/p99]
    D --> H{Is fan-out within acceptable bounds?}
    H -->|Yes| I[Cap concurrency and implement proper merge/paging]
    H -->|No| J[Change read model or constrain API]
    F --> D
    I --> G
    J --> G
```

Cost dimensions to measure separately:

| Cost | Question to answer | Monitoring suggestion |
| --- | --- | --- |
| Partition size | Which keys hold the most data? | Partition size, skew across tenants |
| Partition hotness | Do queries and writes concentrate on a few keys? | Requests per key, p95/p99 latency, replica load |
| Fan-out | How many partitions must one request read? | Buckets/shards touched per API call |
| Read amplification | To return 50 rows, how many rows were actually read/scanned? | Rows returned, rows scanned, tombstones, payload size |
| Network & coordinator | Are too many small parallel requests fired? | Timeouts, queues, coordinator load, traffic |
| Result merging | Must multiple sources be sorted/deduplicated? | Service CPU/memory, items merged |

A design can have **few partitions yet high read amplification** if queries scan past many rows or tombstones. Another design can have **many partitions yet few total rows read** if each partition is selectively targeted. Therefore, never inspect just a single metric.

**`ALLOW FILTERING` is not a fan-out reduction tool.** It does not turn filtering outside key constraints into a bounded read path. For critical APIs, choose partition/clustering keys matching query patterns or build dedicated read models. Indexes must also be evaluated for the specific use case, Cassandra version, and data distribution.

## 7. Impact on Spring Data Cassandra and the API contract

### Repository for a single bucket

With entity `TenantEventByDay` mapping table `events_by_tenant_day` and composite key `TenantEventByDayKey`, you can declare a query scoped to **one partition**:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface TenantEventByDayRepository
        extends CassandraRepository<TenantEventByDay, TenantEventByDayKey> {

    @Query("""
        SELECT * FROM events_by_tenant_day
        WHERE tenant_id = ?0
          AND bucket_day = ?1
          AND occurred_at >= ?2
          AND occurred_at < ?3
        LIMIT ?4
        """)
    List<TenantEventByDay> findInBucket(
            UUID tenantId,
            LocalDate day,
            Instant fromInclusive,
            Instant toExclusive,
            int limit);
}
```

This is an example of **querying a single bucket**, not an arbitrary full-history endpoint. The entity must map partition key `(tenant_id, bucket_day)` and clustering columns `(occurred_at, event_id)`. In the application, the service determines which days intersect the requested time range and invokes the repository for each required day.

When dynamic CQL queries, `fetchSize` policies, consistency levels, or fine-grained paging state control are needed, use `CassandraTemplate` or the appropriate Cassandra Java Driver API. Regardless of which tool constructs the query, **the set of partitions actually accessed is still governed by keys and CQL**.

### Structuring a service that reads across multiple buckets

The pseudocode below outlines the daily-bucket case without sharding:

```text
function loadEvents(tenantId, from, to, limit, cursor):
    validateTenantAndTimeRange()
    validateLimitAndCursor()
    days = enumerateUtcDaysNewestFirst(from, to)
    state = restoreCursorState(cursor)
    results = []

    for day in days startingAt state.day:
        slice = readBucketWithPagingState(
            tenantId, day, from, to,
            limit - results.size, state.pagingStateForDay
        )
        append results with slice.rows

        if results.size == limit:
            return { items: results,
                     nextCursor: encode(day, slice.nextState, filters) }

        state = moveToPreviousDay()

    return { items: results, nextCursor: null }
```

This is a **conceptual algorithm**: handling `pagingState`, page boundaries, empty buckets, and the final row position must be carefully implemented and tested. Rows must neither be skipped nor duplicated when a page ends exactly on a bucket boundary. If queries use shards and require global merging, the cursor may need to store **each shard's position**, alongside the last sort key and current bucket info.

In Spring Data Cassandra, `Slice` and paging-state support assist with paginating Cassandra-returned data. However, the paging state of **one query** does not automatically solve composite pagination across multiple partitions or independent queries. The service must own merge rules and the API-level cursor.

### API contract must reflect fan-out limits

Example:

```http
GET /tenants/{tenantId}/events?from=2026-11-18T00:00:00Z&to=2026-11-25T00:00:00Z&limit=50&cursor=...
```

A practical contract should define:

- `tenantId` required to target the set of partitions to read.
- `from`, `to` using a half-open interval `[from, to)` with a capped time-range duration. Clearly specify UTC timezone for bucket derivation.
- `limit` with default and maximum values. This limit caps **returned items**, without replacing fan-out caps or query budgets.
- `cursor` as an opaque value bound to tenant, time range, filters, and bucket-layout version. Do not treat cursor as an `OFFSET` page number and do not expose raw driver paging state arbitrarily.
- `sort` supporting only executable orders, e.g., newest first by `(occurred_at, event_id)`. With shards, the backend must merge in the right order.
- The API may reject overly broad queries or offload to an asynchronous export job when cost exceeds interactive budgets.

If new events are written, modified, or deleted while paging across multiple pages, results can shift; queries spanning multiple buckets **do not implicitly create a snapshot**. If a consistent boundary is required, define and implement a cutoff timestamp rule alongside an appropriate last-key continuation mechanism.

## 8. Multi-partition queries: sequential or parallel?

Consider querying a seven-day window using daily buckets:

**Sequential reads from newest to oldest:** fits `limit=50` when new data arrives frequently. The service stops once enough results are gathered, potentially touching only one or two days. The risk is probing multiple empty buckets sequentially for low-activity tenants.

**Bounded parallel reads:** fits when results from multiple partitions definitely need comparison, especially with sharding. The trade-off is extra concurrency load, result buffering, and merging; never fire hundreds of unbounded parallel queries.

**Multi-partition reads with `IN`:** some CQL queries allow selecting multiple partition keys via `IN`, yet that does not eliminate multi-partition access costs. Consider syntax limits, execution plans, key count, and latency; when controlling fan-out, explicitly managed individual queries are often easier to observe and cap.

If the product needs broad searches across thousands of tenants or multi-month aggregations, multiplying buckets or shards is not a complete solution. You may need another read model for reporting queries, an aggregation pipeline, or a dedicated analytics/search engine. Single-tenant operational read paths should be optimized separately from cross-tenant analytical queries.

## 9. TTL, tombstones, and consistency change the problem

**TTL and retention:** splitting into daily/hourly buckets helps organize data ranges by time, yet does not delete old data automatically. With TTL or `DELETE`, Cassandra can create tombstones; queries scanning past many expired entries can slow down even if the partition is not huge. Evaluate TTL, compaction strategy, expiration timing, and query patterns; do not assume small buckets eliminate tombstone issues.

**Consistency level:** each query has its own configured read consistency level. Reading seven partitions is not an atomic cross-partition snapshot operation. Between reads, new events may appear or data may change. This affects pagination and result repeatability.

**Changing bucket width:** if switching from daily to hourly, old rows must still be readable from daily buckets or migrated/backfilled. The system cannot infer new keys from old data without a compatibility plan. Typically you must record a layout version, dual-read during transition, verify data, and retire the old read path after completion.

**Time-based routing:** for late-arriving events, deciding buckets from `occurred_at` versus ingestion time is part of the read/write contract. If bucketing by `occurred_at`, a late event can write into a historical bucket. That case must be accounted for in load estimates, TTLs, and API correctness.

## 10. Design selection framework

Before locking down a partition key, fill out a table for **each primary query**:

| Question | What to record |
| --- | --- |
| What does the API look up by? | Tenant, time range, ID, status, or key combination |
| How far back does the API normally read? | 50 most recent events, one day, seven days, or long history |
| Are there unusually large tenants/hot keys? | Rows/day and requests/second of the high-load tier |
| How long is retention? | Concurrent live buckets and growth trends |
| Expected partition size? | Row count × row size, with growth margin |
| Maximum acceptable fan-out? | Partitions/request, concurrent queries, timeout |
| Is global ordering required? | Need to merge multiple buckets/shards or build another read model |
| Any pagination/consistency requirements? | Cursor, tolerance for data changes between pages |
| How is success measured? | p95/p99 latency, throughput, errors, replica load, and operational cost |

Guiding rules:

1. **Start with a partition key serving the most common query.** If the key risks unbounded growth, add a bucket predictable from API parameters.
2. **Choose a bucket narrow enough to bound local data and load, yet wide enough that common queries do not touch too many partitions.** Test against the largest tenant and typical time windows.
3. **Add shards only with evidence of hot partitions or load skew.** Sharding increases fan-out and sorting/pagination complexity.
4. **Define query budgets at the API layer.** Cap time ranges, record counts, concurrency, and total partitions/request; provide alternatives for overly broad queries.
5. **Measure with representative data and traffic.** Test normal cases, large tenants, peak windows, expired data, and concurrent requests. Then tune buckets/shards based on observed data.

### Scenario exercise

A tenant averages 120,000 events/day, yet every evening has a peak hour accounting for 60% of traffic. Average payload is 900 bytes; the system retains 14 days. The most common API fetches the 30 newest events, while a reporting API must scan three full days of data.

Answer for yourself:

1. If choosing daily buckets, estimate the logical size of an average daily partition. How will the peak hour affect hot-partition behavior even if total daily volume is modest?
2. If choosing hourly buckets, at most how many partitions must the three-day reporting query inspect for one tenant? What if there are four shards/hour?
3. Does the 30-newest-events endpoint need to scan all 72 hourly buckets in every case? When would it have to probe many buckets?
4. Which metrics must be observed before deciding to add shards? How does adding shards change the cursor algorithm?
5. If the reporting requirement expands from three days to six months, should it reuse the same read path serving the recent-events page?

## Conclusion

In **Spring Data Cassandra** query-driven design, an overly wide partition creates hotspots and operational risks; splitting too finely forces the API to query and merge results across many partitions. Time bucketing and sharding are two tools for trading **per-partition size and load** against **fan-out and query-layer complexity**. Sensible decisions start from real read patterns, metrics from high-load tiers, retention, pagination needs, and p95/p99 targets — and are then expressed clearly in CQL, repositories/`CassandraTemplate`, and the API contract.
