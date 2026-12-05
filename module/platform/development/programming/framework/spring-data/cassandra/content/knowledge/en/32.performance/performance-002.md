# Measuring Partition-Key Operations and Indexed Queries Separately

In **Spring Data Cassandra**, a query that runs without errors or returns the right data is not enough to conclude it has good performance. **Apache Cassandra** distributes data by **partition key**; operations that pinpoint an exact partition generally have a different cost profile from queries relying on a **secondary index**, especially when the index must search across many partitions or the filter value has low selectivity.

This lesson belongs to the **Performance** chapter of the **SPRING_DATA_CASSANDRA** module and focuses on **measuring the two read paths separately**: accessing a table designed directly around the partition key versus querying via an index. The goal is to build reproducible experiments, read latency/throughput/paging metrics accurately, and make table design decisions aligned with a distributed data model. The examples use **CQL** and **Java Driver / CqlSession**, while also showing how to interpret results when going through Spring Data's **CassandraTemplate** or **repositories**.

## 1. How Do the Two Read Paths Differ?

### 1.1. Reading by Partition Key

Cassandra uses the partition key to compute a token and identify the replicas that own the data. When a query provides the full partition key, the coordinator can route the request directly to the relevant replicas; clustering keys then define the range and ordering of data **within the partition**.

Example:

```sql
SELECT event_id, occurred_at, payload
FROM perf.events_by_tenant_day_type
WHERE tenant_id = ?
  AND day_bucket = ?
  AND event_type = ?;
```

In this example table, the three columns in the `WHERE` clause together form the **composite partition key**. The query targets a single logical partition; cost still depends on partition size, tombstones, row count returned, caches, consistency, page size, and cluster state.

### 1.2. Reading via a Secondary Index

A secondary index maintains an auxiliary lookup structure to find rows by a column outside the table's primary key. For instance, `event_type` is a regular column that is indexed on another table:

```sql
SELECT event_id, occurred_at, payload
FROM perf.events_by_tenant_day
WHERE tenant_id = ?
  AND day_bucket = ?
  AND event_type = ?;
```

With a suitable index, Cassandra can use the `event_type` predicate to select matching rows. Even so, an indexed query still coordinates index lookup, filtering, and data reads; its cost depends on **selectivity**, data distribution across partitions, index type, result size, and replica activity.

There is no rule saying "indexed queries are always slow." **A highly selective index on a well-suited workload** can be very useful. Nor is there a rule saying "knowing the partition key is always fast": reading a huge partition full of tombstones can still be slow.

### 1.3. Always Specify Which Index Type Is Being Measured

Apache Cassandra provides different indexing mechanisms across versions and distributions. **Storage-Attached Indexing (SAI)** in Apache Cassandra 5.0 does not have the same operational cost as legacy secondary indexes (2i) or other indexing implementations. When reporting benchmarks, state precisely:

- The Cassandra version and index type (for example **SAI**, not a generic "index").
- The schema, `CREATE INDEX` statement, and confirmation that the index build has completed.
- Replica/consistency configuration, hardware, driver settings, and test dataset.

The examples in this lesson use **SAI with Apache Cassandra 5.0**. If your system runs a different Cassandra version or distribution, adjust the syntax and evaluate indexing support before applying it. Do not take SAI measurements as a direct conclusion for 2i.

## 2. Designing an Experiment for the Same Access Pattern

Suppose a product collects events for many tenants. A monitoring screen needs to look up:

> "For a given tenant, a given day, and a given event type, read the corresponding events."

To measure fairly, both tables must hold the **same logical data**, return the same columns, and apply the same filter. We will use two physical designs:

1. **Table A:** includes `event_type` in the partition key, optimizing the query by key.
2. **Table B:** partitions by tenant/day and adds an SAI index on `event_type`.

### 2.1. Schema for the Two Tables

