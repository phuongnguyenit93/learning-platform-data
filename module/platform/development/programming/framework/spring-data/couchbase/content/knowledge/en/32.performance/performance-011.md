# Measuring with Representative Data and Topology Before Choosing Configuration

## 1. Why Is a Fast Laptop Benchmark Insufficient for Production Decisions?

A `GET /orders/{id}` API built with Spring Data Couchbase runs fast when tested on 1,000 documents on a laptop. The engineering team decides to tighten timeouts, raise concurrency, and move all search queries to SQL++ based on that small test. After deploying, the system bogs down during peak traffic:

- Real data holds millions of orders with **widely varying JSON sizes and nesting depths**, not 1,000 uniform documents.
- Some tenants are massive and certain SKUs/orders are **hot**, skewing key distributions.
- Clients sit in one availability zone (AZ) while Data Service nodes sit in another; Query Service hops through Index Service and Data Service.
- Search queries vary in **selectivity**, `ORDER BY`, and deep `OFFSET`; indexes behave differently than on tiny datasets.
- Some mutations use `@Version`/CAS, durable writes, TTL, and transactions, carrying very different costs from non-durable `get` calls.
- Real load involves high concurrency, retries, GC, compaction, index maintenance, rebalances, and traffic spikes.

Concluding "configuration A is faster than B" is meaningful only when **data, workload, topology, consistency, and measurement conditions** match what the system actually serves. That is the focus of this lesson in the **Performance** chapter of the **SPRING_DATA_COUCHBASE** module: building a Couchbase access layer using Spring Data mapping, repositories, `CouchbaseTemplate`, SQL++, buckets/scopes/collections, indexes, TTL, CAS, transactions, and reactive APIs.

### Learning Objectives

After this lesson, you will be able to:

1. Turn user requirements into **measurable SLOs and falsifiable hypotheses**, rather than tuning by intuition.
2. Build representative datasets capturing document counts, size distributions, tenant/key skew, nested fields, TTL, mutation history, and index selectivity.
3. Document full topology: nodes/services/replicas, CPU/RAM/disk, network/AZ layout, SDK clients, and index states.
4. Design realistic mixed workloads combining KV, repository/Template, SQL++, CAS, durability, transactions, and reactive flows at realistic ratios and concurrency.
5. Measure end-to-end p50/p95/p99, useful throughput, errors, retries, saturation, queues, and resource utilization.
6. Use `EXPLAIN`, query profiling, SDK tracing/metrics, and server metrics to isolate bottlenecks.
7. Execute baseline → change **one variable** → repeat → controlled comparison before selecting indexes, timeouts, connection settings, or concurrency levels.
8. Write result reports stating scope limits alongside performance regression test suites.

> **Technical scope:** Examples use Java 17+, Spring Data Couchbase / Java SDK 3.x with a compatible BOM, and a Couchbase Server / Capella cluster authorized for measurement. **No single Couchbase configuration is optimal for every dataset.** All dataset numbers, topologies, SLOs, traffic rates, and sample results in this lesson are **illustrative assumptions**, not production measurements or benchmarks executed in this document.

## 2. Start from the Decision to Be Made, Not from Configuration Knobs

A useful benchmark answers a specific decision question:

| Product / Operational Question | Metrics and Tests | Decision Enabled |
| --- | --- | --- |
| Does opening order details meet SLA? | End-to-end p95/p99, errors, KV latency across offered load | Use KV by ID, set concurrency/timeout bounds |
| Are tenant list queries stable? | SQL++ p95/p99, `EXPLAIN`, index scan/fetch/sort, page depth | Choose indexes and pagination strategy |
| How long does durable order creation take? | Write p99, durable timeouts, replica health, commit ambiguity | Set durability policy per invariants and capacity |
| How many concurrent customers can we sustain? | Completed throughput, backlog, error rate, saturation | Node sizing, rate limits, autoscaling |
| When does reactive actually help? | Latency, CPU, threads/heap, backpressure under high I/O concurrency | Pick synchronous vs. reactive for real load |
| Does changing collection/topology help or hurt? | A/B benchmark holding workload and data fixed; test rebalance/HA | Split services, add nodes, or isolate tenants |

### 2.1. Write a Hypothesis with Falsification Criteria

Example:

> "Given the same 5 million orders where 20% of tenants generate 80% of traffic (test assumption), adding an index on `(tenant_id, status, created_at_ms)` will lower list query p95 at 300 req/s without pushing write p99 past the SLO threshold."

This hypothesis **can be falsified** by data: query p95 may drop while write p99 climbs from index maintenance, or Query Service may still bottleneck on un-covered sorting/fetching. Without stating criteria upfront, teams risk cherry-picking whichever metric looks "pretty" afterward.

### 2.2. Define SLOs Before Looking at Benchmarks

An **illustrative target set** for an order system:

| Operation | Example SLO | What Is Included? |
| --- | --- | --- |
| `GET /orders/{id}` | p95 under 120 ms, p99 under 250 ms | HTTP auth, Spring Data, SDK, network, serialization |
| `GET /orders?status=PAID` | p95 under 350 ms, p99 under 700 ms | SQL++ Query + Index + Data, mapping, response |
| `POST /orders` | p99 under 900 ms | Validation, key build, insert/transaction/durability, receipt |
| `PATCH /orders/{id}` | p99 under 500 ms, conflict rate within bounds | Read-modify-write CAS and conflict handling |
| Error rate | Under 0.2% server errors at target load | Never mask timeouts as `404` or retry endlessly |

**Thresholds above are not universal**; replace them with real SLOs defined by product and customer needs. Never exclude thread pools, serialization, or networking from DB latency and claim the end-to-end SLO is met if 80% of total time sits outside Couchbase.

### 2.3. Distinguish Latency, Throughput, and Capacity

- **Latency:** time for one logical request to complete, including queues, retries, and mapping.
- **Throughput:** number of **successful/useful** requests completed per second, not merely HTTP requests sent.
- **Offered load:** requests generated and submitted to the system per second.
- **Concurrency:** requests currently in flight simultaneously.
- **Capacity:** sustainable load **within SLOs and error budgets**.
- **Saturation:** point where the system stops absorbing new load cleanly (rising queues, CPU/Disk/Index lag/GC).

Raising concurrency may boost throughput up to a point, after which throughput plateaus while p99 and timeouts surge. Never pick a configuration solely for peak requests/s if it violates SLOs.

## 3. Representative Datasets: Model Real Data, Not Synthetic Row Counts

"5 million documents" does not describe data adequately. Equal document counts with different sizes, schemas, filter paths, and distributions can yield opposite outcomes.

### 3.1. Dataset Characteristics to Record in Reports

| Property | What to Measure / Record | Why It Affects Performance |
| --- | --- | --- |
| Total document count | Counts per bucket/scope/collection and state | Keyspace and index scale |
| JSON size | p50/p95/p99, min/max, compressed vs. raw | Network, decode, memory, disk I/O |
| Schema shape | `MISSING`/`NULL` fields, nested arrays, `_class`, schema versions | Mapping, index predicates, and fetches |
| Tenant distribution | Top tenants, long tail, hot/cold tenants | Skew, isolation, and shared resources |
| Key distribution | Hot keys / Zipf-like skew, prefixes, random IDs | Cache hits, CAS conflicts, hotspots |
| Field cardinality | Distinct statuses, customers/SKUs, value counts | Selectivity and index scans |
| Filter combinations | `tenant+status+date`, branches, nulls, nested arrays | Index coverage, sorting, offsets |
| Active/deleted/expired mix | Soft deletes, TTL/retention, tombstones | Queries and background cleanup |
| Update frequency | Updates per key, CAS conflicts, document width | Write amplification and contention |
| TTL distribution | Short/long lifetimes, synchronized expiry bursts | Expiration/cleanup load and caches |
| Cross-collection relations | Order→Customer/Product, fan-out and JOINs | Query planner and fetch counts |
| Data/index residency | Working set in RAM vs. hitting disk | Warm vs. cold behavior |

### 3.2. Example Hypothetical Data Profile (for Benchmark Setup)

```yaml
# BENCHMARK SCENARIO — illustrative assumptions, not a real system
dataset:
  orders: 5000000
  customers: 600000
  products: 250000
  tenants: 120
  orderSizeBytesApprox:
    p50: 1500
    p95: 12000
    p99: 45000
  tenantTrafficSkew:
    top10PercentTenantsShare: 0.70
  orderStateDistribution:
    NEW: 0.08
    PAID: 0.42
    SHIPPED: 0.30
    CANCELLED: 0.12
    OTHER: 0.08
  lifecycle:
    activeFraction: 0.91
    softDeletedFraction: 0.09
  nestedItemsPerOrder:
    p50: 2
    p95: 20
    p99: 80
```

These numbers merely frame a **well-specified scenario**. Replace them with actual **anonymized**, authorized production quantiles and statistics. Small samples skew size p99 and tenant skew; sample broadly across time and tenants. Never copy raw PII, payment details, or access tokens from production into tests.

### 3.3. Uniform Random Generators Produce "Falsely Pretty Benchmarks"

If a generator assigns `tenantId` uniformly across 120 tenants, every tenant receives roughly equal documents and requests—**failing to model** systems dominated by a few massive tenants. Likewise, uniform random order IDs misrepresent real cache and hot-key ratios.

To reproduce accurately:

1. Measure traffic shares per tenant/tier and time of day.
2. Generate requests from a **weighted tenant distribution**, not `Random.nextInt(tenants)`.
3. Within each tenant, pick hot/cold keys from observed histograms or a skewed curve (e.g., Zipf-like), **without blindly imposing Zipf without evidence**.
4. Include dedicated workloads for top 1%, top 10%, median, and long-tail tenants.
5. Keep a cold disk-resident read subset alongside repeatedly read hot keys rather than running 100% cache-hot post-warmup.

### 3.4. Sample by Operation Shape, Not Only by Table

```text
KV get:
  80% existing keys, 20% missing keys (adjust per use case)
  small/medium/large sizes matching distribution

SQL++ list:
  filter tenant + state + createdAt
  many page 1s, fewer page 100s, some deep offsets
  high-selectivity vs. low-selectivity filters

CAS update:
  hot documents with contending writers
  cold documents with rare conflicts

Create:
  insert-only, duplicate/idempotent retries
  durability matching policy
```

These ratios are **parameterized scenario knobs**, not universal traffic defaults. If production sees 99.9% KV GET hits, testing 20% misses distorts latency and error profiles. Calibrate ratios against production telemetry.

### 3.5. A Months-Old Dataset Differs from a Freshly Seeded One

Production data has experienced:

- Inserts, updates, deletes, tombstones, index maintenance, fragmentation, and compaction.
- Mixes of `ACTIVE`, `DELETED`, TTL-expired, and transient records.
- Schema v1/v2 drift, `MISSING`/`NULL` fields, dynamic attributes, and nested arrays.
- Rebalances, index rebuilds, backups/restores, and vBucket redistribution.
- Mature tenants with deep histories, not just brand-new records.

Therefore, beyond freshly seeded data, run a **steady-state aging phase**: mutate, delete, and expire per realistic workloads, let compaction and index maintenance run per config, and measure once the cluster stabilizes. Never benchmark solely right after bulk import when everything sits warm in memory.

