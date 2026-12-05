# Reading Multiple Time Buckets and Merging Bounded Results in Spring Data Cassandra

**Time-series** data such as sensor measurements, application logs, device states, payment events, or telemetry is continuously written and frequently queried with requests like: **“Get the 50 latest records in the last 7 days”**. With Apache Cassandra, a common table design splits data into **time buckets** (by day, hour, or fixed intervals) so a single partition does not grow unbounded. That improves distribution and data management, yet introduces a new problem: when a time range spans multiple buckets or a bucket has multiple shards, **each bucket/shard is a partition with its own local ordering, and Cassandra does not automatically return a globally sorted list across all partitions**.

Therefore, the application must plan which partitions to read, bound **the number of groups**, **concurrent requests**, and **rows read per group**, and then **merge** those sorted result streams to obtain an exact top-K. Done wrong, the API can omit newer rows, produce unstable ordering, flood the cluster with hundreds of requests, or apply an invalid paging token across multiple queries.

This lesson belongs to the **Time-Series Data** chapter of the `SPRING_DATA_CASSANDRA` module. It is framed around accessing Apache Cassandra with Spring Data Cassandra, entity mapping, repositories, `CassandraTemplate`, CQL, and the Java Driver. The emphasis is on **query-driven data modeling**, partition/clustering keys, bounded fan-out, k-way merging, paging, consistency, TTL, and distributed-system performance.

> **Principle:** **Correct results first, bounded resources second—both are mandatory.** Never skip partitions just to keep latency low while still advertising the response as the “50 latest events”. If all required partitions cannot be inspected within budget, narrow the request, return a meaningful error, or return a clearly flagged **partial** status rather than silently corrupting top-K.

## 1. Distinguishing Buckets, Partitions, Shards, and Pages

| Concept | Example | Meaning |
|---|---|---|
| **Time bucket** | `2026-11-25` in UTC | Groups data by a fixed time interval |
| **Partition key** | `(tenant_id, sensor_id, bucket_day, shard_id)` | Determines the logical placement and replicas of one partition |
| **Clustering key** | `(measured_at, event_seq)` | Identifies rows and orders them **within a partition** |
| **Shard** | `0..3` | Splits one bucket's load across multiple partitions when needed |
| **Result set/page** | 32 rows from a query | Portion of data fetched by the driver; not a time bucket |
| **Global Top-K** | 50 latest events across all groups | Merged result under a common ordering |
| **Bounded fan-out** | Max 16 groups, max 4 in-flight requests | API resource-limiting policy |
| **Paging state** | Token for a specific SELECT | Continuation point **for that query**, not shareable across partitions |

A **daily bucket** may correspond to one partition if unsharded and scoped to one sensor. However, if each day for a sensor has 4 shards, **one daily bucket consists of 4 partitions**; reading 7 days requires up to 28 partitions for that sensor.

**A network page (driver page) is not a bucket.** Each partition may be read over multiple network pages. When merging multiple partitions, the application must track both **rows already read but not yet emitted** and **each query's individual paging state**.

## 2. When Do You Need to Read Across Multiple Time Buckets?

Three common scenarios:

1. **One sensor, multiple days, no shards:** find the 20 most recent points in 7 days. If buckets are assigned accurately from timestamps, you can read the newest day first and walk backward to older days until 20 points are collected; complex heap merging is not strictly necessary.
2. **Multiple sensors in the same window:** each sensor has its own partitions and timeline. To produce a single timestamp-ordered timeline, you must **merge multiple sorted streams**.
3. **One sensor, multiple shards per bucket:** events from the same day reside in different shard partitions. Concatenating shard 0 followed by shard 1 cannot guarantee chronological top-K; a **k-way merge** is required.

An even harder scenario is fetching top-K across hundreds of tenants/sensors/months. When the partition count to read grows too high, optimizing a Java loop is no longer the answer: you must **narrow the query scope, build a query-aligned projection/aggregate, or offload to an appropriate search/analytics engine**.

## 3. Sample Schema: UTC Daily Buckets and Finite Shards

Assume each measurement has an event timestamp `measured_at` and a sequence number `event_seq` to distinguish multiple measurements in the same millisecond. A timeline read table:

```sql
CREATE TABLE sensor_measurements_by_day_shard (
    tenant_id uuid,
    sensor_id uuid,
    bucket_day date,
    shard_id int,
    measured_at timestamp,
    event_seq bigint,
    value_milli int,
    quality text,
    PRIMARY KEY (
        (tenant_id, sensor_id, bucket_day, shard_id),
        measured_at, event_seq
    )
) WITH CLUSTERING ORDER BY (
    measured_at DESC,
    event_seq DESC
);
```

Here:

- The **composite partition key** consists of `tenant_id`, `sensor_id`, `bucket_day`, and `shard_id`: all **four** values must be supplied to query a specific partition.
- `measured_at` is the first clustering column, and `event_seq` is the second. During normal reads, newer rows appear first; for equal timestamps, higher `event_seq` appears first.
- `value_milli` stores the measurement as a scaled integer to avoid floating-point rounding in this example; `quality` is metadata, not a clustering key.
- `bucket_day` must be computed **consistently from `measured_at` in UTC**, not from “the day the request arrived”. A late event still belongs to the event's own day.
- `shard_id` is selected by a deterministic rule or documented business routing; to read a full day, you must know **all shards that may hold data**.

CQL to read one partition:

```sql
SELECT measured_at, event_seq, value_milli, quality
FROM sensor_measurements_by_day_shard
WHERE tenant_id = ?
  AND sensor_id = ?
  AND bucket_day = ?
  AND shard_id = ?
  AND measured_at >= ?
  AND measured_at < ?
LIMIT ?;
```

The `measured_at` predicate is a **range on the first clustering column**, after fixing the full partition key. This matches Cassandra's storage engine without `ALLOW FILTERING`.

**The table does not sort across multiple partitions automatically.** CQL `ORDER BY measured_at DESC` only orders within the server-supported clustering order; never treat it as a global `ORDER BY` across sensors, days, and shards.

## 4. Bucketing: Enforcing Clock and Time-Boundary Consistency

Choose **UTC** as the timezone for determining `bucket_day`:

```java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

static LocalDate utcBucket(Instant measuredAt) {
    return measuredAt.atZone(ZoneOffset.UTC).toLocalDate();
}
```

With a **half-open** range query `[fromInclusive, toExclusive)`:

- Include rows with `measured_at >= fromInclusive`.
- Exclude rows with `measured_at >= toExclusive`.
- An event landing on the exact end boundary of the previous day belongs to the **new day bucket**, avoiding double counting.
- If the API accepts a user's local date, convert it to `Instant` using an **explicitly specified timezone** before planning UTC buckets; never rely on the server's default timezone.