```sql
CREATE KEYSPACE IF NOT EXISTS perf
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 3
};

-- A: Table designed directly for the known query.
CREATE TABLE IF NOT EXISTS perf.events_by_tenant_day_type (
    tenant_id   uuid,
    day_bucket  date,
    event_type  text,
    occurred_at timestamp,
    event_id    uuid,
    payload     text,
    PRIMARY KEY (
        (tenant_id, day_bucket, event_type),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id ASC
);

-- B: Partitioned by tenant/day, with event_type as a regular column.
CREATE TABLE IF NOT EXISTS perf.events_by_tenant_day (
    tenant_id   uuid,
    day_bucket  date,
    occurred_at timestamp,
    event_id    uuid,
    event_type  text,
    payload     text,
    PRIMARY KEY (
        (tenant_id, day_bucket),
        occurred_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    occurred_at DESC, event_id ASC
);

-- Apache Cassandra 5.0: SAI on the filtered column.
CREATE CUSTOM INDEX IF NOT EXISTS events_event_type_sai
ON perf.events_by_tenant_day (event_type)
USING 'StorageAttachedIndex';
```

This DDL assumes a **cluster with at least 3 replicas in datacenter1**. Do not copy `RF=3` verbatim onto a single-node Testcontainers setup: for local single-node experiments, create a separate keyspace with `RF=1` and explicitly note that the results do not represent a production cluster. Adjust datacenter names and replication to match your real system.

| Criterion | Table A: partition-key read | Table B: indexed read |
| --- | --- | --- |
| Partition key | `(tenant_id, day_bucket, event_type)` | `(tenant_id, day_bucket)` |
| `event_type` | Part of the partition key | Regular column with SAI |
| Lookup method | Query supplies the full partition key | Tenant/day partition key plus index predicate |
| Partition width | Split further by event type | May contain many event types within the same day |
| Maintenance | Maintain an extra table tailored to the access pattern | Maintain an index attached to the table |
| Flexibility for other access patterns | Needs another table/query if type is unknown | Can support additional indexed predicates, subject to separate verification |

**Never treat Table A as "free"**: if the application must write the same event to both Table A and Table B or multiple query-specific materialized tables, write amplification, storage, update/delete complexity, and synchronization overhead increase. Indexes also carry storage, build, and write-update costs; read benchmarks are only part of the decision.

### 2.2. Two Logically Equivalent Queries

```sql
-- Query A: partition-key read
SELECT event_id, occurred_at, payload
FROM perf.events_by_tenant_day_type
WHERE tenant_id = ?
  AND day_bucket = ?
  AND event_type = ?;

-- Query B: read with SAI on event_type
SELECT event_id, occurred_at, payload
FROM perf.events_by_tenant_day
WHERE tenant_id = ?
  AND day_bucket = ?
  AND event_type = ?;
```

With uniformly seeded data and no concurrent updates, both queries must return the **same set of `event_id` values**. If one query returns fewer or more rows, latency comparisons cannot be trusted: there may be ingestion errors, TTL differences, mismatched data, or wrong mapping.

To keep result sizes identical, the first test run **does not use `LIMIT`** and consumes a result set whose size was bounded during data generation. In benchmarks for a real API, also measure scenarios like `LIMIT 20`, `LIMIT 100`, and paging under the same return contract. Do not compare "A returning 20 rows" against "B returning 20,000 rows" to draw conclusions about lookup speed.

### 2.3. An Indexed Query Across Multiple Partitions Is a Different Problem

You can also test:

```sql
-- Query C: find the same event_type across many tenants/days
SELECT event_id, occurred_at, payload
FROM perf.events_by_tenant_day
WHERE event_type = ?
LIMIT 100;
```

Query C measures **index-based search without specifying a partition**; the number of partitions involved can be completely different from Queries A and B. Report C as a **separate workload**, never compare it directly with Query A to declare the index a winner or loser. For a common value appearing across millions of partitions, a broad query can force the coordinator/replicas to do substantial work. `LIMIT 100` only caps returned rows; it does not guarantee search work stays small.

## 3. Preparing Data to Avoid Skewed Benchmarks

When benchmarking Cassandra, overly uniform synthetic data often hides hotspots. Create at least three cohorts:

| Test Cohort | Distribution | What to Observe |
| --- | --- | --- |
| Rare value | An `event_type` accounts for only ~1% of records in each partition | Does SAI gain a strong filtering advantage when matches are sparse? |
| Common value | An `event_type` accounts for ~40–60% of records | Is the index still worthwhile when selectivity drops? |
| Hot tenant | A few tenants have far more events than other tenants | Partition size, `p99`, and whether replica request load becomes skewed? |