## 4. Representative Topology: Document the Entire Request Path

In Couchbase, **key-based KV Get** hits the Data Service primarily; **SQL++** traverses Query Service, Index Service, and Data Service depending on the plan. Colocating vs. separating services, node counts, replicas, AZs, disks, and networks can completely change latencies for the exact same query.

```mermaid
flowchart LR
    LOAD["Load drivers"]
    API["Spring Boot instances"]
    KV["Data Service nodes"]
    Q["Query Service nodes"]
    I["Index Service nodes"]
    API -->|"KV get/insert/replace"| KV
    API -->|"SQL++"| Q
    Q -->|"Index scan"| I
    Q -->|"Fetch documents"| KV
    LOAD -->|"HTTP/gRPC"| API
```

### 4.1. Reproducible Topology Profile

| Category | Fields to Record |
| --- | --- |
| Couchbase | Server version/edition, node count, service placement, bucket/scope/collection, node RAM allocation |
| Data Service | RAM quota, vBucket/replica count, bucket compression/eviction mode, disk type/IOPS |
| Query Service | Node count, CPU/RAM, request concurrency, service quotas, prepared-plan settings |
| Index Service | Index node count, memory/storage, index definitions, partitions/replicas, index build state |
| Connectivity | TLS, authentication, API↔server RTT, proxies/load balancers, cross-AZ/region egress |
| SDK | Java SDK and Spring Data versions, client count/connection reuse, timeouts, retries, compression |
| App runtime | JDK, heap/GC, CPU quotas/limits, container replicas, thread pools / virtual threads / Reactor usage |
| Environment | VM/bare-metal/cloud instance SKU, noisy neighbors, storage QoS, maintenance windows |
| Data | Total documents/bytes, working set/cache residency, TTL/deletes, index footprint |
| Consistency | KV vs. SQL++, query scan consistency, durability levels, transaction policies |

**Never equate a single box running Data+Query+Index** with a multi-AZ distributed production cluster. Conversely, multi-node production can sometimes outperform a single local box on parallel queries while adding network RTT. Never guess direction of change solely from node counts.

### 4.2. Illustrative Topology Spec for Comparison

```yaml
# Practice-exercise assumption, not a sizing recommendation
cluster:
  serverVersion: "fill in verified version"
  dataNodes: 3
  indexNodes: 2
  queryNodes: 2
  bucket: shop
  scope: sales
  collections: [orders, customers, products]
  replicas: 1
  tls: true
  azLayout: "2-AZ (document exact placement of each node)"
application:
  instances: 4
  javaVersion: 17
  cpuQuotaPerInstance: "fill in measured quota"
  sdkClientsPerInstance: 1
  networkRttToDataP95Ms: "measure live"
```

This is **not** a universal "standard" Couchbase topology. Real node/replica/HA sizing depends on service placement, failover, resource contention, and data-protection goals. A benchmark may compare Topology A (colocated) vs. B (separated) while holding **dataset, workload, client placement, and SLOs constant** when measuring topology impact.

### 4.3. Replicas, Durability, and Failure Domains Are Part of Configuration

```java
import com.couchbase.client.java.durability.DurabilityLevel;
import static com.couchbase.client.java.kv.InsertOptions.insertOptions;

collection.insert(key, document,
        insertOptions().durability(DurabilityLevel.MAJORITY));
```

Comparing `MAJORITY` against **non-durable** writes measures a significant latency/consistency trade-off, **yet you cannot pick weak durability just because benchmarks look faster** if business rules demand high guarantees. Topology must support replicas and cluster health matching the durability level; under node failures or network partitions, behavior shifts.

Do not run only "all nodes healthy" scenarios: include permitted rebalance/maintenance and partial-failure tests, where retries, timeouts, and p99 really show up.

## 5. Workload Modeling: Match API Mixes and Hard Cases

### 5.1. Workload Specs Must Include Ratios, Sizes, and SLAs

Hypothetical workload:

| Operation | Share of Logical Requests | Access Path | Variables to Sweep |
| --- | ---: | --- | --- |
| View Order detail | 55% | `repository.findById` → KV | Hot/cold keys, document sizes, hit/miss |
| List Orders | 20% | SQL++ Query/Index | Selectivity, sort, page size, offset/keyset, consistency |
| Update Order | 10% | Read + CAS `repository.save` | Writers/key, conflict rate, document size |
| Create Order | 10% | Insert-only + receipt/outbox | Durability, transaction, idempotent duplicates |
| Reports / reconciliation | 5% | SQL++ aggregation or export | Rows scanned, payload returned, schedule |

The **55/20/10/10/5 split is only a sample scenario**. In production, derive ratios from API/trace logs over representative periods, covering peak hours, month-end close, flash sales, and batch jobs across **multiple workload profiles**. Never benchmark 100% KV GETs and extrapolate capacity for an app carrying 20% SQL++ and transactions.

### 5.2. Read/Write Ratios Alone Are Insufficient — Account for Request Shape

A single `GET /orders/{id}` might:

- Read just **one** Order via KV using its known key.
- Read Order then look up Customer/Product via N+1 calls.
- Run SQL++ queries to check permissions, expiry, or sorting.
- Hit or miss an application cache.
- Serialize a 2 KB vs. 50 KB response.

Each variant carries different costs. Define scenarios by **logical user action** and instrument separate spans for `repository`, `SDK`, `serialization`, `permission`, and `cache`—not just the endpoint name.

For the write ratio, break down:

- Fresh `insert` vs. duplicate-key retries;
- `replace` with CAS conflicts;
- `upsert` without durability vs. policy-mandated durability;
- Multi-document transactions (Order + Receipt + Outbox);
- Single-path `mutateIn` vs. full-document writes;
- TTL expirations and background purges;
- Writes retried after timeouts / idempotency checks.

### 5.3. Build Distinct Load Profiles Instead of Blending Everything Vaguely

| Profile | Question Answered | Characteristics |
| --- | --- | --- |
| **Baseline** | Normal capacity | Representative traffic mix and data, healthy cluster |
| **Read-heavy** | How far do lookup APIs scale? | Increased KV GET + list traffic, fixed hot/cold ratio |
| **Write-heavy** | Do CAS, durability, and index maintenance hold up? | Elevated insert/replace load, hot-key contention |
| **Reporting hour** | Do reports degrade CRUD traffic? | Aggregations/exports running alongside interactive traffic |
| **Expiry wave** | How do TTL bursts and purges impact cluster? | Many documents expiring inside one window |
| **Tenant skew** | Does a huge tenant starve small tenants? | Top tenant drives most requests |
| **Degraded** | Do SLOs hold under faults? | Rebalances, node failovers, elevated network RTT |

Before choosing configuration **for production**, validate at least Baseline + a critical peak profile + SLA-relevant degraded/maintenance scenarios—never just maximum requests/s when every component is idle-fresh.

### 5.4. Lessons from SQL++ Selectivity

Identical query structures with different parameters can differ dramatically in cost:

```sql
SELECT META(o).id AS documentId,
       o.status, o.created_at_ms, o.total_minor
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND o.status = $status
  AND o.created_at_ms >= $fromMillis
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT $size OFFSET $offset;
```

If Tenant A owns 10,000 ACTIVE orders while Tenant B owns 1,000,000, the same `LIMIT 20` exercises very different planner paths, index scans, and caches. `OFFSET 500000` can traverse huge numbers of index entries before returning 20 rows—never test only page 0.

Build a **labeled parameter suite**:

```text
Q1 = small tenant + rare status + first page
Q2 = large tenant + common status + first page
Q3 = large tenant + common status + deep page
Q4 = large tenant + wide date range + sort
Q5 = large tenant + some MISSING/NULL fields
```

When benchmarking a new index, **run the exact same Q1–Q5 suite**, time bounds, and data; never compare Index A on Q1 against Index B on Q3.

### 5.5. Verify Semantic Equivalence Before Comparing Speed

Different access paths can return **different results**:

- `repository.findById` and SDK `collection.get` target an exact key, yet may differ in entity mapping, converters, `@Version` metadata, and `_class` handling.
- Derived/`@Query` repository methods use SQL++ and may append type discriminators; raw SDK SQL++ may also match legacy documents lacking `_class`.
- `QueryScanConsistency.NOT_BOUNDED` can beat `REQUEST_PLUS` in speed while reading stale indexes; **never treat them as equivalent** if SLOs mandate read-after-write.
- Different CAS/durability levels offer different guarantees; weakening guarantees to cut p99 is not an apples-to-apples optimization.
- Async/reactive paths may return an unsubscribed publisher, causing benchmarks to time `Mono` instantiation instead of actual I/O.

Before recording latency: verify **exact tenant isolation, document IDs, row counts, ordering, mutation outcomes, and business invariants**. Running fast while dropping rows or skipping permission checks is never a win.

## 6. Setting Up the Test Environment: From Seeding to Steady State

### 6.1. Minimum Process

```mermaid
flowchart TD
    H["Define hypothesis & SLOs"]
    S["Snapshot/generate representative dataset"]
    TOPO["Record topology, versions, network & indexes"]
    SEED["Seed + finish index builds"]
    AGE["Age/mutate/delete/TTL to steady state"]
    WARM["Controlled warm-up"]
    BASE["Baseline with fixed workload"]
    CHANGE["Change one config variable"]
    RUN["Re-run benchmark under identical conditions"]
    ANALYZE["Compare p95/p99, throughput, errors, resources"]
    DECIDE{"Meets SLOs + correctness?"}
    H --> S --> TOPO --> SEED --> AGE --> WARM --> BASE --> CHANGE --> RUN --> ANALYZE --> DECIDE
    DECIDE -->|No| H
    DECIDE -->|Yes| REPORT["Document conclusion + applicability limits"]
```

**Never seed during steady-state measurement** unless seeding/importing is itself the workload under test. If indexes are still `BUILDING`, a "query benchmark" mostly measures resource contention with index building.

### 6.2. Lock Down Configuration Metadata

Version a `benchmark-manifest` like:

```yaml
# Example result manifest, not an executed artifact in this step
scenarioId: "orders-readmix-v1"
datasetSeed: 20261125
datasetFingerprint: "sha256-of-generator-config-and-snapshot"
schemaVersion: "order-v3"
serverVersion: "record actual version"
javaSdkVersion: "record actual version"
springDataVersion: "record actual version"
javaRuntime: "17, heap/GC/container limits"
topologyId: "data3-index2-query2-2az"
networkProfile: "API in AZ-1, RTT histogram attached"
indexManifestVersion: "baseline-index-v1"
replicaCount: 1
durability: "per-operation, as production"
scanConsistency: "per-query, as production"
workloadProfile: "baseline-55-20-10-10-5"
arrivalModel: "open-loop scheduled arrivals"
targetOfferedRps: 300
warmup: "record minutes run"
measurementWindow: "record minutes"
repetitions: 5
reportArtifacts:
  - "latency-histograms"
  - "offered-vs-completed-rps"
  - "errors-and-retries"
  - "couchbase-node-metrics"
  - "query-explain-and-profile"
```