Example:

```text
from = 2026-11-23T16:00:00Z
to   = 2026-11-26T00:00:00Z       (exclusive)

UTC buckets to inspect:
  2026-11-23, 2026-11-24, 2026-11-25

No 2026-11-26 bucket because 'to' is the start of Nov 26
and the 'to' bound is exclusive.
```

Standard CQL `timestamp` columns hold millisecond precision. If an API request includes nanoseconds, **normalize/validate precision** before binding or comparing. A safe rule in this example is requiring `from` and `to` to align on millisecond boundaries; avoid silent rounding that causes boundary rows to slip in or out.

**Do not use local time and assume “24 hours = one calendar day”** when computing buckets across daylight saving time (DST) transitions. Separate resolving a `LocalDate` in the business timezone from computing `Instant` boundaries; with UTC buckets, day boundaries are always unambiguous.

## 5. Planning Partition Count Before Querying

If:

- `D` = number of daily buckets in the range;
- `S` = number of authenticated and authorized sensors;
- `H` = number of shards to read per sensor-day;

then the maximum expected partition count is:

```text
M = D × S × H
```

Examples:

| Range | Sensors | Shards per Day | Partitions to Read |
|---|---:|---:|---:|
| 2 days | 1 | 1 | 2 |
| 7 days | 2 | 2 | 28 |
| 14 days | 10 | 4 | 560 |
| 30 days | 50 | 4 | 6,000 |

Even with `LIMIT 20` on every SELECT, the 6,000-partition case fires a huge number of requests. **Never turn every “7-day” request into an unbounded fan-out**.

Example API policy:

```text
MAX_GROUPS       = 32 partitions / request
MAX_OUTPUT_ROWS  = 100
MAX_IN_FLIGHT    = 4 Cassandra requests
MAX_PAGE_SIZE    = 32 rows / request page
MAX_PAGES_GROUP  = 16
REQUEST_DEADLINE = per endpoint SLO
```

These thresholds are **illustrative only**, not universal recommendations. Choose them based on RF/CL, row sizes, p95/p99, disk type, cluster topology, and ingest rates.

When `M > MAX_GROUPS`, the right action is to **reject/narrow the query** or use a timeline-specific index/projection; never drop day/sensor groups silently and return results pretending the entire requested range was read.

## 6. When Is Sequential Daily Bucket Traversal Sufficient?

If there is **one sensor**, **no sharding**, rows are placed in buckets **strictly by `measured_at` UTC**, and each bucket is read **DESC** by `measured_at, event_seq`, then every event on a newer day is guaranteed not to be older than events from the previous day.

```text
Bucket Nov 25 (DESC): 09:05, 08:40, 08:00
Bucket Nov 24 (DESC): 23:59, 19:20
Bucket Nov 23 (DESC): 22:00, 12:10

Valid DESC timeline:
  Nov 25 → Nov 24 → Nov 23
```

Simple algorithm:

1. Enumerate days from newest to oldest.
2. Within each day, read the exact partition and valid rows in DESC order.
3. Emit up to K rows, stepping into an older day only when fewer than K rows have been collected.
4. Stop once K rows are gathered or the range is exhausted; still enforce day/page/deadline caps.

Its strength is **early termination**: if Nov 25 already holds 50 rows, Nov 24 and Nov 23 never need to be queried. However, correctness holds only when **buckets follow the exact timestamp used for sorting**; if buckets use ingest time while sorting uses event time, a late event can land in a newer bucket with an older timestamp, breaking day-chaining assumptions.

**Multiple sensors or multiple shards on the same day must be merged**, never concatenated sensor by sensor or shard by shard.

## 7. Why Concatenating Groups Produces a Broken Timeline

Suppose two shards exist on the same day:

```text
Shard 0 (already DESC):
  10:05 seq=8
  10:01 seq=7

Shard 1 (already DESC):
  10:05 seq=9
  10:03 seq=5
```

Appending `shard0 + shard1` yields:

```text
10:05 (shard0)
10:01 (shard0)
10:05 (shard1)  <-- jumps backward in time!
10:03 (shard1)
```

For a consistent total order, a global comparator is needed. In the example below, we choose:

```text
1. measured_at DESC
2. sensor_id (canonical UUID string) ASC on timestamp ties
3. shard_id ASC
4. bucket_day DESC (secondary tie-break, usually implied by time)
5. event_seq DESC
```

This comparator is **an application contract**, not a CQL `ORDER BY` executed across partitions. It must **align with intra-partition ordering**: for a fixed sensor/day/shard, the other fields are constant, leaving `measured_at DESC, event_seq DESC` which matches the clustering order.

When two rows share the exact full primary key, Cassandra treats them as **the same row** and writes act as upserts. If two same-timestamp events must remain separate rows, `event_seq` or another clustering identifier must distinguish them. If sequences can collide, fix the key model before writing merge logic.

## 8. K-Way Merge with `PriorityQueue`

With `M` streams where **each stream is already sorted**, a k-way merge puts the **first row of each stream** into a priority heap:

```mermaid
flowchart TD
    A["M partitions with DESC rows"] --> B["Take head of each partition"]
    B --> C["PriorityQueue: newest head on top"]
    C --> D["Pop 1 row and emit"]
    D --> E{"Reached K rows?"}
    E -->|Yes| F["Return top-K"]
    E -->|No| G["Push next row from same partition"]
    G --> C
```

On every pop:

1. The row at the top of the heap is the newest among **all current heads**.
2. Because each stream is sorted DESC, no row deeper in any stream can be newer than that stream's head.
3. After popping from stream X, push only **the next head of X** into the heap.
4. Stop after K pops or when the heap is empty.

Keeping at most one head per stream bounds the heap to `O(M)` elements; merging K results takes about `O((M+K) log M)` heap operations, aside from network fetch costs. A simpler variant that preloads up to K rows from each partition uses `O(M×K)` temporary memory, which remains **bounded** when M and K are strictly validated.

## 9. Why Reading at Most K Rows per Partition Suffices for Top-K

A straightforward optimization: each partition only needs to return at most its **K latest rows within the query range**, then merge all of them and take the first K.

**Proof:** suppose a row `r` sits at position `K+1` inside a partition sorted by the same global comparator. At least **K other rows from that same partition** already precede `r`. Since those rows also precede `r` in the global order, `r` **cannot** belong to the global top-K. Hence, no partition ever needs to yield more than K rows to compute top-K.

Conditions for this argument to hold:

- Every relevant partition is enumerated **completely**.
- Each partition's ordering agrees with the global comparator.
- Time/filter predicates are identical and accurate across every query.
- Failed queries are never silently skipped.
- The dataset does not mutate substantially mid-read **if** the application expects snapshot-like results; Cassandra does not provide cross-partition snapshot isolation by default.