For example: generate 100 tenants, 14 days, roughly 500–2,000 events per tenant/day for functional or initial tests; add a large-tenant scenario to probe limits. These numbers are **suggested test inputs**, not Cassandra standards. Before using results for production decisions, model your system's real cardinality, payload size, write rate, TTL, and data distribution.

Seeding requirements:

1. Each event has the exact same `tenant_id`, `day_bucket`, `event_type`, `occurred_at`, `event_id`, and `payload` in **both tables**.
2. Ensure `event_id` distinguishes rows sharing the same timestamp; note that different primary keys group the same data differently.
3. Generate representative payload sizes; do not write 1-byte strings if production uses multi-KB payloads.
4. Complete all writes **before measuring reads**; if measuring a mixed workload, treat that as a separate benchmark.
5. Wait until index creation finishes and the data is queryable; benchmarking while indexes are still building produces unstable results.
6. If testing TTL, deletes, and tombstones, build a dedicated scenario; do not mix them randomly in a way that leaves the two tables in different states.
7. Save the random seed, configuration, and generation parameters so the exact test suite can be re-run.

When maintaining two tables via application-side dual writes, verify data consistency before benchmarking. Cassandra does not provide multi-table ACID transactions for arbitrary application write sequences; missing data in one table invalidates both correctness and measurements.

## 4. Verify Correctness Before Starting the Clock

Before measuring, pick a sample set of keys (`tenantId`, `dayBucket`, `eventType`) and verify:

```text
Seed 2 tables with the same logical events
               |
               v
Read A + read B with the same key
               |
               v
Compare event_id sets, columns, and row counts
       |                         |
     Match                   Mismatch
       |                         |
       v                         v
Measure latency           Stop, fix data/query
```

During the timed benchmark loop, you do not need to compare full payloads on every request because set-comparison overhead would distort measurements; verify full equivalence before each run and check row counts on the timed path. Pre-benchmark checks should also confirm Query B actually uses a **valid index**, has no `ALLOW FILTERING`, and the executed CQL targets the intended schema.

Common mistakes when relying only on mock tests or fake repositories:

- A mocked repository returning 100 entities does not prove the CQL includes the full partition key.
- A `WHERE` clause on an unkeyed, unindexed column may be rejected by Cassandra at runtime.
- Result equivalence does not prove two query paths perform the same amount of I/O.
- Entity mapping can add converter/DTO overhead not visible in direct driver benchmarks.
- Results over a few dozen rows cannot represent large partitions containing tombstones.

## 5. Measuring Separately from the Java Driver with the Same Harness

To isolate **query + transport + driver cost**, measure first via `CqlSession` using prepared statements for both paths. Apply the same consistency level, page size, and request timeout (if overriding defaults) to avoid client-config discrepancies.

The example below is a minimal benchmark harness for Java 17+, DataStax Java Driver 4, and Cassandra 5.0. Assume the schema is created, identical data is loaded, and `CqlSession session` is connected to the target cluster:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Random;
import java.util.UUID;

public final class CassandraReadBenchmark {

    public record Key(UUID tenantId, LocalDate day, String type) {}

    public record Sample(long nanos, int rows) {}

    private static final String BY_KEY = """
            SELECT event_id, occurred_at, payload
            FROM perf.events_by_tenant_day_type
            WHERE tenant_id = ?
              AND day_bucket = ?
              AND event_type = ?
            """;

    private static final String BY_INDEX = """
            SELECT event_id, occurred_at, payload
            FROM perf.events_by_tenant_day
            WHERE tenant_id = ?
              AND day_bucket = ?
              AND event_type = ?
            """;

    private static Sample measure(
            CqlSession session,
            PreparedStatement prepared,
            Key key) {

        BoundStatement stmt = prepared.bind(
                key.tenantId(), key.day(), key.type())
                .setPageSize(128);

        long start = System.nanoTime();
        ResultSet result = session.execute(stmt);

        int rowCount = 0;
        for (Row row : result) {
            // Read actual values to include decoding and page fetching.
            row.getUuid("event_id");
            row.getInstant("occurred_at");
            row.getString("payload");
            rowCount++;
        }

        return new Sample(System.nanoTime() - start, rowCount);
    }