Without `serverVersion`, `topologyId`, workload, and index manifest, explaining why future runs diverge becomes nearly impossible. **Reproducibility matters far more than an uncontextualized high throughput number.**

### 6.3. Seed a Small Slice First and Validate the Generator

Generators should be seed-reproducible and emit realistic size distributions, tenants, null/missing fields, and hot keys. Example pattern:

```java
import java.util.SplittableRandom;

public final class RepresentativeOrders {
    private final SplittableRandom random;

    public RepresentativeOrders(long seed) {
        this.random = new SplittableRandom(seed);
    }

    public int nextLineItemCount() {
        double p = random.nextDouble();
        if (p < 0.50) return 2;
        if (p < 0.95) return 5 + random.nextInt(16);
        if (p < 0.99) return 21 + random.nextInt(60);
        return 81 + random.nextInt(120);
    }
}
```

This function **only illustrates** skewed generation; empirical quantiles will not automatically hit p50=2, p95=20, p99=80 due to step transitions and uniform sub-ranges. To match exact quantiles, use empirical CDFs and verify generator outputs prior to full seeding. A fixed seed aids reproducibility, yet multiple seeds/repetitions remain necessary to gauge variance.

**Important:** `SplittableRandom` is not thread-safe; give each worker its own instance or managed `.split()` rather than sharing one mutable generator across threads and causing benchmark data races. Validate all business keys, tenant IDs, and JSON payloads and **never include unauthorized production PII**.

### 6.4. Verify the Generated Dataset

Post-seed checks:

- Count documents per collection, tenant, lifecycle, and status.
- Compute p50/p95/p99 JSON size histograms.
- Check nested item counts, `MISSING`/`NULL` frequencies, and distinct SKU/Customer counts.
- Verify all indexes finished building (`ONLINE`) with expected size and fragmentation.
- Check working set and data/index residency so an undersized dataset does not accidentally fit 100% in RAM cache.
- Verify TTL did not expire 30% of the fixture during warm-up.
- Capture topology and replica health before starting runs.

**Never rely on an unguarded `COUNT(*)` right after seeding to assume data is ready.** Verify seeding completion and index catch-up via cluster/API state, then run inventory checks with proper scan consistency. Nor does a single `COUNT` prove field distributions are accurate.

### 6.5. Warm-Up, Steady State, and Cold Start Are Three Separate Measurements

| Phase | Purpose | What to Observe |
| --- | --- | --- |
| **Cold start** | Fresh API/SDK startup, TLS/connection setup, cold caches | Startup latency, first-request p99, connection storms |
| **Warm-up** | JIT, classloading, connection pools, plan caches, data caches settle | Shifting CPU, GC, and latency |
| **Steady state** | Measure once metrics stabilize | Throughput, percentiles, errors, node resources |
| **Soak / aging** | Catch leaks, GC drift, index/compaction pressure over time | Memory growth, latency drift, retries, expirations |

**Do not ignore cold starts** when autoscaling or rolling deploys happen frequently. Conversely, never treat the first 30 seconds of a freshly booted JVM as steady-state performance. Report each phase separately.

### 6.6. Prevent the Benchmark Setup from Distorting the System

- Provision plenty of load-generator CPU and network; if the driver hits 100% CPU, you are not measuring database capacity.
- Separate **seeding/verification** from measurement windows; never run `EXPLAIN`/heavy `timings` profiling on every steady-state query if profiling adds overhead.
- Overly aggressive metric scraping or 100% trace sampling can shift latency; record instrumentation overhead.
- Prevent concurrent CI jobs, backups, scheduled compactions, or other teams from sharing the cluster unlogged.
- Never run stress or failover tests on production or shared clusters without authorization and recovery plans; use isolated representative environments, synthetic/anonymized data, kill switches, and safe quotas.

## 7. What to Measure: End-to-End Histograms, Useful Throughput, and Saturation

### 7.1. Never Use Mean Latency as the Headline Conclusion

An API might serve 990 requests in 30 ms and 10 requests in 5 seconds. The average looks benign, yet **1% of users suffer 5-second waits**. Always:

- Report at least **p50, p95, p99** per operation class, plus p99.9 when sample counts justify.
- Record **histograms** or mergeable summaries rather than just a single mean.
- Include **sample count** and measurement window; p99 over 100 samples is far too noisy for critical SLAs.
- Track latency **including failed/timed-out requests** in a dedicated metric—never filter out failures and report p99 solely on "survivors."
- Separate warm-up, steady state, and degraded periods instead of mixing them into unlabeled percentiles.
- Report **offered rate**, **completed goodput**, **in-flight/queue counts**, and error rates to expose scenarios like "low p99 achieved by rejecting 70% of requests."

### 7.2. Measure by Layer

```mermaid
flowchart TB
    R["Logical HTTP request"]
    S["Spring Security / validation"]
    A["Application Service / DTO mapping"]
    C["Spring Data Repository / CouchbaseTemplate"]
    SDK["Java SDK: retry/dispatch/encode"]
    DB["Couchbase KV or SQL++/Index/Data"]
    R --> S --> A --> C --> SDK --> DB
```

A trace breakdown might look like:

```text
request_total = 270 ms
  ingress+auth = 15 ms
  service/business = 8 ms
  repository+converter = 22 ms
  SDK operation = 205 ms
      local queue/encode = 10 ms
      network/server/response = 195 ms
  response mapping + serialization = 20 ms
```

Numbers above are **illustrative only**; never naively sum overlapping child spans. In reactive flows, **wait/queue** time often sits off-CPU; measure wall-clock time, active threads, and in-flight operations to explain delays.

### 7.3. Micrometer Instrumentation at the Logical Service Boundary

Example timing an Order lookup via Spring Data:

```java
package com.example.shop.orders.application;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.stereotype.Service;

@Service
public class OrderReadService {
    private final OrderRepository repository;
    private final MeterRegistry meters;

    public OrderReadService(
            OrderRepository repository, MeterRegistry meters) {
        this.repository = repository;
        this.meters = meters;
    }

    public OrderDocument findById(String authorizedDocumentId) {
        Timer.Sample sample = Timer.start(meters);
        String outcome = "success";
        try {
            return repository.findById(authorizedDocumentId)
                    .orElseThrow(OrderNotFoundException::new);
        } catch (OrderNotFoundException notFound) {
            outcome = "not_found";
            throw notFound;
        } catch (RuntimeException failure) {
            outcome = "error";
            throw failure;
        } finally {
            sample.stop(meters.timer(
                    "orders.read.logical.duration",
                    "operation", "get_by_id",
                    "outcome", outcome));
        }
    }
}
```

`OrderRepository` and `OrderNotFoundException` are project-defined types; the method **assumes** tenant/resource authorization already ran in an outer layer. In real systems you can wrap the **entire service** to include auth and DTO mapping, using SDK spans for inner breakdown; this snippet primarily times the repository call.

**Never tag metrics with document IDs, emails, raw SQL++, or unbounded tenant IDs.** This timer alone only records raw observations; configure appropriate Micrometer/Prometheus histogram SLO buckets to compute reliable fleet-wide p95/p99 rather than assuming every backend exports percentiles automatically. Separate `success`/`not_found`/`error` outcomes cleanly.

### 7.4. The Java SDK Has Its Own Metrics and Tracing

Per Java SDK docs, request metrics can be exported via `LoggingMeter` or Micrometer/OpenTelemetry integrations, providing operation counts and latency percentiles per service/operation; request tracing and threshold logs aid slow-call investigation. SDK metrics **differ** from HTTP timers:

- SDK metrics measure **client/SDK operations**, potentially spanning internal retries and queue/dispatch waits while excluding Controller steps.
- Server query metrics measure **Query Service execution**, excluding HTTP mapping and serialization.
- API timers measure **logical requests**, which may invoke multiple KV or SQL++ operations.
- Transactions involve multiple attempts and document ops—never equate transaction p99 with KV p99.

Always check units when comparing across layers: SDK logs may print microseconds, HTTP timers often report seconds/milliseconds, and JSON timestamps use epoch milliseconds. **Never confuse 5,000 µs with 5,000 ms.**

To inspect slow calls, use threshold logging, orphan responses, and OpenTelemetry spans with **intentional sampling** to avoid heavy benchmark overhead. Record exporter and sampling configs in your manifest because instrumentation itself can shift p99.

### 7.5. Use a Multi-Dimensional Diagnostic Matrix

| Layer | Metrics | Warning Signals |
| --- | --- | --- |
| Client / load driver | Offered RPS, successful RPS, generator CPU | Driver failing to generate target load |
| Gateway / API | In-flight, queues, request p99, 4xx/5xx | App or gateway saturated |
| JVM | CPU, heap usage, GC pauses, allocations, threads | JSON mapping or GC driving latency |
| Reactor | Pending tasks, concurrency, backpressure, event-loop blocks | Not truly non-blocking |
| SDK | Retry/timeout reasons, dispatched requests, p99 by service | Network, endpoint, or queue instability |
| Data Service | Latency, ops/s, memory residency, disk I/O, replica load | KV saturated or cache misses |
| Index Service | Scan throughput, queues, resident %, index build/maintenance | Poor selectivity or index lag |
| Query Service | Query p99, queues, plan cache, sort/fetch cost, active requests | Query bottleneck or poor plan |
| Cluster | Rebalance/failover, compaction, disk usage, memory quotas | Operational or topology interference |

Only once you know **where the bottleneck sits** can you tune the right parameter. If HTTP p99 spikes due to JVM JSON serialization, raising Index Service memory quota will fix nothing.

## 8. Load Generation Models: Open-Loop, Closed-Loop, and Coordinated Omission

### 8.1. Closed-Loop Generators Hide Backend Slowdowns

In a closed-loop model, each virtual user waits for a response before sending the next request:

```text
virtual user #1:
  send -> wait response -> think time -> send ...
```

When the backend slows down, clients automatically send less often. Falling throughput lets the server catch its breath, making latency graphs look stable even though **real-world users arriving by wall clock** would pile up in queues.

An **open-loop / arrival-rate** model sends requests on a fixed schedule—e.g., 200 req/s—matching external user arrivals:

```text
arrival schedule:  t=0ms, 5ms, 10ms, 15ms, ...
responses:         may lag and overlap
```

Open-loop generators must still enforce **safety caps** on in-flight requests, connections, and queues so an overloaded backend does not take down shared test infrastructure. Record **offered** and **accepted/completed** rates separately.

### 8.2. Coordinated Omission Creates Artificially Pretty p99s

If a load generator only starts timing when a request is **actually sent** until response arrival, it omits the time a request **should have been sent** yet sat delayed behind thread or connection limits. When the backend stalls, fewer requests go out and histograms miss the wait.

To reduce bias:

1. Define an arrival schedule independent of response times.
2. Measure **scheduled-to-complete latency** (where supported) or apply appropriate histogram correction.
3. Record enqueue delays, connection waits, in-flight counts, and **missed-schedule** requests.
4. Report failures, timeouts, and offered load—not just successful-response p99.
5. Confirm load drivers retain spare CPU/network headroom.