**Caveat:** K per partition bounds **live rows returned**, not physical I/O. Cassandra may still traverse tombstones/SSTables to find those live rows, so monitor tombstones and partition sizes.

## 10. `LIMIT` Is Neither Page Size Nor a Global `LIMIT`

| Property | Scope | Accurate Conclusion |
|---|---|---|
| `LIMIT 50` in a single-partition SELECT | Result of **that partition's query** | Not a global 50 across 10 partitions |
| `PER PARTITION LIMIT` | Caps rows per partition within a query if syntax is valid | Does not globally sort |
| Driver `setPageSize(32)` | Target size **per network page** (a hint) | Not the total rows returned |
| `AsyncResultSet.currentPage()` | Only rows in the current page response | May not hold all `LIMIT` rows yet |
| `AsyncResultSet.fetchNextPage()` | Requests the next page of **that query** | Does not advance another query |
| Service output `topK=50` | Merged list from all groups | Valid only if every required group was processed |

For instance, `LIMIT 50` with `setPageSize(20)` can take multiple pages to retrieve up to 50 rows from **one partition**. Cassandra may return fewer rows than the page-size hint on a page, so code must never assume “LIMIT equals page size means only one page”.

**Never run `SELECT ... WHERE bucket_day IN (...) ORDER BY measured_at DESC LIMIT 50` expecting the server to return global top-50 across partitions.** With composite partition keys and multiple sensors/shards, CQL restrictions and cross-partition ordering do not provide that contract. Putting `IN` on part of a key does not replace fan-out/merge planning.

## 11. Java Models and Shared Comparator for Practice

Code snippets use **Java 17+** and Apache Cassandra Java Driver **4.x**, package `com.datastax.oss.driver.api.core.*`. Each partition is assumed to hold events sharing tenant/sensor/day/shard.

```java
import java.time.Instant;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.UUID;

public record Group(
    UUID tenantId,
    UUID sensorId,
    LocalDate day,
    int shard
) {}

public record Reading(
    UUID tenantId,
    UUID sensorId,
    LocalDate day,
    int shard,
    Instant measuredAt,
    long eventSeq,
    int valueMilli
) {}

public final class ReadingOrder {
    private ReadingOrder() {}

    public static final Comparator<Reading> NEWEST_FIRST =
        Comparator.<Reading, Instant>comparing(
                Reading::measuredAt, Comparator.reverseOrder()
            )
            .thenComparing(r -> r.tenantId().toString())
            .thenComparing(r -> r.sensorId().toString())
            .thenComparingInt(Reading::shard)
            .thenComparing(Reading::day, Comparator.reverseOrder())
            .thenComparing((a, b) ->
                Long.compare(b.eventSeq(), a.eventSeq()));
}
```

Each `public` record/class should reside in its own Java file in a real project. The comparator can choose different tie-breaking rules, provided it is:

- **Consistent across API calls**.
- Uniform across data sources and pagination calls.
- Aligned **within each stream** with the clustering order returned by Cassandra.
- Independent of query completion order or `HashMap` iteration order.
- Unambiguously identifying rows so **deduplication** is possible if events appear across multiple projections.

**Never use sub-millisecond Java `Instant` nanoseconds not preserved by CQL `timestamp` to distinguish same-millisecond events**; `eventSeq` serves as the data tie-breaker.

## 12. Reading One Partition Asynchronously with Row and Page Caps

The first building block of “load up to K per group, then merge” is a method fetching **at most K live rows** from a known partition. It must actively fetch subsequent pages if the server returns partial pages.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class BoundedTimeSeriesDao {
    private static final int MAX_K = 100;
    private static final int MAX_GROUPS = 32;
    private static final int MAX_CONCURRENCY = 4;
    private static final int MAX_PAGES_PER_GROUP = 16;

    private final CqlSession session;
    private final PreparedStatement select;

    public BoundedTimeSeriesDao(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
            "SELECT measured_at, event_seq, value_milli " +
            "FROM sensor_measurements_by_day_shard " +
            "WHERE tenant_id = ? AND sensor_id = ? " +
            "AND bucket_day = ? AND shard_id = ? " +
            "AND measured_at >= ? AND measured_at < ? " +
            "LIMIT ?"
        );
    }

    private CompletionStage<List<Reading>> fetchGroup(
            Group group, Instant from, Instant to, int k) {

        BoundStatement statement = select.bind(
                group.tenantId(), group.sensorId(),
                group.day(), group.shard(),
                from, to, k)
            .setPageSize(Math.min(k, 32))
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setTimeout(Duration.ofSeconds(3));

        return session.executeAsync(statement)
            .thenCompose(first ->
                consumePage(first, group, new ArrayList<>(), k, 1));
    }

    private CompletionStage<List<Reading>> consumePage(
            AsyncResultSet page,
            Group group,
            List<Reading> rows,
            int k,
            int pagesRead) {

        for (Row row : page.currentPage()) {
            if (rows.size() >= k) {
                return CompletableFuture.completedFuture(
                    List.copyOf(rows));
            }

            rows.add(new Reading(
                group.tenantId(),
                group.sensorId(),
                group.day(),
                group.shard(),
                row.getInstant("measured_at"),
                row.getLong("event_seq"),
                row.getInt("value_milli")
            ));
        }

        if (rows.size() >= k || !page.hasMorePages()) {
            return CompletableFuture.completedFuture(
                List.copyOf(rows));
        }

        if (pagesRead >= MAX_PAGES_PER_GROUP) {
            return CompletableFuture.failedFuture(
                new IllegalStateException(
                    "Page budget exceeded: " + group));
        }

        return page.fetchNextPage()
            .thenCompose(next ->
                consumePage(next, group, rows, k, pagesRead + 1));
    }

    // loadWaves(), mergeTopK(), and newest() follow in subsequent sections.
}
```

This example class is **not yet complete** because subsequent methods are added in Sections 13–14; when copying snippets, **combine them into the same class**. Imports for subsequent methods are noted alongside them.

**Why enforce `MAX_PAGES_PER_GROUP`?** `pageSize` is only a hint; heavy tombstones or small pages can trigger many round-trips. Exceeding the budget returns an **explicit failure** rather than returning an incomplete list claiming success. Production code also needs an overall deadline and per-page metrics.

**Never call `join()` inside an I/O callback to wait for the next page.** `thenCompose` chains asynchronous requests without blocking threads. Rows are mapped as each page arrives; if mapping is CPU-heavy, offload to a bounded executor.

## 13. Limiting Concurrent Requests Using Asynchronous Waves

An easy-to-read approach splits `M` partitions into **waves**, each firing at most `C` independent queries. Only after the entire wave completes does the next wave start. This provides **bounded concurrency**, though it does not maximize throughput since each wave waits on its slowest query.

Add this method to `BoundedTimeSeriesDao`:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

private CompletionStage<List<List<Reading>>> loadWaves(
        List<Group> groups,
        Instant from,
        Instant to,
        int k,
        int maxConcurrent,
        int nextIndex,
        List<List<Reading>> loaded) {

    if (nextIndex >= groups.size()) {
        return CompletableFuture.completedFuture(
            List.copyOf(loaded));
    }

    int end = Math.min(
        nextIndex + maxConcurrent, groups.size());

    List<CompletableFuture<List<Reading>>> wave =
        new ArrayList<>();

    for (int i = nextIndex; i < end; i++) {
        wave.add(
            fetchGroup(groups.get(i), from, to, k)
                .toCompletableFuture());
    }

    CompletableFuture<?>[] futures =
        wave.toArray(new CompletableFuture<?>[0]);

    return CompletableFuture.allOf(futures)
        .thenCompose(ignored -> {
            // allOf completed normally: getNow does NOT block.
            for (CompletableFuture<List<Reading>> future : wave) {
                loaded.add(future.getNow(null));
            }
            return loadWaves(
                groups, from, to, k,
                maxConcurrent, end, loaded);
        });
}
```

