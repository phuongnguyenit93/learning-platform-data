# Verifying Optimizations with Measurements and Correctness Checks

A change in **Spring Data Cassandra** can make a query faster while silently altering business results. For example, splitting an orders table from one partition per customer into monthly partitions shrinks partition size, yet risks dropping orders when results must cross a month boundary. Narrowing the column list in `SELECT` cuts transferred bytes, yet can leave a mapper missing properties the API relies on. Raising page size reduces round-trips for large reads, yet increases first-page latency and memory usage.

Therefore, **an optimization only succeeds when backed by both reliable measured improvements and proof that required behavior stays correct**. Never treat a gut feeling of "faster" or a single run on a developer laptop as evidence.

This lesson belongs to the **Performance** chapter of the **SPRING_DATA_CASSANDRA** module: accessing Apache Cassandra via entity mapping, repositories, `CassandraTemplate`, and CQL queries; query-driven table design, partition keys, consistency levels, paging, and performance control in a distributed data model. It focuses on establishing baselines, before/after comparisons, real performance measurement, and verifying results on identical datasets.

## 1. Two Sides That Must Be Proven for Every Optimization

Every optimization candidate must answer two independent questions:

1. **How much faster, and under what conditions?** Measure latency, throughput, resource usage, errors, and stability on a representative workload.
2. **Does it still return the exact same business results as before?** Verify row sets, ordering, filters, pagination, consistency semantics, and write/delete side effects.

Suppose an API fetches a customer's 20 newest orders and must preserve these guarantees:

- Return only orders belonging to the target `customer_id`.
- Order by `created_at DESC`; break timestamp ties by `order_id ASC`.
- Never drop or duplicate valid orders on a static dataset.
- Return `order_id`, `created_at`, `status`, and `total_amount` with exact values.
- Paginate cleanly across all data ranges and terminate cleanly when orders are exhausted.
- Honor consistency contracts, update lag bounds, and timeout behavior.

That is the **correctness contract**. If a change intentionally alters one of these properties, document and approve the behavioral change before measuring rather than calling it a behavior-preserving optimization.

| Evidence | Question to Answer | Examples |
|---|---|---|
| Performance metrics | Is it faster and does it handle load better? | `p50/p95/p99`, successful RPS, CPU |
| Functional verification | Are data and ordering still right? | Exact orders, exact pages, no duplicates |
| Operational checks | Is it sustainable under real data/load? | Partition size, tombstones, compaction, retries |

A pretty `p95` chart cannot replace data-correctness checks. Conversely, passing functional tests does not prove latency meets SLOs.

## 2. Running Example: Optimizing a Customer Orders Table

### 2.1. Initial Design

Table `orders_by_customer_v1` serves customer order list queries:

~~~sql
CREATE TABLE orders_by_customer_v1 (
    customer_id uuid,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

CQL:

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_v1
WHERE customer_id = ?
LIMIT 20;
~~~

This fits the read path: one partition per customer with built-in clustering order. Yet a customer can accumulate millions of orders over time. Large or hot partitions drive up processing cost, especially when traffic concentrates on a few heavy customers.

### 2.2. Optimization Hypothesis

Split each customer's orders into UTC monthly buckets:

~~~sql
CREATE TABLE orders_by_customer_v2 (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, order_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

`order_month` is a UTC `YYYY-MM` string, such as `2026-11`. Production can use another representation, provided all writers and readers apply the exact same bucketing rule.

~~~sql
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_v2
WHERE customer_id = ? AND order_month = ?
LIMIT 20;
~~~

**Downside:** the new query reads only one month. An API needing the 20 newest orders across full history must read the current month followed by prior months until 20 items are collected or the retention boundary is reached. If the current month has only 3 orders and the service returns 3 orders and stops, the CQL is valid yet **the API is wrong**.

The new table may shrink per-partition size while increasing CQL calls per request. If a customer still generates massive monthly order volume, a monthly bucket can still grow too large and require another design. This is a hypothesis to measure, not a foregone conclusion.

### 2.3. Invariants When Moving from v1 to v2

- Every order belongs strictly to the bucket computed from `created_at`, independent of host timezone.
- Combining months produces the exact same sequence as `created_at DESC, order_id ASC` in v1.
- No orders are lost at month boundaries, including `23:59:59.999Z` and `00:00:00.000Z`.
- No duplicates appear when stepping across buckets or pages.
- Pagination tokens encode a valid resume position for the next query; native paging state from one monthly CQL query is not a combined token across all months.
- Order status, monetary amounts, and projection sync semantics do not shift unexpectedly.
- If new data arrives asynchronously, enforce bounded lag and reconciliation per the published contract.

~~~mermaid
flowchart LR
    A["Request 20 newest orders"] --> B["Most recent month"]
    B --> C{"Collected 20 orders?"}
    C -->|No| D["Previous month"]
    D --> C
    C -->|Yes or range exhausted| E["Merge in exact order"]
    E --> F["Verify results and page token"]
~~~

When bucketing by **the month of `created_at` itself**, distinct monthly buckets have non-overlapping timestamps, so you can traverse newest-to-oldest month. If you instead shard by `hash(order_id)`, shards overlap in time and require a top-N merge across shards—never sequential concatenation.

## 3. A Baseline Must Describe the Current System

A **baseline** is a reproducible measurement taken before optimizing. It should pinpoint where slowness lives: HTTP, Java mapping, Java Driver, Cassandra coordinator, replicas, tombstones, GC, or disk.

~~~mermaid
flowchart LR
    A["Load generator"] --> B["HTTP API"]
    B --> C["Spring Service"]
    C --> D["Java Driver"]
    D --> E["Cassandra Coordinator"]
    E --> F["Replica / Storage"]
~~~

| Layer | What to Observe | Why |
|---|---|---|
| Client / API | Total latency, RPS, errors/timeouts, response bytes | What callers actually experience |
| Spring Service | Business logic, CQL calls/request, mapping/allocations | Catches fan-out and excess data loading |
| Java Driver | Request latency, retries, timeouts, in-flight, pools | Evaluates the path to the cluster |
| Cassandra | Read/write latency, CPU, GC, disk I/O, tombstones, compaction | Identifies resources and bottlenecks |

Place timers on both the **API path** and the **CQL path**. If v2 issues four queries and merges results, individual CQL latency may drop while API latency rises. Never sum nested timers because outer timers already encompass inner ones.

### 3.1. Metrics to Measure

- **`p50`, `p95`, `p99` latency** per endpoint and query shape.
- **Offered RPS** (sent), **successful RPS** (completed cleanly), and data throughput.
- **Error and timeout rates** over all sent requests, including failures.
- **CPU, heap, GC, network, disk, compaction** on both the application and Cassandra.
- **Queries/request**, partitions read, rows materialized, and response bytes.
- **Hot partitions, partition size distribution, tombstones scanned**, actual read/write rates.
- If using async projections: **projection lag, backlog, retries, mismatches**.
- With multiple replicas: read/write consistency levels, topology, retries/speculative executions.

Measuring `p99` requires adequate sample size. Never infer tail latency from a few dozen requests. Never average separate `p95` numbers to compute an overall `p95`; aggregate compatible distributions or histograms instead.

### 3.2. Baseline Profile Template

~~~yaml
experiment_id: customer-orders-bucketing
scope: customer-orders-list
variant: v1
query_shape: latest-orders-by-customer
dataset:
  customer_count: "<actual count>"
  history_months: "<actual range>"
  skew: "<small/large customer distribution>"
environment:
  cassandra_version: "<actual version>"
  replication_factor: "<actual replica count>"
  local_datacenter: "<actual DC>"
  consistency: "<e.g. LOCAL_QUORUM, if applicable>"
  app_replicas: "<actual instance count>"
traffic:
  offered_rps: "<load levels>"
  request_mix: "<first-page vs. next-page ratio>"
measurement:
  warmup: "<duration>"
  steady_state: "<duration>"
  sample_count: "<sample count>"
acceptance:
  correctness: "all mandatory cases pass"
  p95: "<agreed SLO>"
  p99: "<agreed SLO>"
  errors: "<error budget>"
~~~

This is an **experiment documentation template**, not benchmark results or fixed settings to copy across systems.

## 4. Controlling Variables in Comparisons

Two variants are directly comparable only when workload and all other factors match.

### 4.1. Hold Constant or Document Thoroughly

- Cassandra, Spring Data Cassandra, Java Driver, and JVM versions.
- Node count, replication factor, topology, consistency level, and timeouts.
- CPU, memory, disk, network, and application instances.
- Read/write ratio, request mix, page size, filters, and response payloads.
- Customer count, order-count distribution, partition sizes, tombstones, and TTLs.
- Background load, repairs, compaction, backups, cache state, and warmup.
- Test duration, sample size, and load-generation algorithm.

Never change consistency level and schema simultaneously when isolating the benefit of a new schema. `LOCAL_ONE` on v2 versus `LOCAL_QUORUM` on v1 compares two configurations with different semantics.

### 4.2. Datasets Must Have Realistic Distributions

| Data Cohort | Why Needed |
|---|---|
| Customers with 0–10 orders | Lightweight read path, bulk of typical workload |
| Customers with tens of thousands of orders | Large partitions, multi-page traversal |
| Customers with huge order volume in one month | Tests whether a monthly bucket still runs hot |
| Consecutive empty months | Catches premature stop bugs across empty buckets |
| Orders on month boundaries | Verifies UTC bucket computation |
| Two orders with identical timestamps | Catches broken tie-break ordering |
| Updated or deleted orders | Tests projections and tombstones |
| Older data with TTL | Mirrors production aging state |
| Deep pages and first pages | Separates cursor performance |

A 1-million-row dataset spread uniformly across customers does not represent systems with hot keys. Cassandra is sensitive to partition key distribution and partition size. Seed data ahead of time, note compaction/cache state, and then run steady-state tests.

### 4.3. A Single Container Does Not Represent a Production Cluster

Single-node Cassandra via Testcontainers is great for testing schemas, mapping, CQL, and paging. Yet it cannot prove performance under multi-replica quorums, network hops, consistency levels, repairs, GC, and distributed compaction. To draw production conclusions, test on an environment with representative topology and load distribution.

## 5. Designing Workloads to Avoid Measurement Errors

### 5.1. Closed-Loop vs. Open-Loop

**Closed-loop:** each client sends the next request only after the previous one finishes. When the app slows down, send rate drops automatically. Reporting only successful latency easily masks overload.

**Open-loop / arrival-rate:** generates requests at a predetermined schedule and tracks every arriving request, including backlogs, timeouts, and drops. Requires sufficient load-generator capacity so the generator itself never bottlenecks. Avoids *coordinated omission*, which makes tail latency look artificially low.

**Concurrency** (simultaneous in-flight requests) is not synonymous with RPS. Raising concurrency can push throughput up to saturation, after which `p99` and errors spike sharply.

### 5.2. Phases of a Benchmark Run

1. **Warmup:** bring JVM/JIT, sessions, prepared statements, pools, and caches into the target measurement state.
2. **Steady state:** capture latency, errors, RPS, and resources under constant traffic.
3. **Step-load:** step offered RPS upward to expose saturation knees, backlogs, and tail latency.
4. **Recovery:** drop load back down and verify recovery of queues and compaction.

Exclude warmup samples from steady-state results. Run multiple trials using A–B–A–B ordering or controlled canary splits to reduce drift from time, compaction, or caches. If v1 and v2 share hardware, note that they can contend for CPU, disk, and cache.

## 6. Measuring the Right Request Scope in Spring Data Cassandra

An endpoint may authenticate, pick buckets, execute multiple CQL queries, map rows to DTOs, mint a token, and serialize JSON. Timing only `session.execute` misses materialization overhead and follow-up queries.

Instrumentation example for a v1 query using Java Driver and Micrometer:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

public final class RecentOrderReader {
    private final CqlSession session;
    private final MeterRegistry registry;
    private final PreparedStatement query;

    public RecentOrderReader(CqlSession session, MeterRegistry registry) {
        this.session = session;
        this.registry = registry;
        this.query = session.prepare("""
            SELECT order_id, created_at, status, total_amount
            FROM orders_by_customer_v1
            WHERE customer_id = ? LIMIT 20
            """);
    }

    public List<UUID> listOrderIds(UUID customerId) {
        Timer.Sample sample = Timer.start(registry);
        try {
            BoundStatement bound = query.bind(customerId)
                .setPageSize(20);
            ResultSet result = session.execute(bound);

            List<UUID> ids = new ArrayList<>();
            for (var row : result) {
                ids.add(row.getUuid("order_id"));
            }
            return ids;
        } finally {
            sample.stop(registry.timer(
                "customer_orders_query_duration",
                "variant", "v1",
                "operation", "recent_orders"));
        }
    }
}
~~~

This is an **instrumentation example** returning only IDs for brevity; a production API must return all committed fields. The timer stops after all rows from the query are read. For async or reactive streams, stop the timer when the task/stream completes; stopping right after creating a future or publisher yields fake numbers.

Never add `customer_id` or `order_id` as metric tags due to unbounded cardinality. Use bounded tags like variant, query class, outcome, and size buckets.

### 6.1. Page Size Is Not Total Row Limit

`LIMIT 20` caps total CQL rows; `setPageSize(20)` hints target page size. The Java Driver may fetch subsequent pages when iterating or calling `ResultSet.all()`. Measure actual pages fetched, rows read, and rows returned by the API.

In Spring Data Cassandra, choosing repositories, `CassandraTemplate`, or `CqlSession` shapes how queries, mapping, and pagination run. Never assume `Page` provides a free total count as in relational databases; if the API needs no total count, evaluate `Slice` or continuation tokens supported by your version.

### 6.2. Explaining Metrics with Tracing and Storage Telemetry

If `p99` is high while app CPU is low, inspect driver timeouts, coordinators, network, disk, and Cassandra metrics. If API `p99` is high while driver latency is low, inspect mapping, bucket merging, JSON serialization, allocations, and GC. If tombstones scanned are high, check TTLs, deletes, compaction, and query patterns.

Use CQL tracing selectively to diagnose representative queries, noting tracing adds overhead—never enable it on all production traffic for benchmarking. Exact metric names depend on Cassandra version and exporter setup; verify them in your real environment.

## 7. Building an Oracle to Verify Correctness

An **oracle** provides the expected output. When optimizing databases, keep the oracle as independent as possible from whatever is changing.

Three complementary options:

1. **Verified v1 implementation:** read both v1 and v2 over a static dataset, normalize into identical DTOs, and compare field-by-field in exact order.
2. **Canonical data source:** compare each order against the authoritative business source, avoiding cases where v1 was already buggy and v2 merely copies the bug.
3. **Independent invariants:** check every row belongs to the right customer and UTC bucket, has no duplicate order IDs, preserves exact ordering, and fills pages accurately.

If you change both the query and the converter at once, two Java read paths can fail identically. Add **direct CQL readbacks** or test-owned fixtures independent of the write path under verification.

### 7.1. Define "Identical Results" Explicitly

| Property | Contract | Required Assertion |
|---|---|---|
| Scope | Exact `customer_id` and filters | No cross-customer leakage |
| Row set | No missing/extra rows on static data | Compare full primary keys |
| Ordering | `created_at DESC, order_id ASC` | Compare lists position-by-position |
| Fields | Displayed fields match exactly | Compare field-by-field |
| Pagination | Concatenating all pages equals full result | No duplicates, no skips |
| Nulls and types | Matches mapper contract | Timestamps, decimals, nulls |
| Updates | No stale reads beyond SLA | Compare against canonical version/status |
| Errors | Never silently convert errors into empty lists | Assert status/error semantics |

Never use `Set` when order matters, as sets hide ordering bugs and quietly deduplicate before assertions notice. Never compare counts alone; two lists can share the same size while missing two different orders.

### 7.2. Choose Data State Appropriate to the Test

v1/v2 comparisons can diverge if writes happen concurrently while reading both tables. To verify bucketing and paging logic, use an **immutable fixture** or a reconciled snapshot. If the system allows eventual consistency, write dedicated tests for lag SLAs—never mix sync lag with query-algorithm bugs.

For datasets with TTLs, timestamps, and continuous updates, record the test timestamp and expiration rules. Never compare a row before TTL expiration against a row after TTL expiration and conclude the optimization lost data.

## 8. Example: Verifying a List Crossing Month Boundaries

Suppose one customer has the following orders:

| Order | UTC Timestamp | Bucket | Position |
|---|---|---|---:|
| O6 | 2026-12-01 09:00:00.000 | 2026-12 | 1 |
| O5 | 2026-11-30 21:00:00.000 | 2026-11 | 2 |
| O4 | 2026-11-30 20:00:00.000 | 2026-11 | 3 |
| O3 | 2026-11-01 08:00:00.000 | 2026-11 | 4 |
| O2 | 2026-10-31 23:00:00.000 | 2026-10 | 5 |
| O1 | 2026-10-01 11:00:00.000 | 2026-10 | 6 |

With `size=4`, the right result is O6, O5, O4, O3. Reading only December leaves v2 short. With `size=5`, v2 must keep reading into October. A customer with zero orders in November may still have orders in October: reader logic must distinguish an **empty bucket** from **end of history**.

### 8.1. Java Comparator and Assertions

After normalizing rows from both read paths into DTOs:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Comparator;
import java.util.List;
import java.util.UUID;

record OrderView(
    UUID orderId,
    Instant createdAt,
    String status,
    BigDecimal totalAmount
) {}

Comparator<OrderView> orderComparator =
    Comparator.comparing(OrderView::createdAt)
        .reversed()
        .thenComparing(OrderView::orderId);

List<OrderView> expected = legacy.stream()
    .sorted(orderComparator)
    .toList();

assertThat(bucketed).containsExactlyElementsOf(expected);

assertThat(bucketed.stream()
    .map(OrderView::orderId)
    .distinct()
    .count())
    .isEqualTo(bucketed.size());
~~~

This snippet sits inside a test where `legacy` and `bucketed` are populated `List<OrderView>`, `assertThat` comes from AssertJ, and Java supports records. `containsExactlyElementsOf` checks both values and exact ordering.

Also assert that every `orderId` belongs to the target customer and `status`/`totalAmount` match the canonical source. For CQL `timestamp`, note Cassandra stores millisecond precision; avoid comparing arbitrary-nanosecond `Instant` values without defining truncation/rounding. For `BigDecimal`, define business scale/comparison rules rather than converting to `double` and hiding precision drift.

### 8.2. Right Buckets, Wrong Paging Algorithm

You cannot naively take the 20 newest rows per month and merge casually, especially when returning 20 rows across **all history** with filters. If filters discard many rows, the reader must continue fetching earlier months until enough valid records satisfy the contract.

With monthly buckets by order creation time, sorted monthly slices can be concatenated newest-to-oldest because later months strictly precede earlier months in descending order. If you switch to sharding by hashed order ID, shards overlap in time; you must then run a **k-way merge** using the comparator instead of concatenating shards sequentially.

### 8.3. Testing Time Boundaries and Duplicate Keys

Specifically test:

- `2026-10-31T23:59:59.999Z` falls into October.
- `2026-11-01T00:00:00.000Z` falls into November.
- Two orders sharing `created_at` still sort deterministically by `order_id ASC`.
- One `order_id` never appears in two buckets unless a sync bug occurred.
- Changing a primary-key column in a projection table requires deleting the old key and inserting the new key—not updating a primary key column in place.

If the app computes months in the user's timezone rather than UTC, orders can shift buckets depending on where code runs. Enforce one consistent timezone policy and test it explicitly.

## 9. Verifying Paging: Page One Correctness Is Not Enough

### 9.1. Composite Token Across Multiple Buckets

Cassandra paging state belongs to a single query and parameter set. In v1, one request may read one partition; in v2, spanning months means **multiple queries**.

The API token may need to encode:

- Current bucket.
- Paging state for the query on that bucket (if any remains).
- Last returned key position and month-transition state.
- Query version, filters, and page size (or metadata to reject mismatched token reuse).
- Data needed to prevent duplicate rows upon token replay per contract.

Never pass `order_month = '2026-12'`'s paging state to a query for `order_month = '2026-11'`. When encoding client-facing tokens, protect integrity against tampering and avoid leaking unnecessary internals.

### 9.2. Test Through at Least Three Pages

Given six orders O6…O1 with `page size=2`:

| Page | Expected | Bugs Caught |
|---|---|---|
| 1 | O6, O5 | Crosses from December into November |
| 2 | O4, O3 | Resumes at exact position within November |
| 3 | O2, O1 | Advances into October |
| 4 | Empty | End of data; token does not loop |

Concatenate all pages into one list and compare against the sorted oracle. Assert zero duplicate `order_id`s, zero missing items, and that next-page tokens never repeat an earlier token into an infinite loop. Add edge cases where a page ends exactly on a bucket boundary, consecutive empty buckets, empty customers, and tiny/large page sizes.

### 9.3. Under Concurrent Writes

Cassandra does not provide snapshot isolation across a sequence of multi-partition paging queries. If new orders are inserted or deleted between page 1 and page 2, results may differ from a static fixture.

Separate two contracts:

- **Static fixture:** concatenating all pages yields exact full results and ordering.
- **Concurrent writes:** use keyset cursors, snapshots/versioning, or explicitly documented semantics; never claim all pages form a single atomic snapshot unless a real mechanism provides it.

With keyset cursors on `(created_at, order_id)`, implement CQL predicates matching clustering keys and partition bounds, handling bucket rollovers, updates/deletes, and token idempotency. Never assume a multi-month keyset predicate acts like a single global key.

## 10. Reconciliation When Writing and Syncing Multiple Tables

If v2 is built as a parallel projection alongside v1 or a canonical table, test the **data synchronization pipeline**. A logically sound v2 query still returns wrong data if backfill misses rows or consumers lag behind events.

| Discrepancy | Where to Investigate |
|---|---|
| Missing new orders | Backfill gaps, event lag, wrong bucket |
| Deleted orders still visible | Delete missed projection, mismatched TTLs |
| Stale status | Stale events, out-of-order delivery, dropped updates |
| Duplicate logical orders | Unstable `created_at` key or written to two buckets |
| Missing orders from prior month | Reader stops early when first bucket is empty |
| Deep pages slower | Multi-bucket fan-out, more CQL calls/request |

### 10.1. Backfills Must Have Zero Data Gaps

Typical rollout flow:

~~~mermaid
flowchart TD
    A["Create v2 schema"] --> B["Start durable change capture"]
    B --> C["Checkpoint-based backfill"]
    C --> D["Replay changes during backfill window"]
    D --> E["Reconcile against canonical data"]
    E -->|Discrepancies remain| F["Fix and re-verify"]
    F --> E
    E -->|Checks pass| G["Shadow read / v2 canary"]
    G --> H["Measure correctness + latency"]
~~~

Change capture must cover everything from the backfill snapshot timestamp until replay finishes; otherwise in-flight updates get lost. **Dual writes** across two repositories do not provide cross-table/cross-partition ACID transactions. Build durable, idempotent retries and reconciliation.

### 10.2. Versioning and Event Ordering

Storing a `version` column in canonical/projection rows aids diagnostics, yet adding a version column alone does not stop Cassandra from overwriting newer data with older events. Enforce per-order-ID ordering guards or run a reconciler converging toward the canonical source.

Test at least: duplicate delivery of the same event; v8 arriving before v7; worker crash between two mutations; timeout where the write actually succeeded; pending old deletes; canonical advancing to v9 while reconciling v8.

### 10.3. Bounded Projection Lag

If the contract specifies eventual consistency within a published bound, tests should verify:

1. Canonical table write succeeded.
2. Projection may lag temporarily.
3. Within the SLA deadline, the projection converges.
4. On timeout, errors are logged/retried and routed to reconciliation.
5. Persistent mismatches never slip past merely because the test stopped waiting.

Use deadline-bounded polling with concurrency caps instead of fixed `sleep` calls that assume success.

## 11. Consistency Level Does Not Automatically Fix Cross-Table Divergence

Consistency level (CL) governs replica acknowledgments for **each individual operation**. It does not synchronize two projections with different keys or tables.

- When comparing v1 and v2, keep CL identical to isolate schema/query effects.
- When changing CL is the experiment itself, measure both latency and availability/semantic changes separately.
- With `RF=3` in a local DC, `LOCAL_QUORUM` normally requires a majority of replicas in that DC; at `RF=1`, behavior and cost differ completely.
- Multi-partition reads are not atomic snapshots.
- `LOGGED BATCH` does not provide cross-partition read isolation or business rollback.
- Client timeouts leave unknown outcomes rather than proving write failure. Retries must preserve idempotency keys, inspect existing state, and avoid duplicating logical rows.

When reporting `p95/p99`, if timed-out requests are excluded from successful latencies, always show error/timeout rates **right beside them** so dropping the slowest failures never creates fake improvements.

## 12. Essential Regression Test Matrix

| ID | Dataset or Stimulus | Assertion |
|---|---|---|
| C01 | Orders only in current month | v1 and v2 return identical list |
| C02 | Current month has fewer rows than page size | Reads prior months until full |
| C03 | Empty months present | Does not stop prematurely |
| C04 | Orders at last/first second of month | Exact UTC bucketing |
| C05 | Two orders with identical timestamp | Deterministic `order_id ASC` tie-break |
| C06 | Orders across two customers | No cross-partition bleed |
| C07 | Page ends exactly at bucket boundary | Token advances cleanly to next bucket |
| C08 | Page spans multiple buckets | No missing or duplicate orders |
| C09 | Customer with zero orders | Empty result, no infinite loop |
| C10 | `status` update | Converges with canonical source |
| C11 | Delete / TTL expiration | Expired/deleted rows never returned |
| C12 | Replay event v7 after v8 | Never regresses state to v7 |
| C13 | Static dataset | Concatenating all pages matches oracle |
| C14 | Concurrent writes | Honors published paging contract |
| C15 | Nulls, decimals, timestamps | Mapper preserves exact values |
| C16 | Timeouts / retries | Logs errors properly without duplicate orders |
| C17 | Very large / hot partition | Also measure tail latency and fan-out |
| C18 | Deep page across many months | Maintains valid cursor |
| C19 | Re-running backfill | Produces zero duplicates |
| C20 | CQL missing partition key | Never masks bad schema with `ALLOW FILTERING` |

### 12.1. Appropriate Test Layers

**Unit tests:** UTC bucket calculation, comparators, result merging, token encoding/decoding, next-month calculation.

**Integration tests against real Cassandra:** repositories/`CassandraTemplate`, composite keys, CQL, paging, static/UDT/TTL features where relevant, backfills, and driver readbacks. Testcontainers Cassandra fits these checks well.

**Load/soak tests on representative topology:** measure tail latency, throughput, GC, storage, compaction, hot partitions, concurrency, and recovery. Never substitute CI container latency for production cluster evidence.

### 12.2. Property-Based Testing

Beyond static fixtures, generate many small order sets with random months, duplicate timestamps, and empty buckets; assert:

- Concatenating all v2 pages matches the sorted oracle.
- Changing page size never changes the full ordered list.
- Inserting a new order newer than all existing orders places it first.
- Re-running backfill twice does not increase logical row count.
- Shifting every order's month while keeping relative timestamps preserves relative order.

Property-based tests catch unexpected edge cases, yet CQL integration tests remain mandatory because Java simulators do not fully replicate Cassandra semantics.

## 13. Reading Benchmark Results and Making Decisions

Suppose a **synthetic illustrative table** (not measured Cassandra numbers) compares both designs at 1,000 offered requests per second:

| Metric | v1 | v2 | Meaning |
|---|---:|---:|---|
| HTTP `p50` | 62 ms | 48 ms | v2 is faster at median |
| HTTP `p95` | 210 ms | 145 ms | v2 drops by ~31% |
| HTTP `p99` | 480 ms | 670 ms | **v2 tail latency regressed** |
| Errors + timeouts | 0.2% | 1.1% | v2 fails more requests |
| Avg CQL / request | 1.0 | 2.9 | Multi-bucket fan-out |
| Successful RPS | 998 | 989 | Useful throughput dropped |
| Page correctness failures | 0 | 4 | v2 fails correctness gate |

You cannot say "v2 is better" merely because `p95` dropped. By this table, v2 **is not ready for production**: `p99` worsened, error rate climbed, and several paging tests failed.

### 13.1. Calculating Percentage Improvement

For latency, percentage reduction is computed as:

\[
\text{Latency reduction} = \frac{L_{\mathrm{before}} - L_{\mathrm{after}}}{L_{\mathrm{before}}} \times 100\%
\]

For example, `p95` dropping from 210 ms to 145 ms:

\[
\frac{210 - 145}{210} \times 100\% \approx 30.95\%
\]

This number is meaningful only under identical load, sampling, and query contracts. A 3% shift amid 10% run-to-run variance is insufficient evidence for a decision.

### 13.2. Context That Must Accompany Percentiles

- **Sample count and trial count:** never claim `p99` stability from tiny samples.
- **Cross-run variance:** median across runs, spread/variance, or appropriate confidence intervals.
- **Error rates:** report successful latency separately alongside timeout and error rates—never hide failures by counting only requests that finished in time.
- **Load level:** `p95` at 100 RPS proves nothing about handling 1,000 RPS.
- **Customer cohorts:** multi-million-order customers can regress even while overall `p50` improves.
- **Total work:** queries/partitions/pages per request and projection update overhead.
- **Test limitations:** topology differences, caches, compaction, background load, or unrepresentative datasets.

Never average group `p95` values arithmetically to claim a global `p95`. Aggregate compatible distributions or histograms when an overall percentile is needed.

### 13.3. Comparing Performance Across Multiple Load Levels

A candidate that looks great at low load may saturate early because CQL calls/request increased. Tabulate results across offered RPS steps—for instance 100, 300, 600, 1,000—and compare:

- Tail latency at each step.
- Successful throughput and queued/waiting requests.
- Rate at which timeouts climb near saturation.
- Recovery time after a high-load interval.
- Changes in partition size, tombstones, CPU, GC, disk, and compaction.

These steps are examples, not standards; pick levels matching expected load and load-generator capacity.

## 14. Set Acceptance Criteria Before Running Benchmarks

Waiting until pretty numbers appear before picking thresholds tempts teams into moving the goalposts. Lock in **guardrails** beforehand.

Illustrative example criteria:

~~~text
Correctness:
  - 100% of mandatory regression tests pass on static fixtures
  - Zero key, ordering, field, filter, or paging errors
  - All backfill/projection mismatches resolved within SLA
  - Duplicate/out-of-order events never regress state
  - Zero logical duplicates after retries/backfills

Performance, at identical offered load:
  - HTTP p95 reduced by at least 15%
  - HTTP p99 increases by no more than 5%
  - Successful RPS does not drop
  - Error/timeout rate stays within budget
  - CPU, heap, disk, and compaction stay within acceptable limits

Operations:
  - Dashboards and alerts ready
  - Read rollback path to v1 ready
  - Repair mechanism ready for lagged/divergent projections
  - Incident owner and playbook assigned
~~~

The 15% and 5% numbers only **illustrate how to write criteria**—never apply them mechanically to every system. Payments, financial reporting, or critical user records may demand stricter correctness gates.

### 14.1. Hard Gates vs. Evaluable Trade-Offs

**Hard gates:** wrong customer data, missing orders, duplicates, broken pagination, lost updates, wrong amounts, or errors breaching mandatory SLAs. Never trade latency gains against these failures.

**Evaluable trade-offs:** extra disk or mutation count to cut read latency; slightly higher CPU to lower `p99`; reading more buckets to avoid oversized partitions. Every trade-off needs measurements and an operational budget.

**Example:** adding a new projection table doubles write amplification while cutting read `p95` substantially. That may pay off for heavily read-skewed apps, provided you measure write rate, compaction, storage, and projection sync cost before committing.

## 15. Smaller Optimizations: Shrinking Read Data and Controlling Mappers

Schema changes are not always necessary. Before introducing a new table, test a narrower optimization.

### 15.1. `SELECT *` vs. Selecting Strictly Needed Columns

~~~sql
-- Option A: return all columns
SELECT *
FROM orders_by_customer_v1
WHERE customer_id = ?
LIMIT 20;

-- Option B: return only columns needed by the list view
SELECT order_id, created_at, status, total_amount
FROM orders_by_customer_v1
WHERE customer_id = ?
LIMIT 20;
~~~

Hypothesis: Option B cuts transferred bytes and mapping cost when the table carries heavy payloads unused by the list screen.

Measure **response bytes, mapping CPU, allocations, and API latency**, while verifying the API still returns all four required fields. Never load a partial-column entity and pass it blindly to `repository.save(entity)`: depending on write path and null/unset handling, unloaded columns can be overwritten. Dedicated read DTOs or query projections protect contracts much more cleanly.

### 15.2. Repositories, `CassandraTemplate`, and `CqlSession`

These three access paths can emit different CQL and mapping behavior:

- `CassandraRepository` fits primary-key lookups and well-defined query methods.
- `CassandraTemplate` works well for controlled queries, inserts, and updates.
- `CqlSession` with prepared statements offers direct control over CQL, page size, CL, and data conversion.

When prototyping replacing a repository with direct driver calls, hold query shape, dataset, returned fields, and concurrency constant to isolate mapping cost. Changing schema, CL, DTOs, and thread counts together obscures which change helped or broke things.

With Cassandra, even a cleanly named repository method must have its emitted CQL inspected. Never "fix" a bad partition-key query with `ALLOW FILTERING` on large datasets. Define the business query first, then design tables and keys to serve it.

## 16. Shadow Reads and Canaries for Schema-Changing Optimizations

Roll out data-affecting optimizations incrementally to contain risk.

### 16.1. Shadow Reads

On a small percentage of traffic, keep serving the v1 response while reading v2 asynchronously to **compare outside the critical response path**.

Metrics to record:

- `shadow_mismatch_total` broken down by missing, extra, value, order, paging, and stale.
- `shadow_compare_duration` and query counts dedicated to shadow traffic.
- Mismatch distribution across customer cohorts, buckets, and query classes.
- Lag between canonical source and projection for async updates.

Shadow reads consume extra load and warm caches, so cap concurrency and annotate performance comparisons accordingly. Never shadow 100% of production traffic without explicit CPU/disk headroom.

Mismatches observed while data is actively changing must be classified by timestamp/version; do not automatically blame v2 if two reads saw different moments in time. Equally, never invoke eventual consistency as an excuse to ignore persistent mismatches indefinitely.

### 16.2. Canary Steps

1. Deploy schema, durable writer/change capture, and backfill.
2. Reconcile data to ensure zero gaps between snapshot and live update stream.
3. Run the regression suite on real Cassandra, including month boundaries and deep pages.
4. Enable controlled shadow reads and log mismatches.
5. Route a small percentage of live reads to v2; watch `p95/p99`, errors, RPS, CQL/request, compaction, and lag.
6. Ramp traffic once correctness and guardrails pass across sufficient samples.
7. If regressions appear, flip reads back to v1, diagnose root cause, and fix data/logic before retrying.
8. Retire legacy tables/read paths only after an observation period and clear recovery plan.

A feature-flag rollback only switches the **read path**. It does not repair corrupt writes in v2 or the canonical table, so maintain playbooks for projection and checkpoint recovery.

### 16.3. Canary Decision Table

| State | Action |
|---|---|
| Any correctness failure | Halt rollout; fix and re-verify |
| Correctness passes, both `p95`/`p99` rise | Roll back or investigate further |
| `p95` drops yet `p99` nears threshold | Hold canary small; collect more samples |
| Mismatches rise alongside projection lag | Check backfill, consumer, replay, and ordering |
| Failures affect only hot customers | Inspect bucket sizes, fan-out, and pagination |
| All guardrails pass across repeated runs | Advance canary per rollout plan |

## 17. Common Reasoning Traps

### "Faster Once Is Enough"

A single fast run can reflect caches, JIT, finished repairs/compaction, or shifted background load. Run repeated trials and document conditions.

### "Lower `p50` or Average Means a Good Optimization"

Users feel `p95/p99` and timeouts acutely. Tail latency can worsen even while average latency falls.

### "Same `COUNT` Means Two Tables Match"

Two tables with 1,000 rows each can hold completely different IDs. Verify keys, fields, ordering, and paging; checksums are only supporting checks.

### "Valid CQL Means a Correct API"

The service can still merge buckets wrongly, map DTOs wrongly, cache wrongly, or mint broken continuation tokens. Test up to the full API response contract.

### "Larger Page Size Is Always Faster"

Larger pages cut round-trips for bulk reads yet slow down first pages and consume more memory and bandwidth. Measure what users actually need.

### "Large Batches Speed Up Bulk Writes"

CQL batches carry specific mutation-application guarantees rather than serving as a cross-partition bulk-write accelerator. Large batches overload coordinators and the batchlog.

### "High CL Prevents Two Tables from Diverging"

Consistency level governs individual reads/writes per replica—it does not synchronize separate projections or create multi-table atomic transactions.

### "A Version Column Automatically Blocks Stale Events"

A `version` column aids inspection but does not stop last-write-wins overwrites on its own. Enforce ordering guards or deterministic reconciliation.

### "A Single-Node Container Proves Production Performance"

Containers validate schema and mapping integration tests. Measuring production tail latency requires representative topology, load, and data.

### "Dropping Timed-Out Requests Makes `p99` More Accurate"

Doing so hides the worst tail failures. Always report successful latency, timeout/error rates, offered throughput, and achieved throughput together.

## 18. Reproducible Report Template

~~~text
Experiment name: customer-orders-bucketing

Behavior to preserve:
  - 20 newest orders sorted by created_at DESC, order_id ASC
  - No missing/duplicate items and exact committed fields
  - Pagination traverses full stable history cleanly

Baseline:
  - v1 schema and exact CQL
  - Environment record: CL, RF, driver, dataset, traffic mix
  - API + CQL p50/p95/p99, errors, RPS, CPU, disk, bytes

Candidate:
  - v2 schema, bucketing algorithm, and token design
  - Backfill / change capture / reconciliation
  - Identical load generation and measurement method

Correctness:
  - Pass/fail per test, oracle, fixtures, mismatches
  - TTL, delete, concurrency, and event-replay handling
  - Cases where eventual consistency applies

Performance:
  - Before/after table across load levels
  - Queries/request, partition sizes, tombstones, compaction
  - Multi-run statistics and confidence bounds

Decision:
  - Go / No-Go / Needs further measurement
  - Which thresholds passed, which failed
  - Canary plan, monitoring, rollback, and owner
~~~

Archive load-generator scripts, seed fixtures, dashboards, and raw histograms so others can reproduce the experiment. The main report should interpret decisions and limits rather than merely pasting charts.

## 19. Applied Exercise

A team reports that `p95` on the order-list endpoint dropped from **220 ms to 140 ms** after changing partitioning from customer to customer + month. They tested at `RF=1` with 100 customers, each having 50 orders in the current month, zero orders in prior months, no second-page checks, and verified only first-page counts. At the same time, they changed consistency level from `LOCAL_QUORUM` to `LOCAL_ONE`.

**Tasks:**

1. Identify four flaws that leave the "better optimization" conclusion unsupported.
2. Design test data covering empty months, month boundaries, and two orders sharing a timestamp.
3. Explain how to verify that concatenating all v2 pages matches the oracle's full ordering.
4. Pick metrics to catch fan-out, tail latency, timeouts, tombstones, and write cost.
5. Explain why `RF=1` results do not represent `RF=3` directly.
6. If `p95` drops 25% while `p99` climbs 40%, errors increase, and one case drops an order, what is your decision?

**Self-check hints:** The workload is unrepresentative because it never crosses older buckets; CL was changed simultaneously; `RF=1` skips replication/quorum behavior; pagination and full data reconciliation were omitted. Use frozen multi-month fixtures checking keys, ordering, and fields across every page. If orders go missing or guardrails fail, **do not expand the canary**, no matter how good `p95` looks.

## 20. Checklist Before Concluding an Optimization

- [ ] Query pattern, partition/clustering keys, mapping, and measured bottlenecks are identified.
- [ ] Baseline records environment, workload, dataset, consistency level, warmup, and measurement method.
- [ ] `p50/p95/p99`, offered/successful RPS, errors/timeouts, and resource metrics are captured.
- [ ] Multiple runs or variance-reduction controls are used; never conclude from one small run.
- [ ] Oracles, fixtures, field-by-field assertions, ordering, duplicate checks, and all pages are verified.
- [ ] Bucket boundaries, hot partitions, deep pages, TTL/deletes, retries, and out-of-order events are tested.
- [ ] Effects of schema, CL, DTO/mapping, and concurrency are isolated cleanly.
- [ ] If adding tables, backfill, lag, reconciliation, and write amplification have been verified.
- [ ] Guardrails, canary steps, dashboards, rollback path, and owners are in place.
- [ ] Final decision rests on **both measurements and correctness**.

---

## Summary

Optimizing Spring Data Cassandra goes beyond writing a shorter CQL string. Query-driven table design, partition keys, clustering order, paging, and consistency levels govern both speed and data semantics. Repositories, `CassandraTemplate`, and the Java Driver provide access mechanisms; proving a change is genuinely better remains the engineering team's responsibility.

A trustworthy workflow is **define the contract → build a baseline → isolate one change → measure on a representative workload → reconcile data and pagination → evaluate tail latency and errors → canary with rollback**. Only when both sides of verification pass does an optimization deliver real value.

**Reference material for implementation verification:** Apache Cassandra Documentation on data modeling, partition/clustering keys, consistency levels, tombstones, compaction, and query tracing; Spring Data for Apache Cassandra Reference on entity mapping, repositories, `CassandraTemplate`, and paging; DataStax Java Driver Documentation on prepared statements, paging, execution, and metrics; Micrometer Documentation on `Timer` and percentiles/histograms; Testcontainers Cassandra module. Verify APIs and configuration against your project's actual dependency versions.