No single load-driver mode fits all questions. Closed-loop helps explore fixed concurrent users; open-loop reveals capacity at **target arrival rates**. Always state the model used and its limitations.

### 8.3. Little's Law Sanity Checks

In steady state, approximately:

\[
L = \lambda W
\]

Where `L` is average requests inside the system, `λ` is completed throughput/s, and `W` is **average time inside the system** including queueing. Illustrative check: `λ=200/s`, `W=0.15s` → `L≈30` in-flight requests.

This relates **steady-state averages**—it is not `concurrency = RPS × p99`. If queues grow continuously, the system is not in steady state; never size thread pools mechanically from a transient measurement.

### 8.4. Define Load Steps Before Measuring

```text
Baseline target:      100 requests/s
Expected production:  250 requests/s
Peak planning:        400 requests/s
Stress until SLO fail: controlled ascending steps with safety caps
```

These rates are **scenario placeholders**; substitute real business traffic. Each step needs proper warm-up, enough measurement time for p99 samples, and cooldown/reset if workloads warm caches or mutate state.

If 300 req/s already violates the p99 SLO, 400 req/s is **not usable capacity** even if throughput is higher. Record the highest step meeting all latency, error, and correctness thresholds.

### 8.5. Avoid Flawed A/B Comparisons Caused by Mutating Datasets

A mixed `POST/PATCH/DELETE` benchmark shifts document counts, index sizes, and hot-key distributions. Running A then B back-to-back without resetting leaves B testing a different dataset.

Strategies:

- Restore a clean fixture snapshot before each run.
- Replay a **pre-generated deterministic command stream** with isolated IDs and identical outcome mixes.
- Give each run an isolated namespace with identical distributions and index topology.
- For soak tests, **intentionally observe dataset drift** rather than treating A and B as identical starting states.

Never switch load generators from insert-only/idempotent writes to `upsert` just to make resets easier; that changes the workload itself.

## 9. SQL++: Inspect `EXPLAIN`, Query Profiles, and Index Costs Before Adding Indexes

An index that speeds up a tiny dataset may fail when data grows 20x or tenant skew changes. Inspect the **query plan** and count scanned entries, fetches, and sorts before locking configuration.

### 9.1. Parameterized Baseline Query

```sql
SELECT META(o).id AS id,
       o.status,
       o.created_at_ms,
       o.total_minor
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = $tenantId
  AND o.lifecycle_state = "ACTIVE"
  AND o.status = $status
  AND o.created_at_ms >= $fromMillis
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT $pageSize;
```

Never interpolate `tenantId`, dates, or statuses into SQL++ strings. Parameter binding protects queries and stabilizes statement shapes. Test parameter sets reflecting **real frequency and selectivity**—never benchmark solely on a lucky tenant with 20 rows.

### 9.2. `EXPLAIN` Before and After Index Creation

```sql
EXPLAIN
SELECT META(o).id AS id,
       o.status,
       o.created_at_ms,
       o.total_minor
FROM `shop`.`sales`.`orders` AS o
WHERE o.tenant_id = "benchmark-tenant"
  AND o.lifecycle_state = "ACTIVE"
  AND o.status = "PAID"
  AND o.created_at_ms >= 1790000000000
ORDER BY o.created_at_ms DESC, META(o).id DESC
LIMIT 20;
```

`EXPLAIN` shows the execution plan chosen by the Query Service, not end-to-end p99. Check:

1. Which index is scanned, and whether `PrimaryScan` appears.
2. Expected scan/fetch counts and whether the index **covers** the query.
3. Out-of-index sorts, deep `OFFSET`, multiple `JOIN`s, or `UNNEST`/array operations.
4. `OR`, `MISSING`, `NULL`, or type discriminators weakening index eligibility.
5. Whether large documents are fetched just for a couple of fields.
6. Whether plans shift across tenants, statuses, or cardinalities.

Candidate test index:

```sql
CREATE INDEX ix_orders_tenant_state_status_time
ON `shop`.`sales`.`orders`(
    tenant_id,
    lifecycle_state,
    status,
    created_at_ms DESC
);
```

Do not claim this index **definitely** covers the `SELECT` or satisfies the full `ORDER BY` including `META(o).id`: inspect the actual plan and check whether `total_minor` triggers `Fetch`. You may need another index or query/pagination change; every new index costs RAM, disk, and **write maintenance**.

### 9.3. Query Profile `phases` and `timings`

Per Query Service docs, profiling supports `off`, `phases`, and `timings`. In Query Workbench or REST/cbq, enable `timings` **on representative samples** to inspect parser, planner, scan, fetch, sort, join, and aggregation times alongside operator item counts.

What to read:

| Profile Signal | Hypothesis to Verify |
| --- | --- |
| `IndexScan` processes huge entry counts | Low selectivity or suboptimal index keys |
| Heavy `Fetch` | Non-covering query or `SELECT` too wide |
| `Order`/sort high CPU/memory | Index does not satisfy `ORDER BY`, or deep page |
| High `Join` fan-out | Key design, relationship, or query shape issue |
| High planning time on dynamic SQL++ | Shifting statement shapes hurt plan cache |
| High queue/wait with short operators | Query Service overloaded or concurrency config |
| Fast Query Service, slow HTTP | Network, mapping, serialization, retries, client queues |

**Detailed profiling adds overhead and large profile payloads**; never leave `timings` enabled on every steady-state benchmark query without measuring its impact. Capture `EXPLAIN`/profile samples before and after config changes, then disable profiling to measure production-like p99.

The Java SDK can also return **Query metrics in metadata** when enabled:

```java
import com.couchbase.client.java.query.QueryResult;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

QueryResult result = cluster.query(
        sql, queryOptions().parameters(params)
                .readonly(true).metrics(true));
var rows = result.rowsAsObject(); // Consume to confirm row count.

result.metaData().metrics().ifPresent(metrics -> {
    System.out.println("Query execution: "
            + metrics.executionTime());
    System.out.println("Query elapsed: "
            + metrics.elapsedTime());
});
```

Here `cluster`, `sql`, and `params` are adapter-managed variables—never raw SQL from an API caller. `executionTime` and `elapsedTime` reflect **Query Service timings** per metadata contract and do not replace end-to-end HTTP/client timers. Record any enabled metrics/profiling overhead in the benchmark manifest.

### 9.4. `NOT_BOUNDED` and `REQUEST_PLUS` Are Not Equivalent

```java
import com.couchbase.client.java.query.QueryScanConsistency;
import static com.couchbase.client.java.query.QueryOptions.queryOptions;

var result = cluster.query(
    "SELECT META(o).id AS id, o.status " +
    "FROM `shop`.`sales`.`orders` AS o " +
    "WHERE o.tenant_id = $tenantId AND o.status = $status",
    queryOptions()
        .parameters(com.couchbase.client.java.json.JsonObject.create()
            .put("tenantId", trustedTenantId)
            .put("status", "PAID"))
        .scanConsistency(QueryScanConsistency.REQUEST_PLUS)
        .readonly(true)
);
```

`REQUEST_PLUS` waits for secondary indexes to catch up per consistency contract, raising latency above `NOT_BOUNDED` during Index Service lag. When an application requires fresh post-mutation reads, benchmarks must hold that **mandatory** consistency constant across compared configurations.

A query returning stale data with low p95 is **never a winning choice** for workflows requiring read-your-writes. Conversely, reporting screens tolerating eventual consistency may pick weaker settings—provided policy and tests document it clearly.

### 9.5. Compare Queries by Returned Rows AND Backend Work

Latency alone is insufficient. For `LIMIT 20`:

```text
Scenario A:  scan 20 index entries   -> return 20 rows
Scenario B:  scan 500,000 entries    -> return 20 rows
```

Scenario B might look fast when indexes sit hot in RAM under light load, yet collapse at p99 under concurrent tenants or disk-resident scans. Track scanned entries, fetched documents, result sizes, sorts, and Query/Index CPU/disk.

### 9.6. Prepared Queries and `adhoc(false)`

The Java SDK supports prepared-statement execution via `queryOptions().adhoc(false)` per version. Prepared plans can trim planning overhead for repeated queries, though:

- Gains depend on **stable query shapes** and Query Service environment.
- Dynamic SQL++ with many `WHERE`/`ORDER BY` permutations fragments the plan cache.
- Plan caches interact with DDL/index changes, Query Service topology, and versions.
- Prepared plans cannot fix **missing indexes or poor selectivity**.

Compare `adhoc(true)` vs. `adhoc(false)` under **identical semantics, workloads, cache/warm-up, and SLOs**, recording plan behavior. Never enable `adhoc(false)` blindly everywhere based on one tuned query.

## 10. Measuring Write Costs: CAS, Durability, TTL, and Transactions

Distinct write operations must never be lumped into a single "Couchbase write latency":

| Operation | Impact to Measure | Correctness Caveat |
| --- | --- | --- |
| `insert` | ID generation, duplicate rate, write/index maintenance | Create-only; do not substitute `upsert` |
| `replace` + CAS | Read-modify-write, conflicts/retries | Re-read and re-check domain rules on conflict |
| `upsert` | Full-document write, CAS/expiry changes | Can silently overwrite existing data |
| `mutateIn` | Sub-document path updates | Not automatically faster than full replace on all schemas |
| Durable write | Replication/persistence acknowledgments | Keep durability aligned with business rules |
| Multi-document transaction | Coordinator, metadata, retries/commit | Ensures documents commit or abort together |
| TTL / expiry bursts | Expiration metadata, cleanup/index churn | Never use TTL to drive business workflows |

### 10.1. Two CAS Measurements: Low Contention vs. Hot Keys

```text
CAS-cold: every worker updates a distinct ID
CAS-hot:  100 workers update the same ID or small ID group
```

For CAS-hot, measure:

- Conflicts per 1,000 logical updates.
- Read-retry cycles after conflicts.
- **Logical update** p95/p99 latency—not just the final succeeding `replace`.
- Committed **valid updates/s**—not raw `save` attempt counts.
- Zero lost updates or invalid state transitions.

Measuring unguarded `upsert` throughput looks faster yet violates the **same correctness contract**. CAS retry policies need bounded attempts and latency budgets so hot keys cannot cause runaway tail latency.

### 10.2. Segment Durability by Business Profile

```java
import com.couchbase.client.java.durability.DurabilityLevel;
import static com.couchbase.client.java.kv.UpsertOptions.upsertOptions;

collection.upsert(key, body,
        upsertOptions().durability(DurabilityLevel.MAJORITY));
```

Compare durability levels **only when product rules allow comparing options**. Never declare "`NONE` beats `MAJORITY`" solely on latency; they offer different survival guarantees. Record available replicas, placement, disk persistence, and failover state, benchmarking durable writes on **identical topology**.

### 10.3. Transactions Involve Multiple I/Os and Internal Retries

Creating an Order with receipt and outbox:

```text
Transaction:
  INSERT Order(orderId)
  INSERT Receipt(commandId)
  INSERT Outbox(eventId)
```

Never compare this transaction's latency against **one** `collection.insert(order)` and attribute the gap to framework overhead. The document counts and guarantees differ completely.