Key properties:

- At most `maxConcurrent` `executeAsync` queries are dispatched per wave.
- If any query completes exceptionally, `allOf` fails; the merge step **does not run**, preventing a failed partition from being treated silently as empty.
- `future.getNow(null)` runs **after `allOf` succeeds**; it never blocks Driver I/O threads. No `join()`/`get()` blocks on I/O inside callbacks.
- The `List<Reading>` streams sit in `loaded` for merging; with `M<=32` and `K<=100`, buffered rows stay capped around **3,200**, excluding internal page/driver buffers.
- Because the wave appends to `loaded` only after all futures in that wave finish, concurrent mutation from multiple query callbacks cannot happen.

**Limitation:** wave execution pays the tail latency of the slowest query in each wave. When higher throughput is needed, build a “sliding window” scheduler dispatching a new query as soon as one finishes, using a `Semaphore`/work queue or Reactor `flatMap(..., concurrency)`. Never trade simplicity for unbounded queues or heavy callbacks on driver threads.

## 14. Merging Sorted Lists with a Heap

After fetching up to K rows from each group, we hold `List<List<Reading>>`, each **already sorted by Cassandra in clustering order**. Use a `PriorityQueue` to merge:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.PriorityQueue;

private record Cursor(
    int streamIndex,
    int rowIndex,
    Reading row
) {}

static List<Reading> mergeTopK(
        List<List<Reading>> streams,
        int k) {

    PriorityQueue<Cursor> heap = new PriorityQueue<>(
        (a, b) -> ReadingOrder.NEWEST_FIRST.compare(
            a.row(), b.row()));

    for (int i = 0; i < streams.size(); i++) {
        List<Reading> stream = streams.get(i);
        if (!stream.isEmpty()) {
            heap.add(new Cursor(0 + i, 0, stream.get(0)));
        }
    }

    List<Reading> result = new ArrayList<>(k);

    while (!heap.isEmpty() && result.size() < k) {
        Cursor head = heap.remove();
        result.add(head.row());

        int nextRow = head.rowIndex() + 1;
        List<Reading> source =
            streams.get(head.streamIndex());

        if (nextRow < source.size()) {
            heap.add(new Cursor(
                head.streamIndex(),
                nextRow,
                source.get(nextRow)));
        }
    }

    return List.copyOf(result);
}
```

Place `mergeTopK` inside `BoundedTimeSeriesDao` or a utility class depending on project structure. The method never touches Cassandra; it is a **pure function** over sorted inputs and trivial to unit test.

**Complexity:** given M lists holding at most M×K rows total, heap initialization takes O(M log M), followed by up to K pop/push rounds at O(log M) each. The heap itself takes O(M) memory and output O(K). Total memory for this **prefetch-then-merge strategy** remains O(M×K) because row lists are retained; this is acceptable **only when M and K are strictly bounded**.

**Important:** `PriorityQueue` does not deduplicate automatically. If the same business event can be written across multiple projections and read twice across streams, use a global event ID and deduplicate **before counting K items**, potentially fetching extra rows to reach K unique records. Never fetch `K` rows, deduplicate afterward, and return short results while valid source data still exists.

## 15. DAO Entry Point: Validate, Load, and Merge

Public DAO method:

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CompletionStage;

public CompletionStage<List<Reading>> newest(
        List<Group> groups,
        Instant fromInclusive,
        Instant toExclusive,
        int k,
        int maxConcurrent) {

    if (groups == null || groups.isEmpty()
            || groups.size() > MAX_GROUPS
            || fromInclusive == null
            || toExclusive == null
            || !fromInclusive.isBefore(toExclusive)
            || k < 1 || k > MAX_K
            || maxConcurrent < 1
            || maxConcurrent > MAX_CONCURRENCY) {
        throw new IllegalArgumentException(
            "Invalid time range, group count or query budget");
    }

    return loadWaves(
        List.copyOf(groups),
        fromInclusive,
        toExclusive,
        k,
        maxConcurrent,
        0,
        new ArrayList<>()
    ).thenApply(streams -> mergeTopK(streams, k));
}
```

This is an **internal API** accepting only `groups` built by a **server-side planner** from an authenticated tenant and authorized sensors. Never pass an arbitrary partition list straight from a JSON request into this method assuming `MAX_GROUPS` prevents cross-tenant access.

Additional checks at the service boundary:

1. Every `Group` shares the single authenticated `tenantId`.
2. Every `sensorId` belongs to the tenant/role and authorized sensor set.
3. Each `day` falls inside buckets derived from `[from, to)`; each `shard` belongs to the active schema/version's shard set.
4. No duplicate `Group` entries exist, otherwise rows appear twice in the merge.
5. `from`/`to` align with CQL `timestamp` precision and stay within retention.
6. Reject requests whose planned partition count exceeds budget; never truncate the list silently.
7. Enforce an overall request deadline; on expiration, return an error or explicit partial response.
8. In production, manage `CqlSession` lifecycle via Spring Boot and verify via tests that every query binds the full partition key.

**Top-K correctness depends on the planner.** `BoundedTimeSeriesDao` merges whatever groups it **is given**, so if the planner omits a group containing newer data, the result is wrong for the requested user scope.

## 16. Planner: Turning Time Range, Sensors, and Shards into `Group`s

The service layer must never assemble `Group`s from unchecked inputs. Input contract:

```text
actor/tenant from authentication
authorizedSensorIds: sensors the user is permitted to read
fromInclusive: Instant
toExclusive: Instant
k: desired row count
shardLayout: shard set per schema version
```

Planner pseudocode:

```java
// PSEUDOCODE; assumes shardLayout is validated.
validateAuthenticatedTenant(tenantId);
validateSensorPermissions(tenantId, selectedSensors);
validateInstantBounds(from, to);       // from < to; millisecond aligned
validateRetentionWindow(from, to);

LocalDate firstDay =
    from.atZone(ZoneOffset.UTC).toLocalDate();

LocalDate lastDay =
    to.minusNanos(1).atZone(ZoneOffset.UTC).toLocalDate();

long dayCount =
    ChronoUnit.DAYS.between(firstDay, lastDay) + 1L;

long plannedGroups = Math.multiplyExact(
    Math.multiplyExact(dayCount, selectedSensors.size()),
    shardLayout.activeShardCount());

if (plannedGroups > MAX_GROUPS) {
    throw new QueryScopeTooBroadException();
}

List<Group> groups = new ArrayList<>();

for (LocalDate day = firstDay;
        !day.isAfter(lastDay);
        day = day.plusDays(1)) {

    for (UUID sensor : selectedSensors) {
        for (int shard : shardLayout.shardsFor(day, sensor)) {
            groups.add(new Group(
                tenantId, sensor, day, shard));
        }
    }
}

return dao.newest(groups, from, to, k, 4);
```

**Note:** `activeShardCount()` in pseudocode assumes constant shard counts; if historical layouts vary by day/sensor, **sum exact `shardsFor(day, sensor)` counts** rather than multiplying by a fixed number and miscalculating. Guard against `to.minusNanos(1)` on extreme `Instant` bounds; production code should validate bounds before date math. `Math.multiplyExact` catches integer overflow instead of silently bypassing the budget.

In particular, **never let clients specify arbitrary `tenant_id` or `shard_id` values to read someone else's partitions**. Tenant ID and schema layout must come from server-side authority.

## 17. Two Advanced Algorithms: Sequential Daily Reads and Lazy K-Way Merge

The Java code above **reads up to K rows from all M groups**. For small M, this is simple and guarantees exact top-K. For larger datasets, more selective reading saves work.

### 17.1. Walking Newest Day to Oldest Day (Early Stop)

When bucket days derive strictly from `measured_at`:

- Fetch all shards/sensors for the **newest day**.
- Merge top-K within that day.
- Once K rows are reached, stop: older days cannot hold newer timestamps.
- If fewer than K rows exist, proceed to the previous day and merge further.
- Enforce caps on days, partitions/day, concurrent requests, and overall deadline.

**Never** stop as soon as one sensor on the newest day hits K rows while other sensors/shards **on the same day remain unread**: an unread group could hold K rows newer than everything seen so far.

### 17.2. Lazy K-Way Merge (One Head per Stream)

When all M groups can hold records in the same window, an advanced strategy is:

1. Fetch one small page per group and push each group's head onto the heap.
2. Pop the newest head and emit it.
3. When a group's local page buffer empties, fetch the next page **for that group only**, then continue merging.
4. Never emit the next element while any active group that might contain **newer** data has not yet loaded its head due to slow I/O.
5. Stop after K rows or when all groups exhaust; retain per-group cursors/paging states if global pagination is required.

In favorable cases, this lowers rows read toward `O(M+K)` instead of `M×K`. However, it demands careful handling of **buffers, tokens, in-flight caps, and per-group errors**. Memory for holding one small page per group is roughly `O(M×pageSize + K)`.

**Invariant:** to pop the next row in global order, you must hold a **valid head from every non-exhausted stream**. If a group fails to load its head due to a timeout, never treat it as an empty stream.

## 18. Global Pagination Is Harder Than Single-Partition Pagination

The Cassandra Driver gives a **paging state for one SELECT**, such as one query to `(tenant, sensor, day, shard)`. After merging multiple queries, there is no single “Cassandra paging token” that represents the global position automatically.

Suppose shard A fetched a 32-row page and emitted only 3 rows, while shard B fetched 32 rows and emitted none. Saving only the `pagingState` of A and B while discarding unconsumed rows causes subsequent pages to **skip data**.

To build correct continuation, preserve:

- **The validated and authorized group/plan list**.
- **Immutable query bounds, filters, and comparator version**.
- **Individual cursors or paging states** per query.
- **Fetched-but-unconsumed rows**, or a thoroughly tested keyset/cursor mechanism capable of reconstructing them accurately.
- Last emitted row info to prevent cross-call duplicates.
- Expiration and tenant/auth bindings; schema/shard-layout version if needed.

Two architectures:

| Approach | Strengths | Trade-Offs |
|---|---|---|
| **Server-side cursor** storing stream state in a TTL cache | Easy to preserve buffers/paging states accurately; tiny client token | Requires state management, scale-out, expiration, cleanup |
| **Signed stateless cursor** embedding required state/offsets | No server session state needed | Can bloat with many groups; must sign/encrypt properly and guard against replay |

**Never** simulate `OFFSET` with `page=100` by fetching and discarding 9,900 rows. Cassandra paging is **forward-only**; deep offsets are expensive. Spring Data `CassandraPageRequest`/`Slice` advances **one query**, and does not automatically merge dozens of partitions.

A simpler alternative when global pagination is unnecessary is capping the API to `topK <= 100` and asking users to narrow the time window to inspect older data. That is often a better product and operational choice than complex multi-stream cursor machinery for small use cases.

## 19. Data Can Change While Reading Multiple Partitions

When M queries execute at slightly different instants, Cassandra **does not provide a globally consistent transactional snapshot** across all results. Mid-read:

- New events may be inserted into an already-read bucket.
- TTLs may expire on one shard before another shard is read.
- Mutations may be acknowledged in the local DC before replicating to remote DCs.
- Updates/deletes may alter results between calls.
- Late-arriving events with old timestamps may land in historical buckets mid-scan.

Consequently, top-K represents an **observed view** across read instants, not a multi-partition ACID snapshot. When exact point-in-time reporting is required, consider **watermarks, immutable event logs, snapshot/versioning, or analytics pipelines**.

Example policy:

```text
Only show events with measured_at < ingestion_watermark.
The watermark is published by the pipeline with a documented lag.
```

Watermarks do not provide transactions on their own; they identify data that has stabilized within a window for streaming ingestion. Clearly specify lateness bounds, clock sources, and backfill handling.

## 20. Late Events and Bucket Assignment Changes

An event measured at 23:58 that arrives at the server at 00:05 the next day:

| Property | Value |
|---|---|
| `measured_at` | 2026-11-25T23:58:00Z |
| `received_at` | 2026-11-26T00:05:00Z |
| `bucket_day` by event time | 2026-11-25 |
| `bucket_day` by ingestion time | 2026-11-26 |

If the app **sorts by `measured_at`** yet **buckets by `received_at`**, a Nov 26 bucket can hold events with Nov 25 `measured_at`, breaking the assumption that “reading the newest day first always yields the newest rows”. In that case, you must:

- Bucket by the exact event time used for sorting; or
- Plan an explicit overlap/backfill window and merge across multiple groups; or
- Use a separate table/projection aligned with received-time searches.

Never silently alter bucketing rules on a live table. If a migration changes shard counts or timezone policies, the query planner must track **versioned layouts over time** to read both old and new partitions as needed.

## 21. Spring Data Cassandra: Mapping, Repositories, and `CassandraTemplate`

An entity with a composite primary key:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class MeasurementKey implements Serializable {

    @PrimaryKeyColumn(
        name = "tenant_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID tenantId;

    @PrimaryKeyColumn(
        name = "sensor_id", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private UUID sensorId;

    @PrimaryKeyColumn(
        name = "bucket_day", ordinal = 2,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate day;

    @PrimaryKeyColumn(
        name = "shard_id", ordinal = 3,
        type = PrimaryKeyType.PARTITIONED)
    private Integer shard;

    @PrimaryKeyColumn(
        name = "measured_at", ordinal = 4,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Instant measuredAt;

    @PrimaryKeyColumn(
        name = "event_seq", ordinal = 5,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING)
    private Long eventSeq;

    // Constructor, getters/setters, equals/hashCode for the key.
}
```

```java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("sensor_measurements_by_day_shard")
public class MeasurementEntity {
    @PrimaryKey
    private MeasurementKey key;

    @Column("value_milli")
    private Integer valueMilli;

    @Column("quality")
    private String quality;

    // Constructors/getters/setters for mapping.
}
```

Repository:

```java
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface MeasurementRepository
        extends CassandraRepository<MeasurementEntity, MeasurementKey> {
}
```

This Java code is abbreviated; add accessors, constructors, and converters per project conventions. Entity mapping supports **reading/writing a partition or keyed entity**, but repositories **do not perform global top-K merges** across partitions automatically.

### Which API Should You Use for Multi-Bucket Reads?

| Scenario | Suitable API | Extra Work Needed |
|---|---|---|
| CRUD by full primary key | Repository | No global merge |
| Single-bucket query with mapped entities | `CassandraTemplate`/`CassandraOperations` | Valid partition key, row limits |
| Repository `Slice` for single-query paging | Spring Data paging | Each query holds its own continuation |
| K-way merge across partitions with explicit paging/metadata | Java Driver `CqlSession.executeAsync` or custom DAO | Planner, bounded fan-out, merge, cursor |
| Reactive streaming across buckets | `ReactiveCassandraOperations`/Reactor | Concurrency cap, sort/merge, error propagation |

**Never pass `Sort.by("measuredAt").descending()` to a repository expecting Cassandra to sort across all partitions.** Cassandra sorting is constrained to clustering order, not SQL global ordering. Across multiple buckets, the service must still define and execute the merge order.

## 22. Reactor and Bounded Concurrency: Benefits and Pitfalls

If already using reactive Spring Data Cassandra, a group pipeline can be expressed with Reactor:

```java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

// PSEUDOCODE: fetchGroupReactive returns Mono<List<Reading>>
// and properly handles paging/limits for one partition.
Mono<List<Reading>> merged =
    Flux.fromIterable(groups)
        .flatMap(
            group -> fetchGroupReactive(group, from, to, k),
            4
        )
        .collectList()
        .map(streams -> mergeTopK(streams, k));
```

What works:

- `flatMap(..., 4)` caps concurrent subscriptions to at most four inner publishers.
- `collectList()` is safe only when **both group count and rows per group are capped**, such as `M<=32, K<=100`.
- `mergeTopK` uses the global comparator rather than relying on `flatMap` completion order.

Common traps:

- `flatMap` **does not preserve chronological order across groups**; outputs must be merged properly, never concatenated.
- By default, if one inner publisher fails, the pipeline fails/cancels; never replace errors with `Mono.empty()` and treat failed groups as empty.
- If `groups` is huge or `fetchGroupReactive` returns unbounded lists, `collectList()` still risks OOM.
- Running unbounded `Flux.sort(...)` across all events buffers the entire stream in memory.
- Reactor backpressure/`flatMap` concurrency never replaces authorization, query scoping, or request deadlines.

For a **lazy sorted merge** over asynchronous cursors, plain `Flux.merge` only interleaves by **completion/emission timing**, not event time; a proper k-way merge or sorted-stream operator is required.

## 23. Enforcing Deadlines, Failures, and Partial Results

A multi-group API may hit a timeout on one partition while other groups succeed. Never silently swap the failed group with `List.of()` and return “top-50”:

```text
Group A → 20 rows
Group B → timeout
Group C → 17 rows

Wrong:
  merge(A, empty, C) → HTTP 200 "Complete Top-50"

Right:
  retry within budget if transient,
  or HTTP error / explicit partial response with clear metadata,
  or ask caller to narrow query scope.
```

Illustrative API contract:

```json
{
  "items": [],
  "complete": false,
  "requestedGroups": 12,
  "completedGroups": 11,
  "failedGroups": 1,
  "reason": "SOURCE_TIMEOUT"
}
```

This is **only an illustrative shape**, not real measured output. When `complete=false`, never label `items` as a **complete global top-K**; establish clear rules on whether the UI may show partial items with a warning.

Operationally:

1. Set a **per-statement timeout** and an **overall deadline** for the entire fan-out.
2. Cap retries and apply backoff/jitter on transient errors.
3. Never blindly retry invalid schemas or missing-partition-key queries.
4. If a group still fails after retries, fail the request or return an explicit partial flag.
5. Monitor `M`, page counts, bytes, in-flight queries, timeouts, and fan-out rejection rates.
6. When a client cancels a request, do not assume all server-side queries stop instantaneously.

Idempotent `SELECT` reads are safer to retry than non-idempotent mutations, yet retries still add load. During cluster saturation, retrying all 32 groups simultaneously can trigger a **retry storm**.

## 24. How TTL, Tombstones, and Compaction Affect Multi-Bucket Reads

Time-series tables commonly enforce retention, such as a 7- or 30-day TTL. As cells expire:

- A `SELECT` may still scan tombstones/SSTables to locate live rows.
- `LIMIT 50` does not guarantee reading only 50 physical entries.
- Older partitions may hold zero live rows yet still cost network RTTs.
- A daily bucket mixing late-arriving rows with differing TTLs makes read cost less predictable.
- Partition/bucket deletes with retention differing from TTL must be operated under strict control.

**Never assume “older days are definitely empty”** if retention allows backfills/late arrivals or TTLs changed over time. A planner may skip out-of-retention buckets **only under a system-enforced invariant**; otherwise inspect/verify or route to historical storage.

Options like **TimeWindowCompactionStrategy (TWCS)** suit time-windowed, uniform-TTL workloads, yet require evaluating late writes, compaction windows, repairs, and long-lived data. Never switch compaction strategies solely to lower a merge API's latency without benchmarking.

## 25. Testing the Merge Algorithm with In-Memory Data

Cassandra is not required to test the core correctness of `mergeTopK`. Build pre-sorted streams and compare against a “flatten and sort” baseline **in small tests only**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.time.Instant;
import java.time.LocalDate;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;
import java.util.stream.Stream;

@Test
void heapMergeMatchesFullSort() {
    UUID tenant = UUID.randomUUID();
    UUID sensor = UUID.randomUUID();
    LocalDate day = LocalDate.parse("2026-11-25");

    Reading a = new Reading(tenant, sensor, day, 0,
        Instant.parse("2026-11-25T10:05:00Z"), 8L, 27000);
    Reading b = new Reading(tenant, sensor, day, 0,
        Instant.parse("2026-11-25T10:01:00Z"), 7L, 26000);
    Reading c = new Reading(tenant, sensor, day, 1,
        Instant.parse("2026-11-25T10:05:00Z"), 9L, 28000);
    Reading d = new Reading(tenant, sensor, day, 1,
        Instant.parse("2026-11-25T10:03:00Z"), 5L, 27500);

    List<List<Reading>> streams =
        List.of(List.of(a, b), List.of(c, d));

    List<Reading> actual =
        BoundedTimeSeriesDao.mergeTopK(streams, 3);

    List<Reading> expected =
        Stream.of(a, b, c, d)
            .sorted(ReadingOrder.NEWEST_FIRST)
            .limit(3)
            .toList();

    assertEquals(expected, actual);
    assertEquals(List.of(a, c, d), actual);
}
```

The test uses JUnit 5 and Java 17+. Give `mergeTopK` appropriate package visibility for tests; `@Test` requires JUnit import. On timestamp ties across two shards, the comparator picks `shard 0` before `shard 1` per the declared rule, never depending on network completion order.

### Recommended Property-Based Tests

1. `M=1`: merge yields a prefix of that single stream.
2. `M=0`: if allowed, returns empty; the public example API **rejects** empty group lists to avoid ambiguity.
3. `K=1`, small `K`, `K` equal to and greater than total live rows.
4. Empty streams, multi-row streams, all streams sharing identical timestamps.
5. Pre-sorted DESC inputs produce identical output to flatten/sort on small test datasets.
6. Duplicate event IDs across streams: test deduplication policies or verify schema prevents duplicates.
7. Shuffled streams to confirm **sorted preconditions** are enforced/tested at the source layer; the merge algorithm does not fix unsorted streams.
8. Simulated stream failure: must never treat it as an empty stream and report `complete=true`.

## 26. Integration Lab Against a Test Cassandra Instance

Use a **dedicated** keyspace so production data stays untouched:

```sql
CREATE KEYSPACE IF NOT EXISTS timeseries_lab
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 1
};

CREATE TABLE IF NOT EXISTS timeseries_lab.sensor_measurements_by_day_shard (
    tenant_id uuid,
    sensor_id uuid,
    bucket_day date,
    shard_id int,
    measured_at timestamp,
    event_seq bigint,
    value_milli int,
    quality text,
    PRIMARY KEY (
        (tenant_id, sensor_id, bucket_day, shard_id),
        measured_at, event_seq
    )
) WITH CLUSTERING ORDER BY (
    measured_at DESC, event_seq DESC
);
```

`dc1` must match your test node's datacenter name; RF=1 is solely for learning APIs and **does not simulate** quorum or replica failures.

### Step 1: Seed Two Shards and Two Days

```sql
INSERT INTO timeseries_lab.sensor_measurements_by_day_shard (
    tenant_id, sensor_id, bucket_day, shard_id,
    measured_at, event_seq, value_milli, quality
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25', 0,
    '2026-11-25T10:05:00Z', 8, 27000, 'OK'
);

INSERT INTO timeseries_lab.sensor_measurements_by_day_shard (
    tenant_id, sensor_id, bucket_day, shard_id,
    measured_at, event_seq, value_milli, quality
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25', 1,
    '2026-11-25T10:05:00Z', 9, 28000, 'OK'
);

INSERT INTO timeseries_lab.sensor_measurements_by_day_shard (
    tenant_id, sensor_id, bucket_day, shard_id,
    measured_at, event_seq, value_milli, quality
) VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-24', 0,
    '2026-11-24T23:59:00Z', 7, 26500, 'OK'
);
```

Insert additional rows between these timestamps to have at least 10–20 rows across shards. Query each partition with `WHERE tenant_id = ... AND sensor_id = ... AND bucket_day = ... AND shard_id = ...` before invoking the merge service.

### Step 2: Run Per-Group Bounded CQL

```sql
SELECT measured_at, event_seq, value_milli
FROM timeseries_lab.sensor_measurements_by_day_shard
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND sensor_id = 22222222-2222-2222-2222-222222222222
  AND bucket_day = '2026-11-25'
  AND shard_id = 0
  AND measured_at >= '2026-11-24T00:00:00Z'
  AND measured_at < '2026-11-26T00:00:00Z'
LIMIT 3;
```

Only **one partition** is queried, sorted server-side in clustering order. Next read `shard_id=1` and test merging both streams. Never add `ALLOW FILTERING` to bypass partition key predicates.

### Step 3: Verify Fan-Out and Bounds

- Build `Group` instances for both shards on Nov 25 and one `Group` on Nov 24.
- Call `newest(groups, from, to, 2, 2)` and verify the exact order.
- With `k=1`, verify it returns the newest row across both shards, not whichever shard finished querying first.
- Test `maxConcurrent=1`, `2`, and `4`; verify identical outputs while in-flight stays within bounds.
- Try 33 `Group`s when `MAX_GROUPS=32`: the request must be rejected before issuing queries.
- Test an unauthorized tenant/sensor group: must be blocked by the planner.
- Simulate timeout/failure: the stage must fail rather than returning a “complete” result missing a group.

### Step 4: Per-Query Paging

Set `pageSize=2` with at least 5 rows per shard:

- Verify `currentPage()` does not contain the full result.
- Chain `fetchNextPage()` via `thenCompose` until `LIMIT` or exhaustion.
- Test `MAX_PAGES_PER_GROUP`: exceeding the budget must fail explicitly rather than truncating and claiming top-K accuracy.
- Never apply shard 0's paging state to shard 1.

### Step 5: Simulate a Late Event

Write a row with `measured_at` on Nov 24 **after** Nov 25 has been seeded. The row still lands in `bucket_day=2026-11-24` when event time is the source of truth. Verify that reading Nov 24 finds the row and that newest→oldest traversal stays accurate by **event time**.

## 27. Anti-Patterns and Fixes

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Full-table `SELECT *` with time range | Massive scan/fan-out, unpredictable latency | Partition by sensor/bucket/shard |
| Supplying only `tenant_id` without remaining partition keys | No valid CQL access path | Planner builds full partition keys |
| `ORDER BY` regular column across partitions | Cassandra provides no arbitrary global sort | Service-level sort/merge or projection |
| Concatenating shard 0 then shard 1 | Wrong global top-K order | K-way merge with deterministic comparator |
| Firing 1,000 groups concurrently | Coordinator/driver overload | `MAX_GROUPS` + bounded concurrency |
| Treating per-query `LIMIT K` as a global cap | Returns too many rows / wrong global K | Per-group `LIMIT` + global top-K merge |
| Assuming `pageSize=K` returns all K rows | Misses subsequent pages | Check `hasMorePages()/fetchNextPage()` |
| Saving one driver paging state for all groups | Skipped rows / wrong stream resume | Per-group cursor + buffers |
| Ignoring group timeouts to keep latency low | Missing data falsely marked complete | Fail or explicit partial response |
| Dropping buckets when over budget | Corrupted global top-K | Reject / narrow scope / projection |
| Sorting by timestamp while bucketing by `received_at` | Cannot early-stop by day | Event-time bucketing or overlap plan |
| Calling `collectList()` on unbounded streams | OOM | Cap `M×K` or use lazy paged merge |
| Using `Flux.merge` as a sorted merge | Emission order is not event time | K-way merge |
| Missing tie-breaker on equal timestamps | Unstable pagination/merging | Clustering ID + versioned comparator |
| Using `OFFSET` to jump to deep pages | Huge I/O, no native offset | Forward-only cursor/keyset design |
| Assuming paging is a snapshot | Duplicates/skips under concurrent writes | Watermark / business snapshot |
| Multi-tenant reads without per-Group auth checks | Cross-tenant data leak | Server-side authorization |
| Using TTL to mask oversized partitions | Tombstone scans/compaction stay costly | Bucketing, retention, monitoring |

## 28. Production Checklist

1. **Goal:** Does the endpoint need top-K for one sensor or across multiple sensors/shards?
2. **Time semantics:** Does sorting use event time or ingest time, and do buckets use the same source?
3. **UTC:** Are day boundaries and `[from,to)` normalized/validated to millisecond precision?
4. **Partition keys:** Does every group specify full tenant/sensor/day/shard?
5. **Authorization:** Do tenant and sensor IDs originate from a trusted security context?
6. **Shard layout:** Does the planner know exact shard counts per version/day?
7. **Group budget:** Is `M` validated before querying without silently dropping groups?
8. **Concurrency:** What is the max in-flight request count, and is the upstream queue bounded?
9. **Row budget:** Are max output `K`, per-group `LIMIT`, network page size, and max pages capped?
10. **Ordering:** Does the global comparator have deterministic tie-breakers aligned with clustering?
11. **Top-K correctness:** Have you verified K per stream suffices and implemented k-way merge properly?
12. **Early stop:** Do you stop walking days early only when buckets follow the sort timestamp?
13. **Page state:** Does each query maintain its own state/buffer without sharing one token across streams?
14. **Continuation:** If multi-page API responses are needed, is the composite cursor signed and tenant-scoped?
15. **Consistency:** Are RF/CL and local DC tuned for the actual workload?
16. **Deadlines:** Are per-query timeouts, overall request deadlines, retry budgets, and backoff configured?
17. **Partials:** Is there an explicit contract when a group fails so incomplete data is never marked complete?
18. **Memory:** Are total rows `M×K` and payload sizes capped with no unbounded collects?
19. **Late data:** Are watermarks, backfills/versioned layouts, or snapshots defined where needed?
20. **TTL/tombstones:** Are read latency, compaction, and retention monitored?
21. **Spring Data:** Do repositories/templates return per-query results without assuming automatic global merges?
22. **Driver:** Is `CqlSession` lifecycle managed properly, and are statements prepared and bound safely?
23. **Testing:** Are unit merges, day boundaries, timestamp ties, error cases, and integration paging tested?
24. **Observability:** Are fan-out, page counts, p95/p99, rows read vs. returned, and throttling tracked?
25. **Capacity:** When `M` grows too high, is there a projection/search plan instead of endlessly raising limits?

**Conclusion:** Reading multiple time-series buckets in Cassandra is a problem of **merging locally sorted partitions**. For a single sensor with unsharded daily buckets, you can walk from newest day to oldest day and stop early. Across multiple sensors or shards, enumerate all required groups, apply **bounded concurrency**, read up to K rows from each group, and run a **k-way merge** with a deterministic comparator to return global top-K. `LIMIT`, driver page size, and Spring Data `Slice` each have their own scope and **do not create global sorting or paging automatically**. With live mutable data, TTLs, late events, and replication, enforce explicit consistency, watermark, authorization, and continuation policies. Whenever fan-out exceeds budget, **redesign the access pattern or projection** instead of silently sacrificing correctness.

## References

- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): partition/clustering `WHERE` clauses, `ORDER BY`, and `LIMIT`.
- [Apache Cassandra — Primary Keys and Clustering](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): key structure and intra-partition storage order.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/): query-driven data modeling, time-series access patterns, and partition design.
- [Apache Cassandra Java Driver 4 — Paging](https://apache.github.io/cassandra-java-driver/4.18.0/core/paging/): page size, `AsyncResultSet`, paging state, and forward-only paging.
- [Apache Cassandra Java Driver 4 — Asynchronous Programming](https://apache.github.io/cassandra-java-driver/4.18.0/core/async/): `CompletionStage`, `executeAsync`, and callback threading.
- [Spring Data Cassandra — Cassandra Repositories](https://docs.spring.io/spring-data/cassandra/reference/cassandra/repositories/repositories.html): `Slice`, `CassandraPageRequest`, and paging constraints.
- [Spring Data Cassandra — CQL Template](https://docs.spring.io/spring-data/cassandra/reference/cassandra/cql-template.html): query options, bind parameters, and `CqlOperations`.
- [Spring Data Cassandra — Object Mapping](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): `@PrimaryKeyClass`, `@PrimaryKeyColumn`, `@Table`, and data types.
- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html): `flatMap`, concurrency, and reactive composition.
