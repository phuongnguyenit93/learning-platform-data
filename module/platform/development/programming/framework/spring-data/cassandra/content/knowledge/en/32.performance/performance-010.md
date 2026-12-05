# Measuring with a Representative Data Model, Topology, and Load Distribution

**Chapter: Performance — Spring Data Cassandra**

A test can report **50,000 queries/second** on Cassandra while the real system still suffers high latency or timeouts if the benchmark uses uniformly distributed partition keys, tiny tables, a single node co-located with the app, and single-row reads. In production, traffic may concentrate on a small set of partitions, traverse multiple pages, write concurrently with compaction, and require `LOCAL_QUORUM` across multiple replicas.

For **Spring Data Cassandra**, performance comes from the alignment of **query-driven data modeling**, entity/repository/`CassandraTemplate` configuration, CQL queries, partition keys, consistency, paging, Java Driver tuning, cluster topology, and real user behavior. For benchmark numbers to mean anything, keep those factors close enough to the workload you must serve.

This lesson explains how to **design a reproducible benchmark**, from hypotheses and sample data through load shaping, metric collection, and conclusions. The goal is not chasing a single headline throughput figure, but **knowing how the system behaves under expected load and data**.

## 1. Learning Objectives

After this lesson, you will be able to:

- Identify the **schema and partition** properties that must be preserved when generating benchmark datasets: partition count, rows/partition, row size, skew, TTL, tombstones, and data age.
- Configure a test cluster whose **topology, replication factor, local datacenter, consistency, and network** match the performance question being asked.
- Simulate read/write ratios, query mixes, page sizes, concurrency, arrival rates, and bursts; distinguish offered load from achieved throughput.
- Measure latency from the Spring Data caller's perspective and correlate it with Java Driver and Cassandra metrics.
- Spot hot partitions, retry amplification, client bottlenecks, coordinated omission, and false conclusions from single-node Cassandra runs.
- Design single-variable experiments and document run conditions so benchmark runs remain comparable.

## 2. "Representative" of What?

A benchmark needs to answer a clearly scoped question, such as:

> At 1,500 requests/second, an 85/15 read/write ratio, and a dataset where 5% of customers are highly active, can the application keep read `p99` under 200 ms and error rate below 0.1% at `LOCAL_QUORUM`?

That is a **testable hypothesis**. "How fast is Cassandra?" is too vague to guide schema design, data generation, or result interpretation.

The three pillars of a benchmark are:

| Pillar | What to Reproduce | How Results Skew If Done Wrong |
|---|---|---|
| **Data model** | Schema, query shape, partition keys, clustering, rows/partition, row size, tombstones, TTL | Tiny tables and uniform partitions mask expensive queries, hotspots, and compaction |
| **System topology** | Node count, DC/rack/AZ, RF, consistency, CPU/RAM/disk/network, client placement | A single local node cannot represent quorum latency or degraded-replica behavior |
| **Load distribution** | Read/write mix, hot keys, concurrency, arrival rate, bursts, page size, run duration | Sequential cache-hit reads produce unrealistically rosy `p99` and throughput |

~~~mermaid
flowchart LR
    A["Realistic request distribution"] --> B["Spring API / Service"]
    B --> C["Repository / CassandraTemplate"]
    C --> D["Cassandra Java Driver"]
    D --> E["Cassandra cluster: DC, nodes, replicas"]
    F["Loaded schema and dataset"] --> E
    G["CPU, disk, network, compaction"] --> E
    H["Client + Driver + node metrics"] -.-> B
    H -.-> D
    H -.-> E
~~~

Measuring **application end-to-end** exposes API, mapping, business-logic, and serialization overhead. Measuring CQL/Driver separately isolates data-access costs. The two complement each other; never substitute a raw CQL timing for user-perceived latency.

## 3. Start from Query Shape and Table Design

Cassandra relies on **query-driven table design** rather than a single normalized schema queried by arbitrary columns. Meaningful benchmarks must run the exact queries your application executes.

### 3.1. Example: Order History by Customer and Month

Suppose an API displays a customer's recent orders within a month. Minimal schema:

~~~sql
CREATE KEYSPACE IF NOT EXISTS app_perf
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE IF NOT EXISTS app_perf.orders_by_customer_month (
    customer_id uuid,
    order_month text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_cents bigint,
    PRIMARY KEY ((customer_id, order_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

- The **partition key** is `(customer_id, order_month)`. All orders for one customer in a given month belong to one partition.
- `created_at` and `order_id` are **clustering columns** for ordering and ensuring uniqueness when multiple orders share a timestamp.
- `order_month` formatted as `YYYY-MM` acts as a **time bucket**, reducing the risk of a customer's entire history piling into an unbounded partition.
- The keyspace uses `NetworkTopologyStrategy` with `RF=3` in `dc1` as an example for multi-node cluster benchmarks; the DC name must match your environment. It is **not appropriate** if you run only a single-node Cassandra container.

Representative query for fetching recent orders:

~~~sql
SELECT customer_id, order_month, created_at, order_id, status, total_cents
FROM app_perf.orders_by_customer_month
WHERE customer_id = ? AND order_month = ?
LIMIT 50;
~~~

This queries within a single partition and leverages clustering order. Another query such as "all `CANCELLED` orders across all customers today" **cannot be assumed** fast on this table; it requires a separate read table, an appropriate index, or a dedicated processing path depending on real needs. Benchmarks must cover every active query shape, not just the fastest one.

### 3.2. Avoid Benchmarking the Wrong Query Pattern

Unsuitable example given only the table above:

~~~sql
-- Missing partition key restriction; this is not an optimized query shape.
SELECT * FROM app_perf.orders_by_customer_month
WHERE status = 'PAID';
~~~

Adding `ALLOW FILTERING` to make it run in a lab proves nothing about production suitability. If the real application needs status lookups, decide on the proper access model and benchmark that implementation.

A benchmark running solely `SELECT ... WHERE customer_id = ? AND order_month = ?` cannot validate performance for status queries, full-table scans, multi-bucket reads, or multi-partition fan-out.

### 3.3. Spring Data Must Use the Right CQL and Mapping

When accessing this table from Spring Data Cassandra, an entity can use a composite key class:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderKey implements Serializable {
    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
            type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "order_month", ordinal = 1,
            type = PrimaryKeyType.PARTITIONED)
    private String orderMonth;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
            type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private UUID orderId;

    // No-arg constructor, getters, setters, equals/hashCode omitted.
}
~~~

~~~java
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderRow {
    @PrimaryKey
    private OrderKey key;

    @Column("status")
    private String status;

    @Column("total_cents")
    private Long totalCents;

    // Constructors and accessors omitted.
}
~~~

Repository using an explicit query:

~~~java
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderRepository extends CassandraRepository<OrderRow, OrderKey> {

    @Query("SELECT customer_id, order_month, created_at, order_id, "
         + "status, total_cents FROM orders_by_customer_month "
         + "WHERE customer_id = ?0 AND order_month = ?1 LIMIT 50")
    List<OrderRow> findRecent(UUID customerId, String orderMonth);
}
~~~

To run this example, add constructors/accessors to the entities, configure keyspace `app_perf` in Spring, and align the schema with the mapping. The query uses the **unqualified table name** because the Spring session is already bound to that keyspace.

When benchmarking, execute the true production path: controller/service → repository, `CassandraTemplate`, or CQL depending on the feature. If production maps entities to DTOs or fans out across multiple months, include that logic in the end-to-end benchmark as well.

## 4. Generating Representative Data: Don't Just "Insert N Rows"

Two datasets with 20 million rows each can yield completely different latencies:

- 20 million partitions with 1 row each: spreads easily, tiny reads per partition.
- 1,000 partitions with 20,000 rows each: wide partitions, concentrated access, potential hotspots.
- 19 million live rows and 1 million tombstones from updates/TTLs: higher read cost than freshly bulk-loaded data.

Therefore, **total row count** alone fails to describe a benchmark dataset.

### 4.1. Data Profile to Document

| Metric | Hypothetical Example | Why It Matters |
|---|---|---|
| Partition count | Millions of customer/month pairs | Affects token spread and index sizes |
| Rows/partition | `p50=8`, `p95=150`, `p99=1,200` | Captures heavy-tail wide partitions |
| Row size | `p50=250 B`, `p99=2 KB` | Affects I/O, network, and serialization |
| Hot partitions | 5% of customers generate 40% of reads | Reproduces realistic load skew |
| Time distribution | 70% of reads hit the current month | Drives working-set and cache behavior |
| TTL and tombstones | Mix of expired and deleted records | Affects read scans, compaction, and disk |
| Updates/overwrites | Subset of rows updated repeatedly | Produces multi-SSTable layouts unlike bulk loads |
| Dataset size on disk | Relative to RAM and per-node caches | Distinguishes cache hits from disk reads |

**Numbers in this table illustrate methodology only**, not universal defaults. Measure your real workload first, then craft a test dataset matching its percentiles and distributions.

### 4.2. Partition Keys Are Rarely Uniform

A load generator picking uniform random UUID `customer_id` values seldom triggers hot partitions. Production often has enterprise customers with huge order counts, campaign spikes, or heavy-hitter tenants far above average.

Build a key distribution from anonymized real histograms, or use a weighted model:

~~~text
Group A: 5% of customer IDs receive 40% of requests
Group B: 20% of customer IDs receive 35% of requests
Group C: 75% of customer IDs receive 25% of requests
~~~

**Do not** pick a different random 5% of IDs on *every request* to fake "hot keys": that still averages load evenly over time. Keep a fixed hot customer cohort within each measurement window—or model shifting hot keys over hours if your product exhibits diurnal shifts.

In Cassandra, partition keys dictate tokens and replica placement; concentrated reads/writes hit the replicas owning those partitions. Simply adding cluster nodes does not automatically rescue an abnormally hot partition.

### 4.3. Modeling Realistic Sizes and Data Lifecycles

When creating fixtures:

1. Generate keys and rows/partition matching target distributions, including `p99` tail outliers.
2. Match real timestamp distributions; for year-old datasets, do not stamp every row with today's timestamp.
3. Generate realistic payload sizes and structures; avoid writing identical tiny strings into every row.
4. Simulate update, delete, and TTL ratios if production uses them; deletes and TTLs generate tombstones.
5. Load enough data so the active working set exceeds RAM caches if that reflects production.
6. Let compaction reach a realistic steady state before capturing baselines—and also measure with active compaction if compaction occurs during real peak hours.

Distinguish **ingestion benchmarks** from **serving benchmarks**. Running reads immediately after a massive bulk load may measure unusual flush/compaction storms, while reading a tiny dataset entirely from page cache looks artificially fast. Pick the state matching your question and record it in the report.

### 4.4. Scale Down with Discipline When Necessary

You cannot always clone production scale one-for-one. When scaling down, document which ratios stay preserved:

- **Rows/partition and hot-partition skew:** prioritize keeping distribution shape intact.
- **Working-set-to-RAM and data-to-disk ratios per node:** keep ratios comparable rather than focusing solely on absolute GB.
- **Read/write mix and row sizes:** keep close to production contracts.
- **RF and consistency:** if dropping to `RF=1`, explicitly note the test no longer reflects `RF=3` quorum behavior.

Scaled-down models are helpful for **relative** comparisons between two queries or mappings under identical conditions; they are usually **insufficient** for extrapolating absolute throughput on a large cluster.

## 5. Topology Must Match the Performance Question

### 5.1. Node Count, Replication, and Consistency

Suppose production has six nodes in one datacenter across three availability zones with `RF=3`, and the app uses `LOCAL_QUORUM` for reads and writes. In a DC with `RF=3`, quorum requires **2 replica responses**.

A single-node Cassandra test at `RF=1` works great for integration testing repositories, entity mapping, CQL, and app logic, yet **cannot reproduce** coordinators waiting on two replicas, cross-AZ hops, inter-node load skew, or tail spikes when one replica slows down.

| Environment | Useful For | Limitations to State |
|---|---|---|
| Single-node Cassandra / Testcontainers | Mapping, repository, CQL, and basic paging correctness | Does not model multi-replica quorums or inter-node networking |
| Three nodes, `RF=3`, single DC | Quorum reads/writes and single-replica degradation | May still differ from production in node count, capacity, and rack layout |
| Production-equivalent topology cluster | Capacity, `p99`, compaction, and multi-node bottlenecks | Requires strict control of resources, data, and execution |
| Multi-DC cluster | Cross-DC client routing and replication/failover | Must specify local DC, consistency, and network latency |

**Never** downgrade `LOCAL_QUORUM` to `ONE` just to make benchmark charts prettier if data correctness demands quorum. Results for `ONE` and `LOCAL_QUORUM` must be reported as **two separate experimental configurations**.

### 5.2. CPU, RAM, Disk, and Network

Cassandra is sensitive to disk I/O and compaction. When provisioning a test cluster, document:

- CPU type/limits, RAM, JVM heap, and container limits; avoid unexpected CPU throttling absent in production.
- Storage class, IOPS/throughput caps, disk latency, and disk utilization.
- Node count, rack/AZ/DC layout, inter-node network RTT/bandwidth, and app-to-node network latency.
- Cassandra version, compaction strategy, compression, TTL, caches, GC tuning, and schema.
- Java Driver/Spring Boot/Spring Data versions, application resource caps, connection pools, timeouts, and retry policies.

Two 3-node `RF=3` setups—one co-locating the app and Cassandra on one host, the other calling across AZ networks—will produce noticeably different `p99` latencies.

### 5.3. Java Driver Local Datacenter

Java Driver 4.x selects nodes using load-balancing policies and local datacenter configuration. When benchmarking a Spring Boot 3.x app, ensure config accurately reflects where the client runs:

~~~yaml
spring:
  cassandra:
    contact-points: ${CASSANDRA_CONTACT_POINTS}
    port: ${CASSANDRA_PORT:9042}
    local-datacenter: ${CASSANDRA_LOCAL_DC:dc1}
    keyspace-name: app_perf
    request:
      timeout: 2s
~~~

This example targets **Spring Boot 3.x**; check exact property prefixes against your version (in Spring Boot 2.x, some properties live under `spring.data.cassandra.*`). The `2s` timeout is just an example—set it based on SLOs and retry behavior.

Do not benchmark from a client connecting across geographic regions if production runs in the same datacenter as Cassandra, unless cross-region paths are explicitly what you intend to measure. Clarify whether measurements cover **client-to-cluster** or **end-to-end HTTP**.

## 6. Load Distribution: Picking the Right Mix and Arrival Pattern

### 6.1. Designing the Workload Mix

Hypothetical mix for an ordering feature:

| Operation Type | Share of Requests | Data / Query Pattern |
|---|---:|---|
| Read 50 latest orders in a month | 65% | Customer/month partition, mostly current month |
| Read historical monthly orders | 20% | Older monthly partitions, likely lower cache hit rate |
| Write new order | 10% | Insert with full partition key |
| Update order status | 5% | Update with full primary key |

Total **85% reads, 15% writes**. This is an example mix, not a Cassandra standard. If the system uses batches, LWTs, counters, multi-page reads, or TTL writes, allocate explicit shares for them because their costs and semantics differ dramatically.

Within the 85% reads, also specify:

- How many requests hit the **current month** vs. older buckets?
- How many return 0 rows, 1 row, 50 rows, or multiple pages?
- What fraction hits **hot partitions**?
- Are reads single-key, multi-key, or multi-month fan-outs?
- Does a single API request issue multiple repository calls?

Saying only "85% `SELECT`" is insufficient: two `SELECT` queries can differ in cost by orders of magnitude.

### 6.2. Arrival Rate, Concurrency, and Achieved Throughput

**Offered load** is the request rate the load generator **attempts to send**, e.g., 1,500 requests/second. **Achieved throughput** is the rate the system actually completes per second, which can fall behind when queues, errors, or timeouts appear.

In a steady-state system, Little's Law gives the average:

\[
L = \lambda W
\]

Where `L` is average concurrent requests inside the system, `\lambda` is achieved throughput, and `W` is average response time (in seconds). For example, 1,500 requests/second at 40 ms average implies roughly 60 active requests. This is only a **steady-state average**; `p99` spikes, bursts, and queues drive peak concurrency much higher.

Distinguish two load modes:

- **Closed-loop:** each virtual user sends a request, waits for a reply, then sends the next. When the server slows, send rate drops automatically—often creating misleadingly clean numbers near saturation.
- **Open-loop / arrival-rate controlled:** requests arrive on a target schedule independent of prior response times. Suitable for observing queue growth and latency under sustained external demand.

Choose a load generator capable of measuring **latency from scheduled send time** to avoid **coordinated omission**, where a stalled generator records only requests sent after recovery and hides the wait users would actually endure.

### 6.3. Bursts, Hot Cycles, and Background Load

A flat 10-minute steady load misses:

- Campaign bursts hammering hot customers/tenants simultaneously.
- Background jobs writing or deleting data, triggering flushes and compaction.
- Fast first pages followed by heavy multi-page scrolling.
- One degraded node inflating quorum read/write tail latency.
- Stepped ramp-up hitting saturation and recovering afterward.

Model realistic time windows: off-peak, average, peak, brief bursts, and recovery phases. Keep hot-key distributions consistent within each window and vary them deliberately between windows.

## 7. Measuring at the Spring Data Cassandra Layer

### 7.1. Which Path Are You Measuring?

A typical read path spans several stages:

~~~mermaid
flowchart LR
    A["HTTP / job caller"] --> B["Validation and business logic"]
    B --> C["Spring Data Repository / CassandraTemplate"]
    C --> D["Java Driver: queue, pool, network"]
    D --> E["Cassandra coordinator and replicas"]
    E --> D
    D --> C
    C --> B
    B --> F["DTO / serialization / response"]
~~~

Timing only `CqlSession.execute(...)` omits Spring mapping and HTTP overhead. Conversely, a bad HTTP `p99` does not automatically prove Cassandra is slow. Capture **end-to-end latency**, **repository/service timing**, and **Driver/Cassandra metrics** over the same window, linked by trace/request IDs where available.

### 7.2. Example Service Timing with Micrometer

With Spring Boot Actuator and Micrometer, a clean pattern uses low-cardinality timer tags:

~~~java
import java.util.List;
import java.util.UUID;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {
    private final OrderRepository repository;
    private final MeterRegistry registry;

    public OrderReadService(OrderRepository repository, MeterRegistry registry) {
        this.repository = repository;
        this.registry = registry;
    }

    public List<OrderRow> recent(UUID customerId, String orderMonth) {
        Timer.Sample sample = Timer.start(registry);
        boolean success = false;
        try {
            List<OrderRow> result = repository.findRecent(customerId, orderMonth);
            success = true;
            return result;
        } finally {
            sample.stop(registry.timer(
                    "orders.read.duration",
                    "operation", "findRecent",
                    "outcome", success ? "success" : "error"));
        }
    }
}
~~~

The timer records total duration until the synchronous repository call returns or throws. Publish histograms to extract `p50/p95/p99` in your monitoring backend. With **reactive repositories**, wrap publisher subscription through completion—not merely `Mono`/`Flux` construction time.

**Never** attach `customerId`, `orderId`, raw CQL, or exception messages as metric tags: cardinality explodes, raising costs and overloading observability backends. Stick to bounded tags such as `operation=findRecent`, `outcome=success/error`, and grouped query classes.

### 7.3. Track Exact Application and Driver Config

When comparing two runs, record:

- Spring Boot, Spring Data Cassandra, Java Driver, Java runtime, and application build versions.
- Contact points, local DC, consistency, request timeout, page size, retry/speculative execution policies.
- Connection pool settings, concurrency caps, executor/reactive schedulers, thread pools, and client CPU.
- Repository methods and emitted CQL, prepared statement reuse, and entity-to-DTO mapping.
- Application instance count and load-generator placement.

The driver may retry transient errors internally before Spring ever sees an exception. If the application also retries above it, **physical CQL calls hitting Cassandra** can exceed API requests. Benchmarks counting HTTP requests without tracking retries miss load amplification.

### 7.4. Paging and Returned Row Counts

A `LIMIT 50` query in the example caps rows at 50, so it cannot represent a real workload fetching 500 rows across multiple driver pages. If the app does that, benchmark it separately:

~~~java
import java.util.UUID;
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

int countOrders(CqlSession session, UUID customerId, String month) {
    SimpleStatement statement = SimpleStatement.builder(
            "SELECT order_id FROM app_perf.orders_by_customer_month "
                    + "WHERE customer_id = ? AND order_month = ?")
            .addPositionalValues(customerId, month)
            .setPageSize(100)
            .build();

    ResultSet result = session.execute(statement);
    int count = 0;
    for (Row ignored : result) {
        count++; // Iterating may trigger fetching subsequent pages.
    }
    return count;
}
~~~

This snippet illustrates **Driver CQL paging** to contrast single-page calls against full-result scans; it does **not** replace the Spring Data measurement path above. Iterating a `ResultSet` fetches subsequent pages automatically, increasing round-trips. If an API returns strictly one page per request, benchmark fetching one page plus serializing/passing paging state rather than draining all rows automatically.

Document page size, actual rows returned, percentage of queries reaching page 2/3/..., network bytes, and first-page vs. full-traversal duration. Page size is an experimental parameter—not "bigger is always faster."

## 8. Collect Metrics Across All Three Layers

A single summary metric like average throughput hides system state. Each run should capture:

| Layer | Metrics to Watch | Questions Answered |
|---|---|---|
| Load generator / API | Offered RPS, achieved RPS, completed/failed counts, `p50/p95/p99` latency, queues, timeouts | What do callers experience as load climbs? |
| Spring / Java Driver | Repository/CQL timing, active requests, connection pool, in-flight count, retries, speculative executions, node errors | Does latency happen pre-network, inside the driver, or from retries? |
| Cassandra nodes | CPU, heap/GC, disk latency/IOPS, read/write latency, pending tasks, compaction, dropped messages, timeouts | Which nodes are saturating and why? |
| Data / partitions | Partition sizes, rows/partition, tombstones, cache hits, SSTables/read amplification | Which queries drive heavy internal work? |
| Network / topology | RTT, bandwidth, retransmissions, inter-node/DC traffic, node down events | Does `p99` stem from network links or quorum hops? |

Node metrics are exposed via metrics/JMX and Cassandra operational tools; `nodetool tablestats`, `tablehistograms`, `tpstats`, and `compactionstats` are useful checkpoints depending on version. Never inspect a single node and declare the whole cluster healthy: bottlenecks typically concentrate on **a handful of nodes or partitions**.

### 8.1. Why Does `p99` Matter More Than Average?

Suppose two apps both average 40 ms:

- Case A: most requests fall between 25–70 ms.
- Case B: most requests finish in 10 ms, yet 1% take over 1 second.

User experience differs starkly. Callers wait through slow requests, and deadline-bound APIs time out before finishing.

Report at minimum: `p50`, `p95`, `p99`, achieved throughput, error/timeout rate, and measurement interval. Break down by query shape and read vs. write; **blended `p99`** can mask a rare yet disastrously slow query. Across multiple windows, aggregate compatible histograms rather than taking an arithmetic mean of separate `p99` numbers.

### 8.2. Always Read Errors Alongside Latency

A system can appear to report a lower `p99` simply because the slowest requests timed out and **were excluded from "successful" latency**. Therefore:

- Report successful-request latency **alongside** error, timeout, and queue rates.
- Where possible, record latency across all requests including failures, tagged by outcome.
- Separate client timeouts, coordinator timeouts, unavailable errors, and query errors.
- Count both initial requests issued and physical CQL attempts from retries/speculative executions.

Never declare a run "faster" if `p99` dropped while error rates jumped.

### 8.3. Saturation Knee and Capacity Headroom

Step offered load upward: 500 → 750 → 1,000 → 1,250 → 1,500 requests/second (**illustrative** figures). At each step, watch latency, backlog, achieved throughput, and errors:

~~~text
Offered RPS rises   ────────────────────────────►
Achieved throughput rises ── near ceiling ──────►
Queue/p99           low   ────── spikes ────────►
Errors              low   ────── climbs ────────►
                             saturation knee
~~~

**Usable capacity** lies comfortably before the knee, leaving headroom for bursts, compaction, GC, network hiccups, and a lost replica. Never treat peak throughput measured amid rising errors/timeouts as a sustainable operating target.

## 9. Reproducible Benchmark Procedure

### Step 1 — Write the Measurement Contract and Question

Define SLOs/SLIs, operation mix, consistency, payloads, returned rows, data assumptions, and error budgets. Example: `p99 < 200 ms` at 85% reads and 15% writes under baseline load with under 0.1% errors. **This is a hypothetical target**; adapt it to your system.

### Step 2 — Lock Down Schema, Topology, and Versions

Record DDL, Spring Data mappings, exact CQL, RF, node count, DC/rack layout, consistency, hardware, client placement, runtime/driver versions, and retry policies. Never change schema or timeouts mid-run and still compare results as identical conditions.

### Step 3 — Load Data with Defined Distributions

Populate partitions, rows/partition distributions, hot keys, and data age. Save generator seeds; recreate the exact same dataset when comparing two designs.

### Step 4 — Verify Correctness and Readiness

Wait for Cassandra readiness, confirm schema existence, verify replicas satisfy consistency, and pass Spring Data round-trip read/write checks. Never pollute performance numbers with setup failures.

### Step 5 — Controlled Warm-Up

Run long enough for JVM JIT, driver pools/sessions, and caches to stabilize. Report **cold** and **warm** phases separately when both matter. Do not ignore ongoing compaction/flushes if they occur naturally during production loads.

### Step 6 — Execute Load Phases and Collect Metrics

Measure baseline steady load, stepped ramp-up, and bursts. Hold each step long enough to observe tail latency, compaction, GC, and working-set behavior; synchronize timestamps across telemetry systems.

### Step 7 — Repeat and Isolate Variables

Run repeated trials under equivalent conditions. Change only one parameter group per experiment: e.g., page size 100 vs. 500, or uniform keys vs. realistic skew. Changing page size, RF, dataset, and thread counts together makes attribution impossible.

### Step 8 — Report Results with Full Context

A reproducible report should capture:

~~~text
Scenario: recent-order reads + writes, 85/15
Schema/version: orders_by_customer_month, DDL hash + app build id
Dataset: number of partitions, rows/partition distribution, hot-key share, TTL
Topology: node count, DC/rack/AZ, RF, CL, CPU/RAM/disk/network
Client: instances, Driver version, timeout, retry, page size
Load: offered RPS, pattern, duration, warmup, seed
Result: achieved RPS, p50/p95/p99, errors, timeouts, retries
Server: max CPU, disk latency, GC, compaction, pending tasks, hottest nodes
Conclusion: supported load and constraints; remaining uncertainty
~~~

Avoid presenting a lone throughput chart stripped of dataset, consistency, query mix, and error rates.

## 10. Reading Results: Is "Faster" Actually Better?

The table below contains **synthetic data for analysis practice**, not real Cassandra measurements:

| Scenario | Offered RPS | Achieved RPS | Read `p99` (success) | Errors/Timeouts | Signal |
|---|---:|---:|---:|---:|---|
| A — uniform workload | 1,000 | 997 | 85 ms | 0.1% | Headroom available |
| B — same schema, realistic hot keys | 1,000 | 962 | 280 ms | 2.3% | Hot partition or overloaded replicas |
| C — skewed workload + burst | 1,500 | 1,080 | 690 ms | 8.0% | Backlog/timeouts climbing; past saturation knee |
| D — uniform reads, CL lowered to ONE | 1,000 | 999 | 52 ms | 0.0% | **Different consistency**; not directly comparable to A |

**How to interpret:**

1. A and B differ only in **key distribution**; at identical offered RPS, B suffers much worse `p99` and lower achieved throughput. Investigate hot nodes/partitions, data skew, and queues rather than declaring "Cassandra is too slow."
2. C raises offered load yet achieved throughput lags far behind while `p99` and errors spike. The system is near or past SLO capacity.
3. D is not an apples-to-apples optimization over A: lowering consistency weakens guarantees. Choose it only if business semantics allow that trade-off and document it clearly.
4. Root cause in B/C cannot be proven from this table alone. Cross-check driver metrics, per-node CPU/disk, compaction, GC, and topology.

### 10.1. Experiment Matrix Worth Running

| Experiment | Held Constant | Varied | Question |
|---|---|---|---|
| Key skew | Schema, topology, offered RPS, mix | Uniform → realistic skew | How much does a hot partition hurt `p99`? |
| Page size | Query, data, concurrency | Page 100 → 500 | How does page size impact RTT, memory, and `p99`? |
| Dataset size | Query, load, topology | Small working set → larger than RAM | Are cache hits masking disk I/O cost? |
| Compaction | Data, load, topology | Quiet → background compaction | How much does tail latency rise during sustained writes? |
| Consistency | Data, query, topology | `LOCAL_ONE` → `LOCAL_QUORUM` | What is the latency cost of stronger consistency? |
| Failure | Cluster and workload | One replica slowed/down | How do SLOs and retries behave? |

Run slow/down-node fault-injection tests in **dedicated isolated test environments**. Distinguish injected failures from organic workload errors.

## 11. From Measurements to Optimization Decisions

### 11.1. `p99` Grows Alongside Partition Size

Hypothesis: some partitions contain too many rows or queries scan wide clustering ranges. Inspect rows/bytes-per-partition histograms, CQL query shapes, returned row counts, tombstones, and latency grouped by key cohort.

Directions to evaluate: adjust time buckets, tighten read ranges, introduce query-specific tables, or split huge tenants if data contracts allow. Never add buckets blindly after seeing bad `p99`: tiny partitions also increase cross-partition query fan-out in services; re-measure end-to-end cost.

### 11.2. Throughput Plateaus When Adding Load Threads

The bottleneck may sit in the client (CPU, pools, serialization) or Cassandra (CPU/I/O, queues, coordinators). Inspect offered vs. achieved RPS, driver in-flight counts, pending tasks, CPU on both sides, and network. Adding workers once Cassandra is saturated only lengthens queues.

### 11.3. Write Timeouts Appear Under Higher Load

Check CL, required replica ACKs, compaction backlog, disk, network, pending writes, and retries. **A write timeout does not prove the mutation was not written.** Retries can amplify load and trigger duplicate side effects if operations are non-idempotent.

### 11.4. Impressive Benchmarks Yet Slow Production

Typical culprits: benchmarks omitted hot keys, used smaller rows than production, skipped TTLs/tombstones, ignored subsequent pages, placed clients closer to the cluster, used lower RF/CL, or tracked only successful latency while slow requests timed out.

The best habit is listing every difference between the **test environment** and the **target environment**, ranked by expected impact, then running targeted follow-up tests.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Benchmarking one CQL query with uniform random keys | Misses hot partitions and other query shapes | Simulate realistic query mix and key skew |
| Loading 10 million rows and assuming the dataset is representative | Hides `p99` rows/partition and payload sizes | Record rows/partition histograms, row sizes, and TTL/tombstones |
| Using single-node Cassandra to claim `RF=3` cluster capacity | Ignores quorum, topology, and network hops | Benchmark on a representative cluster for capacity claims |
| Fixing thread count and watching only completed RPS | Send rate drops automatically when the server stalls | Measure offered RPS, queues, open-loop patterns, and coordinated omission |
| Reporting average latency without `p99` or errors | Tail timeouts vanish from view | Capture histograms, `p50/p95/p99`, and error rates |
| Changing multiple parameters at once | Impossible to isolate cause of gain/regression | Keep a fixed baseline and vary one factor at a time |
| Benchmarking right after bulk loading without recording state | Skewed by cold/warm caches and compaction storms | Separate cold/warm runs and log cluster state |
| Using `ALLOW FILTERING` for convenience | Benchmarks an anti-pattern instead of a healthy read path | Create a table/index matching the query shape |
| Increasing retries to mask congested nodes | Amplifies offered load onto struggling Cassandra | Diagnose errors, cap retries, and enforce idempotence |
| Replacing the whole Spring API with raw driver benchmarks | Ignores mapping, business logic, DTOs, and HTTP | Measure both end-to-end paths and the CQL layer |

## 13. Applied Exercises

**Exercise A — Choosing a Dataset.** Two datasets both hold 5 million orders. Set 1 has 5 million partitions with 1 order each; Set 2 has 50,000 unevenly sized partitions with a very hot cohort. Production resembles Set 2. Should you use Set 1's numbers to commit to production `p99`?

**Hint:** No. Equal total row counts do not preserve partition/access distributions. Measure or simulate histograms and hot keys matching Set 2.

**Exercise B — Choosing Topology.** Production runs `RF=3` and `LOCAL_QUORUM`, yet tests run on a single Testcontainers Cassandra with `RF=1`. What can and cannot those test results prove?

**Hint:** Useful for verifying mapping, repositories, CQL, and single-node lab behavior; cannot prove multi-replica capacity, quorum latency, availability, or production `p99`.

**Exercise C — Reading Throughput.** A load tool sends 2,000 requests/second while the server finishes 1,300 requests/second; `p99` is 700 ms and errors are climbing. Can you announce "the system handles 2,000 RPS"?

**Hint:** No. `2,000` is offered load; achieved throughput is `1,300` amid queuing and errors. Evaluate against SLOs, success rates, and supporting metrics.

**Exercise D — Paging.** The real API fetches up to 500 rows in 50-row pages. A benchmark always runs `LIMIT 1` and concludes `p99` is low. What blind spots exist?

**Hint:** It ignores actual row counts, subsequent pages, paging state, network bytes, mapping, and round-trips. Benchmark realistic page-traversal proportions.

**Exercise E — Diagnosing a Hot Partition.** When raising load from 900 to 1,200 RPS, one node hits 95% CPU and read `p99` spikes while other nodes sit at 40%. What data should you inspect next?

**Hint:** Check token/replica ownership, hot partitions, per-key query rates, compaction/GC, disk I/O, coordinator distribution, retries, and load-balancing skew before adding nodes or raising timeouts.

## 14. Checklist Before Concluding a Benchmark

- [ ] Measurement question and SLOs are written clearly per operation.
- [ ] Schema, entity mapping, CQL, and partition design match production.
- [ ] Dataset reflects representative rows/partition distribution, hot keys, row sizes, and TTL/tombstones.
- [ ] Topology, RF, DC/rack layout, consistency, disk/network, and Java Driver config are documented.
- [ ] Workload mix, arrival rate, concurrency, bursts, and paging match real proportions.
- [ ] Both **offered** and **achieved** throughput are recorded.
- [ ] `p50/p95/p99` latency, errors/timeouts, and retries are reported without dropping failed requests.
- [ ] Spring/Driver and Cassandra node metrics are captured over the same measurement window.
- [ ] Warmup, compaction state, fixtures, seeds, and repeatability conditions are controlled.
- [ ] Conclusions explicitly state extrapolation limits and lab-to-production gaps.

## 15. Summary

For **Spring Data Cassandra**, a performance benchmark is only useful when its **data model, topology, and load distribution** reflect the target feature closely enough. Schema dictates how partitions are read; topology and replication/consistency dictate which replicas and network paths participate; workload mix, hot keys, page sizes, and bursts dictate the real stress placed on the system.

Measure application latency, driver behavior, and Cassandra metrics together; report `p99` alongside achieved throughput, errors, and retries. Run controlled experiments, locate the saturation knee, and document reproducible conditions. One high headline number never substitutes for proof that the system **meets SLOs on representative data and load**.

## References

- [Apache Cassandra Documentation — Data modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/intro.html)
- [Apache Cassandra Documentation — CQL](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html)
- [Spring Data Cassandra Reference](https://docs.spring.io/spring-data/cassandra/reference/)
- [Spring Boot Actuator — Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html)
- [DataStax Java Driver 4.x — Metrics](https://docs.datastax.com/en/developer/java-driver/4.17/manual/core/metrics/index.html)