To isolate transaction overhead cleanly, compare a non-atomic multi-mutation baseline against the transactional variant across the **exact same** 3 documents/sizes, explicitly noting the baseline **lacks atomicity**. Final decisions must weigh partial-failure fallout, reconciliation, and correctness—not latency alone.

### 10.4. `@Version`, Expiry, and Index Write Amplification

- `@Version` maps to CAS metadata; its cost stems from **read-modify-write round trips and conflict retries**, not mysterious JVM hashing.
- Having many secondary indexes on a document amplifies write maintenance. Measure write-heavy workloads **before and after adding indexes**, not just query reads.
- `@Document(expiry=...)` / SDK expiry expires records over time; track **active dataset state** across long runs.
- `replace` without `preserveExpiry` can reset expiry; never alter retention semantics just for better latency. Verify expiry metadata per version/config.
- Ambiguous commit timeouts in transactions/SDK retries need receipts/reconciliation; **never generate fresh IDs on retry** inside benchmarks, or operation counts and duplicate records skew results.

### 10.5. Never Measure Only "Mutations Submitted"

An async SDK benchmark can boast huge throughput if it counts requests at **submission** rather than **acknowledgment/commit**:

```text
submitted  = 50,000 mutations
completed  = 32,000 acknowledged
timed out  = 15,000
pending    = 3,000
```

Useful throughput is not 50,000; measure completions, failures/ambiguous outcomes, and side-effect correctness. In transactions, success requires commit confirmation per contract; classify ambiguous outcomes **separately** rather than assuming success or failure.

## 11. Spring Data Repository, Template, SDK, and Reactive: Compare Fair Abstraction Layers

Framework overhead can matter, yet before claiming "Spring Data is slow," prove both paths perform **identical I/O and serialization/mapping**.

### 11.1. Fair Comparison Matrix

| Access Path | Operation Pattern | What Must Stay Identical |
| --- | --- | --- |
| SDK KV | `collection.get(id)` + JSON decode | Same ID, fields, type conversions, timeout |
| Repository KV | `repository.findById(id)` | Same collection, `@Document/@Field/@Version`, mapping |
| Template KV | `template.findById(Entity.class).one(id)` | Same entity mapping and ID |
| SDK SQL++ | `cluster.query(statement, options)` | Same WHERE, params, consistency, projection, row count |
| Repository `@Query` | `@Query` mapping/projection | Same SQL++ semantics, type filter, result type |
| Template Query | `findByQuery`/`QueryCriteria` | Equivalent predicates, sort, pagination, count |
| Reactive SDK/repo | `Mono`/`Flux` consumed to completion | Same payload, concurrency, backpressure, timeout |

**Never compare** `repository.findById` (KV) against an unindexed SQL++ `SELECT *` and blame "ORM overhead." The gap stems from **Data Service vs. Query/Index Service** and query plans, not converters.

### 11.2. Measuring JSON Mapping and Projections

Example entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.*;

@Document
@Scope("sales")
@Collection("orders")
public class OrderDocument {
    @Id private String id;
    @Field("tenant_id") private String tenantId;
    @Field("status") private String status;
    @Field("total_minor") private Long totalMinor;
    @Field("items") private java.util.List<OrderItemDocument> items;
    @Version private Long version;
    public OrderDocument() {}
    // Actual constructors/getters/setters omitted.
}
```

A list query needs only `id, status, totalMinor`. Fetching full entities embedding hundreds of items only to map a 3-field DTO inflates:

- Network bytes from Data Service.
- Java object allocations and GC pressure.
- Converter and nested-item mapping CPU.
- Spring Boot instance CPU and heap usage.

To benchmark projections, keep **identical** endpoints, authorization, and pagination semantics, comparing narrow `SELECT` projections against full-entity fetches. Verify `@Field` mappings, `_class` discriminators, and audit fields—**never strip fields needed for permission checks**.

### 11.3. Mapping Overhead Varies with Schema Shape

Do not benchmark converters with `items=[]` if production has large p99 nested arrays. Test across sizes:

```text
Small:  1 KB,   1–2 nested items
Medium: 10 KB, 10–20 nested items
Large:  50 KB, 80+ nested items
Legacy: MISSING/NULL fields, schema v1
```

Replace these **sample tiers** using your real size histogram. When optimizing DTO mapping, keep `NULL`/`MISSING` semantics and data identical, without dropping `@Version`/CAS or tenant authorization.

### 11.4. Reactive Benchmarks Must Not Time Publisher Construction Alone

```java
// WRONG: no I/O occurred, only constructed a publisher.
long start = System.nanoTime();
Mono<GetResult> pending = collection.reactive().get(documentId);
long bogusLatency = System.nanoTime() - start;
```

Measure the real subscription lifecycle instead:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import com.couchbase.client.java.kv.GetResult;
import reactor.core.publisher.Mono;

public Mono<GetResult> getMeasured(
        com.couchbase.client.java.ReactiveCollection collection,
        String documentId,
        MeterRegistry meters) {

    return Mono.defer(() -> {
        Timer.Sample sample = Timer.start(meters);
        return collection.get(documentId)
                .doFinally(signal -> sample.stop(
                        meters.timer("orders.kv.reactive.duration",
                                "operation", "get",
                                "signal", signal.name())));
    });
}
```

This helper takes an SDK `ReactiveCollection` and times **one subscription**. `doFinally` fires on complete, error, or cancel, so **classify signals** rather than counting `CANCEL` as success; on timeouts or cancellations, mutations can still commit server-side. Never use raw IDs as metric tags.

In load generators, subscribe, consume outputs, record outcomes, bound in-flight concurrency, and await terminal signals. `.block()` may be used inside an **intentionally blocking driver**, never on a WebFlux request path; match test/client style so reactive behavior is measured faithfully.

### 11.5. Synchronous vs. Reactive Win Under Different Conditions

Reactive I/O shines when many operations await I/O concurrently and blocking threads would pile up; however:

- At low concurrency, gains may be negligible or offset by operator/converter overhead.
- On CPU-bound mapping or JSON parsing, reactive does not magically reduce CPU cost.
- Misconfigured backpressure or in-flight limits can swell heaps or overload the SDK/Query Service.
- Excessive `publishOn`/scheduler hops add context-switching overhead.
- Blocking calls inside reactive pipelines stall event loops.
- Document thread models, JVM GC, memory, and app replica counts in reports.

Test the **complete request path** across multiple concurrency levels, measuring threads, heap/GC, p95/p99, throughput, errors, and CPU. Never decide to replace all `CouchbaseRepository` usages with `ReactiveCouchbaseRepository` based on a `Mono.just()` microbenchmark.

### 11.6. `CouchbaseTemplate`, Derived Queries, and `QueryCriteria`

A dynamic query:

```java
import org.springframework.data.couchbase.core.query.Query;
import org.springframework.data.couchbase.core.query.QueryCriteria;

Query query = Query.query(
    QueryCriteria.where("tenantId").is(trustedTenantId));
query.addCriteria(
    QueryCriteria.where("lifecycleState").is("ACTIVE"));
query.addCriteria(
    QueryCriteria.where("status").is("PAID"));
```

In production, `QueryCriteria`/Template translates Java property names to persisted JSON `@Field` aliases, adds type filters, and builds final SQL++. When comparing against raw SDK SQL++, inspect the **actual generated SQL++** (redacting sensitive values in logs) and match sorting, paging, and counts—never assume two queries match just because both mention `status`.

**Never reuse a mutable `Query` inside a singleton across concurrent requests.** That risks tenant data leaks and benchmark race conditions; build a fresh `Query` per invocation/subscription, caching only immutable statement templates where appropriate.

## 12. Topology and Networking: Pinpoint Bottlenecks Before Tweaking Knobs

### 12.1. When the Data Service Saturates

Symptoms include rising KV p99, falling memory residency, high disk I/O, active/replica traffic contention, and SDK timeouts/retries.

Hypotheses to test:

- Working set no longer fits in RAM, causing disk fetches.
- Hot keys or top tenants overload specific partitions/nodes.
- Huge p99 document sizes or full-JSON fetches when only a few fields are needed.
- Durable writes, compaction, or backups competing for disk I/O.
- Multiple writers contending on the same key causing CAS conflicts/retries.

Never treat "increase KV timeout" as a fix. Longer timeouts simply hold more requests in queues longer, worsening HTTP p99. Inspect resource metrics, topology, and data design.

### 12.2. When the Index Service Saturates

Queries whose predicates mismatch indexes, or write-heavy workloads maintaining too many GSIs, overload the Index Service. Check:

- Index resident percentage / working set.
- Index scan rates and entries scanned per query.
- Index write/maintenance latency and mutation backlog.
- Index memory and storage pressure.
- Index placement/replicas and rebalance impact.

Always test proposed composite indexes under a **write-heavy mix**; testing list queries alone hides mutation overhead.

### 12.3. When the Query Service Saturates

Query Service parses/plans/executes SQL++, coordinates `IndexScan`, `Fetch`, `Sort`/`Join`/`Aggregate`, and streams rows to the SDK. If execution stalls:

- Inspect `EXPLAIN`/profiles, `SELECT *`, deep `OFFSET`, `UNNEST`, and fan-out `JOIN`s.
- Check query concurrency, queue depth, timeouts, and memory.
- Measure prepared-plan benefits/overhead on representative statement shapes.
- Check whether `REQUEST_PLUS` is waiting on index catch-up.
- Separate reporting/batch jobs from interactive queries where applicable.

Raising `queryTimeout` will not make a query scanning millions of entries for 20 rows efficient.

### 12.4. Network RTT and AZ Placement

Measure separately:

```text
API -> Data Service        RTT distribution
API -> Query Service       RTT distribution
Query -> Index/Data        east-west traffic
TLS handshakes             cold connections
Payload bytes              request/response sizes
Cross-AZ / cross-region    latency + egress costs
```

Measuring "latency on a laptop colocated with Couchbase" and extrapolating to API pods in another AZ is invalid. TLS, connection reuse, and proxies affect cold first requests differently from steady state. Measure both real client paths and same-AZ runs (to isolate network RTT), **never merging** two topologies into one benchmark.

### 12.5. Connection and Client Lifecycles Are Measurement Variables Too

In Spring Boot, let the application lifecycle manage `Cluster`/SDK clients and reuse connections; creating `Cluster.connect()` per **HTTP request** adds DNS/TLS/bootstrap overhead and stresses the cluster.

When benchmarking:

1. Record JVM/app instance counts and SDK clients per instance.
2. Separate cold initialization from steady-state operations.
3. Measure connection/socket counts and pending operations.
4. Scale app replicas **while holding client count per instance fixed** when testing app scale-out.
5. When changing network or container CPU, do not simultaneously tweak all timeouts and concurrency knobs, or root causes become untraceable.

### 12.6. Collection/Cluster Tenant Isolation Affects Benchmarks

A shared collection with `WHERE tenant_id = ...` differs from per-tenant collections in index/keyspace counts, DDLs, connection routing, and cache locality. To evaluate multi-tenancy models, test:

- One large tenant alongside many small tenants concurrently.
- Queries and secondary indexes under each model.
- Storage isolation, RBAC, tenant routing, and migration/rebalance costs.
- Cross-tenant admin reports and index maintenance burden.