    private static double percentileMs(List<Long> values, double p) {
        List<Long> sorted = new ArrayList<>(values);
        sorted.sort(Comparator.naturalOrder());
        int index = Math.max(0,
                (int) Math.ceil(sorted.size() * p) - 1);
        return sorted.get(index) / 1_000_000.0;
    }

    public static void run(
            CqlSession session, List<Key> validKeys) {

        if (validKeys.isEmpty()) {
            throw new IllegalArgumentException("Test keys are required");
        }

        PreparedStatement byKey = session.prepare(BY_KEY);
        PreparedStatement byIndex = session.prepare(BY_INDEX);

        Random random = new Random(20261125L);

        // Warm up both paths; data must already be seeded beforehand.
        for (int i = 0; i < 1_000; i++) {
            Key key = validKeys.get(
                    random.nextInt(validKeys.size()));
            measure(session, byKey, key);
            measure(session, byIndex, key);
        }

        List<Long> keyNs = new ArrayList<>();
        List<Long> indexNs = new ArrayList<>();

        // Alternate A/B order to avoid consistently favoring A in cache.
        for (int i = 0; i < 10_000; i++) {
            Key key = validKeys.get(
                    random.nextInt(validKeys.size()));
            Sample a, b;

            if (random.nextBoolean()) {
                a = measure(session, byKey, key);
                b = measure(session, byIndex, key);
            } else {
                b = measure(session, byIndex, key);
                a = measure(session, byKey, key);
            }

            if (a.rows() != b.rows()) {
                throw new IllegalStateException(
                        "A/B row count mismatch for " + key);
            }

            keyNs.add(a.nanos());
            indexNs.add(b.nanos());
        }

        System.out.printf(
                "By key:   p50=%.3f ms, p95=%.3f ms, p99=%.3f ms%n",
                percentileMs(keyNs, 0.50),
                percentileMs(keyNs, 0.95),
                percentileMs(keyNs, 0.99));

        System.out.printf(
                "By index: p50=%.3f ms, p95=%.3f ms, p99=%.3f ms%n",
                percentileMs(indexNs, 0.50),
                percentileMs(indexNs, 0.95),
                percentileMs(indexNs, 0.99));
    }
}
```

The example sets `pageSize=128` and **iterates through the entire `ResultSet`**, so the timing includes fetching subsequent pages when there are more than 128 rows. Measuring only `session.execute(...)` without consuming all rows may only capture first-page latency, which is unsuitable when the real API needs the entire result.

Limitations of this harness:

- **Sequential single-threaded execution**, suitable for baseline latency, **not for measuring high-concurrency throughput**.
- Uses `System.nanoTime()` for in-process duration, not wall-clock timestamps.
- Includes warmup, so it does not produce a true "cold-cache run"; Cassandra, the OS, and the driver have multiple caching layers.
- `Random(20261125L)` makes the workload sequence reproducible, but does not turn synthetic data into a production workload.
- `rows()` only checks row counts inside the timed loop; full correctness checks must compare `event_id` and column values beforehand.
- Iteration counts of 1,000 and 10,000 are **starting examples**; `p99` requires enough samples, repeated runs, and variance inspection. Never treat a single run as a law.
- For high-load benchmarks, use a dedicated load-testing tool or an asynchronous harness with controlled concurrency to avoid single-thread bottlenecks.

### Adding the Spring Data Read Path

When using `CassandraRepository`, `CassandraTemplate`, or `CassandraOperations` in production code, also measure **API/service-layer latency** because direct Java Driver benchmarks omit Spring mapping, conversion, validation, and DTO construction costs.

Example fragment with two methods:

```java
public interface EventSearchFragment {

    List<EventView> byPartitionKey(
            UUID tenantId, LocalDate day, String eventType);

    List<EventView> byIndex(
            UUID tenantId, LocalDate day, String eventType);
}
```

The implementation can use `CassandraOperations` (when mapping/Query API fits) or `CqlSession` for fine-grained control over CQL, consistency, and page size. In performance tests, call the **real implementation against real Cassandra**; mocked repositories only test parameters or business branches and do not measure database cost.

One way to measure application-side latency with Micrometer:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;

public List<EventView> fetchByIndex(
        UUID tenantId, LocalDate day, String type) {

    Timer.Sample sample = Timer.start(registry);
    try {
        return eventSearch.byIndex(tenantId, day, type);
    } finally {
        sample.stop(registry.timer(
                "cassandra.application.read",
                "path", "indexed",
                "operation", "events_by_type"));
    }
}
```

In this snippet, `registry` is an injected `MeterRegistry`, and `eventSearch` is the real fragment. The code only illustrates the measurement pattern; place it inside a class with proper dependencies. A parallel measurement with tag `path=partition_key` enables application-layer comparison. Configure histograms/percentiles to match observability needs and keep tag cardinality low; **never put `tenant_id` or raw CQL into metric tags**.

## 6. Variables That Must Be Held Constant

A meaningful benchmark must fix or explicitly record the following variables:

| Variable | Why Does It Affect Results? | How to Control |
| --- | --- | --- |
| Same logical dataset | Different row/byte counts make latencies non-comparable | Seed identically; verify counts and event IDs before testing |
| `event_type` selectivity | Rare vs. common types produce different candidate counts | Separate 1%, 10%, 50% cohorts; do not mix numbers |
| Partition size | Reading large partitions differs from small ones | Record size distribution and buckets |
| Payload/projection | Returning more bytes alters network transfer and deserialization | Use identical column projections and payload sizes |
| Consistency level | `LOCAL_ONE` and `LOCAL_QUORUM` differ in cost and guarantees | Choose per workload and apply equally to both paths |
| Page size and `LIMIT` | Determines fetch round-trips and returned rows | Configure identically; count all consumed rows |
| Driver and pool | Connection pools, warmup, and speculative execution affect latency | Reuse identical session/config; record settings |
| Cache/memtable state | Newly written data differs from flushed/compacted data | Separate warm/cold-ish runs; document state |
| Concurrent writes | Writes and index maintenance can raise read latency | Measure read-only and mixed loads in separate phases |
| Node placement | Replicas, network, racks, and coordinators affect timing | Use the same cluster and representative topology |
| Tenant skew | Hot tenants drive tail latency | Create separate normal-tenant and hot-tenant cohorts |
| Timeouts/errors | Excluding failed requests makes metrics look artificially "clean" | Report error rate, timeout count, and retries alongside latency |

**Do not accidentally change multiple variables at once** when trying to isolate the effect of an index. For example, changing page size, payload size, and consistency together makes it impossible to tell which factor pushed `p99` up.

## 7. Do Not Look Only at Average Time

Metrics to record for every access path:

- **p50**: typical latency case.
- **p95, p99**: latency of slow requests; critical for SLA-bound APIs.
- **Throughput**: requests/second at a defined concurrency level.
- **Error/timeout rate**: failed or timed-out requests; never omit errors from reports.
- **Rows and bytes/request**: result size and data transfer cost.
- **Pages fetched/request**: number of additional page fetches performed by the driver.
- **CPU, disk I/O, GC, compaction, pending tasks, tombstone/read metrics** on the cluster.
- **Distribution across coordinators and replicas** when hotspots or skew occur.

Suggested reporting table (cells are **placeholders for real measurements**, not benchmark findings):

| Workload | Read path | p50 (ms) | p95 (ms) | p99 (ms) | RPS | Error % | Rows/req | Notes |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| Rare type, normal tenant | Partition key | ... | ... | ... | ... | ... | ... | RF/CL/page size |
| Rare type, normal tenant | SAI + partition | ... | ... | ... | ... | ... | ... | Same key set |
| Common type, normal tenant | Partition key | ... | ... | ... | ... | ... | ... | Same key set |
| Common type, normal tenant | SAI + partition | ... | ... | ... | ... | ... | ... | Same key set |
| Hot tenant | Partition key | ... | ... | ... | ... | ... | ... | Partition size |
| Hot tenant | SAI + partition | ... | ... | ... | ... | ... | ... | Index status/metrics |

If testing concurrency levels 1, 8, 32, and 128, use **separate tables or a concurrency column** so light-load `p99` is never compared with heavy-load `p99`. When reporting throughput, state whether the driver uses blocking or async calls, thread count, target rate, and how **coordinated omission** is controlled (so delayed requests are not dropped from samples). A system with a great `p50` and a high timeout rate cannot be considered fast.

### Client Metrics and Server Metrics Answer Different Questions