**Never drop tenant predicates or authorization to inflate throughput.** A configuration querying an entire collection without tenant scoping is a design flaw, not an optimization.

## 13. Controlled A/B Testing: From Baseline to Decision

### 13.1. Change One Variable at a Time

Suppose you are deciding whether to add index `ix_orders_tenant_state_status_time`. Process:

1. Hold seed data, existing indexes, topology, SDK/JVM versions, network, and query statements fixed.
2. Run **A (baseline)** with current indexes.
3. Run **B** after adding the new index, waiting for build completion and stability.
4. Verify both configurations return **identical rows, totals, and sorting** across Q1–Q5.
5. Run planned repetitions with matched warm-up, offered load, and traffic mix.
6. Measure not only query p95/p99, but also **write p99, index storage, CPU, and memory**.
7. Run **A-B-A** (if index rollback is feasible) to catch cluster-warming or time-drift artifacts instead of crediting everything to the index.
8. Decide against pre-agreed SLOs and trade-offs.

If in Run B you add an index while simultaneously scaling Query nodes, changing GC, and bumping JVM CPU, you cannot credit improvements to **the index**. When coupled changes are unavoidable, treat it as a **combined configuration** and use an explicit multi-factor matrix.

### 13.2. Hypothetical Results Table for Analysis Practice

**Note: ALL numbers below are hypothetical scenarios for practicing analysis; they are not measured results from this lesson.**

| Metric at 300 Offered RPS | A: Current Index | B: Add Composite Index | C: Index + Higher Query Concurrency |
| --- | ---: | ---: | ---: |
| List query p95 | 310 ms | 205 ms | 190 ms |
| List query p99 | 680 ms | 460 ms | 430 ms |
| Write p99 (CAS + insert mix) | 300 ms | 410 ms | 620 ms |
| Logical success rate | 99.9% | 99.9% | 99.2% |
| Completed goodput | 299.7 RPS | 299.7 RPS | 297.6 RPS |
| Index memory footprint | 1.0x | 1.3x | 1.3x |
| Peak Query CPU | 60% | 65% | 95% |
| Data/index correctness | PASS | PASS | PASS |

Suppose **query p99 SLO < 700 ms**, **write p99 SLO < 500 ms**, error rate < 0.2%, and memory quota accommodates 1.3x index footprint:

- **A passes** yet leaves minimal headroom on query p99.
- **B looks promising** if gains repeat consistently across Q1–Q5, profiles confirm reduced scans/fetches, and index cost stays within budget.
- **C fails write p99 and error budget** despite lower query p99 than B. Never pick C over one attractive cell.

This is **conditional reasoning**; never deploy based on a hypothetical table. Real measurements, uncertainty bounds, degraded tests, and rollout guards are required first.

### 13.3. Never Average Per-Run p99s and Call It "Overall p99"

Suppose five runs yield p99 values: 440, 470, 455, 520, 445 ms. Their arithmetic mean does not equal the p99 of the **combined sample distribution**; percentiles **do not average linearly** like means.

Sound reporting practice:

- Archive histograms/raw summaries with **sample counts** and start/end timestamps per run.
- Report medians/ranges across repetitions and compute confidence intervals via appropriate bootstrap methods, documenting sampling rules.
- If merging histograms, compute percentiles from the **merged distribution**, not by averaging p99s.
- When workloads exhibit autocorrelation or bursts, avoid treating individual requests as independent; use block/time-window bootstrapping.
- For p99.9 or very low error rates, gather sufficient requests; insufficient samples must be marked `INCONCLUSIVE`, never rounded into certainty.

Never run one 60-second test and declare a 3% improvement real when cluster noise is 5–10%.

### 13.4. Control Cache and Warm-Up Drift

Cache warmth often shifts with execution order:

```text
A first:   cold disk, cold plan cache
B second:  warm data/index caches left by A
```

If B runs faster, the configuration may not be the reason. Instead:

- Warm both A and B to a defined state using identical scripts.
- Reset/restore snapshots or isolate cold-start runs.
- Alternate A-B-A / B-A-B sequences where feasible to expose drift.
- Record cache residency, working set, and JIT/GC metrics.
- Separate cold-start, steady-state, and soak conclusions.

**Never flush production caches to "test cold starts"**; cache-clearing experiments belong strictly in authorized test environments with runbooks.

### 13.5. Winning Configurations Must State Applicability Scope

A complete conclusion reads like:

> "On dataset distribution X, topology Y, Java SDK Z, and workload W at 300–400 offered RPS, Index B reduced query p99 across repeated histograms while keeping write p99 and errors within SLOs. Validated for tested tenant sizes and page depths; unverified at 3x larger tenants, prolonged failovers, or elevated cross-region RTT."

Never claim "Couchbase is 4x faster than X" from testing one endpoint, one tenant, and a tiny cluster without verifying semantic equivalence.

## 14. Testing Under Faults and Operational Events

Production does not stay in an ideal steady state. At minimum, test scenarios selected **by real operational risk**:

| Scenario | Simulated Condition | Key Metrics |
| --- | --- | --- |
| App rolling restart | SDK bootstraps, connections re-warm | Cold-start p99, connection bursts, failed requests |
| Data node unavailable (staging) | Rebalance/failover per runbook | KV timeouts/retries, durable write failures, recovery |
| Index Service backlog | Write-heavy burst or index maintenance | SQL++ `REQUEST_PLUS` waits, query p99, index lag |
| Query node saturation | Reporting + interactive `SELECT`s | Query queues, p99, goodput |
| Increased network RTT | AZ/network impairment via fault proxy | SDK dispatch latency, timeouts, retries |
| TTL / expiry wave | Mass session/cache expiration | Data/index load, background cleanup lag |
| Hot-key CAS contention | Many writers on one document | Conflict counts, write p99, goodput |
| Batch export / backup | Concurrent Query/I/O alongside CRUD | Cross-workload interference, headroom |
| GC pressure | High heap/allocations with large docs | JVM pauses, app p99, memory |
| Auth/policy store latency | Slow permission checks | HTTP p99 vs. SDK p99 |

### 14.1. Stress Testing Finds Where SLOs Break, Not How to Wreck the Cluster

Step up offered load under **safe ceilings** to find:

- Where p99 crosses the SLO threshold.
- Where error/timeout rates jump abruptly.
- Where queues/in-flight climb without goodput gains.
- Which node or service saturates first.
- When load drops back down, whether latency/errors recover or stay unstable.

If overload triggers a retry storm, **measuring only accepted throughput** misses amplification. Track internal SDK retries, logical app retries, timeouts, and cancellations.

### 14.2. Soak Tests Reveal Issues Invisible in 5-Minute Benchmarks

Sufficiently long soak runs under realistic workloads uncover:

- Gradual JVM heap/GC and direct memory growth.
- Index storage growth, fragmentation, and compaction pressure.
- Growing TTL cleanup or event/outbox backlogs.
- Plan cache or statement-shape accumulation and resource leaks.
- SDK connection/thread leaks from mismanaged client lifecycles.
- Falling memory residency from data growth and tenant skew.

Match soak duration to business cycles and environment limits: if the heaviest hourly job runs once an hour, a 5-minute run misses it. Define safety stop thresholds when resources breach bounds rather than blindly forcing completion.

### 14.3. Failover Tests Measure **Fault Tolerance**, Not Speed Optimized by Dropping Replicas

When running degraded scenarios:

- Timestamp fault injection and recovery phases clearly.
- Distinguish succeeded requests, definitive errors, and **ambiguous mutation outcomes**.
- Never mint fresh IDs when retrying order creation; verify receipts/transactions.
- Measure p99 inside the fault window separately from steady state.
- Validate data integrity post-recovery: consistency, CAS/versions, missing/duplicate docs.
- Never drop durability or replica counts during fault tests for lower latency unless specifically studying that trade-off.

**Run failover/rebalance tests strictly on authorized clusters with disposable data and recovery procedures.** For production, analyze incident history and real traces rather than injecting faults.

## 15. Anti-Patterns That Make Benchmarks "Fast" Yet Wrong

| Anti-Pattern | Why It Is Wrong | Fix |
| --- | --- | --- |
| Only 1,000 docs on one local node | Unrepresentative working set, indexes, network | Seed realistic distributions and topology |
| Reporting only average latency | Hides p95/p99 tail and timeouts | Histograms, latency per operation/outcome |
| Measuring only completed RPS | Hides backlogs/drops when offered load exceeds capacity | Offered vs. completed, queues, in-flight |
| Closed-loop without recording arrival schedule | Coordinated omission | Open-loop or arrival-corrected reporting |
| Comparing raw SDK GET against SQL++ `SELECT` | Different I/O paths | Compare identical ops/semantics; note layer costs |
| Reactive benchmark without subscribing | Measures publisher instantiation only | Consume terminal signals; bound concurrency |
| Changing index and adding nodes together | Confounds root cause | Isolate one variable or run factorial matrix |
| Running query tests while index is `BUILDING` | Measures index-build contention | Wait for `ONLINE`; test builds separately |
| Uniformly random keys everywhere | Misses hot-key/tenant skew | Weighted distributions and histograms |
| Dropping tenant/auth filters for speed | Breaks correctness contract, leaks data | Preserve authorization and query parity |
| Treating `NOT_BOUNDED` and `REQUEST_PLUS` alike | Different consistency guarantees | Keep consistency fixed per SLO |
| Comparing 1 `insert` vs. 3-doc transaction | Different doc counts and guarantees | Match workload and document trade-offs |
| Replacing CAS/insert-only with `upsert` to win | Risks lost updates or duplicates | Preserve business invariants |
| Excluding retries/timeouts from stats | Artificially pretty success latency | Report all outcomes and retry amplification |
| Skipping dataset resets between A and B | A and B run on different states | Restore snapshots or deterministic streams |
| Ignoring load-driver CPU/GC/network | Driver becomes hidden bottleneck | Ensure driver capacity headroom |
| One 30-second run claiming 2% improvement | Within noise/randomness | Repetitions, uncertainty bounds, A-B-A |
| Picking config by peak max RPS | Violates p99/error SLOs | Pick highest goodput inside SLO |
| Skipping write-heavy tests after adding index | Ignores write amplification | Mixed load before/after index |
| Ignoring TTL/compaction/maintenance | Misses real operational phases | Include steady, soak, and degraded profiles |

**Crucial yardstick:** a benchmark only justifies decisions if it returns accurate data, enforces permissions, keeps durability/consistency, and stays inside SLO bounds. Otherwise, "faster" simply means **skipping required work**.

## 16. Verification Matrix: Test Both Correctness and Performance

A load test reporting "200 req/s, p95 = 80 ms" alone does not prove correctness. Trustworthy benchmarks sit inside **unit, integration, contract, and chaos tests** ensuring Variants A and B perform equivalent work.

### 16.1. Data and Workload Matrix