**Client-side latency** measures how long the caller waits; it includes network, coordinator, replicas, paging fetches, driver overhead, and potentially Spring mapping. **Server metrics** tell you whether Cassandra internal work is heavy. For example:

- `p99` rises together with read latency and CPU/compaction: inspect node resources, partition size, tombstones, and maintenance.
- Client `p99` rises while server read latency stays flat: inspect network, application thread pools, connection pools, or mapping.
- An indexed query returns few rows yet slows down for a common event type: check selectivity, number of partitions touched, and index metrics for your Cassandra version.

Never infer a single root cause from one metric alone. Correlate request traces, metrics, configuration, data, and repeatability.

## 8. Tracing and Query Path Analysis

You can run representative queries with **tracing** enabled to observe coordinator/replica execution. In `cqlsh`:

```sql
TRACING ON;

SELECT event_id, occurred_at, payload
FROM perf.events_by_tenant_day_type
WHERE tenant_id = 00000000-0000-0000-0000-000000000001
  AND day_bucket = '2026-11-25'
  AND event_type = 'PAYMENT_FAILED';

SELECT event_id, occurred_at, payload
FROM perf.events_by_tenant_day
WHERE tenant_id = 00000000-0000-0000-0000-000000000001
  AND day_bucket = '2026-11-25'
  AND event_type = 'PAYMENT_FAILED';

TRACING OFF;
```

The literals above are **syntax examples only**; replace them with pre-seeded keys. Tracing adds overhead, so enable it only for **a few diagnostic queries**, never for an entire benchmark run. Trace output varies by Cassandra version and index type; treat it as supporting evidence, not a substitute for aggregate metrics.

If a query is rejected due to invalid restrictions or a missing index, fix the CQL/schema or data model. Avoid adding `ALLOW FILTERING` just to make a measurement run: otherwise you may end up comparing a partition-key query against a filtering/scanning mechanism that behaves completely differently.

## 9. Measure Write Cost and Storage Overhead Too

Choosing between a partition-key table and an index cannot rely solely on read latency. Also measure:

**Write amplification.** If the system uses two tables for two access patterns, one event may need to be written in multiple places. Updates/deletes must also propagate to every read table; divergence between tables can occur if a partial write fails.

**Index maintenance.** An index maintains its own structures and can affect write latency, disk usage, compaction, or build/rebuild times. The impact depends on the index type and Cassandra version.

**Storage overhead.** With an extra query-specific table, data is duplicated; with SAI, the index occupies separate disk space. Compare total disk usage, compaction, GC, and operational cost—not just logical row counts.

**Change rate and TTL.** Heavy overwrites, deletes, and short TTLs generate tombstones and can impact both read paths. An `INSERT`-then-`SELECT` benchmark does not fully represent systems with frequent deletes/updates.

You can structure three independent phases:

1. **Read-only:** seed completely, let the environment stabilize, and measure both read paths.
2. **Mixed read/write:** maintain a realistic read/write ratio and re-measure `p95`/`p99`/errors and throughput.
3. **Maintenance/aging:** measure after a period of TTL/deletes/compaction, tracking index and partition sizes.

Never interpret index differences observed while index building or seeding is still running as steady-state behavior.

## 10. When to Choose a Partition-Key Table vs. When to Consider an Index?

| Situation | Usually Suitable Design Direction | What to Verify |
| --- | --- | --- |
| Very frequent query, stable filter conditions, tight SLA | Partition-key table tailored to the exact access pattern | Partition size, number of extra write tables, synchronization cost |
| Many flexible filters on high-selectivity attributes | Consider SAI on supported versions | Selectivity, partition count, valid CQL, tail latency |
| Indexed value appears in nearly every row | Consider another table/bucket design | Does the index still reduce read work? |
| Tenant or bucket creates oversized partitions | Adjust partitioning/time bucketing | Impact on multi-bucket queries and request count |
| Full-text search or complex ranking across many attributes | Evaluate a dedicated search engine if needs exceed CQL's model | Data sync, index lag, operational overhead |
| Multiple fixed access patterns and read-heavy workload | Multiple denormalized tables may fit | Write amplification, cross-table consistency |
| High write volume, strict storage budget | Measure full index maintenance and data replication copies | Write impact, compaction, disk, and read `p99` |

There is no fixed selectivity cutoff (such as "always use an index below 5%") that applies to every system. Partition size, spread of candidate rows, index type, caches, and consistency can change the outcome dramatically.

## 11. Mistakes That Make Benchmarks Unreliable

| Experiment Design Mistake | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| Comparing a cluster-wide index query against a single-partition query | Different access patterns, partition counts, and row counts | Isolate Query C as its own cohort; compare A/B with identical filters |
| Comparing freshly inserted data against aged data | Cache, memtable, and compaction states differ | Finish seeding, stabilize the environment, record conditions |
| Measuring only `session.execute` without consuming all rows | Subsequent pages may not have been fetched | Consume full results or measure each page consistently |
| Reporting only average latency | Hides tail latency | Report `p50/p95/p99`, errors, and timeouts |
| Testing only one small tenant | Misses skew/hot partitions | Include large-tenant and skewed cohorts |
| Not checking whether the index finished building | Early requests behave abnormally or queries fail | Verify index status/readiness before measuring |
| Changing consistency/page size between two queries | Compares two different configurations | Fix configuration; record versions and settings |
| Mocking `CassandraRepository` | Sends no requests to Cassandra | Use a real DB; keep mocks for business-logic unit tests |
| Benchmarking on one node and claiming production readiness | Does not represent replicas/network/failures | Re-test with representative topology, RF, and load |
| Running high load while dropping timed-out requests | Artificially clean statistics | Report errors/timeouts and load level alongside latency |

## 12. Practice Exercises

### Exercise 1 — Baseline Benchmark on Identical Data

Create tables A and B, the SAI index, and 20,000 simulated events written identically to both tables. Build a key list returning a few dozen results per query; verify `event_id` sets match. Measure latency of each path through `CqlSession` with identical page size, consistency, connection pool, and three independent runs. Tabulate `p50/p95/p99`; describe measurement conditions rather than concluding from a single number.

### Exercise 2 — Testing Selectivity

Use data with rare (~1%), medium (~10%), and common (~50%) `event_type` frequencies. Measure A/B and Query C separately. Explain why matching row count and involved partition count matter; correlate results with actual metrics/tracing.

### Exercise 3 — Changing Partitioning

Increase one tenant's event volume many times over other tenants. Compare daily buckets versus hourly buckets; state the number of partitions created, number of queries required to answer "last 7 days," `p99`, and merge cost.

### Exercise 4 — Benchmarking Through Spring Data

Write a repository fragment using `CassandraOperations` or `CqlSession` for both access paths. Time the service layer with Micrometer, compare against the driver baseline, and explain overhead that may come from converters, DTO mapping, serialization, or business logic.

### Exercise 5 — Write Cost

Hold a representative read/write ratio and measure write latency, read `p99`, and storage/compaction metrics for the index approach versus an extra read table. Make a recommendation only with both functional evidence and operational cost.

## 13. Result Reporting Checklist

- [ ] Same access pattern, same logical dataset, and same projection for paths A and B.
- [ ] Verified identical actual row sets, not just identical row counts.
- [ ] Cassandra version, SAI/2i, schema, index readiness, and RF/datacenter are documented.
- [ ] Client configuration (consistency, page size, timeout, retry, pooling) is identical.
- [ ] Warmup is separated, runs are repeated, and workload order is shuffled to reduce bias.
- [ ] `p50/p95/p99`, throughput, concurrency, errors, and timeouts are reported.
- [ ] Partition sizes, selectivity, row/byte counts, and pages fetched are recorded.
- [ ] Server CPU/disk/tombstone/index/compaction metrics were inspected during root-cause analysis.
- [ ] Multi-partition indexed queries were measured separately if the product actually needs them.
- [ ] Write cost, storage, and data consistency overhead were accounted for on denormalized tables.
- [ ] Production performance is not inferred from Mockito, a single node, or tiny datasets.

**Remember:** in **Spring Data Cassandra**, query optimization starts from **query-driven data modeling**. Measuring partition-key access and indexed queries separately using **the same workload, the same results, and the same configuration** reveals the true cost of each read path. Adding measurements of selectivity, partition size, paging, `p99`, cluster metrics, and write costs lets you choose between denormalized tables and indexes based on evidence—rather than assuming "indexes are fast" or "key lookups are always better."