| Axis | Values to Cover | Assertions |
| --- | --- | --- |
| Document size | Small, median, p95, p99 | Accurate row/entity mapping; no dropped fields |
| Tenant | Largest, median, long-tail | Zero cross-tenant leaks; weighted request share |
| Key popularity | Hot, warm, cold | Recorded conflict and cache-hit distributions |
| Query selectivity | High / medium / low | `LIMIT`, row counts, query plan, p99 |
| Page depth | First, middle, deep | Accurate sorting/pagination; cost recorded |
| Schema | v1/v2, `MISSING`, `NULL`, nested arrays | Equivalent converter/SQL++ semantics |
| Lifecycle | ACTIVE, soft-deleted, TTL-expired | Queries/responses obey retention policy |
| Mutations | Insert, duplicate, CAS update, hot-key | Exact owner/version; no duplicated commands |
| Durability | Default and domain-mandated levels | Never trade guarantees for latency quietly |
| Consistency | `NOT_BOUNDED` vs. `REQUEST_PLUS` per use case | Matches freshness policy |
| Service health | Healthy, index lag, rebalance/failover | Classify timeout/unknown; zero data loss |
| Load | Baseline, peak, stress, soak | Goodput, p99, and errors vs. SLOs |

### 16.2. Correctness Assertions for Two-Layer Queries

Example for the Order list endpoint:

```text
Expected (authoritative fixture):
  tenant=store-A, state=ACTIVE, status=PAID, fromMillis=T
  expectedIds = {A1, A4, A7}

Benchmark A: @Query/Repository
Benchmark B: SDK parameterized SQL++
Benchmark C: Template/QueryCriteria

Before recording latency:
  assert rowsA.ids == expectedIds
  assert rowsB.ids == expectedIds
  assert rowsC.ids == expectedIds
  assert sort/order/page semantics match
  assert authorized tenant/resource predicates remain
```

If B returns 2 rows while A returns 3 due to `_class` discriminators or `MISSING` handling differences, **never report B as "20% faster."** Reconcile semantics and mapping parity first.

### 16.3. Correctness Assertions for Concurrent Writes

Scenario with 50 requests concurrently editing one hot Order:

- Every command carries a unique `commandId` and clear business preconditions.
- CAS conflicts are counted; zero lost updates from omitting CAS.
- Bounded retries never produce duplicate events or receipts.
- Final state reflects **committed** commands, not raw attempt counts.
- On ambiguous timeouts, state moves to **UNKNOWN** for reconciliation rather than assuming rollback.
- Unauthorized tenant/role or invalid-state writes are rejected before mutating.

This acts as the correctness gate before comparing CAS-hot latencies across configs.

### 16.4. Testing KV and SQL++ Reads After Mutations

```text
T0: INSERT Order K succeeds via KV.
T1: GET K via KV sees the document.
T2: Secondary-index SELECT with NOT_BOUNDED may not see K yet.
T3: SELECT with REQUEST_PLUS or read-your-writes contract sees K
    once the index catches up.
```

Do not treat T2 as "a query bug needing 100 retries," nor treat T3's index wait as "unexplained framework slowness." Tie each check to its consistency contract and record the cost. On shared test clusters, use **isolated document IDs** and clean up safely—avoid un-scoped `DELETE FROM collection` statements lacking tenant/test prefixes.

### 16.5. Performance Regression in CI: Pick the Right Test Layer

| Test Type | Run Frequency | Purpose |
| --- | --- | --- |
| Unit converter / key builder | Every commit | Correctness and generator distributions |
| Spring Data integration on small data | Regular CI | Mapping, `QueryCriteria`, type discriminators |
| `EXPLAIN` shape / index smoke test | On query/index/SDK changes | Catch full scans and unexpected sorts |
| Serializer/mapper microbenchmark | On converter edits | CPU/allocations across document sizes |
| Representative end-to-end load | Scheduled / sensitive PRs | p95/p99, goodput, errors, headroom |
| Soak / stress / failover | Scheduled staging / releases | Capacity and resilience |

You do not need a 3-hour, 5-million-document run on every commit; build a **tiered test pyramid**. Small CI benchmarks cannot prove production capacity, yet catch broken mappings or query plans before expensive runs.

## 17. Runbook: Isolate the Bottleneck Before Picking an Experiment

### 17.1. When List API p99 Spikes, Follow This Order

1. **Confirm scope:** cluster, tenant, traffic hour, query counts, p99 sample size, errors/timeouts.
2. **Inspect end-to-end traces:** is time spent in authorization, Spring Data, SDK, network, Query Service, or serialization?
3. **Inspect actual SQL++:** tenant/state predicates, `OR`, `ORDER BY`, `LIMIT/OFFSET`, dynamic parameters, and type filters.
4. **Run `EXPLAIN`** across representative queries/tenants/selectivities.
5. **Enable targeted profiling:** check index scan, fetch, sort, plan, and queues without turning heavy overhead onto every query.
6. **Correlate server metrics:** Query/Index CPU, memory, index residency, disk, and backlogs.
7. **Design one change:** composite/covering index, keyset pagination, projection, read model, or query rewrite.
8. **Run A/B benchmark** with identical data/workload, checking write p99 and index maintenance too.
9. **Evaluate SLOs and trade-offs**, including storage/memory cost and any consistency changes.
10. **Controlled rollout**, re-measure, and keep a rollback plan ready.

If profiles show 80% of latency sits in SDK network RTT, adding another index will not help. If Query Service takes 10 ms while HTTP takes 500 ms, look at the other layers.

### 17.2. When KV Get p99 Spikes

1. Verify identical document keys and JSON sizes between benchmark and production.
2. Check client lifecycle/TLS connection reuse, network RTT, and SDK retries.
3. Measure Data Service p99 per node, CPU, memory residency, and disk IOPS.
4. Compare hot vs. cold key traffic; check skew and tenant interference.
5. Inspect JVM JSON decoding and GC if document p99 sizes are huge.
6. Only after isolating the cause, adjust resources, tune concurrency, or trim payloads.

**Never switch a KV get path to SQL++ `SELECT` hoping to "optimize" when no query predicate is needed.** Once keys are known, KV is typically cleaner by bypassing Query and Index Services—still verify on your real workflow.

### 17.3. When Write p99 Spikes After Adding an Index

1. Compare write throughput and p99 before and after the DDL change.
2. Inspect Index Service maintenance load and memory/disk pressure.
3. Audit which indexes read queries actually use; look for redundant or overlapping indexes.
4. Measure CAS conflicts, durable write latencies, and transaction timings rather than blaming everything on indexes.
5. Separate write-heavy and mixed workloads; check if hot tenant keys cause contention.
6. Decide to **keep, modify, or drop the index** based on aggregate SLOs—not one query.

### 17.4. When Throughput Rises Yet Error Rates Climb

```text
Offered: 500 requests/s
Completed goodput: 350 requests/s
Timed out / rejected: 150 requests/s
Mean success latency: 60 ms
```

A dashboard showing only mean success latency creates the illusion that "it's still fast." In reality **30% of requests failed**. Lower offered rates / cap concurrency, locate saturation, check retry tokens and circuit breakers, and measure capacity at the level **meeting SLOs** instead of calling 500 successful throughput.

### 17.5. Recognizing Inconclusive Results

Mark results `INCONCLUSIVE` whenever:

- Server, SDK, index, or topology versions are unknown.
- Load drivers saturated or omitted stalled requests without measurement.
- Variants A and B used different datasets or semantics.
- Sample counts are too small to estimate p99/p99.9.
- Unlogged backups or rebalances interfered during the run.
- Error, timeout, or unknown-transaction metrics were not recorded.
- Measured differences fall inside inter-run noise.
- Required write-heavy or degraded workloads were not tested alongside the change.

An "inconclusive" verdict is **far safer** than shipping an unverified config onto live data.

## 18. Pre-Decision Benchmark Checklist

### 18.1. Goals and Correctness

1. Are the decision question and falsifiable hypothesis stated clearly?
2. Are SLOs defined for p95/p99, goodput, error rates, and durability/consistency?
3. Are end-to-end latencies separated from SDK/Query Service latencies?
4. Do the same queries/operations in A and B return **identical data, permissions, and sorting**?
5. Are tenant/resource authorization, CAS, idempotency, TTL, and transaction guarantees preserved?
6. Are outcomes classified into `SUCCESS`, `FAILED`, `TIMEOUT`, and `UNKNOWN`?

### 18.2. Representative Data

1. Does the dataset have measured document/byte counts and **JSON size quantiles**?
2. Does it include tenant/key skew, hot/cold working sets, and field cardinality/selectivity?
3. Does it reflect realistic nested arrays, `MISSING`/`NULL`, schema versions, soft deletes, and TTL?
4. Do create/update/CAS-conflict/durable-write/transaction ratios mirror production?
5. Has the dataset undergone aging/maintenance if production is not freshly seeded?
6. Is test data authorized, anonymized/synthetic, and free of leaked PII?
7. Do generators/snapshots record seeds, fingerprints, and validated distributions?

### 18.3. Topology and Environment

1. Are Server, SDK, Spring Data, JDK versions, and dependency BOMs documented?
2. Are Data/Index/Query nodes, replicas, service placements, AZs, disks, and RAM/CPU documented?
3. Are bucket/scope/collection, index manifests, build states, and quotas documented?
4. Are RTT histograms, TLS/proxies, connection reuse, and load-driver placement recorded?
5. Are JVM heap/GC, container limits, app replicas, and in-flight concurrency recorded?
6. Are SDK client lifecycles stable without opening connections per request?
7. Was the load generator verified not to be the bottleneck?
8. Were network/topology changes isolated from index/query changes across experiments?

### 18.4. Load Generation and Measurement

1. Are workload mixes and **per-operation** metrics reported, not just total RPS?
2. Are offered vs. accepted/completed throughput, drops, timeouts, and retries tracked?
3. Are open-loop vs. closed-loop models distinguished with coordinated-omission controls?
4. Are cold-start, warm-up, steady-state, soak, and degraded profiles covered?
5. Are p50/p95/p99 histograms recorded with sample counts and repetition IDs?
6. Are server/app/SDK metrics, traces, `EXPLAIN`, and selective query profiles archived?
7. Are safety caps in place for concurrency, fault injection, and cleanup?
8. Was capacity headroom checked alongside latency drift at peak load?

### 18.5. Comparison and Sign-Off

1. Did A/B vary only one variable, or is a multi-variable design explicitly documented?
2. Did runs share identical datasets/command streams, ordering, and warm-ups?
3. Were runs repeated with uncertainty/noise reported rather than comparing two single p99 numbers?
4. Was **write/index maintenance** measured when read indexes got faster?
5. Were CPU, RAM, storage, and network costs of the winning configuration verified?
6. Were SLA-relevant degraded/maintenance scenarios tested before production rollout?
7. Did correctness gates and failure/ambiguous-outcome tests pass before evaluating speed?
8. Does the conclusion document applicability scope, untested bounds, and rollback plans?

## 19. Practice Exercises

### Exercise 1 — Set Meaningful SLOs

An Order search API averages 40 ms latency yet hits 2.5 seconds at p99 with 2% timeouts. Product asks to "make it faster." Write three measurable SLOs/KPIs and explain why average latency is insufficient.

**Hint:** workload-specific end-to-end p95/p99, completed goodput/error rate at peak offered load, correctness/consistency. Report timeouts explicitly rather than stripping failed requests from histograms.

### Exercise 2 — Is a 5-Million-Order Dataset Representative?

Two datasets each hold 5 million Orders. Dataset A has uniform 1 KB documents and even tenant/key distribution; Dataset B spans 0.5 to 50 KB with 10% of tenants driving 70% of traffic. Why can KV p99 and Query p99 diverge despite identical row counts? List at least six attributes to record in the dataset manifest.

### Exercise 3 — Data/Query/Index Topology

A benchmark runs on a single combined Data+Query+Index node. Production runs 3 Data nodes, 2 Query nodes, and 2 Index nodes with apps in a separate AZ. List the gaps preventing direct extrapolation and propose a test topology.

**Suggested answer:** differences in network RTT / east-west traffic, disk I/O, memory/index residency, replicas, service placement, TLS, concurrency, and failovers. Document every node/service spec; never assume improvement direction without measuring.

### Exercise 4 — Tenant Selectivity

`WHERE tenant_id=$t AND status="PAID" ORDER BY created_at_ms DESC LIMIT 20` shows good p95 for small tenants yet poor p99 for large tenants. Use `EXPLAIN`/profiling to inspect index scans, fetches, and sorts. Design Q1–Q4 covering varied tenants and page depths.

### Exercise 5 — Choosing Indexes Beyond Read Latency

After adding a composite index, query p99 drops from 650 ms to 400 ms, while write p99 climbs from 280 ms to 580 ms against a write p99 SLO under 500 ms. Should the index ship? Propose follow-up optimizations and re-measurement steps.

**Answer:** reject the current option if the write SLO is mandatory. Audit overlapping indexes/maintenance, covering index vs. narrower projections, workload mix, and Index Service topology before retesting.

### Exercise 6 — Open-Loop vs. Closed-Loop

A closed-loop generator with 20 virtual users sees the backend slow from 100 ms to 2 seconds. Why does offered req/s drop sharply, hiding true wall-clock arrival queues in latency histograms? Propose an open-loop test and anti-coordinated-omission metrics.

### Exercise 7 — Little's Law Check

In steady state, completed throughput is 250 req/s and average response time is 120 ms. Estimate average in-flight requests. Why cannot p99=500 ms replace average response time in this calculation?

**Answer:** `L ≈ 250 × 0.12 = 30` in-flight requests. Little's Law uses **steady-state means**, not p99 percentiles.

### Exercise 8 — Is Comparing Repository vs. SDK Fair?

Benchmark A uses `repository.findById` for a 5 KB document; Benchmark B runs `cluster.query("SELECT * ...")` with SQL++ tenant and status filters. B is slower than A. Can you conclude which framework (`CouchbaseTemplate`/SDK/Repository) is faster?

**Hint:** no. KV differs from Query+Index, predicates/indexes, mapping, payload, and consistency. To isolate framework overhead, match operation, data shape, keyspace, results, and mapping semantics.

### Exercise 9 — Reactive Timing Only `Mono` Creation

Benchmark snippet:

```java
long start = System.nanoTime();
Mono<GetResult> operation = reactiveCollection.get(key);
long elapsed = System.nanoTime() - start;
```

Does this represent DB latency? Rewrite the measurement to span subscription through `onComplete/onError`, bounding in-flight work and tracking cancellations.

### Exercise 10 — CAS-Hot and Write Semantics

Two benchmarks update Orders: A uses `repository.save` with `@Version`, while B uses overwriting `upsert`. B achieves higher throughput. Why must you **not** pick B purely on speed? Propose tests measuring logical update success, CAS conflicts, and lost-update correctness.

### Exercise 11 — Consistency and Latency

Right after KV insert, `SELECT` with `NOT_BOUNDED` occasionally misses the new document, while `REQUEST_PLUS` waits longer. Product requires users opening the list right away to see newly created orders. Pick an appropriate read contract and measurement plan; can the faster stale query win?

**Answer:** no if it violates read-after-write. Evaluate key-based KV, mutation-state/read-your-writes, or `REQUEST_PLUS` per architecture, benchmarking under the same correctness contract.

### Exercise 12 — A/B With Mismatched Cache Warmth

A runs on a cold cluster; B runs immediately after on warm index/data caches and finishes 25% faster. Design warm-up, snapshot restore, A-B-A ordering, and cache-residency tracking to separate config impact from cache warming.

### Exercise 13 — Retries and Requests/s

A benchmark sends 300 logical req/s. Under overload, each request averages 1.5 SDK dispatches and 15% of logical requests fail. Define metrics for offered load, goodput, dispatch amplification, and error rate. Why cannot 450 dispatches/s be reported as 450 successful requests/s?

**Hint:** offered = 300/s, goodput ≈ 255/s assuming remaining requests succeed, SDK dispatches ≈ 450/s under the scenario; dispatches do not equal logical outcomes. Report unknown mutation outcomes separately if present.

### Exercise 14 — TTL Waves and Retention

One million session documents expire within the same hour while Query Service runs reports. Design an expiry-wave benchmark measuring Data/Index load, query latency, cleanup lag, and correctness. Why should automatic TTL never replace explicit inventory release on expired reservations?

### Exercise 15 — Staging Failover

On an authorized test cluster, one Data node becomes unavailable for 60 seconds. Record offered traffic, KV p99, SDK retries/timeouts, durable write outcomes, and recovery. Why must an `AmbiguousTimeoutException` on `POST /orders` never be counted as "Order definitely not created"?

### Exercise 16 — Choosing a Config from the Hypothetical Table

In Section 13, A has query p99 680 ms, write p99 300 ms; B has query p99 460 ms, write p99 410 ms; C has query p99 430 ms, write p99 620 ms. Given query SLO < 700 ms, write SLO < 500 ms, and errors < 0.2%, which option makes the most sense **if repeated measurements are statistically significant with adequate capacity**?

**Suggested answer:** B is preferable to A because it improves query latency while still meeting the write SLO; C violates the write SLO despite slightly faster queries. Still evaluate index memory/storage, noise, other workloads, and degraded runs before rollout.

### Exercise 17 — Regression Tests for a Modified Query

A Pull Request changes `@Query` from `WHERE tenant_id=$t AND state=$s` to a dynamic query with `OR` and nested arrays. Propose correctness tests, `EXPLAIN` checks, small CI integration tests, performance datasets, and A/B workloads; explain why a "pretty" p99 cannot rescue a query that leaks tenant data.

### Exercise 18 — Write a One-Page Benchmark Report

Suppose you must decide between:

1. Keeping the current index.
2. Adding a composite index for Order lists.
3. Adding Query Service nodes.

Draft a one-page report template covering hypothesis, SLOs, dataset distribution, topology, SDK versions, workload mix, load model, warm-up, repetitions, p95/p99, goodput, errors, SDK retries, Query/Index metrics, correctness, costs, and recommendation. **Mark missing measurements as `UNKNOWN` or `NOT_TESTED`**, never fabricating numbers.

## 20. Summary

In Spring Data Couchbase, performance configurations are meaningful only when measured on **representative data and topology**:

- Start from the **decision to be made, a falsifiable hypothesis, and SLOs**, never from arbitrary timeouts or thread counts.
- Build datasets matching real sizes and schemas, tenant/key hot skew, cardinality/selectivity, TTL, soft deletes, and mutation history.
- Record Data/Index/Query topology, replicas, hardware, AZ/networking, SDK/JDK/Framework versions, index states, and client lifecycles.
- Benchmark realistic **workload mixes** spanning KV/SQL++, repository/Template, CAS/durability/transactions, reactive flows, pagination, batches, and concurrency.
- Inspect p95/p99 histograms, goodput, errors, retries, queues, resource saturation, and `EXPLAIN`/Query profiling rather than mean latency or submitted request counts alone.
- Prefer **open-loop arrival-rate** models or explicitly state closed-loop/coordinated-omission limits; separate cold-start, warm-up, steady-state, soak, and degraded runs.
- Run A/B comparisons with **identical semantics** changing one variable at a time; measure both read gains and write/index/storage costs across repetitions to filter noise.
- Never "win a benchmark" by dropping tenant authorization, weakening required durability, serving forbidden stale reads, or omitting CAS/receipts.

**Guiding rule:** the best configuration is not the one with the fastest single test run, but the one that **meets SLOs, upholds every business invariant, and stays within acceptable operational cost** on the real workload and topology your product must serve.

## 21. Official References

- [Couchbase Java SDK — Key–Value Operations](https://docs.couchbase.com/java-sdk/current/howtos/kv-operations.html): KV access, CAS, durability, expiry, and mutation semantics.
- [Couchbase Java SDK — SQL++ Queries](https://docs.couchbase.com/java-sdk/current/howtos/sqlpp-queries-with-sdk.html): named parameters, `adhoc(false)`, scan consistency, and query options.
- [Couchbase Java SDK — Metrics Reporting](https://docs.couchbase.com/java-sdk/current/howtos/observability-metrics.html): SDK latency distributions, logging meter, and Micrometer/OpenTelemetry integrations.
- [Couchbase Java SDK — Request Tracing](https://docs.couchbase.com/java-sdk/current/howtos/observability-tracing.html): request traces, threshold logs, and sampling.
- [Couchbase Java SDK — Slow Operations Logging](https://docs.couchbase.com/java-sdk/current/howtos/slow-operations-logging.html): threshold and orphan logging for tail-latency analysis.
- [Couchbase Server — Query Service](https://docs.couchbase.com/server/current/learn/services-and-indexes/services/query-service.html): SQL++ execution across Query/Index/Data Services.
- [Couchbase Server — Query Profiling and Monitoring](https://docs.couchbase.com/server/current/n1ql/n1ql-manage/monitoring-n1ql-query.html): `EXPLAIN`/profile phases/timings and monitoring catalogs.
- [Couchbase Server — Configure Queries](https://docs.couchbase.com/server/current/n1ql/n1ql-manage/query-settings.html): Query Service settings, profiling, and consistency.
- [Couchbase Server — Indexing Overview](https://docs.couchbase.com/server/current/indexes/indexing-overview.html): secondary indexes and query performance management.
- [Couchbase Java SDK — Durability and Consistency](https://docs.couchbase.com/java-sdk/current/concept-docs/data-durability-acid-transactions.html): durable writes, CAS, and trade-offs.
- [Spring Data Couchbase — Entity Mapping](https://docs.spring.io/spring-data/couchbase/reference/couchbase/entity.html): `@Document`, `@Field`, `@Version`, and mapping.
- [Spring Data Couchbase — Template Operations](https://docs.spring.io/spring-data/couchbase/reference/couchbase/template.html): `CouchbaseTemplate`, `Query`/`QueryCriteria`, and persistence APIs.
- [Spring Data Couchbase — Repository](https://docs.spring.io/spring-data/couchbase/reference/couchbase/repository.html): repository CRUD/queries and projections.
- [Micrometer — Histograms and Percentiles](https://docs.micrometer.io/micrometer/reference/concepts/histogram-quantiles.html): percentile histograms and distribution configuration.
- [OpenTelemetry — Observability Primer](https://opentelemetry.io/docs/concepts/observability-primer/): tracing, metrics, and observability layers.
